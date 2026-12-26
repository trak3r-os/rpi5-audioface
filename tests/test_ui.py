# SPDX-License-Identifier: GPL-3.0-or-later
"""The small-display interface (bridge/rpi-audio-ui/ui.py): screens, navigation and the commands it sends."""

import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge" / "rpi-audio-ui"))
sys.path.insert(0, str(ROOT / "bridge" / "rpi-audiod"))
import health  # noqa: E402
import midi  # noqa: E402
import routing  # noqa: E402
import ui as display  # noqa: E402
import views  # noqa: E402

MIXER, GP, TRK = "usb-mixer", "usb-gp150", "usb-tracker"
RUN = {"muted": False, "running": True, "rate": 48000}


def route(src, dst, src_pair=1, dst_pair=1, waiting=None):
    return {"src": src, "dst": dst, "src_pair": src_pair, "dst_pair": dst_pair, "waiting": waiting}


def status(routes=(), presets=(), **extra):
    """A hub: a mixer, a guitar box with four channels out, an eight-channel tracker, the DAC and the USB host."""
    devices = [
        {"identity": MIXER, "card": "CODEC", "name": "Mixer", "in": {"channels": 2, "level": None, **RUN}},
        {"identity": GP, "card": "GP150", "name": "GP-150", "in": {"channels": 2, "level": 100, **RUN},
         "out": {"channels": 4, "level": 80, **RUN}},
        {"identity": TRK, "card": "Tracker", "name": "Tracker", "in": {"channels": 8, "level": None, **RUN},
         "out": {"channels": 2, "level": None, **RUN}},
        {"identity": "local-dac", "card": "dac", "name": "pHAT DAC", "local": True,
         "out": {"channels": 2, "fixed_level": True, **RUN}},
        {"identity": "usb-host", "name": "USB host", "virtual": True, "in": {"channels": 26, **RUN},
         "out": {"channels": 26, **RUN}}]
    outputs = [{"identity": "local-dac", "name": "pHAT DAC", "enabled": True, "level": 100, "state": "active"},
               {"identity": "usb-host", "name": "USB host", "enabled": True, "level": 100, "state": "active"},
               {"identity": "network-rtp", "name": "Network RTP", "enabled": False, "level": 80, "state": "disabled"}]
    return {"engine_mode": "hub", "hub": {"channels": 2, "rate": 48000}, "jack_ready": True,
            "host_playback_rate": 44100, "devices": devices, "routes": list(routes), "outputs": outputs,
            "presets": list(presets), **extra}


def in_host_mode(st):
    """The same Pi with the host's clock: its DAC and the host are no devices, and each device goes to the host."""
    st = {k: v for k, v in st.items() if k != "hub"}
    st.update(engine_mode="host", gadget_channels=26, devices=st["devices"][:3])
    st["devices"][0]["in"]["start"] = 3
    return st


SCENES = ({"slot": 1, "name": "Live"}, {"slot": 3, "name": "Practice"})


def press(u, st, *events, now=0.0):
    sent = []
    for event in events:
        sent += u.handle(event, st, now)
    return sent


def text(u, st, now=0.0):
    return views.plain(u.render(st, now))


def chosen(u, st):
    """What a press would act on."""
    view = u.render(st).view
    if isinstance(view, views.Home):
        return view.name
    if isinstance(view, views.Cable):
        return view.target
    if isinstance(view, views.Patch):
        return view.sources[view.cursor] if view.sources else ""
    if isinstance(view, views.Choice):
        return view.buttons[view.chosen]
    if isinstance(view, views.Mixer):
        return f"{view.strips[view.cursor].name} {view.strips[view.cursor].side}"
    return view.items[view.cursor].label if view.items else ""


def pick(u, st, *labels, now=0.0):
    """Turns to each label and presses it, as a user would; returns the commands sent."""
    sent = []
    for label in labels:
        for turn in ("cw", "ccw"):
            for _ in range(30):
                if chosen(u, st) == label:
                    break
                sent += u.handle(turn, st, now)
            if chosen(u, st) == label:
                break
        assert chosen(u, st) == label, (label, text(u, st))
        sent += u.handle("push", st, now)
    return sent


def at(st, *labels):
    """An interface opened at Home and taken to a place."""
    u = display.UI()
    press(u, st, "push")
    assert pick(u, st, *labels) == []
    return u


# --- the resting screen and the carousel ------------------------------------------------------

def test_the_resting_screen_shows_the_scene_the_meters_and_the_host():
    st = status([route(MIXER, "local-dac")], SCENES, active_scene={"slot": 3, "name": "Practice", "modified": True})
    u = display.UI()
    u.levels = {"in": 0.5, "out": 1.0}
    u.hardware = {"usb_state": "configured"}
    assert text(u, {**st, "feeder": "jack"}) == ["Practice", "IN -6", "OUT CLIP", "Host audio on", "48 kHz"]
    assert u.screen.meters == "mix"
    u.levels = {}
    assert text(u, st)[1:3] == ["IN --", "OUT --"]
    # Without a scene it says what the hub is, and without a service that there is none.
    assert text(u, status([route(MIXER, "local-dac")]))[0] == "Audio hub"
    assert text(u, {})[:4] == ["rpi-audio", "IN --", "OUT --", "! Audio service off"]


@pytest.mark.parametrize("event", ["cw", "ccw", "push", "confirm"])
def test_any_touch_opens_home_and_never_changes_the_sound(event):
    u, st = display.UI(), status([route(MIXER, "local-dac")])
    assert press(u, st, event) == [] and isinstance(u.screen, display.Home)
    assert press(u, st, "back", "back") == [] and isinstance(u.screen, display.Live)


def test_home_goes_round_and_each_place_says_something_live():
    st = status([route(MIXER, "local-dac"), route(TRK, "usb-host", 1, 2, "usb-host is not here")], SCENES)
    st["devices"][1]["out"]["muted"] = True
    u, seen = at(st), {}
    for _ in range(7):
        view = u.render(st).view
        seen[view.name] = view.info
        press(u, st, "cw")
    assert list(seen) == ["Audio", "Levels", "Scenes", "MIDI", "Check", "System", "Power"]
    assert chosen(u, st) == "Audio"          # round again
    assert seen["Audio"] == "1 active, 1 waiting" and seen["Levels"] == "GP-150 muted"
    assert seen["Scenes"] == "2 scenes" and seen["MIDI"] == "Nothing connected" and seen["Check"] == "No problems"
    press(u, st, "ccw")
    assert chosen(u, st) == "Power"


def test_push_and_confirm_are_the_same_button():
    st = status([route(MIXER, "local-dac")], SCENES)
    for path in (("push",) * 4, ("push", "cw", "cw", "push", "push")):
        a, b = display.UI(), display.UI()
        assert press(a, st, *path) == press(b, st, *("confirm" if e == "push" else e for e in path))
        assert text(a, st) == text(b, st)


