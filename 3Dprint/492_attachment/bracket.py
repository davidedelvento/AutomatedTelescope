"""Slide-on bracket: aluminium box below, Pi/Pico box above. Units: mm.
XY is the top-view profile; Z is the sliding direction."""
from build123d import *
from math import isclose
import argparse

# Aluminium box (measured)
alu_w, alu_t = 127.0, 25.4
alu_r_web = 6.0    # "bottom fillet" GUESS
alu_r_lip = 1.0    # "top fillet" GUESS

# The Pi/Pico box
pibox_w, pibox_t = 125.0, 46.0
pibox_stop = 2            # end stop thickness, along Z
# End stop reach, measured from the channel's side walls.
# Left/right are as seen looking at the stop end (Z = 0), so left is +X.
stop_lip_left = 15.0
stop_lip_right = 8.0
# Extra stop tabs running from the left lip toward the right one
stop_tab_len = 55.0 - stop_lip_left       # along X, measured from the left lip's inner edge
stop_tab_top = 7.0        # reach down from the upper channel's ceiling
stop_tab_bottom = 18.0    # reach up from the upper channel's floor (the web)
stop_r = 8.0              # corner radius of the end stop's outline
neck_w = 90
top_closed = 10.0         # length of top slot left closed at the stop end
pibox_r = 2.0

# Fit
clear = 0.5        # gap per side

# Bracket
drop = 25.0        # how far the Pi box section and its end stop reach below Z = 0
hug_len = 65.0     # Pi box side walls and top lips, from the end stop's inner face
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
cplate_len = plate_z + wall - length
cplate_top = alu_t + 2 * wall
cplate_wid = pibox_w - pibox_r * 2
il_len = 50                    # length of the interlocking section

# Derived
low_w, low_h = alu_w + 2 * clear, alu_t + 2 * clear
up_w, up_h = pibox_w + 2 * clear, pibox_t + 2 * clear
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
profile -= cavity(up_w, up_h, y_up, pibox_r, pibox_r)
profile -= opening(up_open, y_up + up_h - 1)

# Round the lip tips (2D)
tips = profile.vertices().filter_by(
    lambda v: any(isclose(abs(v.X), w / 2, abs_tol=1e-3)
                  for w in (low_open, up_open)))

sharp = profile
profile = fillet(tips, 1.0)

part = Pos(0, 0, -drop) * extrude(profile, amount=length + drop)

entry_492, entry_pi = 1.5, 1.5

# The two channel cross-sections (the empty space inside the profile)
voids = (Rectangle(out_w, out_h, align=bottom) - sharp).faces()
low_void, up_void = voids.sort_by(lambda f: f.area)[-2:].sort_by(Axis.Y)

def lead_in(void, size):
    """45 degree funnel, flaring from the channel (Z = -size) out to Z = 0."""
    face = Pos(0, 0, -size) * void
    return extrude(face, amount=size, dir=(0, 0, 1), taper=-45)

# chamfer 492 entry, at Z = 0
part -= mirror(lead_in(low_void, entry_492), Plane.XY)

# chamfer Pi box entry, at Z = length, only above the floor so the C plate seat stays flat
above_floor = Pos(0, y_up, 0) * Box(out_w, out_h, 3 * length,
                                    align=(Align.CENTER, Align.MIN, Align.CENTER))
part -= (Pos(0, 0, length) * lead_in(up_void, entry_pi)) & above_floor

edge_bed, edge_top = 0.6, 1.0    # bed-side chamfer, top-side fillet
root_r = 2.0                     # fillet where the end stop joins the channel

def window_edges(shape, z, y0):
    """Edges of the end stop's window in the plane at height z, with its floor at y0."""
    x0, x1 = -up_w / 2 + stop_lip_right, up_w / 2 - stop_lip_left
    def inside(e):
        b = e.bounding_box()
        return (isclose(b.min.Z, z, abs_tol=1e-3) and isclose(b.max.Z, z, abs_tol=1e-3)
                and b.min.X > x0 - 1e-3 and b.max.X < x1 + 1e-3
                and b.min.Y > y0 - 1e-3 and b.max.Y < y0 + up_h + 1e-3)
    return shape.edges().filter_by(inside)

