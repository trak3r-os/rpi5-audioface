// rpi-audio enclosure: Raspberry Pi 5 + Active Cooler, Pimoroni pHAT DAC with its
// dual RCA block, OLED/encoder panel module and a USB-C power/data splitter.
// Copyright (C) 2026 the rpi-audio authors. SPDX-License-Identifier: GPL-3.0-or-later
//
// Axes: X right, Y back, Z up. Origin: outer front-left-bottom corner of the tub.
// Every part is modelled where it sits in the assembly; pose="print" lays it on the bed.
//   openscad -o tub.stl -D 'part="tub"' -D 'pose="print"' rpi-audio-enclosure.scad
// The README.md of hardware/enclosure/ says how to print and assemble it and what to measure first.
//
// Values marked [est] come from photos or drawings, not from your boards: measure them.

include <oled_apertures.scad>

part = "assembly";   // tub | lid | fascia | fit_test | oled_clamp | clip | knob | audio_plate | hatch | ref_* | assembly
pose = "assembly";   // assembly | print
dac_rca = true;      // the pHAT DAC has its dual RCA block fitted (changes the audio plate)
use_inserts = false; // false: M3 screws threaded straight into the plastic (hole 2.6); true: M3 heat-set inserts (hole 4.0)
foot_recess = false;  // true: 0.8 mm recesses under the floor for 9.5 mm stick-on feet (slicers flag their ceilings as unsupported)
bypass = false;      // hatch with a cable notch, to power the Pi straight through its USB-C
font = "Ubuntu:style=Bold";

$fn = 40;
e = 0.01;

// ---------------------------------------------------------------- shell
W = 133; D = 118; R = 4;
wall = 2.4; FT = 2.4; lid_t = 2.4;
H_in = 47;               // floor top to lid underside
RIM = FT + H_in;         // 49.4
H = RIM + lid_t;         // 51.8
frame = 4.4;             // visible frame around the recessed front panel
gy0 = 1.4; gy1 = 4.0;    // groove that holds the front panel (Y)
fas_y0 = 1.5; fas_t = 2.4; fas_y1 = fas_y0 + fas_t;

// ---------------------------------------------------------------- fasteners
ins_d = use_inserts ? 4.0 : 2.6;
m3 = 3.4;
boss_d = 8;
function ins_depth(top) = min(use_inserts ? 6 : 8, top - 0.8);

// ---------------------------------------------------------------- Raspberry Pi 5
// Rotated +90 deg: USB/Ethernet face the back, GPIO runs along the left edge
// with pin 1 at the front. Pi drawing coords (x 0..85, y 0..56) -> world.
pi_x0 = 37.6; pi_y0 = 30;
PI_B = FT + 5; PI_T = PI_B + 1.6;
function piw(p) = [pi_x0 + 56 - p[1], pi_y0 + p[0]];
pi_holes = [[3.5,3.5],[61.5,3.5],[3.5,52.5],[61.5,52.5]];
pi_ports = [[47, 14, 16], [29.1, 14, 16], [10.2, 16.2, 13.6]];  // y centre, width, height
pi_btn = [pi_x0 + 56 - 18.4, pi_y0 - 0.45, PI_T + 1.2];           // power button face [est z]
pi_usbc = [pi_x0 + 56.5, pi_y0 + 11.2, PI_T + 1.6];               // USB-C face X, axis Y, Z
fan_c = [pi_x0 + 56 - 35.5, pi_y0 + 53];                          // Active Cooler fan

// ---------------------------------------------------------------- pHAT DAC
// Component side DOWN, female header UP, beside the GPIO: DAC pin n sits next to
// Pi pin n. u = along the header from the pin-1 short edge, v = from the header long edge.
// The dual RCA block (Kobiconn 161-4218-E) hangs below the board; the lug at its far end
// takes a screw through the audio side plate. Heights are from the PCB face (datasheet).
rca_axis = 8.0; rca_hole = 17.0; rca_lug = 20.5; rca_top = 14.5; rca_pitch = 14.0;
rca_barrel = 8.3; rca_flange = 10.2; rca_fl_t = 1.5; rca_reach = 6.5;
rca_body = [10.3, 26.9];       // depth behind the flange face (X), width (Y)
rca_lugwd = [7.5, 8];          // lug depth (X), width (Y) [est]
dac_x0 = 4.6; dac_x1 = dac_x0 + 30; dac_y0 = 30; dac_y1 = dac_y0 + 65;
dac_zc = 0.8 + 0.5 + rca_lug;  // the lug clears a 0.8 mm floor skin by 0.5: 21.8
DAC_T = dac_zc + 1.6;          // header face
function dacw(u, v) = [dac_x1 - v, dac_y0 + u];
dac_holes = [[3.5,3.5],[61.5,3.5],[3.5,26.5],[61.5,26.5]];
jack = [dac_y0 + 14.7, dac_zc - 3];        // LINE OUT axis [Y, Z] [est]
rca_c = dac_y0 + 41.75;                    // RCA block centre Y [est]
rca = [rca_c - rca_pitch/2, rca_c + rca_pitch/2];   // R, L axis Y
rca_z = dac_zc - rca_axis;
rca_face = dac_x0;                         // block front = flange back face, flush with the PCB edge [est]

// ---------------------------------------------------------------- audio side plate
// Dark plate in a window of the left wall. The DAC is screwed to it first, then both drop in.
ap_x0 = 1.5; ap_t = 2.4; ap_x1 = ap_x0 + ap_t;   // outer and inner face
ag0 = 1.3; ag1 = 4.1;                            // its groove in the wall, floor and lid (X)
win_y0 = 36; win_y1 = 90; win_lip = 2; win_z0 = 1.4;
ap_z0 = 1.0; ap_z1 = RIM + 0.8;

// ---------------------------------------------------------------- USB-C splitter and link cable
spl_w = 27; spl_d = 20;                    // [est]
spl_x0 = 101; spl_y1 = D - wall; spl_y0 = spl_y1 - spl_d;
spl_b = FT + 3; SPL_T = spl_b + 1.6; spl_pz = SPL_T + 1.6;
spl_data = spl_x0 + 4.4; spl_pwr = spl_x0 + spl_w - 5.3; spl_out = spl_x0 + 4.9;  // [est]
usbc_head = 30; usbc_tip = 6.5; usbc_body = [12, 7.5];   // straight plug: length, tip, overmould [est]
cable_d = 4; cable_r = 10;                                // cable diameter and bend radius [est]
// 5 V barrel jack (5.5 mm, unused by rpi-audio). Layout unknown [?]: body W x L x H, centre X,
// and the edge its mouth faces ("front" toward the Pi, "rear" toward the back wall).
spl_dc_body = [9, 14.4, 11]; spl_dc_x = spl_x0 + spl_w - 4.5; spl_dc_face = "front";
spl_dc_open = false;   // true: a hole in the rear wall so the jack can be used (only with "rear")

// ---------------------------------------------------------------- Pi power hatch (right wall)
hy0 = 30.5; hy1 = 56; hz0 = 5; hz1 = 29;  // opening
hatch_ears = [[25, 24], [61, 24]];         // screw points; the front one is the lid column
hatch_ins = use_inserts ? 6 : 7;

// ---------------------------------------------------------------- OLED panel module
// Module coordinates match the module's own case (oled_ec11_encoder_case): the PCB is screwed from
// the back onto four posts on the fascia, at the PCB's mounting holes, and the posts set the gap
// between the PCB and the fascia so the OLED glass is held against the window frame.
mod_fx = -17; mod_fz = FT + 1.4;           // module coords -> world X, Z
mod_gap = 2.5;             // PCB front face to fascia back face = post length (original case: 2.5).
                           // Glass stack thicker than this: raise it; to preload the glass, lower it by 0.2.
