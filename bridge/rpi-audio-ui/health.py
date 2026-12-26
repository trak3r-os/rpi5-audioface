# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only models of the service's status, shared by the display and the passive peak reader: the audio endpoints,
what each device is called, and what stops the sound (problems())."""

import re
from dataclasses import dataclass

HOST = "usb-host"
AWAY = " is not here"   # how rpi-audiod says that an end of a route is not present


def endpoints(status, hardware=None):
    devices = [dict(d) for d in status.get('devices', [])]
    if status.get('gadget_channels') and not (status.get('hub') or status.get('standalone')):
        channels = status['gadget_channels']
        devices.append({'identity': 'usb-host', 'name': 'USB host', 'card': 'UAC2Gadget',
                        'in': {'client': 'system', 'channels': channels, 'rate': status.get('host_capture_rate', 0),
                               'running': status.get('jack_ready', False)},
                        'out': {'client': 'system', 'channels': channels, 'rate': status.get('host_playback_rate', 0),
                                'running': status.get('jack_ready', False)}})
    for dev in (hardware or {}).get('devices', []):
        if not any(d.get('identity') == dev.get('identity') or d.get('card') == dev.get('card') for d in devices):
            devices.append(dev)
    rows = []
    for dev in devices:
        for side in ('in', 'out'):
            if side not in dev:
                continue
            info = dev[side]
            client = info.get('client') or ('system' if dev.get('local') else '')
            if not client and dev.get('virtual'):
                output = next((o for o in status.get('outputs', []) if o['identity'] == dev['identity']), {})
                client = output.get('client', '')
            rows.append({**info, 'identity': dev['identity'], 'side': side, 'client': client,
                         'name': dev.get('name') or dev.get('card') or dev['identity'],
                         'card': dev.get('card', ''), 'key': dev['identity'] + '/' + side,
                         'meter': 'p' + str(len(rows))})
    return rows


def alone(status):
    """The Pi's own clock runs the audio (all outputs or DAC only), so its routes are the ones stored."""
    return bool(status.get("standalone") or status.get("hub"))


def local_identity(status):
    """The identity of the sound card that runs the Pi's own clock; it is not always "local-dac"."""
    return next((d["identity"] for d in status.get("devices", []) if d.get("local")), "local-dac")


def output_of(status, identity):
    """The entry of the status's outputs behind an identity, {} for what is not one of the Pi's outputs."""
    wanted = "local-dac" if identity == local_identity(status) else identity
    return next((o for o in status.get("outputs", []) if o["identity"] == wanted), {})


def in_mode(status, identity):
    """Whether this audio mode has that end of a route: the DAC needs the Pi's own clock, the USB host the hub."""
    return bool(status.get("hub")) if identity == HOST else alone(status) or identity != "local-dac"


def routes(status):
    """The stored routes that count in this audio mode; the others wait for theirs and are no news."""
    return [r for r in status.get("routes") or [] if in_mode(status, r["src"]) and in_mode(status, r["dst"])]


def feeds_host(status):
    """In host mode every device goes to the host by itself, without routes: whether one does."""
    return not alone(status) and any((d.get("in") or {}).get("start") for d in status.get("devices", []))


def flowing(status):
    """Whether sound can go from something to something now."""
    if any(not r.get("waiting") for r in routes(status)):
        return True
    sides = [d.get(s) or {} for d in status.get("devices", []) for s in ("in", "out")]
    return not alone(status) and any(s.get("start") and s.get("running") for s in sides) and \
        bool(status.get("host_playback_rate") or status.get("host_capture_rate"))


def pcm(endpoint, hardware):
    return hardware.get('pcm', {}).get(endpoint.get('card', '') + '/' + endpoint['side'], {})


def known_name(status, hardware, identity):
    """A device's name, present or not; one that never had a name shows its USB product number, not its identity."""
    if identity == HOST:
        return "USB host"
    for dev in (*status.get("devices", []), *status.get("midi_ports", [])):
        if dev.get("identity") == identity and dev.get("name"):
            return dev["name"]
    saved = ((hardware or {}).get("assignments", {}).get("names") or {}).get(identity)
    if isinstance(saved, dict) and saved.get("name"):
        return saved["name"]
    hmap = status.get("host_map") or {}
    ends = [e for row in (*hmap.get("inputs", []), *hmap.get("outputs", [])) for e in row.get("ends", [])]
    found = next((e["name"] for e in ends if e.get("identity") == identity and e.get("name", identity) != identity), "")
    if found:
        return found
    for dev in (*status.get("devices", []), *(hardware or {}).get("devices", []), *status.get("outputs", [])):
        if dev.get("identity") == identity:
            return dev.get("name") or dev.get("card") or identity
    usb = re.search(r"[0-9a-f]{4}:[0-9a-f]{4}", identity)
    return f"USB {usb[0][5:]}" if usb else identity


def plain_names(status, hardware, text):
    """The service's own words, with the names of the devices instead of their identities."""
    return re.sub(r"\busb-[^\s,;]*[0-9A-Za-z]", lambda m: known_name(status, hardware, m[0]), text)


def off_word(identity):
    """A network stream is off; any other output that does not play is muted."""
    return "off" if identity.startswith("network-") else "muted"


def reason(status, hardware, waiting, src=""):
    """Why a route waits, in plain words, from the service's own text. `src` is where the route comes from: the USB
    host has the same identity at both ends, and only what goes to it can be muted."""
    if waiting.endswith(AWAY):
        identity = re.sub(r"/\d+$", "", waiting[:-len(AWAY)])     # a MIDI end is IDENTITY/PORT
        name = known_name(status, hardware, identity)
        if identity != src and not output_of(status, identity).get("enabled", True):
            return f"{name} is {off_word(identity)}"
        return "Host audio off" if identity == HOST else f"{name} unplugged"
    if "budget" in waiting.lower():
        return "USB port full"
    return plain_names(status, hardware, waiting[:1].upper() + waiting[1:])