def test_an_unknown_event_is_an_error():
    with pytest.raises(ValueError):
        display.UI().handle("shake", {})


# --- audio ------------------------------------------------------------------------------------

def test_a_cable_is_plugged_and_pulled_and_shows_it_at_once():
    st = status()
    u = at(st, "Audio", "Mixer")
    assert text(u, st) == ["Mixer", "pHAT DAC [off]", "Push to connect"]
    assert press(u, st, "push") == [f"route {MIXER} local-dac src=1 dst=1"]
    assert text(u, st)[1:] == ["pHAT DAC [on]", "Connected"]            # before the service confirms it
    assert text(u, st, display.OPTIMISM_S + 1)[1] == "pHAT DAC [off]"   # and not for ever if it never does
    st["routes"] = [route(MIXER, "local-dac")]
    assert text(u, st)[1] == "pHAT DAC [on]"
    assert press(u, st, "push") == [f"unroute {MIXER} local-dac src=1 dst=1"]


def test_the_patch_shows_where_each_source_goes_and_what_waits():
    away = "usb-7777:0001-x"
    st = status([route(TRK, "local-dac"), route(TRK, "usb-host", 1, 2, "usb-host is not here"),
                 route(away, "local-dac", waiting=f"{away} is not here")])
    u = at(st, "Audio")
    pick_names = u.render(st).view.sources
    assert pick_names == ("Mixer", "GP-150", "Tracker", "USB host", "USB 0001")   # what is away comes last
    assert text(u, st)[-1] == "Push to connect"
    press(u, st, "cw", "cw")
    assert u.render(st).view.targets == (("pHAT DAC", "", False), ("Host", "3-4", True))


def test_a_device_is_not_offered_to_itself():
    st = status()
    u, targets = at(st, "Audio", "GP-150"), []
    for _ in range(6):
        targets.append(chosen(u, st))
        press(u, st, "cw")
    assert list(dict.fromkeys(targets)) == ["pHAT DAC", "USB host", "Tracker"]


def test_a_route_of_a_device_that_is_away_can_be_removed():
    away = "usb-7777:0001-x"
    st = status([route(away, "local-dac", 2, 1, f"{away} is not here")])
    u = at(st, "Audio", "USB 0001")
    assert isinstance(u.screen, display.PairFrom)      # its connection is on 3-4, not on the first pair
    press(u, st, "push")
    assert text(u, st) == ["USB 0001 3-4", "pHAT DAC [waiting]", "USB 0001 unplugged"]
    assert press(u, st, "push") == [f"unroute {away} local-dac src=2 dst=1"]


def test_a_second_press_after_cutting_never_acts_on_a_neighbour():
    """What is away has a row only for its cables; without them the row stays until the screen is left."""
    away = "usb-7777:0001-x"
    waiting = f"{away} is not here"
    st = status([route(MIXER, away, waiting=waiting), route(MIXER, "local-dac")])
    u = at(st, "Audio", "Mixer")
    assert pick(u, st, "USB 0001") == [f"unroute {MIXER} {away} src=1 dst=1"]
    st = status([route(MIXER, "local-dac")])
    assert text(u, st, 9.0)[1:] == ["USB 0001 [off]", "Push to connect"]
    assert press(u, st, "push", now=9.0) == [f"route {MIXER} {away} src=1 dst=1"]

    st = status([route(away, "local-dac", 1, 1, waiting), route(away, "local-dac", 3, 1, waiting)])
    u = at(st, "Audio", "USB 0001", "5-6")      # a source, and its channels
    assert press(u, st, "push") == [f"unroute {away} local-dac src=3 dst=1"]
    st = status([route(away, "local-dac", 1, 1, waiting)])
    press(u, st, "back", now=9.0)
    assert u.render(st, 9.0).view.sources == ("1-2", "5-6") and chosen(u, st) == "5-6"
    st = status()
    press(u, st, "back", now=9.0)
    assert chosen(u, st) == "USB 0001"
    assert "USB 0001" not in at(st, "Audio").render(st).view.sources

    st = status([route(MIXER, away, 1, 1, waiting), route(MIXER, away, 1, 4, waiting)])
    u = at(st, "Audio", "Mixer", "USB 0001")      # the channels of a destination
    assert pick(u, st, "7-8") == [f"unroute {MIXER} {away} src=1 dst=4"]
    st = status([route(MIXER, away, 1, 1, waiting)])
    assert press(u, st, "push", now=9.0) == [f"route {MIXER} {away} src=1 dst=4"]


def test_a_route_that_waits_says_whether_its_output_is_muted_off_or_missing():
    gone = "usb-host is not here"
    st = status([route(MIXER, "usb-host", 1, 2, gone), route("usb-host", "local-dac", waiting=gone)])
    assert text(at(st, "Audio", "Mixer", ), st)[2] == "Host audio off"
    st["outputs"][1]["enabled"] = False
    assert text(at(st, "Audio", "Mixer"), st)[2] == "USB host is muted"
    assert text(at(st, "Audio", "USB host", "1-2"), st)[2] == "Host audio off"      # what it sends cannot be muted
    assert [p.title for p in health.problems(st)][0] == "USB host is muted"
    # A stream that is off is the user's choice: Check has it, and nothing says "unplugged".
    st = status([route(MIXER, "network-rtp", waiting="network-rtp is not here"), route(MIXER, "local-dac")])
    assert text(at(st, "Audio", "Mixer"), st)[1] == "pHAT DAC [on]"
    found = {p.title: p for p in health.problems(st)}
    assert not found["Network RTP is off"].blocking and not any("unplugged" in title for title in found)
    u = at(st, "Check", "Network RTP is off", "Level")
    assert press(u, st, "push") == ["output network-rtp on"]


def test_host_mode_leaves_out_the_connections_of_the_other_modes():
    st = in_host_mode(status([route(GP, "local-dac", waiting="local-dac is not here"),
                              route(MIXER, "usb-host", waiting="usb-host is not here"), route(MIXER, TRK)]))
    assert [p.title for p in health.problems(st)] == []
    u = at(st, "Audio")
    assert u.render(st).view.targets == (("Tracker", "", False), ("Host", "3-4", False))
    assert text(at(st, "Audio", "Mixer"), st)[1] == "Tracker [on]"
    assert " pHAT DAC" not in " ".join(text(at(st, "Check", "Devices"), st))
    st["devices"][0]["in"]["running"] = True
    st["routes"] = []
    u = display.UI()
    u.hardware = {"usb_state": "configured"}
    away = {**st, "routes": [route("usb-7777:0001-x", TRK, waiting="usb-7777:0001-x is not here")]}
    assert text(u, away)[3] == "Host starting"       # sound goes to the host by itself, so what is away is no news


