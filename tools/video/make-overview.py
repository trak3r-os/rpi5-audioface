#!/usr/bin/env python3
"""Render the rpi-audio overview film: animated scenes drawn frame by frame with Pillow, the project's own display
playing on them, a procedural music bed, and ffmpeg.

    python3 tools/video/make-overview.py                 # everything in out/video/: rpi-audio-overview.mp4 (1080p),
                                                         # -small.mp4 (720p), .webm, .jpg (poster) and .vtt (captions)
    python3 tools/video/make-overview.py --still 12.5 40 # PNGs of the film at those seconds, to check the layout
    python3 tools/video/make-overview.py --sheet 2       # a contact sheet with a picture every two seconds
    python3 tools/video/make-overview.py --site DIR      # also copies the files there as overview.mp4, .webm...

Needs Python 3 with Pillow and numpy, the DejaVu Sans Mono font and ffmpeg. No network, no Pi and nothing to download:
the gear is drawn in draw.py, the OLED is the real interface (screens.py runs bridge/rpi-audio-ui), the music comes from
music.py, and docs/img/panel-on-force.png is the only picture.
"""
import argparse
import math
import shutil
import subprocess
import sys
from functools import cache
from multiprocessing import Pool
from pathlib import Path as File

from PIL import Image, ImageDraw