mod_front = fas_y1 + mod_gap; mod_back = mod_front + 1.6;
mod_pcb = [20.5, 2.6, 66, 36];             // PCB outline [x, y, w, h], from the original case
mod_holes = [[23.9, 6.0], [83.1, 6.0], [23.9, 35.2], [83.1, 35.2]];   // PCB mounting holes (original case)
mod_post_d = 6;            // post diameter (original case: 6)
mod_pilot = 2.8;           // blind pilot for the self-tapping screws (original case: 2.8)
mod_skin = 0.8;            // plastic left in front of each pilot
enc = [74.4 + mod_fx, 20.5 + mod_fz];
enc_h = 6.5;               // encoder body height above the PCB [est]
tact_h = mod_gap;          // tact switch height above the PCB: the original case presses them with its back face [est]
key_peg = 0;               // how far the key pegs stand proud of the fascia back face (tall switches: negative)
btns = [[73.5 + mod_fx, 8.8 + mod_fz], [73.5 + mod_fx, 32.4 + mod_fz]];
// 9-pin male header on the back of the module, in module coords (world = module + [mod_fx, mod_fz]).
hdr_c = [40, 36.3];        // header centre: along the top edge, left of centre seen from the front [est] -- measure it
hdr_vertical = false;      // true: a column of 9 pins; false: a row of 9 pins
hdr_n = 9;
hdr_plug = 2.5 + 14;       // header base + Dupont housing behind the PCB (Y)
function hdr_pin(i) = let(o = (i - (hdr_n - 1)/2) * 2.54)
  hdr_vertical ? [hdr_c[0] + mod_fx, hdr_c[1] + mod_fz + o] : [hdr_c[0] + mod_fx + o, hdr_c[1] + mod_fz];

// ---------------------------------------------------------------- screws and clips
lid_screws = [[6.5,25],[W-6.5,25],[6.5,D-7.5],[W-6.5,D-7.5]];
clip_len = 14; clip_w = 7; clip_t = 3; clip_tip_w = 5;
// Splitter clip: its tip lands 3.5 mm onto the front edge, between the link plug and a front-facing
// barrel jack; the boss stays clear of the link plug. Move it if your splitter is laid out differently.
spl_clip = [spl_x0 + 16.3, spl_y0 - 6.6, 106.5, SPL_T];
clips = [                                  // [x, y, angle, z of the face it presses]
  [pi_x0 + 3.5, 25.5, 100, PI_T],          // Pi, front-left corner, turned clear of the cooler
  [pi_x0 + 52.5, 25.5, 90, PI_T],          // Pi, front-right corner
  [15, 25.5, 90, DAC_T],                   // DAC, front edge, just right of the front-left lid column: keeps the space behind the panel header free
  [dac_x1 - 3.5, dac_y1 + 5, -90, DAC_T],  // DAC, rear header corner
  spl_clip                                 // splitter
];
// Floor bosses that anchor the oled_clamp (M3x8 through its slots).
brk_bosses = [[15, 16], [50, 16]];   // the microSD card slides out at X 58-72, under the clamp: remove the clamp first
brk_top = FT + 4;

// ================================================================ helpers
module rr(w, d, r) { hull() for (x = [r, w - r], y = [r, d - r]) translate([x, y]) circle(r); }
module rrc(c, w, h, r) { translate([c[0] - w/2, c[1] - h/2]) rr(w, h, r); }
module slot2d(a, b, r) { hull() { translate(a) circle(r); translate(b) circle(r); } }
// 2D in the XZ plane (x -> X, y -> Z), extruded between Y = y0 and y0 + h
module yext(y0, h) { translate([0, y0 + h, 0]) rotate([90, 0, 0]) linear_extrude(h) children(); }
// 2D in the YZ plane (x -> Y, y -> Z), extruded between X = x0 and x0 + h
module xext(x0, h) { translate([x0, 0, 0]) rotate([90, 0, 90]) linear_extrude(h) children(); }
module boss(p, top, d = boss_d) translate([p[0], p[1], FT - e]) cylinder(d = d, h = top - FT + e);
module ins_hole(p, top) translate([p[0], p[1], top - ins_depth(top)]) cylinder(d = ins_d, h = ins_depth(top) + 1);
module outline_prism(z0, h) translate([0, 0, z0]) linear_extrude(h) rr(W, D, R);
module place_clip(c) translate([c[0], c[1], c[3]]) rotate(c[2]) clip();

// ================================================================ tub
module tub() {
  difference() {
    union() {
      shell();
      intersection() {
        outline_prism(0, RIM);
        union() { front_frame(); lid_columns(); hatch_pad(); }
      }
      pi_mounts();
      dac_mounts();
      splitter_cradle();
      rod_guide();
      for (c = clips) boss([c[0], c[1]], c[3], c[3] == PI_T && c[0] < 50 ? 7 : boss_d);
      for (p = brk_bosses) boss(p, brk_top);
    }
    for (p = lid_screws) ins_hole(p, RIM);
    for (c = clips) ins_hole([c[0], c[1]], c[3]);
    for (p = brk_bosses) ins_hole(p, brk_top);
    rear_cuts();
    audio_window();
    hatch_cuts();
    for (y = [6:3.5:16.5]) xext(W - wall - 1, wall + 2) slot2d([y, 13], [y, 35], 1);  // side vents, clear of the hatch
    if (foot_recess) for (x = [12, W - 12], y = [32, D - 12]) translate([x, y, -e]) cylinder(d = 9.5, h = 0.8);  // feet
    labels();
  }
}

module shell() {
  difference() {
    hull() {
      translate([0, 0, 0.8]) linear_extrude(RIM - 0.8) rr(W, D, R);
      linear_extrude(0.8 + e) offset(r = -0.8) rr(W, D, R);
    }
    translate([0, 0, FT]) linear_extrude(RIM) offset(r = -wall) rr(W, D, R);
    translate([wall, -1, FT]) cube([W - 2*wall, gy1 + 1, RIM]);           // open front, clear of the panel slot
    translate([wall, gy0, FT - 1]) cube([W - 2*wall, gy1 - gy0, 1 + e]);  // panel groove in the floor
  }
}

// Pilasters with the panel groove, the sill below the panel and a rib behind it.
module front_frame() {
  for (s = [0, 1]) mirror([s, 0, 0]) translate([s * -W, 0, 0]) difference() {
    translate([wall - e, 0, FT - e]) cube([frame - wall + e, 5.5, RIM - FT + e]);
    translate([wall - 1, gy0, FT - 1]) cube([frame, gy1 - gy0, RIM]);
  }
  translate([frame - e, 0, FT - e]) cube([W - 2*frame + 2*e, gy0, 2 + e]);
  translate([wall, gy1, FT - e]) cube([W - 2*wall, 1.5, 2 + e]);
}

module lid_columns() {
  for (i = [0:2]) {
    p = lid_screws[i];
    hull() {
      translate([p[0], p[1], FT - e]) cylinder(d = boss_d, h = RIM - FT + e);
      translate([p[0] < W/2 ? wall - 0.5 : W - wall, p[1] - boss_d/2, FT - e]) cube([0.5, boss_d, RIM - FT + e]);
      if (p[1] > D/2) translate([p[0] - boss_d/2, D - wall - e, FT - e]) cube([boss_d, 0.5, RIM - FT + e]);
    }
  }
  // Rear-right column hangs above the splitter; conical underside prints without support.
  // Only the corner post reaches down to z0 - 6; the wall strips start where the cone is full,
  // so the hull's underside slopes (>= 45 deg) instead of leaving a flat ceiling in the corner.
  p = lid_screws[3]; z0 = 30;
  hull() {
    translate([p[0], p[1], z0]) cylinder(d1 = 1, d2 = boss_d, h = 4);
    translate([p[0], p[1], z0 + 4]) cylinder(d = boss_d, h = RIM - z0 - 4);
    translate([W - wall - 0.5, D - wall - 0.5, z0 - 6]) cube([0.5 + e, 0.5 + e, RIM - z0 + 6]);
    translate([W - wall - 0.5, p[1] - boss_d/2, z0 + 4]) cube([0.5 + e, D - wall - p[1] + boss_d/2, RIM - z0 - 4]);
    translate([p[0] - boss_d/2, D - wall - 0.5, z0 + 4]) cube([W - wall - p[0] + boss_d/2, 0.5 + e, RIM - z0 - 4]);
  }
}

