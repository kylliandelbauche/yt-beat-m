import json
import math
import shutil
import subprocess
import sys
import threading
import wave
from array import array
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_imports import URL, FakeRunner
from yt_beat_m import imports
from yt_beat_m.app import create_app
from yt_beat_m.import_process import ImportInterrupted, ProcessRunner
from yt_beat_m.imports import ImportWorker
from yt_beat_m.leading_silence import cut_frames, trim
from yt_beat_m.library import Library, LibraryError
from yt_beat_m.library_manager import LibraryManager

RATE = 48000
MARGIN = 144  # 3 ms at 48 kHz

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg absent")


def tone(frames, level=0.5):
    """A cosine starts at its peak: an abrupt attack, the worst case for a click."""
    return [round(32767 * level * math.cos(2 * math.pi * 440 * i / RATE)) for i in range(frames)]


def write_wav(path, left, right=None):
    right = left if right is None else right
    samples = array("h", [value for pair in zip(left, right, strict=True) for value in pair])
    if sys.byteorder == "big":
        samples.byteswap()
    with wave.open(str(path), "wb") as audio:
        audio.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        audio.writeframes(samples.tobytes())
    return path


def test_cut_keeps_three_milliseconds_before_the_first_sound(tmp_path):
    path = write_wav(tmp_path / "a.wav", [0] * 4800 + tone(4800))
    assert cut_frames(path) == 4800 - MARGIN


def test_compression_residue_counts_as_silence(tmp_path):
    residue = [(-1) ** i * 8 for i in range(4800)]  # About -72 dBFS, never exactly zero.
    path = write_wav(tmp_path / "a.wav", residue + tone(4800))
    assert cut_frames(path) == 4800 - MARGIN


def test_a_sound_on_one_channel_is_enough(tmp_path):
    path = write_wav(tmp_path / "a.wav", [0] * 9600, [0] * 4800 + tone(4800))
    assert cut_frames(path) == 4800 - MARGIN


@pytest.mark.parametrize(
    "samples",
    [
        tone(4800),
        [0] * 100 + tone(4800),  # Shorter than the margin.
        [(-1) ** i * 60 for i in range(4800)] + tone(4800),  # Audible hiss, about -55 dBFS.
        [0] * 9600,  # Nothing to locate.
        [],
    ],
)
def test_nothing_is_cut_without_a_clear_leading_silence(tmp_path, samples):
    assert cut_frames(write_wav(tmp_path / "a.wav", samples)) == 0


def decode(path, target):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "2", "-c:a", "pcm_s16le", str(target)],
        check=True,
    )
    with wave.open(str(target)) as audio:
        assert audio.getframerate() == RATE
        samples = array("h", audio.readframes(audio.getnframes()))
    return samples[::2]


@needs_ffmpeg
def test_real_encoding_starts_just_before_the_attack_without_click(tmp_path):
    source = write_wav(tmp_path / "audio.wav", [0] * 4800 + tone(RATE))
    result, removed = trim(ProcessRunner(threading.Event()), source, tmp_path)
    assert removed == pytest.approx((4800 - MARGIN) / RATE)
    left = decode(result, tmp_path / "decoded.wav")
    onset = next(i for i, value in enumerate(left) if abs(value) > 3000)
    assert abs(onset - MARGIN) <= 48  # Within 1 ms, allowing for MP3 pre-echo.
    assert abs(left[0]) < 330  # Below -40 dBFS: no step at the first sample.
    assert abs(len(left) - (RATE + MARGIN)) <= 2400
    assert source.is_file()


@needs_ffmpeg
def test_real_source_without_silence_is_left_alone(tmp_path):
    source = write_wav(tmp_path / "audio.wav", tone(RATE))
    assert trim(ProcessRunner(threading.Event()), source, tmp_path) is None


class SourceRunner(FakeRunner):
    """The downloader also leaves its source; FFmpeg calls are replayed without the binary."""

    lead = 4800
    durations = ("1.1", "1.003")
    fail: Exception | None = None

    def run(self, args, on_line=None, *, timeout=600):
        if args[0] == "ffprobe":
            self.calls.append(args)
            trimmed = Path(args[-1]).name == "trimmed.mp3"
            return json.dumps({"format": {"duration": self.durations[trimmed]}})
        if args[0] == "ffmpeg":
            self.calls.append(args)
            if self.fail:
                raise self.fail
            if args[-1].endswith(".wav"):
                write_wav(Path(args[-1]), [0] * self.lead + tone(4800))
            else:
                Path(args[-1]).write_bytes(b"trimmed audio")
            return ""
        result = super().run(args, on_line, timeout=timeout)
        if "-o" in args:
            Path(args[args.index("-o") + 1].replace("%(ext)s", "webm")).write_bytes(b"source")
        return result


