// A printed case for carrier revision H: a shallow tray the board sits in and a
// lid that comes down over it. Four M3 screws go in from underneath, through
// the tray, the board's own mounting holes and into posts in the lid, so the
// board is clamped between the two halves and nothing shows on top.
//
// Every position comes from board.scad, which make_case.py writes from the
// board file. The numbers below are the ones worth changing.
//
// Millimetres. z = 0 is the underside of the case.

include <board.scad>

part = "assembly";   // base | lid | print | assembly | open | fit | plugs | lower, and view_* for case_view.html

// ------------------------------------------------------------ what sets the thickness
floor_t     = 1.2;    // the bottom of the tray
under       = 3.0;    // room under the board for the through-hole pins
pcb_t       = 1.6;    // the carrier
socket_h    = 8.5;    // the socket strips on the carrier
header_h    = 2.54;   // the plastic bar of the pin headers on the Feather and the ADC breakout
module_t    = 1.6;    // their own boards
feather_top = 6.0;    // the tallest part on the Feather: its battery socket
adc_top     = 3.2;    // the tallest parts on the ADC breakout: its cable sockets
headroom    = 0.9;    // air between the tallest part and the lid
lid_t       = 1.2;    // the top of the lid

// ------------------------------------------------------------ walls and fit
wall     = 2.0;
gap      = 0.5;       // between the board's edge and the wall
corner_r = 3.0;
lap      = 1.2;       // how far the tray's lip reaches up inside the lid
fit      = 0.15;      // slack between that lip and the lid

// ------------------------------------------------------------ screws: four M3 x 12, countersunk
screw_d     = 3.4;
head_d      = 6.4;    // the countersink's mouth
pilot_d     = 2.8;    // the screw cuts its own thread in the post
pilot_depth = 12;
post_d      = 6.4;
reach       = 9;      // a post this close to a wall is joined to it

// ------------------------------------------------------------ openings
wire_side   = 1.3;    // slot width beyond each terminal's two wires
wire_top    = 6.5;    // slot height above the board
button_w    = 4.4;    // the switch's plunger is 3.6 wide and 3.0 tall where it passes the wall
button_h    = 3.8;
button_axis = 2.9;    // its axis above the board
light_w     = 2.4;    // the hole each light shows through
light_h     = 4.0;
light_label = 3.0;    // the size of the lights' names on the lid
usb_w       = 13.6;   // a USB-C plug's moulding is at most 12.35 x 6.5
usb_h       = 8.0;
usb_axis    = 1.6;    // the USB-C socket's axis above the Feather's board
vent_w      = 1.6;
vents_right = [for (y = [-11 : -3.2 : -30.5]) y];      // along the right-hand wall, beside the pass transistor
vents_top   = [70.4, 73.6, 76.8];                      // along the top wall, beyond the heater terminal
label_size  = 4.0;
label_depth = 0.4;    // 0 for a plain lid
label_font  = "Liberation Sans:style=Bold";

// ------------------------------------------------------------ derived
stack   = socket_h + header_h + module_t;      // from the carrier's top to the top of a plugged-in board
tallest = stack + feather_top;
z_b0    = floor_t + under;                     // underside of the carrier
z_b1    = z_b0 + pcb_t;                        // its top
z_l0    = z_b1 + tallest + headroom;           // underside of the lid's top
z_top   = z_l0 + lid_t;
z_seam  = z_b0 - lap;                          // where the two halves meet on the outside
z_usb   = z_b1 + stack + usb_axis;
ix0 = BOARD[0] - gap;  iy0 = BOARD[1] - gap;
ix1 = BOARD[2] + gap;  iy1 = BOARD[3] + gap;
$fn = 48;
e = 0.01;

echo(str("case: ", ix1 - ix0 + 2 * wall, " x ", iy1 - iy0 + 2 * wall, " x ", z_top, " mm"));