module pi_mounts() {
  for (h = pi_holes) {
    p = piw(h);
    translate([p[0], p[1], FT - e]) cylinder(d = 6, h = PI_B - FT + e);
    if (h[0] < 10) translate([p[0], p[1], PI_B - e]) cylinder(d = 2.3, h = 1.6 + e);
  }
}

module dac_mounts() {
  for (h = dac_holes) {
    p = dacw(h[0], h[1]);
    translate([p[0], p[1], FT - e]) cylinder(d = 5.5, h = dac_zc - FT + e);
    if (h[1] < 10) translate([p[0], p[1], dac_zc - e]) cylinder(d = 2.3, h = 1.6 + e);
  }
}

// Fork that steadies the long power-button rod. Open at the top: the rod drops in with the panel.
module rod_guide() {
  y = 22; c = [pi_btn[0], pi_btn[2]];
  difference() {
    translate([c[0] - 3.1, y, FT - e]) cube([6.2, 3, c[1] + 2.5 - FT + e]);
    yext(y - 1, 5) slot2d(c, c + [0, 10], 1.95);
  }
}

module splitter_cradle() {
  difference() {
    translate([spl_x0 - 1.4, spl_y0 - 1.6, FT - e]) cube([W - wall - spl_x0 + 1.4 + e, spl_d + 1.6 + e, spl_b + 1 - FT + e]);
    translate([spl_x0 - 0.3, spl_y0 - 0.3, spl_b]) cube([spl_w + 0.6, spl_d + 1, 5]);
    translate([spl_x0 + 1.7, spl_y0 + 1.7, spl_b - 2]) cube([spl_w - 3.4, spl_d - 3.4, 3]);  // solder legs
    translate([spl_out - 6.5, spl_y0 - 2, spl_b - 1]) cube([13, 3, 5]);                      // Pi-side plug
  }
}

module rear_cuts() {
  for (pp = pi_ports) {
    w = pp[1] + 1.2; h = pp[2] + 1.2;
    yext(D - wall - 1, wall + 2) rrc([pi_x0 + 56 - pp[0], PI_T - 0.6 + h/2], w, h, 1);
  }
  for (x = [spl_data, spl_pwr]) yext(D - wall - 1, wall + 2) rrc([x, spl_pz], 10.5, 7, 2.5);
  if (spl_dc_open && spl_dc_face == "rear")
    translate([spl_dc_x, D - wall - 1, SPL_T + 6.5]) rotate([-90, 0, 0]) cylinder(d = 10, h = wall + 2);
}

// Window in the left wall for the audio plate: open at the top, a 2 mm lip at each end,
// a groove down into the floor and a pocket under the RCA lug (0.8 mm skin below it).
module audio_window() {
  xext(-1, wall + 2) translate([win_y0 + win_lip, win_z0]) rr(win_y1 - win_y0 - 2*win_lip, RIM + 5, 1.5);
  translate([ag0, win_y0, FT - 1.6]) cube([ag1 - ag0, win_y1 - win_y0, RIM]);
  translate([ap_x1 - 0.1, rca_c - rca_lugwd[1]/2 - 1.5, FT - 1.6]) cube([rca_lugwd[0] + 1.5, rca_lugwd[1] + 3, 2]);
}

// Pi power hatch. Outline and opening in the YZ plane of the right wall.
module hatch2d(grow = 0) offset(r = grow)   // rounded rectangle around the opening and both ears
  translate([hatch_ears[0][0] - 4.5, hz0 - 3]) rr(hatch_ears[1][0] - hatch_ears[0][0] + 9, hz1 - hz0 + 6, 4.5);
module hatch_open2d(grow = 0) offset(delta = grow) translate([hy0, hz0]) rr(hy1 - hy0, hz1 - hz0, 2);
module hatch_cuts() {
  xext(W - wall - 1, wall + 2) hatch_open2d();
  xext(W - 1.2, 2) hatch2d();                                   // rebate for the flange
  for (p = hatch_ears) {
    xext(W - wall, wall + 1) translate(p) circle(4.7);          // seat for the thick ear
    translate([W - wall - hatch_ins, p[0], p[1]]) rotate([0, 90, 0]) cylinder(d = ins_d, h = hatch_ins + 1);
  }
}
// The rear hatch screw goes into this pad; the front one into the front-right lid column.
module hatch_pad() {
  p = hatch_ears[1]; t = 8.4;
  hull() {
    translate([W - wall - t, p[0] - 4, p[1] - 4]) cube([t + e, 8, 8]);
    translate([W - wall - 0.5, p[0] - 4, p[1] - 4 - t]) cube([0.5 + e, 8, e]);
  }
}

module engrave_rear(t, x, z, s = 3.2)
  translate([x, D - 0.6, z]) rotate([90, 0, 180]) linear_extrude(1) text(t, size = s, font = font, halign = "center", valign = "center");
module engrave_left(t, y, z, s = 3.2, x = 0)    // on a face looking -X at X = x
  translate([x + 0.6, y, z]) rotate([90, 0, -90]) linear_extrude(1) text(t, size = s, font = font, halign = "center", valign = "center");
module engrave_right(t, y, z, s = 3.2, x = W)   // on a face looking +X at X = x
  translate([x - 0.6, y, z]) rotate([90, 0, 90]) linear_extrude(1) text(t, size = s, font = font, halign = "center", valign = "center");

module labels() {
  engrave_rear("USB", pi_x0 + 56 - (47 + 29.1)/2, 31);
  engrave_rear("LAN", pi_x0 + 56 - 10.2, 31);
  engrave_rear("HOST", spl_data, 17);
  engrave_rear("PWR", spl_pwr, 17);
}

// ================================================================ lid
module lid() {
  difference() {
    union() {
      hull() {
        translate([0, 0, RIM]) linear_extrude(lid_t - 0.8) rr(W, D, R);
        translate([0, 0, RIM]) linear_extrude(lid_t) offset(r = -0.8) rr(W, D, R);
      }
      translate([frame + 0.15, 0, RIM - 2]) cube([W - 2*frame - 0.3, gy0 - 0.1, 2 + e]);   // front lip
      difference() {                                                                       // locating skirt
        translate([0, 0, RIM - 2.5]) linear_extrude(2.5 + e) difference() {
          offset(r = -wall - 0.3) rr(W, D, R);
          offset(r = -wall - 1.5) rr(W, D, R);
        }
        translate([-1, -1, RIM - 3]) cube([W + 2, 7.5, 4]);
        for (p = lid_screws) translate([p[0] - 5.5, p[1] - 5.5, RIM - 3]) cube([11, 11, 4]);
        translate([W - 12, D - 12, RIM - 3]) cube([12, 12, 4]);
        translate([-1, win_y0 - 1, RIM - 3]) cube([ag1 + 2, win_y1 - win_y0 + 2, 4]);   // over the audio plate
      }
    }
    translate([wall, gy0, RIM - e]) cube([W - 2*wall, gy1 - gy0, 1 + e]);  // holds the panel top
    translate([ag0, win_y0, RIM - e]) cube([ag1 - ag0, win_y1 - win_y0, 1 + e]); // holds the audio plate top
    for (p = lid_screws) translate([p[0], p[1], RIM - 3]) {
      cylinder(d = m3, h = lid_t + 4);
      translate([0, 0, 3 + lid_t - 1.6]) cylinder(d1 = 3.4, d2 = 6.6, h = 1.6 + e);
    }
    fan_grille();
    for (x = [87:5:122]) translate([0, 0, RIM - 1]) linear_extrude(lid_t + 2) slot2d([x, 9], [x, 19], 1.1);
    translate([9.5, 8, H - 0.5]) linear_extrude(1) text("rpi-audio", size = 4.6, font = font);
  }
}