def test_cutting_one_host_pair_keeps_the_others():
    st = status([route(GP, "usb-host", 1, 2), route(GP, "usb-host", 1, 7)])
    u = at(st, "Audio", "GP-150")
    assert text(u, st) == ["GP-150", "USB host [on]", "On 3-4, 13-14. Push: channels"]
    pick(u, st, "USB host")
    assert chosen(u, st) == "3-4"
    assert press(u, st, "push") == [f"unroute {GP} usb-host src=1 dst=2"]
    state = {"routes": [{"src": GP, "dst": "usb-host", "dst_pair": 2}, {"src": GP, "dst": "usb-host", "dst_pair": 7}]}
    state, _ = midi.apply_command(state, midi.parse_command(f"unroute {GP} usb-host src=1 dst=2"))
    assert [r.dst_pair for r in routing.from_state(state)] == [7]


def test_the_channels_of_a_device_have_names_and_their_own_cables():
    st = status([route(TRK, "local-dac", 2)])
    st["devices"][2]["in"]["names"] = ["Kick", "Snare", "Amp L", "Amp R"]
    u = at(st, "Audio", "Tracker")
    assert u.render(st).view.sources == ("1-2 Kick/Snare", "3-4 Amp", "5-6", "7-8")
    assert chosen(u, st) == "3-4 Amp"        # it starts on what is connected
    pick(u, st, "5-6")
    assert text(u, st)[0] == "Tracker 5-6"
    assert press(u, st, "push") == [f"route {TRK} local-dac src=3 dst=1"]


def test_host_channels_say_what_is_on_them_and_start_on_a_free_pair():
    st = status([route(MIXER, "usb-host", 1, 2)], host_profile="stage",
                host_profile_details={"stage": {"reserve_in": [1, 2]}})
    u = at(st, "Audio", "GP-150")
    assert pick(u, st, "USB host") == [f"route {GP} usb-host src=1 dst=3"]       # one press: the first free pair
    assert text(u, st)[1:] == ["USB host [on]", "On 5-6. Push: channels"]
    press(u, st, "push")
    assert text(u, st)[:4] == ["To host channels", " 1-2 reserved [off]", " 3-4 Mixer [off]", ">5-6 [on]"]
    assert pick(u, st, "3-4 Mixer") == [f"route {GP} usb-host src=1 dst=2"]
    assert (u.message, u.message_kind) == ("Mixed with Mixer", "info")
    st["devices"][1]["in"]["start"] = 9      # the pair that the service would give it
    assert pick(at(st, "Audio", "GP-150"), st, "USB host") == [f"route {GP} usb-host src=1 dst=5"]


def test_with_no_free_host_pair_the_user_chooses_where_to_mix():
    st = status([route(TRK, "usb-host", 1, pair) for pair in (1, 2)])
    st["devices"][4]["out"]["channels"] = 4
    u = at(st, "Audio", "Mixer")
    assert pick(u, st, "USB host") == [] and isinstance(u.screen, display.PairTo)


def test_host_mode_shows_the_channels_each_device_has_on_its_own():
    st = {"engine_mode": "host", "gadget_channels": 10, "devices": [
        {"identity": GP, "name": "GP-150", "in": {"channels": 6, "slots": 6, "start": 3, "running": True}}]}
    u = at(st, "Audio")
    assert u.render(st).view.targets == (("Host", "3-8", False),)


def test_a_device_that_leaves_keeps_the_cursor_on_the_same_thing():
    st = status()
    u = at(st, "Audio")
    press(u, st, "cw", "cw")
    assert chosen(u, st) == "Tracker"
    del st["devices"][0]
    assert chosen(u, st) == "Tracker"
    st["devices"] = []
    assert "Plug in a device" in text(u, st) and press(u, st, "push", "cw") == []
    assert text(at({}, "Audio"), {})[-1] == "Audio service off"


# --- MIDI -------------------------------------------------------------------------------------

def midi_status(**extra):
    ports = [{"identity": "usb-keys", "name": "Keys", "port": 0, "in": True, "out": True},
             {"identity": "usb-box", "name": "Box", "port": 0, "in": True, "out": True},
             {"identity": "usb-box", "name": "Box", "port": 1, "in": False, "out": True}]
    return status(midi_ports=ports, midi_routes=[], **extra)


def test_midi_has_the_same_cables():
    st = midi_status()
    u = at(st, "MIDI")
    assert u.render(st).view.sources == ("Keys", "Box")
    pick(u, st, "Keys")
    assert text(u, st) == ["Keys", "Box 1 [off]", "Push to connect"]
    assert pick(u, st, "Box 2") == ["midiroute usb-keys/0 usb-box/1"]
    assert text(u, st)[1] == "Box 2 [on]"
    st["midi_routes"] = [{"src": "usb-keys/0", "dst": "usb-box/1", "waiting": None}]
    assert press(u, st, "push") == ["midiunroute usb-keys/0 usb-box/1"]
    press(u, st, "back", "cw", "push")
    assert chosen(u, st) == "Keys" and press(u, st, "cw") == [] and chosen(u, st) == "Keys"   # not to itself


def test_a_midi_route_of_a_device_that_is_away_can_be_removed():
    away = "usb-1111:2222-z"
    st = midi_status()
    st["midi_routes"] = [{"src": f"{away}/0", "dst": "usb-box/0", "waiting": f"{away}/0 is not here"}]
    u = at(st, "MIDI", "USB 2222")
    assert text(u, st)[1] == "Box 1 [waiting]"
    assert press(u, st, "push") == [f"midiunroute {away}/0 usb-box/0"]


def test_the_host_is_among_the_midi_connections_but_cannot_be_unplugged():
    st = midi_status(midi={"host_connected": True, "endpoints": [{"endpoint": "usb-keys/0", "port": 5}]})
    u = at(st, "MIDI")
    assert u.render(st).view.targets == (("Host", "5", False),)
    pick(u, st, "Keys", "USB host")
    assert text(u, st)[1:] == ["USB host [on]", "Always connected"] and press(u, st, "push") == []
    st["midi"]["host_connected"] = False
    assert text(u, st)[1:] == ["USB host [waiting]", "No USB host"]


def test_midi_says_when_there_is_nothing_to_connect():
    assert "No MIDI devices" in text(at(status(), "MIDI"), status())
    host = {"engine_mode": "host", "devices": []}
    assert "The host does the MIDI in this audio mode" in text(at(host, "MIDI"), host)


# --- levels -----------------------------------------------------------------------------------

