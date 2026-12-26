# SPDX-License-Identifier: GPL-3.0-or-later
"""How the display's views are drawn (bridge/rpi-audio-ui/render.py and gfx.py), and what a change costs on the bus."""

import dataclasses
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge" / "rpi-audio-ui"))
import gfx  # noqa: E402
import render  # noqa: E402
import sh1106  # noqa: E402
import ui  # noqa: E402
import views  # noqa: E402

LONG = "An unusually long name for an audio device, longer than the display"
FULL = views.Meter(-3, -1)


class Link:
    def __init__(self):
        self.sent = []

    def write(self, data):
        self.sent.append(list(data))


class Glass(sh1106.Canvas):
    """A canvas that remembers what was drawn outside of it."""

    def __init__(self):
        super().__init__()
        self.outside = []

    def pixel(self, x, y, on=True):
        if not (0 <= x < sh1106.WIDTH and 0 <= y < sh1106.HEIGHT):
            self.outside.append((x, y))
        super().pixel(x, y, on)


def draw(view, toast=None, **frame):
    return render.draw(Glass(), views.Frame(view, toast, **frame))


def pixels(canvas):
    return b"".join(bytes(page) for page in canvas.pages)


def item(n, **extra):
    return views.Item(f"{LONG} {n}", **extra)


STRIPS = tuple(views.Strip(LONG, "ABC", "in" if n < 6 else "out", (None, 0, 50, 100)[n % 4], n == 3, FULL)
               for n in range(12))
VIEWS = {
    "list": views.List(LONG, (item(1, value="connected"), item(2, switch="on"), item(3, switch="waiting"),
                              item(4, meter=FULL), item(5)), 4, 1),
    "short list": views.List("Audio", (views.Item("One", switch="off"),)),
    "empty list": views.List("Audio", empty=LONG),
    "home": views.Home(tuple(gfx.ICONS), 6, "Levels", LONG),
    "live": views.Live(LONG, FULL, views.Meter(0, 0, True), LONG, "44.1 kHz", True),
    "live, quiet": views.Live("Hub", views.Meter(), views.Meter(-60), "Host asleep", "", host=True),
    "patch": views.Patch(LONG, (LONG,) * 6, 5, 2, tuple((LONG, "13-14", n % 2 == 0) for n in range(6))),
    "patch, free": views.Patch("Audio from", ("Mixer",), hint="Push to connect"),
    "patch, empty": views.Patch("Audio from", empty="Plug in a device"),
    "cable": views.Cable(LONG, "box", LONG, "host", ("on", "off", "waiting") * 5, 14, LONG, "13-14"),
    "midi cable": views.Cable("Keys", "keys", "Box", "box", ("off",), 0, "Push to connect", midi=True),
    "mixer": views.Mixer(STRIPS, 11),
    "one strip": views.Mixer(STRIPS[:1], 0),
    "level": views.Level(LONG, "Sound from it", 100, False, FULL, "Push: mute"),
    "level, unknown": views.Level("Mixer", "Sound to it", None, False, views.Meter(), "Push: mute",
                                  ("Not set yet", "Turn to set it")),
    "level, muted": views.Level("Mixer", "Sound to it", 0, True, views.Meter(), "Push: unmute"),
    "choice": views.Choice(LONG, (LONG, LONG), ("Cancel", "Shut down"), 1),
    "one button": views.Choice("No problems", ("All is well",), ("OK",)),
    "scenes": views.Scenes(LONG, "Loaded, then changed", (True, False) * 4, 7, 0),
    "detail": views.Detail(LONG, ((LONG, LONG), ("Rate", "48 kHz"), (LONG, None), ("", "x"), ("a", "b")), 1, "net"),
    "saver": views.Saver(LONG, (("CPU", "10%"),), 1, 1),
    "big saver": views.Saver("12:34", (("Scene", None),), 1, 1, True)}


def test_every_kind_of_view_has_an_example_here():
    assert {type(v) for v in VIEWS.values()} == set(render.DRAW)


@pytest.mark.parametrize("name", VIEWS)
def test_a_view_is_drawn_whatever_the_length_of_its_names_and_stays_on_the_glass(name):
    for tick in (0, 7, 500):
        for toast in (None, views.Toast(LONG, LONG, "error"), views.Toast("Keys", "Connected", "plug")):
            canvas = draw(VIEWS[name], toast, tick=tick, busy=bool(tick))
            assert any(pixels(canvas))
    # The carousel's neighbours are cut by the edges on purpose; nothing else may be.
    assert not canvas.outside or name == "home"
    assert views.plain(views.Frame(VIEWS[name]))


@pytest.mark.parametrize("style", ui.SAVER_STYLES)
def test_a_screensaver_stays_on_the_glass_and_lights_no_pixel_for_long(style):
    lit, count = {}, 60
    for n in range(count):
        canvas = render.draw(Glass(), ui.saver(style, n * ui.SAVER_STEP_S, status={"presets": []}))
        assert not canvas.outside
        for y, x in ((y, x) for y in range(64) for x in range(128) if canvas.get(x, y)):
            lit[x, y] = lit.get((x, y), 0) + 1
    assert max(lit.values()) < count * 0.75


def test_the_fonts_have_every_printable_character_and_a_sign_for_the_rest():
    for font in (gfx.BODY, gfx.TITLE):
        assert all(font.width(chr(c)) > 0 for c in range(33, 127)), font
        drawn = {}
        for char in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789":
            canvas = sh1106.Canvas()
            gfx.text(canvas, 0, 2, char, font)
            drawn.setdefault(pixels(canvas), []).append(char)
        assert [same for same in drawn.values() if len(same) > 1] in ([], [["O", "0"]])
    canvas, other = sh1106.Canvas(), sh1106.Canvas()
    gfx.text(canvas, 0, 0, "\u4e2d")
    gfx.text(other, 0, 0, "?")
    assert pixels(canvas) == pixels(other)