module fan_grille() {
  s = 5.2;
  for (i = [-4:4], j = [-4:4]) {
    p = fan_c + [i*s + (abs(j) % 2) * s/2, j * s * sqrt(3)/2];
    if (norm(p - fan_c) <= 15.6) translate([p[0], p[1], RIM - 1]) rotate(30) cylinder(d = 4.4, h = lid_t + 2, $fn = 6);
  }
}

// ================================================================ front panel
pwr_c = [pi_btn[0], pi_btn[2]];
module pwr_tongue2d(grow = 0) translate(pwr_c) hull() { circle(3.5 + grow); translate([-8, -3.5 - grow]) square([1, 7 + 2*grow]); }
module pwr_slot2d() difference() {
  translate(pwr_c) hull() { circle(4.3); translate([-7, -4.3]) square([1, 8.6]); }
  pwr_tongue2d();
}
module pwr_icon2d() translate(pwr_c) {
  difference() { circle(1.9); circle(1.35); translate([-0.7, 0]) square([1.4, 3]); }
  translate([-0.3, -0.2]) square([0.6, 2.4]);
}
// OLED window, module coords: the front opening (also the last polygon of oled_apertures) and the
// smaller back opening of the original case. The window flares from the back to the front.
module oled_win_front2d() polygon([[24.85,12],[60.65,12],[60.65,32.8],[24.85,32.8]]);
module oled_win_back2d() polygon([[25.75,12.95],[59.75,12.95],[59.75,31.95],[25.75,31.95]]);
module oled_window3d() translate([mod_fx, 0, mod_fz]) hull() {
  yext(fas_y0 - 1, 1 + e) offset(delta = 0.7) oled_win_front2d();
  yext(fas_y1 - e, 1) oled_win_back2d();
}
// Module posts on the fascia back face, trimmed clear of the left pilaster the fascia slides past.
module mod_posts() difference() {
  for (h = mod_holes) translate([h[0] + mod_fx, fas_y0 + 1, h[1] + mod_fz]) rotate([-90, 0, 0])
    cylinder(d = mod_post_d, h = mod_front - fas_y0 - 1);
  translate([frame + 0.2 - 50, -1, 0]) cube([50, 20, RIM]);
  oled_window3d();
}
module mod_pilots() for (h = mod_holes) translate([h[0] + mod_fx, fas_y0 + mod_skin, h[1] + mod_fz])
  rotate([-90, 0, 0]) cylinder(d = mod_pilot, h = mod_front - fas_y0 - mod_skin + 1);

tongue_t = 1.2;
module fascia() {
  difference() {
    union() {
      difference() {
        translate([wall + 0.2, fas_y0, FT - 0.8]) cube([W - 2*wall - 0.4, fas_t, RIM + 0.8 - (FT - 0.8)]);
        yext(fas_y0 - 1, fas_t + 2) translate([mod_fx, mod_fz])
          difference() { oled_apertures(); offset(delta = 0.05) oled_win_front2d(); }
        oled_window3d();
        for (b = btns) translate([b[0], fas_y0 + 1, b[1]]) rotate([-90, 0, 0]) cylinder(d = 16, h = fas_t);
        yext(fas_y0 - 1, fas_t + 2) pwr_slot2d();
        yext(fas_y0 + tongue_t, fas_t) offset(r = 1.2) pwr_tongue2d();
        yext(fas_y0 - 1, 1.4) pwr_icon2d();
        for (i = [0:9]) yext(fas_y0 - 1, fas_t + 2) slot2d([86 + 4*i, 13], [86 + 4*i, 36], 1);
      }
      mod_posts();
    }
    mod_pilots();
  }
  for (b = btns) translate([b[0], fas_y0 + 0.8, b[1]]) rotate([-90, 0, 0]) cylinder(d = 4, h = fas_y1 + key_peg - fas_y0 - 0.8);
  // push rod for the Pi power button, carried by the flexure tongue
  translate([pwr_c[0], fas_y0 + tongue_t - e, pwr_c[1]]) rotate([-90, 0, 0])
    cylinder(d1 = 4, d2 = 3, h = pi_btn[1] - 0.3 - fas_y0 - tongue_t + e);
}

// Left part of the fascia only: the module window, posts, keys and encoder, plus the left edge
// that slides in the groove. Print it first to check the module fit.
module fit_test() intersection() { fascia(); translate([0, -5, 0]) cube([73, 20, 46]); }

// ================================================================ OLED clamp
// Holds the panel module from behind. Four pads around the PCB holes stop on the PCB back face;
// their cups are open at the bottom, so they slide down over the module screw heads. A nub on a
// sprung tongue presses the PCB oc_preload past that stop, behind the right half of the OLED glass,
// so the glass stays pressed against the window. The base plate screws to the two floor bosses
// (M3x8, no washers) through slots open at the front. In front of each screw a 45 deg ramp takes the
// edge of the screw head: tightening drives the clamp forward until the pads bottom on the PCB, then
// presses it there; the head sitting in the ramp stops the clamp backing off (no friction needed).
// Lower the clamp pulled back oc_pull, push it forward by hand, screw in and tighten; only then plug
// the Dupont leads onto the module header and route them back to the Pi.
//
// The body is one solid block from the plate to oc_top. It fills everything between the front face
// oc_wy0 (nothing behind the PCB except the Dupont plugs reaches it [est]) and the back face oc_yb,
// less what must stay free:
//   - a vertical bore over each screw, open at the front, for the screw head and a screwdriver;
//   - the channel the Dupont plugs lie in, open at the top and at the back;
//   - oc_gap behind the tongue and around its free edges: the tongue is the spring, it stays thin;
//   - whatever the clamp would hit behind it while it is lowered pulled back (oc_behind()).
// The right bore is closed behind by a collar. The DAC clip boss stands right behind the left one,
// so that bore is open at the back up to oc_tie_z; above the clip and its screw head a tie closes it.
// Under each screw the two sides of the clamp stay joined by the ramp block in front of the shank
// slot and the plate web behind it (the slots are closed at both ends).
// Prints upright on its base plate, no supports: every overhang is 45 deg or steeper.
oc_y0 = mod_back;              // pad faces, on the PCB back face
oc_wy0 = mod_back + 4.5;       // front face of the block: pins behind the PCB reach Y 11.5 [est]
oc_yb = oc_wy0 + 8;            // back face of the block and the plate: 0.5 short of the front-left lid column
oc_x0 = wall + 0.5; oc_x1 = 70.5;    // X 72.1+ is the power rod guide
oc_plate_t = 3; oc_py0 = 12;   // base plate on the bosses (Y oc_py0 .. oc_yb)
oc_slot_d = 3.4;               // M3 clearance
oc_cam_u = [0.5, 1.2];         // per boss: how far forward of nominal the screws can drive it (slot end).
                               // Left 0.5 only: the DAC clip boss behind it leaves a 1.6 mm plate web
oc_slot_fwd = 1.5;             // slot front end: the shank fits with the clamp up to this far back
oc_cam_k = 23.9;               // ramp face: Y + Z = oc_cam_k. Head bottom at Z 10.1 at nominal,
                               // 8.9 at oc_cam_u forward (an M3x8 bottoms in the boss at 8.8),
                               // 11.3 at the block top (1.2 mm back): ~2.4 mm of drive
