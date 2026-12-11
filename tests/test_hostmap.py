# SPDX-License-Identifier: GPL-3.0-or-later
"""The host's view of rpi-audio's channels and MIDI cables (bridge/rpi-audiod/hostmap.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bridge" / "rpi-audiod"))
import hostmap  # noqa: E402

TRK, MIX, SYN, GP, KEYS = "usb-trk-1", "usb-3-2-mix", "usb-1-1-syn", "usb-gp-2", "usb-keys-3"


def hub_status(**extra):
    status = {
        "hub": {"identity": "local-dac"}, "gadget_channels": 26, "host_profile": "force",
        "host_profile_details": {"force": {"reserve_in": [1, 2], "reserve_out": []}},
        "devices": [
            {"identity": TRK, "name": "Tracker",
             "in": {"channels": 8, "names": ["T1", "T2", "T3", "T4", "T5", "T6", "Master L", "Master R"]},
             "out": {"channels": 2, "names": ["Return L", "Return R"]}},
            {"identity": MIX, "name": "Mixer", "in": {"channels": 2}},
            {"identity": GP, "name": "Guitar Rig", "in": {"channels": 1}},
            {"identity": "local-dac", "name": "pHAT DAC", "local": True, "out": {"channels": 2}},
            {"identity": "usb-host", "name": "USB host", "virtual": True},
        ],
        "routes": [
            {"src": TRK, "dst": "usb-host", "src_pair": 4, "dst_pair": 2},
            {"src": MIX, "dst": "usb-host", "dst_pair": 2},
            {"src": SYN, "dst": "usb-host", "dst_pair": 2, "waiting": "not here"},
            {"src": TRK, "dst": "usb-host", "src_pair": 1, "dst_pair": 4},
            {"src": GP, "dst": "usb-host", "dst_pair": 5},
            {"src": "usb-host", "dst": "local-dac"},
            {"src": "usb-host", "dst": TRK, "src_pair": 6},
        ],
        "midi": {"ports": 8, "control_port": 1, "endpoints": [{"endpoint": f"{TRK}/0", "port": 3}]},
        "midi_ports": [{"identity": TRK, "port": 0}, {"identity": KEYS, "port": 0}],
    }
    status.update(extra)
    return status


STATE = {"names": {SYN: {"name": "ZERO-OS", "in": {"1": "Synth L", "2": "Synth R"}}},
         "midi": {f"{SYN}/0": 2, f"{TRK}/0": 3}}


def by_first(rows):
    return {r["first"]: r for r in rows}


def test_inputs_in_pairs_with_mix_reserved_and_free_runs():
    hmap = hostmap.build(STATE, hub_status())
    rows = by_first(hmap["inputs"])
    assert rows[1]["state"] == "reserved" and rows[1]["last"] == 2
    mix = rows[3]
    assert mix["state"] == "routed" and [e["name"] for e in mix["ends"]] == ["Tracker", "Mixer", "ZERO-OS"]
    trk, _, syn = mix["ends"]
    assert (trk["first"], trk["last"], trk["labels"]) == (7, 8, ["Master L", "Master R"])
    assert syn["present"] is False and syn["labels"] == ["Synth L", "Synth R"]
    assert rows[5] == {"first": 5, "last": 6, "state": "free", "ends": []}
    assert rows[7]["ends"][0]["labels"] == ["T1", "T2"]
    # A mono device fills its pair from its one channel.
    assert (rows[9]["ends"][0]["first"], rows[9]["ends"][0]["last"]) == (1, 1)
    # The free pairs after the last route merge into one row up to the last channel.
    assert hmap["inputs"][-1] == {"first": 11, "last": 26, "state": "free", "ends": []}


def test_outputs_show_where_the_host_plays():
    rows = by_first(hostmap.build(STATE, hub_status())["outputs"])
    assert rows[1]["ends"][0]["name"] == "pHAT DAC"
    assert rows[3] == {"first": 3, "last": 10, "state": "free", "ends": []}
    assert rows[11]["ends"][0]["labels"] == ["Return L", "Return R"]


def test_midi_cables_control_present_absent_free_and_parked():
    midi = hostmap.build(STATE, hub_status())["midi"]
    assert midi["ports"] == 8
    cables = midi["cables"]
    assert cables[0] == {"cable": 1, "state": "control"}
    assert cables[1]["cable"] == 2 and cables[1]["name"] == "ZERO-OS" and cables[1]["present"] is False
    assert cables[2]["cable"] == 3 and cables[2]["name"] == "Tracker" and cables[2]["present"] is True
    assert cables[3] == {"cable": 4, "last": 8, "state": "free"}
    assert midi["parked"] == [KEYS]


def test_host_mode_uses_the_assigned_blocks():
    status = {"gadget_channels": 4, "devices": [{"identity": MIX, "name": "Mixer", "in": {"start": 3, "channels": 2}}]}
    rows = by_first(hostmap.build({}, status)["inputs"])
    assert rows[1]["state"] == "free" and rows[3]["ends"][0]["name"] == "Mixer"


def test_lines_read_like_the_host_sees_them():
    text = "\n".join(hostmap.lines(hostmap.build(STATE, hub_status()), "force"))
    assert "26 in / 26 out, 8 MIDI cables (host profile force)" in text
    assert "  IN 1-2     reserved" in text
    assert "  IN 3-4     Tracker 7-8 (Master L, Master R) + Mixer 1-2 + ZERO-OS 1-2 (Synth L, Synth R) [absent]" in text
    assert "  OUT 11-12  Tracker 1-2 (Return L, Return R)" in text
    assert "  2          ZERO-OS [absent]" in text
    assert "  4-8        free" in text
    assert f"parked (no cable): {KEYS}" in text


def test_empty_status_does_not_break():
    hmap = hostmap.build(None, {})
    assert hmap["inputs"] == [] and hmap["midi"]["cables"] == []
    assert hostmap.lines(hmap)[0].startswith("What the USB host sees: 0 in")