def test_text_that_does_not_fit_is_cut_and_the_chosen_one_scrolls_to_its_end():
    assert gfx.clip("Mixer", 100, gfx.BODY) == "Mixer"
    assert gfx.BODY.width(gfx.clip(LONG, 60, gfx.BODY)) <= 60
    windows = [gfx.window(LONG, 60, gfx.BODY, tick) for tick in range(300)]
    assert windows[1] == windows[0] and any(w.rstrip().endswith("display") for w in windows)
    assert windows[0] == LONG and all(gfx.BODY.width(w) <= 60 for w in windows if w != LONG)
    assert all(gfx.BODY.width(line) <= 80 for line in gfx.wrap(LONG, 80))
    assert " ".join(gfx.wrap(LONG, 80)) == LONG
    assert render.scrolls(VIEWS["list"]) and not render.scrolls(VIEWS["short list"])


def test_states_look_different():
    cable = VIEWS["midi cable"]
    for view, field, values in ((cable, "states", (("on",), ("off",), ("waiting",))), (cable, "midi", (True, False)),
                                (VIEWS["level"], "muted", (True, False)), (VIEWS["scenes"], "active", (0, 2, None))):
        assert len({pixels(draw(dataclasses.replace(view, **{field: v}))) for v in values}) == len(values)
    kinds = [pixels(draw(VIEWS["saver"], views.Toast("Mixer", "x", kind)))
             for kind in ("success", "error", "plug", "unplug", "info")]
    assert len(set(kinds)) == 5


def sent_bytes(before, after):
    link, canvas = Link(), sh1106.Canvas()
    screen = sh1106.Display(link)
    screen.show(render.draw(canvas, views.Frame(before)))
    link.sent.clear()
    screen.show(render.draw(canvas, views.Frame(after)))
    return sum(len(packet) for packet in link.sent)


@pytest.mark.parametrize("before, after, limit", [
    # A whole frame is 1 kB, 0.1 s on the bus. What repeats while turning must be a part of it.
    (views.List("System", tuple(views.Item(f"Row {n}") for n in range(4)), 0),
     views.List("System", tuple(views.Item(f"Row {n}") for n in range(4)), 1), 700),
    (VIEWS["level, muted"], dataclasses.replace(VIEWS["level, muted"], level=5), 300),
    (dataclasses.replace(VIEWS["level"], level=50), dataclasses.replace(VIEWS["level"], level=55), 500),
    (VIEWS["mixer"], dataclasses.replace(VIEWS["mixer"], cursor=10), 700),
    (VIEWS["live"], dataclasses.replace(VIEWS["live"], left=views.Meter(-4, -1)), 200)])
def test_a_small_change_does_not_send_the_whole_picture(before, after, limit):
    assert 0 < sent_bytes(before, after) < limit


def screenshot_tool():
    pytest.importorskip("PIL")
    spec = importlib.util.spec_from_file_location("ui_shots", ROOT / "tools" / "ui-shots.py")
    shots = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shots)
    return shots


@pytest.mark.parametrize("kind", ["snapshot", "preset", "reservations"])
def test_no_question_loses_words(kind):
    """What a question warns about comes last: it must not be what is cut, not even after a long name."""
    shots = screenshot_tool()
    status = json.loads(json.dumps(shots.demo_status()))
    long = "the-host-of-the-big-studio-upstairs"
    status["host_profiles"].append(long)
    status["host_profile_details"][long] = {"origin": "user", "kind": kind, "preset": 1, "preset_available": True}
    asked = [(path, face.render(status, 0.0).view) for path, face in shots.walk(ui, status, shots.HARDWARE, 6)]
    asked = [(path, view) for path, view in asked if isinstance(view, views.Choice)]
    assert sum(long in path for path, _ in asked) >= 4      # used, linked, saved over, deleted
    for path, view in asked:
        assert len(render.choice_lines(view)) <= 3, path


def test_the_screenshot_tool_walks_every_screen(tmp_path):
    shots = screenshot_tool()
    status = json.loads(json.dumps(shots.demo_status()))
    found = shots.walk(ui, status, shots.HARDWARE, 6)
    seen = {type(face.screen).__name__ for _, face in found}
    screens = {name for name, cls in vars(ui).items() if isinstance(cls, type) and issubclass(cls, ui.Screen)}
    assert screens - seen == {"Screen", "Menu", "Info", "PatchMenu", "CableMenu"}      # the common parts
    for path, face in found:
        canvas = render.draw(Glass(), face.render(status, 0.0))
        assert not canvas.outside or isinstance(face.screen, ui.Home), path


def test_the_terminal_simulator_draws_the_same_pixels():
    spec = importlib.util.spec_from_file_location("ui_sim", ROOT / "tools" / "ui-sim.py")
    sim = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sim)
    face, service = ui.UI(), sim.Service()
    for event in ("push", "push", "push", "push"):      # the mixer's sound to the line output
        for command in face.handle(event, service.status()):
            assert service.run(command) == ""
    assert service.status()["routes"][0]["dst"] == "local-dac"
    frame = face.render(service.status())
    lines, canvas = sim.picture(frame), render.draw(sh1106.Canvas(), frame)
    assert len(lines) == 32 and {len(line) for line in lines} == {128}
    assert all((lines[y // 2][x] in ("\u2588" + "\u2580\u2584"[y % 2])) == canvas.get(x, y)
               for y in range(64) for x in range(128))