# Pi box end stop: a lip in from each side wall, plus two tabs off the left lip.
# The window is drawn in 2D so that all of its corners can be rounded.
stop_h = out_h - y_up
window_w = up_w - stop_lip_left - stop_lip_right
tab_x = up_w / 2 - stop_lip_left    # inner edge of the left (+X) lip
tip_x = tab_x - stop_tab_len        # free end of both tabs

window = Pos(-up_w / 2 + stop_lip_right, 0) * Rectangle(window_w, up_h, align=(Align.MIN, Align.MIN))
window -= Pos(tab_x, 0) * Rectangle(stop_tab_len, stop_tab_bottom, align=(Align.MAX, Align.MIN))
window -= Pos(tab_x, up_h) * Rectangle(stop_tab_len, stop_tab_top, align=(Align.MAX, Align.MAX))

# The top tab's end is short, so its two corners get a smaller radius
top_tip = window.vertices().filter_by(
    lambda v: isclose(v.X, tip_x, abs_tol=1e-3) and v.Y > up_h - stop_tab_top - 1e-3)
rest = window.vertices().filter_by(lambda v: v not in top_tip)
window = fillet(rest, stop_r)
top_tip = window.vertices().filter_by(
    lambda v: isclose(v.X, tip_x, abs_tol=1e-3) and v.Y > up_h - stop_tab_top - 1e-3)
window = fillet(top_tip, min(stop_r, stop_tab_top / 2 - 0.1))

end_stop = Box(up_w + 2 * wall, stop_h, pibox_stop, align=(Align.CENTER, Align.MIN, Align.MIN))
end_stop -= extrude(window, amount=pibox_stop)
# Round the inner face's edges here: where they meet the ceiling, the union fills them back in
end_stop = fillet(window_edges(end_stop, pibox_stop, 0), edge_top)
part += Pos(0, y_up, -drop) * end_stop

# Keep the top slot closed near the end stop (overlap covers the rounded lip tips)
# It is one piece: the plan view is drawn with rounded slot-end corners (root_r), then the
# edges of both faces are rounded to match the lip tips (1 mm), so the curves blend.
notch_len = root_r + 2
notch = Rectangle(up_open, notch_len, align=(Align.CENTER, Align.MIN))
notch = fillet(notch.vertices().group_by(Axis.Y)[0], root_r)
plan = Rectangle(up_open + 4, top_closed + notch_len, align=(Align.CENTER, Align.MIN))
plan -= Pos(0, top_closed) * notch
closed = extrude(Plane.XZ * plan, amount=lip_t, dir=(0, 1, 0))
# the plan is drawn with its Y along the model's Z
assert isclose(closed.bounding_box().max.Z, top_closed + notch_len, abs_tol=1e-3)
rim = closed.edges().filter_by(
    lambda e: (isclose(e.bounding_box().max.Y, 0, abs_tol=1e-3) or
               isclose(e.bounding_box().min.Y, lip_t, abs_tol=1e-3))
    and abs(e.center().X) < up_open / 2 + 1e-3
    and top_closed - 1e-3 < e.center().Z < top_closed + notch_len - 1e-3)
# Take the lips out over the same stretch first: merging overlapping rounded faces
# gives an invalid solid in build123d 0.14.0
part -= Pos(0, y_up + up_h, -drop) * Box(up_open + 4, lip_t, top_closed + notch_len,
                                     align=(Align.CENTER, Align.MIN, Align.MIN))
part += Pos(0, y_up + up_h, -drop) * fillet(rim, 1.0)

# rounding pretty much every edge (round fillet at the top, chamfer at the bottom since fillet at the plate prints poorly)
outline = Rectangle(out_w, out_h, align=bottom)
envelope = Pos(0, 0, -drop) * extrude(fillet(outline.vertices(), outer_r), amount=length + drop)
envelope = chamfer(envelope.faces().sort_by(Axis.Z)[0].edges(), edge_bed)
envelope = fillet(envelope.faces().sort_by(Axis.Z)[-1].edges(), edge_top)
part &= envelope

# Chamfer the window on the bed face, once the stop and the closed top are one solid
part = chamfer(window_edges(part, -drop, y_up), edge_bed)

