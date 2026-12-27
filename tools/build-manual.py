#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Builds the project's three web pages, which work offline: docs/index.html, the front page with a working display;
docs/manual/index.html, the illustrated guide made from docs/MANUAL.md; and docs/build/index.html, the build guide,
which takes the case's files from hardware/enclosure/. Their looks are in tools/manual/. Needs Pillow and Markdown;
no Pi or network access.

    tools/build-manual.py                   the pages of this repository
    tools/build-manual.py --site DIR        also the same pages for https://o3chords.com/rpi-audio/, in DIR
    tools/build-manual.py --renders DIR     first makes docs/build/img/ from the case's full-size renders
"""

import argparse
import base64
import copy
import html
import importlib.util
import io
import math
import posixpath
import re
import shutil
import sys
import zipfile
from pathlib import Path

import markdown
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
OUT = DOCS / "manual"
IMAGES = OUT / "img"
BUILD = DOCS / "build"
ENCLOSURE = ROOT / "hardware/enclosure"
LOOKS = ROOT / "tools/manual"
LETTERING = ROOT / "tools/hosts/akai-force-panel/fonts"
REPO = "https://github.com/trak3r-os/rpi5-audioface"
SITE = "https://o3chords.com/rpi-audio/"
sys.path.insert(0, str(ROOT / "bridge/rpi-audio-ui"))
import inputs  # noqa: E402
import render  # noqa: E402
import sh1106  # noqa: E402
import ui  # noqa: E402


def tool(name):
    """One of the scripts next to this one, as a module."""
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), ROOT / f"tools/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The made-up status, hardware and levels of tools/ui-shots.py, so the guide and docs/DISPLAY.md show the same rig.
shots = tool("ui-shots")

INK = "#1c1115"
MUTED = "#66535a"
BERRY = "#b3123f"
BLUE = "#1f5c87"
PAPER = "#f7edf0"
FONTS = Path("/usr/share/fonts/truetype/dejavu")


def font(size=24, bold=False):
    return ImageFont.truetype(str(FONTS / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size)


def sheet(title, height=570):
    image = Image.new("RGB", (1440, height), PAPER)
    draw = ImageDraw.Draw(image)
    draw.text((42, 24), title, font=font(31, True), fill=INK)
    return image, draw


def box(draw, bounds, title, detail="", color=BERRY):
    x0, y0, x1, y1 = bounds
    draw.rounded_rectangle(bounds, 18, fill="white", outline=color, width=3)
    draw.rounded_rectangle((x0, y0, x0 + 9, y1), 4, fill=color)
    draw.text((x0 + 24, y0 + 20), title, font=font(27, True), fill=INK)
    if detail:
        lines = []
        for paragraph in detail.splitlines():
            line = ""
            for word in paragraph.split():
                candidate = f"{line} {word}".strip()
                if line and draw.textlength(candidate, font=font(22)) > x1 - x0 - 48:
                    lines.append(line)
                    line = word
                else:
                    line = candidate
            lines.append(line)
        draw.multiline_text((x0 + 24, y0 + 66), "\n".join(lines), font=font(22), fill=MUTED, spacing=6)


def arrow(draw, start, end, label="", color=BERRY):
    draw.line((start, end), fill=color, width=5)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    points = [end] + [(end[0] - 16 * math.cos(angle + delta), end[1] - 16 * math.sin(angle + delta))
                      for delta in (-0.45, 0.45)]
    draw.polygon(points, fill=color)
    if label:
        x, y = (start[0] + end[0]) / 2, (start[1] + end[1]) / 2
        beside = start[0] == end[0]
        draw.text((x + 14, y) if beside else (x, y - 33), label, font=font(20), fill=color,
                  anchor="lm" if beside else "mm")


def save(image, name):
    image.save(IMAGES / name, optimize=True)


def diagrams():
    image, draw = sheet("Choose the audio mode in System → Audio mode", 880)
    modes = [(155, "USB host only", "Computer / Force", "Record and play over USB"),
             (405, "All outputs", "Local + USB + net", "Listen and record together"),
             (655, "DAC only", "pHAT DAC", "Line output to your speakers")]
    for y, mode, target, detail in modes:
        draw.text((44, y - 65), mode, font=font(26, True), fill=BERRY)
        box(draw, (44, y, 352, y + 140), "Your USB gear", "Guitar, mixer, keyboard")
        box(draw, (566, y, 866, y + 140), "Raspberry Pi", "rpi-audio")
        box(draw, (1076, y, 1395, y + 140), target, detail.replace(" to ", "\nto "))
        arrow(draw, (360, y + 75), (553, y + 75), "USB-A")
        arrow(draw, (874, y + 75), (1063, y + 75), "USB-C" if y == 155 else "All" if y == 405 else "I2S")
    save(image, "01-uses.png")

    image, draw = sheet("Connect the hardware", 680)
    box(draw, (45, 120, 360, 265), "Audio / MIDI gear", "Connect to USB-A")
    box(draw, (550, 120, 870, 265), "Pi + OLED", "Encoder and buttons")
    box(draw, (1060, 120, 1395, 265), "USB host", "Computer or Force")
    arrow(draw, (369, 192), (537, 192), "USB-A")
    arrow(draw, (878, 192), (1047, 192), "USB data")
    box(draw, (45, 405, 360, 550), "Power supply", "Via splitter in host mode")
    box(draw, (550, 405, 870, 550), "pHAT DAC", "All outputs / DAC only")
    box(draw, (1060, 405, 1395, 550), "Listening system", "Amplifier or active speakers")
    arrow(draw, (202, 397), (550, 278), "Power", BLUE)
    arrow(draw, (710, 278), (710, 392), "I2S")
    arrow(draw, (878, 477), (1047, 477), "Line out")
    draw.text((44, 605), "Data and power share the Pi's USB-C port: use the splitter wiring described in the guide.",
              font=font(23), fill=MUTED)
    save(image, "02-connections.png")

    image, draw = sheet("The controls", 470)
    draw.ellipse((100, 125, 320, 345), fill="white", outline=BERRY, width=8)
    draw.line((210, 150, 210, 200), fill=BERRY, width=8)
    draw.text((210, 375), "TURN + PRESS", font=font(26, True), fill=INK, anchor="mm")
    for x, label, detail in ((660, "CONFIRM", "Same as a press"), (1130, "BACK", "Back one screen")):
        draw.ellipse((x - 65, 170, x + 65, 300), fill="white", outline=BLUE, width=6)
        draw.text((x, 330), label, font=font(26, True), fill=INK, anchor="mm")
        draw.text((x, 372), detail, font=font(23), fill=MUTED, anchor="mm")
    draw.text((380, 214), "PUSH", font=font(25, True), fill=BERRY)
    save(image, "03-controls.png")

    image, draw = sheet("USB audio: two directions", 470)
    box(draw, (44, 150, 365, 310), "Guitar processor", "Example: 6 in / 4 out")
    box(draw, (556, 150, 876, 310), "Raspberry Pi", "Keeps channel assignments")
    box(draw, (1066, 150, 1395, 310), "Computer / Force", "Select rpi-audio")
    arrow(draw, (372, 195), (545, 195), "Capture")
    arrow(draw, (885, 195), (1055, 195), "IN 3-8")
    arrow(draw, (1055, 278), (885, 278), "OUT 5-8", BLUE)
    arrow(draw, (545, 278), (372, 278), "Playback", BLUE)
    draw.text((44, 380), "Channel numbers are examples. System → USB host → Channels shows yours.",
              font=font(24), fill=MUTED)
    save(image, "07-usb.png")

    image, draw = sheet("All outputs: one source, several destinations", 680)
    box(draw, (40, 265, 340, 415), "Audio source", "A device or USB host")
    box(draw, (530, 265, 830, 415), "One router", "Independent routes")
    arrow(draw, (350, 340), (520, 340))
    for y, label, detail in ((105, "pHAT DAC", "Listen locally"), (300, "USB host", "Record by cable"),
                             (495, "Network receiver", "RTP/PCM or Link Audio")):
        box(draw, (1055, y, 1395, y + 135), label, detail, BLUE)
        arrow(draw, (840, 340), (1042, y + 65), color=BLUE)
    save(image, "12-outputs.png")

    image, draw = sheet("Display and encoder wiring — physical pin numbers", 820)
    signals = [(1, "3.3 V supply"), (6, "Ground (9 in the printed case)"),
               (3, "OLED SDA / GPIO 2"), (5, "OLED SCL / GPIO 3"),
               (11, "Encoder A / GPIO 17"), (13, "Encoder B / GPIO 27"), (15, "PUSH / GPIO 22"),
               (29, "CONFIRM / GPIO 5"), (31, "BACK / GPIO 6")]
    draw.text((44, 100), "Display board / controls", font=font(27, True), fill=INK)
    for n, (pin, label) in enumerate(signals):
        y = 175 + n * 54
        draw.text((52, y), label, font=font(25), fill=INK)
        draw.text((555, y), f"pin {pin}", font=font(25, True), fill=BERRY)
    selected = {pin for pin, _ in signals}
    draw.rounded_rectangle((880, 110, 1320, 725), 20, fill="white", outline=BERRY, width=3)
    draw.text((1100, 139), "Pi 40-pin header", font=font(26, True), fill=INK, anchor="mm")
    for row in range(20):
        y = 192 + row * 26
        for column in range(2):
            pin = row * 2 + column + 1
            x = 1005 + column * 190
            color = BERRY if pin in selected else "#d9c6cc"
            draw.ellipse((x - 9, y - 9, x + 9, y + 9), fill=color)
            draw.text((x - 26, y), str(pin), font=font(19), fill=INK, anchor="rm")
    draw.text((44, 755), "SH1106 128x64, I2C 0x3C. The pHAT DAC uses pins 2, 4, 6, 12, 35 and 40.",
              font=font(24), fill=MUTED)
    save(image, "13-pins.png")


def build_diagrams():
    """Module checklists, with a readable single-column version for narrow screens."""
    groups = [
        ("1. Core computer", "1 x Raspberry Pi 5 + fan\n1 x microSD card\n1 x 27 W Pi 5 USB-C supply"),
        ("2. USB host connection", "1 x power/data splitter\n2 x USB data cables\nHost computer or sampler"),
        ("3. Local audio", "1 x pHAT DAC + fitted header\n1 x stereo line cable\nAmplifier or powered speakers"),
        ("4. Front panel", "1 x SH1106 I2C OLED\n1 x encoder with PUSH; 2 x buttons\n"
         "Or one compatible combined panel"),
        ("5. Physical assembly", "Printed case, or a box of your own\nJumper wires, screws, knob\n"
         "Room for the fan to breathe"),
        ("6. External equipment", "USB audio / MIDI gear + cables\nEthernet cable if wanted\n"
         "Powered USB hub only if needed"),
    ]
    steps = [
        ("1. Prepare the card", "Write 64-bit Raspberry Pi OS\nSet your own login and network\n"
         "Enable SSH for remote setup"),
        ("2. Fit the DAC", "Disconnect all power and USB\nPrinted case: beside the Pi\nStacked: align all 40 pins"),
        ("3. Wire the controls", "Use the chapter's physical pins\n3.3 V OLED, shared ground\n"
         "Keep DAC I2S signals free"),
        ("4. Connect the cables", "Supply -> splitter POWER\nDATA POWER -> Pi USB-C\n"
         "USB2 DATA -> host (after setup)"),
        ("5. Install and reboot", "Install with --hat --network\nReboot to enable the overlays\n"
         "Check doctor, status and OLED"),
        ("6. Verify one path", "System → Audio mode: All outputs\nAudio: connect a source to pHAT\n"
         "Then check USB and network"),
    ]
    for title, cards, note, name in [
        ("Build checklist: parts by function", groups,
         "Quantities and compatibility notes are in the BOM. These are diagrams, not product photographs.",
         "21-build-parts.png"),
        ("Build sequence: one step at a time", steps,
         "Use the instructions for your exact boards. Disconnect power before changing GPIO wiring.",
         "22-build-steps.png"),
    ]:
        image, draw = sheet(title, 840)
        for index, (heading, detail) in enumerate(cards):
            x = 42 + (index % 2) * 700
            y = 105 + (index // 2) * 225
            box(draw, (x, y, x + 655, y + 190), heading, detail, BERRY if index % 2 == 0 else BLUE)
        draw.text((42, 795), note, font=font(22), fill=MUTED)
        save(image, name)
        mobile = Image.new("RGB", (720, 1510), PAPER)
        mobile_draw = ImageDraw.Draw(mobile)
        mobile_draw.text((28, 24), "Parts checklist" if name.startswith("21") else "Build sequence",
                         font=font(31, True), fill=INK)
        for index, (heading, detail) in enumerate(cards):
            y = 90 + index * 225
            box(mobile_draw, (28, y, 692, y + 195), heading, detail, BERRY if index % 2 == 0 else BLUE)
        mobile_draw.text((28, 1455), "See the guide for wiring and checks.", font=font(24), fill=MUTED)
        (IMAGES / "mobile").mkdir(exist_ok=True)
        mobile.save(IMAGES / "mobile" / name, optimize=True)


def examples():
    """(a rig with a full USB port, the same rig with nothing wrong, its hardware)."""
    wrong = shots.demo_status()
    fine = copy.deepcopy(wrong)
    mixer = next(d for d in fine["devices"] if d.get("card") == "CODEC")
    mixer["out"].update(running=True)
    del mixer["out"]["blocked"]
    for route in fine["routes"]:
        route["waiting"] = None
    for port in fine["usb_ports"]:
        port["fs_demand"] = port["fs_load"]
    fine["active_scene"]["modified"] = False
    return wrong, fine, shots.HARDWARE


def turn_to(interface, status, name):
    """Turns the encoder, one way and then the other, until the cursor is on `name`."""
    for turn in ("cw", "ccw"):
        for _ in range(40):
            if shots.label(interface.render(status, 0.0).view) == name:
                return
            interface.handle(turn, status, 0.0)
    raise ValueError(f"no {name} on this screen")


def reach(status, *places, turns=(), hardware=None, levels=shots.LEVELS):
    """The interface as a user gets there from the live screen: a press opens Home, then each of `places` is turned to
    and pressed. `turns` are the events that follow on the screen reached."""
    interface = ui.UI()
    interface.hardware, interface.levels = hardware or shots.HARDWARE, levels
    if places:
        interface.handle("push", status, 0.0)
    for place in places:
        if place:
            turn_to(interface, status, place)
            interface.handle("push", status, 0.0)
    for event in turns:
        interface.handle(event, status, 0.0)
    return interface


def panel(frame):
    return shots.shot(render, sh1106, frame, 5)


def screen(status, *places, **kwargs):
    return panel(reach(status, *places, **kwargs).render(status, 0.0))


def pair(name, first, second):
    image, draw = sheet("Example screens — rendered by rpi-audio", 450)
    for x, (label, picture) in zip((42, 758), (first, second)):
        draw.text((x, 88), label, font=font(25, True), fill=INK)
        image.paste(picture, (x, 125))
    save(image, name)
    # Keep the OLED lettering readable on narrow screens rather than shrinking two displays side by side.
    mobile = Image.new("RGB", (720, 890), PAPER)
    mobile_draw = ImageDraw.Draw(mobile)
    mobile_draw.text((40, 25), "OLED examples", font=font(28, True), fill=INK)
    for y, (label, picture) in zip((90, 495), (first, second)):
        mobile_draw.text((40, y), label, font=font(25, True), fill=INK)
        mobile.paste(picture, (40, y + 45))
    (IMAGES / "mobile").mkdir(exist_ok=True)
    mobile.save(IMAGES / "mobile" / name, optimize=True)


def screenshots():
    wrong, fine, hardware = examples()
    unplugged = copy.deepcopy(fine)
    unplugged.update(host_capture_rate=0, host_playback_rate=0)
    pair("04-overview.png",
         ("No host connected", screen(unplugged, hardware={**hardware, "usb_state": "not attached"})),
         ("A host is playing", screen(fine)))
    pair("05-connections.png", ("1. Press once: Home", screen(fine, "")),
         ("2. Press on Audio: what goes where", screen(fine, "Audio")))
    pair("06-mappings.png", ("Check → Devices", screen(wrong, "Check", "Devices")),
         ("System → USB host → Channels", screen(fine, "System", "USB host", "Channels")))
    pair("25-host-channels.png", ("Connected to the USB host", screen(fine, "Audio", "Mixer")),
         ("Press again: choose channels", screen(fine, "Audio", "Mixer", "USB host")))
    pair("08-routes.png", ("1. Turn to the output", screen(fine, "Audio", "Mixer", turns=("ccw",))),
         ("2. Press: plugged in", screen(fine, "Audio", "Mixer", turns=("ccw", "push"))))
    pair("09-levels-midi.png", ("Levels: every input and output", screen(fine, "Levels")),
         ("MIDI: a keyboard into a device", screen(fine, "MIDI", "Keystep 37")))
    pair("19-output-levels.png",
         ("Turn: the level changes at once", screen(fine, "Levels", "To pHAT DAC", turns=("ccw",) * 5)),
         ("Press: muted", screen(fine, "Levels", "To pHAT DAC", turns=("ccw",) * 5 + ("push",))))
    pair("10-presets.png", ("Eight pads", screen(fine, "Scenes")),
         ("Press a saved one", screen(fine, "Scenes", "Live")))
    pair("17-host-profiles.png",
         ("Save a new setup", screen(fine, "System", "USB host", "Setups", "Save as new")),
         ("Details: a setup with a scene", screen(fine, "System", "USB host", "Setups", "my-host", "Details")))
    pair("11-settings.png", ("System → Display", screen(fine, "System", "Display")),
         ("System → Network → WiFi", screen(fine, "System", "Network", "WiFi")))
    pair("15-status.png", ("Check → Signals", screen(fine, "Check", "Signals")),
         ("System → Diagnostics → Machine", screen(fine, "System", "Diagnostics", "Machine")))
    partial = copy.deepcopy(fine)
    partial["profile_readiness"] = {"state": "partial", "issues": [{"message": "Missing: Guitar Rig"}]}
    pair("18-profile-readiness.png",
         ("Everything is here", screen(fine, "System", "Diagnostics", "Setup check", turns=("cw",))),
         ("A device is missing", screen(partial, "System", "Diagnostics", "Setup check")))
    pair("20-session-history.png", ("Since start", screen(fine, "System", "Diagnostics", "Since start")),
         ("Event log", screen(fine, "System", "Diagnostics", "Event log")))
    pair("16-status-saver.png",
         *[(label, panel(ui.saver("status", step * ui.SAVER_STEP_S, None, fine, hardware, shots.LEVELS)))
           for step, label in enumerate(("Status saver: the machine", "Status saver: the audio"))])
    muted = copy.deepcopy(wrong)
    next(o for o in muted["outputs"] if o["identity"] == "local-dac")["enabled"] = False
    pair("24-check.png", ("Check: the problems come first", screen(muted, "Check")),
         ("Press one: what to do", screen(muted, "Check", "pHAT DAC is muted")))
    pair("14-outputs.png", ("A network stream", screen(fine, "System", "Network", "Network RTP")),
         ("Its Details page, scrolled", screen(fine, "System", "Network", "Network RTP", "Details",
                                               turns=("cw",) * 3)))
    pair("23-power.png", ("Home → Power", screen(fine, "Power")),
         ("Cancel is highlighted", screen(fine, "Power", "Shut down")))


# --- The build guide ---------------------------------------------------------

# The printed parts: file, name, how many, what to know. The first one is only a test.
PARTS = (
    ("fit_test", "Fit test", "1, first", "The left part of the front panel. Screw the display module to it before you "
                                         "print the rest."),
    ("tub", "Tub", "1", "Floor down. The longest print."),
    ("lid", "Lid", "1", "Top face down. It has the grille over the fan."),
    ("fascia", "Front panel", "1", "Front face down, dark. Its thin rod presses the Pi’s power button."),
    ("audio_plate", "Side plate", "1", "Outer face down, dark. Holes for the jack and the RCA block."),
    ("audio_plate_norca", "Side plate, jack only", "or this one", "For a DAC without the RCA block."),
    ("hatch", "Hatch", "1", "Outer face down. It covers the Pi’s own USB-C."),
    ("hatch_bypass", "Hatch with a notch", "or this one", "For a cable straight into the Pi."),
    ("oled_clamp", "Clamp", "1", "Base down and solid. It presses the display against its window."),
    ("clip", "Clip", "5", "Flat. Two for the Pi, two for the DAC, one for the splitter."),
    ("knob", "Knob", "1", "Back face down. For a 6 mm shaft with a flat."))

# The 40-pin header: the physical pin of each GPIO (BCM number).
HEADER = {2: 3, 3: 5, 4: 7, 14: 8, 15: 10, 17: 11, 18: 12, 27: 13, 22: 15, 23: 16, 24: 18, 10: 19, 9: 21, 25: 22,
          11: 23, 8: 24, 7: 26, 0: 27, 1: 28, 5: 29, 6: 31, 12: 32, 13: 33, 19: 35, 16: 36, 26: 37, 20: 38, 21: 40}
SUPPLY5, SUPPLY3, GROUND, I2C, INPUT, I2S = "#ff7d5c", "#ffc24d", "#b7aeb2", "#7cc8ff", "#d5f5ff", "#7ddc9a"
# (name on the module, GPIO or None, physical pin, what it is, colour of its wire). Ground is pin 9 here, not 6 as in
# docs/DISPLAY.md: in the case, pin 6 goes to the DAC.
PANEL_WIRES = (
    ("VCC", None, 1, "3.3 V supply", SUPPLY3),
    ("SDA", 2, HEADER[2], "Display data", I2C),
    ("SCL", 3, HEADER[3], "Display clock", I2C),
    ("GND", None, 9, "Ground", GROUND),
    ("TRA", inputs.PINS["a"], HEADER[inputs.PINS["a"]], "Encoder A", INPUT),
    ("TRB", inputs.PINS["b"], HEADER[inputs.PINS["b"]], "Encoder B", INPUT),
    ("PUSH", inputs.PINS["push"], HEADER[inputs.PINS["push"]], "Pressing the knob", INPUT),
    ("CONFIRM", inputs.PINS["confirm"], HEADER[inputs.PINS["confirm"]], "Confirm key", INPUT),
    ("BACK", inputs.PINS["back"], HEADER[inputs.PINS["back"]], "Back key", INPUT))
DAC_WIRES = (
    ("5 V", None, 2, "5 V supply", SUPPLY5), ("5 V", None, 4, "5 V supply", SUPPLY5),
    ("GND", None, 6, "Ground", GROUND),
    ("BCLK", 18, HEADER[18], "I²S bit clock", I2S), ("LRCLK", 19, HEADER[19], "I²S left and right clock", I2S),
    ("DATA", 21, HEADER[21], "I²S data", I2S))


def pin_rows(wires, dac=False):
    """The rows of a wiring table."""
    return "\n".join(
        f'<tr><td><i style="--wire:{color}"></i>{pin if dac else name}</td><td><b>{pin}</b></td>'
        f'<td>{what}{f", GPIO&nbsp;{gpio}" if gpio is not None else ""}</td></tr>'
        for name, gpio, pin, what, color in wires)


def wiring():
    """Both headers and the module as one sees them from above, with the front of the case (and pin 1) at the bottom."""
    left, right, pitch, base = 104, 206, 27, 598       # the columns next to the gap between the DAC and the Pi
    dac, panel = {w[2]: w for w in DAC_WIRES}, {w[2]: w for w in PANEL_WIRES}

    def y(pin):
        return base - (pin - 1) // 2 * pitch

    def text(x, at, words, kind="", anchor="middle"):
        return f'<text x="{x}" y="{at}" class="{kind}" text-anchor="{anchor}">{words}</text>'
    out = [f'<rect x="6" y="50" width="{left + 14}" height="{base - 26}" rx="8"/>',
           f'<rect x="{right - 20}" y="50" width="{pitch + 40}" height="{base - 26}" rx="8"/>',
           f'<rect x="318" y="{y(31) - 24}" width="156" height="{base - y(31) + 48}" rx="8"/>',
           text(62, 34, "DAC", "t"), text(right + 14, 34, "Pi 5", "t"), text(396, y(31) - 40, "Display module", "t"),
           text(240, base + 52, "▼ Front of the case")]
    wires, pins = [], []
    for pin, (name, _, _, _, color) in dac.items():
        ends = (left, right) if pin % 2 == 0 else (left - pitch, right + pitch)
        # An odd pin is behind an even one: its wire goes between two rows.
        path = f"H{ends[1]}" if pin % 2 == 0 else (
            f"C{ends[0] + 12} {y(pin) - 15} {left} {y(pin) - 13} {left + 20} {y(pin) - 13}H{right - 20}"
            f"C{right} {y(pin) - 13} {ends[1] - 12} {y(pin) - 15} {ends[1]} {y(pin)}")
        wires.append(f'<path d="M{ends[0]} {y(pin)}{path}" stroke="{color}"/>')
        pins.append(text(58, y(pin) + 5, name, anchor="end"))
    for pin, (name, _, _, _, color) in panel.items():
        wires.append(f'<path d="M{right + pitch} {y(pin)}H338" stroke="{color}"/>')
        pins.append(f'<circle cx="338" cy="{y(pin)}" r="7" fill="{color}"/>'
                    + text(354, y(pin) + 5, name, anchor="start"))
    for columns, used in (((left - pitch, left), dac), ((right + pitch, right), {**dac, **panel})):
        for pin in range(1, 41):
            x = columns[1 - pin % 2]
            if pin in used:
                pins.append(f'<circle cx="{x}" cy="{y(pin)}" r="11" fill="{used[pin][4]}"/>'
                            + text(x, y(pin) + 4.5, pin, "n"))
            else:
                pins.append(f'<circle cx="{x}" cy="{y(pin)}" r="5" class="free"/>')
    says = "; ".join([f"DAC pin {p} to Pi pin {p}, {w[3]}" for p, w in dac.items()]
                     + [f"module {w[0]} to Pi pin {p}, {w[3]}" for p, w in panel.items()])
    return (f'<svg viewBox="0 0 480 664" role="img" aria-label="Wiring. {says}.">' + "".join(out) + '<g class="w">'
            + "".join(wires) + "</g>" + "".join(pins) + "</svg>")


def solid(name):
    """(size in mm, size of the file in KB) of one of the printed parts."""
    path = ENCLOSURE / f"stl/{name}.stl"
    corners = [[float(n) for n in v.split()] for v in re.findall(r"vertex (.+)", path.read_text())]
    return [max(c) - min(c) for c in zip(*corners)], path.stat().st_size / 1024


def file_rows(folder):
    rows = []
    for name, title, count, note in PARTS:
        size, kb = solid(name)
        size = " × ".join(f"{side:.0f}" for side in size)
        weight = f"{kb / 1024:.1f} MB" if kb >= 1024 else f"{kb:.0f} KB"
        again = "" if count[0].isdigit() else ' class="or"'
        rows.append(f'<tr><td><b>{title}</b></td><td{again}>{count}</td><td>{size} mm</td><td>{note}</td>'
                    f'<td><a href="{folder}{name}.stl" download>STL, {weight}</a></td></tr>')
    return "\n".join(rows)


def oled(interface, status):
    """One screen as the attributes of an image that needs no other file."""
    data = io.BytesIO()
    picture = shots.shot(render, sh1106, interface.render(status, 0.0), 8)
    picture.quantize(2).save(data, "PNG", optimize=True)
    return (f'src="data:image/png;base64,{base64.b64encode(data.getvalue()).decode()}" width="{picture.width}" '
            f'height="{picture.height}"')


def fresh():
    """(status, hardware) of a box that was just installed: its default mode, with nothing plugged in."""
    status = examples()[1]
    status.update(engine_mode="host", hub=None, jack_ready=False, host_capture_rate=0, host_playback_rate=0, engine={},
                  devices=[], routes=[], outputs=[], presets=[], active_scene=None, midi_ports=[], midi_routes=[],
                  usb_ports=[], host_profile="", host_profile_selection="")
    return status, {**shots.HARDWARE, "usb_state": "not attached"}


def screens():
    """The display's screens that the front page and the build guide explain."""
    fine, (new, unplugged) = examples()[1], fresh()
    asleep = {"hardware": unplugged, "levels": {}}
    mode = ("System", "Audio mode")
    return {
        "how_host": oled(reach(fine, "System", "USB host", "Connection"), fine),
        "how_channels": oled(reach(fine, "System", "USB host", "Channels"), fine),
        "how_clock": oled(reach(fine), fine),
        "how_scenes": oled(reach(fine, "Scenes"), fine),
        "how_midi": oled(reach(fine, "MIDI", "USB host"), fine),
        "first_live": oled(reach(new, **asleep), new),
        "first_mode": oled(reach(new, *mode, turns=("ccw",), **asleep), new),
        "first_change": oled(reach(new, *mode, "All outputs", turns=("cw",), **asleep), new),
        "first_cable": oled(reach(fine, "Audio", "Mixer", turns=("ccw", "push")), fine)}


