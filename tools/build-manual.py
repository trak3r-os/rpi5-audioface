#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Builds the project's two pages, each a single file that works offline: docs/index.html, the front page with a working
display, and docs/manual/index.html, the illustrated guide made from docs/MANUAL.md. Their looks are in tools/manual/.
Needs Pillow and Markdown; no Pi or network access."""

import base64
import copy
import html
import importlib.util
import math
import posixpath
import re
import sys
from pathlib import Path

import markdown
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
OUT = DOCS / "manual"
IMAGES = OUT / "img"
LOOKS = ROOT / "tools/manual"
LETTERING = ROOT / "tools/hosts/akai-force-panel/fonts"
REPO = "https://github.com/trak3r-os/rpi5-audioface"
sys.path.insert(0, str(ROOT / "bridge/rpi-audio-ui"))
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
    signals = [(1, "3.3 V supply"), (6, "Ground"), (3, "OLED SDA / GPIO 2"), (5, "OLED SCL / GPIO 3"),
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
    draw.text((44, 755), "SH1106 128x64, I2C 0x3C. pHAT I2S uses GPIO 18, 19 and 21 separately.",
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
        ("5. Physical assembly", "GPIO leads / header access\nSpacers, fasteners, knob\n"
         "Enclosure and cooling as needed"),
        ("6. External equipment", "USB audio / MIDI gear + cables\nEthernet cable if wanted\n"
         "Powered USB hub only if needed"),
    ]
    steps = [
        ("1. Prepare the card", "Write 64-bit Raspberry Pi OS\nSet your own login and network\n"
         "Enable SSH for remote setup"),
        ("2. Mount the DAC", "Disconnect all power and USB\nAlign the 40-pin header\nFit spacers; leave GPIO access"),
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


def reach(status, *places, turns=(), hardware=None):
    """The interface as a user gets there from the live screen: a press opens Home, then each of `places` is turned to
    and pressed. `turns` are the events that follow on the screen reached."""
    interface = ui.UI()
    interface.hardware, interface.levels = hardware or shots.HARDWARE, shots.LEVELS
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


def page(name, **parts):
    """A page of tools/manual/ with its styles, its script and its parts in place."""
    faces = "".join(
        f'@font-face {{ font-family:"Titillium Web"; font-weight:{weight}; font-display:swap; '
        f'src:url(data:font/ttf;base64,{base64.b64encode((LETTERING / file).read_bytes()).decode()}); }}\n'
        for weight, file in ((400, "TitilliumWeb-Regular.ttf"), (600, "TitilliumWeb-SemiBold.ttf")))
    parts = {"style": faces + (LOOKS / "style.css").read_text() + (LOOKS / f"{name}.css").read_text(),
             "script": (LOOKS / f"{name}.js").read_text(), "repo": REPO, **parts}
    # Only the template's own marks are filled in, once: a part may hold anything.
    return re.sub(r"\{\{(\w+)\}\}", lambda mark: parts[mark[1]], (LOOKS / f"{name}.html").read_text())


def build_front():
    demo = tool("ui-demo")
    bitmaps, moments = demo.packed(*demo.build())
    (DOCS / "index.html").write_text(page("front", bitmaps=bitmaps, moments=moments))


def build_guide():
    source = (DOCS / "MANUAL.md").read_text()
    body = markdown.markdown(source, extensions=["tables", "fenced_code", "toc", "sane_lists"])
    # The page has its own title and list of chapters, and its reader needs no link to it.
    body = body[body.index("<p>Edition:"):]
    body = re.sub(r'<p><a href="manual/index.html">.*?</p>', "", body, flags=re.S)
    body = re.sub(r'<h2 id="contents">.*?(?=<h2)', "", body, flags=re.S)
    body = body.replace('src="manual/img/', 'src="img/')
    for image in sorted((IMAGES / "mobile").glob("*.png")):
        pattern = rf'<img\b[^>]*src="img/{re.escape(image.name)}"[^>]*>'
        replacement = (f'<picture><source media="(max-width:640px)" srcset="img/mobile/{image.name}">'
                       r'\g<0></picture>')
        body = re.sub(pattern, replacement, body)

    def link(match):
        """The other documents are read on GitHub: this file may be on its own."""
        target = match[1]
        if re.match(r"(?:https?:|mailto:|#)", target):
            return match[0]
        return f'href="{REPO}/blob/main/{html.escape(posixpath.normpath("docs/" + target), quote=True)}"'

    body = re.sub(r'href="([^"]+)"', link, body)

    def inline_image(match):
        attribute, relative = match.groups()
        data = base64.b64encode((OUT / relative).read_bytes()).decode("ascii")
        return f'{attribute}="data:image/png;base64,{data}"'

    body = re.sub(r'(src|srcset)="(img/[^"]+)"', inline_image, body)
    chapters = "\n".join(f'<a href="#{anchor}">{title}</a>'
                         for anchor, title in re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body))
    (OUT / "index.html").write_text(page("guide", body=body, chapters=chapters))


def main():
    IMAGES.mkdir(parents=True, exist_ok=True)
    diagrams()
    build_diagrams()
    screenshots()
    build_guide()
    build_front()
    print(f"Built docs/index.html, docs/manual/index.html and {len(list(IMAGES.glob('*.png')))} figures")


if __name__ == "__main__":
    main()