def test_the_mixer_has_every_input_and_output_and_the_encoder_moves_a_level():
    st = status()
    u = at(st, "Levels")
    assert text(u, st) == [" From Mixer in --", " From GP-150 in 100%", " From Tracker in --", ">To pHAT DAC out 100%",
                           " To USB host out 100%", " To GP-150 out 80%", " To Tracker out --"]
    assert [s.short for s in u.render(st).view.strips] == ["MIX", "GP", "TRA", "DAC", "USB", "GP", "TRA"]
    assert u.screen.meters == "detail"
    pick(u, st, "To GP-150 out")
    assert u.screen.meters == "detail" and text(u, st) == ["GP-150", "Sound to it", "80%", "Push: mute"]
    assert press(u, st, "ccw", "ccw") == [f"volume {GP} out 75", f"volume {GP} out 70"]
    assert text(u, st)[2] == "70%"
    assert press(u, st, *("cw",) * 9)[-1] == f"volume {GP} out 100"
    assert press(u, st, "cw") == []          # it stops at the end, and sends nothing
    assert press(u, st, "back") == [] and isinstance(u.screen, display.Levels)


def test_levels_starts_on_what_one_hears():
    st = status()
    assert chosen(at(st, "Levels"), st) == "To pHAT DAC out"
    st["devices"][3]["identity"] = "usb-codec"      # DAC only, on a sound card of the user's choice
    u = at(st, "Levels")
    assert chosen(u, st) == "To pHAT DAC out"
    assert press(u, st, "push", "ccw") == ["output local-dac level 95"]
    st["outputs"][0]["enabled"], st["devices"][3]["out"]["muted"] = False, True
    assert press(u, st, "push") == ["output local-dac on", "mute usb-codec out off"]
    st = in_host_mode(status())
    assert chosen(at(st, "Levels"), st) == "To USB host out"
    assert chosen(at({"devices": st["devices"][:1]}, "Levels"), {"devices": st["devices"][:1]}) == "From Mixer in"


def test_a_muted_network_stream_can_be_unmuted_from_the_same_page():
    st = status()
    st["devices"].append({"identity": "network-rtp", "name": "Network RTP", "virtual": True, "out": {"channels": 2}})
    st["outputs"][2]["enabled"] = True
    u = at(st, "Levels", "To Network RTP out")
    assert press(u, st, "push") == ["output network-rtp off"]
    st["outputs"][2]["enabled"] = False
    assert text(u, st)[2:] == ["MUTED", "Push: unmute"]
    assert press(u, st, "push") == ["output network-rtp on"]
    u = at(st, "Levels")
    assert "To Network RTP" not in [strip.name for strip in u.render(st).view.strips]   # one that is off has no strip


def test_a_network_stream_muted_from_the_mixer_keeps_its_strip():
    st = status()
    st["devices"].append({"identity": "network-rtp", "name": "Network RTP", "virtual": True, "out": {"channels": 2}})
    st["outputs"][2]["enabled"] = True
    u = at(st, "Levels", "To Network RTP out")
    press(u, st, "push", "back")
    st["outputs"][2]["enabled"] = False
    assert chosen(u, st) == "To Network RTP out"
    assert press(u, st, "push", "push") == ["output network-rtp on"]


def test_in_host_mode_what_goes_to_the_host_has_a_level():
    st = in_host_mode(status())
    u = at(st, "Levels", "To USB host out")
    assert press(u, st, "ccw") == ["output usb-host level 95"]
    assert "pHAT DAC" not in " ".join(row.name for row in display.strips(u, st, 0.0, True))
    st["outputs"][1]["enabled"] = False
    assert [(p.title, p.fix) for p in health.problems(st)] == [("USB host is muted", ("strip", "usb-host", "out"))]
    u = at(st, "Check", "USB host is muted", "Level")
    assert press(u, st, "push") == ["output usb-host on"]
    st["outputs"][1].update(enabled=True, level=0)
    assert [p.title for p in health.problems(st)] == ["USB host is at 0%"]


def test_loading_a_whole_setup_forgets_what_was_just_set():
    st = status(presets=SCENES)
    u = at(st, "Levels", "From GP-150 in")
    press(u, st, "ccw")
    assert text(u, st)[2] == "95%"
    u.stack = [display.Scenes()]
    assert press(u, st, "push", "push") == ["preset load 1"]
    u.stack = [display.Level(GP, "in")]
    assert text(u, st)[2] == "100%"                 # not the 95 % of the setup that was replaced
    for command, replaces in (("host stage", True), ("engine hub", True), ("host save stage full", False),
                              ("host preset stage 3", False), ("preset save 1", False), ("host saved", True)):
        assert bool(display.REPLACES.match(command)) == replaces


def test_a_press_mutes_and_a_muted_channel_says_so():
    st = status()
    u = at(st, "Levels", "From GP-150 in")
    assert press(u, st, "push") == [f"mute {GP} in on"]
    assert text(u, st)[2:] == ["MUTED", "Push: unmute"]
    assert press(u, st, "push") == [f"mute {GP} in off"]


def test_the_dac_is_unmuted_with_both_of_its_switches():
    st = status()
    u = at(st, "Levels", "To pHAT DAC out")
    assert press(u, st, "ccw") == ["output local-dac level 95"]
    assert press(u, st, "push") == ["output local-dac off"]
    st["outputs"][0]["enabled"], st["devices"][3]["out"]["muted"] = False, True
    u = at(st, "Levels", "To pHAT DAC out")
    assert text(u, st)[2] == "MUTED"
    assert press(u, st, "push") == ["output local-dac on", "mute local-dac out off"]


def test_a_level_that_was_never_set_is_proposed_before_it_is_applied():
    st = status()
    u = at(st, "Levels", "From Mixer in")
    assert text(u, st)[2:] == ["Not set yet", "Turn to set it", "Push: mute"]
    assert press(u, st, "cw") == [] and text(u, st)[2:] == ["80%", "Push: set 80%"]
    assert press(u, st, "ccw") == [] and text(u, st)[2] == "75%"
    assert press(u, st, "push") == [f"volume {MIXER} in 75"]
    assert press(u, st, "cw") == [f"volume {MIXER} in 80"]    # from then on it is live


def test_a_device_with_no_level_of_its_own_can_only_be_muted():
    st = status()
    st["devices"][0]["in"].update(fixed_level=True, level=100)
    u = at(st, "Levels", "From Mixer in")
    assert text(u, st)[2] == "Level is fixed" and press(u, st, "cw", "ccw") == []
    assert press(u, st, "push") == [f"mute {MIXER} in on"]


def test_a_level_screen_survives_its_device():
    st = status()
    u = at(st, "Levels", "From Mixer in")
    del st["devices"][0]
    assert "Unplugged" in text(u, st) and press(u, st, "cw", "push") == []


def test_strip_names_are_three_letters_and_do_not_repeat():
    taken = []
    for name in ("pHAT DAC", "Network RTP", "Guitar Rig", "Guitar Hero", "Guitar", "", "8-track"):
        taken.append(display.short_name(name, taken))
    assert taken == ["DAC", "RTP", "GUI", "GHE", "GU2", "?", "8TR"]


# --- scenes -----------------------------------------------------------------------------------