module rounded(x0, y0, x1, y1, r) {
  hull() for (x = [x0 + r, x1 - r], y = [y0 + r, y1 - r]) translate([x, y]) circle(r = r);
}
module inside() { rounded(ix0, iy0, ix1, iy1, corner_r - wall); }
module outside() { rounded(ix0 - wall, iy0 - wall, ix1 + wall, iy1 + wall, corner_r); }

// The outline of a post at one mounting hole: round, and run into the wall or
// the corner when the hole is close to one, so that no thin slot is left.
module post(h, d) {
  wx = (h[0] - ix0 < reach) ? ix0 : (ix1 - h[0] < reach) ? ix1 : undef;
  wy = (h[1] - iy0 < reach) ? iy0 : (iy1 - h[1] < reach) ? iy1 : undef;
  intersection() {
    inside();
    hull() {
      translate(h) circle(d = d);
      if (!is_undef(wx)) translate([wx, h[1]]) circle(d = d);
      if (!is_undef(wy)) translate([h[0], wy]) circle(d = d);
      if (!is_undef(wx) && !is_undef(wy)) translate([wx, wy]) circle(d = d);
    }
  }
}

// ------------------------------------------------------------ the tray
module base() {
  difference() {
    union() {
      difference() {
        union() {
          linear_extrude(z_seam) outside();
          translate([0, 0, z_seam - e]) linear_extrude(lap + e) offset(r = wall / 2 - fit) inside();
        }
        translate([0, 0, floor_t]) linear_extrude(z_b0) inside();
      }
      // what the board rests on
      for (h = HOLES) translate([0, 0, floor_t - e]) linear_extrude(under + e) post(h, post_d + 1);
      // a tab that fills the lid's slot below the switch's plunger
      translate([ix1 + fit, SWITCH_Y - button_w / 2 + fit, z_seam - e])
        cube([wall - fit, button_w - 2 * fit, z_b1 + button_axis - button_h / 2 - z_seam]);
    }
    for (h = HOLES) translate([h[0], h[1], -1]) cylinder(d = screw_d, h = z_b0 + 2);
    for (h = HOLES) translate([h[0], h[1], -e]) cylinder(d1 = head_d, d2 = screw_d, h = (head_d - screw_d) / 2);
  }
}

// ------------------------------------------------------------ the lid
module lid() {
  difference() {
    union() {
      difference() {
        translate([0, 0, z_seam]) linear_extrude(z_top - z_seam) outside();
        translate([0, 0, z_seam - 1]) linear_extrude(z_l0 - z_seam + 1) inside();
        // the tray's lip goes up in here
        translate([0, 0, z_seam - 1]) linear_extrude(lap + 0.2 + 1) offset(r = wall / 2) inside();
      }
      // posts down to the board, clear of the Feather's corner
      for (h = HOLES) translate([0, 0, z_b1]) linear_extrude(z_l0 - z_b1 + e) difference() {
        post(h, post_d);
        offset(delta = 0.7) translate([FEATHER[0], FEATHER[1]]) square([FEATHER[2] - FEATHER[0], FEATHER[3] - FEATHER[1]]);
      }
    }
    for (h = HOLES) translate([h[0], h[1], z_b1 - e]) cylinder(d = pilot_d, h = pilot_depth);
    openings();
    if (label_depth > 0) labels();
  }
}

module openings() {
  slot_h = z_b1 + wire_top - z_seam + 1;
  // wires to the terminals on the top edge
  for (t = TOP_TERMINALS)
    translate([t[0] - wire_side, iy1 - 1, z_seam - 1]) cube([t[1] - t[0] + 2 * wire_side, wall + 2, slot_h]);
  // the on/off switch's plunger. The slot is open at the bottom, because the plunger stands
  // out through the wall and the lid has to come down past it; the tray fills the gap below.
  translate([ix1 - 1, SWITCH_Y - button_w / 2, z_seam - 1])
    cube([wall + 2, button_w, z_b1 + button_axis + button_h / 2 - z_seam + 1]);
  // the lights, which sit on the board just inside the wall
  for (l = LIGHTS) translate([ix1 - 1, l[1] - light_w / 2, z_b1]) cube([wall + 2, light_w, light_h]);
  // the Feather's USB-C socket
  translate([ix0 - wall - 1, USB_Y - usb_w / 2, z_usb - usb_h / 2]) cube([wall + 2, usb_w, usb_h]);
  // slots high in the walls at the power end, to let warm air out
  vz = z_b1 + 9.5;
  for (y = vents_right) translate([ix1 - 1, y - vent_w / 2, vz]) cube([wall + 2, vent_w, z_l0 - 2 - vz]);
  for (x = vents_top) translate([x - vent_w / 2, iy1 - 1, vz]) cube([vent_w, wall + 2, z_l0 - 2 - vz]);
}