def shrink(renders, width=900):
    """The case's pictures in docs/build/img/, from the full-size renders."""
    (BUILD / "img").mkdir(parents=True, exist_ok=True)
    for path in sorted(Path(renders).glob("*.webp")):
        image = Image.open(path)
        if image.width > width:
            image = image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)
        image.save(BUILD / "img" / path.name, quality=82, method=6)


def picture(name, page, site=None, sizes="(max-width:900px) 92vw, 600px"):
    """The attributes of one of the case's pictures: small in this repository, also full-size on the web site."""
    small = Image.open(BUILD / f"img/{name}.webp")
    near, full = ("build/", "") if page == "front" else ("", "../")
    attributes = f'src="{near}img/{name}.webp" width="{small.width}" height="{small.height}"'
    if site and (Path(site) / f"case/{name}.webp").exists():
        large = Image.open(Path(site) / f"case/{name}.webp").width
        attributes += (f' srcset="{near}img/{name}.webp {small.width}w, {full}case/{name}.webp {large}w" '
                       f'sizes="{sizes}"')
    return attributes


# --- The pages ---------------------------------------------------------------

PROJECTS = (("o3chords", "o3Chords"), ("rpi-audio", "rpi-audio"), ("zero-synth", "zero-synth"))
ADDRESS = {"front": "", "guide": "manual/", "build": "build/"}
# The knob, for the browser's tab.
ICON = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'>"
        "<rect width='32' height='32' rx='7' fill='#b3123f'/>"
        "<circle cx='16' cy='16' r='10' fill='#f7edf0'/><path d='M16 8v6' stroke='#b3123f' stroke-width='3'/></svg>")


