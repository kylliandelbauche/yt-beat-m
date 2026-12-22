"""Isolated browser-test server with generated audio and a simulated network downloader."""

import base64
import json
import os
import tempfile
import wave
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

import numpy as np
import uvicorn
from yt_beat_m import imports
from yt_beat_m.app import create_app
from yt_beat_m.import_process import ProcessRunner
from yt_beat_m.library import Library, LibraryError

ROOT = Path(__file__).resolve().parents[1]
AUDIO = base64.b64decode((ROOT / "backend/tests/fixtures/long-tone.mp3.base64").read_text())
COVER = base64.b64decode((ROOT / "backend/tests/fixtures/mint-cover.jpg.base64").read_text())


def generated_beat(path):
    """Decode result for one import: 140 BPM pulse over a held D minor chord."""
    rate = 22050
    time = np.arange(20 * rate) / rate
    beat = 60 / 140
    sound = np.sin(2 * np.pi * 55 * time) * np.exp(-(time % beat) * 25)
    for frequency in (293.66, 349.23, 440):
        sound += 0.3 * np.sin(2 * np.pi * frequency * time)
    with wave.open(path, "wb") as audio:
        audio.setparams((1, 2, rate, 0, "NONE", ""))
        audio.writeframes((sound / np.abs(sound).max() * 32767).astype("<i2").tobytes())


def simulated_download(self, args, on_line=None, *, timeout=600):
    if "--dump-single-json" in args:
        identity = parse_qs(urlsplit(args[-1]).query)["v"][0]
        if identity.startswith("MARKETTEST"):
            return json.dumps(
                {
                    "id": identity,
                    "title": "Prod marché de test",
                    "duration": 30,
                    "channel": "Chaîne de recette",
                    "channel_id": "UC-e2e-producer",
                    "upload_date": "20260101",
                    "description": "Purchase: https://jakebmusic.com/produit/prod-marche-de-test/",
                }
            )
        if identity == "AUDIOGUESS1":
            return json.dumps(
                {
                    "id": identity,
                    "title": "Prod sans indication",
                    "duration": 30,
                    "channel": "Chaîne de recette",
                }
            )
        if identity.startswith("SELFCREDIT"):
            return json.dumps(
                {
                    "id": identity,
                    "title": "Prod crédit " + identity[-1],
                    "duration": 30,
                    "channel": "prodlacco",
                    "channel_id": "UC-e2e-lacco",
                    "description": "prod by me x @m3nacebeats"
                    if identity.endswith("1")
                    else "prod by moi x @Other",
                    "upload_date": "20261023",
                }
            )
        return json.dumps(
            {
                "id": identity,
                "title": ("Prod beatmaker " + identity[-1])
                if identity.startswith("CREATOR")
                else ("Prod tonalité " + identity[-1])
                if identity.startswith("KEYREGRESS")
                else "Prod importée de test",
                "duration": 30,
                "channel": "Chaîne de recette",
                "channel_id": "UC-e2e-producer",
                "upload_date": "20261023",
                "description": "Produced by Raw"
                if identity.startswith("CREATOR")
                else "BPM : 130 Clé : E minor"
                if identity == "KEYREGRESS1"
                else "144bpm 🎵 / Abm 🎹"
                if identity == "KEYREGRESS2"
                else "140 BPM",
            }
        )
    if args[0] == "ffmpeg":
        if "Prod-sans-indication" not in args[args.index("-i") + 1]:
            raise LibraryError("Analyse audio indisponible dans la recette isolée.")
        generated_beat(args[-1])
        return ""
    if args[0] == "ffprobe":
        return '{"format":{"duration":"30.04"}}'
    template = args[args.index("-o") + 1]
    Path(template.replace("%(ext)s", "mp3")).write_bytes(AUDIO)
    Path(template.replace("%(ext)s", "jpg")).write_bytes(COVER)
    if on_line:
        on_line("BEAT_PROGRESS: 50.0%")
        on_line("BEAT_STAGE:converting")
    return ""


def main():
    # These replacements exist only in this isolated test process, never in the application.
    import yt_beat_m.profile_photos as portraits
    from yt_beat_m.directory_picker import DirectoryPicker

    def no_portrait(*args):
        raise LibraryError("Portrait indisponible dans la recette isolée.")

    portraits.fetch_channel = no_portrait
    import yt_beat_m.marketplace_pages as shop

    def shop_page(url, **kwargs):
        if url == "https://jakebmusic.com/produit/prod-marche-de-test/":
            return url, (
                '<link rel="canonical" href="' + url + '">'
                '<script type="application/ld+json">'
                '{"@type":"Product","name":"Prod marché de test"}</script>'
                '<div class="qce-block-info__bpm">BPM : 150</div>'
                '<div class="qce-block-info__gamme">Gamme : F mineur</div>'
                '<div class="qce-block-info__date">Date de publication : 24/06/2026</div>'
                '<div class="qce-block-tracks-taxo__terms">'
                "<span>Triste</span><span>Piano</span></div>"
            ).encode()
        raise LibraryError("Page indisponible dans la recette isolée.")

    shop.fetch_product = shop_page
    ProcessRunner.run = simulated_download
    imports.shutil.which = lambda name: name
    with tempfile.TemporaryDirectory(prefix="yt-beat-m-e2e-") as folder:
        root = Path(folder).resolve()
        song_file = root / "Morceau de test.mp3"
        song_file.write_bytes(AUDIO)
        from PIL import Image

        song_cover = root / "Pochette synthétique.png"
        Image.new("RGB", (240, 160), "#b34664").save(song_cover)
        original_choose = DirectoryPicker.choose
        DirectoryPicker.choose = lambda self: (
            str(song_cover)
            if self.image
            else str(song_file)
            if self.audio
            else original_choose(self)
        )
        library = Library.create(root / "collection", "Collection de test")
        for index, (title, maker) in enumerate(
            (("R&B Mélancolique", "Nova"), ("Drill minuit", "Ryo")), 1
        ):
            identity = str(UUID(int=index))
            relative = f"audio/{identity}.mp3"
            library.safe_path(relative).write_bytes(AUDIO)
            with library.catalog() as connection:
                connection.execute(
                    "INSERT INTO beats(id, title, beatmaker, duration_seconds, "
                    "added_at, audio_path, "
                    "published_on, source_url, channel, bpm, musical_key, description) "
                    "VALUES (?, ?, ?, 30, '2026-10-01T12:00:00Z', ?, "
                    "'2025-01-02', ?, ?, 140, 'F# minor', ?)",
                    (
                        identity,
                        title,
                        maker,
                        relative,
                        "https://www.youtube.com/watch?v=abcdefghijk",
                        "Chaîne de test",
                        "<script>window.untrusted = true</script> Description de test.",
                    ),
                )
                connection.execute(
                    "INSERT INTO source_links(beat_id,url,label,provenance) VALUES (?,?,?,?)",
                    (identity, "https://example.org/license", "Licence de test", "fixture"),
                )
        preferences = root / "preferences.json"
        preferences.write_text(
            json.dumps({"library_root": str(library.root), "library_id": library.manifest["id"]})
        )
        library.close()
        uvicorn.run(
            create_app(
                port=8767,
                preferences=preferences,
                frontend=Path(os.environ.get("BEAT_M_TEST_FRONTEND", ROOT / "frontend" / "dist")),
            ),
            host="127.0.0.1",
            port=8767,
            log_level="warning",
        )


if __name__ == "__main__":
    main()
