"""Cut the leading silence of a downloaded source, before its only MP3 encoding."""

import sys
import wave
from array import array
from pathlib import Path

# Lossy sources rarely hold exact zeros: their residue starts at the first sample.
THRESHOLD = round(32768 * 10 ** (-70 / 20))
MARGIN_SECONDS = 0.003
WINDOW_SECONDS = 10


def cut_frames(path: Path) -> int:
    """Frames to drop from a 16-bit WAV excerpt; zero when no leading silence is certain."""
    with wave.open(str(path), "rb") as audio:
        channels, rate = audio.getnchannels(), audio.getframerate()
        samples = array("h", audio.readframes(audio.getnframes()))
    if sys.byteorder == "big":
        samples.byteswap()
    first = next((i for i, value in enumerate(samples) if abs(value) > THRESHOLD), None)
    if first is None:
        return 0
    return max(0, first // channels - round(rate * MARGIN_SECONDS))


def trim(runner, source: Path, staging: Path) -> tuple[Path, float] | None:
    """Encode without the leading silence: the file and seconds cut, or None if nothing to cut."""
    excerpt = staging / "excerpt.wav"
    command = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source), "-vn"]
    runner.run([*command, "-t", str(WINDOW_SECONDS), "-c:a", "pcm_s16le", str(excerpt)], timeout=60)
    frames = cut_frames(excerpt)
    if not frames:
        return None
    with wave.open(str(excerpt), "rb") as audio:
        rate = audio.getframerate()
    fade = round(rate * MARGIN_SECONDS)
    target = staging / "trimmed.mp3"
    runner.run(
        [
            *command,
            "-af",
            f"atrim=start_sample={frames},asetpts=PTS-STARTPTS,afade=t=in:ns={fade}",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(target),
        ]
    )
    return target, frames / rate
