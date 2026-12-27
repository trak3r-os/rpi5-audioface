"""Procedural music for the overview film: a small light groove made with nothing but numpy.

A broken-chord pluck, a pad, a round bass, a soft kick with claps and hats, and a bell melody with a stereo echo. The
film says how full each bar is and when things happen on it: the display's knob clicks are heard on the beat, and the
music goes dull while the film's rig is muted. Nothing is sampled or downloaded, and the noise has a fixed seed, so the
result is the same on every build.

Public entry point: write_wav(path, seconds, cues), with cues as described in render().
"""
import wave
from functools import cache

import numpy as np

SR = 48000
BPM = 100.0
BEAT = 60.0 / BPM           # 0.6 s: 15 frames of the film
BAR = 4 * BEAT

# B minor, G, D and A, a bar each: (bass note, the notes of the chord) as MIDI numbers.
CHORDS = ((47, (62, 66, 69, 74)), (43, (62, 67, 71, 74)), (50, (62, 66, 69, 78)), (45, (61, 64, 69, 76)))
ARP = (0, 1, 2, 3, 2, 1, 3, 2)                # which note of the chord on each half beat
# The melody, two bars at a time: (beat, note, beats it lasts).
PHRASES = (((0, 78, 1.5), (1.5, 76, 0.5), (2, 74, 1), (3, 71, 1), (4, 74, 1.5), (5.5, 76, 0.5), (6, 74, 2)),
           ((0, 69, 1), (1, 74, 1), (2, 78, 1.5), (3.5, 81, 0.5), (4, 76, 2.5), (6.5, 73, 0.5), (7, 76, 1)),
           ((0, 78, 1), (1, 81, 1), (2, 78, 1), (3, 76, 1), (4, 74, 1.5), (5.5, 71, 0.5), (6, 74, 2)),
           ((0, 78, 1.5), (1.5, 76, 0.5), (2, 74, 2), (4, 73, 1.5), (5.5, 74, 0.5), (6, 76, 2)))


def hz(note):
    return 440.0 * 2.0 ** ((note - 69) / 12.0)


def clock(seconds):
    return np.arange(int(seconds * SR)) / SR


def put(buf, start, sig, gain=1.0, pan=0.0):
    i = int(round(start * SR))
    if i >= buf.shape[1] or i < 0:
        return
    n = min(len(sig), buf.shape[1] - i)
    buf[0, i:i + n] += sig[:n] * gain * np.cos((pan + 1) * np.pi / 4)
    buf[1, i:i + n] += sig[:n] * gain * np.sin((pan + 1) * np.pi / 4)


@cache
def pluck(note):
    """A string-like note whose upper harmonics die first."""
    t, f = clock(0.9), hz(note)
    s = sum(np.sin(2 * np.pi * f * h * t + h) / h * np.exp(-t * (3.5 + 2.6 * h)) for h in range(1, 9))
    return s * np.minimum(1.0, t / 0.003)


@cache
def bass(note, dur):
    t, f = clock(dur + 0.08), hz(note)
    s = np.sin(2 * np.pi * f * t) + 0.7 * np.sin(4 * np.pi * f * t) * np.exp(-t * 4) + \
        0.4 * np.sin(6 * np.pi * f * t) * np.exp(-t * 7)
    return s * np.exp(-t * 1.6) * np.minimum(1.0, t / 0.006) * np.minimum(1.0, np.maximum(0.0, dur + 0.08 - t) / 0.08)


@cache
def pad(notes, dur):
    t = clock(dur + 0.5)
    s = sum(np.sin(2 * np.pi * hz(n) * d * h * t + n * h) / h ** 1.7
            for n in notes for d in (0.9965, 1.0035) for h in (1, 2, 3))
    return s / len(notes) * np.minimum(1.0, t / 0.35) * np.minimum(1.0, (dur + 0.5 - t) / 0.5)


@cache
def bell(note, dur):
    t, f = clock(dur + 0.9), hz(note)
    s = np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 2.005 * t) * np.exp(-t * 5) + \
        0.16 * np.sin(2 * np.pi * f * 3.98 * t) * np.exp(-t * 12)
    return s * np.exp(-t * 2.6) * np.minimum(1.0, t / 0.006)


def kick():
    t = clock(0.3)
    f = 46 + 95 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 10)


def hat(rng, dur=0.07):
    n = np.diff(rng.standard_normal(int(dur * SR)), prepend=0.0)
    return n * np.exp(-np.arange(len(n)) / SR * 75)


def clap(rng, dur=0.18):
    t = clock(dur)
    n = rng.standard_normal(len(t))
    n = n - np.convolve(n, np.ones(9) / 9, "same")
    return n * (np.exp(-t * 26) + 0.6 * np.exp(-np.abs(t - 0.012) * 300))


def click(event):
    """What a touch of the panel sounds like: a detent, the encoder's switch or the BACK button."""
    t = clock(0.06)
    if event in ("cw", "ccw"):
        return np.sin(2 * np.pi * 2300 * t) * np.exp(-t * 330) + 0.5 * np.sin(2 * np.pi * 3900 * t) * np.exp(-t * 480)
    f = 900 if event == "back" else 620
    return 1.5 * np.sin(2 * np.pi * f * t) * np.exp(-t * 130) + 0.7 * np.sin(2 * np.pi * f * 3.1 * t) * np.exp(-t * 320)


