#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The display as a graph of its own screens, for the working panel of the web page (tools/build-manual.py).

It runs the real interface (bridge/rpi-audio-ui) against a made-up rig, turns and presses everything that can be
turned and pressed, and keeps each picture and where each control leads. The page then only follows the graph: what one
sees there is what the OLED shows, pixel by pixel, and it needs neither a Pi nor Python.

To keep the graph small, each place of Home has a rig of its own that remembers only its own changes (the page keeps
where each one was left), a level or a setting keeps only the last one, and what would change the whole rig (the audio
mode, a host setup, a network connection) leads to LIMIT, where the page says that the demo stops there.

    tools/ui-demo.py      prints the size of the graph"""

import base64
import copy
import json
import math
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge" / "rpi-audio-ui"))
import render  # noqa: E402
import sh1106  # noqa: E402
import ui  # noqa: E402
import views  # noqa: E402

LIMIT, LIVE, PLACE = -1, -2, -10     # where an event leads besides a node: nowhere, the live screen, place N (-10 - N)
HOME, REST = 1, 2                    # kinds of node: the carousel and the live screen; 0 is any other
EVENTS = ("cw", "ccw", "push", "back")
TROUBLE = "trouble"                  # a rig that is silent, to find out why
PHASES = 8                           # pictures in the loop of a screen with meters
HOST_CHANNELS = 8
MIXER, SYNTH, KEYS, DAC, HOST = "usb-mixer", "usb-synth", "usb-keys", "local-dac", "usb-host"
# The connections that can be plugged and unplugged: (source, destination, source pair, destination pair).
CABLES = ((MIXER, DAC, 1, 1), (SYNTH, DAC, 1, 1), (MIXER, HOST, 1, 2), (SYNTH, HOST, 1, 3))
START = {"routes": [CABLES[0], CABLES[1], CABLES[2]], "midi": [(KEYS + "/0", SYNTH + "/0")], "strip": None,
         "stream": None, "pref": None, "scene": 1, "saved": {"1": "Live set", "3": "Practice"}, "muted": False}
STRIPS = {(MIXER, "in"): 65, (SYNTH, "in"): 80, (DAC, "out"): 100, (HOST, "out"): 100}
HARDWARE = {
    "wifi": {"state": "up", "signal": 88, "name": "Studio WiFi", "ip": "192.0.2.34"}, "usb_state": "configured",
    "machine": {"cpu_pct": 9, "memory_pct": 21, "temperature": 49.0, "uptime": 9000},
    "pcm": {"dac/out": {"buffer_size": 384, "period_size": 128, "rate": 48000, "state": "RUNNING"}},
    "devices": []}


def strip(state, key):
    """(level, muted) of a mixer strip: only the last one that was changed differs from the start."""
    changed = state["strip"]
    level, muted = changed[1:] if changed and tuple(changed[0]) == key else (STRIPS[key], False)
    return level, muted or state["muted"] and key == (DAC, "out")


def status(state):
    """What the service would publish for this rig."""
    def side(key, channels, **extra):
        level, muted = strip(state, key)
        return {"channels": channels, "level": level, "muted": muted, "running": True, "rate": 48000, **extra}
    routes = [{"src": a, "dst": b, "src_pair": p, "dst_pair": q, "waiting": None}
              for a, b, p, q in [*state["routes"], (HOST, DAC, 1, 1)]]
    usb = {MIXER: ("1-1", 12), SYNTH: ("3-1", 480), KEYS: ("3-2", 12)}
    usb = {i: {"bus": int(port[0]), "port": port, "speed": speed, "by_port": False}
           for i, (port, speed) in usb.items()}
    stream = state["stream"] or [None, None, None]
    streams = {i: stream[1:] if stream[0] == i else [False, 80] for i in ("network-rtp", "network-link")}
    outputs = [{"identity": i, "name": n, "protocol": p, "channels": c, "enabled": not strip(state, (i, "out"))[1],
                "state": "active", "level": strip(state, (i, "out"))[0]}
               for i, n, p, c in ((DAC, "pHAT DAC", "I2S", 2), (HOST, "USB host", "USB", HOST_CHANNELS))]
    streamed = ("network-rtp", "Network RTP", "RTP/PCM"), ("network-link", "Link Audio", "Link Audio")
    outputs += [{"identity": i, "name": n, "protocol": p, "channels": 2, "enabled": streams[i][0],
                 "state": "sending" if streams[i][0] else "disabled", "level": streams[i][1]} for i, n, p in streamed]
    ready = {"state": "ready", "issues": []}
    return {
        "version": "demo", "engine_mode": "hub", "hub": {"card": "dac", "channels": 2, "rate": 48000},
        "jack_ready": True, "feeder": "jack", "gadget_channels": HOST_CHANNELS, "host_capture_rate": 44100,
        "host_playback_rate": 44100, "engine": {"rate": 48000, "period": 128, "periods": 3},
        "devices": [
            {"identity": MIXER, "card": "CODEC", "name": "Mixer", "usb": usb[MIXER],
             "in": side((MIXER, "in"), 2, start=3, fs_load=196)},
            {"identity": SYNTH, "card": "Synth", "name": "Synth", "usb": usb[SYNTH],
             "in": side((SYNTH, "in"), 2, start=5)},
            {"identity": DAC, "card": "dac", "name": "pHAT DAC", "local": True,
             "out": {"channels": 2, "running": True, "fixed_level": True, "rate": 48000,
                     "muted": strip(state, (DAC, "out"))[1]}},
            {"identity": HOST, "name": "USB host", "virtual": True,
             "in": {"channels": HOST_CHANNELS, "running": True, "rate": 44100},
             "out": {"channels": HOST_CHANNELS, "running": True, "rate": 44100, "fixed_level": True}},
            *({"identity": o["identity"], "name": o["name"], "virtual": True,
               "out": {"channels": 2, "running": o["enabled"], "fixed_level": True, "muted": not o["enabled"]}}
              for o in outputs[2:])],
        "routes": routes, "outputs": outputs, "usb_latency": {"selected": "low", "pending": False},
        "usb_ports": [{"port": "1-1", "bus": 1, "fs_load": 196, "fs_demand": 196, "fs_budget": 1099},
                      {"port": "3-1", "bus": 3, "fs_load": 0, "fs_demand": 0, "fs_budget": 1099}],
        "midi": {"host_connected": True, "ports": 8,
                 "endpoints": [{"endpoint": KEYS + "/0", "port": 2}, {"endpoint": SYNTH + "/0", "port": 3}]},
        "midi_ports": [{"identity": KEYS, "name": "Keys", "port": 0, "in": True, "out": False},
                       {"identity": SYNTH, "name": "Synth", "port": 0, "in": True, "out": True}],
        "midi_routes": [{"src": a, "dst": b, "waiting": None} for a, b in state["midi"]],
        "presets": [{"slot": int(slot), "name": name, "saved": "x"} for slot, name in sorted(state["saved"].items())],
        "active_scene": {"slot": state["scene"], "name": state["saved"][str(state["scene"])], "modified": False},
        "host_profiles": ["studio", "stage"], "host_profile": "studio", "host_profile_selection": "studio",
        "profile_readiness": ready, "host_profile_details": {
            "default": {"origin": "configuration", "kind": "reservations"},
            "studio": {"origin": "user", "kind": "snapshot", "readiness": ready},
            "stage": {"origin": "user", "kind": "preset", "preset": 3, "preset_available": True, "readiness": ready}},
        "host_map": {
            "inputs": [{"first": 1, "last": 2, "state": "free", "ends": []},
                       {"first": 3, "last": 4, "state": "routed", "ends": [{"name": "Mixer"}]},
                       {"first": 5, "last": HOST_CHANNELS, "state": "free", "ends": []}],
            "outputs": [{"first": 1, "last": 2, "state": "routed", "ends": [{"name": "pHAT DAC"}]},
                        {"first": 3, "last": HOST_CHANNELS, "state": "free", "ends": []}],
            "midi": {"cables": [{"cable": 1, "state": "control"}, {"cable": 2, "state": "device", "name": "Keys"},
                                {"cable": 3, "state": "device", "name": "Synth"},
                                {"cable": 4, "last": 8, "state": "free"}]}},
        "session": {"started": "2026-01-01 12:00:00", "monitor_available": True, "counters": {},
                    "monitor": {"dsp_load": 6.5},
                    "events": [{"id": 1, "time": "2026-01-01 12:04:00", "kind": "devices", "count": 1,
                                "detail": "Synth: plugged in", "severity": "info"}]}}


def apply(state, command):
    """The rig after a command, or None for what the demo does not follow."""
    words, state = command.split(), copy.deepcopy(state)
    if words[0] in ("route", "unroute"):
        cable = (words[1], words[2], *(int(w.split("=")[1]) for w in words[3:]))
        if cable not in CABLES:
            return None
        state["routes"] = [c for c in CABLES if (c in state["routes"] if c != cable else words[0] == "route")]
    elif words[0] in ("midiroute", "midiunroute"):
        state["midi"] = [tuple(words[1:3])] if words[0] == "midiroute" else []
    elif words[0] in ("volume", "mute") or words[0] == "output" and words[1] in (DAC, HOST):
        side = "out" if words[0] == "output" else words[2]
        level, muted = strip(state, (words[1], side))
        state["muted"] = False
        if words[-1].isdigit():
            level = int(words[-1])
        else:
            muted = words[-1] == ("off" if words[0] == "output" else "on")
        same = (level, muted) == (STRIPS[(words[1], side)], False)
        state["strip"] = None if same else [(words[1], side), level, muted]
    elif words[0] == "output":
        on, level = state["stream"][1:] if state["stream"] and state["stream"][0] == words[1] else (False, 80)
        on, level = (on, int(words[-1])) if words[-1].isdigit() else (words[-1] == "on", level)
        state["stream"] = [words[1], on, level] if (on, level) != (False, 80) else None
    elif words[:2] == ["preset", "load"]:
        state["scene"] = int(words[2])
    elif words[:2] == ["preset", "save"]:
        slot, first = words[2], START["saved"]
        state["saved"] = {**first, **({slot: " ".join(words[3:]) or state["saved"][slot]} if slot not in first else {})}
        state["scene"] = int(slot)
    elif words[0] == "ui" and words[1] not in ("flip", "invert_encoder"):
        state["pref"] = words[1:]
    else:
        return None
    return state


def preferences(state):
    """The Display screen's values."""
    prefs = dict(ui.PREFS)
    if state["pref"]:
        key, value = state["pref"]
        prefs[key] = value if key == "saver_style" else int(float(value))
    return prefs


