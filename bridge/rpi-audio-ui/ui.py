# SPDX-License-Identifier: GPL-3.0-or-later
"""rpi-audio's small-display interface: a state machine from an encoder with three buttons to what a screen shows
(views.py), and from what the user does to the commands of docs/MIDI.md. It reads the service's status
(status.json) and only ever answers with command strings (`route A B src=1 dst=1`, `mute ID in on`,
`preset load 2`...), the same ones the command line and the MIDI control port take, so the display is
one more client and the audio never depends on it. Nothing here touches hardware or the system:
tests/test_ui.py checks it, tools/ui-sim.py plays it in a terminal, tools/ui-shots.py draws every screen.

Events: "cw" and "ccw" (the encoder turns), "push" (its button), "confirm" (the same as push) and "back".

The tree: Live (what goes in and out) > Home (a carousel) > Audio, Levels, Scenes, MIDI, Check, System, Power."""

import re
import time
from dataclasses import replace

import gfx
import health
import render
import views
from health import HOST, alone, known_name

LEVEL_STEP = 5             # percent per encoder click
LEVEL_DEFAULT = 80         # where an edit starts when the device has no stored level
OPTIMISM_S = 5.0           # how long a change is shown as made while the status has not caught up
BUSY_S = 0.5               # a command that takes longer than this shows an hourglass
SIDES = (("in", "In"), ("out", "Out"))   # a device's capture (what it sends) and playback (what it gets)
EVENTS = ("cw", "ccw", "push", "confirm", "back")
NO_SERVICE = "Audio service off"
REPLACES = re.compile(r"preset load |engine |host (?!(?:save|preset|delete|rename) )")  # these change the whole setup

# The Display screen: each row cycles through these on a press. A choice is a `ui KEY VALUE` command, which the
# display service applies itself (uiservice.App.set_pref) instead of sending it to rpi-audiod.
SLEEP_STEPS = (0, 15, 30, 60, 120, 300, 600)       # seconds without input before the display goes dark; 0 never
SAVER_STEPS = (0, 10, 20, 30, 60, 120, 300)        # ... before the screensaver; 0 off
SAVER_STYLES = ("bounce", "clock", "status")
CONTRAST_STEPS = (0x1A, 0x40, 0x7F, 0xBF, 0xFF)    # the panel's contrast register: 10, 25, 50, 75 and 100 %
SAVER_STEP_S = 6.0                                  # the screensaver's picture moves this often
PREFS = {"idle_s": 60, "saver_s": 30, "saver_style": "bounce", "contrast": 0x7F, "flip": False,
         "invert_encoder": False}


# ---------------------------------------------------------------- reading the status

def device_label(dev):
    return dev.get("name") or dev.get("card") or dev.get("identity", "?")


def inventory(status, hardware):
    """Merge physical cards with routing state; MIDI ports belong to their physical device, not extra devices."""
    devices = [{**d} for d in hardware.get("devices", [])]
    for dev in devices:
        name = hardware.get("assignments", {}).get("names", {}).get(dev["identity"], {}).get("name")
        if name:
            dev["name"] = name
    for source in status.get("devices", []):
        if source.get("virtual"):
            continue
        target = next((d for d in devices if d.get("identity") == source.get("identity")
                       or (d.get("card") and d.get("card") == source.get("card"))), None)
        if target is None:
            target = {}
            devices.append(target)
        target.update(source)
    for port in status.get("midi_ports", []):
        target = next((d for d in devices if d.get("identity") == port["identity"]), None)
        if target is None:
            if "devices" in hardware:
                # The physical scan already includes MIDI-only cards, whose routing identity
                # may not be available in the status. Do not count their ports a second time.
                continue
            target = {"identity": port["identity"], "name": port.get("name", port["identity"])}
            devices.append(target)
        target["midi"] = True
    for endpoint in (status.get("midi") or {}).get("endpoints", []):
        identity = endpoint["endpoint"].rsplit("/", 1)[0]
        target = next((d for d in devices if d.get("identity") == identity), None)
        if target is not None:
            target["midi"] = True
    return devices


def device_mode(dev):
    if dev.get("local"):
        return "Line output"
    parts = [text for text, there in (("audio in", "in" in dev), ("audio out", "out" in dev), ("MIDI", dev.get("midi")))
             if there]
    if parts[:2] == ["audio in", "audio out"]:
        parts[:2] = ["audio"]
    return " + ".join(parts)[:1].upper() + " + ".join(parts)[1:] if parts else "Unknown"


def bridge_state(status, hardware):
    """USB enumeration alone does not mean the audio bridge is running."""
    if status.get("standalone"):
        return "LOC"
    state = hardware.get("usb_state", "unknown")
    if state == "unknown":
        connected = (status.get("midi") or {}).get("host_connected")
        state = "configured" if connected else "unknown" if connected is None else "not attached"
    if state == "suspended":
        return "SUSP"
    if state == "not attached":
        return "OFF"
    if state != "configured":
        return "?" if state == "unknown" else "WAIT"
    if not (status.get("host_playback_rate") or status.get("host_capture_rate")):
        return "IDLE"
    if status.get("feeder") == "silence":
        return "SIL"
    return "LIVE" if status.get("jack_ready") and status.get("feeder") == "jack" else "WAIT"


HOST_STATES = {"LOC": "Not used", "SUSP": "Host asleep", "OFF": "No USB host", "WAIT": "Host starting",
               "IDLE": "Host audio off", "SIL": "Host gets silence", "LIVE": "Host audio on", "?": "Host unknown"}
MODES = (("All outputs", "hub"), ("USB host only", "host"), ("DAC only", "standalone"))