oc_cam_rh = 2.2;               // ramp contact radius of an M3 pan/cheese head (d 5.5) at the slot edge
oc_cam_z = 8.6;                // floor of the head pocket behind the ramp
oc_cam_y = 11;                 // ramp block front (Y): 3 mm behind the PCB back face
oc_cam_top = 11.3;             // ramp block top: 1.6 mm deep at the pocket face (head catches 1.2 mm back)
oc_ramp_w = 4.25;              // half-width of each ramp block (X)
oc_bore_r = 3.6;               // screw access bore: pan head d 5.6, screwdriver d 5 (wants 7 mm of room)
oc_bore_wall = 1.7;            // wall behind a bore (two 0.8 mm lines)
oc_open_back = [true, false];  // bore open at the back below oc_tie_z: the DAC clip stack is right behind the left one
oc_tie_z = 31;                 // flat underside of the tie behind the left bore (a 7.2 mm bridge): above the DAC
                               // clip screw head keep-out (Z 29.9 at its front, rising 45 deg) over the tie's depth
oc_pad_r = 4.9; oc_cup_r = 3.3;      // pad ring 1.6 mm (two 0.8 mm lines); cup clears heads up to 6 mm
oc_hdr_x = 10.2; oc_hdr_x1 = 36;     // Dupont channel (X): the header's plugs lie at X 11.6 .. 34.4 [est]
oc_hdr_z = 37.6;               // floor of the Dupont channel: the plugs start at Z 38.85 [est]
oc_top = 46.4;                 // block top (lid skirt starts at Z 46.9)
oc_tongue = [29, 45];          // tongue root .. tip (X), inside the free band X 34.6..49.5 at the nub
oc_tongue_t = 1.6; oc_tongue_top = 33;   // two 0.8 mm lines
oc_gap = 1.6;                  // free gap behind the tongue and around its free edges (it bends back ~1 mm)
oc_nub = [41, 28.2]; oc_nub_w = 4;
oc_preload = 0.8;              // how far the nub reaches past the pads: ~0.8 x 24 N/mm = ~19 N [est, PETG]
oc_pull = 1.2;                 // the clamp is lowered pulled back this far: the nub (0.8 past the pads) must clear
                               // the PCB. The module screw heads pass through the cups' vertical channels.
oc_clear = 0.5;                // clearance to the case behind the clamp, pulled back or not
oc_head = [5.6, 3];            // clip screw heads: diameter, height above the clip [est]

function oc_holes() = [for (h = mod_holes) [h[0] + mod_fx, h[1] + mod_fz]];
// Pad outline: a ring above the hole centre, straight arms (oc_pad_r - oc_cup_r = 1.6 mm, two
// 0.8 mm lines) below it, so no crescent next to the cup's slot thins below one nozzle line.
// A side is clipped at the cup's outer edge where oc_x0/oc_x1/oc_hdr_x would leave a sliver;
// oc_clip() = [left, right] says which sides are, and oc_base() then removes that side's
// remaining crescent up to where it reaches 1.6 mm (oc_clip_dz above the centre).
function oc_clip(h) = h[0] < W/4 ? [true, h[1] > 25] : [false, true];
oc_clip_dz = sqrt(oc_cup_r^2 - (oc_cup_r - (oc_pad_r - oc_cup_r))^2);
module oc_pad2d(h) let(c = oc_clip(h),
                       x0 = c[0] ? h[0] - oc_cup_r : oc_x0,
                       x1 = c[1] ? h[0] + oc_cup_r : oc_x1)
  intersection() {
    union() {
      translate(h) circle(oc_pad_r);
      // Lower holes: the upper hole's slot cuts through the ring, so make the arms straight all the way up.
      translate(h - [oc_pad_r, oc_pad_r]) square([2 * oc_pad_r, (h[1] > 25 ? 1 : 2) * oc_pad_r]);
    }
    translate([max(oc_x0, x0), -50]) square([min(oc_x1, x1) - max(oc_x0, x0), 150]);
  }
// Region above the tongue's 45 deg underside (2D: x = X, y = Z)
module oc_above_tongue2d() polygon([[oc_tongue[0] - e, brk_top + 4], [oc_tongue[1], brk_top + 4 + oc_tongue[1] - oc_tongue[0]],
                                      [oc_tongue[1], oc_tongue_top], [oc_tongue[0] - e, oc_tongue_top]]);
// Screw access bore (2D, XY): open at the front, round end behind the head at oc_cam_u forward.
function oc_bore_y1(i) = brk_bosses[i][1] + oc_cam_u[i];
module oc_bore2d(i) slot2d([brk_bosses[i][0], oc_wy0 - 10], [brk_bosses[i][0], oc_bore_y1(i)], oc_bore_r);

module oled_clamp() difference() {
  union() { oc_base(); oc_block(); }
  oc_behind();
}

// Base plate, ramp blocks, pads, tongue and nub.
module oc_base() {
  zb = brk_top;
  sx = [for (b = brk_bosses) b[0]];
  dy = oc_wy0 - oc_y0;                     // pad depth: also the drop of their 45 deg chamfer
  difference() {
    intersection() {
      union() {
        translate([oc_x0, oc_py0, zb]) cube([oc_x1 - oc_x0, oc_yb - oc_py0, oc_plate_t]);
        yext(oc_wy0, oc_tongue_t) oc_above_tongue2d();
        intersection() {                   // nub, 45 deg underside back to the tongue
          hull() {
            yext(oc_y0 - oc_preload, 0.8) translate(oc_nub) offset(r = 1) square(oc_nub_w - 2, center = true);
            yext(oc_wy0, oc_tongue_t) translate(oc_nub - [0, dy]) translate([-oc_nub_w/2, -oc_nub_w/2])
              square([oc_nub_w, oc_nub_w + dy]);
          }
          yext(oc_y0 - 2, dy + 3) oc_above_tongue2d();
        }
        for (x = sx)                       // ramp blocks in front of the screws
          translate([x - oc_ramp_w, 0, 0]) rotate([90, 0, 90]) linear_extrude(2 * oc_ramp_w)
            polygon([[oc_cam_y, zb], [oc_cam_y, oc_cam_top], [oc_cam_k - oc_cam_top, oc_cam_top], [oc_cam_k - zb, zb]]);
        for (h = oc_holes()) hull() {      // pads
          yext(oc_y0, dy + 0.2) oc_pad2d(h);
          yext(oc_wy0, 0.2) translate([0, -dy]) oc_pad2d(h);
        }
      }
      translate([0, 0, zb]) cube([W, D, RIM]);
    }
    for (h = oc_holes()) yext(oc_y0 - 1, dy - 0.1) {
      hull() { translate(h) circle(oc_cup_r); translate(h - [0, 30]) circle(oc_cup_r); }
      for (s = [0, 1]) if (oc_clip(h)[s])      // crescent on a clipped side
        translate([s ? h[0] : h[0] - oc_cup_r - 1, h[1] - 1]) square([oc_cup_r + 1, 1 + oc_clip_dz]);
    }
    for (i = [0 : len(brk_bosses) - 1]) { b = brk_bosses[i];
      // Shank slot, closed at both ends: the ramp block in front of it (>= 1.8 mm) and the plate web
      // behind it tie the two sides of the clamp together under the screw.
      translate([0, 0, zb - 1]) linear_extrude(20)
        slot2d([b[0], b[1] + oc_cam_u[i]], [b[0], b[1] - oc_slot_fwd], oc_slot_d/2);
      // Head pocket: everything behind the ramp face above oc_cam_z, over the head's travel.
      intersection() {
        translate([0, 0, oc_cam_z]) linear_extrude(20)
          slot2d([b[0], b[1] + 6], [b[0], b[1] - 2.5], 3.2);   // open at the back: no sliver behind it
        translate([b[0] - 5, 0, 0]) rotate([90, 0, 90]) linear_extrude(10)
          polygon([[oc_cam_k + 0.3 - oc_cam_z, oc_cam_z], [40, oc_cam_z], [40, 40], [oc_cam_k + 0.3 - 40, 40]]);   // +0.3: not coplanar with the ramp
      }
    }
  }
}