def levels(state, phase):
    """Peaks of a loop of music: they follow the levels and the mutes, and go only where there is a cable."""
    def wave(rate, offset, low, high):
        return low + (high - low) * abs(math.sin(math.pi * rate * (phase + offset) / PHASES))

    def through(key, value):
        level, muted = strip(state, key)
        return 0.0 if muted else value * level / 100
    source = {MIXER: through((MIXER, "in"), wave(2, 0.4, 0.12, 0.75)),
              SYNTH: through((SYNTH, "in"), wave(1, 2, 0.08, 0.6))}
    host = wave(3, 1, 0.05, 0.2)
    dac = max([host, *(source[c[0]] for c in state["routes"] if c[1] == DAC)])
    usb = max([0.0, *(source[c[0]] for c in state["routes"] if c[1] == HOST)])
    dac, usb = through((DAC, "out"), dac), through((HOST, "out"), usb)
    return {"in": max(host, *source.values()), "out": max(dac, usb), "p0": source[MIXER], "p1": source[SYNTH],
            "p2": dac, "p3": host, "p4": usb, "p5": 0.0, "p6": 0.0, "_rate": 48000, "_period": 128, "_dsp_load": 6.5}


def chosen(view):
    """What a press would act on, as text: how a tour finds its way."""
    if isinstance(view, views.Home):
        return view.name
    if isinstance(view, views.Cable):
        return view.target
    if isinstance(view, views.Patch):
        return view.sources[view.cursor] if view.sources else ""
    if isinstance(view, views.Choice):
        return view.buttons[view.chosen]
    if isinstance(view, views.Mixer):
        return view.strips[view.cursor].name
    if isinstance(view, views.Scenes):
        return str(view.cursor + 1)
    return view.items[view.cursor].label if isinstance(view, views.List) and view.items else ""