def test_scenes_are_eight_pads_with_the_loaded_one_marked():
    st = status(presets=SCENES, active_scene={"slot": 3, "name": "Practice", "modified": True})
    u = at(st, "Scenes")
    view = u.render(st).view
    assert view.saved == (True, False, True, False, False, False, False, False)
    assert (view.cursor, view.active, view.title, view.note) == (2, 2, "Practice", "Loaded, then changed")
    press(u, st, "ccw", "ccw")
    assert text(u, st) == ["Live", "Push to load"]
    press(u, st, "cw")
    assert text(u, st) == ["Scene 2", "Empty: push to save here"]


def test_a_scene_loads_with_two_presses_and_is_replaced_only_after_a_question():
    st = status(presets=SCENES)
    u = at(st, "Scenes")
    assert press(u, st, "push", "push") == ["preset load 1"] and u.message == "Live loaded"
    assert isinstance(u.screen, display.Scenes)
    press(u, st, "push", "cw", "push")
    assert text(u, st)[0] == "Replace it?" and chosen(u, st) == "Cancel"
    assert press(u, st, "push") == []
    press(u, st, "push", "cw", "push")
    assert press(u, st, "cw", "push") == ["preset save 1"]      # and it keeps its name


def test_unsaved_changes_are_not_lost_without_a_word():
    st = status(presets=SCENES, active_scene={"slot": 3, "name": "Practice", "modified": True})
    u = at(st, "Scenes")
    press(u, st, "push")
    assert text(u, st)[1:3] == ["It has changed since", "it was loaded."] and chosen(u, st) == "Save"
    assert pick(u, st, "Reload") == ["preset load 3"]
    press(u, st, "ccw", "ccw", "push")
    assert text(u, st)[1:3] == ["Loading it loses your", "unsaved changes."] and chosen(u, st) == "Load"


def test_an_empty_slot_saves_with_two_presses():
    st = status(presets=SCENES)
    u = at(st, "Scenes")
    press(u, st, "cw", "push")
    assert chosen(u, st) == "Save" and press(u, st, "push") == ["preset save 2 Scene 2"]


def test_without_a_status_no_scene_can_be_overwritten():
    u = at({}, "Scenes")
    assert text(u, {}) == ["Scenes", "Audio service off"]
    assert press(u, {}, "push", "push", "cw", "push") == []
    st = {k: v for k, v in status().items() if k != "presets"}
    assert text(at(st, "Scenes"), st) == ["Scenes", "The scenes cannot be read"]
    assert press(at(st, "Scenes"), st, "push", "push") == []


# --- check ------------------------------------------------------------------------------------

def test_check_names_the_problem_and_offers_to_fix_it():
    st = status([route(MIXER, "local-dac")])
    st["outputs"][0]["enabled"] = False
    u = at(st, "Check")
    assert text(u, st) == ["Check", ">pHAT DAC is muted", " Signals", " Devices"]
    press(u, st, "push")
    assert text(u, st)[:2] == ["pHAT DAC is muted", "Nothing plays on it."] and chosen(u, st) == "Level"
    press(u, st, "push")
    assert isinstance(u.screen, display.Level)
    assert press(u, st, "push")[0] == "output local-dac on"
    quiet = status([route(MIXER, "local-dac")])
    assert text(at(quiet, "Check"), quiet)[1] == ">No problems"


def test_with_a_warning_on_the_resting_screen_home_opens_on_check():
    st = status([route(MIXER, "local-dac")])
    st["devices"][0]["in"]["muted"] = True
    u = display.UI()
    assert text(u, st)[3] == "! Mixer is muted"
    press(u, st, "push")
    assert chosen(u, st) == "Check"
    press(u, st, "cw")
    assert chosen(u, st) == "System"


def test_check_says_when_nothing_plays_on_the_dac():
    st = status([route(MIXER, "usb-host", 1, 2)])
    assert text(at(st, "Check"), st)[1] == ">Nothing to pHAT DAC"
    assert text(display.UI(), st)[3] != "Nothing to pHAT DAC"      # it is no warning: the host may be all one wants


def test_nothing_connected_leads_to_the_cables():
    st = status()
    u = at(st, "Check", "Nothing connected", "Connect")
    assert isinstance(u.screen, display.AudioFrom)


def test_signals_have_a_meter_each_and_open_the_details():
    st = status()
    u = at(st, "Check", "Signals")
    u.levels = {"p0": 0.5}
    assert text(u, st)[1] == ">From Mixer [-6]" and u.screen.meters == "detail"
    press(u, st, "push")
    assert text(u, st)[:3] == ["From Mixer", "Peak: -6 dB", "State: running"] and u.screen.meters == "detail"
    del st["devices"][0]
    assert text(u, st)[0] == "Unplugged"


def test_devices_lists_what_is_plugged_in_and_what_is_missing():
    away = "usb-7777:0001-x"
    st = status([route(away, "local-dac", waiting=f"{away} is not here")])
    u = at(st, "Check", "Devices")
    u.hardware = {"devices": [{"identity": "usb-keys", "card": "Keys", "name": "Keys", "midi": True}]}
    assert text(u, st)[1:] == [">Keys [on]", " Mixer [on]", " GP-150 [on]", " Tracker [on]", " pHAT DAC [on]",
                               " USB host [on]", " USB 0001 [unplugged]"]
    pick(u, st, "USB 0001")
    assert "It is unplugged" in " ".join(text(u, st))
    press(u, st, "back")
    pick(u, st, "USB host")
    assert isinstance(u.screen, display.USBInfo)


# --- system ----------------------------------------------------------------------------------

def test_every_setting_steps_to_its_next_value_and_wraps():
    u, st = at(status(), "System", "Display"), status()
    assert text(u, st)[1:] == [">Sleep [1 min]", " Screensaver [30 s]", " Saver shows [name]", " Brightness [50%]",
                               " Upside down [off]", " Knob reversed [off]"]
    assert press(u, st, "push") == ["ui idle_s 120"]
    u.prefs.update(idle_s=600.0, saver_s=300, saver_style="status", contrast=0xFF, flip=True)
    assert press(u, st, "push") == ["ui idle_s 0"]
    assert press(u, st, "cw", "push", "cw", "push", "cw", "push", "cw", "push", "cw", "push") == [
        "ui saver_s 0", "ui saver_style bounce", "ui contrast 26", "ui flip false", "ui invert_encoder true"]


def test_a_network_stream_is_switched_and_has_a_level_only_when_it_is_on():
    st = status()
    u = at(st, "System", "Network", "Network RTP")
    assert text(u, st) == ["Network RTP", ">Send [off]", " Details"]
    assert press(u, st, "push") == ["output network-rtp on"]
    assert text(u, st)[1:] == [">Send [on]", " Level [80%]", " Details"]
    st["outputs"][2].update(enabled=True, state="sending")
    st["devices"].append({"identity": "network-rtp", "name": "Network RTP", "virtual": True, "out": {"channels": 2}})
    pick(u, st, "Level")
    assert press(u, st, "cw") == ["output network-rtp level 85"]