def pair_count(channels):
    return max((channels + 1) // 2, 1)


def pair_text(pair, channels):
    """1-2, 3-4... or 5 for the last channel of an odd number."""
    first, last = 2 * pair - 1, min(2 * pair, channels)
    return f"{first}-{last}" if last > first else str(first)


def pair_names(info, pair):
    """The names of a pair's channels, short: "Amp" for Amp L and Amp R, "Kick/Snare" for two of their own."""
    names = [n for n in (info.get("names") or [])[2 * pair - 2:2 * pair] if n]
    if len(names) == 2:
        stem = re.match(r"(.+?)[ -]*(?:L|R|1|2|left|right)$", names[0], re.I)
        if stem and names[1].lower().startswith(stem[1].lower()):
            return stem[1]
    return "/".join(names)


def stored_routes(status):
    """{(src, dst, src pair, dst pair): waiting reason or None} from the status, for this audio mode."""
    return {(r["src"], r["dst"], r.get("src_pair") or 1, r.get("dst_pair") or 1): r.get("waiting")
            for r in health.routes(status)}


def midi_ends(status, side):
    """[(label, endpoint)] for the MIDI ports that send (`side` "in") or receive ("out"), from the status's
    midi_ports. The endpoint is IDENTITY/PORT; a device with several such ports gets the port number in its label
    (from 1), as the sequencer numbers them from 0."""
    ports = [p for p in status.get("midi_ports", []) if p.get(side)]
    many = {p["identity"] for p in ports if sum(q["identity"] == p["identity"] for q in ports) > 1}
    return [((p.get("name") or p["identity"]) + (f" {p['port'] + 1}" if p["identity"] in many else ""),
             f"{p['identity']}/{p['port']}") for p in ports]


def stored_midi_routes(status):
    """{(src endpoint, dst endpoint): waiting reason or None} from the status."""
    return {(r["src"], r["dst"]): r.get("waiting") for r in status.get("midi_routes", [])}


def picture(status, identity):
    """Which drawing stands for a device."""
    dev = next((d for d in status.get("devices", []) if d["identity"] == identity), None)
    if identity == HOST:
        return "host"
    if identity.startswith("network-"):
        return "net"
    if dev is None:
        return "keys" if any(p["identity"] == identity for p in status.get("midi_ports", [])) else "box"
    return "dac" if dev.get("local") else "box"


def plural(count, noun):
    return f"{count} {noun}" + ("" if count == 1 else "s")


def kilohertz(rate):
    return f"{rate / 1000:g} kHz" if rate else "--"


# ---------------------------------------------------------------- the screens' common parts

class Screen:
    """`meters`: the levels the service must read while it is up: "mix" (IN and OUT), "detail" (every endpoint)."""
    meters = ""

    def handle(self, event, ui, status, now):
        if event == "back" and len(ui.stack) > 1:
            ui.stack.pop()
        return []

    def view(self, ui, status, now):
        raise NotImplementedError


class Menu(Screen):
    """A list the encoder moves through; a press acts on the row. A payload names what its row stands for, never its
    state: when the list changes under the cursor (a device comes or goes), the cursor stays on the same thing."""
    title = ""
    empty = "Nothing here"
    needs_service = False    # True: without the service there is nothing to show or change
    wraps = False

    def __init__(self):
        self.cursor, self.top, self.mark = None, 0, None
        self.listed = {}

    def keep(self, here, used):
        """`here` and then what is `used` without being here. What was listed stays while the screen is open: a cable
        that was just cut leaves its row, so another press connects it again and never acts on a neighbour."""
        self.listed.update(dict.fromkeys(used))
        return list(dict.fromkeys([*here, *self.listed]))

    def items(self, ui, status, now):
        """[(views.Item, payload)]"""
        raise NotImplementedError

    def heading(self, ui, status):
        return self.title

    def initial(self, ui, status, items):
        """The row to start on."""
        return 0

    def select(self, ui, payload, status, now):
        """A press on a row: opens what the payload builds."""
        ui.stack.append(payload())
        return []

    def rows(self, ui, status, now):
        items = [] if self.needs_service and not status else self.items(ui, status, now)
        if self.cursor is None:
            self.cursor = self.initial(ui, status, items) if items else 0
        elif self.mark is not None:
            self.cursor = next((n for n, (_, payload) in enumerate(items) if payload == self.mark), self.cursor)
        self.cursor = min(self.cursor, max(len(items) - 1, 0))
        self.mark = items[self.cursor][1] if items else None
        self.top = min(max(self.top, self.cursor - render.VISIBLE + 1), self.cursor,
                       max(len(items) - render.VISIBLE, 0))
        return items

    def handle(self, event, ui, status, now):
        items = self.rows(ui, status, now)
        if event == "back":
            return super().handle(event, ui, status, now)
        if items and event in ("cw", "ccw"):
            step = self.cursor + (1 if event == "cw" else -1)
            self.cursor = step % len(items) if self.wraps else min(max(step, 0), len(items) - 1)
            self.mark = items[self.cursor][1]
        elif items:
            return self.select(ui, items[self.cursor][1], status, now) or []
        return []

    def view(self, ui, status, now):
        items = self.rows(ui, status, now)
        return views.List(self.heading(ui, status), tuple(item for item, _ in items), self.cursor, self.top,
                          self.nothing(status))

    def nothing(self, status):
        return NO_SERVICE if self.needs_service and not status else self.empty


class Choice(Screen):
    """A question with one or two answers. An answer is (label, function(ui) -> commands or None); the screen is
    closed first. What cannot be undone starts on the harmless answer."""

    def __init__(self, title, lines, answers, chosen=0):
        self.title, self.lines, self.answers, self.chosen = title, tuple(lines), answers, chosen

    def handle(self, event, ui, status, now):
        if event in ("cw", "ccw"):
            self.chosen = min(max(self.chosen + (1 if event == "cw" else -1), 0), len(self.answers) - 1)
        elif event == "back":
            ui.stack.pop()
        else:
            ui.stack.pop()
            return self.answers[self.chosen][1](ui) or []
        return []

    def view(self, ui, status, now):
        return views.Choice(self.title, self.lines, tuple(label for label, _ in self.answers), self.chosen)


def nothing(ui):
    return []


def confirm(title, lines, label, commands, done, chosen=0):
    """Cancel or do it; `done` is what the display says once the service has accepted it."""
    def run(ui):
        ui.say(done)
        return list(commands)
    return Choice(title, lines, [("Cancel", nothing), (label, run)], chosen)


class Info(Screen):
    """Read-only rows; the encoder scrolls."""
    title = ""

    def __init__(self):
        self.top = 0

    def heading(self, ui, status):
        return self.title

    def picture(self, ui, status):
        return ""

    def details(self, ui, status):
        """[(label, value)]; a value of None makes the label a paragraph."""
        return []

    def folded(self, ui, status):
        """The rows as they fit: a value too long for its row goes on the next ones, a paragraph wraps."""
        rows, room = [], gfx.W - 10
        for label, value in self.details(ui, status):
            if value is None:
                rows += [(line, None) for line in gfx.wrap(label, room)]
            elif gfx.BODY.width(f"{label} {value}") + 4 <= room:
                rows.append((label, str(value)))
            else:
                rows += [(label, "")] + [("", line) for line in gfx.wrap(str(value), room - 4)]
        return tuple(rows)

    def handle(self, event, ui, status, now):
        last = max(len(self.folded(ui, status)) - render.DETAIL_VISIBLE, 0)
        if event in ("cw", "ccw"):
            self.top = min(max(self.top + (2 if event == "cw" else -2), 0), last)
        elif event == "back":
            ui.stack.pop()
        return []

    def view(self, ui, status, now):
        rows = self.folded(ui, status)
        self.top = min(self.top, max(len(rows) - render.DETAIL_VISIBLE, 0))
        return views.Detail(self.heading(ui, status), rows, self.top, self.picture(ui, status))


# ---------------------------------------------------------------- the resting screen and the carousel

class Live(Screen):
    """What is loaded, what goes in and out, and what the host does; when something stops the sound, that instead."""
    meters = "mix"

    def handle(self, event, ui, status, now):
        if event != "back":
            home = Home()
            if any(p.blocking for p in health.problems(status, ui.hardware)):
                home.cursor = home.places.index("check")    # the screen says that something is wrong: go there
            ui.stack.append(home)
        return []

    def view(self, ui, status, now):
        scene = status.get("active_scene")
        title = scene["name"] if scene else {"hub": "Audio hub", "standalone": "DAC only", "host": "USB audio"}.get(
            status.get("engine_mode"), "rpi-audio")
        found = health.problems(status, ui.hardware)
        flowing = health.flowing(status)
        wrong = next((p for p in found if p.blocking or not flowing), None)
        base = status.get("standalone") or status.get("hub")
        rate = base.get("rate", 0) if base else max(status.get("host_playback_rate", 0),
                                                    status.get("host_capture_rate", 0))
        state = bridge_state(status, ui.hardware)
        return views.Live(title, views.meter(ui.levels.get("in")), views.meter(ui.levels.get("out")),
                          wrong.title if wrong else HOST_STATES[state], kilohertz(rate) if rate else "",
                          alert=bool(wrong and wrong.blocking), host=not wrong and state not in ("OFF", "LOC", "?"))


class Home(Menu):
    """The carousel: seven places, endless, each with one live line."""
    wraps = True
    places = ("audio", "levels", "scenes", "midi", "check", "system", "power")

    def items(self, ui, status, now):
        return [(views.Item(name), (key, build)) for key, name, build in (
            ("audio", "Audio", AudioFrom), ("levels", "Levels", Levels), ("scenes", "Scenes", Scenes),
            ("midi", "MIDI", MidiFrom), ("check", "Check", Check), ("system", "System", System),
            ("power", "Power", Power))]

    def select(self, ui, payload, status, now):
        ui.stack.append(payload[1]())
        return []

    def line(self, key, ui, status, now):
        if key == "power":
            return "Shut down or restart"
        if key == "system":
            machine = ui.hardware.get("machine", {})
            parts = [f"{machine['temperature']:.0f} \u00b0C"] if machine.get("temperature") is not None else []
            parts += [f"CPU {machine['cpu_pct']:.0f}%"] if machine.get("cpu_pct") is not None else []
            return ", ".join(parts) or "Network, display, host"
        if not status:
            return NO_SERVICE
        if key == "audio" or key == "midi":
            stored = (stored_routes(status) if key == "audio" else stored_midi_routes(status)).values()
            on, waiting = sum(not w for w in stored), sum(bool(w) for w in stored)
            if key == "audio" and not alone(status) and not stored:
                return "Straight to the host"
            return f"{on} active, {waiting} waiting" if waiting else f"{on} active" if on else "Nothing connected"
        if key == "levels":
            muted = [s for s in strips(ui, status, now) if s.muted]
            return "Nothing muted" if not muted else f"{muted[0].name} muted" if len(muted) == 1 else \
                f"{len(muted)} muted"
        if key == "scenes":
            return (status.get("active_scene") or {}).get("name") or plural(len(status.get("presets", [])), "scene")
        found = health.problems(status, ui.hardware)
        return "No problems" if not found else found[0].title if len(found) == 1 else f"{len(found)} things to see"

    def view(self, ui, status, now):
        items = self.rows(ui, status, now)
        return views.Home(tuple(payload[0] for _, payload in items), self.cursor, items[self.cursor][0].label,
                          self.line(items[self.cursor][1][0], ui, status, now))


# ---------------------------------------------------------------- audio: source > channels > destination

def device_of(status, identity):
    return next((d for d in status.get("devices", []) if d["identity"] == identity), None)


def channels_of(status, identity, side):
    """How many channels a device's side has; 0 when it is absent."""
    return ((device_of(status, identity) or {}).get(side) or {}).get("channels", 0)


def end_text(ui, status, identity, side, pair):
    """The other end of a route, short: its name and, when it has more than one pair, its channels."""
    channels = channels_of(status, identity, side)
    label = "Host" if identity == HOST else known_name(status, ui.hardware, identity)
    many = pair_count(channels) > 1 or identity == HOST or pair > 1
    return label, pair_text(pair, channels or 2 * pair) if many else ""


def live_routes(ui, status, now):
    """The stored routes with the user's last changes on top: {(src, dst, src pair, dst pair): waiting}."""
    routes = stored_routes(status)
    for key in [k for k in ui.overlay if k[0] == "route"]:
        if ui.shown(key, key[1:] in routes, now):
            routes.setdefault(key[1:], None)
        else:
            routes.pop(key[1:], None)
    return routes


def route_state(waitings):
    """on, waiting or off for the routes behind one switch."""
    waitings = list(waitings)
    return "off" if not waitings else "waiting" if all(waitings) else "on"


def toggle_route(ui, status, now, key):
    """Connects or cuts exactly one route: an unroute without its pairs would cut every one of the device's."""
    on = key in live_routes(ui, status, now)
    ui.overlay[("route", *key)] = (not on, now + OPTIMISM_S)
    src, dst, src_pair, dst_pair = key
    if not on:
        others = [known_name(status, ui.hardware, k[0]) for k in stored_routes(status)
                  if k[1] == dst and k[3] == dst_pair and k[0] != src]
        if others and dst == HOST:
            ui.say(f"Mixed with {others[0]}", "info")
    return [f"{'unroute' if on else 'route'} {src} {dst} src={src_pair} dst={dst_pair}"]


class PatchMenu(Menu):
    """Sources, with what each one is connected to beside it."""
    needs_service = True

    def targets(self, ui, status, now, payload):
        """[(name, channels, waiting)]"""
        raise NotImplementedError

    def hint(self, payload):
        return "Push to connect"

    def view(self, ui, status, now):
        items = self.rows(ui, status, now)
        targets = self.targets(ui, status, now, self.mark) if items else []
        return views.Patch(self.heading(ui, status), tuple(item.label for item, _ in items), self.cursor, self.top,
                           tuple(targets), "" if targets or not items else self.hint(self.mark),
                           self.nothing(status))


class AudioFrom(PatchMenu):
    title = "Audio from"
    empty = "Plug in a device"

    def items(self, ui, status, now):
        here = [d["identity"] for d in status.get("devices", []) if "in" in d]
        here.sort(key=lambda identity: identity == HOST)
        rows = self.keep(here, [k[0] for k in live_routes(ui, status, now)])
        return [(views.Item(known_name(status, ui.hardware, i)), i) for i in rows]

    def targets(self, ui, status, now, src, pair=None):
        found = {}
        for (a, dst, src_pair, dst_pair), waiting in live_routes(ui, status, now).items():
            if a == src and pair in (None, src_pair):
                found.setdefault(end_text(ui, status, dst, "out", dst_pair), []).append(waiting)
        info = (device_of(status, src) or {}).get("in") or {}
        if not alone(status) and info.get("start") and pair is None:   # host mode: its block goes there by itself
            size = info.get("slots") or info.get("channels", 2)
            found[("Host", f"{info['start']}-{info['start'] + size - 1}")] = [not info.get("running")]
        return [(*end, all(waitings)) for end, waitings in found.items()]

    def select(self, ui, src, status, now):
        used = {k[2] for k in live_routes(ui, status, now) if k[0] == src}
        if pair_count(channels_of(status, src, "in")) > 1 or used - {1}:
            ui.stack.append(PairFrom(src))
        else:
            ui.stack.append(AudioTo(src, 1))


class PairFrom(PatchMenu):
    """Which channels of a device with several pairs."""

    def __init__(self, src):
        super().__init__()
        self.src = src

    def heading(self, ui, status):
        return known_name(status, ui.hardware, self.src)

    def used(self, ui, status, now):
        return {k[2] for k in live_routes(ui, status, now) if k[0] == self.src}

    def items(self, ui, status, now):
        channels = channels_of(status, self.src, "in")
        pairs = sorted(self.keep(range(1, pair_count(channels) + 1) if channels else (), self.used(ui, status, now)))
        info = (device_of(status, self.src) or {}).get("in") or {}
        return [(views.Item(f"{pair_text(p, channels or 2 * p)} {pair_names(info, p)}".strip()), p) for p in pairs]

    def initial(self, ui, status, items):
        used = self.used(ui, status, 0.0)
        return next((n for n, (_, pair) in enumerate(items) if pair in used), 0)

    def targets(self, ui, status, now, pair):
        return AudioFrom.targets(self, ui, status, now, self.src, pair)

    def select(self, ui, pair, status, now):
        ui.stack.append(AudioTo(self.src, pair))


class CableMenu(Menu):
    """One destination at a time, with the cable drawn; the encoder goes through them and a press plugs it."""
    midi = False
    needs_service = True

    def source(self, ui, status):
        """(name, picture, channels)"""
        raise NotImplementedError

    def look(self, ui, status, now, payload):
        """(state, note) of a destination."""
        raise NotImplementedError

    def view(self, ui, status, now):
        items = self.rows(ui, status, now)
        name, drawing, channels = self.source(ui, status)
        if not items:
            return views.List(f"{name} to", empty=self.nothing(status))
        looks = [self.look(ui, status, now, payload) for _, payload in items]
        return views.Cable(name, drawing, items[self.cursor][0].label, picture(status, self.identity(self.mark)),
                           tuple(state for state, _ in looks), self.cursor, looks[self.cursor][1], channels, self.midi)

    def identity(self, payload):
        return payload


class AudioTo(CableMenu):
    empty = "No other outputs"

    def __init__(self, src, pair):
        super().__init__()
        self.src, self.pair = src, pair

    def source(self, ui, status):
        channels = channels_of(status, self.src, "in")
        many = pair_count(channels) > 1 or self.pair > 1
        return (known_name(status, ui.hardware, self.src), picture(status, self.src),
                pair_text(self.pair, channels or 2 * self.pair) if many else "")

    def items(self, ui, status, now):
        order = {health.local_identity(status): 0, HOST: 1, "network-rtp": 3, "network-link": 4}
        here = [d["identity"] for d in status.get("devices", []) if "out" in d and d["identity"] != self.src]
        here.sort(key=lambda identity: order.get(identity, 2))
        used = [k[1] for k in live_routes(ui, status, now) if (k[0], k[2]) == (self.src, self.pair)]
        return [(views.Item(known_name(status, ui.hardware, i)), i) for i in self.keep(here, used)]

    def initial(self, ui, status, items):
        used = {k[1] for k in stored_routes(status) if (k[0], k[2]) == (self.src, self.pair)}
        return next((n for n, (_, dst) in enumerate(items) if dst in used), 0)

    def pairs(self, ui, status, now, dst):
        """{destination pair: waiting} of this source's routes to it."""
        return {k[3]: waiting for k, waiting in live_routes(ui, status, now).items()
                if k[:3] == (self.src, dst, self.pair)}

    def look(self, ui, status, now, dst):
        pairs = self.pairs(ui, status, now, dst)
        channels = channels_of(status, dst, "out")
        state = route_state(pairs.values())
        if state == "off":
            return state, "Push to connect"
        if state == "waiting":
            return state, health.reason(status, ui.hardware, next(iter(pairs.values())), self.src)
        if pair_count(channels) > 1:
            return state, "On " + ", ".join(pair_text(p, channels) for p in sorted(pairs)) + ". Push: channels"
        return state, "Connected"

    def select(self, ui, dst, status, now):
        """Plugs it into the pair that suits it; what is plugged into one of several pairs opens the list of them."""
        pairs = self.pairs(ui, status, now, dst)
        several = pair_count(channels_of(status, dst, "out")) > 1 or len(pairs) > 1
        free = next(iter(pairs), 1) if not several else None if pairs else \
            free_pair(status, self.src, self.pair, dst, live_routes(ui, status, now))
        if free is None:
            ui.stack.append(PairTo(self.src, self.pair, dst))
            return []
        return toggle_route(ui, status, now, (self.src, dst, self.pair, free))


def reserved_pairs(status, dst):
    """The host's channel pairs that the host profile keeps free of the Pi's sound."""
    if dst != HOST:
        return set()
    profile = status.get("host_profile_details", {}).get(status.get("host_profile") or "default", {})
    return {(channel + 1) // 2 for channel in profile.get("reserve_in", [])}


def free_pair(status, src, pair, dst, routes):
    """The destination pair to offer: the one the service would give this source, else the first with nothing on it,
    else None."""
    taken = {k[3] for k in routes if k[1] == dst} | reserved_pairs(status, dst)
    free = [p for p in range(1, pair_count(channels_of(status, dst, "out")) + 1) if p not in taken]
    start = ((device_of(status, src) or {}).get("in") or {}).get("start")
    own = (start + 1) // 2 + pair - 1 if start and dst == HOST else None
    return own if own in free else free[0] if free else None


class PairTo(Menu):
    """Which channels of the destination, and what already plays on each."""
    needs_service = True

    def __init__(self, src, pair, dst):
        super().__init__()
        self.src, self.pair, self.dst = src, pair, dst

    def heading(self, ui, status):
        return "To host channels" if self.dst == HOST else f"To {known_name(status, ui.hardware, self.dst)}"

    def others(self, ui, status, now):
        """{destination pair: [names of the other sources on it]}"""
        found = {}
        for (src, dst, src_pair, dst_pair) in live_routes(ui, status, now):
            if dst == self.dst and (src, src_pair) != (self.src, self.pair):
                label = known_name(status, ui.hardware, src)
                many = pair_count(channels_of(status, src, "in")) > 1
                found.setdefault(dst_pair, []).append(
                    f"{label} {pair_text(src_pair, channels_of(status, src, 'in'))}" if many and src == self.src
                    else label)
        return found

    def items(self, ui, status, now):
        channels = channels_of(status, self.dst, "out")
        mine = {k[3]: waiting for k, waiting in live_routes(ui, status, now).items()
                if k[:3] == (self.src, self.dst, self.pair)}
        others, reserved = self.others(ui, status, now), reserved_pairs(status, self.dst)
        pairs = sorted(self.keep(range(1, pair_count(channels) + 1) if channels else (), mine))
        names = (device_of(status, self.dst) or {}).get("out") or {}
        rows = []
        for p in pairs:
            note = " + ".join(others.get(p, [])) or ("reserved" if p in reserved else "") or pair_names(names, p)
            rows.append((views.Item(f"{pair_text(p, channels or 2 * p)} {note}".strip(),
                                    switch=route_state([mine[p]] if p in mine else [])), p))
        return rows

    def initial(self, ui, status, items):
        used = {k[3] for k in live_routes(ui, status, 0.0) if k[:3] == (self.src, self.dst, self.pair)}
        return next((n for n, (_, pair) in enumerate(items) if pair in used), 0)

    def select(self, ui, pair, status, now):
        return toggle_route(ui, status, now, (self.src, self.dst, self.pair, pair))


# ---------------------------------------------------------------- MIDI: the same two screens

class MidiFrom(PatchMenu):
    title = "MIDI from"
    empty = "No MIDI devices"

    def items(self, ui, status, now):
        here = midi_ends(status, "in")
        ends = self.keep([end for _, end in here], sorted({a for a, _ in live_midi(ui, status, now)}))
        rows = [(views.Item(midi_label(ui, status, end, "in")), end) for end in ends]
        if ((status.get("host_map") or {}).get("midi") or {}).get("cables"):
            rows.append((views.Item("USB host"), HOST))
        return rows

    def nothing(self, status):
        return super().nothing(status) if alone(status) or not status else "The host does the MIDI in this audio mode"

    def targets(self, ui, status, now, src):
        if src == HOST:
            return [(health.plain_names(status, ui.hardware, c.get("name") or "?"), "", not c.get("present", True))
                    for c in ((status.get("host_map") or {}).get("midi") or {}).get("cables", [])
                    if c.get("state") == "device"]
        cable = host_cable(status, src)
        return ([("Host", str(cable), not status["midi"].get("host_connected"))] if cable else []) + [
            (midi_label(ui, status, dst, "out"), "", bool(waiting))
            for (a, dst), waiting in live_midi(ui, status, now).items() if a == src]

    def hint(self, payload):
        return "Push for details" if payload == HOST else "Push to connect"

    def select(self, ui, src, status, now):
        ui.stack.append(HostMap("midi") if src == HOST else MidiTo(src))


def host_cable(status, end):
    """The MIDI cable of the USB host that a port has by itself, or None."""
    return next((e.get("port") for e in (status.get("midi") or {}).get("endpoints", []) if e["endpoint"] == end), None)


def live_midi(ui, status, now):
    routes = stored_midi_routes(status)
    for key in [k for k in ui.overlay if k[0] == "midi"]:
        if ui.shown(key, key[1:] in routes, now):
            routes.setdefault(key[1:], None)
        else:
            routes.pop(key[1:], None)
    return routes


def midi_label(ui, status, end, side):
    for which in (side, "out" if side == "in" else "in"):
        for label, endpoint in midi_ends(status, which):
            if endpoint == end:
                return label
    identity, _, port = end.rpartition("/")
    return known_name(status, ui.hardware, identity) + (f" {int(port) + 1}" if port.isdigit() and int(port) else "")


class MidiTo(CableMenu):
    midi = True
    empty = "No other MIDI devices"

    def __init__(self, src):
        super().__init__()
        self.src = src

    def identity(self, payload):
        return payload.rpartition("/")[0] or payload

    def source(self, ui, status):
        return midi_label(ui, status, self.src, "in"), picture(status, self.identity(self.src)), ""

    def items(self, ui, status, now):
        own = self.identity(self.src)
        here = [(label, end) for label, end in midi_ends(status, "out") if self.identity(end) != own]
        ends = self.keep([end for _, end in here], [b for a, b in live_midi(ui, status, now) if a == self.src])
        return [(views.Item(midi_label(ui, status, end, "out")), end) for end in ends] + \
            ([(views.Item("USB host"), HOST)] if host_cable(status, self.src) else [])

    def initial(self, ui, status, items):
        used = {dst for a, dst in stored_midi_routes(status) if a == self.src}
        return next((n for n, (_, dst) in enumerate(items) if dst in used), 0)

    def look(self, ui, status, now, dst):
        if dst == HOST:
            return ("on", "Always connected") if status["midi"].get("host_connected") else ("waiting", "No USB host")
        routes = live_midi(ui, status, now)
        if (self.src, dst) not in routes:
            return "off", "Push to connect"
        waiting = routes[(self.src, dst)]
        return ("waiting", health.reason(status, ui.hardware, waiting)) if waiting else ("on", "Connected")

    def select(self, ui, dst, status, now):
        if dst == HOST:      # the service gives each port its cable; there is nothing to plug
            return []
        on = (self.src, dst) in live_midi(ui, status, now)
        ui.overlay[("midi", self.src, dst)] = (not on, now + OPTIMISM_S)
        return [f"{'midiunroute' if on else 'midiroute'} {self.src} {dst}"]


# ---------------------------------------------------------------- levels and mutes

def short_name(name, taken=()):
    """Three characters for a strip: DAC, USB, GUI; another three when they are taken."""
    words = re.findall(r"[A-Za-z0-9]+", name) or ["?"]
    capitals = [w for w in words if w.isupper() and w.isalpha() and 2 <= len(w) <= 4]
    base = (capitals[0] if capitals else "".join(words))[:3].upper()
    tries = [base] + ([(words[0][0] + words[-1][:2]).upper()] if len(words) > 1 else []) + \
        [base[:2] + str(n) for n in range(2, 10)]
    return next((t for t in tries if t not in taken), base)


class StripRow:
    """One channel of the mixer: what it is, what it shows, and the commands that change it. `output` is its identity
    among the Pi's outputs, "" for a device's own channel; `both` for the DAC, which is a device as well."""

    def __init__(self, identity, side, name, level, muted, fixed, meter, output="", both=False):
        self.identity, self.side, self.name, self.level, self.muted = identity, side, name, level, muted
        self.fixed, self.meter, self.output, self.both = fixed, meter, output, both

    @property
    def key(self):
        return self.identity, self.side

    def set_level(self, ui, value, now):
        ui.overlay[("level", *self.key)] = (value, now + OPTIMISM_S)
        return [f"output {self.output} level {value}" if self.output else
                f"volume {self.identity} {self.side} {value}"]

    def set_mute(self, ui, on, now):
        ui.overlay[("mute", *self.key)] = (on, now + OPTIMISM_S)
        if not self.output:
            return [f"mute {self.identity} {self.side} {'on' if on else 'off'}"]
        # The DAC has two switches, the output's and the device's, and either one silences it.
        return [f"output {self.output} {'off' if on else 'on'}"] + \
            ([f"mute {self.identity} out off"] if self.both and not on else [])


def strips(ui, status, now, off=False):
    """The mixer's channels: what each device sends, then the outputs of this audio mode and what each device gets. The
    network streams that are off only come with `off`."""
    levels = {e["key"]: ui.levels.get(e["meter"]) for e in health.endpoints(status)}
    devices, rows = status.get("devices", []), []

    def add(identity, side, name, level, muted, fixed=False, output="", both=False):
        rows.append(StripRow(identity, side, name, ui.shown(("level", identity, side), level, now),
                             ui.shown(("mute", identity, side), bool(muted), now), fixed,
                             levels.get(f"{identity}/{side}"), output, both))
    for dev in devices:
        if "in" in dev and not dev.get("virtual"):
            info = dev["in"]
            add(dev["identity"], "in", device_label(dev), info.get("level"), info.get("muted"), info.get("fixed_level"))
    here, known = {d["identity"]: d for d in devices}, set()
    for output in status.get("outputs", []):
        identity = health.local_identity(status) if output["identity"] == "local-dac" else output["identity"]
        # In host mode the host has no routes, but what the Pi sends it goes through its level all the same.
        if not (health.in_mode(status, identity) or identity == HOST and not alone(status)) or \
                identity.startswith("network-") and not (output.get("enabled") or off):
            continue
        dev = here.get(identity, {})
        known.add(identity)
        add(identity, "out", output["name"], output.get("level", 100),
            not output.get("enabled", True) or (dev.get("out") or {}).get("muted"), output=output["identity"],
            both=bool(dev.get("local")))
    for dev in devices:
        if "out" in dev and not dev.get("virtual") and dev["identity"] not in known:
            info = dev["out"]
            add(dev["identity"], "out", device_label(dev), info.get("level"), info.get("muted"),
                info.get("fixed_level"))
    return rows


class Levels(Menu):
    """All the channels at once; a press opens one."""
    meters = "detail"
    needs_service = True

    def items(self, ui, status, now):
        """A network stream muted here keeps its strip while the screen is open, so that it can be unmuted."""
        self.listed.update(dict.fromkeys(row.key for row in strips(ui, status, now)))
        return [(row, row.key) for row in strips(ui, status, now, True) if row.key in self.listed]

    def initial(self, ui, status, items):
        """What one hears: the DAC, else the first output."""
        dac = next((n for n, (row, _) in enumerate(items) if row.both), None)
        return dac if dac is not None else next((n for n, (row, _) in enumerate(items) if row.side == "out"), 0)

    def select(self, ui, key, status, now):
        ui.stack.append(Level(*key))

    def view(self, ui, status, now):
        items = self.rows(ui, status, now)
        if not items:
            return views.List("Levels", empty=self.nothing(status))
        taken, shown = {"in": set(), "out": set()}, []
        for row, _ in items:
            short = short_name(row.name, taken[row.side])
            taken[row.side].add(short)
            name = ("From " if row.side == "in" else "To ") + row.name
            shown.append(views.Strip(name, short, row.side, None if row.fixed else row.level, row.muted,
                                     views.meter(row.meter)))
        return views.Mixer(tuple(shown), self.cursor)


class Level(Screen):
    """One channel: the encoder changes its level at once, a press mutes it. A device whose level was never set may be
    at any real level, so there the first one is only proposed and a press applies it."""
    meters = "detail"

    def __init__(self, identity, side):
        self.key, self.proposed = (identity, side), None

    def row(self, ui, status, now):
        return next((r for r in strips(ui, status, now, True) if r.key == self.key), None)

    def handle(self, event, ui, status, now):
        if event == "back":
            ui.stack.pop()
            return []
        row = self.row(ui, status, now)
        if row is None:
            return []
        if event in ("cw", "ccw"):
            if row.fixed:
                return []
            step = LEVEL_STEP if event == "cw" else -LEVEL_STEP
            if row.level is None:
                self.proposed = LEVEL_DEFAULT if self.proposed is None else min(max(self.proposed + step, 0), 100)
                return []
            value = min(max(row.level + step, 0), 100)
            return row.set_level(ui, value, now) if value != row.level else []
        if self.proposed is not None and row.level is None:
            value, self.proposed = self.proposed, None
            return row.set_level(ui, value, now)
        return row.set_mute(ui, not row.muted, now)

    def view(self, ui, status, now):
        row = self.row(ui, status, now)
        name = known_name(status, ui.hardware, self.key[0])
        if row is None:
            return views.List(name, empty="Unplugged" if status else NO_SERVICE)
        proposed = self.proposed if row.level is None else None
        hint = f"Push: set {proposed}%" if proposed is not None else "Push: unmute" if row.muted else "Push: mute"
        return views.Level(row.name, "Sound from it" if row.side == "in" else "Sound to it",
                           None if row.fixed else row.level if proposed is None else proposed,
                           row.muted and proposed is None, views.meter(row.meter), hint,
                           ("Level is fixed",) if row.fixed else ("Not set yet", "Turn to set it"))


# ---------------------------------------------------------------- scenes

class Scenes(Menu):
    """Eight pads. A press on a saved one offers to load it or to save over it; on an empty one, to save there."""
    title = "Scenes"
    empty = "The scenes cannot be read"
    needs_service = True     # without a status every slot would look empty, and saving would overwrite one

    def items(self, ui, status, now):
        if "presets" not in status:     # eight empty pads would offer to save over what is there
            return []
        names = {p["slot"]: p.get("name") or f"Scene {p['slot']}" for p in status["presets"]}
        return [(views.Item(names.get(slot, "")), slot) for slot in range(1, 9)]

    def initial(self, ui, status, items):
        return ((status.get("active_scene") or {}).get("slot") or 1) - 1

    def view(self, ui, status, now):
        items = self.rows(ui, status, now)
        if not items:
            return views.List(self.title, empty=self.nothing(status))
        name, active = items[self.cursor][0].label, status.get("active_scene") or {}
        loaded = active.get("slot") == self.mark
        note = "Empty: push to save here" if not name else \
            ("Loaded, then changed" if active.get("modified") else "Loaded") if loaded else "Push to load"
        return views.Scenes(name or f"Scene {self.mark}", note, tuple(bool(item.label) for item, _ in items),
                            self.cursor, active["slot"] - 1 if active.get("slot") else None)

    def select(self, ui, slot, status, now):
        saved = {p["slot"]: p.get("name") or f"Scene {slot}" for p in status.get("presets", [])}
        if slot not in saved:
            ui.stack.append(confirm(f"Scene {slot}", ["Save the setup here?"], "Save",
                                    [f"preset save {slot} Scene {slot}"], f"Scene {slot} saved", chosen=1))
            return

        def load(ui):
            ui.say(f"{saved[slot]} loaded")
            return [f"preset load {slot}"]

        def save(ui):
            ui.stack.append(confirm("Replace it?", [f"{saved[slot]} gets", "what is set up now"], "Replace",
                                    [f"preset save {slot}"], f"{saved[slot]} saved"))
        # "modified" is also set when a device is plugged in, so it advises and never forbids.
        active = status.get("active_scene") or {}
        again = active.get("modified") and active.get("slot") == slot
        lines = ["It has changed since", "it was loaded."] if again else \
            ["Loading it loses your", "unsaved changes."] if active.get("modified") else \
            ["Load it, or save here", "what is set up now?"]
        ui.stack.append(Choice(saved[slot], lines, [("Reload" if again else "Load", load), ("Save", save)],
                               1 if again else 0))


# ---------------------------------------------------------------- check: why is there no sound?

class Check(Menu):
    title = "Check"

    def items(self, ui, status, now):
        found = health.problems(status, ui.hardware)
        rows = [(views.Item(p.title), ("problem", p.title)) for p in found] or \
            [(views.Item("No problems"), ("problem", ""))]
        return rows + [(views.Item("Signals"), Signals), (views.Item("Devices"), Devices)]

    def select(self, ui, payload, status, now):
        if not isinstance(payload, tuple):
            ui.stack.append(payload())
            return
        found = next((p for p in health.problems(status, ui.hardware) if p.title == payload[1]), None)
        if found is None:
            ui.stack.append(Choice("No problems", ["See Signals for the level", "of every input and output"],
                                   [("OK", nothing)]))
            return
        answers = [("OK", nothing)]
        if found.fix[:1] == ("strip",):
            answers.append(("Level", lambda ui: ui.stack.append(Level(*found.fix[1:]))))
        elif found.fix == ("audio",):
            answers.append(("Connect", lambda ui: ui.stack.append(AudioFrom())))
        ui.stack.append(Choice(found.title, [found.advice], answers, len(answers) - 1))


class Signals(Menu):
    """A live meter for every input and output."""
    title = "Signals"
    empty = "No inputs or outputs"
    meters = "detail"
    needs_service = True

    def items(self, ui, status, now):
        return [(views.Item(("From " if e["side"] == "in" else "To ") + e["name"],
                            meter=views.meter(ui.levels.get(e["meter"]))), e["key"])
                for e in sorted(health.endpoints(status), key=lambda e: e["side"] != "in")]

    def select(self, ui, key, status, now):
        ui.stack.append(SignalInfo(key))


def device_state(status, dev):
    """on, idle, waiting or no sound for the device list."""
    sides = [dev[s] for s, _ in SIDES if s in dev]
    if any(s.get("blocked") for s in sides):
        return "stopped"
    if any(s.get("running") for s in sides):
        return "on"
    return "on" if not sides and dev.get("midi") else "idle"


class Devices(Menu):
    """Everything plugged in, the outputs of the Pi itself, and what is missing."""
    title = "Devices"
    empty = "Plug in a device"

    def items(self, ui, status, now):
        rows = [(views.Item(device_label(dev), device_state(status, dev)), dev["identity"])
                for dev in inventory(status, ui.hardware)]
        rows += [(views.Item(dev["name"], device_state(status, dev)), dev["identity"])
                 for dev in status.get("devices", []) if dev.get("virtual")]
        known = {identity for _, identity in rows}
        ends = [i for r in health.routes(status) for i in (r["src"], r["dst"])]
        ends += [r[k].rpartition("/")[0] for r in status.get("midi_routes", []) for k in ("src", "dst")]
        ports = {p["identity"] for p in status.get("midi_ports", [])}
        rows += [(views.Item(known_name(status, ui.hardware, i), "on" if i in ports else
                             "off" if health.output_of(status, i) else "unplugged"), i)
                 for i in dict.fromkeys(ends) if i not in known and i != HOST]
        return rows

    def select(self, ui, identity, status, now):
        ui.stack.append(USBInfo() if identity == HOST else OutputInfo(identity) if identity.startswith("network-")
                        else DeviceInfo(identity))


# ---------------------------------------------------------------- system

class System(Menu):
    title = "System"
    wraps = True

    def items(self, ui, status, now):
        address = network_address(ui.hardware)
        mode = next((label for label, key in MODES if key == status.get("engine_mode")), "")
        return [(views.Item("Network", address), Network), (views.Item("USB host"), HostMenu),
                (views.Item("Audio mode", mode), EngineModes), (views.Item("Display"), Settings),
                (views.Item("Diagnostics"), Diagnostics)]


def network_address(hardware):
    return hardware.get("wifi", {}).get("ip") or hardware.get("wired", {}).get("ip") or ""


class Network(Menu):
    title = "Network"

    def items(self, ui, status, now):
        rows = [(views.Item("WiFi", wifi_label(ui.hardware)), WifiInfo)]
        for output in status.get("outputs", []):
            if output["identity"].startswith("network-"):
                on = ui.shown(("mute", output["identity"], "out"), not output.get("enabled"), now)
                rows.append((views.Item(output["name"], "off" if on else "on"), output["identity"]))
        return rows

    def select(self, ui, payload, status, now):
        ui.stack.append(NetworkOutput(payload) if isinstance(payload, str) else payload())


def wifi_label(hardware):
    wifi = hardware.get("wifi", {})
    state = wifi.get("state", "unknown")
    if state == "up":
        return f"{wifi['signal']}%" if wifi.get("signal") is not None else "on"
    return {"off": "off", "down": "no network", "missing": "none"}.get(state, "?")


class NetworkOutput(Menu):
    """Turning a stream on is not a mute: it starts or stops the sender."""
    needs_service = True

    def __init__(self, identity):
        super().__init__()
        self.identity = identity

    def output(self, status):
        return next((o for o in status.get("outputs", []) if o["identity"] == self.identity), {})

    def heading(self, ui, status):
        return self.output(status).get("name", "Network")

    def items(self, ui, status, now):
        off = ui.shown(("mute", self.identity, "out"), not self.output(status).get("enabled"), now)
        rows = [(views.Item("Send", switch="off" if off else "on"), "send")]
        rows += [] if off else [(views.Item("Level", f"{self.output(status).get('level', 100)}%"), "level")]
        return rows + [(views.Item("Details"), "details")]

    def select(self, ui, action, status, now):
        if action == "level":
            ui.stack.append(Level(self.identity, "out"))
        elif action == "details":
            ui.stack.append(OutputInfo(self.identity))
        else:
            key = ("mute", self.identity, "out")
            off = ui.shown(key, not self.output(status).get("enabled"), now)
            ui.overlay[key] = (not off, now + OPTIMISM_S)
            return [f"output {self.identity} {'on' if off else 'off'}"]


class HostMenu(Menu):
    title = "USB host"

    def items(self, ui, status, now):
        rows = [(views.Item("Channels"), HostMap)]
        if status.get("host_profiles"):
            rows.append((views.Item("Setups", status.get("host_profile") or "default"), HostProfiles))
        latency = status.get("usb_latency")
        if latency:
            rows.append((views.Item("Latency", latency["selected"] + (" *" if latency.get("pending") else "")),
                         UsbLatency))
        return rows + [(views.Item("Connection"), USBInfo)]


class EngineModes(Menu):
    title = "Audio mode"
    needs_service = True

    def items(self, ui, status, now):
        mode = status.get("engine_mode", "host")
        return [(views.Item(label, "in use" if key == mode else ""), key) for label, key in MODES]

    def initial(self, ui, status, items):
        return next((n for n, (_, key) in enumerate(items) if key == status.get("engine_mode", "host")), 0)

    def select(self, ui, mode, status, now):
        if mode != status.get("engine_mode", "host"):
            ui.stack.append(confirm("Change mode?", ["The sound stops briefly"], "Change", [f"engine {mode}"],
                                    "Changing audio mode"))


class UsbLatency(Menu):
    """Requests in flight on the USB gadget: fewer is lower latency, but the gadget reads it only at boot."""
    title = "USB latency"
    needs_service = True

    def items(self, ui, status, now):
        chosen = (status.get("usb_latency") or {}).get("selected")
        return [(views.Item(label, "in use" if key == chosen else ""), key)
                for label, key in (("Normal", "normal"), ("Low", "low"))]

    def initial(self, ui, status, items):
        return int((status.get("usb_latency") or {}).get("selected") == "low")

    def select(self, ui, choice, status, now):
        latency = status.get("usb_latency") or {}
        if choice == latency.get("selected") and not latency.get("pending"):
            return []
        ui.stack.append(Choice("Restart now?", ["Needs a restart.", "The sound stops."],
                               [("Later", nothing), ("Restart", lambda ui: power(ui, "reboot"))]))
        return [f"usb latency {choice}"]


# ---------------------------------------------------------------- host setups

def next_host_name(status):
    taken, n = set(status.get("host_profiles", [])), 1
    while f"host-{n}" in taken:
        n += 1
    return f"host-{n}"


def one_line(name):
    """A name in a question: cut when it is long, so that it does not push out what the question warns about."""
    return gfx.clip(name, gfx.W - 2, gfx.BODY)


def host_kind(status, name):
    return status.get("host_profile_details", {}).get(name, {})


SAVE_HOST = "\0save"   # the HostProfiles row that saves the present setup as a new one


class HostProfiles(Menu):
    title = "Host setups"
    needs_service = True

    @staticmethod
    def current(status):
        return status.get("host_profile_selection", status.get("host_profile")) or "default"

    def items(self, ui, status, now):
        rows = []
        for name in ("default", *status.get("host_profiles", [])):
            state = host_kind(status, name).get("readiness", {}).get("state")
            rows.append((views.Item(name, "in use" if name == self.current(status) else
                                    "broken" if state == "error" else ""), name))
        return rows + [(views.Item("Save as new"), SAVE_HOST)]

    def initial(self, ui, status, items):
        return next((n for n, (_, name) in enumerate(items) if name == self.current(status)), 0)

    def select(self, ui, name, status, now):
        ui.stack.append(HostSave() if name == SAVE_HOST else HostActions(name))


class HostSave(Menu):
    """What to keep: everything, or only which host channels are reserved. Over `name`, or in a new setup."""

    def __init__(self, name=None):
        super().__init__()
        self.name, self.title = name, "Save over: what?" if name else "Save what?"

    def items(self, ui, status, now):
        return [(views.Item("Everything"), True), (views.Item("Channel plan only"), False)]

    def select(self, ui, full, status, now):
        command = f"host save {self.name or next_host_name(status)}" + ("" if self.name else " new") + \
            (" full" if full else "")
        if self.name:
            kind = host_kind(status, self.name).get("kind")
            lines = ["gets what is set up now", *(["and loads no scene"] if kind == "preset" else [])] if full else \
                {"snapshot": ["loses everything but the channel plan"],
                 "preset": ["gets the channel plan and loads no scene"]}.get(kind, ["gets the channel plan"])
            ui.stack.append(confirm("Save over it?", [one_line(self.name), *lines], "Save", [command],
                                    f"{self.name} saved"))
            return []
        ui.stack.pop()
        ui.say(f"{next_host_name(status)} saved")
        return [command]


class HostActions(Menu):
    needs_service = True

    def __init__(self, name):
        super().__init__()
        self.name = name

    def heading(self, ui, status):
        return self.name

    def items(self, ui, status, now):
        rows = [("Use it", "use"), ("Details", "details")]
        if self.name != "default":
            rows.append(("Link to a scene", "scene"))
        if host_kind(status, self.name).get("origin") == "user":
            rows += [("Save over it", "overwrite"), ("Delete it", "delete")]
        return [(views.Item(label), action) for label, action in rows]

    def select(self, ui, action, status, now):
        name, info = self.name, host_kind(status, self.name)
        if action == "details":
            ui.stack.append(HostInfo(name))
        elif action == "scene":
            ui.stack.append(HostScenes(name))
        elif action == "overwrite":
            ui.stack.append(HostSave(name))
        elif action == "delete":
            ui.stack.append(confirm("Delete it?", [name], "Delete", [f"host delete {name}"], f"{name} deleted"))
        elif info.get("kind") == "preset" and not info.get("preset_available", True):
            ui.say("Its scene is empty", "error")
        else:
            text = "Connections, levels and mutes are replaced." if info.get("kind") in ("preset", "snapshot") else \
                "The host's channels may move."
            ui.stack.append(confirm("Use it?", [text], "Use", [f"host {name}"], f"{name} in use"))


class HostScenes(Menu):
    title = "Link to a scene"
    needs_service = True

    def __init__(self, name):
        super().__init__()
        self.name = name

    def items(self, ui, status, now):
        return [(views.Item("No scene"), None), *[(views.Item(f"{p['slot']} {p.get('name', '')}"), p["slot"])
                                                  for p in status.get("presets", [])]]

    def select(self, ui, slot, status, now):
        deleted = ["Its setup is deleted."] if host_kind(status, self.name).get("kind") == "snapshot" else []
        ui.stack.append(confirm("Link it?" if slot else "Unlink it?",
                                [one_line(self.name), f"will load scene {slot}." if slot else "will load no scene.",
                                 *deleted],
                                "Link" if slot else "Unlink", [f"host preset {self.name} {slot or 'none'}"],
                                f"{self.name} saved"))


# ---------------------------------------------------------------- the display's own settings

def seconds(value, zero):
    """15 s, 2 min...; `zero` is what 0 is called."""
    value = int(value)   # the service keeps these as floats
    if not value:
        return zero
    return f"{value} s" if value < 60 else f"{value // 60} min"


def following(steps, value):
    """The first step above `value`; the first step when there is none (wrapping round)."""
    return next((step for step in steps if step > value), steps[0])


class Settings(Menu):
    """A press steps a row to its next value and wraps; the display service applies it at once and keeps it across
    restarts."""
    title = "Display"

    def items(self, ui, status, now):
        p = ui.prefs
        style = {"bounce": "name", "clock": "clock", "status": "status"}[p["saver_style"]]
        return [(views.Item("Sleep", seconds(p["idle_s"], "never")), "idle_s"),
                (views.Item("Screensaver", seconds(p["saver_s"], "off")), "saver_s"),
                (views.Item("Saver shows", style), "saver_style"),
                (views.Item("Brightness", f"{round(p['contrast'] * 100 / 255)}%"), "contrast"),
                (views.Item("Upside down", switch="on" if p["flip"] else "off"), "flip"),
                (views.Item("Knob reversed", switch="on" if p["invert_encoder"] else "off"), "invert_encoder")]

    def select(self, ui, key, status, now):
        value = ui.prefs[key]
        steps = {"idle_s": SLEEP_STEPS, "saver_s": SAVER_STEPS, "contrast": CONTRAST_STEPS}.get(key)
        if steps:
            value = following(steps, value)
        elif key == "saver_style":
            value = SAVER_STYLES[(SAVER_STYLES.index(value) + 1) % len(SAVER_STYLES)]
        else:
            value = not value
        return [f"ui {key} {str(value).lower()}"]


# ---------------------------------------------------------------- power

def power(ui, action):
    ui.stack.append(PowerWait(action))
    return [f"system {action}"]


class Power(Menu):
    title = "Power"

    def items(self, ui, status, now):
        return [(views.Item("Shut down"), "poweroff"), (views.Item("Restart"), "reboot")]

    def select(self, ui, action, status, now):
        playing = status.get("host_playback_rate") or status.get("host_capture_rate")
        label = "Shut down" if action == "poweroff" else "Restart"
        ui.stack.append(Choice(f"{label}?", ["The host loses its sound." if playing else "The sound stops."],
                               [("Cancel", nothing), (label, lambda ui: power(ui, action))]))


class PowerWait(Screen):
    """Once accepted, repeated turns and presses must not queue another action; only a failed one lets BACK out."""

    def __init__(self, action):
        self.action = action

    def handle(self, event, ui, status, now):
        if event == "back" and ui.message_kind == "error":
            ui.stack.pop()
            ui.message = ""
        return []

    def view(self, ui, status, now):
        text = "Unplug the Pi only when its green light has stopped blinking." if self.action == "poweroff" else \
            "Keep the power connected. The sound comes back by itself."
        return views.Detail("Shutting down" if self.action == "poweroff" else "Restarting",
                            tuple((row, None) for row in gfx.wrap(text, gfx.W - 6)))


# ---------------------------------------------------------------- read-only pages

class WifiInfo(Info):
    title = "WiFi"

    def details(self, ui, status):
        wifi, wired = ui.hardware.get("wifi", {}), ui.hardware.get("wired", {})
        states = {"up": "connected", "down": "not connected", "off": "off", "missing": "none"}
        return [("State", states.get(wifi.get("state"), "?")), ("Name", wifi.get("name") or "--"),
                ("Address", wifi.get("ip") or "--"),
                ("Signal", wifi_label(ui.hardware) if wifi.get("state") == "up" else "--"),
                ("By cable", wired.get("ip") or "--")]


class HostMap(Info):
    """What the USB host sees on each input and output pair and MIDI cable, and the device behind it."""

    def __init__(self, part=""):
        super().__init__()
        self.part, self.title = part, "Host MIDI" if part else "Host channels"

    def picture(self, ui, status):
        return "host"

    def details(self, ui, status):
        return host_map_rows(status, ui.hardware, self.part) or [("Nothing to show while the audio service is off.",
                                                                  None)]


def host_map_rows(status, hardware=None, part=""):
    """The daemon's host map (status "host_map", hostmap.py) as rows: what the host sees as "Input 7" or
    "rpi-audio MIDI 3", and which device is behind it."""
    def span(row, first="first"):
        a, b = row[first], row.get("last", row[first])
        return str(a) if a == b else f"{a}-{b}"

    def named(e):
        name = e.get("name") or "?"
        return known_name(status, hardware, e["identity"]) if e.get("identity") else \
            health.plain_names(status, hardware, name)

    def end(e):
        return named(e) + (f" {span(e)}" if "first" in e else "") + ("" if e.get("present", True) else " (unplugged)")
    hmap = status.get("host_map")
    if not hmap:
        return []
    rows = []
    for prefix, side in (("In", "inputs"), ("Out", "outputs")):
        for row in [] if part else hmap.get(side, []):
            routed = row.get("state") == "routed"
            rows.append((f"{prefix} {span(row)}", " + ".join(map(end, row.get("ends", []))) if routed
                         else row.get("state")))
    midi = hmap.get("midi") or {}
    for cable in midi.get("cables", []):
        what = {"control": "remote control", "free": "free"}.get(cable.get("state")) or \
            named(cable) + ("" if cable.get("present", True) else " (unplugged)")
        rows.append((f"MIDI {span(cable, 'cable')}", what))
    parked = [health.plain_names(status, hardware, name) for name in midi.get("parked", [])]
    return rows + ([("No cable for", ", ".join(parked))] if parked else [])


class USBInfo(Info):
    title = "USB host"

    def picture(self, ui, status):
        return "host"

    def details(self, ui, status):
        rate = max(status.get("host_capture_rate", 0), status.get("host_playback_rate", 0))
        channels = status.get("gadget_channels", "--")
        return [("State", HOST_STATES[bridge_state(status, ui.hardware)].removeprefix("Host ").removeprefix("audio ")),
                ("Sample rate", kilohertz(rate)), ("Channels", f"{channels} in, {channels} out"),
                ("Cable", {"configured": "connected", "not attached": "unplugged"}.get(
                    ui.hardware.get("usb_state", "unknown"), ui.hardware.get("usb_state", "unknown"))),
                ("Audio engine", "ready" if status.get("jack_ready") else "waiting")]


class OutputInfo(Info):
    def __init__(self, identity):
        super().__init__()
        self.identity = identity

    def output(self, status):
        return next((o for o in status.get("outputs", []) if o["identity"] == self.identity), {})

    def heading(self, ui, status):
        return self.output(status).get("name", "Output")

    def picture(self, ui, status):
        return picture(status, self.identity)

    def details(self, ui, status):
        output = self.output(status)
        metrics = output.get("metrics", {})
        rows = [("State", {"disabled": "off", "active": "on"}.get(output.get("state"), output.get("state", "unknown"))),
                ("Level", f"{output.get('level', 100)}%"), ("Type", output.get("protocol", "--")),
                ("Channels", str(output.get("channels", "--")))]
        if output.get("detail"):
            rows.append((output["detail"], None))
        if output.get("address"):
            rows.append(("To", f"{output['address']}:{output['port']}"))
        if output.get("sdp") and output.get("http_port"):
            rows += [("Open this on the receiver:", None),
                     (f"http://{network_address(ui.hardware) or 'Pi-IP'}:{output['http_port']}/network-rtp.sdp", None)]
        if output.get("http_error"):
            rows.append((output["http_error"], None))
        if output.get("protocol") == "Link Audio":
            rows += [("Peers", str(metrics.get("peers", 0))), ("In Live: Link Audio input, Network mix", None)]
        if metrics:
            rows += [("Dropouts", str(metrics.get("xruns", 0))), ("Lost frames", str(metrics.get("dropped_frames", 0)))]
        return rows


class HostInfo(Info):
    def __init__(self, name):
        super().__init__()
        self.name = name

    def heading(self, ui, status):
        return self.name

    def details(self, ui, status):
        info = host_kind(status, self.name)
        kind = info.get("kind", "reservations")
        rows = [("From", {"factory": "rpi-audio", "user": "you", "configuration": "installation"}.get(
                    info.get("origin"), "--")),
                ("Holds", {"snapshot": "everything", "preset": f"scene {info.get('preset')}",
                           "reservations": "channel plan"}[kind])]
        ready = info.get("readiness")
        if ready:
            rows.append(("State", {"partial": "incomplete"}.get(ready["state"], ready["state"])))
            rows += [(health.plain_names(status, ui.hardware, issue["message"]), None)
                     for issue in ready.get("issues", [])]
        if kind == "preset" and not info.get("preset_available", True):
            rows.append(("Its scene is empty", None))
        for side, label in SIDES:
            rows.append((f"Reserved {label.lower()}", ", ".join(map(str, info.get("reserve_" + side, []))) or "none"))
        return rows + [("Rename it with the command line or MIDI.", None)]


class Diagnostics(Menu):
    title = "Diagnostics"

    def items(self, ui, status, now):
        return [(views.Item(label), build) for label, build in (
            ("Machine", MachineInfo), ("USB ports", USBPorts), ("Event log", RecentEvents),
            ("Since start", SessionInfo), ("Setup check", ProfileReadiness))]


class ProfileReadiness(Info):
    title = "Setup check"

    def details(self, ui, status):
        info = status.get("profile_readiness")
        if not info:
            return [("Nothing to show while the audio service is off.", None)]
        rows = [("Setup", status.get("host_profile_selection") or "default"),
                ("State", {"partial": "incomplete"}.get(info["state"], info["state"]))]
        rows += [(health.plain_names(status, ui.hardware, issue["message"]), None) for issue in info.get("issues", [])]
        return rows if info.get("issues") else rows + [("Everything it needs is here. This is not a sound test.", None)]


class SessionInfo(Info):
    title = "Since start"

    def details(self, ui, status):
        session = status.get("session", {})
        if not session.get("started"):
            return [("Nothing counted yet.", None)]
        counts = session.get("counters", {})
        labels = (("Dropouts", "xruns"), ("Engine faults", "engine_faults"), ("Bridge faults", "bridge_failures"),
                  ("Host unplugged", "usb_disconnects"), ("Devices lost", "device_disconnects"),
                  ("Net frames lost", "network_dropped_frames"), ("Rate changes", "rate_changes"),
                  ("Buffer changes", "buffer_changes"), ("Adapter faults", "adapter_failures"),
                  ("Link stops", "network_stops"), ("USB port full", "bandwidth_blocks"),
                  ("USB resyncs", "usb_resyncs"))
        return [("Since", session["started"][-8:]), *((label, str(counts.get(key, 0))) for label, key in labels),
                ("Counting", "yes" if session.get("monitor_available") else "waiting")]


class RecentEvents(Menu):
    title = "Event log"
    empty = "Nothing happened yet"

    def items(self, ui, status, now):
        return [(views.Item(event["detail"], event.get("last_time", event["time"])[-8:-3]), event["id"])
                for event in reversed(status.get("session", {}).get("events", []))]

    def select(self, ui, payload, status, now):
        ui.stack.append(EventInfo(payload))


class EventInfo(Info):
    title = "Event"

    def __init__(self, identity):
        super().__init__()
        self.identity = identity

    def details(self, ui, status):
        event = next((e for e in status.get("session", {}).get("events", []) if e["id"] == self.identity), None)
        if event is None:
            return [("It is no longer kept.", None)]
        rows = [(event["detail"], None), ("When", event["time"][-8:]), ("Day", event["time"][:10]),
                ("Times", str(event["count"])), ("Kind", event["severity"])]
        return rows + ([("Last", event["last_time"][-8:])] if event.get("last_time") else [])


class MachineInfo(Info):
    title = "Machine"
    meters = "mix"

    def details(self, ui, status):
        rows = health.machine_rows(status, ui.hardware, ui.levels)
        for output in status.get("outputs", []):
            metrics = output.get("metrics", {})
            rows.append((output["name"], {"disabled": "off", "active": "on"}.get(output["state"], output["state"])))
            if metrics:
                rows += [("  dropouts", str(metrics.get("xruns", "--"))),
                         ("  lost frames", str(metrics.get("dropped_frames", "--")))]
        return rows + ([("Version", status["version"])] if status.get("version") else [])


class SignalInfo(Info):
    meters = "detail"

    def __init__(self, key):
        super().__init__()
        self.key = key

    def endpoint(self, status):
        return next((e for e in health.endpoints(status) if e["key"] == self.key), {})

    def heading(self, ui, status):
        end = self.endpoint(status)
        return (("From " if end["side"] == "in" else "To ") + end["name"]) if end else "Unplugged"

    def details(self, ui, status):
        end = self.endpoint(status)
        if not end:
            return [("Nothing to show: it is not connected.", None)]
        pcm = health.pcm(end, ui.hardware)
        rate, period, buffer = pcm.get("rate", end.get("rate", 0)), pcm.get("period_size"), pcm.get("buffer_size")
        level = views.meter(ui.levels.get(end["meter"])).text
        rows = [("Peak", level + (" dB" if level.lstrip("-").isdigit() else "")),
                ("State", "muted" if end.get("muted") else "running" if end.get("running") else "waiting"),
                ("Channels", str(end.get("channels", "--"))), ("Sample rate", kilohertz(rate)),
                ("Sound card", pcm.get("state", "--").lower()), ("Block", f"{period} frames" if period else "--"),
                ("Buffer", f"{buffer} frames" if buffer else "--"),
                ("Buffer time", f"{buffer * 1000 / rate:.1f} ms" if buffer and rate else "--")]
        avail = pcm.get("avail")
        if buffer and avail is not None and 0 <= avail <= buffer:
            fill = avail if end["side"] == "in" else buffer - avail
            rows.append(("Buffer filled", f"{fill * 100 / buffer:.0f}%"))
        rows += [("Delay", f"{pcm.get('delay', '--')} frames"),
                 ("Most waiting", f"{pcm.get('avail_max', '--')} frames")]
        for output in status.get("outputs", []):
            metrics = output.get("metrics", {})
            if output["identity"] == end["identity"] and metrics:
                rows += [(label, str(metrics[key])) for label, key in (
                    ("Queue", "queue_frames"), ("Queue size", "capacity_frames"), ("Dropouts", "xruns"),
                    ("Lost frames", "dropped_frames"), ("Packets", "packets"), ("Peers", "peers")) if key in metrics]
        return rows + ([(end["blocked"], None)] if end.get("blocked") else [])


# ---------------------------------------------------------------- USB ports and devices

def usb_speed(info):
    """A device's USB speed for a narrow column: 12M, 480M, 5G; ? when the status does not say."""
    speed = (info or {}).get("speed")
    if not isinstance(speed, (int, float)):
        return "?"
    return f"{speed / 1000:g}G" if speed >= 1000 else f"{speed:g}M"


def usb_blocked(dev):
    """{"in": reason, "out": reason} for the directions of a device that wait for USB budget."""
    return {side: dev[side]["blocked"] for side, _ in SIDES if isinstance(dev.get(side), dict) and
            dev[side].get("blocked")}


def usb_root_port(info):
    """The root port a device hangs off ("1-2" for the path "1-2" or "1-2.4"), which is what shares a
    full-speed budget (bridge/rpi-audiod/usb.py, root_port()); only the bus ("3") when the path is not
    known, None when neither is."""
    port = info.get("port") or ""
    if "-" in port:
        bus, rest = port.split("-", 1)
        return f"{bus}-{rest.split('.', 1)[0]}"
    return None if info.get("bus") is None else str(info["bus"])


def usb_order(key):
    """Sort key of a port path or bus number as text, numbers compared as numbers; unknown last."""
    return (key is None, [int(n) for n in re.findall(r"\d+", key or "")])


def usb_groups(status):
    """[(root port or None, summary, [device, ...])] of the USB audio devices by the root port they hang off,
    ports in order. summary is the status's usb_ports entry for that port ({} when it has none)."""
    summaries = {b.get("port"): b for b in status.get("usb_ports", []) if isinstance(b, dict)}
    groups = {}
    for dev in status.get("devices", []):
        info = dev.get("usb")
        if isinstance(info, dict) and not dev.get("virtual") and not dev.get("local"):
            groups.setdefault(usb_root_port(info), []).append(dev)
    return [(key, summaries.get(key, {}), sorted(groups[key], key=lambda d: usb_order(d["usb"].get("port"))[1]))
            for key in sorted(groups, key=usb_order)]


def usb_load(summary):
    """How full a root port is with full-speed (12M) devices, the ones that share its small budget: 82%, full, or
    nothing when the check is off or the status does not say. A device the port refuses makes it full."""
    budget = summary.get("fs_budget") or 0
    if "fs_load" not in summary or not budget:
        return ""
    if max(summary["fs_load"], summary.get("fs_demand", 0)) >= budget:
        return "full"
    return f"{100 * summary['fs_load'] / budget:.0f}% used"


def port_name(key, devices=()):
    """The name that [usb] port_labels gives the port, or its path."""
    label = next((d["usb"]["label"] for d in devices if d["usb"].get("port") == key and d["usb"].get("label")), "")
    return label or f"Port {key}" if key and "-" in key else f"Bus {key or '?'}"


class USBPorts(Menu):
    """How full each USB port is: why a device was refused, and which port to move it to."""
    title = "USB ports"
    empty = "No USB audio devices"

    def items(self, ui, status, now):
        return [(views.Item(port_name(key, devices), usb_load(summary)), key)
                for key, summary, devices in usb_groups(status)]

    def select(self, ui, key, status, now):
        ui.stack.append(USBPort(key))


class USBPort(Menu):
    empty = "Nothing on this port"

    def __init__(self, key):
        super().__init__()
        self.key = key

    def heading(self, ui, status):
        return port_name(self.key, next((devices for key, _, devices in usb_groups(status) if key == self.key), ()))

    def items(self, ui, status, now):
        return [(views.Item(device_label(dev), "no room" if usb_blocked(dev) else usb_speed(dev["usb"])),
                 dev["identity"]) for key, _, devices in usb_groups(status) if key == self.key for dev in devices]

    def select(self, ui, identity, status, now):
        ui.stack.append(DeviceInfo(identity))


class DeviceInfo(Info):
    """Everything about one device: what it does, where it goes, its USB port and why it does not start."""

    def __init__(self, identity):
        super().__init__()
        self.identity = identity

    def device(self, ui, status):
        return next((d for d in inventory(status, ui.hardware) if self.identity in (d["identity"], d.get("card"))), {})

    def heading(self, ui, status):
        dev = self.device(ui, status)
        return device_label(dev) if dev else known_name(status, ui.hardware, self.identity)

    def picture(self, ui, status):
        return picture(status, self.identity)

    def details(self, ui, status):
        dev = self.device(ui, status)
        if not dev and any(p["identity"] == self.identity for p in status.get("midi_ports", [])):
            return [("Kind", "MIDI"), ("ID", self.identity)]
        if not dev:
            return [("It is unplugged. Its connections come back when you plug it in.", None), ("ID", self.identity)]
        identity, blocked = dev["identity"], usb_blocked(dev)
        rows = [("Kind", device_mode(dev)), ("State", device_state(status, dev))]
        for side in blocked:   # a refusal comes first: it is why the screen was opened
            rows.append(("Input stopped" if side == "in" else "Output stopped",
                         health.reason(status, ui.hardware, blocked[side])))
        for side, label in (("in", "Sends"), ("out", "Plays")):
            info = dev.get(side)
            if info:
                rate = f", {info['rate'] / 1000:g}k" if info.get("rate") else ""
                rows.append((label, f"{info.get('channels', 0)} ch{rate}"))
        for side, label in (("in", "To host"), ("out", "From host")):
            if side in dev and not status.get("standalone"):
                rows.append((label, self.host_channels(ui, status, dev, side)))
        rows += self.midi_rows(ui, status, identity, dev)
        return rows + self.usb_rows(status, dev)

    def host_channels(self, ui, status, dev, side):
        if status.get("hub"):
            pairs = [r.get("dst_pair" if side == "in" else "src_pair") or 1 for r in status.get("routes", [])
                     if (r["src"], r["dst"]) == ((dev["identity"], HOST) if side == "in" else (HOST, dev["identity"]))]
            return ", ".join(f"{2 * p - 1}-{2 * p}" for p in sorted(pairs)) or "no"
        info, saved = dev[side], ui.hardware.get("assignments", {})
        start, size = info.get("start"), info.get("slots", info.get("channels", 0))
        if "start" not in info and dev["identity"] in saved.get(side, {}):
            start = saved[side][dev["identity"]]
            size = saved.get(side + "_channels", {}).get(dev["identity"], size)
        return f"{start}-{start + size - 1}" if start is not None and size else "no free channels"

    def midi_rows(self, ui, status, identity, dev):
        cables = {}
        for endpoint, cable in ui.hardware.get("assignments", {}).get("midi", {}).items():
            cables[endpoint] = cable
        for endpoint in (status.get("midi") or {}).get("endpoints", []):
            cables[endpoint["endpoint"]] = endpoint.get("port")
        rows = []
        for endpoint, cable in cables.items():
            owner, port = endpoint.rsplit("/", 1)
            if owner == identity and not status.get("standalone"):
                rows.append((f"MIDI port {int(port) + 1}", f"host cable {cable}" if cable is not None else "no cable"))
        return rows or ([("MIDI", "yes")] if dev.get("midi") else [])

    def usb_rows(self, status, dev):
        info = dev.get("usb")
        if not isinstance(info, dict):
            return []
        key, speed = usb_root_port(info), info.get("speed")
        summary = next((b for b in status.get("usb_ports", []) if key and b.get("port") == key), {})
        rows = [("USB port", info.get("label") or info.get("port") or "unknown"),
                ("USB speed", f"{speed:g} Mbit/s" if isinstance(speed, (int, float)) else "unknown")]
        loads = [(label, dev[side].get("fs_load")) for side, label in SIDES if isinstance(dev.get(side), dict)]
        if not (isinstance(speed, (int, float)) and speed > 12):
            rows += [(f"USB load {label.lower()}", f"{load} bytes") for label, load in loads if load]
            if "fs_load" in summary:
                rows.append(("Port load", f"{summary['fs_load']} of {summary.get('fs_budget') or 'no limit'}"))
        if info.get("by_port") is True:
            rows.append(("It has no serial number: on another USB port it may count as a new device.", None))
        return rows + [("ID", dev["identity"])]


# ---------------------------------------------------------------- the screensaver

def tri(n, size):
    """A triangle wave: 0, 1... size, size-1... 0, repeating: a position that bounces between 0 and `size`."""
    n %= 2 * size or 1
    return n if n <= size else 2 * size - n


def saver(style, now, wall=None, status=None, hardware=None, levels=None):
    """The screensaver's frame: a small block that moves every SAVER_STEP_S, so no pixel stays lit (an OLED burns
    in). "bounce" is the name, "clock" the time (`wall`, a time.struct_time), "status" three pages of figures."""
    status, step = status or {}, int(now // SAVER_STEP_S)
    x, y = tri(step, 7) / 7, tri(step, 5) / 5
    scene = (status.get("active_scene") or {}).get("name", "")
    if style == "clock":
        rows = ((scene, None),) if scene else ()
        return views.Frame(views.Saver(time.strftime("%H:%M", wall or time.localtime()), rows, x, y, True))
    if style == "status":
        rows = dict(health.machine_rows(status, hardware or {}, levels or {}))
        ends = health.endpoints(status)
        on = [sum(e["side"] == side and bool(e.get("running")) for e in ends) for side in ("in", "out")]
        flowing = sum(not w for w in stored_routes(status).values())
        found = health.problems(status, hardware)
        title, names = ((scene or "rpi-audio", ("CPU", "Memory", "Temperature")),
                        ("Audio " + rows["Audio engine"], ("Sample rate", "Buffer time", "Dropouts")),
                        (found[0].title if found and found[0].blocking else "Connections", ()))[step % 3]
        lines = tuple((name, rows[name]) for name in names) or (
            ("Inputs", str(on[0])), ("Outputs", str(on[1])), ("Audio paths", str(flowing)))
        return views.Frame(views.Saver(title, lines, x, y))
    return views.Frame(views.Saver("rpi-audio", (), x, y))


# ---------------------------------------------------------------- the interface

class UI:
    def __init__(self, prefs=None):
        self.stack = [Live()]
        self.prefs = {**PREFS, **(prefs or {})}   # the Display screen's values, kept up to date by the service
        self.overlay = {}     # key -> (value, deadline): a change shown as made until the status shows it
        self.hardware, self.levels = {}, {}
        self.message, self.message_kind, self.message_until = "", "info", float("inf")
        self.message_seen = False         # whether the message has been drawn
        self.notification = None          # a views.Toast about something that happened (notices.py)
        self.busy_since = None            # when the oldest unanswered command was sent
        self.focus, self.focus_at = None, 0.0

    @property
    def screen(self):
        return self.stack[-1]

    def rest(self):
        """Back to the live screen after a long time without input, unless something waits for an answer."""
        if not isinstance(self.screen, (Live, PowerWait)) and self.message_kind != "error":
            self.stack = [Live()]

    def say(self, text, kind="success"):
        """What the display says about the last press: at once, or once its command is accepted (uiservice)."""
        self.message, self.message_kind, self.message_until, self.message_seen = text, kind, float("inf"), False

    def shown(self, key, actual, now):
        """What to show for a value: the one just set until the status agrees or OPTIMISM_S passes."""
        if key in self.overlay:
            value, deadline = self.overlay[key]
            if actual == value or now >= deadline:
                del self.overlay[key]
            else:
                return value
        return actual

    def handle(self, event, status, now=0.0):
        """Takes one event; returns the commands to run, in order."""
        if event not in EVENTS:
            raise ValueError(f"unknown event {event}")
        self.focus_at = now
        if isinstance(self.screen, PowerWait):
            return self.screen.handle(event, self, status, now)
        error = self.message and self.message_kind == "error"
        if error and not self.message_seen:   # it came with this very touch: nobody has read it yet
            return []
        self.message, self.message_kind, self.message_until = "", "info", float("inf")
        if error:   # it covers what a press would act on: the first touch only closes it
            return []
        commands = self.screen.handle(event, self, status, now) or []
        if any(REPLACES.match(command) for command in commands):
            self.overlay.clear()      # what was set before them no longer holds
        return commands

    def render(self, status, now=0.0):
        """The views.Frame for the display."""
        if now >= self.message_until:
            self.message, self.message_until = "", float("inf")
        view = self.screen.view(self, status, now)
        focus = (id(self.screen), getattr(view, "cursor", getattr(view, "at", 0)))
        if focus != self.focus:
            self.focus, self.focus_at = focus, now
        self.message_seen = bool(self.message)
        toast = views.Toast(self.message, kind=self.message_kind) if self.message else self.notification
        frame = views.Frame(view, toast, self.busy_since is not None and now - self.busy_since >= BUSY_S)
        if render.scrolls(view):
            frame = replace(frame, tick=int(max(0, now - self.focus_at) / 0.35))
        return frame
