"""Slide-on bracket: aluminium box below, Pi/Pico box above. Units: mm.
XY is the top-view profile; Z is the sliding direction."""
from build123d import *
from math import isclose
import argparse

bottom_tick = 3

# Perfboard size
perf_w, perf_h = 50, 70

part = Box(perf_w, perf_h, bottom_tick, align=(Align.CENTER, Align.MIN, Align.MIN))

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