@pytest.fixture
def library(tmp_path, monkeypatch):
    monkeypatch.setattr(imports.shutil, "which", lambda name: name)
    library = Library.create(tmp_path / "library")
    yield library
    library.close()


def import_one(library, runner, **options):
    worker = ImportWorker(library, runner=runner, **options)
    worker.perform(worker.enqueue(URL)["job"])
    job = worker.jobs()[0]
    with library.catalog() as catalog:
        row = catalog.execute("SELECT * FROM beats").fetchone()
    worker.stop()
    return job, row, row and library.safe_path(row["audio_path"]).read_bytes()


def test_import_publishes_the_trimmed_audio_and_its_duration(library):
    runner = SourceRunner()
    job, row, content = import_one(library, runner)
    assert job["state"] == "completed"
    assert content == b"trimmed audio" and row["duration_seconds"] == 1.003
    assert not list(library.safe_path("staging").iterdir())
    assert [p.suffix for p in library.safe_path("audio").rglob("*.*")] == [".mp3"]


def test_disabled_option_publishes_the_download_unchanged(library):
    runner = SourceRunner()
    job, row, content = import_one(library, runner, trims_silence=lambda: False)
    assert job["state"] == "completed" and row["duration_seconds"] == 1.1
    assert content != b"trimmed audio"
    assert not any(call[0] == "ffmpeg" for call in runner.calls)


@pytest.mark.parametrize(
    "changes",
    [
        {"lead": 0},
        {"fail": LibraryError("conversion impossible")},
        {"durations": ("1.1", "0.4")},  # The trimmed file lost more than the silence.
    ],
)
def test_doubt_or_failure_keeps_the_complete_download(library, changes):
    runner = SourceRunner()
    for name, value in changes.items():
        setattr(runner, name, value)
    job, row, content = import_one(library, runner)
    assert job["state"] == "completed" and row["duration_seconds"] == 1.1
    assert content != b"trimmed audio"


def test_interruption_during_the_cut_is_not_swallowed(library):
    runner = SourceRunner()
    runner.fail = ImportInterrupted()
    job, row, _ = import_one(library, runner)
    assert job["state"] == "interrupted" and row is None


def test_option_is_on_by_default_and_survives_library_change_and_restart(tmp_path):
    preferences = tmp_path / "preferences.json"
    manager = LibraryManager(preferences)
    assert manager.trims_silence() is True
    manager.set_trims_silence(False)
    manager.select(str(tmp_path / "one"), create=True)
    assert manager.worker.trims_silence() is False
    manager.close()
    restored = LibraryManager(preferences)
    restored.restore()
    try:
        assert restored.library and restored.trims_silence() is False
        restored.set_trims_silence(True)
        assert restored.worker.trims_silence() is True
        assert json.loads(preferences.read_text())["library_root"] == str(tmp_path / "one")
    finally:
        restored.close()


def test_option_saved_before_any_library_does_not_look_like_a_lost_library(tmp_path):
    manager = LibraryManager(tmp_path / "preferences.json")
    manager.set_trims_silence(False)
    restored = LibraryManager(tmp_path / "preferences.json")
    restored.restore()
    assert restored.status() == {"library": None, "error": None}


def test_option_api_requires_the_session_token(tmp_path):
    origin = "http://127.0.0.1:8765"
    with TestClient(
        create_app(frontend=tmp_path, preferences=tmp_path / "prefs.json"), base_url=origin
    ) as client:
        url = "/api/import-settings"
        assert client.get(url).json() == {"trim_leading_silence": True}
        payload = {"trim_leading_silence": False}
        assert client.put(url, json=payload).status_code == 403
        headers = {
            "Origin": origin,
            "X-Session-Token": client.get("/api/session").json()["token"],
        }
        assert client.put(url, json=payload, headers=headers).json() == payload
        assert client.get(url).json() == payload
