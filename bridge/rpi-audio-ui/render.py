# SPDX-License-Identifier: GPL-3.0-or-later
"""Draws a views.Frame on a sh1106.Canvas. One rule everywhere: inverted is where the cursor is, bold is what you are
acting on, the rest is quiet. A click of the encoder should change few pages: the bus carries a full frame in about
0.1 s. tests/test_render.py checks it; tools/ui-shots.py draws every screen to PNG."""

import gfx
import views
from gfx import BODY, HUGE, TINY, TITLE, H, M, W, box, name, rbox, text

ROW, BIG_ROW, LIST_Y, VISIBLE = 12, 16, 12, 4
PATCH_ROW, PATCH_LEFT, PATCH_RIGHT = 13, 57, 70
DETAIL_ROW, DETAIL_Y, DETAIL_VISIBLE = 11, 20, 4
STRIPS = 8
SWITCH_W = 17


# ---------------------------------------------------------------- components

def switch(c, right, y, state, on=True):
    """17x9 toggle ending at column `right`: on, off, or waiting (chosen, but it cannot run yet)."""
    x = right - SWITCH_W + 1
    if state == "on":
        rbox(c, x, y, right, y + 8, 3, on=on)
        rbox(c, right - 6, y + 2, right - 2, y + 6, 1, on=not on)
        return
    rbox(c, x, y, right, y + 8, 3, fill=False, on=on)
    if state == "off":
        rbox(c, x + 2, y + 2, x + 6, y + 6, 1, on=on)
    else:
        for n in range(3):
            box(c, x + 4 + n * 4, y + 4, x + 5 + n * 4, y + 5, on)


def header(c, title):
    """The title and, like the lettering on a front panel, a line from it to the edge."""
    x = text(c, M, 1, title, limit=W - 16)
    box(c, x + 5, 4, W - 1, 4)