// The solid block above the plate, with its bores, Dupont channel and tongue pocket.
module oc_block() {
  zb = brk_top;
  yt = oc_wy0 + oc_tongue_t + oc_gap;                          // back face of the tongue pocket
  zt = oc_tongue_top + oc_gap;                                 // its ceiling, at that back face
  zu = brk_top + 4 - oc_gap * sqrt(2);                         // fill under the tongue, at its root (X oc_tongue[0])
  xt = oc_tongue[1] + oc_gap;                                  // pocket end past the tongue tip: inside the right bore
  // The fill under the tongue stops rising where it would be thinner than two lines next to the bore.
  xu = brk_bosses[1][0] - oc_bore_r - 1.6;
  difference() {
    union() {
      translate([oc_x0, oc_wy0, zb]) cube([oc_x1 - oc_x0, oc_yb - oc_wy0, oc_top - zb]);
      for (i = [0 : len(brk_bosses) - 1]) { b = brk_bosses[i];   // collar behind each bore
        // Bore-wide on the left (lid column and DAC clip boss beside it); on the right wider, so the
        // wall from the bore's round end to the collar's corners stays >= 1.6 mm (Pi clip boss to X 45.1).
        xc = oc_open_back[i] ? [oc_bore_r, oc_bore_r] : [b[0] - 45.3, oc_bore_r + 1.6];
        translate([0, 0, zb]) linear_extrude(oc_top - zb)
          translate([b[0] - xc[0], oc_yb - 0.1]) square([xc[0] + xc[1], oc_bore_y1(i) + oc_bore_r + oc_bore_wall - oc_yb + 0.1]);
        // Above the tie the collar widens on both sides (the lid column's keep-out trims its left end),
        // so the corners next to the bore's round end are not thin.
        if (oc_open_back[i])
          translate([b[0] - oc_bore_r - 3.4, oc_yb - 0.1, oc_tie_z])
            cube([2 * oc_bore_r + 5.8, oc_bore_y1(i) + oc_bore_r + oc_bore_wall - oc_yb + 0.1, oc_top - oc_tie_z]);
      }
    }
    // Dupont channel: open at the top and at the back.
    translate([oc_hdr_x, oc_wy0 - 1, oc_hdr_z]) cube([oc_hdr_x1 - oc_hdr_x, 20, oc_top]);
    // Left of it, square the back off in front of the lid column's keep-out (no thin horn there).
    translate([oc_x0 - 1, oc_yb - 1.2, oc_hdr_z]) cube([oc_hdr_x - oc_x0 + 1.1, 10, oc_top]);
    // Tongue pocket: oc_gap behind the tongue, under its 45 deg edge, past its tip and above it.
    // The ceiling rises 45 deg from the back of the pocket to the front face.
    intersection() {
      yext(oc_wy0 - 1, yt - oc_wy0 + 2)
        polygon([[oc_tongue[0], zu], [xu, zu + xu - oc_tongue[0]], [xt, zu + xu - oc_tongue[0]], [xt, oc_top + 1], [oc_tongue[0], oc_top + 1]]);
      xext(oc_tongue[0], xt - oc_tongue[0])
        polygon([[oc_wy0 - 1, 0], [yt, 0], [yt, zt], [oc_wy0 - 1, zt + yt - oc_wy0 + 1]]);
    }
    for (i = [0 : len(brk_bosses) - 1]) { b = brk_bosses[i];
      translate([0, 0, zb - 1]) linear_extrude(oc_top) oc_bore2d(i);
      // Open at the back below the tie, bore-wide, with a flat (bridged) top.
      if (oc_open_back[i])
        translate([b[0] - oc_bore_r, oc_bore_y1(i), zb - 1]) cube([2 * oc_bore_r, 10, oc_tie_z - zb + 1]);
    }
  }
}

// What stands behind the clamp, grown by oc_clear and swept oc_pull forward: the clamp is lowered
// pulled back that far. Each volume reaches down from the top of its case feature; above it the
// clamp may close in again at 45 deg.
module oc_swept2d() hull() for (y = [0, -oc_pull]) translate([0, y]) offset(r = oc_clear) children();
module oc_keepout(top) hull() for (s = [0, 30])
  translate([0, s, 0]) linear_extrude(top + oc_clear + s) oc_swept2d() children();
module oc_behind() {
  p = lid_screws[0];                       // front-left lid column
  oc_keepout(RIM) hull() {
    translate(p) circle(d = boss_d);
    translate([wall - 0.5, p[1] - boss_d/2]) square([0.5, boss_d]);
  }
  for (c = clips) if (c[1] < oc_yb + 10 && c[0] < oc_x1 + 10) {   // clip bosses, clips (same outline as clip()) and screw heads
    oc_keepout(c[3]) translate([c[0], c[1]]) circle(d = c[3] == PI_T && c[0] < 50 ? 7 : boss_d);
    oc_keepout(c[3] + clip_t) translate([c[0], c[1]]) rotate(c[2]) hull() {
      translate([-clip_w/2, -clip_w/2]) rr(clip_w, clip_w, 1.2);
      translate([clip_len - clip_w/2 - 4, -clip_tip_w/2]) rr(4, clip_tip_w, 1.2);
    }
    oc_keepout(c[3] + clip_t + oc_head[1]) translate([c[0], c[1]]) circle(d = oc_head[0]);
  }
}

// ================================================================ audio side plate
// The DAC is screwed to it through the RCA lug, then DAC and plate drop in together.
module audio_plate() {
  lug = [rca_c, dac_zc - rca_hole];
  difference() {
    union() {
      translate([ap_x0, win_y0 + 0.2, ap_z0]) cube([ap_t, win_y1 - win_y0 - 0.4, ap_z1 - ap_z0]);
      if (dac_rca)   // spacer: the lug face sits 1.5 mm behind the flanges
        translate([ap_x1 - e, lug[0] - 4.5, lug[1] - 3.3]) cube([rca_face - 0.1 - ap_x1 + e, 9, 6.6]);
    }
    translate([ap_x0 - 1, jack[0], jack[1]]) rotate([0, 90, 0]) cylinder(d = 6.2, h = ap_t + 2);
    translate([ap_x0 - e, jack[0], jack[1]]) rotate([0, 90, 0]) cylinder(d1 = 8.2, d2 = 6.2, h = 1);
    if (dac_rca) {
      for (y = rca) {
        translate([ap_x0 - 1, y, rca_z]) rotate([0, 90, 0]) cylinder(d = rca_barrel + 0.5, h = ap_t + 2);
        translate([rca_face - rca_fl_t - 0.1, y, rca_z]) rotate([0, 90, 0]) cylinder(d = rca_flange + 0.8, h = 2);
      }
      translate([ap_x0 - 1, lug[0], lug[1]]) rotate([0, 90, 0]) cylinder(d = m3, h = 10);
      translate([ap_x0 - e, lug[0], lug[1]]) rotate([0, 90, 0]) cylinder(d1 = 6.6, d2 = 3.4, h = 1.6 + e);
    }
    engrave_left("LINE", jack[0], 27, x = ap_x0);
    if (dac_rca) { engrave_left("R", rca[0], 27, x = ap_x0); engrave_left("L", rca[1], 27, x = ap_x0); }
  }
}

