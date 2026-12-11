# SPDX-License-Identifier: GPL-3.0-or-later
"""What the USB host sees on rpi-audio's channels and MIDI cables, and where each one comes from or goes.

The host only sees numbered channels ("Input 7") and cables ("rpi-audio MIDI 3"): the gadget cannot
name them. This map is the other half: for every host input pair, the device channels that feed it; for
every host output pair, where it is played; for every MIDI cable, the device on it. Absent devices that
keep a route or a cable are listed too, marked absent, so the map does not change when one is unplugged.

build() takes the saved state (slots.json) and the status the service writes; it has no side effects.
lines() turns the map into text for `rpi-audiod map`. tests/test_hostmap.py checks both."""

from audiod import IN, OUT
from outputs import USB


def _pairs(channels):
    return (channels + 1) // 2


def _device_index(status):
    return {d["identity"]: d for d in status.get("devices", []) if isinstance(d, dict) and "identity" in d}


def _name(identity, devices, saved_names):
    dev = devices.get(identity)
    if dev and dev.get("name"):
        return dev["name"]
    entry = saved_names.get(identity)
    if isinstance(entry, dict) and entry.get("name"):
        return entry["name"]
    return identity


def _labels(identity, side, first, last, devices, saved_names):
    """Channel names first..last of a device's side, from the status when present, else the saved names."""
    dev = devices.get(identity) or {}
    names = (dev.get(side) or {}).get("names") or []
    saved = ((saved_names.get(identity) or {}).get(side) or {}) if isinstance(saved_names.get(identity), dict) else {}
    out = []
    for ch in range(first, last + 1):
        text = names[ch - 1] if ch - 1 < len(names) and names[ch - 1] else saved.get(str(ch), "")
        out.append(text)
    return out if any(out) else []


def _span(identity, side, pair, devices):
    """(first, last) device channels of a stereo pair; a mono side is channel 1 alone."""
    channels = ((devices.get(identity) or {}).get(side) or {}).get("channels")
    first = 2 * pair - 1
    if channels == 1:
        return 1, 1
    return first, first + 1


def build(state, status):
    """The host map: {"channels", "inputs", "outputs", "midi"}.

    inputs and outputs are lists of {"first", "last", "state", "ends"} over the gadget's channels, in
    pairs: state is "routed", "reserved" or "free" (consecutive free or reserved pairs are merged);
    ends are the device channels on that pair, each {"identity", "name", "first", "last", "labels",
    "present"}. midi is {"ports", "control", "cables": [{"cable", "state", "endpoint"?, "name"?,
    "present"?}], "parked": [names]}."""
    state = state if isinstance(state, dict) else {}
    devices = _device_index(status)
    saved_names = state.get("names") if isinstance(state.get("names"), dict) else {}
    channels = int(status.get("gadget_channels") or 0)
    profile = (status.get("host_profile_details") or {}).get(status.get("host_profile") or "default", {})
    reserved = {IN: set(profile.get("reserve_in") or []), OUT: set(profile.get("reserve_out") or [])}
    routes = status.get("routes") if status.get("routes") is not None else state.get("routes", [])

    def end(identity, side, pair):
        first, last = _span(identity, side, pair, devices)
        return {"identity": identity, "name": _name(identity, devices, saved_names), "first": first,
                "last": last, "labels": _labels(identity, side, first, last, devices, saved_names),
                "present": identity in devices}

    ends = {IN: {}, OUT: {}}
    for r in routes if isinstance(routes, list) else []:
        if not isinstance(r, dict):
            continue
        if r.get("dst") == USB:
            ends[IN].setdefault(int(r.get("dst_pair", 1)), []).append(end(r["src"], IN, int(r.get("src_pair", 1))))
        elif r.get("src") == USB:
            ends[OUT].setdefault(int(r.get("src_pair", 1)), []).append(end(r["dst"], OUT, int(r.get("dst_pair", 1))))
    if not status.get("hub"):
        # Host and standalone modes: each device's block sits where it was assigned, no routes.
        for identity, dev in devices.items():
            for side in (IN, OUT):
                info = dev.get(side) or {}
                start, n = info.get("start"), info.get("channels")
                if dev.get("virtual") or dev.get("local") or not start or not n:
                    continue
                for k in range(_pairs(n)):
                    pair = (start + 1) // 2 + k
                    first = 2 * k + 1
                    last = min(first + 1, n)
                    ends[side].setdefault(pair, []).append(
                        {"identity": identity, "name": _name(identity, devices, saved_names), "first": first,
                         "last": last, "labels": _labels(identity, side, first, last, devices, saved_names),
                         "present": True})

    def rows(side):
        out = []
        for pair in range(1, _pairs(channels) + 1):
            first, last = 2 * pair - 1, min(2 * pair, channels)
            if pair in ends[side]:
                out.append({"first": first, "last": last, "state": "routed", "ends": ends[side][pair]})
                continue
            kind = "reserved" if reserved[side] & {first, last} else "free"
            if out and out[-1]["state"] == kind:
                out[-1]["last"] = last
            else:
                out.append({"first": first, "last": last, "state": kind, "ends": []})
        return out

    midi = _midi(state, status, devices, saved_names)
    return {"channels": channels, "inputs": rows(IN), "outputs": rows(OUT), "midi": midi}