def signature(face, state):
    """What tells two moments of the interface apart."""
    stack = [(type(s).__name__, [(k, repr(v)) for k, v in vars(s).items() if k not in ("listed", "answers", "mark")])
             for s in face.stack]
    return repr((stack, face.message, state))


def settle(place, face, state):
    """Leaving a screen of settings forgets the one that was changed there: kept, it would double every other screen."""
    open_screens = {type(s) for s in face.stack}
    state = dict(state)
    if ui.Settings not in open_screens:
        state["pref"] = None
    if ui.NetworkOutput not in open_screens:
        state["stream"] = None
    if place == TROUBLE and state["strip"] and ui.Level not in open_screens:
        state["muted"], state["strip"] = state["strip"][2], None      # only whether it is still silent matters
    return state


def moved(face):
    """A copy that can be handled without touching the original."""
    after = copy.copy(face)
    after.stack, after.overlay = copy.deepcopy(face.stack), {}
    return after


class Graph:
    """nodes[n] = [loop shown, where a turn right, a turn left, a push and BACK lead, where it goes by itself]"""

    def __init__(self):
        self.frames, self.pictures = [], {}      # the bitmaps in order, and the number of each
        self.clips, self.clip_numbers = [], {}   # the pictures of a screen: one, or a loop when it has meters
        self.nodes, self.numbers = [], {}
        self.texts, self.names, self.kinds = [], [], []     # a loop in words; what a push acts on; a node's kind
        self.silent = []                         # the nodes of the carousel whose rig has its main output muted
        self.drawn, self.published = {}, {}      # what was already worked out: frame -> number, rig -> status

    def status(self, state):
        key = repr(state)
        if key not in self.published:
            self.published[key] = status(state)
        return self.published[key]

    def picture(self, frame):
        key = repr(frame)
        if key not in self.drawn:
            bitmap = b"".join(bytes(page) for page in render.draw(sh1106.Canvas(), frame).pages)
            if bitmap not in self.pictures:
                self.pictures[bitmap] = len(self.frames)
                self.frames.append(bitmap)
            self.drawn[key] = self.pictures[bitmap]
        return self.drawn[key]

    def clip(self, face, state):
        """(number of the loop of pictures that a moment shows, its last frame)"""
        found = []
        for phase in range(PHASES if face.screen.meters else 1):
            face.levels = levels(state, phase)
            frame = face.render(self.status(state), 0.0)
            found.append(self.picture(frame))
        found = tuple(found[:1] if len(set(found)) == 1 else found)
        if found not in self.clip_numbers:
            self.clip_numbers[found] = len(self.clips)
            self.clips.append(found)
            self.texts.append(". ".join(line.strip(" >") for line in views.plain(frame) if line.strip(" >")))
        return self.clip_numbers[found], frame

    def node(self, place, face, state):
        """(number, whether it is new) of a moment."""
        key = (place, signature(face, state))
        if key in self.numbers:
            return self.numbers[key], False
        clip, frame = self.clip(face, state)
        settled = (place, signature(face, state))     # drawing puts the cursor of a list on its row
        if settled in self.numbers:
            self.numbers[key] = self.numbers[settled]
            return self.numbers[key], False
        self.numbers[key] = self.numbers[settled] = len(self.nodes)
        self.nodes.append([clip, LIMIT, LIMIT, LIMIT, LIMIT, LIMIT])
        self.names.append(chosen(frame.view))
        self.kinds.append({ui.Home: HOME, ui.Live: REST}.get(type(face.screen), 0))
        if self.kinds[-1] == HOME and strip(state, (DAC, "out"))[1]:
            self.silent.append(self.numbers[key])
        return self.numbers[key], True

    def grow(self, place, face, state):
        """Adds everything that can be reached from here without leaving the place; returns the first node."""
        first = self.node(place, face, state)[0]
        queue = [(first, face, state)]

        def leads(after, now):
            gone = left(place, after, now)
            if gone is not None:
                return gone
            number, new = self.node(place, after, now)
            if new:
                queue.append((number, after, now))
            return number

        for number, face, state in queue:
            for n, event in enumerate(EVENTS, 1):
                self.nodes[number][n] = self.after(place, face, state, event, leads)
            if face.message:
                later = moved(face)
                later.message = ""
                self.nodes[number][5] = leads(later, state)
        return first

    def after(self, place, face, state, event, leads):
        """Where one event leads."""
        if isinstance(face.screen, ui.PowerWait):
            return LIVE                   # started again
        after, now = moved(face), state
        for command in after.handle(event, self.status(state), 0.0):
            now = now if command.startswith("system ") else apply(now, command)
            if now is None:
                return LIMIT
        after.overlay.clear()
        now = settle(place, after, now)
        after.prefs = preferences(now)
        return leads(after, now)