def test_audio_mode_asks_first():
    st = status()
    u = at(st, "System", "Audio mode")
    assert chosen(u, st) == "All outputs" and press(u, st, "push") == []
    assert isinstance(u.screen, display.EngineModes)
    pick(u, st, "DAC only")
    assert chosen(u, st) == "Cancel" and pick(u, st, "Change") == ["engine standalone"]


def test_usb_latency_is_sent_and_then_offers_the_restart_that_applies_it():
    st = status(usb_latency={"selected": "normal", "pending": False})
    u = at(st, "System", "USB host", "Latency")
    assert press(u, st, "push") == []             # already normal
    assert press(u, st, "cw", "push") == ["usb latency low"]
    assert text(u, st)[0] == "Restart now?" and chosen(u, st) == "Later"
    assert press(u, st, "push") == []
    st["usb_latency"] = {"selected": "low", "pending": True}
    press(u, st, "back")
    assert "Latency [low *]" in " ".join(text(u, st))
    pick(u, st, "Latency", "Low")                 # still pending: it offers the restart again
    assert pick(u, st, "Restart") == ["system reboot"]


def host_status():
    return status(presets=SCENES, host_profiles=["stage", "studio"], host_profile="stage",
                  host_profile_selection="stage", host_profile_details={
                      "default": {"origin": "configuration", "kind": "reservations"},
                      "stage": {"origin": "user", "kind": "snapshot", "readiness": {"state": "partial", "issues": [
                          {"message": "Missing: Mixer"}]}},
                      "studio": {"origin": "factory", "kind": "preset", "preset": 7, "preset_available": False}})


def test_host_setups_are_used_saved_linked_and_deleted():
    st = host_status()
    u = at(st, "System", "USB host", "Setups")
    assert text(u, st) == ["Host setups", " default", ">stage [in use]", " studio", " Save as new"]
    press(u, st, "push")
    assert [i.label for i in u.render(st).view.items] == ["Use it", "Details", "Link to a scene", "Save over it",
                                                          "Delete it"]
    assert pick(u, st, "Use it", "Use") == ["host stage"]
    assert pick(u, st, "Delete it", "Cancel") == []
    assert pick(u, st, "Delete it", "Delete") == ["host delete stage"]
    # "stage" holds a whole setup, which any of these deletes.
    pick(u, st, "Link to a scene", "3 Practice")
    assert text(u, st)[1:4] == ["stage", "will load scene 3.", "Its setup is deleted."]
    assert pick(u, st, "Link") == ["host preset stage 3"]
    pick(u, st, "No scene")
    assert "Its setup is deleted." in text(u, st)
    assert pick(u, st, "Unlink") == ["host preset stage none"]
    press(u, st, "back")
    pick(u, st, "Save over it", "Channel plan only")
    assert text(u, st)[1:3] == ["stage", "loses everything but the channel plan"]
    assert pick(u, st, "Save") == ["host save stage"]
    pick(u, st, "Everything")
    assert text(u, st)[1:3] == ["stage", "gets what is set up now"]
    assert pick(u, st, "Save") == ["host save stage full"]
    st["host_profile_details"]["stage"]["kind"] = "preset"
    pick(u, st, "Everything")
    assert "and loads no scene" in text(u, st)
    press(u, st, "back", "back")
    pick(u, st, "Details")
    assert "Missing: Mixer" in text(u, st) and "State: incomplete" in text(u, st)


def test_a_new_host_setup_needs_no_typing_and_a_broken_one_is_refused():
    st = host_status()
    st["host_profiles"].append("host-1")
    u = at(st, "System", "USB host", "Setups")
    assert pick(u, st, "Save as new", "Everything") == ["host save host-2 new full"]
    pick(u, st, "studio")
    assert [i.label for i in u.render(st).view.items] == ["Use it", "Details", "Link to a scene"]   # not the user's
    assert pick(u, st, "Use it") == [] and (u.message, u.message_kind) == ("Its scene is empty", "error")


HOST_MAP = {"inputs": [{"first": 1, "last": 2, "state": "reserved", "ends": []},
                       {"first": 3, "last": 4, "state": "routed", "ends": [
                           {"name": "Tracker", "first": 7, "last": 8, "present": True},
                           {"name": "Synth", "first": 1, "last": 2, "present": False}]}],
            "outputs": [{"first": 1, "last": 2, "state": "routed", "ends": [{"name": "pHAT DAC"}]}],
            "midi": {"parked": ["GP-150"], "cables": [{"cable": 1, "state": "control"},
                                                      {"cable": 2, "state": "device", "name": "Synth",
                                                       "present": False},
                                                      {"cable": 3, "last": 8, "state": "free"}]}}


def test_the_host_map_says_what_is_behind_each_channel():
    midi_rows = [("MIDI 1", "remote control"), ("MIDI 2", "Synth (unplugged)"), ("MIDI 3-8", "free"),
                 ("No cable for", "GP-150")]
    assert display.host_map_rows({"host_map": HOST_MAP}) == [
        ("In 1-2", "reserved"), ("In 3-4", "Tracker 7-8 + Synth 1-2 (unplugged)"), ("Out 1-2", "pHAT DAC"), *midi_rows]
    assert display.host_map_rows({"host_map": HOST_MAP}, {}, "midi") == midi_rows
    away = {"identity": "usb-1111:2222-SERIAL", "name": "usb-1111:2222-SERIAL", "present": False}
    row = {"first": 1, "last": 2, "state": "routed", "ends": [away]}
    assert display.host_map_rows({"host_map": {"inputs": [row]}}) == [("In 1-2", "USB 2222 (unplugged)")]
    st = status(host_map=HOST_MAP)
    assert text(at(st, "System", "USB host", "Channels"), st)[1] == "In 1-2: reserved"
    assert text(at(st, "MIDI", "USB host"), st)[0] == "Host MIDI"
    assert "audio service is off" in " ".join(text(at({}, "System", "USB host", "Channels"), {}))


def test_diagnostics_tell_the_session_and_its_events():
    st = status(profile_readiness={"state": "partial", "issues": [{"message": "Missing: GP-150"}]}, version="9.9",
                session={"started": "2026-11-03 12:00:00", "monitor_available": True, "counters": {"xruns": 3},
                         "events": [{"id": 1, "time": "2026-11-03 12:01:00", "severity": "warning",
                                     "detail": "USB host disconnected", "count": 1}]})
    assert text(at(st, "System", "Diagnostics", "Setup check"), st)[2:] == ["State: incomplete", "Missing: GP-150"]
    assert "Dropouts: 3" in text(at(st, "System", "Diagnostics", "Since start"), st)
    assert "Version: 9.9" in text(at(st, "System", "Diagnostics", "Machine"), st)
    u = at(st, "System", "Diagnostics", "Event log")
    assert text(u, st)[1] == ">USB host disconnected [12:01]"
    press(u, st, "push")
    assert "Times: 1" in text(u, st)
    st["session"]["events"] = []
    assert text(u, st)[1] == "It is no longer kept."


