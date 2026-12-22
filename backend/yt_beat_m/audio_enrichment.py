"""Fill missing BPM and keys from the local MP3, after every more reliable source."""

import json
import tempfile
import wave
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from yt_beat_m.audio_analysis import SAMPLE_RATE, estimate_key, estimate_tempo
from yt_beat_m.beatmakers import provenance
from yt_beat_m.import_process import ImportInterrupted
from yt_beat_m.key_choice import protected, settle_keys
from yt_beat_m.library import Library, LibraryError

SOURCE = "audio_analysis"
VERSION = 1  # Increase when the method changes, so Refresh can analyse again.
MAX_SECONDS = 600
STATE = "CASE WHEN json_valid(field_provenance) THEN json_extract(field_provenance,'$.{}') END"


def decode_command(source, target) -> list[str]:
    return [
        *("ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source), "-map", "0:a:0"),
        *("-t", str(MAX_SECONDS), "-ac", "1", "-ar", str(SAMPLE_RATE)),
        *("-c:a", "pcm_s16le", str(target)),
    ]


def read_samples(path) -> np.ndarray:
    with wave.open(str(path), "rb") as audio:
        expected = (1, 2, SAMPLE_RATE)
        if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != expected:
            raise ValueError("Unexpected decoded format")
        data = audio.readframes(audio.getnframes())
    samples = np.frombuffer(data, "<i2").astype(np.float32) / 32768
    peak = float(np.abs(samples).max(initial=0))
    return samples / peak if peak > 0 else samples


def replaceable(row, sources, field) -> bool:
    """An empty field stays empty when the user emptied it; an estimate may be renewed."""
    if sources.get(field) == "manual":
        return False
    return row[field] in (None, "") or sources.get(field) == SOURCE


def useful(row, sources) -> bool:
    """The key is always compared with the audio, unless its value is protected."""
    return not protected(row, sources) or replaceable(row, sources, "bpm")


def _save(connection, identity, sources):
    connection.execute(
        "UPDATE beats SET field_provenance=? WHERE id=?",
        (json.dumps(sources, ensure_ascii=False), identity),
    )


def queue_missing(connection, identity: str | None = None) -> int:
    """Persist the request in the catalogue, so an interrupted analysis resumes."""
    rows = connection.execute(
        "SELECT id,bpm,musical_key,field_provenance FROM beats"
        + (" WHERE id=?" if identity else ""),
        (identity,) if identity else (),
    ).fetchall()
    queued = 0
    for row in rows:
        sources = provenance(row)
        previous = sources.get(SOURCE)
        previous = previous if isinstance(previous, dict) else {}
        if previous.get("state") == "queued" or (
            previous.get("state") == "done" and previous.get("version") == VERSION
        ):
            continue
        if useful(row, sources):
            sources[SOURCE] = {"state": "queued"}
            _save(connection, row["id"], sources)
            queued += 1
    return queued


def status(connection) -> dict:
    row = connection.execute(
        f"SELECT sum({STATE.format(SOURCE + '.state')}='queued') AS pending,"
        f"max({STATE.format(SOURCE + '.updated_at')}) AS revision FROM beats"
    ).fetchone()
    return {"pending": row["pending"] or 0, "revision": row["revision"]}


def _analyse(library, runner, row) -> dict:
    source = library.safe_path(row["audio_path"])
    if not source.is_file():
        raise LibraryError("MP3 introuvable.")
    with tempfile.TemporaryDirectory(prefix="beat-m-analysis-") as folder:
        target = Path(folder) / "audio.wav"
        runner.run(decode_command(source, target), timeout=120)
        samples = read_samples(target)
    tempo, key = estimate_tempo(samples), estimate_key(samples)
    if tempo is None:
        # Without a steady pulse this is probably not a beat: do not guess its key either.
        key = None
    return {
        "bpm": tempo.bpm if tempo else None,
        "clarity": tempo.clarity if tempo else None,
        "musical_key": key.name if key else None,
        "correlation": key.correlation if key else None,
        "ranking": list(key.ranking) if key else [],
    }


def analyse_next(library: Library, runner) -> bool:
    with library.catalog() as connection:
        row = connection.execute(
            f"SELECT * FROM beats WHERE {STATE.format(SOURCE + '.state')}='queued' "
            # The beatmaker's own page answers first; its reading is bounded in time.
            "AND id NOT IN (SELECT beat_id FROM marketplace_enrichments "
            "WHERE state IN ('queued','running')) ORDER BY added_at DESC,id LIMIT 1"
        ).fetchone()
        if row is None:
            return False
        sources = provenance(row)
        if not useful(row, sources):
            # The user answered meanwhile: there is nothing left to estimate.
            sources[SOURCE] = {"state": "skipped", "updated_at": datetime.now(UTC).isoformat()}
            _save(connection, row["id"], sources)
            return True
    result = {"state": "failed", "version": VERSION}
    try:
        result = {**result, **_analyse(library, runner, row), "state": "done"}
    except ImportInterrupted:
        raise  # Still queued: the next start resumes it.
    except (LibraryError, OSError, ValueError, EOFError, wave.Error):
        pass  # On a disconnected disk, the catalogue below raises and the request stays queued.
    result["updated_at"] = datetime.now(UTC).isoformat()
    with library.catalog() as connection:
        # Read again: another source or the user may have answered meanwhile.
        row = connection.execute("SELECT * FROM beats WHERE id=?", (row["id"],)).fetchone()
        if row is None:
            return True
        sources = provenance(row)
        if result.get("bpm") is not None and replaceable(row, sources, "bpm"):
            connection.execute("UPDATE beats SET bpm=? WHERE id=?", (result["bpm"], row["id"]))
            sources["bpm"] = SOURCE
        sources[SOURCE] = result
        _save(connection, row["id"], sources)
        settle_keys(connection, row["id"])
    return True