HERE = File(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import music  # noqa: E402
import screens  # noqa: E402
from draw import (  # noqa: E402
    BERRY, BOARD, GLASS, GOLD, H, ICE, INK, LINE, METAL, NIGHT, PAPER, PI_USB, PI_USBC, QUIET, ROOT, ROSE, SPLIT_HOST,
    SPLIT_PI, SPLIT_POWER, TINT, W, WHITE, WINE, Cv, Path, across, active_cooler, bezier, card, dac, e_io, e_out,
    keyboard, laptop, lerp, mix, mixer, network, pads, panel, pedal, pi5, plug, seg, show, speaker, splitter, supply,
    synth, wire)

FPS = 25
BEAT = music.BEAT                      # 0.6 s: everything happens on the beat of the music
BAR = 4 * BEAT
OUT, NAME = ROOT / "out/video", "rpi-audio-overview"
LEFT = 110                             # where the headlines start


# ------------------------------------------------------------------------------------------------ what is said

def headline(c, t, words, t0=0.0, t1=None, x=LEFT, y=128, size=96, color=INK):
    """The one line that says what the scene shows. It rises in, and goes when it has an end."""
    p = e_out(seg(t, t0, t0 + 0.35))
    if t1 is not None:
        p = min(p, 1 - seg(t, t1 - 0.16, t1))
    if p > 0.01:
        with c.at(0, 22 * (1 - p), 1, p):
            c.text(x, y, words, size, color, True)


def under(c, t, words, t0=0.0, t1=None, x=LEFT + 3, y=206, size=54, color=QUIET):
    """The quieter line below it."""
    p = e_out(seg(t, t0, t0 + 0.35))
    if t1 is not None:
        p = min(p, 1 - seg(t, t1 - 0.16, t1))
    if p > 0.01:
        with c.at(0, 16 * (1 - p), 1, p):
            c.text(x, y, words, size, color)


def label(c, t, words, x, y, t0=0.0, size=46, color=INK, bold=True, anchor="ms"):
    p = e_out(seg(t, t0, t0 + 0.35))
    if p > 0:
        with c.at(0, 10 * (1 - p), 1, p):
            c.text(x, y, words, size, color, bold, anchor=anchor)


def beats(*events):
    """Touches written in beats, in seconds."""
    return [(b * BEAT, event) for b, event in events]


def touch(session, t):
    """How the panel moves at a moment: the knob's angle, how far it is pressed, and whether BACK is."""
    since, what = session.since(t, "push", "back")
    down = max(0.0, 1 - since / 0.24) if since > 0.05 else since / 0.05
    return {"angle": session.angle(t), "press": down * (what == "push"), "back": down * (what == "back")}


def hint(c, session, t, x, y, r):
    """What the hand does: an arrow round the knob for a turn, a ring for a push."""
    since, what = session.since(t, "cw", "ccw")
    a = 1 - seg(since, 0.18, 0.42)
    if a > 0:
        way = 1 if what == "cw" else -1
        a0, a1 = sorted((-90 - way * 34, -90 + way * 34))
        c.arc(x, y, r, a0, a1, mix(ICE, BOARD, a), 7)
        tip = math.radians(-90 + way * 36)
        tx, ty = x + (r - 3.5) * math.cos(tip), y + (r - 3.5) * math.sin(tip)
        ux, uy = -way * math.sin(tip), way * math.cos(tip)
        c.poly([(tx + ux * 17, ty + uy * 17), (tx - uy * 13, ty + ux * 13), (tx + uy * 13, ty - ux * 13)],
               mix(ICE, BOARD, a))
    since, _ = session.since(t, "push")
    p = seg(since, 0.0, 0.42)
    if 0 < p < 1:
        c.circle(x, y, r * (0.84 + 0.22 * e_out(p)), outline=mix(ICE, BOARD, 1 - p), w=7)


def played(c, session, t, x, y, s, bg):
    """The front panel at a moment of a session."""
    with c.at(x, y, s):
        panel(c, session.picture(t), bg=bg, **touch(session, t))
        hint(c, session, t, 282, -32, 104)


# ------------------------------------------------------------------------------------------------ the scenes

@cache
def resting(mode="hub"):
    """The live screen, for as long as any scene needs."""
    return screens.Session(4 * BAR, [], BEAT, mode=mode)


def s_open(c, t):
    """The box, and what it does."""
    live = resting()
    far = e_io(seg(t, 2.1, 3.0))
    with c.at(lerp(1396, 960, far), lerp(540, 600, far), lerp(1.2, 0.98, far)):
        # the gear waits outside the picture until the view opens
        g = far
        gear = ((mixer, -760, -240, 0.92), (synth, -760, 20, 0.86), (keyboard, -760, 250, 0.84))
        if g > 0.02:
            flow = seg(t, 3.5, 4.0)
            for k, (fn, x, y, s) in enumerate(gear):
                p = e_io(seg(t, 2.75 + 0.15 * k, 3.45 + 0.15 * k))
                wire(c, across((x + 150, y), (-396, -110 + 95 * k)), p, t, flow, WHITE, BERRY, 15)
            wire(c, across((396, 10), (552, 127)), e_io(seg(t, 3.0, 3.6)), t, flow, WHITE, BERRY, 26, both=True)
            for k, (fn, x, y, s) in enumerate(gear):
                show(c, fn, x, y, t, 2.6 + 0.15 * k, s)
            show(c, laptop, 742, 30, t, 2.9, 0.88, on=flow, since=3.5)
        panel(c, live.picture(t), bg=BERRY)
    if far < 0.3:
        with c.at(-160 * far, 0, 1, 1 - far / 0.3):
            c.text(LEFT, 262, "rpi-audio", 60, WHITE, True)
            for k, words in enumerate(("All your USB", "audio gear", "through one cable")):
                c.text(LEFT - 4, 452 + 116 * k, words, 100, WHITE, True)
    headline(c, t, "All your USB audio gear through one cable", 2.7, color=WHITE, y=150)


GEAR = ("Mixer", mixer, 0.86, 2), ("Guitar box", pedal, 0.96, 6), ("Synth", synth, 0.78, 2)


def s_slots(c, t):
    """Every device keeps its own channels."""
    headline(c, t, "Every device keeps its own channels")
    out, home = 8.4 * BEAT, 11.5 * BEAT
    away = e_io(seg(t, out, out + 0.35)) * (1 - e_io(seg(t, home, home + 0.35)))
    under(c, t, "Inside the box is a Raspberry Pi 5", 0.3, 3.5 * BEAT)
    under(c, t, "Your computer or sampler sees one interface, 26 in and 26 out", 3.5 * BEAT, 8 * BEAT)
    under(c, t, "Unplug one, and its channels wait for it", 8 * BEAT)
    px, py, host = 980, 560, (1600, 540)
    show(c, pi5, px, py, t, 0.1, -1.0)
    show(c, laptop, *host, t, 0.3, 0.98, on=seg(t, 1.6, 2.0), since=1.6)
    top = (px - PI_USBC[0], py - PI_USBC[1])
    wire(c, Path(bezier(top, (top[0] + 14, 190), (host[0] - 310, 660), (host[0] - 212, host[1] + 108), 60)),
         e_io(seg(t, 0.6, 1.2)), t, seg(t, 1.6, 2.0), both=True, w=24)
    first = 1
    for k, (name, fn, s, n) in enumerate(GEAR):
        y, t0 = 356 + 178 * k, 0.4 + 0.2 * k
        gone = away if k == 1 else 0.0
        on = seg(t, 1.6, 2.0) * (1 - seg(gone, 0.0, 0.2))
        port = px - PI_USB[0][0] - 8, py - PI_USB[2 - k][1]
        end = lerp(port[0], 600, gone), lerp(port[1], y + 14, gone)
        path, p = across((345, y), end), e_io(seg(t, t0 + 0.3, t0 + 0.9))
        wire(c, path, p, t, on)
        if p > 0.05:
            plug(c, *path.at(path.L * p), s=0.8)
        show(c, fn, 270, y, t, t0, s * 0.74, on=1.0)
        # the strip of channels below
        x0, step = LEFT, 65.4
        p = e_out(seg(t, 1.4 + 0.25 * k, 1.9 + 0.25 * k))
        if p > 0:
            xa, xb = x0 + (first - 1) * step, x0 + (first - 1 + n) * step - 6
            c.rect(xa, 850, lerp(xa, xb, p), 930, mix(BERRY, ROSE, 1 - gone), BERRY, r=10, w=4)
            c.text((xa + xb) / 2, 986, name, 42, mix(BERRY, PAPER, p), True, anchor="ms")
        for i in range(first, first + n):
            if p >= 1:
                c.text(x0 + (i - 0.5) * step - 3, 890, str(i), 38, mix(WHITE, BERRY, 1 - gone), True, anchor="mm")
        first += n
    p = e_out(seg(t, 1.2, 1.6))
    for i in range(first, 27):
        x = LEFT + (i - 1) * 65.4
        c.rect(x, 850, x + 59.4, 930, mix(TINT, PAPER, p), mix(LINE, PAPER, p), r=10)
        c.text(x + 29.7, 890, str(i), 38, mix("#a08c93", PAPER, p), anchor="mm")
    label(c, t, "IN on the host", LEFT, 820, 1.2, 42, QUIET, anchor="ls")


def s_midi(c, t):
    """Eight MIDI cables in the same plug."""
    headline(c, t, "MIDI goes through the same cable")
    under(c, t, "8 cables inside: one controls the Pi, seven are for your gear", 0.4)
    p = e_io(seg(t, 0.2, 0.9))
    c.rect(-20, 590, 560 * p, 690, "#2a2327", r=26)
    c.rect(-20, 602, 560 * p - 10, 622, "#4a3f44", r=8)
    for k in range(8):
        y0, y1 = 602 + k * 10.8, 330 + k * 88
        color, inside = (BERRY, WHITE) if k == 0 else (GOLD, NIGHT)
        path = Path([(540, y0), *bezier((600, y0), (860, y0), (820, y1), (1080, y1)), (1130, y1)])
        q = e_io(seg(t, 0.6 + 0.05 * k, 1.3 + 0.05 * k))
        way = -1 if k % 3 == 1 else 1
        wire(c, path, q, t + k * 0.13, seg(t, 1.4, 1.8), color, inside, 17, speed=way * 200)
        label(c, t, str(k + 1), 1166, y1 + 17, 1.1 + 0.05 * k, 52, BERRY if k == 0 else INK)
    c.rect(520 * p, 580, 560 * p, 700, METAL, r=8)
    label(c, t, "levels, mutes, scenes", 1230, 346, 1.5, 46, QUIET, False, "ls")
    if t > 1.6:
        a = e_out(seg(t, 1.6, 2.0))
        c.line([(1230, 400), (1230, 962)], mix(GOLD, PAPER, a), 7)
        show(c, keyboard, 1520, 560, t, 1.7, 1.12, shadow=(380, 130))
        show(c, synth, 1520, 810, t, 1.9, 1.1, shadow=(340, 200))


OUTPUTS = (("USB host", "computer or sampler"), ("Line output", "your speakers"), ("RTP", "stereo, on the network"),
           ("Link Audio", "for Ableton Link apps"))
MODES = (("All outputs", (1, 1, 1, 1), "Listen here and record there, at the same time"),
         ("USB host only", (1, 0, 0, 0), "Record and play over USB, on the host's clock"),
         ("DAC only", (0, 1, 1, 1), "No computer over USB: the Pi plays by itself"))


def s_outputs(c, t):
    """Where the sound goes in each audio mode."""
    headline(c, t, "Choose where the sound goes")
    n = min(int(t / BAR), 2)
    was, since = max(n - 1, 0), t - n * BAR
    turn = e_io(seg(since, 0.0, 0.25))
    x = LEFT
    for k, (name, _, means) in enumerate(MODES):
        w = c.tw(name, 48, True) + 68
        lit = turn if k == n else (1 - turn if k == was else 0.0)
        c.rect(x, 190, x + w, 272, mix(INK, PAPER, lit), INK, r=14, w=4)
        c.text(x + w / 2, 230, name, 48, mix(PAPER, INK, lit), True, anchor="mm")
        x += w + 24
        under(c, t, means, k * BAR, (k + 1) * BAR if k < 2 else None, y=1010, size=58, color=INK)
    show(c, mixer, 260, 440, t, 0.1, 0.8, shadow=(300, 220))
    show(c, synth, 260, 730, t, 0.2, 0.84, shadow=(340, 200))
    for k, y in enumerate((440, 730)):
        wire(c, across((372, y), (640, 545 + 90 * k)), e_io(seg(t, 0.3, 0.8)), t, seg(t, 0.8, 1.0))
    state = [lerp(MODES[was][1][k], MODES[n][1][k], turn) for k in range(4)]
    for k, (name, what) in enumerate(OUTPUTS):
        y, on = 370 + k * 160, state[k]
        wire(c, across((1060, 500 + 60 * k), (1306, y)), e_io(seg(t, 0.4, 0.9)), t, on, mix(BERRY, LINE, on))
        ink = mix(INK, "#b9a7ad", on)
        with c.at(1386, y):
            if k == 0:
                with c.at(0, 8, 0.36):
                    laptop(c, t, on)
            elif k == 1:
                with c.at(0, 0, 0.62):
                    speaker(c, t, on)
            else:
                with c.at(0, -4, 0.62):
                    network(c, t, on)
        label(c, t, name, 1484, y - 2, 0.3 + 0.06 * k, 50, ink, anchor="ls")
        label(c, t, what, 1484, y + 46, 0.3 + 0.06 * k, 40, mix(QUIET, "#b9a7ad", on), False, "ls")
    show(c, panel_small, 850, 590, t, 0.1, 0.53, mode=("hub", "host", "standalone")[n])


def panel_small(c, t, on=1.0, mode="hub"):
    panel(c, resting(mode).picture(t), bg=PAPER, shadow=0.35)


TOUR = beats((3, "cw"), *((3.8 + 0.8 * k, "cw") for k in range(7)),                       # Home, all the way round
             (11, "push"), (12.5, "cw"), (14, "push"), (15.5, "cw"), (17.5, "push"),      # the synth to the USB host
             (21, "back"), (21.5, "back"), (22.5, "cw"), (23.5, "push"), (24.5, "ccw"), (25.5, "push"),
             *((26.5 + 0.4 * k, "ccw") for k in range(6)), (30, "push"), (31.5, "push"),  # a level, and mute
             (33, "back"), (33.5, "back"), (34.5, "cw"), (35.5, "push"), (36.4, "cw"), (36.9, "cw"),
             (38, "push"), (39.5, "push"), (41.5, "back"), (42, "back"))                  # another scene


@cache
def tour():
    return screens.Session(11 * BAR, TOUR, BEAT)


UI_AT = 960, 622, 1.75


def s_tour(c, t):
    """The display, in one go: Home, a cable, a level and a scene."""
    session = tour()
    x0 = 960 - 398 * 1.75
    says = dict(x=x0, y=136, size=92, color=WHITE)
    headline(c, t, "The display shows what is playing", 0.0, 2.7 * BEAT, **says)
    headline(c, t, "One knob, seven places", 2.8 * BEAT, 10.6 * BEAT, **says)
    headline(c, t, "Connect a source", 10.7 * BEAT, 21.6 * BEAT, **says)
    headline(c, t, "Set a level, or mute it", 21.8 * BEAT, 33.6 * BEAT, **says)
    headline(c, t, "Load a whole setup", 33.8 * BEAT, None, **says)
    played(c, session, t, *UI_AT, NIGHT)
    state, right = session.state(t), 960 + 398 * 1.75
    if 13 * BEAT < t < 21.6 * BEAT:
        plugged = e_io(seg(t, 17.5 * BEAT, 17.5 * BEAT + 0.35))
        a = min(seg(t, 13 * BEAT, 13 * BEAT + 0.3), 1 - seg(t, 21.3 * BEAT, 21.6 * BEAT))
        with c.at(right - 210, 112, 1, a):
            wire(c, across((-70, 8), (lerp(-20, 74, plugged), 8)), 1.0, t, plugged, ROSE, WINE, 12)
            with c.at(-140, 0, 0.44):
                synth(c, t)
            with c.at(140, 4, 0.42):
                laptop(c, t, plugged, since=17.5 * BEAT)
    elif 25 * BEAT < t < 33.6 * BEAT:
        level, muted = screens.demo.strip(state, (screens.demo.SYNTH, "in"))
        a = min(seg(t, 25 * BEAT, 25 * BEAT + 0.3), 1 - seg(t, 33.3 * BEAT, 33.6 * BEAT))
        with c.at(right - 210, 112, 1, a):
            with c.at(-140, 0, 0.44):
                synth(c, t)
            amp = 0.0 if muted else (level / 100) ** 1.6 * 64
            c.line([(-40 + i * 4, 6 + amp * math.sin(i * 0.5 - t * 9) * math.sin(math.pi * i / 62)) for i in range(63)],
                   ROSE, 7)


TROUBLE = beats((3, "push"), (4.5, "push"), (6.5, "push"), (9, "push"), (12, "push"), (13.4, "back"), (13.8, "back"),
                (14.2, "back"))
FIXED = 12 * BEAT


@cache
def trouble():
    return screens.Session(4 * BAR, TROUBLE, BEAT, silent=True)


def s_trouble(c, t):
    """The Check place finds the muted output."""
    x0 = 960 - 398 * 1.75
    says = dict(x=x0, y=136, size=92, color=WHITE)
    headline(c, t, "No sound? It says why", 0.0, FIXED, **says)
    headline(c, t, "And it plays again", FIXED + 0.05, None, **says)
    played(c, trouble(), t, *UI_AT, BERRY)
    with c.at(960 + 398 * 1.75 - 130, 112, 0.8, seg(t, 0.2, 0.5)):
        speaker(c, t, seg(t, FIXED, FIXED + 0.2), WHITE)


def s_wall(c, t):
    """Many of its screens at once, all alive."""
    tiles = screens.wall(2 * BAR, BEAT)
    headline(c, t, "And a screen for the rest", color=WHITE, x=116)
    for n, tile in enumerate(tiles):
        p = e_out(seg(t, 0.05 + 0.04 * (n % 4 + n // 4), 0.5 + 0.04 * (n % 4 + n // 4)))
        x, y = 52 + (n % 4) * 460, 222 + (n // 4) * 274
        with c.at(x + 218, y + 120 + 60 * (1 - p), 1, p):
            c.rect(-226, -124, 226, 124, GLASS, "#4a3a40", r=9)
            c.pic(tile[min(round(t / screens.STEP), len(tile) - 1)], -208, -104, 416, smooth=False)


def s_build(c, t):
    """The parts, and how the splitter joins them."""
    two = 2 * BAR
    headline(c, t, "Build one from ready-made boards", 0, two)
    under(c, t, "The lower row is optional, and may need some soldering", 0.4, two)
    out = 1 - e_io(seg(t, two - 0.1, two + 0.35))
    parts = ((pi5, 300, 410, 0.88, "Raspberry Pi 5", (425, 280), {}),
             (cooler_alone, 720, 410, 0.94, "Fan", (234, 164), {}),
             (supply, 1030, 410, 1.1, "27 W supply", (150, 150), {}),
             (splitter, 1370, 410, 0.94, "USB-C splitter", (300, 170), {}),
             (card, 1710, 410, 1.3, "microSD card", (76, 104), {}),
             (dac, 400, 815, 1.12, "pHAT DAC", (325, 150), {}),
             (panel_small, 1190, 815, 0.62, "Display, knob and two buttons", None, {}))
    if out > 0.01:
        for k, (fn, x, y, s, name, shadow, extra) in enumerate(parts):
            t0 = 0.15 + k * BEAT / 2
            with c.at(0, -60 * (1 - out), 1, out):
                show(c, fn, x, y, t, t0, s, shadow=shadow if out > 0.99 else None, **extra)
                label(c, t, name, x, y + (185 if y < 600 else 205), t0 + 0.1, 46)
    if t > two:
        u = t - two
        headline(c, u, "A splitter carries power and data", 0.1)
        under(c, u, "The Pi has one USB-C socket for both", 0.5)
        flow, (sx, sy), pi = seg(u, 1.9, 2.3), (820, 700), (1440, 510)
        power, host, out = ((sx + 1.3 * x, sy + 1.3 * y) for x, y in (SPLIT_POWER, SPLIT_HOST, SPLIT_PI))
        wire(c, across((380, 430), power), e_io(seg(u, 0.8, 1.3)), u, flow, INK, GOLD, 16)
        wire(c, across((512, 912), host), e_io(seg(u, 1.0, 1.5)), u, flow, BERRY, WHITE, 22, both=True)
        up = pi[0] + PI_USBC[0] * 1.1, pi[1] + PI_USBC[1] * 1.1
        wire(c, Path(bezier(out, (up[0] - 60, out[1]), (up[0], out[1] + 40), up, 50)), e_io(seg(u, 1.2, 1.8)), u, flow,
             BERRY, WHITE, 22, both=True)
        show(c, supply, 300, 430, u, 0.1, 1.1, shadow=(150, 150))
        show(c, laptop, 330, 820, u, 0.2, 0.84, on=flow, since=1.9)
        show(c, splitter, sx, sy, u, 0.3, 1.3, shadow=(300, 170))
        show(c, pi5, *pi, u, 0.4, 1.1, cooler=True, shadow=(425, 280))
        label(c, u, "Supply", 300, 568, 0.4, 46)
        label(c, u, "Host", 330, 990, 0.4, 46)
        label(c, u, "Splitter", sx, 870, 0.5, 46)
        label(c, u, "The fan keeps it cool while a host streams", 1440, 990, 1.6, 46, QUIET, False)


def cooler_alone(c, t, on=1.0):
    with c.at(33, -10):
        active_cooler(c, t, on)


REPO = "github.com/trak3r-os/rpi5-audioface"
TERMINAL = ((0.2, "$", f"git clone https://{REPO}.git"), (1.15, "$", "cd rpi5-audioface"),
            (1.6, "$", "sudo ./install.sh --hat --network"), (2.5, "$", "sudo reboot"),
            (3.0, "$", "rpi-audiod doctor"), (3.6, "ok", "udc        1000480000.usb: configured"),
            (3.75, "ok", "service    rpi-audiod: active, enabled"), (3.9, "ok", "power      throttled=0x0"))


def s_install(c, t):
    """The commands of the guide."""
    headline(c, t, "One installer, then a check", color=WHITE)
    under(c, t, "On 64-bit Raspberry Pi OS", 0.3, color="#d8c6cc")
    p = e_out(seg(t, 0.0, 0.4))
    with c.at(0, 30 * (1 - p), 1, p):
        c.rect(LEFT, 262, 1810, 1000, "#0a0507", "#4a3a40", r=20)
    y = 352
    for t0, mark, words in TERMINAL:
        if t >= t0:
            fast = 1.0 if mark == "ok" else seg(t, t0, t0 + min(0.8, 0.014 * len(words)))
            c.text(LEFT + 44, y, mark, 42, GOLD if mark == "ok" else "#ff8fab", mono=True)
            c.text(LEFT + (134 if mark == "ok" else 94), y, words[:round(len(words) * fast)], 42,
                   ICE if mark == "ok" else WHITE, mono=True)
        y += 82


FIGURES = (("8.6 ms", "added by the Pi to a round trip", "from a laptop, as a median"),
           ("62 min", "with an Akai Force, a tracker", "and a mixer: no dropout counted"),
           ("53 °C", "at most in that hour, with a fan.", "Without one it reached 81 °C"))


def s_measured(c, t):
    headline(c, t, "Measured on a Raspberry Pi 5")
    for k, (number, one, two) in enumerate(FIGURES):
        t0, y = 0.25 + k * BEAT, 400 + k * 236
        p = e_out(seg(t, t0, t0 + 0.4))
        if p > 0:
            with c.at(-40 * (1 - p), 0, 1, p):
                c.text(LEFT - 4, y, number, 190, BERRY, True)
                c.text(840, y - 72, one, 58, INK)
                c.text(840, y - 2, two, 58, INK)
                if k:
                    c.rect(LEFT, y - 178, 1810, y - 175, LINE)


@cache
def shot():
    return Image.open(ROOT / "docs/img/panel-on-force.png").convert("RGB")


def s_force(c, t):
    """One host: what it sees, and two extras of its own."""
    quiet = "#d8c6cc"
    ends = 4 * BEAT, 10 * BEAT
    headline(c, t, "Example host: Akai Force", color=WHITE)
    under(c, t, "MPC sees one interface, 26 in and 26 out", 0.3, ends[0], color=quiet)
    under(c, t, "Optional: a panel for the hub, inside MPC", ends[0], ends[1], color=quiet)
    under(c, t, "Optional: an add-on keeps its own outputs playing", ends[1], None, color=quiet)
    a = 1 - e_io(seg(t, ends[0] - 0.1, ends[0] + 0.3))
    b = e_io(seg(t, ends[1] - 0.05, ends[1] + 0.35))
    if a > 0.01:
        with c.at(-500 * (1 - a), 0, 1, a):
            wire(c, across((800, 640), (1110, 640)), e_io(seg(t, 0.4, 0.9)), t, seg(t, 1.0, 1.3), ROSE, WINE, 26,
                 both=True)
            show(c, pads, 540, 640, t, 0.1, 1.2)
            show(c, panel_night, 1450, 640, t, 0.2, 0.86)
    mid = min(1 - a, 1 - b)
    if mid > 0.01:
        with c.at(960, 640 + 40 * (1 - mid), 1, mid):
            c.pic(shot().crop((0, 111, 1280, 738)), -716, -392, 1432, r=14)
            c.text(-712, 378, "Seen on a Force in October 2026. Not tried yet with MPC 3.11.", 44, quiet)
    if b > 0.01:
        with c.at(500 * (1 - b), 0, 1, b):
            on = seg(t, ends[1] + 0.8, ends[1] + 1.1)
            for k, x in enumerate((1130, 1560)):
                jack = 560 + 1.12 * (-180 + 44 * k), 690 - 1.12 * 270
                path = Path(bezier(jack, (jack[0], 230 - 40 * k), (x, 210 - 30 * k), (x, 500), 60))
                wire(c, path, e_io(seg(t, ends[1] + 0.3, ends[1] + 0.8)), t, on, ROSE, WINE, 13)
                with c.at(x, 660, 1.75):
                    speaker(c, t, on, ROSE)
            with c.at(560, 690, 1.12):
                pads(c, t, 1.0, jacks=seg(t, ends[1] + 0.2, ends[1] + 0.4))


def panel_night(c, t, on=1.0):
    panel(c, resting().picture(t), bg=NIGHT)


def s_end(c, t):
    c.text(LEFT, 262, "rpi-audio", 60, WHITE, True)
    headline(c, t, "Build yours", 0.0, x=LEFT - 4, y=452, size=140, color=WHITE)
    under(c, t, "o3chords.com/rpi-audio", 0.3, y=580, size=64, color=WHITE)
    under(c, t, "Free software, GPL-3.0-or-later", 0.6, y=700, size=46, color=ROSE)
    under(c, t, "Tested with a Linux laptop and an Akai Force", 0.6, y=1010, size=46, color=ROSE)
    with c.at(1396, 540, 1.2):
        panel(c, resting().picture(t), bg=BERRY)


# ------------------------------------------------------------------------------------------------ the film

# (scene, bars, paper, whether it pushes the one before away)
SCENES = ((s_open, 3, BERRY, False), (s_slots, 4, PAPER, True), (s_midi, 2, PAPER, False), (s_outputs, 3, PAPER, True),
          (s_tour, 11, NIGHT, True), (s_trouble, 4, BERRY, True), (s_wall, 2, NIGHT, True), (s_build, 4, PAPER, True),
          (s_install, 2, NIGHT, True), (s_measured, 2, PAPER, True), (s_force, 4, NIGHT, True), (s_end, 2, BERRY, True))
# The captions. The film has no voice: these say what it shows, from that beat of the scene on.
SAID = (
    (s_open, 0, "rpi-audio: all your USB audio gear through one cable."),
    (s_open, 5, "A mixer, a synth and a keyboard go into the box. One cable goes to the computer."),
    (s_slots, 0, "Every device keeps its own channels. Inside the box is a Raspberry Pi 5."),
    (s_slots, 3.5, "Your computer or sampler sees one interface, 26 in and 26 out."),
    (s_slots, 8, "Unplug one device, and its channels wait for it."),
    (s_midi, 0, "MIDI goes through the same cable. 8 cables inside: one controls the Pi, seven are for your gear."),
    (s_outputs, 0, "Choose where the sound goes. All outputs: listen here and record there, at the same time."),
    (s_outputs, 4, "USB host only: record and play over USB, on the host's clock."),
    (s_outputs, 8, "DAC only: no computer over USB, the Pi plays by itself."),
    (s_tour, 0, "The display shows what is playing."),
    (s_tour, 3, "Turn the knob to go round seven places: Audio, Levels, Scenes, MIDI, Check, System and Power."),
    (s_tour, 11, "Connect a source. In Audio, turn to the synth and press, then turn to the USB host."),
    (s_tour, 17.5, "Press: the cable goes in, and the synth is on channels 5 and 6."),
    (s_tour, 22, "Set a level. In Levels, turn to lower the synth. Press to mute it, and again to unmute it."),
    (s_tour, 34, "Load a whole setup. In Scenes, turn to another pad, press, and press Load."),
    (s_trouble, 0, "No sound, and the music goes dull. The live screen says why: the pHAT DAC is muted."),
    (s_trouble, 3, "Press: Check opens on the problem and leads to its level."),
    (s_trouble, 12, "Press to unmute, and it plays again."),
    (s_wall, 0, "And a screen for the rest: MIDI, signals, devices, network, audio mode and diagnostics."),
    (s_build, 0, "Build one from ready-made boards: a Raspberry Pi 5, a fan, a 27 W supply, a USB-C splitter "
                 "and a microSD card."),
    (s_build, 4, "Optional: a pHAT DAC, and a display with a knob and two buttons. These may need some soldering."),
    (s_build, 8, "A splitter carries power and data, because the Pi has one USB-C socket for both."),
    (s_install, 0, "On 64-bit Raspberry Pi OS: clone the repository, run the installer, restart, and let the "
                   "doctor check it."),
    (s_measured, 0, "Measured on a Raspberry Pi 5: 8.6 ms added to a round trip from a laptop, as a median."),
    (s_measured, 3, "62 minutes with an Akai Force, a tracker and a mixer: no dropout counted, and 53 °C at "
                    "most, with a fan."),
    (s_force, 0, "Example host: Akai Force. MPC sees one interface, 26 in and 26 out."),
    (s_force, 4, "Optional: a panel for the hub, inside MPC. Seen in October 2026, not tried yet with MPC 3.11."),
    (s_force, 10, "Optional: an add-on keeps the Force's own outputs playing."),
    (s_end, 0, "Build yours: o3chords.com/rpi-audio. Free software, GPL-3.0-or-later. "
               "Tested with a Linux laptop and an Akai Force."),
)
STARTS = [sum(s[1] for s in SCENES[:i]) * BAR for i in range(len(SCENES))]
TOTAL = sum(s[1] for s in SCENES) * BAR
SLIDE = 0.36                           # seconds that a new scene takes to push the old one away


def start(scene):
    return next(at for at, s in zip(STARTS, SCENES) if s[0] is scene)


def scene_frame(i, t):
    c = Cv(SCENES[i][2])
    SCENES[i][0](c, t)
    return c.done()


def frame_at(sec):
    i = max(k for k, s in enumerate(STARTS) if s <= sec + 1e-6)
    t = sec - STARTS[i]
    im = scene_frame(i, t)
    if SCENES[i][3] and t < SLIDE:
        p = e_io(t / SLIDE) ** 0.8
        old, x = scene_frame(i - 1, SCENES[i - 1][1] * BAR - 1e-4), round(W * (1 - p))
        whole = Image.new("RGB", (W, H))
        whole.paste(old, (round(-W * p * 0.35), 0))
        whole.paste(im, (x, 0))
        im = whole
    if sec > TOTAL - 0.5:
        im = Image.blend(im, Image.new("RGB", im.size, NIGHT), seg(sec, TOTAL - 0.5, TOTAL - 1 / FPS))
    return im


def render_job(n):
    return frame_at(n / FPS).tobytes()


# ------------------------------------------------------------------------------------------------ the files

# How full the music is in each bar of each scene: 1 chords, 2 with bass and kick, 3 with drums, 4 with the melody.
FULL = {s_open: (1, 2, 3), s_slots: (3, 3, 4, 4), s_midi: (4, 4), s_outputs: (3, 3, 3),
        s_tour: (1, 2, 3, 3, 3, 4, 4, 4, 4, 4, 4), s_trouble: (3, 3, 4, 4), s_wall: (4, 4), s_build: (2, 3, 4, 4),
        s_install: (3, 3), s_measured: (4, 4), s_force: (2, 3, 4, 4), s_end: (4, 1)}


def cues():
    """What the music follows: the touches, the time without sound, and how full each bar is."""
    a, b = start(s_tour), start(s_trouble)
    touches = [(a + t, e) for t, e in TOUR] + [(b + t, e) for t, e in TROUBLE]
    return {"touches": touches, "dull": (b, b + FIXED), "bars": [full for s in SCENES for full in FULL[s[0]]]}


def stamp(sec):
    return f"{int(sec // 3600):02d}:{int(sec // 60) % 60:02d}:{sec % 60:06.3f}"


def captions():
    """SAID as WebVTT."""
    said = [(start(scene) + beat * BEAT, words) for scene, beat, words in SAID]
    ends = [t for t, _ in said[1:]] + [TOTAL]
    rows = [f"{stamp(t)} --> {stamp(end - 0.05)}\n{words}" for (t, words), end in zip(said, ends)]
    return "WEBVTT\n\n" + "\n\n".join(rows) + "\n"


BT709 = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]


def h264(level, crf, most):
    """H.264 that phones, WebKit and old decoders take: Main profile, few reference frames, no 4:4:4."""
    return ["-c:v", "libx264", "-preset", "medium", "-profile:v", "main", "-level:v", level, "-refs", "3", "-bf", "2",
            "-crf", str(crf), "-maxrate", most, "-bufsize", most, "-g", "100", "-pix_fmt", "yuv420p", *BT709]


def encode(master, wav, cores):
    """All the frames, once, into a nearly lossless master that the published files are made from."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(wav), "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "6", *BT709, "-c:a", "pcm_s16le", str(master)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = round(TOTAL * FPS)
    with Pool(cores) as pool:
        for k, data in enumerate(pool.imap(render_job, range(n), chunksize=5)):
            proc.stdin.write(data)
            if k % 250 == 0:
                print(f"  frame {k}/{n}", flush=True)
    proc.stdin.close()
    if proc.wait():
        sys.exit("ffmpeg failed")


def publish(master, poster, cores):
    """The five files of the film, from the master."""
    base = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(master), "-threads", str(cores)]
    cut = ["-vf", "scale=1280:720:flags=lanczos"]
    aac, fast = ["-c:a", "aac", "-b:a", "160k", "-ar", "48000"], ["-movflags", "+faststart"]
    big, small, webm = (OUT / f"{NAME}{end}" for end in (".mp4", "-small.mp4", ".webm"))
    subprocess.check_call([*base, *h264("4.0", 18, "8M"), *aac, *fast, str(big)])
    subprocess.check_call([*base, *cut, *h264("3.1", 25, "3M"), "-c:a", "aac", "-b:a", "112k", *fast, str(small)])
    subprocess.check_call([*base, *cut, "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "34", "-row-mt", "1",
                           "-cpu-used", "2", "-g", "125", "-pix_fmt", "yuv420p", *BT709, "-c:a", "libopus",
                           "-b:a", "96k", str(webm)])
    frame_at(poster).save(OUT / f"{NAME}.jpg", quality=88, optimize=True, progressive=True)
    (OUT / f"{NAME}.vtt").write_text(captions(), encoding="utf-8")
    return [big, small, webm, OUT / f"{NAME}.jpg", OUT / f"{NAME}.vtt"]


def sheet(every, path):
    """Small pictures of the whole film, with their second."""
    times = [k * every for k in range(int(TOTAL / every) + 1)]
    with Pool(8) as pool:
        small = pool.map(thumb, times)
    wide = Image.new("RGB", (5 * 390, -(-len(small) // 5) * 244), "#777777")
    for k, (t, im) in enumerate(zip(times, small)):
        wide.paste(im, (k % 5 * 390 + 3, k // 5 * 244 + 3))
        ImageDraw.Draw(wide).text((k % 5 * 390 + 6, k // 5 * 244 + 222), f"{t:.1f} s", fill="white", font_size=18)
    wide.save(path)


def thumb(t):
    return frame_at(min(t, TOTAL - 0.6)).resize((384, 216), Image.Resampling.LANCZOS)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--still", type=float, nargs="+", metavar="S", help="write a PNG at each of these seconds and stop")
    ap.add_argument("--sheet", type=float, metavar="S",
                    help="write a contact sheet with a picture every S seconds and stop")
    ap.add_argument("--reuse", action="store_true", help="encode again from the last master, without drawing")
    ap.add_argument("--poster", type=float, default=1.32, metavar="S", help="the second of the film used as its poster")
    ap.add_argument("--site", type=File, metavar="DIR", help="also copy the files to DIR as overview.mp4 and so on")
    ap.add_argument("--cores", type=int, default=8)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.still or a.sheet:
        for t in a.still or ():
            frame_at(t).save(OUT / f"still-{t:07.2f}.png")
            print(OUT / f"still-{t:07.2f}.png")
        if a.sheet:
            sheet(a.sheet, OUT / "sheet.png")
            print(OUT / "sheet.png")
        return
    master = OUT / "master.mkv"
    if not a.reuse:
        music.write_wav(OUT / "music.wav", TOTAL, cues())
        encode(master, OUT / "music.wav", a.cores)
    made = publish(master, a.poster, a.cores)
    for path in made:
        print(f"{path}: {path.stat().st_size / 1e6:.2f} MB")
        if a.site:
            a.site.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, a.site / path.name.replace(NAME, "overview"))
    print(f"{TOTAL:.1f} s")


if __name__ == "__main__":
    main()
