from build123d import *
import argparse

# --- Board & Enclosure Dimensions ---
perf_w, perf_h = 50, 70             # Perfboard size
piboard_w, piboard_h = 56, 85       # Raspberry Pi 5 board size
bottom_tick = 3                     # Floor thickness
wall_t = 3                          # Standard wall thickness
wall_cl = 1                         # Clearance between PCB and standard walls
board_cl = 5                        # Clearance between Pi 5 and perfboard at X=0
inner_box_h = 35                    # Inner wall height above floor
pcb_t = 1.6                         # Standard PCB thickness

# --- Standoff Heights ---
pi_standoff_h = 8.0                 # Tall Pi 5 standoffs (adjustable)
pi_standoff_od = 6.0
pi_screw_d = 2.7                    # M2.5 clearance hole

perf_standoff_h = 0.0               # 0 = use existing hex standoffs on perfboard
perf_screw_d = 2.2                  # M2 clearance hole

# --- RJ12 Front Wall & Mid-Wall Retaining Groove Specs ---
rj_w = 13.5                         # RJ12 width (X) - updated to 13.5 mm
rj_h = 15.8                         # RJ12 height (Z, vertical)
rj_cl = 0.3                         # Fit clearance per side
rj_notch_depth = 1.6                # Retaining notch depth into thickened wall
rj_groove_thick = 2.2               # Thickness (along Y) of the jack flange/lip that sits in the groove
rj_wall_t = 5.0                     # Thickened front wall around RJ12 sockets
rj_wall_center_dist = 9.0           # Perfboard front edge to wall centerline
rj_edge_offset = 2.0                # Distance from outer perfboard edge (+X) to nearest RJ12
rj_spacing = 4.0                    # Edge-to-edge gap between the two RJ12 jacks
rj_z_bottom = bottom_tick + 6.0     # Height of RJ12 bottom above floor

# --- Derived Footprint Dimensions ---
perf_front_gap = rj_wall_center_dist - wall_t / 2   # 7.5 mm inner gap in front of perfboard
perf_foot_w = board_cl + perf_w + wall_cl
perf_foot_h = perf_front_gap + perf_h + wall_cl

piboard_foot_w = piboard_w + wall_cl
piboard_foot_h = piboard_h + 2 * wall_cl

box_h = inner_box_h + bottom_tick
extra_t = rj_wall_t - wall_t

# 1. Clean 2D inner cavity footprint (with thickened front wall on perfboard side built in)
inner_sk = (
    Rectangle(perf_foot_w, perf_foot_h, align=(Align.MIN, Align.MAX))
    + Pos(-piboard_foot_w, 0) * Rectangle(piboard_foot_w, piboard_foot_h, align=(Align.MIN, Align.MAX))
    - Pos(board_cl - 2.0, 0) * Rectangle(perf_foot_w - (board_cl - 2.0), extra_t, align=(Align.MIN, Align.MAX))
)

# 2. Outer footprint offset by wall_t from the base L-shape
base_inner_sk = (
    Rectangle(perf_foot_w, perf_foot_h, align=(Align.MIN, Align.MAX))
    + Pos(-piboard_foot_w, 0) * Rectangle(piboard_foot_w, piboard_foot_h, align=(Align.MIN, Align.MAX))
)
outer_sk = offset(base_inner_sk, wall_t, kind=Kind.INTERSECTION)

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

# 6. Cut RJ12 Enclosed Retaining Grooves in the Thickened Front Wall
# Wall spans Y = -extra_t (inner face) to Y = +wall_t (outer face); center is at Y = (wall_t - extra_t) / 2
perf_x_right = board_cl + perf_w
rj1_x_center = perf_x_right - rj_edge_offset - rj_w / 2
rj2_x_center = rj1_x_center - rj_w - rj_spacing
rj_z_center = rj_z_bottom + rj_h / 2
rj_wall_y_mid = (wall_t - extra_t) / 2

for rx in (rj1_x_center, rj2_x_center):
    # Main through-hole for jack body
    through_cut = Pos(rx, rj_wall_y_mid, rj_z_center) * Box(
        rj_w + 2 * rj_cl, rj_wall_t + 4.0, rj_h + 2 * rj_cl,
        align=(Align.CENTER, Align.CENTER, Align.CENTER)
    )
    # Enclosed mid-wall groove (1.6 mm deep around perimeter) resisting BOTH push & pull
    flange_w = rj_w + 2 * rj_notch_depth + 2 * rj_cl
    flange_h = rj_h + 2 * rj_notch_depth + 2 * rj_cl
    groove_cut = Pos(rx, rj_wall_y_mid, rj_z_center) * Box(
        flange_w, rj_groove_thick, flange_h,
        align=(Align.CENTER, Align.CENTER, Align.CENTER)
    )
    part = part - through_cut - groove_cut