def left(place, face, state):
    """Where the interface is once it has left the place, else None. TROUBLE is left when its rig is as at the start."""
    solved = place == TROUBLE and state == START
    if isinstance(face.screen, ui.Live):
        return LIVE if solved else None
    if isinstance(face.screen, ui.Home):
        at = face.screen.places[face.screen.cursor or 0]
        here = at == "check" and not solved if place == TROUBLE else at == place
        return None if here else PLACE - ui.Home.places.index(at)
    return None


def interface(state, *screens):
    face = ui.UI(preferences(state))
    face.hardware = HARDWARE
    face.stack = [ui.Live(), *screens]
    return face


def home(place):
    screen = ui.Home()
    screen.cursor = ui.Home.places.index(place)
    return screen


def build(places=ui.Home.places):
    """(graph, where each part of it starts)"""
    graph, first, bounds = Graph(), [], []
    for place in ui.Home.places:
        bounds.append(len(graph.nodes))
        first.append(graph.grow(place, interface(START, home(place)), START) if place in places else LIMIT)
    bounds.append(len(graph.nodes))
    silent = {**START, "muted": True}
    trouble = graph.grow(TROUBLE, interface(silent), silent)
    muted = {**START, "strip": [(DAC, "out"), STRIPS[(DAC, "out")], True]}
    return graph, {
        "places": first, "bounds": bounds, "trouble": trouble, "silent": graph.silent,
        "muted": graph.numbers.get(("levels", signature(interface(muted, home("levels")), muted)), LIMIT)}


