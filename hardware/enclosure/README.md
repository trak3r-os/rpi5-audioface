# rpi-audio enclosure

A compact 3D-printed case for the rpi-audio hub: **133 × 118 × 51.8 mm (0.81 L)**. Every part fits a 180 × 180 mm bed. It holds:

- a Raspberry Pi 5 with the official Active Cooler;
- a Pimoroni pHAT DAC, with or without its dual RCA block;
- the panel module: OLED, encoder and two keys on one board;
- a USB-C power/data splitter (three USB-C ports and a 5 V DC barrel jack).

![The case, taken apart (render)](../../docs/build/img/exploded.webp)

> **No part has been printed or test-fitted yet.** The files were checked on screen only, against drawings of the boards, and several dimensions come from photos. [Measure your own parts](#measure-before-printing) and print `fit_test.stl` before anything else. If you print it, please [open an issue](https://github.com/trak3r-os/rpi5-audioface/issues) and say what fitted and what did not.

The [build guide](https://o3chords.com/rpi-audio/build/) goes through the parts list, printing, assembly, wiring and first start, with a picture of each step (`docs/build/index.html` in this repository). This page is the reference for the files.

## Files

| File | Qty | On the bed (as exported) | Notes |
|---|---|---|---|
| `stl/tub.stl` | 1 | floor down | The M3 screws go straight into 2.6 mm holes in the plastic. The rear-right lid column hangs from a 45° cone, so no supports are needed. |
| `stl/lid.stl` | 1 | top face down | Hex grille over the fan, exhaust slots, engraved name. |
| `stl/fascia.stl` | 1 | front face down | The front panel. Print it in a dark colour. The power-button rod and the four module posts stand up from it. |
| `stl/fit_test.stl` | (test) | front face down | The left part of the front panel, with the OLED window, encoder hole, keys and posts. Print it first to check the module. |
| `stl/audio_plate.stl` | 1 | outer face down | Print it dark. Jack, RCA and lug-screw holes; engraved labels. |
| `stl/audio_plate_norca.stl` | (alt) | outer face down | For a DAC with only the 3.5 mm jack. |
| `stl/hatch.stl` | 1 | outer face down | Covers the Pi's USB-C. |
| `stl/hatch_bypass.stl` | (alt) | outer face down | The same hatch with a 6.5 mm notch for a cable plugged straight into the Pi. |
| `stl/clip.stl` | 5 | flat | 2 for the Pi, 2 for the DAC, 1 for the splitter. |
| `stl/knob.stl` | 1 | back face down | Ø13 mm, for a 6 mm D shaft. |
| `stl/oled_clamp.stl` | 1 | base plate down | Presses the panel module against the front panel from behind. |
| `src/rpi-audio-enclosure.scad` | | | Parametric source (OpenSCAD 2021 or later). |
| `src/oled_apertures.scad` | | | The panel's cut-outs, included by the source. |

**Print settings:** PLA or PETG, 0.4 mm nozzle, 0.2 mm layers, 3 walls, 15–20 % infill, no supports. The slicer may still warn about unsupported overhangs. In the tub those are the tops of the rear and side openings; all of them are short bridges, the longest about 23 mm (the top of the hatch opening). With a 0.8 mm nozzle and 0.4 mm layers the case can still be printed, but the engraved labels and the 2.6 mm screw holes come out rougher.

**The clamp is different: print it solid** (4 walls, 100 % infill). Its ramps and its sprung tongue carry the load. PETG is better than PLA here. Its thinnest walls are 1.6 mm, so a 0.8 mm nozzle works, with 0.3–0.4 mm layers, slow outer walls and a brim if you like.

All the parts together (five clips, one hatch, one audio plate) are 160 cm³ of plastic if printed solid.

## Hardware

| Item | Qty | Use |
|---|---|---|
| M3 × 8 countersunk (ISO 10642 / DIN 7991) | 6 | 4 lid, 2 hatch |
| M3 × 8 button or cap head (ISO 7380 / 912) | 7 | 5 clips, 2 clamp |
| Self-tapping screws, M2.5–M3 × 5–6 mm (for PCBs, e.g. PT/K25) | 4 | panel module → front-panel posts; Ø2.8 mm pilot, 1.6 mm PCB, 2.5 mm post |
| M3 countersunk, 8–10 mm | 1 | audio plate into the RCA lug; check the lug's thread and depth first. Not needed without the RCA block |
| Stick-on rubber feet (optional) | 4 | on the flat floor; `foot_recess = true` adds 0.8 mm recesses for Ø9 mm feet |
| Dupont jumpers, male–female, 5 cm (10 cm fits) | 6 | Pi GPIO → DAC header |
| Dupont jumpers, female–female, 10 cm | 9 | panel module header → Pi GPIO (if the module has male pins) |
| USB-C to USB-C cable, **straight plugs**, heads ≤ 30 mm long and ≤ 12 × 7.5 mm across | 1 | the link cable, from the splitter's Pi port to the Pi's USB-C |

Every machine screw is M3. Any M3 screws you have will do: the lengths and heads above are what the holes were drawn for. The lid and hatch holes are countersunk, so countersunk heads sit flush there. The screws thread straight into the plastic, with no inserts; `use_inserts = true` makes 4.0 mm holes for heat-set inserts instead.

**Wire lengths.** The modelled paths between the Dupont housings are 24–27 mm for the DAC jumpers. 5 cm jumpers are neat; fold the slack of 10 cm ones over the Pi's GPIO strip, where there is about 23 mm of height. The panel wires have not been measured with the header where it is drawn now; the slack of 10 cm jumpers goes in the strip behind the module.

**The link cable's route** is about 11 cm overall: 5 cm of cable between two 30 mm heads. A 15 cm cable leaves about 4 cm to tuck into the right channel. A 10 cm one needs a tighter bend, about 7 mm. Neither has been fitted.

## Layout and wiring

| Zone | Contents |
|---|---|
| Left, X 4–35 | pHAT DAC, component side down, screwed to the audio plate. Its header faces up, level with the top of the Pi's GPIO plugs. |
| Centre, X 38–94 | Pi 5, ports to the rear. The microSD is under its front edge. |
| Right channel, X 94–131 | Splitter against the rear wall. The link cable makes its U-turn here, and the hatch opens onto the Pi's USB-C. |
| Front, Y 0–34 | Front panel with the panel module screwed to its back and the clamp behind it. The panel's wires leave the header at the module's top left and drop onto the Pi's GPIO. |

**DAC jumpers (Pi pin n → DAC pin n):**

| Pins | Use |
|---|---|
| 2, 4 | 5 V |
| 6 | GND |
| 12, 35, 40 | I²S: BCLK, LRCLK, DATA (GPIO 18, 19, 21) |

pinout.xyz lists only these pins for the pHAT DAC. If your board also needs 3.3 V, add pin 17.

**Panel wires (module header → Pi pin):**

| Module | Pi pin |
|---|---|
| VCC | 1 (3.3 V, not 5 V) |
| GND | 9 |
| SDA, SCL | 3, 5 |
| encoder A (TRA), B (TRB), PUSH | 11, 13, 15 |
| CONFIRM, BACK | 29, 31 |

These are the pins of [`docs/DISPLAY.md`](../../docs/DISPLAY.md), except for GND: without the case that page uses pin 6. Here pin 6 goes to the DAC, so the panel takes pin 9, which is also a ground.

**Airflow:** the Active Cooler draws air through the hex grille above its fan. The air leaves through the slots at the front right of the lid, the vents in the front panel and the vents in the right wall.

## Assembly

1. **Feet (optional).** Stick rubber feet near the corners of the floor.
2. **Splitter.** Drop it into its pocket at the rear right, with the receptacles against the PWR and HOST openings. Fit one clip.
3. **Pi.**
   1. Fit the Active Cooler and the microSD first.
   2. Rest the Pi on the rear standoffs with its front raised a little. Slide it back so the USB and Ethernet ports enter the rear windows.
   3. Lower the front and fit two clips.
4. **Link cable.** Plug one end into the splitter's Pi port, lay the U-turn in the right channel and plug the other end into the Pi. The hatch opening gives you a straight reach to the Pi's USB-C.
5. **DAC and audio plate.**
   1. Push the jack and the RCAs through the plate's holes, and screw the plate to the RCA lug.
   2. Lower the plate and DAC together. The plate slides down the grooves in the left wall, and the DAC's header edge comes to rest on its posts.
   3. Fit two clips.
6. **DAC jumpers.** Connect Pi pin n to DAC pin n for pins 2, 4, 6, 12, 35 and 40. Pin 1 is at the front on both boards.
7. **Panel module onto the front panel** (on the bench).
   1. Lay the front panel face down on two books or blocks: the encoder's shaft sticks out through the front, by about 15 mm (estimated). Set the module on the four posts, OLED into the window and encoder through its square hole.
   2. Drive the four self-tapping screws through the PCB holes into the posts. Snug them evenly, crosswise; don't strip the plastic.
   3. Leave the Duponts off for now: the clamp's left screw sits under their run.
8. **Front panel into the case.** Slide the front panel and module down into the side slots together. The power-button rod drops into its fork on the floor.
9. **Clamp.**
   1. Hold the clamp pulled back about 1 mm and lower it onto the two floor bosses behind the module. The open-bottomed cups slide down over the module's corner screw heads.
   2. Push it forward by hand until its four pads touch the back of the PCB.
   3. Fit the 2 × M3 × 8 screws **without washers** through the bores on top, through the slots into the bosses, and tighten them firmly. Each head rides down the 45° ramp in front of it and drives the clamp forward, so the pads press the PCB onto the posts and the nub on the middle tongue bends 0.8 mm behind the right half of the OLED glass. The ramps take up about 1 mm of gap, so push it forward first.
10. **Panel Duponts.** Plug the 9 Duponts onto the module's header (top left, seen from the front). Lead them back and down onto the Pi's odd GPIO row (pin 1 at the front).
11. **Lid.** Fit it with 4 countersunk screws. Its front lip covers the top edge of the front panel, and its groove locks the audio plate.
12. **Hatch and knob.** Screw on the hatch (2 countersunk screws) and push the knob onto the encoder.

**To get at the microSD later:**

1. Take off the lid.
2. Unplug the panel Duponts from the module, then take out the 2 clamp screws and lift the clamp out. Its base plate covers the card's path.
3. Lift the front panel and module out of the side slots together.
4. The card slides out forward, between the two clamp bosses.

## Bypassing the splitter

1. Unplug PWR and HOST at the rear.
2. Remove the hatch (2 screws) and unplug the link cable from the Pi. Leave the cable parked in the channel.
3. Plug your own USB-C cable straight into the Pi through the opening.
4. Fit `hatch_bypass.stl`. Its notch closes around the cable.

A direct cable carries both the Pi's power and the USB data. From a power supply, the Pi gets power but no host link. From a host port, that port must be able to power a Pi 5.

## Power

The splitter feeds the Pi through its USB-C without USB-PD, so the Pi 5 treats it as a 3 A supply. The USB-A ports are then limited to 600 mA in total. Bus-powered devices that need more need their own supply or a powered hub. Don't set `usb_max_current_enable=1` unless the supply really delivers 5 A.

## Measure before printing

These dimensions come from photos, drawings and datasheets, not from your boards. Each is a named parameter near the top of the source:

| Parameter | What it is | Status |
|---|---|---|
| `spl_w`, `spl_d`, `spl_data`, `spl_pwr`, `spl_out` | splitter size (27 × 20 mm) and port positions | estimated |
| `hdr_c`, `hdr_vertical` | the module's 9-pin header: centre (X along the module, Z height) and whether the pins form a column or a row | estimated: a row along the top edge, left of centre seen from the front |
| `spl_dc_body`, `spl_dc_x`, `spl_dc_face`, `spl_dc_open` | splitter barrel jack: size, position, which edge it faces, and whether the rear wall gets a hole for it. `spl_dc_face = "rear"` with `spl_dc_open = true` has not been checked | estimated |
| `spl_clip` | splitter clip position and angle; it depends on where the jack really is | 0.4 mm gap each side |
| `jack` | LINE OUT axis, 14.7 mm from the DAC's pin-1 edge | estimated |
| `rca_c`, `rca_face` | RCA block centre along the board, and its front face | estimated from photos |
| `rca_axis`, `rca_hole`, `rca_lug`, `rca_barrel`, `rca_flange` | RCA block profile | from the Kobiconn drawing |
| `rca_lugwd` | lug depth and width; the width is a guess | partly estimated |
| `dac_rca` | whether the RCA block is fitted | set `false` or print `audio_plate_norca.stl` |
| `usbc_head`, `usbc_body`, `cable_d`, `cable_r` | link cable plug length and size, cable thickness, bend radius | estimated: 30 mm heads, 10 mm bend |
| `mod_pcb`, `mod_holes`, `mod_post_d`, `mod_pilot` | panel module PCB outline (66 × 36 mm), its mounting holes (59.2 × 29.2 mm apart) and the posts | from the module's original case |
| `mod_gap` | PCB-to-panel gap (post length); sets how hard the glass presses on the window frame | from the original case; if the glass is loose in `fit_test`, lower it by 0.2 |
| `enc_h` | encoder body height above the PCB; sets the knob position | estimated: 6.5 mm |
| `tact_h`, `key_peg` | key switch height and how far the key pegs stand proud of the panel | estimated: the switches reach the panel's back face |
| glass size in `ref_module` | OLED glass outline (module X 25.2–60.6, Z 11.5–32.2) | estimated; only used in the checks |
| `pi_btn` | Pi 5 power-button height | estimated; the rod can be trimmed or lengthened |
| `fan_c` | Active Cooler fan centre | from the official drawing |

To export a part after a change, run these in this folder:

```sh
openscad -o stl/tub.stl               -D 'part="tub"'         -D 'pose="print"' src/rpi-audio-enclosure.scad
openscad -o stl/audio_plate_norca.stl -D 'part="audio_plate"' -D 'pose="print"' -D dac_rca=false src/rpi-audio-enclosure.scad
openscad -o stl/hatch_bypass.stl      -D 'part="hatch"'       -D 'pose="print"' -D bypass=true src/rpi-audio-enclosure.scad
openscad -o assembly.png              -D 'part="assembly"' src/rpi-audio-enclosure.scad
```

- `part=` takes `tub`, `lid`, `fascia`, `fit_test`, `oled_clamp`, `clip`, `knob`, `audio_plate` or `hatch`.
- With the default `pose="assembly"`, `assembly`, `clips` and the `ref_*` reference volumes (boards, plugs, cables) are also available.
- The engraved labels need the font Ubuntu Bold; without it OpenSCAD uses another one.
- The Snap build of OpenSCAD cannot write to `/tmp`.

## Checks done on these files

- **The STLs match the source.** All eleven were exported again from `src/` with OpenSCAD 2021.01 on 27 December 2026: the same triangles, one by one. Each is a closed, manifold solid that sits on z = 0.
- **Interference, with OpenSCAD intersections in the assembled position:**
  - The panel module only touches the front panel: the glass on the window frame and the PCB on the posts. It is clear of the tub, the lid, the Pi, the cooler, the DAC, the audio plate, the clips and the DAC jumper housings.
  - The front panel is clear of the tub, the lid and the clips. The knob is clear of the front panel, the module, the tub and the lid.
  - The clamp rests on its two bosses and is clear of every other printed part and board, the panel's Dupont plugs and their wires, the jumper housings and the link cable. It overlaps only the module's PCB, by the 0.8 mm that its nub is meant to press.
  - The Dupont plugs on the header are clear of the lid, the front panel, the cooler, the Pi, the audio plate and the clips. The module and its plugs, lifted up to 50 mm, never hit the tub, so the panel can be lifted straight out.
  - The clips, in place and lifted 0.02 mm, touch no printed part or board.
- **Small contacts, all with estimated wire paths and not with plastic parts:** the bend of the panel wires grazes the front-left lid column by 0.16 mm and passes about where the Pi's front-left clip is; their run to the GPIO passes over the DAC jumper housings. The wires are loose, so route them around.
- **All 128 pairs** of printed parts and reference volumes (boards, ports, plugs, cables, the card's exit path) came out clear in a 0.25 mm voxel check of an earlier revision. It was not repeated after the panel mount, the clips and the clamp changed; the checks above cover those parts.

The reference volumes use the estimated dimensions above, so every check is only as good as those numbers.

## Sources

- Raspberry Pi 5 mechanical drawing, pip-assets.raspberrypi.com.
- Raspberry Pi Active Cooler drawing, RP-008187-DS.
- [Kobiconn 161-4218-E dual phono jack datasheet](https://www.electrokit.com/upload/product/41015/41015551/41015551.pdf): RCA block profile and lug.
- [Pimoroni dual phono connector for pHAT DAC](https://shop.pimoroni.com/products/dual-phono-connector-for-phat-dac) and [Little Bird listing](https://littlebirdelectronics.com.au/products/dual-phono-connector-for-phat-dac).
- [pinout.xyz: pHAT DAC](https://pinout.xyz/pinout/phat_dac): pins used by the DAC.
- 8086 Consultancy USB-C power/data splitter: [Lectronz](https://www.lectronz.com/products/usb-c_pwr-splitter), [Tiendatec 8086-0017](https://www.tiendatec.es/raspberry-pi/raspberry-pi-alimentacion/1765-splitter-usb-c-datos-alimentacion-5065012371161.html).
- [A module like the panel's, at Bits & Parts](https://www.bitsandparts.nl/en/display-oled-128x160-1.3-inch-i2c-white-with-ec11-rotary-encoder-p1931809), listed as 65.2 × 35.1 mm. It is not confirmed to be the same board.
- The panel module's own original case (`oled_ec11_encoder_case`, STEP and STL): PCB outline, mounting holes, post size and length, and the OLED window. That case is not included here.

## License

GPL-3.0-or-later, the same as rpi-audio.
