# SPDX-License-Identifier: GPL-3.0-or-later
"""The display service's loop (bridge/rpi-audio-ui/uiservice.py), run with a pretend GPIO, display and service."""

import json
import os
import sys
import time
import threading
import errno
from pathlib import Path
from concurrent.futures import Future

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge" / "rpi-audio-ui"))
import inputs  # noqa: E402
import uiservice  # noqa: E402
import sh1106  # noqa: E402
import render  # noqa: E402
import ui  # noqa: E402
import views  # noqa: E402

STATUS = {"devices": [{"identity": "usb-mixer", "card": "CODEC", "name": "Mixer", "in": {"channels": 2}},
                      {"identity": "usb-trk", "card": "Tracker", "name": "Tracker", "in": {"channels": 2},
                       "out": {"channels": 2}}], "presets": []}
SCENE = {**STATUS, "presets": [{"slot": 1, "name": "A", "saved": "x"}]}


class Reader:
    """The lines at rest; feed() queues edges that the next read() gives."""

    def __init__(self):
        self.queue = []

    def levels(self):
        return {name: 1 for name in inputs.PINS}

    def read(self, timeout):
        out, self.queue = self.queue, []
        return out

    def feed(self, *edges):
        self.queue += edges


class Screen:
    def __init__(self):
        self.shown, self.powered, self.contrasts, self.configured = [], [], [], []
        self.closed = False

    def show(self, canvas):
        self.shown.append(bytes(b for page in canvas.pages for b in page))

    def power(self, on):
        self.powered.append(on)

    def contrast(self, value):
        self.contrasts.append(value)

    def configure(self, flip, contrast):
        self.configured.append((flip, contrast))

    def close(self):
        self.closed = True


class Rig:
    def __init__(self, **settings):
        self.reader, self.screen, self.status, self.commands = Reader(), Screen(), dict(STATUS), []
        self.errors, self.logs, self.broken, self.kept = {}, [], 0, []
        self.app = uiservice.App(self.reader, self.make_display, lambda: self.status, self.run,
                                 uiservice.Settings(**settings), self.logs.append, self.kept.append,
                                 lambda: time.strptime("2026-11-02 09:05", "%Y-%m-%d %H:%M"))
        self.app.start(0.0)
        self.now = 0.0

    def make_display(self):
        if self.broken:
            raise OSError("no device")
        return self.screen

    def run(self, text):
        self.commands.append(text)
        return self.errors.get(text, "")

    def step(self, dt=0.1):
        self.now += dt
        self.app.step(self.now)

    def press(self, name):
        """A button: down, then up a moment later."""
        self.reader.feed((name, 0))
        self.step(0.1)
        self.reader.feed((name, 1))
        self.step(0.1)

    def open(self, screen):
        """That screen, on top of the usual ones."""
        self.app.ui.stack = [ui.Live(), ui.Home(), screen]
        self.step(0.6)

    def text(self):
        return views.plain(self.app.ui.render(self.app.status, self.now))

    def turn(self, detents):
        """The encoder, one detent per unit: positive clockwise (the edges of tests/test_inputs.py)."""
        for _ in range(abs(detents)):
            edges = (("a", 0), ("b", 0), ("a", 1), ("b", 1)) if detents > 0 else \
                    (("b", 0), ("a", 0), ("b", 1), ("a", 1))
            for edge in edges:
                self.reader.feed(edge)
                self.step(0.01)
            self.step(0.05)


def test_blocked_oled_does_not_block_encoder_and_only_latest_frame_is_sent():
    entered, release, updated = threading.Event(), threading.Event(), threading.Event()
    screen = Screen()

    def show(canvas):
        if not screen.shown:
            entered.set()
            assert release.wait(3)
        Screen.show(screen, canvas)
        if len(screen.shown) == 2:
            updated.set()

    screen.show = show
    display = sh1106.AsyncDisplay(lambda *_: screen, log=lambda _: None)
    rig = Rig()
    rig.app.make_display = lambda: display
    try:
        rig.step()
        assert entered.wait(1)
        rig.turn(5)   # the first one opens Home
        assert rig.app.ui.screen.cursor == 4
        rig.app.set_pref('flip', 'true')
        rig.app.set_pref('contrast', '64')
        expected = render.draw(sh1106.Canvas(), rig.app.last_frame)
        expected = b''.join(expected.pages)
        release.set()
        assert updated.wait(1)
        assert screen.shown == [screen.shown[0], expected]
        assert screen.configured[-1] == (True, 64)
    finally:
        release.set()
        display.close()
    assert screen.powered[-1] is False