def _midi(state, status, devices, saved_names):
    midi = status.get("midi") or {}
    ports = int(midi.get("ports") or 0)
    control = midi.get("control_port")
    assigned = {e["endpoint"]: e["port"] for e in midi.get("endpoints", []) if isinstance(e, dict)}
    saved = state.get("midi") if isinstance(state.get("midi"), dict) else {}
    present = {f"{p['identity']}/{p['port']}" for p in status.get("midi_ports", []) if isinstance(p, dict)}
    present |= set(assigned)
    by_cable = {}
    for endpoint, cable in assigned.items():
        by_cable.setdefault(cable, []).append((endpoint, True))
    for endpoint, cable in saved.items():
        if endpoint not in present and isinstance(cable, int):
            by_cable.setdefault(cable, []).append((endpoint, False))

    def label(endpoint):
        identity, _, port = endpoint.rpartition("/")
        name = _name(identity, devices, saved_names)
        return name if port in ("", "0") else f"{name} port {int(port) + 1}"

    cables = []
    for cable in range(1, ports + 1):
        if cable == control:
            cables.append({"cable": cable, "state": "control"})
        for endpoint, here in sorted(by_cable.get(cable, []), key=lambda e: not e[1]):
            cables.append({"cable": cable, "state": "device", "endpoint": endpoint, "name": label(endpoint),
                           "present": here})
        if cable != control and cable not in by_cable:
            if cables and cables[-1]["state"] == "free":
                cables[-1]["last"] = cable
            else:
                cables.append({"cable": cable, "last": cable, "state": "free"})
    parked = [label(e) for e in sorted(present - set(assigned))]
    return {"ports": ports, "control": control, "cables": cables, "parked": parked}


def _range(prefix, first, last):
    return f"{prefix} {first}" if first == last else f"{prefix} {first}-{last}"


def describe(end):
    """'Tracker 7-8 (Master L, Master R)', with ' [absent]' for a device that is not plugged in."""
    text = f"{end['name']} {_range('', end['first'], end['last']).strip()}"
    if end.get("labels"):
        text += f" ({', '.join(x or '-' for x in end['labels'])})"
    return text + ("" if end.get("present", True) else " [absent]")


def row_text(row):
    """One row's right-hand side: the sources or destinations, 'free' or 'reserved'."""
    if row["state"] != "routed":
        return row["state"]
    return " + ".join(describe(e) for e in row["ends"])


def cable_text(cable):
    if cable["state"] == "control":
        return "rpi-audiod control"
    if cable["state"] == "free":
        return "free"
    return cable["name"] + ("" if cable.get("present", True) else " [absent]")


def lines(hmap, profile=None):
    """The map as text, for `rpi-audiod map`."""
    out = [f"What the USB host sees: {hmap['channels']} in / {hmap['channels']} out, "
           f"{hmap['midi']['ports']} MIDI cables" + (f" (host profile {profile})" if profile else "")]
    for title, prefix, rows in (("Host inputs (Pi -> host)", "IN", hmap["inputs"]),
                                ("Host outputs (host -> Pi)", "OUT", hmap["outputs"])):
        out += ["", title]
        out += [f"  {_range(prefix, r['first'], r['last']):10} {row_text(r)}" for r in rows]
    out += ["", "MIDI cables (rpi-audio MIDI N on the host)"]
    for c in hmap["midi"]["cables"]:
        out.append(f"  {_range('', c['cable'], c.get('last', c['cable'])).strip():10} {cable_text(c)}")
    if hmap["midi"]["parked"]:
        out.append(f"  parked (no cable): {', '.join(hmap['midi']['parked'])}")
    return out
