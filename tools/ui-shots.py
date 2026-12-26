#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Draws every reachable screen of the small display (bridge/rpi-audio-ui) to PNG contact sheets, with the real
renderer and a made-up but realistic status: a Tracker, a mixer, a guitar box and a USB host. No hardware needed.

It walks the interface the way a user does (turn, press, back) and keeps one picture per screen, so it also
shows how many clicks away everything is. Commands are recorded, never run.

  tools/ui-shots.py OUTDIR [--tree DIR] [--scale N] [--depth N] [--only TEXT] [--status FILE]
  tools/ui-shots.py OUTDIR --tour        only tour.png: the main screens with a caption (docs/DISPLAY.md)"""

import argparse
import copy
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
LIT, DARK = (213, 245, 255), (2, 9, 13)
TOUR = (("Resting", ()), ("Home", ("",)), ("Audio: where each source goes", ("Audio",)),
        ("One cable at a time", ("Audio", "Mixer")), ("Levels", ("Levels",)), ("One level", ("Levels", "To pHAT DAC")),
        ("Scenes", ("Scenes",)), ("Load or save", ("Scenes", "Stage + Tracker")), ("Check", ("Check",)),
        ("What to do about it", ("Check", "Mixer: USB port full")), ("Signals", ("Check", "Signals")),
        ("System", ("System",)))

HARDWARE = {
    "wifi": {"state": "up", "signal": 88, "name": "Studio WiFi", "ip": "192.0.2.34"},
    "usb_state": "configured",
    "machine": {"cpu_pct": 23, "memory_pct": 48, "temperature": 46.5, "uptime": 7200},
    "pcm": {"sndrpihifiberry/out": {"buffer_size": 768, "period_size": 256, "rate": 48000, "state": "RUNNING",
                                    "avail": 300, "avail_max": 512, "delay": 400}},
    "devices": [{"identity": "local-dac", "card": "sndrpihifiberry", "name": "pHAT DAC", "local": True,
                 "out": {"channels": 2, "fixed_level": True}}]}
LEVELS = {"in": 0.25, "out": 0.5, "p0": 0.3, "p1": 0.05, "p2": 0.6, "p3": 0.0, "p4": 0.2, "p5": 0.4, "p6": 0.1,
          "_rate": 48000, "_period": 256, "_dsp_load": 12.5}


def usb(bus, port, speed, label=None, by_port=False):
    return {"bus": bus, "port": port, "speed": speed, "by_port": by_port, **({"label": label} if label else {})}


def demo_status():
    """A hub with a USB host that plays, three devices and a USB port that is full."""
    trk, mix, gtr = "usb-16d0:0e9f-72C0", "usb-1-1.3-08bb:2902", "usb-84ef:0186-2024"
    run = {"running": True, "muted": False, "rate": 48000}
    devices = [
        {"identity": trk, "card": "Track3r", "name": "Tracker", "usb": usb(3, "3-1", 12),
         "in": {"channels": 8, "client": "t_in", "fs_load": 720, **run},
         "out": {"channels": 2, "client": "t_out", "level": 80, "fs_load": 183, **run}},
        {"identity": mix, "card": "CODEC", "name": "Mixer", "usb": usb(1, "1-1.3", 12, by_port=True),
         "in": {"channels": 2, "client": "m_in", "level": 65, "fs_load": 196, **run},
         "out": {"channels": 2, "client": "m_out", "fs_load": 192, **run, "running": False,
                 "blocked": "USB budget full on port 1-1"}},
        {"identity": gtr, "card": "GuitarRig", "name": "Guitar Rig", "usb": usb(1, "1-2", 480),
         "in": {"channels": 6, "client": "g_in", **run}, "out": {"channels": 4, "client": "g_out", **run,
                                                                 "muted": True}},
        {"identity": "local-dac", "card": "sndrpihifiberry", "name": "pHAT DAC", "local": True,
         "out": {"channels": 2, "client": "system", "fixed_level": True, **run}},
        {"identity": "usb-host", "name": "USB host", "virtual": True, "in": {"channels": 26, **run},
         "out": {"channels": 26, **run}},
        {"identity": "network-rtp", "name": "Network RTP", "virtual": True, "out": {"channels": 2, **run}},
        {"identity": "network-link", "name": "Link Audio", "virtual": True, "out": {"channels": 2}}]
    routes = [{"src": trk, "dst": "usb-host", "src_pair": 1, "dst_pair": 2, "waiting": None},
              {"src": trk, "dst": "local-dac", "src_pair": 1, "dst_pair": 1, "waiting": None},
              {"src": mix, "dst": "usb-host", "src_pair": 1, "dst_pair": 6, "waiting": None},
              {"src": gtr, "dst": "usb-host", "src_pair": 1, "dst_pair": 7, "waiting": None},
              {"src": "usb-host", "dst": mix, "src_pair": 1, "dst_pair": 1, "waiting": "USB budget"}]
    outputs = [{"identity": i, "name": n, "enabled": e, "state": s, "protocol": p, "channels": 2, "level": v,
                "address": "239.69.1.1", "port": 5004, "sdp": "/run/x.sdp", "http_port": 8080,
                "metrics": {"xruns": 0, "dropped_frames": 0, "packets": 1234, "peers": 1}}
               for i, n, e, s, p, v in (("local-dac", "pHAT DAC", True, "active", "I2S", 100),
                                        ("usb-host", "USB host", True, "active", "USB", 100),
                                        ("network-rtp", "Network RTP", True, "sending", "RTP/PCM", 80),
                                        ("network-link", "Link Audio", False, "disabled", "Link Audio", 100))]
    ready = {"state": "ready", "issues": []}
    return {
        "version": "0.1.0", "engine_mode": "hub", "hub": {"card": "sndrpihifiberry", "channels": 2, "rate": 48000},
        "jack_ready": True, "feeder": "jack", "gadget_channels": 26, "host_capture_rate": 44100,
        "host_playback_rate": 44100, "engine": {"rate": 48000, "period": 256, "periods": 3},
        "devices": devices, "routes": routes, "outputs": outputs,
        "usb_latency": {"selected": "low", "pending": False},
        "usb_ports": [{"port": "3-1", "bus": 3, "fs_load": 903, "fs_demand": 903, "fs_budget": 1099},
                      {"port": "1-1", "bus": 1, "fs_load": 196, "fs_demand": 1180, "fs_budget": 1099},
                      {"port": "1-2", "bus": 1, "fs_load": 0, "fs_demand": 0, "fs_budget": 1099}],
        "midi": {"host_connected": True, "ports": 8, "endpoints": [{"endpoint": trk + "/0", "port": 2}]},
        "midi_ports": [{"identity": trk, "name": "Tracker", "port": 0, "in": True, "out": True},
                       {"identity": "usb-keys", "name": "Keystep 37", "port": 0, "in": True, "out": True}],
        "midi_routes": [{"src": "usb-keys/0", "dst": trk + "/0", "waiting": None}],
        "presets": [{"slot": 1, "name": "Live", "saved": "x"}, {"slot": 3, "name": "Stage + Tracker", "saved": "x"}],
        "active_scene": {"slot": 3, "name": "Stage + Tracker", "modified": True},
        "host_profiles": ["my-host", "generic"], "host_profile": "my-host",
        "host_profile_selection": "my-host", "profile_readiness": ready,
        "host_profile_details": {
            "default": {"origin": "configuration", "kind": "reservations"},
            "my-host": {"origin": "user", "kind": "preset", "preset": 3, "preset_available": True,
                        "reserve_in": [1, 2], "reserve_out": [1, 2], "readiness": ready},
            "generic": {"origin": "factory", "kind": "reservations"}},
        "host_map": {"inputs": [{"first": 1, "last": 2, "state": "reserved"},
                                {"first": 3, "last": 4, "state": "routed",
                                 "ends": [{"name": "Tracker", "first": 1, "last": 2}]},
                                {"first": 5, "last": 10, "state": "free", "ends": []},
                                {"first": 11, "last": 12, "state": "routed", "ends": [{"name": "Mixer"}]},
                                {"first": 13, "last": 14, "state": "routed",
                                 "ends": [{"name": "Guitar Rig", "first": 1, "last": 2}]},
                                {"first": 15, "last": 26, "state": "free", "ends": []}],
                     "outputs": [{"first": 1, "last": 2, "state": "routed", "ends": [{"name": "Mixer"}]}],
                     "midi": {"cables": [{"cable": 1, "state": "control"},
                                         {"cable": 2, "state": "device", "name": "Tracker"},
                                         {"cable": 3, "last": 8, "state": "free"}]}},
        "session": {"started": "2026-12-26 12:00:00", "monitor_available": True,
                    "counters": {"xruns": 3, "device_disconnects": 1}, "monitor": {"dsp_load": 12.5},
                    "events": [{"id": 1, "time": "2026-12-26 12:03:00", "kind": "xruns",
                                "detail": "JACK xrun notifications", "count": 3, "severity": "warning"},
                               {"id": 2, "time": "2026-12-26 12:05:00", "kind": "device_disconnects",
                                "detail": "Guitar Rig: unplugged", "count": 1, "severity": "warning"}]}}


def walk(ui, status, hardware, depth, limit=400):
    """[(path, interface)]: breadth first, a press on every row of every screen."""
    def key(face):
        plain = {k: v for k, v in vars(face.screen).items() if isinstance(v, (str, int, bool, tuple))
                 and k not in ("cursor", "top", "mark", "chosen", "proposed")}
        return type(face.screen).__name__, repr(sorted(plain.items()))

    def places(face):
        """The interface at every position of its screen's cursor."""
        found = {}
        for turn in ("cw", "ccw"):
            probe, passed = copy.deepcopy(face), set()
            while (view := probe.render(status, 0.0).view) not in passed and len(passed) < 40:
                passed.add(view)
                found.setdefault(view, copy.deepcopy(probe))
                probe.handle(turn, status, 0.0)
        return list(found.values())
    first = ui.UI()
    first.hardware, first.levels = hardware, LEVELS
    seen, queue, out = {key(first)}, [((), first)], []
    while queue and len(out) < limit:
        path, face = queue.pop(0)
        out.append((path, face))
        if len(path) >= depth:
            continue
        for probe in places(face):
            view = probe.render(status, 0.0).view
            where = label(view)
            probe.handle("push", status, 0.0)
            if key(probe) not in seen and len(probe.stack) >= len(face.stack):
                seen.add(key(probe))
                probe.message = ""
                queue.append((path + (where,), probe))
    return out