module label(s, x, y, turn, align, size = label_size) {
  translate([x, y, z_top - label_depth]) rotate(turn) linear_extrude(label_depth + 1)
    text(s, size = size, font = label_font, halign = align, valign = "center");
}
function mid(t) = (t[0] + t[1]) / 2;
module labels() {
  label("NTC BLOCK", mid(TOP_TERMINALS[0]), iy1 - 2.5, 90, "right");
  label("NTC OIL", mid(TOP_TERMINALS[1]), iy1 - 2.5, 90, "right");
  label("HEATER", mid(TOP_TERMINALS[2]), iy1 - 2.5, 90, "right");
  label("ON / OFF", ix1 - 2.5, SWITCH_Y, 0, "right", light_label);
  for (l = LIGHTS) label(l[2], ix1 - 2.5, l[1], 0, "right", light_label);
  label("USB", ix0 + 2.5, USB_Y, 0, "left");
}

// ------------------------------------------------------------ the board, for pictures and for the fit check
// Everything on the carrier as a box, grown by c on every free side.
module contents(c = 0) {
  color("seagreen") translate([BOARD[0], BOARD[1], z_b0 + e]) cube([BOARD[2] - BOARD[0], BOARD[3] - BOARD[1], pcb_t - 2 * e]);
  color("silver") for (p = PARTS) translate([p[0] - c, p[1] - c, z_b1]) cube([p[2] - p[0] + 2 * c, p[3] - p[1] + 2 * c, p[4] + c]);
  color("silver") for (p = PINS) translate([p[0] - c, p[1] - c, z_b0 - 2.6]) cube([p[2] - p[0] + 2 * c, p[3] - p[1] + 2 * c, 2.6]);
  // the Feather: its card socket underneath, its board, its parts, and the USB-C socket standing proud of its end
  color("royalblue") translate([FEATHER[0] - c, FEATHER[1] - c, z_b1 + stack - module_t - 2.2])
    cube([FEATHER[2] - FEATHER[0] + 2 * c, FEATHER[3] - FEATHER[1] + 2 * c, 2.2 + module_t + feather_top + c]);
  color("silver") translate([USB_MOUTH_X, USB_Y - 4.5, z_b1 + stack]) cube([FEATHER[0] - USB_MOUTH_X + 1, 9, 3.3]);
  // the ADC breakout
  color("royalblue") translate([ADC[0] - c, ADC[1] - c, z_b1 + stack - module_t - 0.5])
    cube([ADC[2] - ADC[0] + 2 * c, ADC[3] - ADC[1] + 2 * c, 0.5 + module_t + adc_top + c]);
}

// Everything that has to pass through a wall: the two plugs' mouldings and the wires.
module plugs() {
  // a USB-C plug pushed home: its moulding stops about 0.5 mm short of the socket's mouth
  translate([USB_MOUTH_X - 0.5 - 40, USB_Y - 12.35 / 2, z_usb - 3.25]) cube([40, 12.35, 6.5]);
  // the switch's plunger, 3.6 x 3.0, from the body's front face out through the wall
  translate([BOARD[2], SWITCH_Y - 1.8, z_b1 + button_axis - 1.5]) cube([8, 3.6, 3.0]);
  // a line of sight from each light out through its hole
  for (l = LIGHTS) translate([l[0], l[1] - 0.8, z_b1 + 0.3]) cube([BOARD[2] - l[0] + 6, 1.6, 2.0]);
  // wires, anywhere from 1.5 to 5.5 mm above the board
  for (t = TOP_TERMINALS, x = t) translate([x - 1.1, BOARD[3] - 1, z_b1 + 1.5]) cube([2.2, 20, 4]);
}