# Fillet the root of the end stop, where its inner face meets the channel (strength).
# Kept small so that the Pi box still seats against the stop. Filleting the finished part
# fails, so take the sliver left by rounding the end of a channel-shaped plug.
plug = Pos(0, 0, pibox_stop - drop) * extrude(cavity(up_w, up_h, y_up, pibox_r, pibox_r), amount=3 * root_r)
root = plug - fillet(plug.faces().sort_by(Axis.Z)[0].edges(), root_r)
# none over the window, including the rounding of its edges
clear_of = Pos(0, y_up) * offset(window, amount=edge_top)
root -= Pos(0, 0, pibox_stop - drop) * extrude(clear_of, amount=3 * root_r)
part += root

# Below Z = 0 keep only the web and above; the 492 section still starts at Z = 0
split = y_low + low_h          # ceiling of the lower channel
below = Pos(0, -1, -drop - 1) * Box(out_w + 2, split + 1, drop + 1 + edge_bed,
                                    align=(Align.CENTER, Align.MIN, Align.MIN))
keep = extrude(fillet(outline.vertices(), outer_r), amount=2)
part -= below - chamfer(keep.faces().sort_by(Axis.Z)[0].edges(), edge_bed)
underside = part.edges().filter_by(
    lambda e: isclose(e.bounding_box().min.Y, split, abs_tol=1e-3)
    and isclose(e.bounding_box().max.Y, split, abs_tol=1e-3)
    and e.center().Z < -1e-3)
part = chamfer(underside, edge_bed)

# End the Pi box side walls and top lips early; the web below them stays full length
hug_end = pibox_stop - drop + hug_len
above = Pos(0, y_up, hug_end - edge_top) * Box(out_w + 2, out_h - y_up + 1, length + drop,
                                              align=(Align.CENTER, Align.MIN, Align.MIN))
keep = Pos(0, 0, -drop) * extrude(fillet(outline.vertices(), outer_r), amount=hug_end + drop)
part -= above - fillet(keep.faces().sort_by(Axis.Z)[-1].edges(), edge_top)
part -= (Pos(0, 0, hug_end) * lead_in(up_void, entry_pi)) & above_floor
# round the side edges that this leaves on the web
ledge = part.edges().filter_by(Axis.Z).filter_by(
    lambda e: isclose(abs(e.center().X), out_w / 2, abs_tol=1e-3)
    and isclose(e.center().Y, y_up, abs_tol=1e-3))
part = fillet(ledge, edge_top)


# Interlock section (to be carved out of the main bracket and added to the C-plate)
interlock = Box(cplate_wid, web / 2, il_len, align=(Align.CENTER, Align.MIN, Align.MIN))
interlock -= Pos(0, 0, il_len / 4) * Box(cplate_wid, web / 4, il_len / 4, align=(Align.CENTER, Align.MIN, Align.MIN))

# Make sure the pocket is slightly large to accomodate the interlock tongue
gap = 0.2
low = (Align.CENTER, Align.MIN, Align.MIN)
pocket_w = cplate_wid + 2 * gap                 # gap on both sides

# Pocket for the C plate's tongue, longer by the gap
pocket = Pos(0, y_up - web / 2, length - il_len - gap) * Box(pocket_w, web / 2, il_len + gap, align=low)
# Tooth left standing: shorter at both ends and on top
tooth = Pos(0, y_up - web / 2, length - il_len * 3 / 4 + gap) * Box(pocket_w, web / 4 - gap, il_len / 4 - 2 * gap, align=low)
part -= pocket - tooth

# Gap at the other step, where the C plate's wall begins (Z = length)
part -= Pos(0, y_up - web, length - gap) * Box(pocket_w, web / 2, gap, align=low)

## C plate
# wall
C_plate = Pos(0, y_up - web, length) * Box(cplate_wid, web, cplate_len, align=(Align.CENTER, Align.MIN, Align.MIN))

# interlock section
C_plate += Pos(0, y_up - web / 2, length - il_len) * interlock

# top
C_plate += Pos(0, 0, plate_z) * Box(cplate_wid, cplate_top, wall, align=(Align.CENTER, Align.MIN, Align.MIN))

# Return lip on the C plate
C_plate += Pos(0, 0, plate_z - lip_len) * Box(cplate_wid, lip_t, lip_len, align=(Align.CENTER, Align.MIN, Align.MIN))


