from build123d import *
import math
import argparse

# test prints:
#   1. DONE  Thin wall at USB-C / micro-HDMI
#   2. DONE  Counterbores / nut pockets: print without supports
#   3. DONE  RJ12 opening and corner radius
#   4. DONE  Ethernet / USB-A wall: fit and strength of the two posts
#   5. DONE  Lid screw (on the Ethernet / USB piece): nut slot fit and screw

# --- Board & Enclosure Dimensions ---
perf_w, perf_h = 50, 70             # Perfboard size
piboard_w, piboard_h = 56, 85       # Raspberry Pi 5 board size
bottom_tick = 3                     # Floor thickness
wall_t = 3                          # Standard wall thickness
wall_cl = 1                         # Clearance between PCB and standard walls
board_cl = 5                        # Clearance between Pi 5 and perfboard at X=0
perf_left_extra = 4.0               # clearance for vertical PCB holding the RJ12s
inner_box_h = 37                    # Inner wall height above floor
pcb_t = 1.6                         # Standard PCB thickness

# --- Standoff & Fastener Hardware Specs ---
pi_standoff_h = 12.0                # Tall Pi 5 standoffs
pi_standoff_od = 6.5                # Outer diameter (thickened slightly for 2.85 mm bore)
pi_screw_d = 2.85                   # M2.5 clearance hole (2.8 - 2.9 mm)
pi_nut_flats = 5.0                  # M2.5 hex nut width across flats
pi_nut_cl = 0.2                     # Across-flats printing clearance
pi_nut_depth = 1.9 + 0.15           # 1.9 mm nut thickness + 0.15 mm depth clearance = 2.05 mm

perf_standoff_h = 0.0               # 0 = use existing hex standoffs on perfboard
perf_screw_d = 2.2                  # M2 clearance hole
perf_cbore_d = 4.0                  # Cylindrical counterbore diameter
perf_cbore_depth = 2.0              # Cylindrical counterbore depth from Z = 0

# --- RJ12 Front Wall & Top-Entry Retaining Slot Specs ---
rj_w = 13.5                         # RJ12 body width (X)
rj_h = 15.8                         # RJ12 body height (Z, vertical)
rj_cl = 0.3                         # Fit clearance per side
rj_notch_depth = 1.6                # Left/right retaining notch depth into wall
rj_groove_thick = 2.2               # Slot thickness along Y (leaves solid front AND back retaining lips)
rj_wall_t = 7.0                     # Thickened front wall around RJ12 sockets (grows inward)
rj_bulge = 2.0                      # Extra outward thickness, only on the divider between the RJ12s
rj_wall_center_dist = 9.0           # Perfboard front edge to wall centerline
rj_edge_offset = 1.95               # Distance from outer perfboard edge (+X) to nearest RJ12 body
rj_spacing = 4.6                    # Edge-to-edge distance between the two RJ12 bodies
rj_z_bottom = bottom_tick + 12.0    # Bottom of RJ12 at 12.0 mm above the INNER floor

rj_fillet = 0.5                     # Bottom corner radius of RJ12 openings (check in test print)
rj_ramp_len = 10.0                  # Length of the ramp from regular to thickened front wall

# --- Thin wall at USB-C / micro-HDMI ---
pi_wall_t = 1.0                     # Wall thickness at these connectors
pi_wall_gap = 0.2                   # Gap between that wall and the Pi board edge
plug_recess_w = 42.0                # Outer recess length (Y), clears all three plugs
plug_recess_h = 10.0                # Outer recess height (Z)

# --- Openings at Ethernet / USB-A, thin wall at USB-A only ---
pi_back_wall_t = 1.8                # Wall thickness at the USB-A connectors
eth_cut_w = 16.4                    # Ethernet: 16.0 jack + 0.2 per side
eth_cut_h = 13.5                    # Ethernet opening height
eth_drop = 0.0                      # Ethernet opening bottom below the Pi board top
usb_cut_w = 13.6                    # USB-A: 13.3 stack + 0.15 per side
usb_cut_h = 14.5                    # USB-A opening height
usb_z_off = 1.3                     # USB-A opening bottom above the Pi board top
net_fillet = 0.5                    # Bottom corner radius of Ethernet / USB-A openings