def scrollbar(c, y, height, top, visible, total):
    if total > visible:
        size = max(8, height * visible // total)
        at = y + (height - size) * min(top, total - visible) // (total - visible)
        box(c, W - 2, at, W - 1, at + size - 1)


def segments(db, count):
    return 0 if db is None else max(0, min(count, round((db - views.FLOOR) * count / -views.FLOOR)))


def meter_h(c, x, y, height, count, meter, on=True):
    """`count` segments of 2 pixels and a gap, and the one that marks the peak."""
    lit, peak = segments(meter.db, count), segments(meter.peak, count)
    for n in range(count):
        if n < lit or n == peak - 1:
            box(c, x + n * 3, y, x + n * 3 + 1, y + height - 1, on)


def meter_v(c, x, bottom, width, count, meter):
    lit, peak = segments(meter.db, count), segments(meter.peak, count)
    for n in range(count):
        if n < lit or n == peak - 1:
            box(c, x, bottom - n * 3 - 1, x + width - 1, bottom - n * 3)


def dots(c, count, at, cx, y):
    """Position: small dots, the current one a dash."""
    x = cx - (count * 5 + 1) // 2
    for n in range(count):
        width = 6 if n == at else 2
        box(c, x, y, x + width - 1, y + 1)
        x += width + 3


# ---------------------------------------------------------------- screens

ROW_METER = 12   # segments of the small meter in a list row


def value_width(item):
    if item.switch:
        return SWITCH_W + 4
    if item.meter:
        return ROW_METER * 3 + 4
    return BODY.width(item.value) + 5 if item.value else 0


def list_room(view, item):
    """The pixels a row's name may take."""
    edge = W - 5 if len(view.items) > VISIBLE else W - 1
    return edge - 7 - value_width(item)


def draw_list(c, view, tick):
    """Four rows: the chosen one is taller, inverted and bold. Moving the cursor only touches the two rows
    involved, because their heights add up to the same."""
    header(c, view.title)
    if not view.items:
        paragraph(c, view.empty, 28)
        return
    y, edge = LIST_Y, W - 5 if len(view.items) > VISIBLE else W - 1
    for n in range(view.top, min(view.top + VISIBLE, len(view.items))):
        item, chosen = view.items[n], n == view.cursor
        height, room = BIG_ROW if chosen else ROW, list_room(view, item)
        if chosen:
            rbox(c, 0, y, edge, y + height - 1, 2)
            name(c, 4, y + 2, item.label, room, False, tick)
        else:
            text(c, 4, y + 2, item.label, limit=room)
        if item.switch:
            switch(c, edge - 4, y + (height - 9) // 2, item.switch, not chosen)
        elif item.meter:
            x = edge - 4 - ROW_METER * 3 + 2
            box(c, x, y + height - 4, x + ROW_METER * 3 - 2, y + height - 4, not chosen)
            meter_h(c, x, y + height - 10, 5, ROW_METER, item.meter, not chosen)
        elif item.value:
            text(c, 0, y + (5 if chosen else 2), item.value, on=not chosen, right=edge - 4)
        y += height
    scrollbar(c, LIST_Y, H - LIST_Y, view.top, VISIBLE, len(view.items))


def paragraph(c, string, y, limit=W - 8):
    lines = gfx.wrap(string, limit)[:3]
    for n, line in enumerate(lines):
        text(c, 0, y + n * 11 - (len(lines) - 1) * 4, line, center=W // 2)


def draw_home(c, view, tick):
    """The carousel: the current picture whole, its neighbours half in view."""
    count = len(view.icons)
    for n in (-1, 0, 1):
        gfx.ICONS[view.icons[(view.at + n) % count]](c, 50 + n * 64, 2)
    text(c, 0, 34, view.name, TITLE, center=W // 2)
    text(c, 0, 48, view.info, center=W // 2, limit=W - 2)
    dots(c, count, view.at, W // 2, 61)


def draw_live(c, view, tick):
    name(c, M, 1, view.title, W - 4)
    for y, label, meter in ((18, "IN", view.left), (34, "OUT", view.right)):
        text(c, M, y + 2, label)
        meter_h(c, 24, y, 10, 24, meter)
        box(c, 24, y + 12, 94, y + 12)   # the floor: an empty meter still looks like one
        text(c, 0, y + 1, meter.text, TITLE, right=W - 3)
    x = M
    if view.alert or view.host:
        gfx.art(c, M, 53, gfx.GLYPHS["alert" if view.alert else "host"])
        x = 16
    rate = view.rate if BODY.width(view.note) + BODY.width(view.rate) + 8 <= W - x else ""
    room = W - x - (BODY.width(rate) + 8 if rate else 2)
    text(c, x, 54, gfx.window(view.note, room, BODY, tick) if tick else view.note, limit=room)
    text(c, 0, 54, rate, right=W - 3)


def branch(c, x, y0, y, waits):
    """A cable 10 pixels wide from the row at `y0` to the one at `y`; dotted while it waits."""
    if not waits:
        box(c, x, y0, x + 5, y0 + 1)
        box(c, x + 4, min(y0, y), x + 5, max(y0, y) + 1)
        box(c, x + 4, y, x + 9, y + 1)
        return
    down = 1 if y > y0 else -1
    dots = [(x, y0), (x + 4, y0), (x + 4, y), (x + 8, y)]
    dots += [(x + 4, y0 + down * step) for step in range(4, abs(y - y0) - 2, 4)]
    for a, b in dots:
        box(c, a, b, a + 1, b + 1)


def draw_patch(c, view, tick):
    header(c, view.title)
    if not view.sources:
        paragraph(c, view.empty, 32)
        return
    for n, source in enumerate(view.sources[view.top:view.top + VISIBLE]):
        y, chosen = LIST_Y + n * PATCH_ROW, n + view.top == view.cursor
        if chosen:
            rbox(c, 0, y, PATCH_LEFT, y + PATCH_ROW - 2, 2)
            source = gfx.window(source, PATCH_LEFT - 6, BODY, tick) if tick else source
        text(c, 4, y + 2, source, on=not chosen, limit=PATCH_LEFT - 6)
    y0 = LIST_Y + (view.cursor - view.top) * PATCH_ROW + 5
    room = (W - 3 if len(view.sources) > VISIBLE else W - 1) - PATCH_RIGHT
    shown = view.targets[:VISIBLE]
    if len(view.targets) > VISIBLE:
        shown = (*shown[:-1], (f"+{len(view.targets) - VISIBLE + 1} more", "", False))
    first = min(max(view.cursor - view.top - (len(shown) - 1) // 2, 0), VISIBLE - max(len(shown), 1))
    for n, (target, channels, waits) in enumerate(shown):
        y = LIST_Y + (first + n) * PATCH_ROW + 5
        branch(c, PATCH_LEFT + 1, y0, y, waits)
        channels = f" {channels}" if channels else ""      # they stay whole, and the name is cut
        end = text(c, PATCH_RIGHT, y - 3, target, limit=room - BODY.width(channels) - (2 if channels else 0))
        text(c, end + 2, y - 3, channels)
    if not shown:
        for n, line in enumerate(gfx.wrap(view.hint, room)[:3]):
            text(c, PATCH_RIGHT, 22 + n * 10, line)
    scrollbar(c, LIST_Y, H - LIST_Y, view.top, VISIBLE, len(view.sources))


def draw_cable(c, view, tick):
    """Source, cable, destination. Pips stand for all the destinations: one per screen does not hide the rest."""
    for x, picture in ((0, view.source_picture), (98, view.target_picture)):
        rbox(c, x, 0, x + 29, 23, 3, fill=False)
        gfx.DEVICES[picture](c, x + 4, 4)
    cord(c, 30, 97, 12, view.state, view.midi)
    first = max(0, min(view.at - 4, len(view.states) - 9))
    states = view.states[first:first + 9]
    x = W - M - len(states) * 7 + 2
    channels = f" {view.channels}" if view.channels else ""
    end = text(c, M, 28, view.source, limit=x - 8 - BODY.width(channels))
    text(c, end + 2, 28, channels)
    for n, each in enumerate(states):
        c.rect(x + n * 7, 29, x + n * 7 + 4, 33, fill=each != "off")
        if each == "waiting":
            box(c, x + n * 7 + 1, 30, x + n * 7 + 3, 31, False)
        if n + first == view.at:
            box(c, x + n * 7, 35, x + n * 7 + 4, 36)
    name(c, M, 40, view.target, 102, tick=tick)
    switch(c, W - 3, 41, view.state)
    text(c, M, 55, view.note, limit=W - 4)


def cord(c, x0, x1, y, state, midi):
    """The cable: plugged in, hanging loose, or with an hourglass in it. `midi` has a round plug."""
    def plug(x, y, d):
        for a, b, up, down in (((0, 2, 3, 4), (3, 6, 2, 3), (7, 8, 0, 1)) if midi else ((0, 2, 0, 1), (3, 8, 2, 3))):
            box(c, min(x + a * d, x + b * d), y - up, max(x + a * d, x + b * d), y + down)
    loose = state == "off"
    end, drop, belly = (x1 - 17, 7, 20) if loose else (x1, 0, 32)
    plug(x0, y, 1)
    plug(end, y + drop, -1)
    a, b = x0 + 9, end - 9
    gfx.stroke(c, [(round(a + (b - a) * n / 16), round(y + drop * n / 16 + belly * n / 16 * (1 - n / 16)))
                   for n in range(17)], 2)
    if state == "waiting":
        cx = (x0 + x1) // 2
        box(c, cx - 7, y - 2, cx + 7, y + 11, False)
        gfx.art(c, cx - 3, y + 1, gfx.GLYPHS["wait"])


def draw_mixer(c, view, tick):
    """One strip per channel, inputs first; the chosen one is spelled out on top. More than eight scroll."""
    chosen = view.strips[view.cursor]
    value = "mute" if chosen.muted else "--" if chosen.level is None else f"{chosen.level}%"
    text(c, 0, 1, value, TITLE, right=W - 3)
    name(c, M, 1, chosen.name, 118 - TITLE.width(value), tick=tick)
    first = max(0, min(view.cursor - STRIPS + 2, len(view.strips) - STRIPS))
    shown = view.strips[first:first + STRIPS]
    for side in ("in", "out"):
        group = [n for n, strip in enumerate(shown) if strip.side == side]
        if group:
            x = text(c, group[0] * 16 + 1, 16, side.upper(), TINY)
            box(c, x + 3, 18, group[-1] * 16 + 13, 18)
    for n, strip in enumerate(shown):
        x, top, bottom = n * 16, 24, 53
        box(c, x + 4, top, x + 4, bottom)
        if strip.level is not None:
            y = bottom - 3 - round((bottom - top - 3) * strip.level / 100)
            box(c, x + 1, y - 1, x + 7, y + 4, False)
            rbox(c, x + 1, y, x + 7, y + 3, 0, fill=not strip.muted)
        if strip.muted:
            text(c, x + 9, 36, "M", TINY)
        else:
            meter_v(c, x + 10, bottom, 4, 10, strip.meter)
        if n + first == view.cursor:
            box(c, x, 56, x + 14, 63)
        text(c, 0, 58, strip.short, TINY, n + first != view.cursor, center=x + 7)


def draw_level(c, view, tick):
    name(c, M, 1, view.name, 78, tick=tick)
    text(c, M, 16, view.side)
    if view.muted:
        rbox(c, M, 29, 55, 47, 3)
        text(c, 0, 33, "MUTED", TITLE, False, center=29)
    elif view.level is None:
        for n, line in enumerate(view.note):
            text(c, M, 30 + n * 11, line, limit=80)
    else:
        end = text(c, M, 28, str(view.level), HUGE)
        text(c, end + 4, 38, "%", TITLE)
    text(c, M, 55, view.hint, limit=82)
    top, bottom, x = 2, 61, 93
    for n in range(5):
        y = bottom - 3 - n * (bottom - top - 6) // 4
        box(c, x - 7, y, x - 5, y)
        box(c, x + 6, y, x + 8, y)
    box(c, x, top, x + 1, bottom)
    if view.level is not None:
        y = bottom - 7 - round((bottom - top - 7) * view.level / 100)
        box(c, x - 9, y - 1, x + 10, y + 8, False)
        rbox(c, x - 8, y, x + 9, y + 7, 1, fill=not view.muted)
        box(c, x - 5, y + 3, x + 6, y + 4, view.muted)
    if not view.muted:
        meter_v(c, 110, bottom - 2, 16, 19, view.meter)
    box(c, 110, bottom, 125, bottom)


def choice_lines(view):
    """The question's text as it fits; more than three lines would lose words (tests/test_render.py)."""
    return [line for each in view.lines for line in gfx.wrap(each, W - 2)]


def draw_choice(c, view, tick):
    lines = choice_lines(view)
    if len(lines) > 3:
        lines[2:] = [gfx.clip(" ".join(lines[2:]), W - 2, BODY)]
    top, first, step = {1: (4, 25, 0), 2: (4, 20, 11)}.get(len(lines), (1, 15, 10))
    text(c, 0, top, view.title, TITLE if TITLE.width(view.title) <= W - 2 else BODY, center=W // 2, limit=W - 2)
    for n, line in enumerate(lines):
        text(c, 0, first + n * step, line, center=W // 2)
    for n, label in enumerate(view.buttons):
        x = n * 66 if len(view.buttons) == 2 else 33
        rbox(c, x, 45, x + 61, 62, 3, fill=n == view.chosen)
        font = TITLE if TITLE.width(label) <= 56 else BODY
        text(c, 0, 54 - font.cap // 2, label, font, n != view.chosen, center=x + 31, limit=58)


def draw_scenes(c, view, tick):
    """Eight pads. Inverted: the cursor. A triangle: the loaded scene. A dash: an empty slot."""
    name(c, M, 1, view.title, W - 4, tick=tick)
    text(c, M, 17, view.note, limit=W - 4)
    for n, saved in enumerate(view.saved):
        x, y, on = n % 4 * 33, 29 + n // 4 * 18, n != view.cursor
        rbox(c, x, y, x + 28, y + 15, 3, fill=not on)
        if saved:
            text(c, 0, y + 3, str(n + 1), TITLE, on, center=x + (19 if n == view.active else 15))
            if n == view.active:
                gfx.art(c, x + 6, y + 5, gfx.GLYPHS["play"], on)
        else:
            box(c, x + 13, y + 7, x + 16, y + 8, on)


def draw_detail(c, view, tick):
    name(c, M, 1, view.title, 98 if view.picture else W - 4, tick=tick)
    if view.picture:
        gfx.DEVICES[view.picture](c, 106, 0)
    edge = W - 6 if len(view.rows) > DETAIL_VISIBLE else W - 3
    for n, (label, value) in enumerate(view.rows[view.top:view.top + DETAIL_VISIBLE]):
        y = DETAIL_Y + n * DETAIL_ROW
        text(c, M, y, label, limit=edge - M)
        if value:
            text(c, 0, y, value, right=edge, limit=edge - M - (BODY.width(label) + 6 if label else 0))
    scrollbar(c, DETAIL_Y, H - DETAIL_Y, view.top, DETAIL_VISIBLE, len(view.rows))


def draw_saver(c, view, tick):
    """A small block of text that moves about the glass."""
    font = HUGE if view.big else TITLE
    width = max([font.width(view.title), *(BODY.width(label) + (BODY.width(value) + 12 if value else 0)
                                           for label, value in view.rows)])
    if any(value for _, value in view.rows):
        width = max(width, 96)
    width = min(width, W - 2)
    height = font.cap + 1 + len(view.rows) * 10 + (3 if view.rows else 0)
    x, y = 1 + round(max(0, W - 2 - width) * view.x), 1 + round(max(0, H - 3 - height) * view.y)
    text(c, x, y, view.title, font, limit=W - 2)
    for n, (label, value) in enumerate(view.rows):
        at = y + font.cap + 4 + n * 10
        text(c, x, at, label)
        if value:
            text(c, 0, at, value, right=x + width - 1)


def draw_toast(c, toast):
    """A card over the lower half, taller for a long error, which is written out. An error has a thick frame and its
    sign in a lit block."""
    error, picture = toast.kind == "error", {"success": "check", "plug": "plug", "unplug": "unplug",
                                             "error": "alert"}.get(toast.kind, "info")
    short, room = BODY.width(toast.title) <= 99, 99
    lines = gfx.wrap(toast.detail, room)[:1] if short else gfx.wrap(toast.title, room)
    if len(lines) > 4:
        lines = (*lines[:3], gfx.clip(" ".join(lines[3:]), room, BODY))
    top = 33 if short else 50 - 11 * max(len(lines), 2) + 5
    middle = (top + H - 2) // 2
    box(c, 0, top - 1, W - 1, H - 1, False)
    rbox(c, 0, top, W - 1, H - 2, 3, fill=False, t=2 if error else 1)
    if error:
        rbox(c, 0, top, 20, H - 2, 3)
    gfx.art(c, 6 if error else 8, middle - 4, gfx.GLYPHS[picture], not error)
    if short:
        name(c, 25, middle - (10 if lines else 4), toast.title, room)
    for n, line in enumerate(lines):
        text(c, 25, middle + 4 if short else top + 6 + n * 11, line)


DRAW = {views.List: draw_list, views.Home: draw_home, views.Live: draw_live, views.Patch: draw_patch,
        views.Cable: draw_cable, views.Mixer: draw_mixer, views.Level: draw_level, views.Choice: draw_choice,
        views.Scenes: draw_scenes, views.Detail: draw_detail, views.Saver: draw_saver}


def scrolls(view):
    """Whether the chosen name does not fit, so that it has to scroll."""
    if isinstance(view, views.List) and view.items:
        item = view.items[view.cursor]
        return gfx.overflows(item.label, list_room(view, item))
    if isinstance(view, views.Patch) and view.sources:
        return gfx.overflows(view.sources[view.cursor], PATCH_LEFT - 6)
    if isinstance(view, views.Live):
        return gfx.overflows(view.note, W - 18 if view.alert or view.host else W - 4)
    if isinstance(view, views.Cable):
        return gfx.overflows(view.target, 102)
    if isinstance(view, (views.Level, views.Scenes)):
        return gfx.overflows(getattr(view, "name", "") or getattr(view, "title", ""),
                             78 if isinstance(view, views.Level) else W - 4)
    return False


def draw(canvas, frame):
    """Clears the canvas and draws the frame."""
    canvas.clear()
    DRAW[type(frame.view)](canvas, frame.view, frame.tick)
    if frame.toast:
        draw_toast(canvas, frame.toast)
    if frame.busy:
        box(canvas, W - 11, 0, W - 1, 9, False)
        gfx.art(canvas, W - 9, 1, gfx.GLYPHS["wait"])
    return canvas
