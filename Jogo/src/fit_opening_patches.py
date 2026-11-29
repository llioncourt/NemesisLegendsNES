"""Compare the VRC7's 15 ROM presets with each SCC+ wave at the notes used in $2C."""
from collections import Counter, defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np

from kgc_music import song, wave_data
from kgc_native import OPENING_PATCHES
from render_kgc import contour
from render_n8 import CartridgeAudio, RATE, opening_score

HARMONICS = np.arange(1, 16)
FFT_SIZE = 8192
FFT_FREQS = np.fft.rfftfreq(FFT_SIZE, 1. / RATE)


def measure(chip, tables, pitch, level, preset, ticks, target, target_levels):
    chip.dll.NesApuReset(chip.index)
    chip.fm(0x31, (preset << 4) | (15 - level))
    low, high = tables["fm_low"][pitch], tables["fm_high"][pitch]
    chip.fm(0x11, low)
    chip.fm(0x21, high)
    samples = [chip.samples().astype(float) for _ in range(ticks)]
    volume = np.array([np.sqrt(np.mean(s * s)) for s in samples])
    envelope_error = np.abs(volume / max(1., volume.max()) - target_levels).mean()
    fnum = low | ((high & 1) << 8)
    block = high >> 1 & 7
    frequency = fnum * (3579545 / 72) / 2 ** (19 - block)
    # Average short spectra over the note to capture both attack and sustain.
    distance = weight = 0.
    for first in range(0, ticks, 6):
        audio = np.concatenate(samples[first:first + 6])
        power = abs(np.fft.rfft((audio - audio.mean()) * np.hanning(len(audio)), n=FFT_SIZE))
        partials = np.sqrt(np.interp(frequency * HARMONICS, FFT_FREQS, power))
        length = np.linalg.norm(partials)
        importance = target_levels[first:first + 6].sum()
        if importance > 0:
            distance += importance * (1 - (np.dot(target, partials) / length if length else 0.))
            weight += importance
    return distance / max(weight, 1.) + .25 * envelope_error


def rank_presets():
    tables, _, _ = opening_score()
    chip = CartridgeAudio(0., .65)
    groups = defaultdict(Counter)
    for lane, score in song(0x2c).items():
        if lane >= 3:
            for _, duration, tone in score.events:
                if tone.tone and tone.level:
                    groups[tone.wave][duration, tone] += 1
    ranks = {}
    for wave, notes in sorted(groups.items()):
        cycle = np.frombuffer(wave_data(wave), dtype=np.int8).astype(float)
        # The SCC+ holds each one of the 32 samples for one clocked step.
        partials = abs(np.fft.rfft(cycle - cycle.mean()))[HARMONICS] * np.sinc(HARMONICS / 32)
        target = np.sqrt(partials) / np.linalg.norm(np.sqrt(partials))
        errors = np.zeros(15)
        weight = 0
        for (ticks, tone), count in notes.items():
            levels = np.asarray(contour(tone, ticks), dtype=float)
            levels /= max(1., levels.max())
            for preset in range(1, 16):
                error = measure(chip, tables, tone.midi(), tone.level, preset, ticks, target, levels)
                errors[preset - 1] += ticks * count * error
            weight += ticks * count
        ranks[wave] = errors / weight
    return ranks


if __name__ == "__main__":
    ranks = rank_presets()
    best = {wave: int(np.argmin(errors)) + 1 for wave, errors in ranks.items()}
    for wave, errors in ranks.items():
        print(f"SCC+ {wave:02X}", "  ".join(f"VRC7 {i+1:02X} {errors[i]:.4f}" for i in np.argsort(errors)[:4]))
    if best != OPENING_PATCHES:
        raise ValueError(("Compiled opening presets differ from measured selection", best))