def echo(buf, delay, fb=0.38, wet=0.34, taps=4):
    out, d = buf.copy(), int(delay * SR)
    for k in range(1, taps + 1):
        a, b = (1, 0) if k % 2 else (0, 1)                       # from side to side
        out[0, d * k:] += buf[a, :-d * k] * wet * fb ** (k - 1)
        out[1, d * k:] += buf[b, :-d * k] * wet * fb ** (k - 1)
    return out


def filtered(buf, response):
    """The buffer through a filter given as the gain at each frequency."""
    size = 1 << int(np.ceil(np.log2(buf.shape[1] + SR)))
    return np.fft.irfft(np.fft.rfft(buf, size) * response(np.fft.rfftfreq(size, 1 / SR)), size)[:, :buf.shape[1]]


def room(buf, rng, tail=1.3, wet=0.10):
    n = int(tail * SR)
    ir = rng.standard_normal((2, n)) * np.exp(-np.arange(n) / SR * 4.2)
    ir[:, :int(0.014 * SR)] = 0
    ir /= np.sqrt((ir ** 2).sum(axis=1, keepdims=True))
    size = 1 << int(np.ceil(np.log2(buf.shape[1] + n)))
    return buf + wet * np.fft.irfft(np.fft.rfft(buf, size) * np.fft.rfft(ir, size), size)[:, :buf.shape[1]]


def render(seconds, cues):
    """`cues`: "bars", how full each bar is (1 chords, 2 and bass, 3 and drums, 4 and melody); "touches", [(seconds, a
    touch of the panel)]; "dull", (from, to) in seconds."""
    rng = np.random.default_rng(7)
    size = int((seconds + 1) * SR)
    soft, low, drums, lead = (np.zeros((2, size)) for _ in range(4))
    bars, beat_kick = cues["bars"], kick()
    for bar, full in enumerate(bars):
        t0, (root, chord), last = bar * BAR, CHORDS[bar % 4], bar == len(bars) - 1
        put(soft, t0, pad(chord[:3], BAR), 0.075, -0.3)
        put(soft, t0 + 0.012, pad(chord[1:], BAR), 0.075, 0.3)
        for k, n in enumerate(ARP[:1] if last else ARP):
            put(soft, t0 + k * BEAT / 2, pluck(chord[n]), 0.24 if k % 2 == 0 else 0.17, -0.25 if k % 2 else 0.25)
            if full >= 3 and k in (3, 6):
                put(soft, t0 + (k + 0.5) * BEAT / 2, pluck(chord[(n + 1) % 4] + 12), 0.10, 0.4)
        if last:
            put(low, t0, bass(root - 12, BAR), 0.2)
            put(lead, t0, bell(86, 2.0), 0.18)
            break
        if full >= 2:
            for b, up, dur in ((0, 0, 0.8), (1.5, 0, 0.4), (2, 12, 0.35), (2.5, 7, 0.4), (3.5, 0, 0.4)):
                put(low, t0 + b * BEAT, bass(root + up - 12, dur * BEAT * 1.4), 0.15 if b == 0 else 0.115)
            for b in range(4):
                put(drums, t0 + b * BEAT, beat_kick, 0.23)
        if full >= 3:
            for b in range(4):
                put(drums, t0 + (b + 0.5) * BEAT, hat(rng), 0.11, 0.25)
                put(drums, t0 + (b + 0.25) * BEAT, hat(rng, 0.03), 0.04, -0.3)
                put(drums, t0 + (b + 0.75) * BEAT, hat(rng, 0.03), 0.05, -0.3)
                if b % 2:
                    put(drums, t0 + b * BEAT, clap(rng), 0.12, 0.05)
        if full >= 4 and bar % 2 == 0:
            for b, note, dur in PHRASES[bar // 2 % 4]:
                if bars[min(bar + int(b // 4), len(bars) - 1)] >= 4:
                    put(lead, t0 + b * BEAT, bell(note, dur * BEAT), 0.18, 0.1)
    # the chords make room for the kick
    t = np.arange(size) / SR
    drummed = np.repeat(np.array([full >= 2 for full in bars] + [False] * 4, float), round(BAR * SR))[:size]
    soft *= 1 - 0.3 * drummed * np.exp(-(t % BEAT) * 8)
    mixed = room(soft + low * 0.9 + echo(lead, BEAT * 0.75), rng) + drums
    mixed = filtered(mixed, lambda f: 1 / np.sqrt(1 + (32 / np.maximum(f, 1)) ** 4))
    a, b = cues["dull"]
    muffled = 0.6 * filtered(mixed, lambda f: 1 / np.sqrt(1 + (f / 330) ** 6))
    away = np.clip((t - a) / 0.3, 0, 1) * np.clip((b - t) / 0.03 + 1, 0, 1)
    mixed = mixed * (1 - away) + muffled * away
    for when, event in cues["touches"]:
        put(mixed, when, click(event), 0.075, 0.2)
    mixed = mixed[:, :int(seconds * SR)]
    t = t[:mixed.shape[1]]
    mixed *= np.minimum(1.0, t / 0.05) * np.minimum(1.0, np.maximum(0.0, seconds - t) / 1.2)
    loud = np.sqrt(np.mean(mixed ** 2))
    return 0.8 * np.tanh(mixed * (0.125 / loud) / 0.8)           # about -18 dBFS on average, peaks rounded below -2


def write_wav(path, seconds, cues):
    pcm = (np.clip(render(seconds, cues).T, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