def test_the_cable_address_is_used_when_there_is_no_wifi():
    st, u = status(), at(status(), "System")
    u.hardware = {"wifi": {"state": "down"}, "wired": {"ip": "192.0.2.7"}}
    assert text(u, st)[1] == ">Network [192.0.2.7]"
    pick(u, st, "Network", "WiFi")
    assert "By cable: 192.0.2.7" in text(u, st)


# --- power ------------------------------------------------------------------------------------

@pytest.mark.parametrize("label, action", [("Shut down", "poweroff"), ("Restart", "reboot")])
def test_power_starts_on_cancel_and_then_takes_no_more_orders(label, action):
    st = status()
    u = at(st, "Power", label)
    assert chosen(u, st) == "Cancel" and "The host loses its sound." in text(u, st)
    assert press(u, st, "push") == [] and isinstance(u.screen, display.Power)
    assert pick(u, st, label, label) == [f"system {action}"]
    assert press(u, st, "push", "cw", "back", "confirm") == [] and isinstance(u.screen, display.PowerWait)


def test_a_failed_shutdown_can_be_left_with_back_only():
    st = status()
    u = at(st, "Power")
    pick(u, st, "Shut down", "Shut down")
    u.say("Permission denied", "error")
    press(u, st, "push", "cw")
    assert u.message == "Permission denied" and isinstance(u.screen, display.PowerWait)
    press(u, st, "back")
    assert not u.message and isinstance(u.screen, display.Power)


# --- messages, names that scroll, the screensaver ---------------------------------------------

def test_the_first_touch_after_an_error_only_closes_it():
    st = status()
    u = at(st, "Audio", "Mixer")
    u.say("The service said no", "error")
    assert press(u, st, "push") == [] and u.message    # not drawn yet, so nobody has read it
    assert text(u, st)[-1] == "(error) The service said no"
    assert press(u, st, "push") == [] and not u.message
    assert press(u, st, "push") == [f"route {MIXER} local-dac src=1 dst=1"]


def test_a_message_covers_a_notice_and_expires():
    st = status()
    u = at(st, "Audio")
    u.notification = views.Toast("Keys", "Connected", "plug")
    assert text(u, st)[-2:] == ["(plug) Keys", "Connected"]
    u.say("Live loaded")
    u.message_until = 2.0
    assert u.render(st, 1.0).toast.title == "Live loaded" and u.render(st, 2.0).toast.title == "Keys"


def test_the_hourglass_waits_for_a_slow_command():
    u = display.UI()
    u.busy_since = 10.0
    assert not u.render({}, 10.1).busy and u.render({}, 10.0 + display.BUSY_S).busy


def test_only_a_name_that_does_not_fit_makes_the_display_draw_again():
    st = status()
    u = at(st, "Audio")
    assert u.render(st, 1.0) == u.render(st, 9.0)
    st["devices"][0]["name"] = "A mixer with a very long name"
    u.render(st, 10.0)
    first = u.render(st, 10.0)
    assert first.tick == 0 or first != u.render(st, 14.0)
    press(u, st, "cw", now=20.0)
    press(u, st, "ccw", now=21.0)
    assert u.render(st, 21.0).tick == 0 and u.render(st, 25.0).tick > 0     # from the start after each touch


def test_the_screensaver_moves_all_over_and_shows_what_was_chosen():
    st = status(presets=SCENES, active_scene=SCENES[1], session={"counters": {"xruns": 2}})
    hardware = {"machine": {"cpu_pct": 25, "memory_pct": 50, "temperature": 42}}
    frames = [display.saver("status", n * display.SAVER_STEP_S, None, st, hardware, {"_rate": 48000})
              for n in range(40)]
    assert len({(f.view.x, f.view.y) for f in frames}) > 20
    lines = {line for frame in frames for line in views.plain(frame)}
    assert {"Practice", "CPU: 25%", "Sample rate: 48 kHz", "Dropouts: 2", "Inputs: 4"} <= lines
    clock = display.saver("clock", 0, time.strptime("09:05", "%H:%M"), st).view
    assert clock.title == "09:05" and clock.big and clock.rows == (("Practice", None),)
    assert display.saver("bounce", 0).view.title == "rpi-audio"


# --- reading the status -----------------------------------------------------------------------

@pytest.mark.parametrize("state, extra, word", [
    ("not attached", {}, "OFF"), ("suspended", {}, "SUSP"), ("addressed", {}, "WAIT"), ("configured", {}, "IDLE"),
    ("configured", {"host_playback_rate": 44100, "feeder": "silence"}, "SIL"),
    ("configured", {"host_playback_rate": 44100, "feeder": "jack", "jack_ready": True}, "LIVE"),
    ("unknown", {}, "?"), ("unknown", {"midi": {"host_connected": True}}, "IDLE"),
    ("configured", {"standalone": {"rate": 48000}}, "LOC")])
def test_the_host_state_uses_the_connection_and_the_stream(state, extra, word):
    assert display.bridge_state(extra, {"usb_state": state}) == word and word in display.HOST_STATES


def test_inventory_counts_a_physical_device_once():
    hardware = {"devices": [{"identity": "card:GP150", "card": "GP150", "name": "GP150", "midi": True},
                            {"identity": "usb-keys", "card": "Keys", "name": "Keys", "midi": True}],
                "assignments": {"names": {"usb-keys": {"name": "Piano"}}}}
    st = status(midi_ports=[{"identity": "usb-other", "port": 0, "in": True}])
    names = [display.device_label(d) for d in display.inventory(st, hardware)]
    assert names == ["GP-150", "Piano", "Mixer", "Tracker", "pHAT DAC"]
    assert display.device_mode(display.inventory(st, hardware)[0]) == "Audio + MIDI"


def test_problems_put_what_stops_the_sound_first():
    st = status([route(MIXER, "usb-host"), route(GP, TRK)], host_playback_rate=0)
    st["devices"][0]["in"]["level"] = 0
    st["devices"][2]["out"]["blocked"] = "USB full-speed budget: needs 192 B"
    found = health.problems(st, {"usb_state": "configured"})
    assert [(p.title, p.blocking) for p in found] == [
        ("Mixer is at 0%", True), ("Tracker: USB port full", True), ("Host audio off", False),
        ("Nothing to pHAT DAC", False)]
    st["devices"][1]["out"]["muted"] = True      # nothing is connected to it: no problem
    assert health.problems(st, {"usb_state": "configured"}) == found
    assert [p.title for p in health.problems({})] == ["Audio service off"]


