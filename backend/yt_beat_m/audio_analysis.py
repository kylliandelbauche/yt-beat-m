"""Tempo and key estimates from decoded audio. Method, sources and limits: docs/design/143."""

from dataclasses import dataclass

import numpy as np

SAMPLE_RATE = 22050
# Four bars at 120 BPM last eight seconds; anything shorter proves no repetition.
MIN_SECONDS = 10

# Tempo: spectral flux in four bands, about 100 frames per second.
ONSET_FFT = 1024
ONSET_HOP = 220
FRAME_RATE = SAMPLE_RATE / ONSET_HOP
ONSET_BANDS = ((30, 130), (130, 500), (500, 2500), (2500, 8000))
TEMPI = np.arange(600, 2001) / 10
# Log-normal preference centred on 120 BPM, one octave wide (Ellis 2007, librosa default).
PRIOR = np.exp(-0.5 * np.log2(TEMPI / 120) ** 2)
# Measured: speech 0.01, a held tone as MP3 0.25, beats 0.42 or more. See the design note.
MIN_CLARITY = 0.3

# Key: spectral peaks folded onto twelve pitch classes, C2 to B6.
KEY_FFT = 8192
KEY_HOP = 4096
LOWEST_NOTE, HIGHEST_NOTE = 36, 95
MIN_KEY_CORRELATION = 0.7
# Albrecht & Shanahan (2013), as published in MIDI Toolbox 1.1 (refstat.m).
MAJOR = (0.238, 0.006, 0.111, 0.006, 0.137, 0.094, 0.016, 0.214, 0.009, 0.080, 0.008, 0.081)
MINOR = (0.220, 0.006, 0.104, 0.123, 0.019, 0.103, 0.012, 0.214, 0.062, 0.022, 0.061, 0.052)
# Same spellings as the key picker.
MAJOR_NOTES = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
MINOR_NOTES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B")
KEYS = tuple(f"{n} major" for n in MAJOR_NOTES) + tuple(f"{n} minor" for n in MINOR_NOTES)


@dataclass(frozen=True)
class Tempo:
    bpm: float
    clarity: float  # Mean autocorrelation at one, two and four bars, best band.


@dataclass(frozen=True)
class Key:
    name: str
    correlation: float
    ranking: tuple[str, ...]  # Every key, the most likely first.