# What the page shows by itself: (name, whether the rig starts silent, steps). A step is (what the page says, what to
# do): "push", "back", or "to X" to turn until a push would act on X.
TOURS = (
    ("connect a source", False, (
        ("Turn or press once: Home opens on Audio.", "push"), ("Press: these are the sources.", "push"),
        ("Turn to the synth.", "to Synth"), ("Press: where should it go?", "push"),
        ("The USB host is your computer or sampler.", "to USB host"),
        ("Press: the cable goes in. The synth now arrives there.", "push"))),
    ("change a level", False, (
        ("Press once: Home opens.", "push"), ("Turn to Levels.", "to Levels"),
        ("Press: every input and output, with its level.", "push"), ("Turn to the mixer.", "to From Mixer"),
        ("Press to open it.", "push"), ("Turn: the level changes at once.", "ccw"), ("", "ccw"), ("", "ccw"),
        ("", "ccw"), ("Press to mute it.", "push"), ("And press again to unmute it.", "push"))),
    ("load a scene", False, (
        ("Press once: Home opens.", "push"), ("Turn to Scenes.", "to Scenes"),
        ("Press: eight pads. The filled ones are saved.", "push"), ("Turn to another one.", "to 3"),
        ("Press: load it, or save over it?", "push"), ("Press Load. The whole setup changes.", "push"))),
    ("find out why it is silent", True, (
        ("The live screen says what is wrong. Press.", "push"), ("Home opens on Check by itself.", "push"),
        ("The problem comes first. Press it.", "push"), ("It says what to do, and takes you there.", "push"),
        ("Press to unmute.", "push"), ("Back to the live screen: it plays again.", "back"), ("", "back"), ("", "back"),
        ("", "back"))))


def tour(graph, starts, silent, steps):
    """[[what the page says, event]] of a tour, found by turning the knob as a person would."""
    def go(at, event):
        to = graph.nodes[at][1 + EVENTS.index(event)]
        return starts["places"][PLACE - to] if to <= PLACE else to
    at, found = starts["trouble"] if silent else graph.nodes[starts["places"][0]][4], []
    for says, act in steps:
        events = [act]
        if act.startswith("to "):
            for turn in ("cw", "ccw"):
                events, there = [], at
                while graph.names[there] != act[3:] and len(events) < 12:
                    there = go(there, turn)
                    events.append(turn)
                if graph.names[there] == act[3:]:
                    break
            else:
                raise ValueError(f"{act}: not on this screen, which is on {graph.names[at]}")
        for event in events:
            found.append([says, event])
            at, says = go(at, event), ""
            if at < 0 and at != LIVE:
                raise ValueError(f"the demo stops at {act}")
    return found, at


def packed(graph, starts):
    """(bitmaps, the rest) for the page, each as base64 of its deflated bytes."""
    tours = [[name, silent, tour(graph, starts, silent, steps)[0]] for name, silent, steps in TOURS]
    rest = {"clips": graph.clips, "texts": graph.texts, "nodes": graph.nodes, "kinds": graph.kinds, "tours": tours,
            **starts}
    return tuple(base64.b64encode(zlib.compress(data, 9)).decode() for data in (
        b"".join(graph.frames), json.dumps(rest, separators=(",", ":"), ensure_ascii=False).encode()))


if __name__ == "__main__":
    made, first = build()
    print(f"{len(made.nodes)} moments, {len(made.frames)} pictures, {len(made.clips)} loops, "
          f"{sum(len(part) for part in packed(made, first)) / 1024:.0f} KB in the page")