def test_every_command_is_one_the_service_accepts():
    """The display speaks the service's own grammar: each command parses, and applies to a state."""
    st = status([route(GP, "usb-host", 1, 2)], SCENES)
    sent = [*press(at(st, "Audio", "Mixer"), st, "push"), *pick(at(st, "Audio", "GP-150", "USB host"), st, "3-4"),
            *press(at(st, "Levels", "From GP-150 in"), st, "push"),
            *press(at(st, "Levels", "From GP-150 in"), st, "ccw"),
            *press(at(st, "Scenes"), st, "push", "push"), *press(at(st, "Scenes"), st, "cw", "push", "push")]
    assert len(sent) == 6
    state = {"routes": [{"src": GP, "dst": "usb-host", "dst_pair": 2}]}
    for command in sent:
        parsed = midi.parse_command(command)
        if parsed.verb != "preset":
            state, _ = midi.apply_command(state, parsed)
    assert [(r.src, r.dst) for r in routing.from_state(state)] == [(MIXER, "local-dac")]
    assert state["mute"]["in"] == [GP] and state["volume"]["in"] == {GP: 95}


# --- USB ports --------------------------------------------------------------------------------

def usb_status(mixer_port="3-1.2"):
    """A fast device on bus 1, and the tracker with the mixer either behind one hub on root port 3-1 (the
    Pi 4's layout: they share its full-speed budget) or the mixer on a root port of its own."""
    root = mixer_port.split(".")[0]
    bus = int(mixer_port.split("-")[0])
    mixer = {"identity": f"usb-{mixer_port}-08bb:2902", "card": "CODEC", "name": "Mixer",
             "usb": {"bus": bus, "port": mixer_port, "speed": 12, "by_port": True},
             "in": {"channels": 2, "fs_load": 196}, "out": {"channels": 2, "fs_load": 192}}
    fast = {"port": "1-1", "bus": 1, "fs_load": 0, "fs_demand": 0, "fs_budget": 1099}
    if root == "3-1":
        mixer["out"]["blocked"] = "USB full-speed budget: needs 192 B, 0 B of 1099 B free on port 3-1"
        ports = [fast, {"port": "3-1", "bus": 3, "fs_load": 1099, "fs_demand": 1291, "fs_budget": 1099}]
    else:
        ports = [fast, {"port": root, "bus": bus, "fs_load": 388, "fs_demand": 388, "fs_budget": 1099},
                 {"port": "3-1", "bus": 3, "fs_load": 903, "fs_demand": 903, "fs_budget": 1099}]
    return {"devices": [
        {"identity": GP, "card": "GP150", "name": "Guitar Rig", "usb": {"bus": 1, "port": "1-1", "speed": 480}},
        {"identity": TRK, "card": "Tracker", "name": "Tracker", "usb": {"bus": 3, "port": "3-1.1", "speed": 12},
         "in": {"channels": 8, "fs_load": 720}, "out": {"channels": 2, "fs_load": 183}},
        mixer, {"identity": "local-dac", "card": "dac", "name": "pHAT DAC", "local": True, "out": {"channels": 2}},
        {"identity": "usb-host", "name": "USB host", "virtual": True}], "usb_ports": ports}


def test_usb_ports_say_how_full_each_is():
    st = usb_status(mixer_port="1-2")
    assert text(at(st, "System", "Diagnostics", "USB ports"), st) == [
        "USB ports", ">Port 1-1 [0% used]", " Port 1-2 [35% used]", " Port 3-1 [82% used]"]
    st = usb_status()
    u = at(st, "System", "Diagnostics", "USB ports")
    assert text(u, st)[1:] == [">Port 1-1 [0% used]", " Port 3-1 [full]"]
    st["usb_ports"][1].update(fs_load=903)       # it would fit, but the port refuses a device
    assert text(u, st)[2] == " Port 3-1 [full]"
    pick(u, st, "Port 3-1")
    assert text(u, st) == ["Port 3-1", ">Tracker [12M]", " Mixer [no room]"]
    st["devices"][0]["usb"]["label"] = "top blue"      # [usb] port_labels
    assert text(at(st, "System", "Diagnostics", "USB ports", "top blue"), st) == ["top blue", ">Guitar Rig [480M]"]


def test_a_refused_device_says_why_and_what_moving_it_does():
    st = usb_status()
    u = at(st, "System", "Diagnostics", "USB ports", "Port 3-1", "Mixer")
    details = dict(u.screen.details(u, st))
    assert details["Output stopped"] == "USB port full" and details["State"] == "stopped"
    assert details["USB port"] == "3-1.2" and details["Port load"] == "1099 of 1099"
    assert details["USB load in"] == "196 bytes" and details["ID"] == "usb-3-1.2-08bb:2902"
    assert any("another USB port" in label for label in details)
    st["devices"][0]["usb"].update(by_port=False, label="top blue")
    u.stack[-1] = display.DeviceInfo(GP)
    details = dict(u.screen.details(u, st))
    assert details["USB port"] == "top blue" and details["USB speed"] == "480 Mbit/s" and "Port load" not in details
    assert not any("another USB port" in label for label in details)


def test_usb_ports_survive_missing_fields():
    st = usb_status(mixer_port="1-2")
    st["devices"][2]["usb"] = {"bus": 1}                          # no port path, no speed
    st["devices"][1]["usb"] = {"bus": 3, "port": "3-1.1", "speed": "x"}
    st["devices"].append({"identity": "usb-y", "card": "y", "name": "Y", "usb": {"speed": 12}})   # nothing known
    del st["usb_ports"][0]["fs_load"]
    st["usb_ports"][2]["fs_budget"] = 0                          # the check is off
    u = at(st, "System", "Diagnostics", "USB ports")
    assert [key for key, _, _ in display.usb_groups(st)] == ["1", "1-1", "3-1", None]
    assert text(u, st)[1:] == [">Bus 1", " Port 1-1", " Port 3-1", " Bus ?"]
    for port in ("Bus 1", "Port 3-1", "Bus ?"):
        pick(u, st, port)
        assert "[?]" in text(u, st)[1] or "[12M]" in text(u, st)[1]
        press(u, st, "push")
        assert u.render(st)
        press(u, st, "back", "back")
    st["devices"], st["usb_ports"] = [], []
    assert text(u, st)[1] == "No USB audio devices" and press(u, st, "push") == []


def test_every_screen_opens_with_an_empty_status_and_an_empty_machine():
    """Whatever is missing from the status, no screen fails."""
    for st in ({}, status(), {"devices": [], "engine_mode": "host"}):
        for depth in range(3):
            for turns in range(8):
                u = display.UI()
                press(u, st, "push", *("cw",) * turns, "push")
                for _ in range(depth):
                    press(u, st, "cw", "push")
                assert views.plain(u.render(st, 1.0))
                press(u, st, "ccw", "back", "back", "back", "back", "back")
                assert isinstance(u.screen, (display.Live, display.PowerWait))