// ================================================================ Pi power hatch
// Flush with the right wall. bypass = true adds a notch for a cable plugged straight into the Pi.
module hatch() {
  difference() {
    union() {
      xext(W - 1.2, 1.2) hatch2d(-0.2);
      xext(W - wall, wall - 1.2 + e) hatch_open2d(-0.2);
      for (p = hatch_ears) xext(W - wall, wall) translate(p) circle(4.5);
    }
    for (p = hatch_ears) translate([W - wall - 1, p[0], p[1]]) rotate([0, 90, 0]) {
      cylinder(d = m3, h = wall + 2);
      translate([0, 0, wall + 1 - 1.6]) cylinder(d1 = 3.4, d2 = 6.6, h = 1.6 + e);
    }
    if (bypass) xext(W - wall - 1, wall + 2) slot2d([pi_usbc[1], hz0 - 10], [pi_usbc[1], pi_usbc[2]], 3.25);
    engrave_right("PI USB-C", (hy0 + hy1)/2, hz1 - 3.5, 2.8);
  }
}

// ================================================================ small parts
module clip() {   // screw at the origin, presses with the far end along +X; the tip narrows to clip_tip_w
  difference() {
    linear_extrude(clip_t) hull() {
      translate([-clip_w/2, -clip_w/2]) rr(clip_w, clip_w, 1.2);
      translate([clip_len - clip_w/2 - 4, -clip_tip_w/2]) rr(4, clip_tip_w, 1.2);
    }
    translate([0, 0, -1]) cylinder(d = m3, h = clip_t + 2);
  }
}

knob_d = 13; knob_h = 14;
knob_y = mod_front - enc_h - 1.0;          // back face of the knob: 1 mm in front of the encoder body
module knob_local() {   // shaft along +Z, back face at z = 0
  difference() {
    union() {
      cylinder(d = knob_d, h = knob_h - 0.8);
      translate([0, 0, knob_h - 0.8]) cylinder(d1 = knob_d, d2 = knob_d - 1.6, h = 0.8);
    }
    for (a = [0:20:359]) rotate(a) translate([knob_d/2 + 0.35, 0, 1.5]) cylinder(d = 1.6, h = knob_h, $fn = 12);
    translate([0, 0, -e]) cylinder(d = 8, h = 4.8);                                   // over the bushing
    translate([0, 0, -e]) intersection() {                                            // D shaft 6 / 4.5
      cylinder(d = 6.15, h = 12.5);
      translate([-3.1, -1.6, 0]) cube([6.2, 6.2, 12.5]);
    }
    translate([0, knob_d/2 - 2.4, knob_h]) cube([1, 3.2, 1.2], center = true);        // indicator
  }
}
module knob() translate([enc[0], knob_y, enc[1]]) rotate([90, 0, 0]) knob_local();

// ================================================================ reference volumes (not printed)
module ref_pi() {
  difference() {
    union() {
      translate([pi_x0, pi_y0, PI_B]) linear_extrude(1.6) rr(56, 85, 3);
      for (pp = pi_ports) { c = piw([0, pp[0]]); translate([c[0] - pp[1]/2, pi_y0 + (pp[2] > 15 ? 70.6 : 66.7), PI_T]) cube([pp[1], 88 - (pp[2] > 15 ? 70.6 : 66.7), pp[2]]); }
      translate([pi_x0 + 56 - 55.04, pi_y0 + 7.1, PI_T]) cube([5.08, 50.8, 2.5]);                         // GPIO base
      for (k = [0:19], r = [51.23, 53.77]) { p = piw([8.37 + 2.54*k, r]); translate([p[0] - 0.32, p[1] - 0.32, PI_T]) cube([0.64, 0.64, 8.5]); }
      translate([pi_x0 + 56 - 7.5, pi_y0 + 11.2 - 4.5, PI_T]) cube([7.5 + 0.5, 9, 3.2]);                  // USB-C
      for (x = [25.8, 39.2]) translate([pi_x0 + 56 - 7.5, pi_y0 + x - 3.25, PI_T]) cube([7.5 + 1, 6.5, 3.4]);
      translate([pi_btn[0] - 1.5, pi_y0 - 0.45, PI_T]) cube([3, 2.5, 2.4]);                               // power button
      translate([pi_x0 + 56 - 34, pi_y0 - 2.5, PI_B - 1.4]) cube([12, 14, 1.4]);                          // microSD
    }
    for (h = pi_holes) { p = piw(h); translate([p[0], p[1], PI_B - 1]) cylinder(d = 2.7, h = 4); }
  }
}
module ref_cooler() {
  a = piw([4.5, 49.5]); b = piw([68, 7]);
  difference() {
    translate([a[0], a[1], PI_T + 1.6]) cube([b[0] - a[0], b[1] - a[1], 13.9]);
    translate([fan_c[0], fan_c[1], PI_T + 10]) cylinder(d = 29, h = 10);
    for (i = [0:9]) translate([a[0] + 2 + i * 4.3, a[1] - 1, PI_T + 6]) cube([2, 20, 10]);
  }
  translate([fan_c[0], fan_c[1], PI_T + 11]) cylinder(d = 10, h = 4);
  for (a = [0:40:359]) translate([fan_c[0], fan_c[1], PI_T + 11.5]) rotate(a) translate([5, -0.6, 0]) cube([9, 1.2, 2.5]);
}
function dac_pin(n) = let(k = floor((n - 1)/2)) [8.2 + 2.54*k, n % 2 == 1 ? 4.67 : 2.13];
module ref_dac() {
  difference() {
    translate([dac_x0, dac_y0, dac_zc]) cube([30, 65, 1.6]);
    for (h = dac_holes) { p = dacw(h[0], h[1]); translate([p[0], p[1], dac_zc - 1]) cylinder(d = 2.75, h = 4); }
  }
  a = dacw(6.9, 0.9); b = dacw(57.9, 5.9);
  translate([b[0], a[1], DAC_T]) cube([a[0] - b[0], b[1] - a[1], 8.5]);                                   // female header
  translate([dac_x0, jack[0] - 3.45, dac_zc - 6]) cube([16.8, 6.9, 6]);                                   // LINE OUT
  translate([dac_x0 - 2.9, jack[0], jack[1]]) rotate([0, 90, 0]) cylinder(d = 5, h = 3);
  if (dac_rca) {
    translate([rca_face, rca_c - rca_body[1]/2, dac_zc - rca_top]) cube([rca_body[0], rca_body[1], rca_top]);
    translate([rca_face, rca_c - rca_lugwd[1]/2, dac_zc - rca_lug]) cube([rca_lugwd[0], rca_lugwd[1], rca_lug - rca_top + e]);
    for (y = rca) {
      translate([rca_face - rca_fl_t, y, rca_z]) rotate([0, 90, 0]) cylinder(d = rca_flange, h = rca_fl_t + e);
      translate([rca_face - rca_fl_t - rca_reach, y, rca_z]) rotate([0, 90, 0]) cylinder(d = rca_barrel, h = rca_reach + e);
    }
  }
  translate([16, dac_y0 + 28, dac_zc - 1.2]) cube([6, 6, 1.2]);                                          // PCM5102A
}
module ref_splitter() {
  translate([spl_x0, spl_y0, spl_b]) cube([spl_w, spl_d, 1.6]);
  for (x = [spl_data, spl_pwr]) translate([x - 4.5, spl_y1 - 7.5, SPL_T]) cube([9, 7.6, 3.2]);
  translate([spl_out - 4.5, spl_y0 - 0.1, SPL_T]) cube([9, 7.5, 3.2]);
  translate([spl_dc_x - spl_dc_body[0]/2, spl_dc_face == "front" ? spl_y0 - 0.5 : spl_y1 - spl_dc_body[1] + 0.5, SPL_T])
    cube(spl_dc_body);
}
module ref_module() {
  ef = mod_front - enc_h;                    // encoder body front face
  difference() {
    translate([mod_pcb[0] + mod_fx, mod_front, mod_pcb[1] + mod_fz]) cube([mod_pcb[2], 1.6, mod_pcb[3]]);
    for (h = mod_holes) translate([h[0] + mod_fx, mod_front - 1, h[1] + mod_fz]) rotate([-90, 0, 0]) cylinder(d = 3.2, h = 4);
  }
  translate([25.2 + mod_fx, fas_y1, 11.5 + mod_fz]) cube([35.4, mod_gap, 20.7]);                      // OLED glass [est]
  translate([enc[0] - 6, ef, enc[1] - 6]) cube([12, enc_h, 12]);                                     // encoder body
  translate([enc[0], ef, enc[1]]) rotate([90, 0, 0]) cylinder(d = 7, h = 4);
  translate([enc[0], ef - 4, enc[1]]) rotate([90, 0, 0]) intersection() {                           // D shaft
    cylinder(d = 6, h = 9); translate([-3, -1.5, 0]) cube([6, 6, 9]); }
  for (b = btns) translate([b[0] - 3, mod_front - tact_h, b[1] - 3]) cube([6, tact_h, 6]);
}
dac_jumpers = [2, 4, 6, 12, 35, 40];             // 5V, 5V, GND, I2S BCLK, LRCLK, DATA
panel_pins = [1, 3, 5, 9, 11, 13, 15, 29, 31];    // panel module straight onto the Pi
function pi_pin(n) = let(k = floor((n - 1)/2)) piw([8.37 + 2.54*k, n % 2 == 1 ? 51.23 : 53.77]);
module ref_jumper_housings() {
  for (n = concat(dac_jumpers, panel_pins)) { p = pi_pin(n); translate([p[0] - 1.25, p[1] - 1.25, PI_T + 2.5]) cube([2.5, 2.5, 14]); }
  for (n = dac_jumpers) {
    q = dacw(dac_pin(n)[0], dac_pin(n)[1]);
    translate([q[0] - 1.25, q[1] - 1.25, DAC_T + 8.5]) cube([2.5, 2.5, 14]);
  }
}
// Dupont plugs on the module's header, the space their wires need to bend (6 mm) and the
// run up and back to the top of the GPIO housings (Z >= PI_T + 16.5) [est].
module hdr_plugs() for (i = [0:hdr_n - 1]) { p = hdr_pin(i);
  translate([p[0] - 1.27, mod_back, p[1] - 1.27]) cube([2.54, 2.5, 2.54]);
  translate([p[0] - 1.25, mod_back + 2.5, p[1] - 1.25]) cube([2.5, 14, 2.5]); }
