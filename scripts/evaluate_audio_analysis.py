"""Compare audio estimates with a library's published BPM and keys. Read only."""

import argparse
import json
import sqlite3
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from yt_beat_m.audio_analysis import KEYS, estimate_key, estimate_tempo
from yt_beat_m.audio_enrichment import decode_command, read_samples
from yt_beat_m.musical_keys import canonical_key

FLATS = {"Db": "C#", "D#": "Eb", "Gb": "F#", "G#": "Ab", "A#": "Bb"}


def key_index(name):
    note, mode = canonical_key(name).split()
    spellings = {note, FLATS.get(note), *(k for k, v in FLATS.items() if v == note)}
    return next(i for i, k in enumerate(KEYS) if k.split()[0] in spellings and k.endswith(mode))


def relation(estimate, reference):
    if estimate == reference:
        return "exact"
    if estimate // 12 == reference // 12 and (estimate - reference) % 12 in (5, 7):
        return "fifth"
    major, minor = sorted((estimate, reference))
    if major < 12 <= minor:
        if (major - minor) % 12 == 3:
            return "relative"
        if major == minor - 12:
            return "parallel"
    return "other"


def measure(row):
    title, bpm, key, path = row
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "audio.wav"
        subprocess.run(decode_command(path, target), check=True, capture_output=True)
        samples = read_samples(target)
    return title, bpm, key, estimate_tempo(samples), estimate_key(samples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    root = parser.parse_args().library.resolve()
    catalogue = sqlite3.connect(f"{(root / 'catalog.sqlite3').as_uri()}?mode=ro", uri=True)
    rows = []
    for title, bpm, key, path, raw in catalogue.execute(
        "SELECT title,bpm,musical_key,audio_path,field_provenance FROM beats"
    ):
        sources = json.loads(raw or "{}")
        # An estimate must never become its own reference.
        rows.append(
            (
                title,
                None if sources.get("bpm") == "audio_analysis" else bpm,
                None if sources.get("musical_key") == "audio_analysis" else key,
                str(root / path),
            )
        )
    tempi, keys = [], []
    with ProcessPoolExecutor(4) as pool:
        for title, bpm, key, tempo, tone in pool.map(measure, rows):
            verdict = related = "-"
            if bpm:
                verdict = "ok" if tempo and abs(tempo.bpm / bpm - 1) <= 0.04 else "miss"
                tempi.append(verdict)
            if key:
                related = relation(KEYS.index(tone.name), key_index(key)) if tone else "none"
                keys.append(related)
            print(f"{title[:34]:34} | {bpm} -> {tempo} {verdict} | {key} -> {tone} {related}")
    print(f"BPM within 4%: {tempi.count('ok')}/{len(tempi)}")
    print("Key:", {kind: keys.count(kind) for kind in sorted(set(keys))}, f"/{len(keys)}")


if __name__ == "__main__":
    main()
