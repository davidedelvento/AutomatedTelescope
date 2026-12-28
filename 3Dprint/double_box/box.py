"""Slide-on bracket: aluminium box below, Pi/Pico box above. Units: mm.
XY is the top-view profile; Z is the sliding direction."""
from build123d import *
from math import isclose
import argparse

perf_w, perf_h = 50, 70             # Perfboard size
piboard_w, piboard_h = 56, 85       # Raspberry Pi 5 board size
bottom_tick = 3                     # Thickness of the bottom of the box
wall_t = 3                          # Thickness of the walls of the box
wall_cl = 1                         # Distance from the walls of the box
board_cl = 5                        # Distance from the two boards
inner_box_h = 35                    # Inner height

perf_foot_w = perf_w + wall_cl + board_cl
perf_foot_h = perf_h + 2 * wall_cl

piboard_foot_w = piboard_w + wall_cl
piboard_foot_h = piboard_h + 2 * wall_cl

box_h = inner_box_h + 2 * bottom_tick

# bottom
part = Box(perf_foot_w, perf_foot_h, bottom_tick, align=(Align.MIN, Align.MAX, Align.MIN))
part += Pos(- piboard_foot_w, 0, 0) * Box(piboard_foot_w, piboard_foot_h, bottom_tick, align=(Align.MIN, Align.MAX, Align.MIN))

# Left wall
part += Pos(perf_foot_w, 0, 0) * Box(wall_t, perf_foot_h, box_h, align=(Align.MIN, Align.MAX, Align.MIN))

# Right wall
part += Pos(-piboard_foot_w, 0, 0) * Box(wall_t, piboard_foot_h, box_h, align=(Align.MAX, Align.MAX, Align.MIN))

# Bottom wall
part += Pos(perf_foot_w + wall_t, 0, 0) * Box(piboard_foot_w + perf_foot_w + 2 * wall_t, wall_t, box_h, align=(Align.MAX, Align.MIN, Align.MIN))

# Top wall, perfboard size
part += Pos(perf_foot_w + wall_t, -perf_foot_h, 0) * Box(perf_foot_w, wall_t, box_h, align=(Align.MAX, Align.MAX, Align.MIN))

# Top wall, Pi Board size
part += Pos(0, -piboard_foot_h, 0) * Box(piboard_foot_w + wall_t, wall_t, box_h, align=(Align.MAX, Align.MAX, Align.MIN))

# All inside corners (both floor-to-wall seams and vertical inside wall corners)
inside_edges = part.edges().filter_by(Convexity.CONCAVE)

# Only vertical outside corners (excludes top rim and bottom base edges)
outside_vertical_edges = part.edges().filter_by(Axis.Z).filter_by(Convexity.CONVEX)

# Apply fillets (keep radii smaller than wall_t = 3)
part = fillet(inside_edges, radius=1.0)
part = fillet(outside_vertical_edges, radius=2.0)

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
