"""Slide-on bracket: aluminium box below, Pi/Pico box above. Units: mm.
XY is the top-view profile; Z is the sliding direction."""
from build123d import *
from math import isclose

# Aluminium box (measured)
alu_w, alu_t = 127.0, 25.4
alu_r_web = 6.0    # "bottom fillet" GUESS
alu_r_lip = 1.0    # "top fillet" GUESS

# Tongue of the Pi/Pico box (ours to choose)
tongue_w, tongue_t = 120.0, 12.0
neck_w = 90.0
tongue_r = 4.0

# Fit
clear = 0.4        # gap per side

# Bracket
length = 90.0      # along the slide; use 15 for a test slice
wall = 4.0         # minimum side wall
web = 14.5         # plate between the two channels
lip_t = 4.0
alu_lip = 8.0     # how far the lower lips reach over the alu box
outer_r = 2.0

# C-part
alu_len = alu_w
end_play = 0.5
plate_z = alu_len + end_play   # inner face of the C's plate
lip_len = 12.0                 # how far the return reaches back
cplate_len = plate_z + wall - length + 1
cplate_top = alu_t + 2 * wall
cplate_wid = tongue_w - tongue_r * 2
il_len = 50                    # length of the interlocking section

# Derived
low_w, low_h = alu_w + 2 * clear, alu_t + 2 * clear
up_w, up_h = tongue_w + 2 * clear, tongue_t + 2 * clear
low_open = low_w - 2 * alu_lip
up_open = neck_w + 2 * clear
out_w = max(low_w, up_w) + 2 * wall
out_h = lip_t + low_h + web + up_h + lip_t

y_low = lip_t                  # floor of lower cavity
y_up = y_low + low_h + web     # floor of upper cavity
bottom = (Align.CENTER, Align.MIN)


def cavity(w, h, y, r_bottom, r_top):
    """Rectangle with separate radii for its lower and upper corners."""
    s = Pos(0, y) * Rectangle(w, h, align=bottom)
    s = fillet(s.vertices().group_by(Axis.Y)[0], r_bottom)
    return fillet(s.vertices().group_by(Axis.Y)[-1], r_top)


def opening(w, y):
    """Slot through a lip."""
    return Pos(0, y) * Rectangle(w, lip_t + 2, align=bottom)


profile = Rectangle(out_w, out_h, align=bottom)
profile = fillet(profile.vertices(), outer_r)
# Lower channel: lips at the bottom, web above
profile -= cavity(low_w, low_h, y_low, alu_r_lip + clear, alu_r_web + clear)
profile -= opening(low_open, -1)
# Upper channel: web below, lips at the top
profile -= cavity(up_w, up_h, y_up, tongue_r, tongue_r)
profile -= opening(up_open, y_up + up_h - 1)

# Round the lip tips (2D)
tips = profile.vertices().filter_by(
    lambda v: any(isclose(abs(v.X), w / 2, abs_tol=1e-3)
                  for w in (low_open, up_open)))

profile = fillet(tips, 1.0)

part = extrude(profile, amount=length)

# chamfer the top edges (unnecessary on the 492 side, too little on the Raspberry side)
ends = part.faces().filter_by(Axis.Z).group_by(Axis.Z)
part = chamfer(ends[0].edges() + ends[-1].edges(), 0.5)

# chamfer the entry point for the 492 (bottom edge)
# TODO

part += Pos(0, y_up, 0) * Box(up_w + 2 * wall, out_h - y_up, wall, align=(Align.CENTER, Align.MIN, Align.MIN))

interlock = Box(cplate_wid, web / 2, il_len, align=(Align.CENTER, Align.MIN, Align.MIN))
interlock -= Pos(0, 0, il_len / 4) * Box(cplate_wid, web / 4, il_len / 4, align=(Align.CENTER, Align.MIN, Align.MIN))
part -= Pos(0, y_up - web / 2, length - il_len) * interlock

## C plate
# wall
C_plate = Pos(0, y_up - web, length - 1) * Box(cplate_wid, web, cplate_len, align=(Align.CENTER, Align.MIN, Align.MIN))

# interlock section
C_plate += Pos(0, y_up - web / 2, length - il_len) * interlock

# top
C_plate += Pos(0, 0, plate_z) * Box(cplate_wid, cplate_top, wall, align=(Align.CENTER, Align.MIN, Align.MIN))

# Return lip on the C plate
C_plate += Pos(0, 0, plate_z - lip_len) * Box(cplate_wid, lip_t, lip_len, align=(Align.CENTER, Align.MIN, Align.MIN))

if __name__ == "__main__":

    for p,n in zip([part, C_plate], ["bracket", "C-plate"]):
        assert p.is_valid and len(p.solids()) == 1, "bad geometry for " + n
        export_stl(p, n + ".stl")                        # could be export_step if desired
        print("size for", n, p.bounding_box().size)
