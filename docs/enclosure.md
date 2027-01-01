# 3D-printed parts

[Enclosure](#enclosure) · [Bracket](#bracket)

Both are written in Python with [build123d](https://build123d.readthedocs.io/en/latest/index.html) (`pip install build123d`).

## Enclosure

A two-part 3D-printed case holding a Raspberry Pi 5 next to a 50 × 70 mm perfboard with two RJ12 sockets.

![Finished box](images/box.jpg)

### Design highlights

- **Drop-in assembly:** the port openings are open at the top, so boards go straight down. Tongues on the lid close the gaps.
- **Easy-to-reach ports:** the walls are thinner at USB-C, micro-HDMI (1 mm) and USB-A (1.8 mm), so plugs seat properly.
- **Captive nuts:** the lid screws into M2.5 nuts, not into plastic, and nothing sticks out of the walls.
- **No supports:** print the box floor-down and the lid top-down.
- **Passive cooling:** made for a Pi with a large heat sink under light load. The lid has no vents, but there are plenty of other
  places for air to enter. The plan is to use it in freezing and sub-freezing temperatures, so it should not be a problem anyway.
  In fact, the opposite could be a problem since the Pi 5 is not specced to function correctly below freezing. The plan is to
  monitor the temperatures and either reprint the lid with large vents if the Pi overheats, or include something to loosely close
  the box openings from the bracket.

### Printing

In `3Dprint/double_box/`, `python box.py` creates `box.stl` and `lid.stl`. Add `-t` for small fit-test pieces instead, which are worth printing first on a different printer.
The author used an Anycubic Kobra 3 v2

| Box | Lid |
|---|---|
| ![Box in the slicer](images/box.png) | ![Lid in the slicer](images/lid.png) |

### Hardware

| Qty | Part | Use |
|---|---|---|
| 3 | M2.5 × 10 socket head screw | Lid |
| 4 | M2.5 × 16 screw | Pi 5 |
| 7 | M2.5 hex nut | 3 for the lid, 4 for the Pi |
| 4 | M2 screw (length to suit your standoffs) | [Perfboard](images/perfboard.jpg), from below |

### Assembly

Front is the RJ12 side; left and right are as seen from the front.

1. **Lid nuts first.** Slide a nut into each of the three slots: front middle, back left and back right. The boards block access later.
2. **Perfboard (left).** With its hex standoffs fitted, lower it in so the RJ12 sockets slide into their grooves. Fasten with M2 screws from underneath.
3. **Raspberry Pi 5 (right).** Fit the heat sink, then lower the board so the connectors drop into their openings.
4. **Fasten the Pi.** Put the nuts in the hex pockets under the box and drive the screws from above.
5. **Wire up** the two boards and check the connections.

![Open box with the boards](images/open.jpg)

6. **Close.** Lower the lid, guiding the tongues into the openings, and fit the three screws. Tighten gently.

![Lid](images/lid.jpg)

## Bracket

**Work in progress:** it does not yet fit the enclosure as printed (it still uses a placeholder).

A slide-on bracket that mounts the enclosure on the 492 drive’s aluminium box. It has two parts, `bracket.stl` and
`C-plate.stl`, which screw together.

```
cd 3Dprint/492_attachment
make          # builds the parts and moves the STL files to your home directory
make test     # small slices for test fits, rather than the full parts
```

The drive box size (127 × 25.4 mm) was measured on one unit, and the fit is loose enough for low temperatures. For
yours, adjust the parameters at the top of `bracket.py`, checking with `make test`.