# --- Wider back section on the Pi side, for the back-right lid screw ---
pi_back_extra = 3.5                 # How far that wall moves out
pi_back_len = 12.0                  # Full-width length, measured from the back wall
pi_back_ramp = 10.0                 # Ramp back to the regular width

# --- Derived Footprint Dimensions ---
perf_front_gap = rj_wall_center_dist - wall_t / 2   # 7.5 mm inner gap in front of perfboard
perf_foot_w = board_cl + perf_w + wall_cl + perf_left_extra
perf_foot_h = perf_front_gap + perf_h + wall_cl

piboard_foot_w = piboard_w + wall_cl
piboard_foot_h = piboard_h + 2 * wall_cl

box_h = inner_box_h + bottom_tick
extra_t = rj_wall_t - wall_t

pi_back_sk = make_face(Polyline(
    (-piboard_foot_w + 1, -piboard_foot_h),
    (-piboard_foot_w + 1, -piboard_foot_h + pi_back_len + pi_back_ramp),
    (-piboard_foot_w, -piboard_foot_h + pi_back_len + pi_back_ramp),
    (-piboard_foot_w - pi_back_extra, -piboard_foot_h + pi_back_len),
    (-piboard_foot_w - pi_back_extra, -piboard_foot_h),
    close=True))

# 1. Clean 2D inner cavity footprint (with thickened front wall on perfboard side built in)
inner_sk = (
    Rectangle(perf_foot_w, perf_foot_h, align=(Align.MIN, Align.MAX))
    + Pos(-piboard_foot_w, 0) * Rectangle(piboard_foot_w, piboard_foot_h, align=(Align.MIN, Align.MAX))
    - Polygon(
        (board_cl - 2.0, 0), (board_cl - 2.0 + rj_ramp_len, -extra_t),
        (perf_foot_w, -extra_t), (perf_foot_w, 0),
        align=None,
    )
)

# 2. Outer footprint offset by wall_t from the base L-shape
base_inner_sk = (
    Rectangle(perf_foot_w, perf_foot_h, align=(Align.MIN, Align.MAX))
    + Pos(-piboard_foot_w, 0) * Rectangle(piboard_foot_w, piboard_foot_h, align=(Align.MIN, Align.MAX))
)
base_inner_sk += pi_back_sk
inner_sk += pi_back_sk
outer_sk = offset(base_inner_sk.face().clean() if len(base_inner_sk.faces()) == 1 else base_inner_sk.clean(), wall_t, kind=Kind.INTERSECTION)

# 3. Fillet 2D vertices before extruding
inner_sk = fillet(inner_sk.vertices(), radius=1.0)
outer_sk = fillet(outer_sk.vertices(), radius=2.0)

# 4. Extrude floor and walls cleanly
floor = extrude(outer_sk, bottom_tick)
walls = extrude(outer_sk - inner_sk, box_h - bottom_tick)
part = floor + Pos(0, 0, bottom_tick) * walls

# 5. Fillet the internal floor-to-wall perimeter loop
floor_edges = part.edges().filter_by(lambda e: abs(e.center().Z - bottom_tick) < 1e-4)
part = fillet(floor_edges, radius=1.0)

def round_bottom(cutter, axis, r):
    """Fillet the two lower edges of a box cutter that run through the wall."""
    edges = cutter.edges().filter_by(axis).group_by(Axis.Z)[0]
    return fillet(edges, radius=r)