def label(view):
    """What a press on this view acts on."""
    if hasattr(view, "items") and view.items:
        return view.items[view.cursor].label
    if hasattr(view, "sources") and view.sources:
        return view.sources[view.cursor]
    if hasattr(view, "buttons"):
        return view.buttons[view.chosen]
    if hasattr(view, "strips"):
        return view.strips[view.cursor].name
    return getattr(view, "target", "") or getattr(view, "name", "") or getattr(view, "title", "")


def shot(render, sh1106, frame, scale):
    canvas = render.draw(sh1106.Canvas(), frame)
    image = Image.new("RGB", (128, 64), DARK)
    image.putdata([LIT if canvas.get(x, y) else DARK for y in range(64) for x in range(128)])
    return image.resize((128 * scale, 64 * scale), Image.Resampling.NEAREST)


def tour(ui, render, sh1106, status, path, scale=3):
    """The screens of TOUR with their captions, in a grid."""
    font, columns = ImageFont.load_default(15), 3
    width, height = 128 * scale + 24, 64 * scale + 48
    sheet = Image.new("RGB", (width * columns, height * -(-len(TOUR) // columns)), (243, 247, 250))
    draw = ImageDraw.Draw(sheet)
    for n, (caption, places) in enumerate(TOUR):
        face = ui.UI()
        face.hardware, face.levels = HARDWARE, LEVELS
        for place in ("", *filter(None, places)) if places else ():
            for _ in range(40 if place else 0):
                if label(face.render(status, 0.0).view) == place:
                    break
                face.handle("cw", status, 0.0)
            face.handle("push", status, 0.0)
        x, y = n % columns * width + 12, n // columns * height + 34
        draw.text((x, y - 24), caption, font=font, fill=(24, 51, 72))
        sheet.paste(shot(render, sh1106, face.render(status, 0.0), scale), (x, y))
    sheet.save(path, optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path)
    parser.add_argument("--tree", type=Path, default=ROOT / "bridge" / "rpi-audio-ui")
    parser.add_argument("--scale", type=int, default=3)
    parser.add_argument("--depth", type=int, default=4)
    parser.add_argument("--status", type=Path, help="a status.json to draw instead of the made-up one")
    parser.add_argument("--only", default="", help="keep the screens whose path or class contains this text")
    parser.add_argument("--tour", action="store_true", help="only the main screens, with captions")
    args = parser.parse_args()
    sys.path.insert(0, str(args.tree))
    import render
    import sh1106
    import ui
    status = json.loads(args.status.read_text()) if args.status else demo_status()
    if args.tour:
        args.out.mkdir(parents=True, exist_ok=True)
        tour(ui, render, sh1106, status, args.out / "tour.png")
        return
    shots = [(" > ".join(path) or "(start)", type(face.screen).__name__, face.render(status, 0.0))
             for path, face in walk(ui, status, HARDWARE, args.depth)]
    shots += [(f"saver: {style} {step}", "saver",
               ui.saver(style, step * ui.SAVER_STEP_S, None, status, HARDWARE, LEVELS))
              for style in ui.SAVER_STYLES for step in range(3 if style == "status" else 1)]
    shots = [s for s in shots if args.only.lower() in (s[0] + s[1]).lower()]
    args.out.mkdir(parents=True, exist_ok=True)
    font = ImageFont.load_default(12)
    width, height, columns, lines = 128 * args.scale + 16, 64 * args.scale + 40, 4, 6
    for page in range(0, len(shots), columns * lines):
        part = shots[page:page + columns * lines]
        sheet = Image.new("RGB", (width * columns, height * ((len(part) + columns - 1) // columns)), (70, 80, 88))
        draw = ImageDraw.Draw(sheet)
        for n, (path, name, frame) in enumerate(part):
            x, y = n % columns * width + 8, n // columns * height + 32
            sheet.paste(shot(render, sh1106, frame, args.scale), (x, y))
            draw.text((x, y - 30), name, font=font, fill=(255, 255, 255))
            draw.text((x, y - 16), path[-62:], font=font, fill=(200, 210, 215))
        sheet.save(args.out / f"sheet-{page // (columns * lines) + 1}.png")
    print(f"{len(shots)} screens in {args.out}")


if __name__ == "__main__":
    main()
