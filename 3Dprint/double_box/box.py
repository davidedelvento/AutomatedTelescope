from build123d import *
import argparse

perf_w, perf_h = 50, 70             # Perfboard size
piboard_w, piboard_h = 56, 85       # Raspberry Pi 5 board size
bottom_tick = 3                     # Thickness of the bottom of the box
wall_t = 3                          # Thickness of the box walls
wall_cl = 1                         # Distance from the walls of the box
board_cl = 5                        # Distance from the two boards
inner_box_h = 35                    # Inner height

perf_foot_w = perf_w + wall_cl + board_cl
perf_foot_h = perf_h + 2 * wall_cl

piboard_foot_w = piboard_w + wall_cl
piboard_foot_h = piboard_h + 2 * wall_cl

box_h = inner_box_h + 2 * bottom_tick

# 1. Clean 2D inner cavity footprint
inner_sk = (
    Rectangle(perf_foot_w, perf_foot_h, align=(Align.MIN, Align.MAX))
    + Pos(-piboard_foot_w, 0) * Rectangle(piboard_foot_w, piboard_foot_h, align=(Align.MIN, Align.MAX))
)

# 2. Outer footprint offset by wall_t
outer_sk = offset(inner_sk, wall_t, kind=Kind.INTERSECTION)

# 3. Fillet the 2D vertices BEFORE extruding (creates all vertical fillets reliably)
inner_sk = fillet(inner_sk.vertices(), radius=1.0)
outer_sk = fillet(outer_sk.vertices(), radius=2.0)

# 4. Extrude floor and walls separately, then union
floor = extrude(outer_sk, bottom_tick)
walls = extrude(outer_sk - inner_sk, box_h - bottom_tick)
part = floor + Pos(0, 0, bottom_tick) * walls

# 5. Fillet the internal floor-to-wall perimeter loop
floor_edges = part.edges().filter_by(lambda e: abs(e.center().Z - bottom_tick) < 1e-4)
part = fillet(floor_edges, radius=1.0)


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
