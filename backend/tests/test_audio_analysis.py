import json
import threading
import wave
from uuid import uuid4

import numpy as np
import pytest
from yt_beat_m.audio_analysis import KEYS, SAMPLE_RATE, estimate_key, estimate_tempo
from yt_beat_m.audio_enrichment import analyse_next, queue_missing, status
from yt_beat_m.import_process import ImportInterrupted
from yt_beat_m.key_refresh import refresh_missing_keys
from yt_beat_m.library import Library, LibraryError
from yt_beat_m.metadata import MetadataUpdate, correct_metadata

MIDI = {"D minor": (62, 65, 69), "G minor": (67, 70, 74), "A major": (69, 73, 76)}
MIDI |= {"D major": (62, 66, 69), "E major": (64, 68, 71), "A minor": (69, 72, 76)}


def beat(bpm, chords, seconds=24):
    """Kick on beats, noise on eighths and one chord per bar, like a minimal loop."""
    time = np.arange(seconds * SAMPLE_RATE) / SAMPLE_RATE
    length = 60 / bpm
    noise = np.random.default_rng(1).normal(size=len(time))
    sound = np.sin(2 * np.pi * 55 * time) * np.exp(-(time % length) * 25)
    sound += 0.3 * noise * np.exp(-(time % (length / 2)) * 60)
    bar = (time // (4 * length)).astype(int) % len(chords)
    for index, chord in enumerate(chords):
        for note in MIDI[chord]:
            pitch = np.sin(2 * np.pi * 440 * 2 ** ((note - 69) / 12) * time)
            sound += 0.3 * pitch * (bar == index)
    return (sound / np.abs(sound).max()).astype(np.float32)


# Below 100 BPM this loop reads equally well at double speed: a documented limit.
@pytest.mark.parametrize("bpm", [105.5, 97.5, 130, 144, 175])
def test_tempo_is_measured_precisely(bpm):
    assert estimate_tempo(beat(bpm, ["D minor"])).bpm == pytest.approx(bpm, abs=0.1)


@pytest.mark.parametrize(
    ("chords", "key"),
    [
        (["D minor", "G minor", "D minor", "A minor"], "D minor"),
        (["A major", "D major", "E major", "A major"], "A major"),
    ],
)
def test_key_is_recognised_even_away_from_concert_pitch(chords, key):
    samples = beat(120, chords)
    assert estimate_key(samples).name == key
    # Play 1.7% faster, about 30 cents higher: the notes stay the same.
    positions = np.arange(0, len(samples) - 1, 1.0175)
    detuned = np.interp(positions, np.arange(len(samples)), samples).astype(np.float32)
    assert estimate_key(detuned).name == key


def test_sounds_without_a_pulse_or_too_short_are_not_guessed():
    noise = np.random.default_rng(2).normal(size=20 * SAMPLE_RATE).astype(np.float32)
    assert estimate_tempo(noise) is None
    assert estimate_tempo(np.zeros(20 * SAMPLE_RATE, np.float32)) is None
    assert estimate_key(np.zeros(20 * SAMPLE_RATE, np.float32)) is None
    assert estimate_tempo(beat(120, ["D minor"], 5)) is None


def test_estimated_names_are_the_ones_offered_by_the_picker():
    from yt_beat_m.musical_keys import canonical_key

    assert len(set(KEYS)) == 24 and all(canonical_key(key) == key for key in KEYS)


class Decoder:
    """Stand in for FFmpeg: write a known beat where the command asks for it."""

    def __init__(self, samples=None, during=None):
        self.samples = beat(140, ["D minor", "G minor", "D minor", "A minor"])
        if samples is not None:
            self.samples = samples
        self.during = during
        self.calls = 0

    def run(self, args, on_line=None, *, timeout=600):
        self.calls += 1
        if self.during:
            self.during()
        with wave.open(args[-1], "wb") as audio:
            audio.setparams((1, 2, SAMPLE_RATE, 0, "NONE", ""))
            audio.writeframes((self.samples * 32767).astype("<i2").tobytes())
        return ""


@pytest.fixture
def library(tmp_path):
    library = Library.create(tmp_path / "library")
    yield library
    library.close()


def add(library, sources=None, **values):
    identity = str(uuid4())
    library.safe_path(f"audio/{identity}.mp3").write_bytes(b"original")
    row = {"bpm": None, "musical_key": None, "description": "", **values}
    with library.catalog() as c:
        c.execute(
            "INSERT INTO beats(id,title,description,bpm,musical_key,audio_path,added_at,"
            "field_provenance) VALUES(?,'Prod',?,?,?,?,'2026-01-01',?)",
            (
                identity,
                row["description"],
                row["bpm"],
                row["musical_key"],
                f"audio/{identity}.mp3",
                json.dumps(sources or {}),
            ),
        )
    return identity


def read(library, identity):
    with library.catalog() as c:
        row = c.execute("SELECT * FROM beats WHERE id=?", (identity,)).fetchone()
    return row["bpm"], row["musical_key"], json.loads(row["field_provenance"])


def queue_all(library):
    with library.catalog() as c:
        return queue_missing(c)


def test_only_missing_values_are_estimated_and_media_is_untouched(library):
    empty = add(library)
    known = add(library, {"bpm": "explicit_text"}, bpm=99)
    complete = add(library, bpm=99, musical_key="C major")
    cleared = add(library, {"bpm": "manual", "musical_key": "manual"})
    assert queue_all(library) == 2
    decoder = Decoder()
    while analyse_next(library, decoder):
        pass
    assert decoder.calls == 2
    bpm, key, sources = read(library, empty)
    assert (bpm, key) == (140, "D minor")
    assert sources["bpm"] == sources["musical_key"] == "audio_analysis"
    bpm, key, sources = read(library, known)
    assert (bpm, key) == (99, "D minor") and sources["bpm"] == "explicit_text"
    assert read(library, complete)[:2] == (99, "C major")
    assert read(library, cleared)[:2] == (None, None)
    assert library.safe_path(f"audio/{empty}.mp3").read_bytes() == b"original"
    assert queue_all(library) == 0  # Refresh does not repeat a finished analysis.
    with library.catalog() as c:
        assert status(c)["pending"] == 0 and status(c)["revision"]


def test_a_correction_made_during_the_analysis_wins(library):
    identity = add(library)
    queue_all(library)
    correct = MetadataUpdate(bpm=70, musical_key=None)
    analyse_next(library, Decoder(during=lambda: correct_metadata(library, identity, correct)))
    assert read(library, identity)[:2] == (70, None)


def test_text_and_shop_replace_an_estimate(library, monkeypatch):
    from yt_beat_m import marketplace

    identity = add(library, description="Purchase: https://jakebmusic.com/produit/prod/")
    queue_all(library)
    analyse_next(library, Decoder())
    with library.catalog() as c:
        marketplace.queue(c, identity)
    product = {"bpm": 150, "musical_key": None, "beatmakers": []}
    proposal = {"field": "bpm", "value": 150, "sources": [{"url": "x"}]}
    monkeypatch.setattr(marketplace, "read_product", lambda *a, **k: product)
    monkeypatch.setattr(marketplace, "proposals", lambda products: [proposal])
    marketplace.enrich_next(library, threading.Event())
    bpm, _, sources = read(library, identity)
    assert bpm == 150 and sources["bpm"] == "marketplace"
    with library.catalog() as c:
        c.execute("UPDATE beats SET description='Key: F minor' WHERE id=?", (identity,))
    assert refresh_missing_keys(library)["updated"] == 1
    _, key, sources = read(library, identity)
    assert key == "F minor" and sources["musical_key"] == "explicit_text"


def test_interruption_resumes_and_failure_waits_for_refresh(library):
    identity = add(library)
    queue_all(library)

    def interrupt():
        raise ImportInterrupted

    with pytest.raises(ImportInterrupted):
        analyse_next(library, Decoder(during=interrupt))
    assert read(library, identity)[2]["audio_analysis"] == {"state": "queued"}

    def fail():
        raise LibraryError("Décodage impossible")

    assert analyse_next(library, Decoder(during=fail))
    assert read(library, identity)[2]["audio_analysis"]["state"] == "failed"
    assert not analyse_next(library, Decoder())
    assert queue_all(library) == 1
    analyse_next(library, Decoder())
    assert read(library, identity)[0] == 140


def test_no_pulse_leaves_both_values_unknown(library):
    identity = add(library)
    queue_all(library)
    noise = np.random.default_rng(3).normal(size=20 * SAMPLE_RATE)
    analyse_next(library, Decoder(noise / np.abs(noise).max()))
    bpm, key, sources = read(library, identity)
    assert (bpm, key) == (None, None) and sources["audio_analysis"]["state"] == "done"


def test_the_beatmakers_page_is_read_before_any_analysis(library, monkeypatch):
    from yt_beat_m import marketplace

    page = "Purchase: https://jakebmusic.com/produit/{}/"
    found, silent, broken = (add(library, description=page.format(n)) for n in ("a", "b", "c"))
    unlinked = add(library)
    corrected = add(
        library, {"bpm": "manual", "musical_key": "manual"}, description=page.format("d")
    )
    with library.catalog() as c:
        for row in c.execute("SELECT * FROM beats").fetchall():
            marketplace.discover_links(c, row)
        assert marketplace.queue_missing(c) == 3
        assert marketplace.queue_missing(c) == 0
        assert queue_missing(c) == 4
    decoder = Decoder()
    # Only the beat without a page can be analysed now.
    assert analyse_next(library, decoder) and not analyse_next(library, decoder)
    assert read(library, unlinked)[0] == 140

    def shop(url, title, **options):
        if url.endswith("/c/"):
            raise marketplace.MarketplaceError("Page indisponible")
        known = url.endswith("/a/")
        return {
            **{"url": url, "data_url": url, "source": "Jake B", "fields": {}, "tags": []},
            **{"beatmakers": [], "bpm": 150 if known else None},
            "musical_key": "F minor" if known else None,
        }

    monkeypatch.setattr(marketplace, "read_product", shop)
    while marketplace.enrich_next(library, threading.Event()):
        pass
    while analyse_next(library, decoder):
        pass
    assert decoder.calls == 4
    bpm, key, sources = read(library, found)
    assert (bpm, key) == (150, "F minor") and sources["musical_key"] == "marketplace"
    assert sources["second_key"] == {"value": "D minor", "source": "audio_analysis"}
    for identity in (silent, broken):
        bpm, key, sources = read(library, identity)
        assert (bpm, key) == (140, "D minor") and sources["bpm"] == "audio_analysis"
        assert sources["second_key"]["source"] == "audio_analysis"
        assert sources["second_key"]["value"] in set(KEYS) - {"D minor"}
    assert read(library, corrected)[:2] == (None, None)
    with library.catalog() as c:
        c.execute("UPDATE marketplace_enrichments SET requested_at='2026-01-01T00:00:00+00:00'")
        # A failed page is tried again; one that was read and says nothing is not.
        assert marketplace.queue_missing(c) == 1