def web(name):
    """What a page has only on the web site: (tags for its head, the strip that joins the site's projects)."""
    looks, up = (LOOKS / f"{name}.html").read_text(), "../" * (1 if name == "front" else 2)
    title = re.search("<title>(.+?)</title>", looks)[1]
    says = re.search('<meta name="description" content="(.+?)">', looks)[1]
    tags = {"og:type": "website", "og:site_name": "o3chords.com", "og:title": title, "og:description": says,
            "og:url": SITE + ADDRESS[name], "og:image": SITE + "media/overview.jpg", "og:image:width": "1920",
            "og:image:height": "1080", "og:image:alt": "The rpi-audio front panel, with its display and knob"}
    head = "".join(f'<meta property="{key}" content="{value}">\n' for key, value in tags.items())
    here = {"rpi-audio": ' aria-current="true"'}
    links = "\n".join(f'<li><a href="{up}{folder}/"{here.get(folder, "")}>{label}</a></li>'
                      for folder, label in PROJECTS)
    return (f'<link rel="canonical" href="{SITE}{ADDRESS[name]}">\n{head}<meta name="twitter:card" '
            f'content="summary_large_image">\n<link rel="stylesheet" href="{up}family.css">\n',
            f'\n<nav class="family" style="--mark:#f0446f" aria-label="Projects"><ul><li><a href="{up}"><i></i>'
            f'<b>o3chords.com</b></a></li>\n{links}</ul></nav>')