// The pieces case_view.html shows, each one colour, all where they sit when the case is closed.
if (part == "view_pcb") translate([BOARD[0], BOARD[1], z_b0]) cube([BOARD[2] - BOARD[0], BOARD[3] - BOARD[1], pcb_t]);
if (part == "view_parts") {
  for (p = PARTS) translate([p[0], p[1], z_b1]) cube([p[2] - p[0], p[3] - p[1], p[4]]);
  translate([USB_MOUTH_X, USB_Y - 4.47, z_b1 + stack]) cube([FEATHER[0] - USB_MOUTH_X + 6, 8.94, 3.26]);   // the Feather's USB-C socket
}
if (part == "view_modules") {                 // the Feather and the ADC breakout: their boards and what stands on them
  translate([FEATHER[0], FEATHER[1], z_b1 + stack - module_t]) cube([FEATHER[2] - FEATHER[0], FEATHER[3] - FEATHER[1], module_t]);
  translate([FEATHER[0] + 6.9, FEATHER[3] - 11.43 - 7.87 - 3.75, z_b1 + stack]) cube([8, 7.5, feather_top]);       // its battery socket
  translate([FEATHER[0] + 28.4, FEATHER[3] - 11.43 + 0.25 - 5, z_b1 + stack]) cube([10, 10, 1.4]);                 // its processor
  translate([ADC[0], ADC[1], z_b1 + stack - module_t]) cube([ADC[2] - ADC[0], ADC[3] - ADC[1], module_t]);
  translate([ADC[0] + 10.2, ADC[1] + 6.7, z_b1 + stack]) cube([5, 4.4, 1.0]);
  for (x = [0.3, 20.7]) translate([ADC[0] + x, ADC[1] + 5.9, z_b1 + stack]) cube([4.4, 6, adc_top]);
}
if (part == "view_plunger") {                 // the switch's plunger, out: the instrument is off
  translate([BOARD[2], SWITCH_Y - 1.8, z_b1 + button_axis - 1.5]) cube([2.3, 3.6, 3.0]);
  translate([BOARD[2] + 2.3, SWITCH_Y - 1.25, z_b1 + button_axis - 1.0]) cube([2.7, 2.5, 2.0]);
}
module light(name) { for (l = LIGHTS) if (l[2] == name) translate([l[0] - 1.05, l[1] - 0.68, z_b1]) cube([2.1, 1.36, 1.2]); }
if (part == "view_green") { light("POWER"); light("LINK"); }
if (part == "view_yellow") light("HEAT");
if (part == "view_red") light("FAULT");

if (part == "base") base();
if (part == "lid") lid();
if (part == "print") {                       // both halves as they go on the printer's bed
  base();
  translate([0, 2 * iy0 - 2 * wall - 8, z_top]) rotate([180, 0, 0]) lid();
}
if (part == "lid_flat") translate([0, 0, z_top]) rotate([180, 0, 0]) lid();
if (part == "assembly") { color("gainsboro") base(); contents(); color("gainsboro") lid(); }
if (part == "open") { color("gainsboro") base(); contents(); color("gainsboro") translate([0, 0, 34]) lid(); }
if (part == "fit") intersection() { union() { base(); lid(); } contents(0.3); }
if (part == "plugs") intersection() { union() { base(); lid(); } plugs(); }
// The lid comes down from above with the board already in the tray: nothing of it may be under the plunger.
if (part == "lower") intersection() {
  lid();
  translate([BOARD[2], SWITCH_Y - 1.8, z_seam - 1]) cube([8, 3.6, z_b1 + button_axis + 1.5 - z_seam + 1]);
}
