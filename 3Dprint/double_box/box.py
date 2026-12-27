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

perf_foot_w = perf_w + wall_cl + wall_t
perf_foot_h = perf_h + 2 * wall_cl + 2 * wall_t

part = Box(perf_foot_w, perf_foot_h, bottom_tick, align=(Align.CENTER, Align.MIN, Align.MIN))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    #parser.add_argument("-t", "--test", action="store_true", help="Create small pieces for test prints, rather than production ones")
    args = parser.parse_args()

    for p,n in zip([part], ["box"]):
        assert p.is_valid and len(p.solids()) == 1, "bad geometry for " + n
        #if args.test:
        #    p = p & bounding
        export_stl(p, n + ".stl")                        # could be export_step if desired
        print("size for", n, p.bounding_box().size)