def _spectra(samples, size, hop):
    """Yield magnitude spectra in blocks, so long files do not need one large array."""
    window = np.hanning(size + 1)[:-1].astype(np.float32)
    padded = np.pad(samples, size // 2)
    frames = np.lib.stride_tricks.sliding_window_view(padded, size)[::hop]
    for start in range(0, len(frames), 512):
        yield np.abs(np.fft.rfft(frames[start : start + 512] * window, axis=1)).astype(np.float32)


def _onsets(samples):
    frequencies = np.fft.rfftfreq(ONSET_FFT, 1 / SAMPLE_RATE)
    bands = [(frequencies >= low) & (frequencies < high) for low, high in ONSET_BANDS]
    previous, flux = None, []
    for block in _spectra(samples, ONSET_FFT, ONSET_HOP):
        block = np.log1p(20 * block)
        if previous is not None:
            block = np.vstack((previous, block))
        previous = block[-1:]
        rise = np.maximum(np.diff(block, axis=0), 0)
        flux.append(np.stack([rise[:, band].mean(axis=1) for band in bands]))
    curves = np.concatenate(flux, axis=1).astype(np.float64)
    average = np.ones(50) / 50
    return [np.maximum(curve - np.convolve(curve, average, "same"), 0) for curve in curves]


def _peak_normalized(curve):
    highest = curve.max()
    return curve / highest if highest > 0 else curve


def estimate_tempo(samples: np.ndarray) -> Tempo | None:
    """Find one constant tempo between 60 and 200 BPM, or None without a steady pulse."""
    if len(samples) < MIN_SECONDS * SAMPLE_RATE:
        return None
    periodicity = np.zeros(len(TEMPI))
    spectrum = np.zeros(len(TEMPI))
    bars = []
    beat = 60 * FRAME_RATE / TEMPI
    for curve in _onsets(samples):
        curve = curve - curve.mean()
        energy = np.linalg.norm(curve)
        if energy < 1e-6:
            continue
        curve /= energy
        size = 1 << int(np.ceil(np.log2(2 * len(curve))))
        correlation = np.fft.irfft(np.abs(np.fft.rfft(curve, size)) ** 2)[: len(curve)]
        at = {
            beats: np.interp(beat * beats, np.arange(len(curve)), correlation, right=0)
            for beats in (0.25, 0.5, 1, 2, 4, 8, 16)
        }
        periodicity += sum(np.maximum(value, 0) for value in at.values())
        bars.append((at[4] + at[8] + at[16]) / 3)
        # Beats, eighths and sixteenths: a 3:2 misreading does not align with all three.
        size = 1 << 21
        magnitude = np.abs(np.fft.rfft(curve, size))
        lines = sum(
            magnitude[np.round(TEMPI * pulses / 60 * size / FRAME_RATE).astype(int)]
            for pulses in (1, 2, 4)
        )
        spectrum += _peak_normalized(lines)
    if not bars:
        return None
    # Autocorrelation is broad and the Fourier lines are narrow: allow 0.5 BPM between them.
    nearby = np.lib.stride_tricks.sliding_window_view(np.pad(spectrum, 5), 11).max(axis=1)
    best = int((_peak_normalized(periodicity) * _peak_normalized(nearby) * PRIOR).argmax())
    clarity = float(max(band[best] for band in bars))
    if clarity < MIN_CLARITY:
        return None
    around = np.arange(max(0, best - 5), min(len(TEMPI), best + 6))
    bpm = float(TEMPI[around[spectrum[around].argmax()]])
    # Within the measurement step of a whole number, the whole number is the likelier setting.
    if abs(bpm - round(bpm)) < 0.15:
        bpm = float(round(bpm))
    return Tempo(round(bpm, 1), round(clarity, 2))


def _pitch_classes(samples):
    notes, weights, frames = [], [], []
    count = 0
    for block in _spectra(samples, KEY_FFT, KEY_HOP):
        left, centre, right = block[:, :-2], block[:, 1:-1], block[:, 2:]
        frame, line = np.nonzero((centre > left) & (centre >= right))
        a, b, c = left[frame, line], centre[frame, line], right[frame, line]
        # Parabolic interpolation gives a pitch finer than the FFT step.
        offset = 0.5 * (a - c) / np.minimum(a - 2 * b + c, -1e-9)
        frequency = (line + 1 + np.clip(offset, -0.5, 0.5)) * SAMPLE_RATE / KEY_FFT
        audible = (frequency > 60) & (frequency < 2200)
        notes.append(69 + 12 * np.log2(frequency[audible] / 440))
        weights.append(b[audible].astype(np.float64))
        frames.append(frame[audible] + count)
        count += len(block)
    notes, weights, frames = map(np.concatenate, (notes, weights, frames))
    if not weights.sum() > 0:
        return None
    # The whole track may be tuned away from A440: remove its average deviation.
    notes = notes - np.angle(np.sum(np.sqrt(weights) * np.exp(2j * np.pi * notes))) / (2 * np.pi)
    nearest = np.round(notes).astype(int)
    kept = (nearest >= LOWEST_NOTE) & (nearest <= HIGHEST_NOTE)
    weights = weights * np.cos(np.pi * (notes - nearest)) ** 2
    # Compress each note of each frame, so loud passages and 808s do not decide alone.
    span = HIGHEST_NOTE - LOWEST_NOTE + 1
    cells = frames[kept] * span + nearest[kept] - LOWEST_NOTE
    levels = np.sqrt(np.bincount(cells, weights[kept], minlength=count * span))
    totals = levels.reshape(count, span).sum(axis=0)
    return np.bincount(np.arange(LOWEST_NOTE, HIGHEST_NOTE + 1) % 12, totals, minlength=12)


def _standardized(values):
    values = np.asarray(values, dtype=np.float64)
    values = values - values.mean()
    length = np.linalg.norm(values)
    return values / length if length > 0 else values


def estimate_key(samples: np.ndarray) -> Key | None:
    """Correlate the pitch-class distribution with the 24 major and minor profiles."""
    if len(samples) < MIN_SECONDS * SAMPLE_RATE:
        return None
    chroma = _pitch_classes(samples)
    if chroma is None:
        return None
    chroma = _standardized(chroma)
    scores = np.array(
        [
            np.roll(_standardized(profile), tonic) @ chroma
            for profile in (MAJOR, MINOR)
            for tonic in range(12)
        ]
    )
    order = np.argsort(-scores)
    if scores[order[0]] < MIN_KEY_CORRELATION:
        return None
    return Key(
        KEYS[order[0]],
        round(float(scores[order[0]]), 2),
        tuple(KEYS[i] for i in order),
    )
