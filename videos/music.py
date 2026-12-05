"""A light, upbeat background track, synthesized from scratch (so it is ours, free of any
copyright, and in the public domain like the rest of ZettelApp).

Electric piano stabs, a plucked arpeggio with echoes, a soft pad, bass and light drums,
on the "royal road" progression (IVmaj7 - V7 - iii7 - vi7). The tempo bends a little so
that the drums come in exactly when the app appears, and drop out for the end card.

    python videos/music.py [seconds]     writes videos/build/music-preview.wav
"""

from __future__ import annotations

import math
import sys
import wave
from pathlib import Path

import numpy as np

RATE = 48000
HERE = Path(__file__).resolve().parent

# The four chords, as MIDI notes (C major): Fmaj7, G7, Em7, Am7; then C(add9) to end on.
CHORDS = [
    (41, [53, 57, 60, 64]),
    (43, [55, 59, 62, 65]),
    (40, [52, 55, 59, 62]),
    (45, [57, 60, 64, 67]),
]
FINAL = (36, [48, 55, 60, 62, 64])
# A second progression for alternate sections: Am7 - Fmaj7 - C(add9) - G6 (vi - IV - I - V).
CHORDS_B = [
    (45, [57, 60, 64, 67]),
    (41, [53, 57, 60, 64]),
    (36, [52, 55, 60, 62]),
    (43, [55, 59, 62, 64]),
]


def hz(note: float) -> float:
    return 440.0 * 2 ** ((note - 69) / 12)


def _t(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * RATE)) / RATE


def fft_filter(x: np.ndarray, low: float | None = None, high: float | None = None) -> np.ndarray:
    """Zero-phase band filter with gentle (one-octave) slopes."""
    n = len(x)
    spec = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(n, 1 / RATE)
    gain = np.ones_like(f)
    if low:
        gain *= 1 / (1 + (low / np.maximum(f, 1e-3)) ** 4)
    if high:
        gain *= 1 / (1 + (f / high) ** 4)
    if spec.ndim == 2:
        gain = gain[:, None]
    return np.fft.irfft(spec * gain, n=n, axis=0)


def add(buf: np.ndarray, sound: np.ndarray, at: float, gain: float = 1.0, pan: float = 0.0) -> None:
    start = int(at * RATE)
    if start >= len(buf):
        return
    sound = sound[: len(buf) - start]
    left, right = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
    buf[start : start + len(sound), 0] += sound * gain * left * 1.414
    buf[start : start + len(sound), 1] += sound * gain * right * 1.414


# Instruments -------------------------------------------------------------------------


def epiano(note: float, length: float, velocity: float = 1.0) -> np.ndarray:
    """An electric piano: a 1:1 FM tine whose brightness fades, plus a short bell bark."""
    t = _t(length + 0.6)
    f = hz(note)
    index = (1.1 * velocity) * np.exp(-t / 0.35) + 0.25
    body = np.sin(2 * np.pi * f * t + index * np.sin(2 * np.pi * f * t))
    bark = 0.12 * velocity * np.sin(2 * np.pi * f * 7.02 * t) * np.exp(-t / 0.05)
    env = np.minimum(t / 0.004, 1) * np.exp(-t / 1.1)
    env *= np.clip((length + 0.6 - t) / 0.6, 0, 1) ** 2  # released after `length`
    return (body + bark) * env


def pluck(note: float, velocity: float = 1.0) -> np.ndarray:
    """A plucked string: harmonics that die faster the higher they are."""
    t = _t(0.9)
    f = hz(note)
    out = np.zeros_like(t)
    for k in range(1, 11):
        if f * k > 16000:
            break
        out += np.sin(2 * np.pi * f * k * t) / k**1.3 * np.exp(-t * (3 + 2.2 * k))
    return out * np.minimum(t / 0.002, 1) * velocity


def pad(notes: list[int], length: float) -> np.ndarray:
    """A soft pad: detuned, band-limited saws that swell in and out."""
    t = _t(length + 0.8)
    out = np.zeros_like(t)
    for note in notes:
        for detune in (-0.08, 0.0, 0.07):
            f = hz(note + detune)
            for k in range(1, 7):
                out += np.sin(2 * np.pi * f * k * t + k * detune * 10) / k / 3
    env = np.minimum(t / 0.5, 1) * np.clip((length + 0.8 - t) / 0.8, 0, 1)
    return out * env / len(notes)


def bass(note: float, length: float) -> np.ndarray:
    t = _t(length + 0.04)
    f = hz(note)
    y = (
        np.sin(2 * np.pi * f * t)
        + 0.25 * np.sin(4 * np.pi * f * t)
        + 0.08 * np.sin(6 * np.pi * f * t)
    )
    env = np.minimum(t / 0.006, 1) * np.clip((length + 0.04 - t) / 0.04, 0, 1)
    env *= 0.75 + 0.25 * np.exp(-t / 0.15)
    return np.tanh(1.4 * y * env) / 1.4