# round the inside part of the C-plate
r_web_in = alu_r_web + clear
r_lip_in = alu_r_lip + clear

def corner(y, z):
    """The C plate's edge running along X through (y, z)."""
    found = C_plate.edges().filter_by(Axis.X).filter_by(
        lambda e: isclose(e.center().Y, y, abs_tol=1e-3)
        and isclose(e.center().Z, z, abs_tol=1e-3))
    assert len(found) == 1, f"expected one edge, got {len(found)}"
    return found[0]

# round the inside part of the C-plate to fit the 492
C_plate = fillet(corner(y_up - web, plate_z), r_web_in)
C_plate = fillet(corner(lip_t, plate_z), r_lip_in)

# ease insertion of the 492 (chamfer) and fillet all the outside for nicer feel
lead_c = 2.5                      # lead-in for the 492
tip_z = plate_z - lip_len

C_plate = chamfer(corner(lip_t, tip_z), lead_c)     # the 492 chamfer
C_plate = fillet(corner(lip_t, tip_z + lead_c), 1.0) # smoothed out
C_plate = fillet(corner(0, tip_z), 1.0)             # other side of the tip
C_plate = fillet(corner(0, plate_z + wall), 2.0)    # far corners

# Round the external-back of the C plate, to clear the mount cylinder
wall_far = 8.0                     # wall thickness beyond the slope
taper_z0 = length + 2
y_far = y_up - web + wall_far
taper_z1 = taper_z0 + 2 * (y_up - y_far)
z_end = plate_z + wall

trim = Polygon((y_up, taper_z0), (y_far, taper_z1), (y_far, z_end + 1),
               (y_up + 1, z_end + 1), (y_up + 1, taper_z0), align=None)
C_plate -= extrude(Plane.YZ * trim, amount=cplate_wid / 2 + 1, both=True)

C_plate = fillet(corner(y_up, taper_z0), 10.0)    # ease into the slope
C_plate = fillet(corner(y_far, taper_z1), 10.0)   # ease out of it

r_far = 18.0
C_plate = fillet(corner(y_far, z_end), r_far)

# r_far = 24.0
# C_plate = fillet(corner(y_up, plate_z + wall), r_far)   # was 2.0

# Soften the side edges, only beyond the bracket (Z > length)
sides = C_plate.edges().filter_by(
    lambda e: isclose(abs(e.bounding_box().min.X), cplate_wid / 2, abs_tol=1e-3)
    and isclose(e.bounding_box().size.X, 0, abs_tol=1e-3)
    and e.bounding_box().min.Z > length - 0.01)
softened = fillet(sides, 1.0)
beyond = Pos(0, 0, length) * Box(out_w, 3 * out_h, length,
    align=(Align.CENTER, Align.CENTER, Align.MIN))
C_plate -= (C_plate - softened) & beyond

screw_d, head_d, head_h = 3.4, 6.3, 2.0
nut_af, nut_pocket = 10.5, 3.5     # nut_af: update after your test print
screw_x = 35.0
screw_z = length - il_len / 3

def screw_cutter(x):
    """Head recess, through hole and nut pocket, built along Z then laid along Y."""
    up = (Align.CENTER, Align.CENTER, Align.MIN)
    hole = Cylinder(screw_d / 2, web, align=up)
    nut = extrude(RegularPolygon(nut_af / 2, 4, major_radius=False), amount=nut_pocket)
    head = Pos(0, 0, web - head_h) * Cylinder(head_d / 2, head_h, align=up)
    return Pos(x, y_up - web, screw_z) * Rot(X=-90) * (hole + nut + head)

for x in (-screw_x, screw_x):
    cutter = screw_cutter(x)
    part -= cutter
    C_plate -= cutter

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-t", "--test", action="store_true", help="Create small pieces for test prints, rather than production ones")
    args = parser.parse_args()

    bounding = Pos(35, y_up - web / 2, 65) * Box(30, web, 60)
    for p,n in zip([part, C_plate], ["bracket", "C-plate"]):
        assert p.is_valid and len(p.solids()) == 1, "bad geometry for " + n
        if args.test:
            p = p & bounding
        export_stl(p, n + ".stl")                        # could be export_step if desired
        print("size for", n, p.bounding_box().size)