def page(name, site=None, **parts):
    """A page of tools/manual/ with its styles, its script and its parts in place. `site` is the folder of its copy for
    the web, None for the one in this repository, which needs nothing from anywhere else."""
    faces = ""
    for weight, file in ((400, "TitilliumWeb-Regular.ttf"), (600, "TitilliumWeb-SemiBold.ttf")):
        source = (f'{"" if name == "front" else "../"}fonts/{file}' if site else
                  f"data:font/ttf;base64,{base64.b64encode((LETTERING / file).read_bytes()).decode()}")
        faces += (f'@font-face {{ font-family:"Titillium Web"; font-weight:{weight}; font-display:swap; '
                  f'src:url({source}); }}\n')
    head, family = web(name) if site else ("", "")
    head = f'<link rel="icon" href="data:image/svg+xml,{ICON.replace("#", "%23")}">\n' + head
    parts = {"style": faces + (LOOKS / "style.css").read_text() + (LOOKS / f"{name}.css").read_text(),
             "script": (LOOKS / f"{name}.js").read_text(), "repo": REPO, "head": head, "family": family, **parts}
    # Only the template's own marks are filled in, once: a part may hold anything.
    return re.sub(r"\{\{(\w+)\}\}", lambda mark: parts[mark[1]], (LOOKS / f"{name}.html").read_text())