def kick() -> np.ndarray:
    t = _t(0.4)
    freq = 46 + 95 * np.exp(-t / 0.028)
    body = np.sin(2 * np.pi * np.cumsum(freq) / RATE) * np.exp(-t / 0.17)
    click = fft_filter(np.random.default_rng(1).standard_normal(len(t)), 1500, 6000) * np.exp(
        -t / 0.003
    )
    return body + 0.25 * click


def clap() -> np.ndarray:
    rng = np.random.default_rng(2)
    t = _t(0.35)
    noise = fft_filter(rng.standard_normal(len(t)), 900, 5000)
    env = np.zeros_like(t)
    for start in (0.0, 0.009, 0.018):
        s = t - start
        env += np.where(s >= 0, np.exp(-np.maximum(s, 0) / (0.004 if start < 0.018 else 0.11)), 0)
    return noise * env * 0.5


def hat(open_: bool = False) -> np.ndarray:
    rng = np.random.default_rng(3 if open_ else 4)
    t = _t(0.35 if open_ else 0.08)
    noise = fft_filter(rng.standard_normal(len(t)), 7000, 15000)
    return noise * np.exp(-t / (0.11 if open_ else 0.022))


def shaker() -> np.ndarray:
    rng = np.random.default_rng(5)
    t = _t(0.1)
    noise = fft_filter(rng.standard_normal(len(t)), 5000, 12000)
    return noise * np.minimum(t / 0.012, 1) * np.exp(-t / 0.035)


def crash() -> np.ndarray:
    rng = np.random.default_rng(6)
    t = _t(2.2)
    noise = fft_filter(rng.standard_normal(len(t)), 4500, 14000)
    return noise * np.exp(-t / 0.55) * np.minimum(t / 0.003, 1)


def riser(seconds: float) -> np.ndarray:
    """Noise that swells and brightens into the next section."""
    rng = np.random.default_rng(8)
    t = _t(seconds)
    low = fft_filter(rng.standard_normal(len(t)), 400, 2500)
    high = fft_filter(rng.standard_normal(len(t)), 2500, 11000)
    u = t / seconds
    return (low * (1 - u) + high * u) * u**2.2


def reverb(x: np.ndarray, seconds: float = 1.6, seed: int = 7) -> np.ndarray:
    """Convolution with decaying, darkening noise: a small bright room."""
    rng = np.random.default_rng(seed)
    t = _t(seconds)
    out = np.zeros_like(x)
    for ch in range(2):
        ir = rng.standard_normal(len(t)) * np.exp(-t / (seconds / 6.5))
        ir = fft_filter(ir, 200, 7000)
        ir[: int(0.012 * RATE)] = 0  # a little pre-delay
        ir /= np.sqrt(np.sum(ir**2))
        n = len(x) + len(ir)
        size = 1 << (n - 1).bit_length()
        out[:, ch] = np.fft.irfft(np.fft.rfft(x[:, ch], size) * np.fft.rfft(ir, size), size)[
            : len(x)
        ]
    return out


# The arrangement ---------------------------------------------------------------------


