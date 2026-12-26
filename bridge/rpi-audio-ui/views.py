# SPDX-License-Identifier: GPL-3.0-or-later
"""What a screen shows, as plain data: ui.py builds one of these views, render.py draws it, and two equal frames
need no redraw. plain() writes a frame as text for the tests."""

import math
from dataclasses import dataclass, field

FLOOR = -60   # dBFS: the bottom of every meter


@dataclass(frozen=True)
class Meter:
    """A peak level in whole dBFS; `db` None when there is no measurement, `peak` the held maximum."""
    db: int | None = None
    peak: int | None = None
    clip: bool = False

    @property
    def text(self):
        return "--" if self.db is None else "CLIP" if self.clip else "-inf" if self.db <= FLOOR else str(self.db)


def meter(amplitude):
    """A Meter from a linear peak (a number, or meters.Level with its peak hold and clip latch)."""
    if amplitude is None or not math.isfinite(amplitude) or amplitude < 0:
        return Meter()

    def db(value):
        return max(FLOOR, round(20 * math.log10(max(value, 1e-6))))
    peak = getattr(amplitude, "peak", None)
    return Meter(min(db(amplitude), 0), min(db(peak), 0) if peak else None,
                 amplitude >= 1 or bool(getattr(amplitude, "clipped", False)))


@dataclass(frozen=True)
class Item:
    """A list row: its name and, on the right, a value, a switch ("on", "off", "waiting") or a meter."""
    label: str
    value: str = ""
    switch: str = ""
    meter: Meter | None = None


@dataclass(frozen=True)
class List:
    title: str
    items: tuple = ()
    cursor: int = 0
    top: int = 0
    empty: str = "Nothing here"


@dataclass(frozen=True)
class Home:
    icons: tuple      # the pictures, in order
    at: int
    name: str
    info: str


@dataclass(frozen=True)
class Live:
    """The resting screen: what is loaded, what goes in and out, and what the host does (or what is wrong)."""
    title: str
    left: Meter
    right: Meter
    note: str
    rate: str = ""
    alert: bool = False
    host: bool = False


@dataclass(frozen=True)
class Patch:
    """Sources on the left; from the chosen one, a cable to each of its `targets` ((name, channels, waiting), ...)."""
    title: str
    sources: tuple = ()
    cursor: int = 0
    top: int = 0
    targets: tuple = ()
    hint: str = ""
    empty: str = "Nothing here"


@dataclass(frozen=True)
class Cable:
    """One source, one destination and the cable between them; `states` has every destination's."""
    source: str
    source_picture: str
    target: str
    target_picture: str
    states: tuple
    at: int
    note: str
    channels: str = ""
    midi: bool = False

    @property
    def state(self):
        return self.states[self.at]


@dataclass(frozen=True)
class Strip:
    name: str
    short: str
    side: str            # "in" (its sound) or "out" (what it gets)
    level: int | None
    muted: bool = False
    meter: Meter = Meter()


@dataclass(frozen=True)
class Mixer:
    strips: tuple
    cursor: int


@dataclass(frozen=True)
class Level:
    name: str
    side: str
    level: int | None
    muted: bool
    meter: Meter
    hint: str
    note: tuple = ()     # what to say instead of a level that is not known


@dataclass(frozen=True)
class Choice:
    title: str
    lines: tuple
    buttons: tuple       # one or two
    chosen: int = 0


@dataclass(frozen=True)
class Scenes:
    title: str
    note: str
    saved: tuple         # eight flags
    cursor: int          # 0 to 7
    active: int | None = None


@dataclass(frozen=True)
class Detail:
    """Label and value rows; a row whose value is None is a line of text."""
    title: str
    rows: tuple
    top: int = 0
    picture: str = ""


@dataclass(frozen=True)
class Saver:
    """Drawn `x`, `y` (0 to 1) of the way across the free space, so that no pixel stays lit."""
    title: str
    rows: tuple = ()
    x: float = 0.0
    y: float = 0.0
    big: bool = False


@dataclass(frozen=True)
class Toast:
    title: str
    detail: str = ""
    kind: str = "info"   # success, error, plug, unplug or info


@dataclass(frozen=True)
class Frame:
    view: object
    toast: Toast | None = None
    busy: bool = False
    tick: int = field(default=0)   # steps of a scrolling name; 0 unless one is on the screen


def plain(frame):
    """The frame as lines of text: what is written on the display, `>` before the chosen one."""
    view, lines = frame.view, []

    def item(row, chosen):
        extra = row.value or row.switch or (row.meter.text if row.meter else "")
        return (">" if chosen else " ") + row.label + (f" [{extra}]" if extra else "")
    if isinstance(view, List):
        lines = [view.title, *(item(row, n == view.cursor) for n, row in enumerate(view.items))]
        lines += [] if view.items else [view.empty]
    elif isinstance(view, Home):
        lines = [view.name, view.info]
    elif isinstance(view, Live):
        lines = [view.title, f"IN {view.left.text}", f"OUT {view.right.text}",
                 ("! " if view.alert else "") + view.note, view.rate]
    elif isinstance(view, Patch):
        lines = [view.title, *((">" if n == view.cursor else " ") + name for n, name in enumerate(view.sources))]
        lines += [f"-> {name} {channels}".rstrip() + (" [waiting]" if waits else "")
                  for name, channels, waits in view.targets]
        lines += [view.hint] if view.hint else []
        lines += [] if view.sources else [view.empty]
    elif isinstance(view, Cable):
        lines = [f"{view.source} {view.channels}".strip(), f"{view.target} [{view.state}]", view.note]
    elif isinstance(view, Mixer):
        lines = [(">" if n == view.cursor else " ") + f"{s.name} {s.side} "
                 + ("muted" if s.muted else "--" if s.level is None else f"{s.level}%")
                 for n, s in enumerate(view.strips)]
    elif isinstance(view, Level):
        level = view.note if view.level is None else (f"{view.level}%",)
        lines = [view.name, view.side, *(("MUTED",) if view.muted else level), view.hint]
    elif isinstance(view, Choice):
        lines = [view.title, *view.lines,
                 *((">" if n == view.chosen else " ") + b for n, b in enumerate(view.buttons))]
    elif isinstance(view, Scenes):
        lines = [view.title, view.note]
    elif isinstance(view, (Detail, Saver)):
        lines = [view.title, *(label if value is None else f"{label}: {value}" for label, value in view.rows)]
    if frame.toast:
        lines += [f"({frame.toast.kind}) {frame.toast.title}"] + ([frame.toast.detail] if frame.toast.detail else [])
    return lines