# 6. Cut RJ12 Sockets: Window Through Wall + Enclosed Side Retaining Grooves
perf_x_right = board_cl + perf_w
rj1_x_center = perf_x_right - rj_edge_offset - rj_w / 2
rj2_x_center = rj1_x_center - rj_w - rj_spacing
rj_wall_y_mid = (wall_t + rj_bulge - extra_t) / 2   # groove centerline, Y = 0.5 as before

# 6-pre. Outer bulge on the divider, from the bottom of the box to the top
part += Pos((rj1_x_center + rj2_x_center) / 2, wall_t, 0) * Box(
    rj_spacing - 2 * rj_cl, rj_bulge, box_h,
    align=(Align.CENTER, Align.MIN, Align.MIN)
)

for rx in (rj1_x_center, rj2_x_center):
    # 6a. Window completely through the wall for the RJ12 body (13.5 x 15.8 mm + clearance)
    through_cut = round_bottom(Pos(rx, rj_wall_y_mid, rj_z_bottom) * Box(
        rj_w + 2 * rj_cl, rj_wall_t + rj_bulge + 4.0, rj_h + 2 * rj_cl,
        align=(Align.CENTER, Align.CENTER, Align.MIN)
    ), Axis.Y, rj_fillet)
    # 6b. Side retaining groove, same height as the window, centered at the same Y as before (1.6 mm deep on left/right sides)
    slot_w = rj_w + 2 * (rj_notch_depth + rj_cl)
    slot_h = rj_h + 2 * rj_cl
    slot_cut = Pos(rx, rj_wall_y_mid, rj_z_bottom) * Box(
        slot_w, rj_groove_thick, slot_h,
        align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    part = part - through_cut - slot_cut

# 7. USB cable Cutout on Top Wall of Perfboard Side (15 mm from inner floor, 5 mm from Pi 5 side)
cut_w, cut_h = 25.0, 15.0
cut_x_left = 5.0 + wall_t
cut_z_bottom = bottom_tick + 15.0
perf_top_wall_y = -perf_foot_h - wall_t / 2

part -= round_bottom(Pos(cut_x_left, perf_top_wall_y, cut_z_bottom) * Box(
    cut_w, wall_t + 4.0, cut_h,
    align=(Align.MIN, Align.CENTER, Align.MIN)
), Axis.Y, 3.0)

# 8. Perfboard M2 Mounting Holes + 4.0 x 2.0 mm Cylindrical Counterbores
perf_x0 = board_cl
perf_y0 = -perf_front_gap - perf_h
px_off = (perf_w - 46.6) / 2
py_off = (perf_h - 66.1) / 2
perf_holes = [
    (perf_x0 + px_off,          perf_y0 + py_off),
    (perf_x0 + perf_w - px_off, perf_y0 + py_off),
    (perf_x0 + px_off,          perf_y0 + perf_h - py_off),
    (perf_x0 + perf_w - px_off, perf_y0 + perf_h - py_off),
]

for x, y in perf_holes:
    hole = Pos(x, y, 0) * Cylinder(
        radius=perf_screw_d / 2, height=bottom_tick + 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    cbore = Pos(x, y, 0) * Cylinder(
        radius=perf_cbore_d / 2, height=perf_cbore_depth, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    part = part - hole - cbore

# 9. Raspberry Pi 5 Standoffs + Bottom Hex Nut Pockets (Rotated 180 degrees)
pi_x0 = -piboard_foot_w + wall_cl
pi_y0 = -wall_cl - piboard_h
pi_z_top = bottom_tick + pi_standoff_h + pcb_t

pi_holes = [
    (pi_x0 + 3.5,  pi_y0 + 23.5),
    (pi_x0 + 52.5, pi_y0 + 23.5),
    (pi_x0 + 3.5,  pi_y0 + 81.5),
    (pi_x0 + 52.5, pi_y0 + 81.5),
]

nut_circumradius = (pi_nut_flats + pi_nut_cl) / math.sqrt(3)
hex_sk = RegularPolygon(radius=nut_circumradius, side_count=6)
hex_pocket_solid = extrude(hex_sk, pi_nut_depth)

for x, y in pi_holes:
    boss = Pos(x, y, bottom_tick) * Cylinder(
        radius=pi_standoff_od / 2, height=pi_standoff_h, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    hole = Pos(x, y, 0) * Cylinder(
        radius=pi_screw_d / 2, height=bottom_tick + pi_standoff_h + 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    nut_pocket = Pos(x, y, 0) * hex_pocket_solid
    part = part + boss - hole - nut_pocket

# 10. Raspberry Pi 5 Port Cutouts (180-degree rotated orientation)
port_cl = 0.6

# 10a. Outer Right Wall (-X): USB-C Power + 2x micro-HDMI
pi_y_front = pi_y0 + piboard_h
left_wall_x = -piboard_foot_w - wall_t / 2

# Local inward step, then an outer recess leaving pi_wall_t of material
thin_inner_x = pi_x0 - pi_wall_gap
thin_outer_x = thin_inner_x - pi_wall_t
recess_y_mid = pi_y_front - 24.5
part += Pos(-piboard_foot_w, recess_y_mid, bottom_tick) * Box(
    thin_inner_x + piboard_foot_w, plug_recess_w + 4.0, box_h - bottom_tick,
    align=(Align.MIN, Align.CENTER, Align.MIN)
)
part -= round_bottom(Pos(thin_outer_x, recess_y_mid, pi_z_top + 1.6) * Box(
    wall_t + 4, plug_recess_w, plug_recess_h,
    align=(Align.MAX, Align.CENTER, Align.CENTER)
), Axis.X, 1.0)

# USB-C Power (11.2 mm from front edge)
part -= round_bottom(Pos(left_wall_x, pi_y_front - 11.2, pi_z_top + 1.6) * Box(
    wall_t + 4, 9.0 + 2 * port_cl, 3.2 + 2 * port_cl, align=(Align.CENTER, Align.CENTER, Align.CENTER)
), Axis.X, 1.0)
# micro-HDMI 0 (25.8 mm from front edge)
part -= round_bottom(Pos(left_wall_x, pi_y_front - 25.8, pi_z_top + 1.65) * Box(
    wall_t + 4, 6.5 + 2 * port_cl, 3.3 + 2 * port_cl, align=(Align.CENTER, Align.CENTER, Align.CENTER)
), Axis.X, 1.0)
# micro-HDMI 1 (39.2 mm from front edge)
part -= round_bottom(Pos(left_wall_x, pi_y_front - 39.2, pi_z_top + 1.65) * Box(
    wall_t + 4, 6.5 + 2 * port_cl, 3.3 + 2 * port_cl, align=(Align.CENTER, Align.CENTER, Align.CENTER)
), Axis.X, 1.0)

# 10b. Back Wall (-Y): Ethernet on RIGHT (+X side of Pi), Dual USB 3.0 center, Dual USB 2.0 LEFT
back_wall_y = -piboard_foot_h - wall_t / 2

# Shallow step on the outside face, leaving pi_back_wall_t of material
step_x0, step_x1 = pi_x0 + 29.1 - usb_cut_w / 2 - 1.0, pi_x0 + 54.7   # USB-A only
step_z0, step_z1 = pi_z_top - 1.6, pi_z_top + 17.6
part -= round_bottom(Pos(step_x0, -piboard_foot_h - pi_back_wall_t, step_z0) * Box(
    step_x1 - step_x0, wall_t + 4, step_z1 - step_z0,
    align=(Align.MIN, Align.MAX, Align.MIN)
), Axis.Y, 1.0)

# Ethernet (10.2 mm from right edge of Pi = pi_x0 + 10.2)
part -= round_bottom(Pos(pi_x0 + 10.2, back_wall_y, pi_z_top - eth_drop) * Box(
    eth_cut_w, wall_t + 4, eth_cut_h, align=(Align.CENTER, Align.CENTER, Align.MIN)
), Axis.Y, net_fillet)
# Dual USB 3.0 (29.1 mm from right edge of Pi = pi_x0 + 29.1)
part -= round_bottom(Pos(pi_x0 + 29.1, back_wall_y, pi_z_top + usb_z_off) * Box(
    usb_cut_w, wall_t + 4, usb_cut_h, align=(Align.CENTER, Align.CENTER, Align.MIN)
), Axis.Y, net_fillet)
# Dual USB 2.0 (47.0 mm from right edge of Pi = pi_x0 + 47.0)
part -= round_bottom(Pos(pi_x0 + 47.0, back_wall_y, pi_z_top + usb_z_off) * Box(
    usb_cut_w, wall_t + 4, usb_cut_h, align=(Align.CENTER, Align.CENTER, Align.MIN)
), Axis.Y, net_fillet)

# 10c. Front Wall (Y = 0): Large access opening for microSD card AND power/reset button
front_wall_y = wall_t / 2
uSD_cut_w, uSD_cut_h, = 30, 18
part -= round_bottom(Pos(pi_x0 + 28.0, front_wall_y, bottom_tick) * Box(
    uSD_cut_w, wall_t + 4, uSD_cut_h, align=(Align.CENTER, Align.CENTER, Align.MIN)
), Axis.Y, 3.0)

# 11. Open every port up to the rim: the lid's tongues will fill these notches
lid_t = 3.0                          # Lid thickness
lid_cl = 0.2                         # Fit clearance per side for tongues and screw pads
tongue_cutters = []

def notch(x0, x1, y0, y1, z0):
    """Everything above z0 within the given X / Y limits."""
    # Remember a slightly smaller copy: it becomes the matching tongue on the lid
    tongue_cutters.append(Pos(x0 + lid_cl, y0 + lid_cl, z0) * Box(
        x1 - x0 - 2 * lid_cl, y1 - y0 - 2 * lid_cl, box_h - z0 + 1.0, align=(Align.MIN, Align.MIN, Align.MIN)))
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, box_h - z0 + 1.0, align=(Align.MIN, Align.MIN, Align.MIN))

rj_top = rj_z_bottom + rj_h + 2 * rj_cl
usbc_top = pi_z_top + 3.8
eth_top = pi_z_top - eth_drop + eth_cut_h
usb_top = pi_z_top + usb_z_off + usb_cut_h
usd_top = bottom_tick + uSD_cut_h
cable_top = cut_z_bottom + cut_h
back_y0, back_y1 = -piboard_foot_h - wall_t - 1, -piboard_foot_h + 1
eth_x0 = pi_x0 + 10.2 - eth_cut_w / 2

notches = [
    # USB-C + micro-HDMI (as wide as the outer recess)
    notch(-piboard_foot_w - wall_t - 1, thin_inner_x + 1,
          recess_y_mid - plug_recess_w / 2, recess_y_mid + plug_recess_w / 2, usbc_top),
    # Ethernet + both USB-A, with a stepped lower edge
    notch(eth_x0, eth_x0 + eth_cut_w, back_y0, back_y1, eth_top),
    notch(eth_x0, step_x1, back_y0, back_y1, usb_top),
    # microSD / button, and USB cable
    notch(pi_x0 + 28.0 - uSD_cut_w / 2, pi_x0 + 28.0 + uSD_cut_w / 2, -1, wall_t + 1, usd_top),
    notch(cut_x_left, cut_x_left + cut_w, perf_top_wall_y - wall_t, perf_top_wall_y + wall_t, cable_top),
]
# RJ12 sockets: window through the wall, plus the side grooves
for rx in (rj1_x_center, rj2_x_center):
    half_w = rj_w / 2 + rj_cl
    notches.append(notch(rx - half_w, rx + half_w, -extra_t - 1, wall_t + rj_bulge + 1, rj_top))
    notches.append(notch(rx - slot_w / 2, rx + slot_w / 2,
                         rj_wall_y_mid - rj_groove_thick / 2, rj_wall_y_mid + rj_groove_thick / 2, rj_top))

full_walls = part                    # walls before notching: the source of the lid tongues
for n in notches:
    part -= n

# 12. Lid screws, all inside the outline: captive M2.5 nut slid in from the inner face
screw_top = box_h - 2.0              # The lid has a 2 mm pad here, so it is 5 mm thick
screw_nut_top = screw_top - 4.0      # 4 mm of material above the nut
screw_slot_w, screw_slot_h = 5.2, 2.4
screw_tip_room = 3.0                 # Screw hole depth below the slot
screw_pad_r = 3.5                    # Lid pad radius
boss_depth = 3.8                     # Corner boss depth (the perfboard is 4 mm from that wall)

def nut_and_screw(x, y, angle, reach):
    """Cutter for a screw at (x, y). The slot opens along `angle`, `reach` mm long."""
    nut_r = screw_slot_w / math.sqrt(3)
    hex_end = RegularPolygon(radius=nut_r, side_count=6, major_radius=True)
    run = Pos(reach / 2, 0, 0) * Rectangle(reach, screw_slot_w)
    slot = Pos(0, 0, screw_nut_top - screw_slot_h) * extrude(hex_end + run, screw_slot_h)
    hole_z = screw_nut_top - screw_slot_h - screw_tip_room
    hole = Pos(0, 0, hole_z) * Cylinder(pi_screw_d / 2, screw_top - hole_z, align=(Align.CENTER, Align.CENTER, Align.MIN))
    pad = Pos(0, 0, screw_top) * Cylinder(screw_pad_r, box_h - screw_top + 1, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return Pos(x, y, 0) * Rot(0, 0, angle) * (slot + hole + pad)

boss_low = screw_top - 10.0

def corner_boss(face_x, y, inward):
    """Boss on the side wall at face_x, pointing inward (+1 = +X, -1 = -X), 45 degree underside."""
    back, tip = face_x - inward, face_x + inward * boss_depth
    profile = make_face(Polyline(
        (back, 0, box_h), (tip, 0, box_h), (tip, 0, boss_low),
        (face_x, 0, boss_low - boss_depth), (back, 0, boss_low - boss_depth), close=True))
    return Pos(0, y, 0) * extrude(profile, amount=4.5, both=True, dir=(0, 1, 0))

pi_back_x = -piboard_foot_w - pi_back_extra
part += corner_boss(perf_foot_w, -perf_foot_h + 3.5, -1)          # back-left
part += corner_boss(pi_back_x, -piboard_foot_h + 3.5, +1)         # back-right

# Front-middle needs no boss: it sits in the thickened wall
screws = [
    (perf_foot_w - 1.2, -perf_foot_h + 4.0, 180, boss_depth),   # back-left
    (15.0, -1.5, -90, extra_t),                                 # front-middle
    (pi_back_x + 1.2, -piboard_foot_h + 4.0, 0, boss_depth),    # back-right
]
for sx, sy, ang, reach in screws:
    part -= nut_and_screw(sx, sy, ang, reach)

# 13. Lid: flat top, one tongue per notch, screw pads with counterbores
lid_pad_cl = 0.3                     # Fit clearance per side for the round screw pads
rj_tongue_extra = 0.3                # RJ12 tongues reach this far below their notch (0.3 gap left)
lid_cbore_d, lid_cbore_h = 5.0, 2.9  # For M2.5 socket heads (4.5 x 2.7 mm)

lid = Pos(0, 0, box_h) * extrude(outer_sk, lid_t)
# Cover the outer bulge between the RJ12s
lid += Pos((rj1_x_center + rj2_x_center) / 2, wall_t - 0.5, box_h) * Box(
    rj_spacing - 2 * rj_cl, rj_bulge + 0.5, lid_t, align=(Align.CENTER, Align.MIN, Align.MIN))
for t in tongue_cutters:
    tongue = full_walls & t
    lid += tongue
    if abs(t.bounding_box().min.Z - rj_top) < 1e-3:          # RJ12 tongues only
        lid += Pos(0, 0, -rj_tongue_extra) * tongue
for sx, sy, ang, reach in screws:
    lid += Pos(sx, sy, screw_top) * Cylinder(
        screw_pad_r - lid_pad_cl, box_h - screw_top, align=(Align.CENTER, Align.CENTER, Align.MIN))
for sx, sy, ang, reach in screws:
    lid -= Pos(sx, sy, screw_top - 1) * Cylinder(
        pi_screw_d / 2, lid_t + 5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    lid -= Pos(sx, sy, box_h + lid_t - lid_cbore_h) * Cylinder(
        lid_cbore_d / 2, lid_cbore_h + 1, align=(Align.CENTER, Align.CENTER, Align.MIN))

# Upside down with the top face on the print bed
lid_print = Pos(0, 0, box_h + lid_t) * Rot(180, 0, 0) * lid

def region(x0, x1, y0, y1, z1):
    """Block from the underside of the floor up to z1, used to cut test pieces."""
    return Pos(x0, y0, 0) * Box(x1 - x0, y1 - y0, z1, align=(Align.MIN, Align.MIN, Align.MIN))

def test_pieces():
    """Small pieces of the real model, open at the top so that parts can drop in."""
    # USB-C / micro-HDMI wall + the Pi standoff next to USB-C, cut at the port tops
    usbc = part & region(-piboard_foot_w - wall_t, pi_x0 + 8, pi_y_front - 46.5, wall_t,
                         pi_z_top + 3.8)

    # Ethernet / USB-A wall, cut at the USB tops, with Ethernet opened upward as well
    top = pi_z_top + usb_z_off + usb_cut_h
    net = part & region(pi_x0, pi_x0 + piboard_w, -piboard_foot_h - wall_t, -piboard_foot_h + 5, top)
    net -= Pos(pi_x0 + 10.2, back_wall_y, pi_z_top + 6.75) * Box(
        eth_cut_w, wall_t + 4, top, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )

    # One RJ12 + divider + the perfboard hole next to it, cut at the opening tops
    rj = part & region((rj1_x_center + rj2_x_center) / 2 - 4, perf_foot_w + wall_t,
                       -15, wall_t + rj_bulge, rj_z_bottom + rj_h + 2 * rj_cl)

    # Both Pi standoffs at this end, on narrow floor strips, to check board-to-port alignment
    pi_hole_y = pi_y0 + 23.5
    for hx in (pi_x0 + 3.5, pi_x0 + 52.5):
        net += part & region(max(hx - 4, pi_x0), min(hx + 4, pi_x0 + piboard_w), -piboard_foot_h + 4, pi_hole_y + 4.5, bottom_tick + pi_standoff_h)

    # The neighbouring back-right corner with its lid screw, part of the same piece
    net += part & region(pi_back_x - wall_t, pi_x0, -piboard_foot_h - wall_t, -piboard_foot_h + 8, screw_top)

    return {"test_usbc_hdmi": usbc, "test_eth_usb": net, "test_rj12": rj}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-t", "--test", action="store_true", help="Export small pieces for test prints instead of the box and lid")
    parser.add_argument("-f", "--force", action="store_true", help="Export even if the geometry check fails")
    args = parser.parse_args()

    pieces = test_pieces() if args.test else {"box": part, "lid": lid_print}
    for n, p in pieces.items():
        if not args.force:
            assert p.is_valid and len(p.solids()) == 1, "bad geometry for " + n
        export_stl(p, n + ".stl")                        # could be export_step if desired
        print("size for", n, p.bounding_box().size)