def render(
    duration: float,
    groove_at: float | None = None,
    outro_at: float | None = None,
    sections: list[float] | None = None,
) -> np.ndarray:
    """A stereo track of `duration` seconds (float, about -1..1). The drums come in at
    `groove_at` and leave at `outro_at` (both snapped to bars by bending the tempo). At
    each time in `sections` (a chapter, say) the arrangement changes, with a swell and a
    cymbal to mark it, so a long video doesn't loop one phrase."""
    bpm = 118.0
    if groove_at:
        bars = max(1, round(groove_at * bpm / 240))
        bpm = min(128.0, max(108.0, bars * 240 / groove_at))
    beat = 60 / bpm
    bar = 4 * beat
    total_bars = math.ceil(duration / bar) + 1
    groove_bar = round(groove_at / bar) if groove_at else 2
    outro_bar = round(outro_at / bar) if outro_at else total_bars - 2
    final_bar = max(outro_bar + 1, math.floor((duration - 2.5) / bar))
    marks = sorted(
        {round(t / bar) for t in (sections or []) if groove_bar < round(t / bar) < outro_bar}
    )

    n = int((duration + 2) * RATE)
    keys = np.zeros((n, 2))
    arp = np.zeros((n, 2))
    pads = np.zeros((n, 2))
    low = np.zeros((n, 2))
    drums = np.zeros((n, 2))
    duck = np.ones(n)

    k, c, hc, ho, sh, cr = kick(), clap(), hat(), hat(True), shaker(), crash()
    rng = np.random.default_rng(11)
    for b in range(total_bars):
        t0 = b * bar
        if t0 >= duration:
            break
        section = sum(1 for m in marks if m <= b)
        since = b - max([m for m in marks if m <= b], default=0)  # bars into this section
        progression = CHORDS_B if section % 2 else CHORDS
        root, notes = progression[since % 4] if b < final_bar else FINAL
        groove = groove_bar <= b < outro_bar
        if b + 1 in marks:  # swell into the next section
            add(drums, riser(bar), t0, 0.22)
        if b in marks:
            add(drums, cr, t0, 0.2, pan=-0.2)
        if b >= final_bar:  # the last chord rings out
            for note in notes:
                add(keys, epiano(note, 2.6, 0.8), t0, 0.16)
            add(pads, pad(notes, 2.4), t0, 0.5)
            add(low, bass(root, 1.6), t0, 0.35)
            break
        # Electric piano: syncopated stabs (1, the "and" of 2, 4), and a held chord early on.
        hits = [(0, 1.2, 1.0), (1.5, 0.35, 0.8), (3, 0.6, 0.85)] if groove else [(0, 3.5, 0.9)]
        for at, length, vel in hits:
            for i, note in enumerate(notes):
                strum = i * 0.008
                add(
                    keys,
                    epiano(note, length * beat, vel * rng.uniform(0.9, 1.0)),
                    t0 + at * beat + strum,
                    0.13,
                )
        # Plucked arpeggio, an octave up, in eighths.
        patterns = ([0, 2, 1, 3, 2, 1, 3, 2], [0, 1, 2, 3, 2, 3, 1, 2], [3, 2, 0, 2, 1, 2, 0, 1])
        order = patterns[(section + (since % 8 >= 4)) % 3]
        for i, idx in enumerate(order):
            note = notes[idx] + 12 + (12 if (since % 8 >= 4 and i in (3, 6)) else 0)
            vel = (1.0 if i % 2 == 0 else 0.7) * (0.7 if not groove else 1.0)
            add(arp, pluck(note, vel), t0 + i * beat / 2, 0.11, pan=-0.35 if i % 2 else 0.35)
        add(pads, pad(notes, bar), t0, 0.35 if groove else 0.5)
        if not groove and b < groove_bar:
            continue
        if groove:
            for at, length, oct_ in [
                (0, 0.9, 0),
                (1.5, 0.45, 0),
                (2, 0.9, 0),
                (3, 0.45, 0),
                (3.5, 0.45, 12),
            ]:
                add(low, bass(root + oct_, length * beat), t0 + at * beat, 0.42)
            for q in range(4):
                add(drums, k, t0 + q * beat, 0.55)
                s = int((t0 + q * beat) * RATE)
                e = min(n, s + int(0.25 * RATE))
                if s < n:
                    tt = np.arange(e - s) / RATE
                    duck[s:e] = np.minimum(duck[s:e], 1 - 0.45 * np.exp(-tt / 0.09))
            for q in (1, 3):
                add(drums, c, t0 + q * beat, 0.35, pan=0.05)
            for q in range(4):
                add(drums, ho if (q == 3 and b % 2) else hc, t0 + (q + 0.5) * beat, 0.16, pan=0.3)
            for s16 in range(16):
                add(drums, sh, t0 + s16 * beat / 4, 0.05 if s16 % 2 else 0.08, pan=-0.4)
        else:  # just past the groove: a soft heartbeat while the end card settles
            add(drums, k, t0, 0.3)

    # Echoes on the arpeggio (a dotted eighth, ping-ponged).
    delay = int(0.75 * beat * RATE)
    echo = np.zeros_like(arp)
    for i in range(1, 4):
        shifted = np.zeros_like(arp)
        shifted[delay * i :] = arp[: -delay * i]
        echo[:, (i + 1) % 2] += shifted[:, (i + 1) % 2] * 0.45**i
        echo[:, i % 2] += shifted[:, i % 2] * 0.2**i
    arp = fft_filter(arp + echo, 180, 9000)
    pads = fft_filter(pads, 150, 2600) * duck[:, None]
    low = fft_filter(low, 30, 900) * (0.55 + 0.45 * duck[:, None])
    keys = fft_filter(keys, 120, 8000)

    dry = keys + arp + pads + low + drums
    wet = reverb(keys * 0.6 + arp * 0.8 + pads * 0.5 + drums * 0.08)
    mix = dry + 0.28 * wet
    mix = mix[: int(duration * RATE)]
    fade = int(1.8 * RATE)
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 2
    mix[: int(0.02 * RATE)] *= np.linspace(0, 1, int(0.02 * RATE))[:, None]
    mix = np.tanh(mix / np.max(np.abs(mix)) * 1.2) / np.tanh(1.2)
    return mix * 0.89


def write_wav(path: Path, audio: np.ndarray) -> None:
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(audio.shape[1] if audio.ndim == 2 else 1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 40.0
    out = HERE / "build" / "music-preview.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    write_wav(out, render(seconds, groove_at=6.0, outro_at=seconds - 5))
    print("Wrote", out)