@dataclass(frozen=True)
class Problem:
    """Something that stops or may stop the sound. `blocking`: it does so now, for something that is connected.
    `fix` is what the display can offer: ("strip", identity, side) its level and mute, ("audio",) connecting."""
    title: str
    advice: str
    blocking: bool = True
    fix: tuple = ()


def silent(identity, side, name, info, output):
    """[Problem] for an end in use that is muted or at 0 %; `output` is its entry among the Pi's outputs, or {}."""
    level = output.get("level", 100) if output else info.get("level")
    if info.get("muted") or not output.get("enabled", True):
        network = off_word(identity) == "off"
        return [Problem(f"{name} is {off_word(identity)}", "Nothing is sent to the network." if network else
                        "Its sound is off." if side == "in" else "Nothing plays on it.", not network,
                        ("strip", identity, side))]
    return [Problem(f"{name} is at 0%", "Turn its level up.", fix=("strip", identity, side))] if level == 0 else []


def problems(status, hardware=None):
    """The problems, the ones that stop the sound now first."""
    if not status:
        return [Problem("Audio service off", "Wait 10 seconds, or restart it from Power.")]
    hardware, out, stored, local = hardware or {}, [], routes(status), local_identity(status)
    used = {"in": {r["src"] for r in stored}, "out": {r["dst"] for r in stored}}
    if feeds_host(status):
        used["out"].add(HOST)
    present = {d["identity"]: d for d in status.get("devices", [])}
    if alone(status) and not status.get("jack_ready"):
        out.append(Problem("Audio is starting", "Wait a few seconds."))
    for identity, dev in present.items():
        name = known_name(status, hardware, identity)
        why = next((dev[s]["blocked"] for s in ("in", "out") if (dev.get(s) or {}).get("blocked")), "")
        if why:
            full = "budget" in why.lower()
            out.append(Problem(f"{name}: USB port full" if full else f"{name} cannot start",
                               "Move it to another USB port, or unplug a device." if full else
                               reason(status, hardware, why)))
        if not alone(status) and any("start" in (dev.get(s) or {}) and dev[s]["start"] is None for s in ("in", "out")):
            out.append(Problem(f"{name}: no free channels", "All host channels are taken. Unplug a device."))
        for side in ("in", "out"):
            info = dev.get(side)
            if info and (identity in used[side] or not alone(status) and info.get("start")):
                out += silent(identity, side, name, info, output_of(status, identity) if side == "out" else {})
    away = []
    for identity in sorted((used["in"] | used["out"]) - set(present)):
        output = output_of(status, identity) if identity in used["out"] else {}
        if output:     # an output that is off, or the host in host mode, is not among the devices
            out += silent(identity, "out", known_name(status, hardware, identity), {}, output)
        elif identity != HOST:
            away.append(known_name(status, hardware, identity))
    for output in status.get("outputs", []):
        if output.get("enabled") and output.get("state") == "error":
            out.append(Problem(f"{output['name']} failed", output.get("detail") or "Turn it off and on again."))
    if not status.get("standalone"):
        if hardware.get("usb_state") == "not attached":
            out.append(Problem("No USB host", "Connect the USB-C cable to the host.", False))
        elif not (status.get("host_playback_rate") or status.get("host_capture_rate")):
            out.append(Problem("Host audio off", "Choose rpi-audio as its audio device.", False))
    out += [Problem(f"{name} unplugged", "Its connections come back when you plug it in.", False)
            for name in sorted(set(away))]
    if alone(status) and not stored:
        out.append(Problem("Nothing connected", "Connect a source to an output.", False, ("audio",)))
    elif alone(status) and local in present and local not in used["out"]:
        out.append(Problem(f"Nothing to {known_name(status, hardware, local)}", "No source is connected to it.",
                           False, ("audio",)))
    return sorted(out, key=lambda p: not p.blocking)


def percent(value):
    return "--" if value is None else f"{value:.0f}%"


def machine_rows(status, hardware, levels):
    """[(label, value)] about the computer and the audio engine."""
    machine, engine = hardware.get("machine", {}), status.get("engine", {})
    rate = levels.get("_rate", engine.get("rate", 0))
    periods = engine.get("periods", 0)
    local = status.get("hub") or status.get("standalone") or {}
    actual = hardware.get("pcm", {}).get(local.get("card", "UAC2Gadget") + "/out", {})
    period = actual.get("period_size", levels.get("_period", engine.get("period", 0)))
    frames = actual.get("buffer_size", period * periods)
    session = status.get("session", {})
    dsp = levels.get("_dsp_load", session.get("monitor", {}).get("dsp_load"))
    temperature, uptime = machine.get("temperature"), machine.get("uptime")
    return [("CPU", percent(machine.get("cpu_pct"))), ("Memory", percent(machine.get("memory_pct"))),
            ("Temperature", "--" if temperature is None else f"{temperature:.1f} \u00b0C"),
            ("Running for", "--" if uptime is None else f"{uptime / 3600:.1f} h"),
            ("Audio engine", "ready" if status.get("jack_ready") else "waiting"),
            ("Audio load", "--" if dsp is None else f"{dsp:.1f}%"),
            ("Dropouts", str(session.get("counters", {}).get("xruns", "--"))),
            ("Sample rate", f"{rate / 1000:g} kHz" if rate else "--"),
            ("Block", f"{period} frames" if period else "--"),
            ("Buffer", f"{frames} frames" if frames else "--"),
            ("Buffer time", f"{frames * 1000 / rate:.1f} ms" if frames and rate else "--")]
