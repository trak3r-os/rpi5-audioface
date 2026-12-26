#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Plays the small-display interface (bridge/rpi-audio-ui/ui.py) in a terminal, against a pretend
service: some devices, the real command parser and the real route and preset logic of rpi-audiod,
and a one second delay before a command shows in the status, like the real one. It draws the display's own pixels, two
to a character: the terminal must be 128 columns wide. No hardware needed.

  left/right or a/d   turn the encoder        space or p   its push button
  enter               CONFIRM                 b, backspace or esc   BACK        x or ctrl-c   quit"""

import os
import select
import sys
import termios
import time
import tty
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "bridge" / "rpi-audio-ui"), str(ROOT / "bridge" / "rpi-audiod")]
import midi  # noqa: E402
import midiroute  # noqa: E402
import presets  # noqa: E402
import render  # noqa: E402
import routing  # noqa: E402
import sh1106  # noqa: E402
import ui as display  # noqa: E402

DELAY = 1.0   # seconds before a command shows in the status (the service looks within 0.5 s, writes every 2 s)
DEMO = [("usb-mixer", "CODEC", "Mixer", 2, 0), ("usb-gp150", "GP150", "GP-150", 2, 2),
        ("usb-tracker", "Tracker", "Tracker", 2, 2), ("usb-keys", "Keys", "Keys", 8, 0)]   # id, card, name, in, out
# id -> (USB bus, sysfs port path, speed in Mbit/s, full-speed B per frame in, out), for the "USB ports" screen
USB = {"usb-mixer": (1, "1-2", 12, 196, 192), "usb-gp150": (1, "1-1", 480, 0, 0),
       "usb-tracker": (3, "3-1", 12, 720, 183), "usb-keys": (3, "3-2", 12, 0, 0)}
# id, name, port, sends, receives
MIDI_PORTS = [("usb-keys", "Keys", 0, True, False), ("usb-tracker", "Tracker", 0, True, True),
              ("usb-synth", "Synth", 0, True, True), ("usb-synth", "Synth", 1, True, True)]
KEYS = {"\x1b[C": "cw", "d": "cw", "\x1b[D": "ccw", "a": "ccw", " ": "push", "p": "push", "\r": "confirm",
        "\n": "confirm", "b": "back", "\x7f": "back", "\x1b": "back"}


class Service:
    """slots.json and presets.json in memory, and the status they make."""

    def __init__(self, devices=DEMO):
        self.devices, self.state, self.store = devices, {}, {}

    def run(self, line):
        """Applies one command the way rpi-audiod does; the error text, or "" when it worked."""
        try:
            cmd = midi.parse_command(line)
            if cmd.verb == "preset":
                self.state, self.store = midi.apply_preset(self.state, self.store, cmd, time.strftime("%Y-%m-%d %H:%M"))
            else:
                self.state, _ = midi.apply_command(self.state, cmd)
        except ValueError as e:
            return str(e)
        return ""

    def status(self):
        present = {d[0] for d in self.devices}
        devices = []
        for identity, card, name, channels_in, channels_out in self.devices:
            entry = {"identity": identity, "card": card, "name": name}
            if identity in USB:
                bus, path, speed, load_in, load_out = USB[identity]
                entry["usb"] = {"bus": bus, "port": path, "speed": speed}
            for side, channels in (("in", channels_in), ("out", channels_out)):
                if channels:
                    entry[side] = {"channels": channels, "muted": identity in self.state.get("mute", {}).get(side, []),
                                   "level": self.state.get("volume", {}).get(side, {}).get(identity)}
            devices.append(entry)
        devices += [{"identity": "local-dac", "card": "dac", "name": "Line out", "local": True, "out": {"channels": 2}},
                    {"identity": "usb-host", "name": "USB host", "virtual": True, "in": {"channels": 26},
                     "out": {"channels": 26}}]
        present |= {"local-dac", "usb-host"}
        fs_ports = {}
        for identity, *_ in self.devices:
            if identity in USB:
                bus, path, _, load_in, load_out = USB[identity]
                root = display.usb_root_port({"bus": bus, "port": path})
                found = fs_ports.setdefault(root, {"port": root, "bus": bus, "fs_load": 0, "fs_demand": 0,
                                                   "fs_budget": 1099})
                found["fs_load"] += load_in + load_out
                found["fs_demand"] += load_in + load_out
        routes = [{**routing.entry(r), "waiting": None if {r.src, r.dst} <= present else f"{r.src} is not here"}
                  for r in routing.from_state(self.state)]
        ports = [{"identity": i, "port": port, "name": name, "in": sends, "out": gets}
                 for i, name, port, sends, gets in MIDI_PORTS]
        links = [{**midiroute.entry(k), "waiting": None} for k in midiroute.from_state(self.state)]
        return {"engine_mode": "hub", "hub": {"channels": 2, "rate": 48000}, "jack_ready": True,
                "devices": devices, "usb_ports": [fs_ports[k] for k in sorted(fs_ports, key=display.usb_order)],
                "presets": presets.summary(self.store), "midi_ports": ports,
                **({"routes": routes} if routes else {}), **({"midi_routes": links} if links else {})}


def picture(frame):
    """The display's pixels as lines of half blocks."""
    canvas = render.draw(sh1106.Canvas(), frame)
    return ["".join(" \u2580\u2584\u2588"[canvas.get(x, y) + 2 * canvas.get(x, y + 1)] for x in range(sh1106.WIDTH))
            for y in range(0, sh1106.HEIGHT, 2)]


def draw(frame, service_log):
    sys.stdout.write("\x1b[H" + "".join(f"{line}\r\n" for line in picture(frame)) + f"\r\n{service_log}\x1b[J")
    sys.stdout.flush()


def read_key(fd):
    data = os.read(fd, 8).decode(errors="ignore")
    while data and data not in KEYS and data[0] == "\x1b" and len(data) < 3 and select.select([fd], [], [], 0.02)[0]:
        data += os.read(fd, 8).decode(errors="ignore")
    return data


def main():
    service, interface, due, log = Service(), display.UI(), [], ""
    interface.hardware = {"wifi": {"state": "up", "signal": 88, "name": "Demo WiFi", "ip": "192.0.2.10"},
                          "usb_state": "configured"}
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        while True:
            now = time.monotonic()
            for when, line in [d for d in due if d[0] <= now]:
                error = service.run(line)
                log = f"{line}: {error}" if error else f"applied: {line}"
            due = [d for d in due if d[0] > now]
            draw(interface.render(service.status(), now), log)
            if not select.select([fd], [], [], 0.25)[0]:
                continue
            key = read_key(fd)
            if key in ("x", "\x03"):
                break
            if key in KEYS:
                lines = interface.handle(KEYS[key], service.status(), time.monotonic())
                interface.message_until = time.monotonic() + 2 if interface.message_kind != "error" else float("inf")
                for line in lines:
                    if line.startswith('system '):
                        interface.say('Only a simulation', 'error')
                        log = f'{line}: simulated; BACK returns to the menu'
                        continue
                    if line.startswith("ui "):   # a Settings choice: the display service's own, applied at once
                        _, name, value = line.split()
                        interface.prefs[name] = {"true": True, "false": False}.get(value, value)
                        interface.prefs[name] = int(value) if value.isdigit() else interface.prefs[name]
                        log = f"set: {name} {value}"
                        continue
                    due.append((time.monotonic() + DELAY, line))
                    log = f"sent: {line}"
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)
        sys.stdout.write("\x1b[0m\r\n")


if __name__ == "__main__":
    main()
