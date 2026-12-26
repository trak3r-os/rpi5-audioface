# SPDX-License-Identifier: GPL-3.0-or-later
"""The display service's logic: what to do on each pass of its loop. App takes edges from a reader, feeds the
panel and the interface, runs the commands they ask for, and draws the frame on the display when it changes,
blanking it after a while without input (an OLED burns in). The reader, the display, the status and the commands
are passed in, so tests/test_uiservice.py runs it all with fakes; bridge/rpi-audio-ui/rpi-audio-ui is the thin
program that passes in the real ones. The audio never depends on this: a display that is missing or fails is
retried every RETRY_S and nothing else happens."""

import json
import os
import re
import time
from concurrent.futures import Future
from dataclasses import dataclass, field

import inputs
import notices
import render
import sh1106
import ui
import meters

STATUS_S = 0.5       # how often the service's status is read
STALE_S = 10.0       # a status file older than this is not rpi-audiod's any more (it writes one every 2 s)
RETRY_S = 5.0        # between tries to reach the display
SAID_S = 2.0         # how long the display says that something was done
REST_S = 300.0       # without input for this long, or dark, the display is back on the live screen
LEVEL_S = 0.5        # between two commands that set a level: turning the encoder asks for many
LEVEL = re.compile(r"(output \S+ level|volume \S+ (?:in|out)) \d+")


@dataclass
class Settings:
    bus: int = 1
    address: int = 0x3C
    flip: bool = False
    contrast: int = 0x7F
    idle_s: float = 60.0          # blank the display after this long without input; 0 never
    saver_s: float = 30.0         # show the screensaver after this long without input; 0 never
    saver_style: str = "bounce"
    invert_encoder: bool = False
    pins: dict = field(default_factory=lambda: dict(inputs.PINS))


KINDS = {"bus": int, "address": int, "contrast": int, "flip": bool, "invert_encoder": bool, "idle_s": float,
         "saver_s": float, "saver_style": str, "pins": dict}
RANGES = {"bus": (0, 99), "address": (0x03, 0x77), "contrast": (0, 255), "idle_s": (0, 86400),
          "saver_s": (0, 86400)}
CHOICES = {"saver_style": ui.SAVER_STYLES}
# What the Settings screen can change (ui.PREFS), and the contrast used while the screensaver runs.
PREF_KEYS = tuple(ui.PREFS)
SAVER_CONTRAST = 0x08


def whole(value):
    return isinstance(value, int) and not isinstance(value, bool)


def settings(table):
    """Settings from the [ui] table of rpi-audio.toml; a key that is unknown or has a wrong value keeps its default
    and is named in the warnings. Returns (Settings, [warning])."""
    out, warnings = Settings(), []
    for key, value in (table or {}).items():
        kind = KINDS.get(key)
        if kind is None:
            warnings.append(f"[ui] {key}: unknown key, ignored")
            continue
        if kind is bool:
            ok = isinstance(value, bool)
        elif kind is dict:
            ok = isinstance(value, dict) and set(value) <= set(inputs.PINS)
            ok = ok and all(whole(v) and 0 <= v < 64 for v in value.values())
            value = {**inputs.PINS, **value} if ok else value
        elif kind is str:
            ok = value in CHOICES[key]
        else:
            low, high = RANGES[key]
            ok = (whole(value) if kind is int else whole(value) or isinstance(value, float)) and low <= value <= high
        if ok:
            setattr(out, key, value)
        else:
            warnings.append(f"[ui] {key}: wrong value, ignored")
    return out, warnings


def read_status(path):
    """The service's status.json as a dict, or None when it is missing, unreadable or stale."""
    try:
        with open(path) as f:
            data = json.load(f)
            age = time.time() - os.fstat(f.fileno()).st_mtime
    except (OSError, ValueError):
        return None
    if age > STALE_S:
        return None
    return data if isinstance(data, dict) else None


@dataclass
class Sent:
    """A command that is running, and what the display says when it is done."""
    command: str
    future: object
    message: str
    kind: str
    revision: int
    at: float


def finished(run, command):
    """The Future of a command run on the spot."""
    future = Future()
    future.set_result(run(command))
    return future