def front(bitmaps, moments, site=None):
    film = (LOOKS / "film.html").read_text().strip() if site else ""
    return page("front", site, bitmaps=bitmaps, moments=moments, film=film,
                film_link="#film" if site else SITE + "#film", hero=picture("hero", "front", site), **screens())


def guide(site=None):
    source = (DOCS / "MANUAL.md").read_text()
    body = markdown.markdown(source, extensions=["tables", "fenced_code", "toc", "sane_lists"])
    # The page has its own title and list of chapters, and its reader needs no link to it.
    body = body[body.index("<p>Edition:"):]
    body = re.sub(r"<p>This guide is also <a .*?</p>", "", body, flags=re.S)
    body = re.sub(r'<h2 id="contents">.*?(?=<h2)', "", body, flags=re.S)
    body = body.replace('src="manual/img/', 'src="img/')
    for image in sorted((IMAGES / "mobile").glob("*.png")):
        pattern = rf'<img\b[^>]*src="img/{re.escape(image.name)}"[^>]*>'
        replacement = (f'<picture><source media="(max-width:640px)" srcset="img/mobile/{image.name}">'
                       r'\g<0></picture>')
        body = re.sub(pattern, replacement, body)

    def link(match):
        """The other pages of the site are next to this one; the other documents are read on GitHub."""
        target = match[1]
        if target.startswith(SITE):
            folder, mark, anchor = target.removeprefix(SITE).partition("#")
            return f'href="../{folder}index.html{mark}{anchor}"'
        if re.match(r"(?:https?:|mailto:|#)", target):
            return match[0]
        return f'href="{REPO}/blob/main/{html.escape(posixpath.normpath("docs/" + target), quote=True)}"'

    body = re.sub(r'href="([^"]+)"', link, body)

    def inline_image(match):
        attribute, relative = match.groups()
        data = base64.b64encode((OUT / relative).read_bytes()).decode("ascii")
        return f'{attribute}="data:image/png;base64,{data}"'

    def web_image(match):
        width, height = Image.open(OUT / match[2]).size
        return f'{match[0]} width="{width}" height="{height}" loading="lazy"' if match[1] == "src" else match[0]

    body = re.sub(r'(src|srcset)="(img/[^"]+)"', web_image if site else inline_image, body)
    chapters = "\n".join(f'<a href="#{anchor}">{title}</a>'
                         for anchor, title in re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body))
    return page("guide", site, body=body, chapters=chapters)