def test_persistent_oled_error_reconnects_and_resends_the_latest_frame():
    failed, recovered = threading.Event(), threading.Event()
    screens, logs = [], []

    def factory(*_):
        screen = Screen()
        screens.append(screen)

        def show(canvas):
            if len(screens) == 1:
                failed.set()
                raise OSError(errno.ENODEV, 'adapter removed')
            Screen.show(screen, canvas)
            recovered.set()

        screen.show = show
        return screen

    display = sh1106.AsyncDisplay(factory, log=logs.append, retry_s=0.05)
    canvas = sh1106.Canvas()
    try:
        display.show(canvas)
        assert failed.wait(1)
        canvas.pixel(20, 20)
        display.show(canvas)
        canvas.clear()  # published frames must own their bytes
        assert recovered.wait(1)
        expected = sh1106.Canvas()
        expected.pixel(20, 20)
        assert screens[-1].shown[-1] == b''.join(expected.pages)
        assert screens[0].closed
        assert any('I2C error' in line for line in logs)
    finally:
        display.close()


def test_burst_of_oled_errors_retries_without_reinitialising_or_flashing_the_display():
    recovered = threading.Event()
    screen, calls, logs = Screen(), [], []

    def show(canvas):
        calls.append(b''.join(canvas.pages))
        if len(calls) <= 7:
            raise OSError('brief glitch')
        recovered.set()

    screen.show = show
    created = []

    def factory(*_):
        created.append(screen)
        return screen

    display = sh1106.AsyncDisplay(factory, log=logs.append)
    try:
        display.show(sh1106.Canvas())
        assert recovered.wait(1)
        assert len(calls) == 8 and created == [screen] and not screen.closed
        assert not screen.powered and not screen.configured
    finally:
        display.close()
    assert any('after 7 failed transfers' in line for line in logs)


def test_oled_close_interrupts_reconnect_wait():
    failed = threading.Event()

    def factory(*_):
        failed.set()
        raise OSError('unplugged')

    display = sh1106.AsyncDisplay(factory, retry_s=30, log=lambda _: None)
    assert failed.wait(1)
    display.close()
    assert not display.thread.is_alive()


def test_sleep_and_settings_during_blocked_startup_then_wake_with_latest_frame():
    entered, release, dark, awake = [threading.Event() for _ in range(4)]
    screen, calls = Screen(), []

    def factory(*_):
        entered.set()
        assert release.wait(3)
        return screen

    def power(on):
        calls.append(('power', on))
        (awake if on else dark).set()

    def show(canvas):
        calls.append(('show', b''.join(canvas.pages)))

    screen.power, screen.show = power, show
    display = sh1106.AsyncDisplay(factory, log=lambda _: None)
    try:
        assert entered.wait(1)
        display.power(False)
        display.configure(True, 64)
        release.set()
        assert dark.wait(1)
        assert screen.configured == [(True, 64)]
        canvas = sh1106.Canvas()
        canvas.pixel(40, 40)
        display.show(canvas)
        display.power(True)
        assert awake.wait(1)
        assert calls == [('power', False), ('show', b''.join(canvas.pages)), ('power', True)]
    finally:
        release.set()
        display.close()


def test_power_action_is_submitted_once_and_can_recover_from_a_permission_error():
    rig = Rig()
    rig.open(ui.Power())
    future, commands = Future(), []

    def submit(command):
        commands.append(command)
        return future

    rig.app.submit = submit
    rig.turn(1)
    rig.press('push')      # Restart?
    rig.turn(1)
    rig.press('push')      # Restart
    for event in ('cw', 'push', 'confirm', 'back'):
        rig.app.press(event, rig.now)
    assert commands == ['system reboot'] and not rig.commands and not rig.kept
    assert isinstance(rig.app.ui.screen, ui.PowerWait)
    future.set_result('permission denied')
    rig.step()
    assert (rig.app.ui.message_kind, rig.app.ui.message) == ('error', 'Permission denied')
    rig.press('back')
    assert isinstance(rig.app.ui.screen, ui.Power)