module hdr_bend() hull() for (i = [0, hdr_n - 1]) { p = hdr_pin(i);
  translate([p[0] - 2.5, mod_back + hdr_plug, p[1] - 2.5]) cube([5, 6, 5]); }
module ref_panel_duponts() {
  hdr_plugs();
  hdr_bend();
  hull() {                                   // to the GPIO strip, above the cooler and housings
    translate([0, 0, 0]) intersection() { hdr_bend(); translate([-50, mod_back + hdr_plug + 3, PI_T + 17]) cube([300, 3, 100]); }
    translate([pi_pin(1)[0] - 4, pi_y0 + 4, PI_T + 17]) cube([6, 6, 6]);
  }
}
// microSD card and the path it slides out on, with the lid and the fascia + panel module removed [est z]
module ref_sd_path() translate([pi_x0 + 56 - 34, fas_y1 + 0.3, PI_B - 1.9]) cube([12, pi_y0 + 11.5 - fas_y1 - 0.3, 1.5]);
module ref_jumper_envelope() translate([26.5, 30.5, DAC_T + 22.5]) cube([17, 60, RIM - 0.3 - DAC_T - 22.5]);

// Splitter-to-Pi link: straight plugs with long heads, a bend after the splitter and a
// U-turn into the Pi [est]. The tube is 1 mm fatter than the cable.
module cable_arc(c, a0, a) translate(c) rotate(a0) rotate_extrude(angle = a) translate([cable_r, 0]) circle(d = cable_d + 1);
module cable_run(a, b) hull() { translate(a) sphere(d = cable_d + 1); translate(b) sphere(d = cable_d + 1); }
module pi_plug() translate([pi_usbc[0], pi_usbc[1] - usbc_body[0]/2, pi_usbc[2] - usbc_body[1]/2])
  cube([usbc_head - usbc_tip, usbc_body[0], usbc_body[1]]);
module ref_usbc_cable() {
  zc = (pi_usbc[2] + spl_pz)/2;
  px = pi_usbc[0] + usbc_head - usbc_tip; sy = spl_y0 - (usbc_head - usbc_tip);
  pi_plug();
  translate([spl_out - usbc_body[0]/2, sy, spl_pz - usbc_body[1]/2]) cube([usbc_body[0], usbc_head - usbc_tip, usbc_body[1]]);
  c1 = [spl_out + cable_r, pi_usbc[1] + 3*cable_r, zc];
  c2 = [px, pi_usbc[1] + cable_r, zc];
  cable_run([spl_out, sy, zc], [spl_out, c1[1], zc]);
  cable_arc(c1, 180, 90);
  cable_run([c1[0], c1[1] - cable_r, zc], [c2[0], c2[1] + cable_r, zc]);
  cable_arc(c2, -90, 180);
}
// Bypass: a cable plugged straight into the Pi, out through the hatch notch.
module ref_bypass_cable() {
  pi_plug();
  translate([pi_usbc[0] + usbc_head - usbc_tip - e, pi_usbc[1], pi_usbc[2]]) rotate([0, 90, 0])
    cylinder(d = cable_d, h = W + 5 - pi_usbc[0] - usbc_head + usbc_tip);
}

// ================================================================ assembly and print poses
module assembly() {
  color("#d9dee2") tub();
  color("#c3ccd2") lid();
  color("#2b3137") fascia();
  color("#2b3137") audio_plate();
  color("#2b3137") hatch();
  for (c = clips) color("#d59a40") place_clip(c);
  color("#46a4b7") knob();
  color("#d59a40") oled_clamp();
}

module print_pose() {
  if (part == "tub") tub();
  else if (part == "lid") translate([0, D, H]) rotate([180, 0, 0]) lid();                 // top face down
  else if (part == "fascia") translate([0, 0, -fas_y0]) rotate([90, 0, 0]) fascia();      // front face down
  else if (part == "fit_test") translate([0, 0, -fas_y0]) rotate([90, 0, 0]) fit_test();  // front face down
  else if (part == "audio_plate") translate([RIM + 2, 0, -ap_x0]) rotate([0, -90, 0]) audio_plate();  // outer face down
  else if (part == "hatch") translate([0, 0, W]) rotate([0, 90, 0]) hatch();             // outer face down
  else if (part == "oled_clamp") translate([0, 0, -brk_top]) oled_clamp();                // base plate down
  else if (part == "clip") clip();
  else if (part == "knob") knob_local();
}

module assembly_pose() {
  if (part == "tub") tub();
  else if (part == "lid") lid();
  else if (part == "fascia") fascia();
  else if (part == "fit_test") fit_test();
  else if (part == "oled_clamp") oled_clamp();
  else if (part == "clip") clip();
  else if (part == "clips") for (c = clips) place_clip(c);
  else if (part == "knob") knob();
  else if (part == "audio_plate") audio_plate();
  else if (part == "hatch") hatch();
  else if (part == "ref_pi") ref_pi();
  else if (part == "ref_cooler") ref_cooler();
  else if (part == "ref_dac") ref_dac();
  else if (part == "ref_splitter") ref_splitter();
  else if (part == "ref_module") ref_module();
  else if (part == "ref_jumper_housings") ref_jumper_housings();
  else if (part == "ref_jumper_envelope") ref_jumper_envelope();
  else if (part == "ref_sd_path") ref_sd_path();
  else if (part == "ref_usbc_cable") ref_usbc_cable();
  else if (part == "ref_bypass_cable") ref_bypass_cable();
  else if (part == "ref_panel_duponts") ref_panel_duponts();
  else if (part == "assembly") assembly();
}

if (pose == "print") print_pose(); else assembly_pose();