class App:
    def __init__(self, reader, make_display, load_status, run_command, settings=None, log=print,
                 save_prefs=None, clock=time.localtime, submit_command=None, load_hardware=None,
                 load_levels=None):
        """reader: read(timeout) -> [(line, level, monotonic_s)] (pairs also accepted for simple readers);
        make_display(): a sh1106.Display or raises
        OSError; load_status(): dict or None; run_command(text): "" when it worked, else the error text;
        save_prefs(dict): keeps what the Settings screen changed; clock(): the wall time for the screensaver;
        submit_command(text): optional Future-returning runner, serialised by the caller;
        load_hardware(now): optional nonblocking reader of the latest hardware snapshot."""
        self.cfg = settings or Settings()
        self.save_prefs, self.clock = save_prefs, clock
        self.reader, self.make_display = reader, make_display
        self.load_status, self.log = load_status, log
        self.panel = inputs.Panel(invert=self.cfg.invert_encoder)
        self.ui = ui.UI(self.prefs())
        self.canvas = sh1106.Canvas()
        self.status, self.last_frame = {}, None
        self.display, self.retry_at, self.said_down = None, 0.0, False
        self.blank, self.last_input, self.next_status = False, 0.0, 0.0
        self.saving = False   # the screensaver is up
        self.submit = submit_command or (lambda command: finished(run_command, command))
        self.pending, self.revision = [], 0
        self.levels, self.level_at = {}, float("-inf")   # the newest level asked for, not sent yet
        self.load_hardware = load_hardware
        self.load_levels, self.notifier = load_levels, notices.Notifier()
        self.ballistics = meters.Ballistics()

    def start(self, now):
        """Takes the lines' levels as the starting point; call once before step()."""
        self.panel.sync(self.reader.levels())
        self.last_input = now

    def step(self, now, timeout=0.05):
        edges = self.reader.read(timeout)
        self.poll_commands(now)
        self.send_levels(now)
        for name, level, *stamp in edges:
            for event in self.panel.edge(name, level, stamp[0] if stamp else now):
                self.press(event, now)
        if now >= self.next_status:
            self.status = self.load_status() or {}
            self.next_status = now + STATUS_S
        if self.load_hardware:
            self.ui.hardware = self.load_hardware(now)
        self.ui.notification = self.notifier.read(self.status, self.ui.hardware, now)
        if self.notifier.changed:
            if self.blank or self.saving:
                self.wake(self.blank)
            self.last_input = now
        if self.load_levels:
            wanted = self.ui.screen.meters
            if self.saving:
                wanted = "mix" if self.cfg.saver_style == "status" else ""
            visible = bool(wanted) and not self.blank
            meter_status = {**self.status, "_meter_detail": True} if wanted == "detail" else self.status
            self.ui.levels = self.ballistics.read(self.load_levels(meter_status, now, visible), now, visible)
        self.draw(now)

    def prefs(self):
        return {key: getattr(self.cfg, key) for key in PREF_KEYS}

    def set_pref(self, key, text):
        """A `ui KEY VALUE` command from the Settings screen: applies it, shows it and keeps it."""
        kind = KINDS.get(key)
        try:
            value = {bool: lambda t: {"true": True, "false": False}[t], int: int, float: float, str: str}[kind](text)
        except (KeyError, ValueError):
            return f"{key}: {text}?"
        if key not in PREF_KEYS or (kind is not bool and not self.pref_ok(key, value)):
            return f"{key}: {text}?"
        setattr(self.cfg, key, value)
        self.ui.prefs = self.prefs()
        if key == "invert_encoder":
            self.panel.encoder.sign = -1 if value else 1
        elif key in ("flip", "contrast") and self.display:
            self.safe(lambda: self.display.configure(self.cfg.flip, self.cfg.contrast))
        if self.save_prefs:
            try:
                self.save_prefs(self.prefs())
            except OSError as e:
                self.log(f"rpi-audio-ui: cannot keep the settings: {e}")
                return "not saved"
        return ""

    def pref_ok(self, key, value):
        if key in CHOICES:
            return value in CHOICES[key]
        low, high = RANGES[key]
        return low <= value <= high

    def press(self, event, now):
        self.notifier.dismiss()
        self.ui.notification = None
        self.revision += 1
        self.last_input = now
        if self.blank or self.saving:   # the first touch only wakes the display
            self.wake(self.blank)
            return
        commands = self.ui.handle(event, self.status, now)
        for command in [c for c in commands if c.startswith("ui ")]:
            _, key, value = command.split()
            error = self.set_pref(key, value)
            if error:
                self.failed(command, error)
        remote = [c for c in commands if not c.startswith("ui ")]
        if remote:   # what the screen says about them waits until the last one is done
            said, kind = self.ui.message, self.ui.message_kind
            self.ui.message = ""
            for command in remote:
                level = LEVEL.fullmatch(command)
                if level:
                    self.levels.pop(level[1], None)
                    self.levels[level[1]] = command
                    self.send_levels(now)
                else:   # in the order the user did things
                    self.send_levels(now, True)
                    self.send(command, said if command is remote[-1] else "", kind, now)
            self.poll_commands(now)
        elif self.ui.message and self.ui.message_kind != "error":
            self.ui.message_until = now + SAID_S

    def send(self, command, message, kind, now):
        self.pending.append(Sent(command, self.submit(command), message, kind, self.revision, now))

    def send_levels(self, now, everything=False):
        """Sends the levels that wait: one at a time and not too often, always the newest, so that the encoder never
        leaves a queue behind; `everything` when another command must come after them."""
        while self.levels:
            busy = any(LEVEL.fullmatch(sent.command) for sent in self.pending) or now - self.level_at < LEVEL_S
            if busy and not everything:
                return
            command = self.levels.pop(next(iter(self.levels)))
            self.level_at = now
            self.send(command, "", "success", now)

    def failed(self, command, error):
        """Says it in full until the next touch, and shows again what the service has, not what was asked for."""
        self.log(f"rpi-audio-ui: {command}: {error}")
        self.ui.overlay.clear()
        self.ui.say(error[:1].upper() + error[1:], "error")

    def poll_commands(self, now):
        """Collects results without holding up input. An older success says nothing over a newer screen; a failure is
        always shown, except over a shutdown that goes on."""
        running = []
        for sent in self.pending:
            if not sent.future.done():
                running.append(sent)
                continue
            try:
                error = sent.future.result()
            except Exception as e:
                error = str(e) or "failed"
            waiting = isinstance(self.ui.screen, ui.PowerWait)
            if error and waiting and sent.command != f"system {self.ui.screen.action}":
                self.log(f"rpi-audio-ui: {sent.command}: {error}")
            elif error:
                self.failed(sent.command, error)
            elif sent.message and sent.revision == self.revision and not self.ui.message and not waiting:
                self.ui.say(sent.message, sent.kind)
                self.ui.message_until = now + SAID_S
        self.pending = running
        self.ui.busy_since = min((sent.at for sent in running), default=None)

    def wake(self, dark):
        """Back from the screensaver or from dark: the display at its own contrast, and the screen drawn again."""
        self.blank = self.saving = False
        self.last_frame = None
        if self.display:
            if dark:
                self.safe(lambda: self.display.power(True))
            self.safe(lambda: self.display.contrast(self.cfg.contrast))

    def draw(self, now):
        idle = now - self.last_input
        if idle > REST_S or self.blank:
            self.ui.rest()
        if self.cfg.idle_s and not self.blank and idle > self.cfg.idle_s:
            self.blank = True
            if self.display:
                self.safe(lambda: self.display.power(False))
        if self.blank:
            return
        if self.display is None and now >= self.retry_at:
            try:
                self.display = self.make_display()
                self.last_frame, self.said_down, self.saving = None, False, False
                self.log("rpi-audio-ui: display ready")
            except OSError as e:
                self.retry_at = now + RETRY_S
                if not self.said_down:   # once, not every try
                    self.log(f"rpi-audio-ui: no display: {e}")
                    self.said_down = True
        if self.display is None:
            return
        if self.cfg.saver_s and idle > self.cfg.saver_s:
            if not self.saving:   # a dim display, and a picture that moves: neither burns in
                self.saving = self.safe(lambda: self.display.contrast(SAVER_CONTRAST))
                if self.display is None:
                    return
            frame = ui.saver(self.cfg.saver_style, now, self.clock(), self.status, self.ui.hardware, self.ui.levels)
        else:
            frame = self.ui.render(self.status, now)
        if frame != self.last_frame:
            if self.safe(lambda: self.display.show(render.draw(self.canvas, frame))):
                self.last_frame = frame

    def close(self):
        """Leaves the display dark (a lit OLED left on the last screen burns in)."""
        if self.display:
            self.safe(lambda: self.display.power(False))

    def safe(self, action):
        """Runs a display action; an I2C error drops the display (it is tried again in RETRY_S)."""
        try:
            action()
            return True
        except OSError as e:
            self.log(f"rpi-audio-ui: display error: {e}")
            self.display, self.retry_at, self.said_down = None, 0.0, True
            return False