def test_settings_defaults_and_overrides():
    cfg, warnings = uiservice.settings({})
    assert (cfg.bus, cfg.address, cfg.flip, cfg.idle_s) == (1, 0x3C, False, 60.0)
    assert cfg.pins == inputs.PINS and not warnings
    cfg, warnings = uiservice.settings({"bus": 3, "address": 0x3D, "flip": True, "idle_s": 0, "invert_encoder": True,
                                        "pins": {"a": 5}})
    assert (cfg.bus, cfg.address, cfg.flip, cfg.idle_s, cfg.invert_encoder) == (3, 0x3D, True, 0, True)
    assert cfg.pins == {**inputs.PINS, "a": 5} and not warnings
    assert uiservice.settings({"idle_s": 2.5})[0].idle_s == 2.5


def test_settings_keep_the_default_and_say_why_for_a_bad_key():
    bad = {"bus": True, "address": 0x80, "flip": 1, "idle_s": "never", "contrast": 300, "colour": 1,
           "pins": {"a": 99}}
    cfg, warnings = uiservice.settings(bad)
    assert cfg == uiservice.Settings() and len(warnings) == len(bad)
    assert "[ui] colour: unknown key, ignored" in warnings and "[ui] bus: wrong value, ignored" in warnings
    assert uiservice.settings({"pins": {"x": 1}})[1] == ["[ui] pins: wrong value, ignored"]
    assert uiservice.settings(None) == (uiservice.Settings(), [])


def test_read_status(tmp_path):
    path = tmp_path / "status.json"
    assert uiservice.read_status(path) is None
    path.write_text("{")
    assert uiservice.read_status(path) is None
    path.write_text("[1]")
    assert uiservice.read_status(path) is None
    path.write_text(json.dumps(STATUS))
    assert uiservice.read_status(path) == STATUS
    old = time.time() - uiservice.STALE_S - 1
    os.utime(path, (old, old))
    assert uiservice.read_status(path) is None   # rpi-audiod stopped writing it


def test_the_first_pass_draws_the_resting_screen_once():
    rig = Rig()
    rig.step()
    assert len(rig.screen.shown) == 1 and isinstance(rig.app.ui.screen, ui.Live)
    rig.step()
    assert len(rig.screen.shown) == 1   # nothing changed, nothing sent to the display


def test_the_encoder_and_buttons_drive_the_menus_and_a_command_runs():
    rig = Rig()
    rig.step()
    rig.press("confirm")   # Home
    rig.turn(1)
    rig.press("confirm")   # Levels
    assert isinstance(rig.app.ui.screen, ui.Levels)
    rig.press("confirm")   # the first output
    rig.press("confirm")   # its mute
    assert rig.commands == ["mute usb-trk out on"]
    for _ in range(3):
        rig.press("back")
    assert isinstance(rig.app.ui.screen, ui.Live) and rig.commands == ["mute usb-trk out on"]


def test_a_result_is_said_for_a_moment_and_a_slow_command_shows_an_hourglass():
    rig = Rig()
    future = Future()
    rig.status = SCENE
    rig.app.submit = lambda command: rig.commands.append(command) or future
    rig.open(ui.Scenes())
    rig.press("confirm")   # Load or Save?
    rig.press("confirm")   # Load
    assert rig.commands == ["preset load 1"] and "(success)" not in "".join(rig.text())
    assert not rig.app.last_frame.busy
    rig.step(ui.BUSY_S)
    assert rig.app.last_frame.busy
    future.set_result("")
    rig.step()
    assert rig.text()[-1] == "(success) A loaded" and not rig.app.last_frame.busy
    rig.step(uiservice.SAID_S)
    assert "(success)" not in "".join(rig.text())


def test_a_command_that_fails_is_shown_in_full_until_the_next_touch_and_logged():
    rig = Rig()
    why = "no audio device called usb-mixer is here any more"
    rig.errors["mute usb-mixer in on"] = why
    rig.open(ui.Level("usb-mixer", "in"))
    rig.press("push")
    assert rig.commands == ["mute usb-mixer in on"]
    assert rig.text()[-1] == "(error) No" + why[2:] and "MUTED" not in rig.text()   # and not as if it had been done
    assert any(f"mute usb-mixer in on: {why}" in line for line in rig.logs)
    rig.step(20)
    assert "(error)" in rig.text()[-1]
    rig.press("push")
    assert "(error)" not in rig.text()[-1] and len(rig.commands) == 1   # that touch only closed it


