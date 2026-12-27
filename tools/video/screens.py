"""The display in the film. Nothing here imitates it: a script of touches plays the project's own interface
(bridge/rpi-audio-ui) against the made-up rigs of tools/ui-demo.py and tools/ui-shots.py, and every picture is the
128x64 bitmap that the real renderer sends to the OLED, with the service's own meter ballistics.

`Session` keeps the picture of each moment, how far the knob has turned and what was pressed, so the drawing of the
panel moves with the interface. No hardware and no network are needed.
"""
import copy
import importlib.util
import math
import sys
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "bridge/rpi-audio-ui"))
import meters  # noqa: E402
import render  # noqa: E402
import sh1106  # noqa: E402
import ui  # noqa: E402

LIT, DARK = (213, 245, 255), (2, 9, 13)
STEP = 0.04                 # one picture per frame of the film; the meters change five times a second, as on the box
DETENT = 24                 # degrees that the knob turns for one click
CLOCK = 100.0               # the interface's clock when a session starts
TOAST_S = 2.0               # how long the service leaves "it was done" on the display


def tool(name):
    """A script of tools/ as a module (their names have dashes)."""
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), ROOT / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


demo, shots = tool("ui-demo"), tool("ui-shots")
demo.HOST_CHANNELS = 26     # the web page's demo uses a small gadget; the box has 26 channels
ACCENTS = 1.0, 0.55, 0.8, 0.42, 0.95, 0.6, 0.72, 0.36      # how loud each beat of the made-up music is
SAVED = {"1": "Live set", "2": "Studio", "3": "Practice", "5": "Jam"}


def in_mode(state, mode):
    """The demo's rig in another audio mode: "hub", "host" or "standalone"."""
    status = {**demo.status(state), "engine_mode": mode}
    local = status.pop("hub")
    if mode != "host":
        status[mode] = local
    return status


def picture(face, status, now):
    """The bitmap that the OLED gets, as an image."""
    pages = b"".join(bytes(page) for page in render.draw(sh1106.Canvas(), face.render(status, now)).pages)
    return bitmap(pages)


@cache
def bitmap(pages):
    """A page of the SH1106 is 128 columns of eight pixels, the lowest bit on top."""
    lit = np.unpackbits(np.frombuffer(pages, np.uint8).reshape(8, 128), axis=0, bitorder="little")
    lit = lit.reshape(8, 8, 128).reshape(64, 128)
    return Image.fromarray(np.where(lit[..., None], np.uint8(LIT), np.uint8(DARK)))


class Session:
    """`touches`: [(seconds, "cw" | "ccw" | "push" | "back")]. `place`: start on that place of Home, else on the live
    screen. `silent`: the main output is muted. `beat`: seconds per beat of the music that the meters follow."""

    def __init__(self, seconds, touches, beat, place=None, silent=False, mode="hub"):
        self.touches = sorted(touches)
        state = {**copy.deepcopy(demo.START), "saved": dict(SAVED), "muted": silent}
        face = demo.interface(state, *([demo.home(place)] if place else []))
        ballistics, waiting, self.states = meters.Ballistics(), list(self.touches), []
        self.pictures, self.at = [], []
        seen = {}
        for n in range(round(seconds / STEP) + 1):
            t = n * STEP
            while waiting and waiting[0][0] <= t + 1e-9:
                for command in face.handle(waiting.pop(0)[1], in_mode(state, mode), CLOCK + t):
                    state = demo.apply(state, command)
                    if state is None:
                        raise ValueError(f"the demo's rig does not follow {command!r}")
                face.overlay.clear()
                if face.message and face.message_until == float("inf"):
                    face.message_until = CLOCK + t + TOAST_S
            accent = ACCENTS[int(t / beat + 0.4) % len(ACCENTS)]
            now = {k: v if k.startswith("_") else v * accent for k, v in demo.levels(state, t / beat * 4 + 1).items()}
            face.levels = ballistics.read(now, CLOCK + t)
            image = picture(face, in_mode(state, mode), CLOCK + t)
            key = image.tobytes()
            if key not in seen:
                seen[key] = len(self.pictures)
                self.pictures.append(image)
            self.at.append(seen[key])
            self.states.append(state)

    def picture(self, t):
        return self.pictures[self.at[min(max(round(t / STEP), 0), len(self.at) - 1)]]

    def state(self, t):
        return self.states[min(max(round(t / STEP), 0), len(self.states) - 1)]

    def angle(self, t):
        """Degrees that the knob has turned, each click with a little spring."""
        total = 0.0
        for when, event in self.touches:
            if event in ("cw", "ccw") and t > when - 0.06:
                p = min(1.0, (t - when + 0.06) / 0.2)
                total += (1 if event == "cw" else -1) * DETENT * (1 + 2.2 * (p - 1) ** 3 + 1.2 * (p - 1) ** 2)
        return total

    def since(self, t, *events):
        """Seconds since the last of these touches, and which one it was: (inf, "") before the first."""
        last = [(t - when, event) for when, event in self.touches if when <= t and event in events]
        return last[-1] if last else (math.inf, "")


# The wall of screens: the path of places to press on (the words on the display), and the touches made there.
WALL = ((("Levels",), "ccw"), (("MIDI", "Keys"), ""), (("Check", "Signals"), "cw"),
        (("System", "USB host", "Channels"), "cw"),
        (("Check", "Devices"), "cw"), (("Audio",), "cw"), (("System", "Network", "Network RTP"), "cw"),
        (("System", "Audio mode"), "cw"), (("System", "Display"), "cw"), (("System", "Diagnostics", "Machine"), "cw"),
        (("System", "Diagnostics", "USB ports"), "cw"), (("Power",), "cw"))


@cache
def wall(seconds, beat):
    """[[picture of each frame]] for the screens of WALL, on the busier rig of tools/ui-shots.py."""
    status = shots.demo_status()
    for port in status["midi_ports"]:
        port["name"] = port["name"].replace("Keystep 37", "Keys")
    found = []
    for n, (path, turn) in enumerate(WALL):
        face = ui.UI()
        face.hardware, face.levels = shots.HARDWARE, shots.LEVELS
        for word in ("", *path):
            for _ in range(40 if word else 0):
                if shots.label(face.render(status, 0.0).view) == word:
                    break
                face.handle("cw", status, 0.0)
            face.handle("push", status, 0.0)
        touches = [beat * (k + 1 + (n % 4) / 4) for k in range(int(seconds / beat))] if turn else []
        ballistics, tile = meters.Ballistics(), []
        for frame in range(round(seconds / STEP) + 1):
            t = frame * STEP
            while touches and touches[0] <= t:
                touches.pop(0)
                face.handle(turn, status, CLOCK + t)
            now = {k: v if k.startswith("_") else v * (0.35 + 0.65 * abs(math.sin(math.pi * t / beat + len(k) + 7 * v)))
                   for k, v in shots.LEVELS.items()}
            face.levels = ballistics.read(now, CLOCK + t)
            tile.append(picture(face, status, CLOCK + t))
        found.append(tile)
    return found