# 7. Perfboard M2 Mounting Holes (existing hex standoffs sit directly on floor)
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
    part = part - hole

# 8. Raspberry Pi 5 Standoffs (Rotated 180 degrees)
pi_x0 = -piboard_foot_w + wall_cl
pi_y0 = -wall_cl - piboard_h
pi_z_top = bottom_tick + pi_standoff_h + pcb_t

pi_holes = [
    (pi_x0 + 3.5,  pi_y0 + 23.5),
    (pi_x0 + 52.5, pi_y0 + 23.5),
    (pi_x0 + 3.5,  pi_y0 + 81.5),
    (pi_x0 + 52.5, pi_y0 + 81.5),
]

for x, y in pi_holes:
    boss = Pos(x, y, bottom_tick) * Cylinder(
        radius=pi_standoff_od / 2, height=pi_standoff_h, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    hole = Pos(x, y, 0) * Cylinder(
        radius=pi_screw_d / 2, height=bottom_tick + pi_standoff_h + 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    part = part + boss - hole

# 9. Raspberry Pi 5 Port Cutouts (180-degree rotated orientation)
port_cl = 0.6

# 9a. Outer Left Wall (-X): USB-C Power + 2x micro-HDMI (no round button hole here)
pi_y_front = pi_y0 + piboard_h
left_wall_x = -piboard_foot_w - wall_t / 2

# USB-C Power (11.2 mm from front edge)
part -= Pos(left_wall_x, pi_y_front - 11.2, pi_z_top + 1.6) * Box(
    wall_t + 4, 9.0 + 2 * port_cl, 3.2 + 2 * port_cl, align=(Align.CENTER, Align.CENTER, Align.CENTER)
)
# micro-HDMI 0 (25.8 mm from front edge)
part -= Pos(left_wall_x, pi_y_front - 25.8, pi_z_top + 1.5) * Box(
    wall_t + 4, 6.5 + 2 * port_cl, 3.0 + 2 * port_cl, align=(Align.CENTER, Align.CENTER, Align.CENTER)
)
# micro-HDMI 1 (39.2 mm from front edge)
part -= Pos(left_wall_x, pi_y_front - 39.2, pi_z_top + 1.5) * Box(
    wall_t + 4, 6.5 + 2 * port_cl, 3.0 + 2 * port_cl, align=(Align.CENTER, Align.CENTER, Align.CENTER)
)

# 9b. Back Wall (-Y): Ethernet on RIGHT (+X side of Pi), Dual USB 3.0 center, Dual USB 2.0 LEFT
back_wall_y = -piboard_foot_h - wall_t / 2

# Ethernet (10.2 mm from right edge of Pi = pi_x0 + 10.2)
part -= Pos(pi_x0 + 10.2, back_wall_y, pi_z_top + 6.75) * Box(
    16.0 + 2 * port_cl, wall_t + 4, 13.5 + 2 * port_cl, align=(Align.CENTER, Align.CENTER, Align.CENTER)
)
# Dual USB 3.0 (29.1 mm from right edge of Pi = pi_x0 + 29.1)
part -= Pos(pi_x0 + 29.1, back_wall_y, pi_z_top + 8.0) * Box(
    14.5 + 2 * port_cl, wall_t + 4, 16.0 + 2 * port_cl, align=(Align.CENTER, Align.CENTER, Align.CENTER)
)
# Dual USB 2.0 (47.0 mm from right edge of Pi = pi_x0 + 47.0)
part -= Pos(pi_x0 + 47.0, back_wall_y, pi_z_top + 8.0) * Box(
    14.5 + 2 * port_cl, wall_t + 4, 16.0 + 2 * port_cl, align=(Align.CENTER, Align.CENTER, Align.CENTER)
)

# 9c. Front Wall (Y = 0): Large access opening for microSD card AND power/reset button
front_wall_y = wall_t / 2
part -= Pos(pi_x0 + 24.0, front_wall_y, pi_z_top - 1.0) * Box(
    38.0, wall_t + 4, 12.0, align=(Align.CENTER, Align.CENTER, Align.CENTER)
)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    #parser.add_argument("-t", "--test", action="store_true", help="Create small pieces for test prints, rather than production ones")
    parser.add_argument("-f", "--force", action="store_true", help="Create small pieces for test prints, rather than production ones")
    args = parser.parse_args()

    for p,n in zip([part], ["box"]):
        if not args.force:
            assert p.is_valid and len(p.solids()) == 1, "bad geometry for " + n
        #if args.test:
        #    p = p & bounding
        export_stl(p, n + ".stl")                        # could be export_step if desired
        print("size for", n, p.bounding_box().size)