def build(site=None):
    names = ["exploded", "print-parts", "rear", "side-audio", *(f"step-{n}" for n in range(1, 9))]
    cad = "../cad/" if site else "../../hardware/enclosure/"
    pack = "../cad/rpi-audio-case.zip" if site else SITE + "cad/rpi-audio-case.zip"
    downloads = (f'<a href="{pack}" download>Download everything (zip)</a>'
                 f'<a href="{REPO}/tree/main/hardware/enclosure">See the files on GitHub</a>')
    return page(
        "build", site, files=file_rows(cad if site else cad + "stl/"), wiring=wiring(),
        panel_pins=pin_rows(PANEL_WIRES), dac_pins=pin_rows(DAC_WIRES, dac=True), downloads=downloads,
        enclosure=f"{REPO}/blob/main/hardware/enclosure/README.md",
        scad=cad + ("" if site else "src/") + "rpi-audio-enclosure.scad", **screens(),
        **{name.replace("-", "_"): picture(name, "build", site) for name in names})


def pack_case(path):
    """Everything needed to print and change the case, in one file that is the same every time."""
    def link(match):
        return f"]({REPO}/blob/main/{match[1]})"
    notes = (ENCLOSURE / "README.md").read_text().replace("../../docs/build/img/exploded.webp", "exploded.webp")
    files = {"README.md": re.sub(r"\]\(\.\./\.\./([^)]+)\)", link, notes).encode(),
             "LICENSE": (ROOT / "LICENSE").read_bytes(), "exploded.webp": (BUILD / "img/exploded.webp").read_bytes()}
    for source in sorted([*(ENCLOSURE / "src").glob("*.scad"), *(ENCLOSURE / "stl").glob("*.stl")]):
        files[str(source.relative_to(ENCLOSURE))] = source.read_bytes()
    with zipfile.ZipFile(path, "w") as pack:
        for name, data in files.items():
            entry = zipfile.ZipInfo(f"rpi-audio-case/{name}", (2026, 1, 1, 0, 0, 0))
            entry.external_attr = 0o644 << 16
            pack.writestr(entry, data, zipfile.ZIP_DEFLATED, 9)