def test_turning_a_level_never_leaves_a_queue_and_the_last_value_always_arrives():
    rig = Rig()
    futures = []

    def submit(command):
        rig.commands.append(command)
        futures.append(Future())
        return futures[-1]

    rig.status = {**STATUS, "devices": [{**STATUS["devices"][0], "in": {"channels": 2, "level": 50}}]}
    rig.open(ui.Level("usb-mixer", "in"))
    rig.app.submit = submit
    rig.turn(4)
    assert rig.commands == ["volume usb-mixer in 55"]     # at once; the rest waits for it
    futures[0].set_result("")
    rig.step(uiservice.LEVEL_S)
    assert rig.commands[1:] == ["volume usb-mixer in 70"]
    futures[1].set_result("")
    rig.status["devices"][0]["in"]["level"] = 70
    rig.step(10)
    assert len(rig.commands) == 2
    rig.turn(1)
    assert rig.text()[2] == "75%"
    rig.app.level_at = rig.now
    rig.turn(1)
    rig.press("push")                                     # a mute goes after the level that was waiting
    assert rig.commands[2:] == ["volume usb-mixer in 75", "volume usb-mixer in 80", "mute usb-mixer in on"]


def test_two_commands_of_one_press_say_one_thing():
    rig = Rig()
    dac = {"identity": "local-dac", "name": "DAC", "local": True, "out": {"channels": 2, "muted": True}}
    rig.status = {**STATUS, "engine_mode": "hub", "hub": {"channels": 2}, "devices": [dac],
                  "outputs": [{"identity": "local-dac", "name": "DAC", "enabled": False, "level": 100}]}
    rig.errors["output local-dac on"] = "busy"
    rig.open(ui.Level("local-dac", "out"))
    rig.press("push")
    assert rig.commands == ["output local-dac on", "mute local-dac out off"]
    assert rig.text()[-1] == "(error) Busy"               # the second one's success does not hide it


def test_without_a_status_the_display_says_so_and_it_clears():
    rig = Rig()
    rig.status = None
    rig.app.load_status = lambda: rig.status
    rig.step(1.0)
    assert rig.screen.shown and rig.app.status == {} and "! Audio service off" in rig.text()
    first = rig.screen.shown[-1]
    rig.status = dict(STATUS)
    rig.step(1.0)
    assert rig.app.status == STATUS and rig.screen.shown[-1] != first


def test_the_display_goes_dark_when_idle_and_the_first_touch_only_wakes_it():
    rig = Rig(idle_s=30.0)
    rig.step()
    shown = len(rig.screen.shown)
    rig.step(29.0)
    assert rig.screen.powered == []
    rig.step(2.0)
    assert rig.screen.powered == [False]
    rig.status = {**STATUS, "presets": [{"slot": 1, "name": "A", "saved": "x"}]}
    rig.step(1.0)
    assert len(rig.screen.shown) == shown   # nothing is drawn on a dark display
    rig.press("confirm")   # wakes
    assert rig.screen.powered == [False, True] and isinstance(rig.app.ui.screen, ui.Live) and not rig.commands
    assert len(rig.screen.shown) > shown   # and draws again
    rig.press("confirm")
    assert isinstance(rig.app.ui.screen, ui.Home)


def test_the_display_goes_back_to_the_live_screen_after_a_while():
    rig = Rig(idle_s=0)
    rig.open(ui.Levels())
    rig.step(uiservice.REST_S - 20)
    assert isinstance(rig.app.ui.screen, ui.Levels)
    rig.step(40)
    rig.step()
    assert isinstance(rig.app.ui.screen, ui.Live)
    for screen in (ui.PowerWait("reboot"), ui.Levels()):
        rig.app.last_input = rig.now
        rig.open(screen)
        if isinstance(screen, ui.Levels):
            rig.app.ui.say("No room", "error")
        rig.step(uiservice.REST_S * 2)
        assert rig.app.ui.screen is screen     # a shutdown and an error wait for the user


def test_idle_zero_never_blanks():
    rig = Rig(idle_s=0)
    rig.step(10000.0)
    assert rig.screen.powered == []