def export(site, bitmaps, moments):
    """The pages for the web, with the files they need. What the folder had stays: the film and the full-size renders
    are made elsewhere."""
    site = Path(site)
    for folder in ("manual/img", "build/img", "fonts", "cad"):
        (site / folder).mkdir(parents=True, exist_ok=True)
    shutil.copytree(IMAGES, site / "manual/img", dirs_exist_ok=True, ignore=lambda *_: ["display-tour.png"])
    shutil.copytree(BUILD / "img", site / "build/img", dirs_exist_ok=True)
    for source in (*(ENCLOSURE / "src").glob("*.scad"), *(ENCLOSURE / "stl").glob("*.stl")):
        shutil.copyfile(source, site / "cad" / source.name)
    for name in ("TitilliumWeb-Regular.ttf", "TitilliumWeb-SemiBold.ttf", "OFL.txt"):
        shutil.copyfile(LETTERING / name, site / "fonts" / name)
    pack_case(site / "cad/rpi-audio-case.zip")
    (site / "index.html").write_text(front(bitmaps, moments, site))
    (site / "manual/index.html").write_text(guide(site))
    (site / "build/index.html").write_text(build(site))


def main():
    parser = argparse.ArgumentParser(description="Builds the project's web pages (docs/).")
    parser.add_argument("--site", metavar="DIR", help="also write the pages for " + SITE)
    parser.add_argument("--renders", metavar="DIR", help="first make docs/build/img/ from the full-size renders in DIR")
    options = parser.parse_args()
    IMAGES.mkdir(parents=True, exist_ok=True)
    if options.renders:
        shrink(options.renders)
    diagrams()
    build_diagrams()
    screenshots()
    demo = tool("ui-demo")
    packed = demo.packed(*demo.build())
    (DOCS / "index.html").write_text(front(*packed))
    (OUT / "index.html").write_text(guide())
    (BUILD / "index.html").write_text(build())
    print(f"Built docs/index.html, docs/manual/index.html, docs/build/index.html and {len(list(IMAGES.glob('*.png')))} "
          "figures")
    if options.site:
        export(options.site, *packed)
        print(f"Built the pages for {SITE} in {options.site}")


if __name__ == "__main__":
    main()