def test_a_missing_display_is_tried_again_and_reported_once():
    rig = Rig()
    rig.broken = 1
    rig.step()
    rig.step(uiservice.RETRY_S / 2)
    assert rig.screen.shown == [] and rig.logs == ["rpi-audio-ui: no display: no device"]
    rig.step(uiservice.RETRY_S)
    assert rig.screen.shown == [] and len(rig.logs) == 1   # tried again, still gone, not repeated
    rig.press("confirm")   # the controls still work with no display
    assert isinstance(rig.app.ui.screen, ui.Home)
    rig.broken = 0
    rig.step(uiservice.RETRY_S + 1)
    assert len(rig.screen.shown) == 1 and rig.logs[-1] == "rpi-audio-ui: display ready"


def test_an_i2c_error_drops_the_display_and_it_comes_back():
    rig = Rig()
    rig.step()
    shown = len(rig.screen.shown)

    def fail(canvas):
        raise OSError(121, "Remote I/O error")
    rig.screen.show = fail
    rig.press("confirm")
    assert rig.app.display is None and any("display error" in line for line in rig.logs)
    rig.screen.show = Screen.show.__get__(rig.screen)
    rig.step(1.0)
    assert rig.app.display is rig.screen and len(rig.screen.shown) == shown + 1


def test_close_leaves_the_display_dark():
    rig = Rig()
    rig.step()
    rig.app.close()
    assert rig.screen.powered == [False]
    Rig().app.close()   # and does nothing without one


def test_a_setting_applies_at_once_is_kept_and_is_not_sent_to_the_service():
    rig = Rig()
    rig.open(ui.Settings())
    rig.press("confirm")   # Sleep 1 min -> 2 min
    assert rig.app.cfg.idle_s == 120 and rig.commands == [] and rig.kept[-1]["idle_s"] == 120
    assert rig.text()[1] == ">Sleep [2 min]" and len(rig.text()) == 7      # it shows by itself: nothing is said
    rig.turn(3)
    rig.press("confirm")   # Bright 50% -> 75%
    assert rig.app.cfg.contrast == 0xBF and rig.screen.configured[-1] == (False, 0xBF)
    rig.turn(1)
    rig.press("confirm")   # Flip
    assert rig.app.cfg.flip and rig.screen.configured[-1] == (True, 0xBF)
    rig.turn(1)
    rig.press("confirm")   # Encoder reversed
    assert rig.app.panel.encoder.sign == -1 and rig.kept[-1]["invert_encoder"] is True
    assert rig.kept[-1] == rig.app.prefs()


def test_a_setting_that_cannot_be_kept_still_applies_and_says_so():
    rig = Rig()
    rig.open(ui.Settings())

    def fail(prefs):
        raise OSError("read-only")
    rig.app.save_prefs = fail
    rig.press("confirm")
    assert rig.app.cfg.idle_s == 120 and rig.text()[-1] == "(error) Not saved"
    assert any("cannot keep" in line for line in rig.logs)


def test_the_screensaver_dims_the_display_moves_and_the_first_touch_only_ends_it():
    rig = Rig(idle_s=0, saver_s=30.0, saver_style="clock")
    rig.step()
    shown = len(rig.screen.shown)
    rig.step(29.0)
    assert rig.screen.contrasts == [] and len(rig.screen.shown) == shown
    rig.step(2.0)
    assert rig.screen.contrasts == [uiservice.SAVER_CONTRAST] and len(rig.screen.shown) == shown + 1
    rig.step(ui.SAVER_STEP_S)
    assert len(rig.screen.shown) == shown + 2 and rig.screen.contrasts == [uiservice.SAVER_CONTRAST]   # it moved
    rig.press("confirm")   # only wakes
    assert rig.screen.contrasts[-1] == uiservice.Settings().contrast and isinstance(rig.app.ui.screen, ui.Live)
    assert not rig.app.saving and not rig.commands
    rig.press("confirm")
    assert isinstance(rig.app.ui.screen, ui.Home)


def test_the_screensaver_is_off_at_zero_and_sleep_still_follows_it():
    rig = Rig(idle_s=0, saver_s=0)
    rig.step(10000.0)
    assert rig.screen.contrasts == []
    rig = Rig(idle_s=60, saver_s=30)
    rig.step(40.0)
    assert rig.app.saving and rig.screen.powered == []
    rig.step(30.0)
    assert rig.screen.powered == [False]
    rig.press("confirm")
    assert rig.screen.powered == [False, True] and rig.screen.contrasts[-1] == uiservice.Settings().contrast


def test_settings_check_the_saver_keys():
    cfg, warnings = uiservice.settings({"saver_s": 20, "saver_style": "clock"})
    assert (cfg.saver_s, cfg.saver_style, warnings) == (20, "clock", [])
    cfg, warnings = uiservice.settings({"saver_style": "snow", "saver_s": -1})
    assert (cfg.saver_s, cfg.saver_style) == (30.0, "bounce") and len(warnings) == 2


def test_queued_button_edges_keep_their_original_times():
    rig = Rig()
    rig.step(0.001)
    # A whole press/release waited while drawing. The release must re-arm the button,
    # even though both edges are now delivered in the same read().
    rig.reader.feed(("confirm", 0, 0.01), ("confirm", 1, 0.08))
    rig.step(0.2)
    assert isinstance(rig.app.ui.screen, ui.Home)
    rig.reader.feed(("confirm", 0, 0.22), ("confirm", 1, 0.29))
    rig.step(0.2)
    assert isinstance(rig.app.ui.screen, ui.AudioFrom)


def async_preset(rig):
    future = Future()
    rig.app.submit = lambda command: rig.commands.append(command) or future
    rig.status = SCENE
    rig.open(ui.Scenes())
    rig.press("confirm")
    rig.press("confirm")
    assert rig.commands == ["preset load 1"] and not rig.app.ui.message
    return future


def test_command_runs_without_blocking_navigation_or_overwriting_a_newer_screen():
    rig = Rig()
    future = async_preset(rig)
    rig.press("back")
    assert isinstance(rig.app.ui.screen, ui.Home) and not future.done()
    future.set_result("")
    rig.step()
    assert not rig.app.pending and rig.app.ui.message == ""


def test_a_failure_is_shown_even_when_the_user_has_moved_on():
    rig = Rig()
    future = async_preset(rig)
    rig.press("back")
    future.set_exception(OSError("cannot load"))
    rig.step()
    assert rig.text()[-1] == "(error) Cannot load" and any("cannot load" in line for line in rig.logs)


def test_a_failure_that_arrives_with_a_touch_is_read_before_it_can_be_closed():
    rig = Rig()
    future = async_preset(rig)
    future.set_exception(OSError("cannot load"))
    rig.press("push")          # the same pass collects the failure and takes the touch
    assert rig.text()[-1] == "(error) Cannot load"
    rig.press("push")
    assert "(error)" not in rig.text()[-1] and rig.commands == ["preset load 1"]


def test_hardware_updates_without_audio_status():
    rig = Rig()
    rig.app.load_status = lambda: None
    rig.app.load_hardware = lambda now: {"wifi": {"state": "up", "signal": 75, "ip": "192.0.2.9"}, "devices": []}
    rig.open(ui.System())
    assert rig.text()[1] == ">Network [192.0.2.9]"


def test_device_notices_wake_the_display_expire_and_dismiss_on_input():
    rig = Rig(saver_s=1.0, idle_s=2.0)
    hardware = {"devices": [], "wifi": {"state": "up"}, "usb_state": "not attached"}
    rig.app.load_hardware = lambda now: hardware
    rig.step()
    rig.step(3)
    assert rig.app.blank
    hardware["devices"] = [{"identity": "keys", "card": "Keys", "name": "Keys", "midi": True}]
    rig.step()
    assert not rig.app.blank and rig.app.ui.notification.title == "Keys"
    rig.press("back")
    assert not rig.app.ui.notification
    rig.step()
    assert not rig.app.ui.notification


def test_each_screen_gets_the_meters_it_shows_and_only_while_it_is_seen():
    rig = Rig(saver_style='status', saver_s=1, idle_s=3)
    calls = []
    rig.app.load_levels = lambda status, now, enabled: calls.append((status.get('_meter_detail'), enabled)) or {}
    rig.step()
    assert calls[-1] == (None, True)       # the resting screen: the mix
    rig.open(ui.Settings())
    assert calls[-1] == (None, False)
    rig.app.last_input = rig.now
    rig.open(ui.Levels())
    assert calls[-1] == (True, True)       # every input and output
    rig.step(1.5)
    rig.step()
    assert rig.app.saving and calls[-1] == (None, True)
    rig.step(2)
    rig.step()
    assert rig.app.blank and not calls[-1][1]
    rig = Rig(saver_s=1.0)
    rig.app.load_levels = lambda status, now, enabled: calls.append((None, enabled)) or {}
    rig.step(2)
    rig.step()
    assert rig.app.saving and calls[-1] == (None, False)     # the name saver has no figures
