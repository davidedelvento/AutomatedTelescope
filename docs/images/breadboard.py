#!/usr/bin/env python3
"""Draw the two breadboard diagrams. Every connection is checked before drawing.
Run from this directory: python3 breadboard.py"""
P = 26                      # hole pitch, px
X0 = 90
Y = dict(zip("abcde", (190 + P*i for i in range(5))))
Y.update(zip("fghij", (190 + P*(6.5 + i) for i in range(5))))
Y.update({"T": 138, "+": 500, "-": 528})   # top rail (mount common), bottom rails
RED, BLK, GRN, ORG, BLU, YEL = "#d32f2f", "#222", "#2e8b57", "#e8590c", "#1565c0", "#d4a000"
BANDS = {"1k": ("#7b3f00", "#111", RED), "5.1k": ("#2e7d32", "#7b3f00", RED), "330 Ω": ("#f57c00", "#f57c00", "#7b3f00")}

def x(col): return X0 + P*(col - 1)
def pt(h): return (x(h[1]), Y[h[0]]) if h[0] in Y else h[1]   # hole (row, col) or terminal (name, (x, y))

def node(h):
    row, col = h
    if row in "abcde": return ("top", col)
    if row in "fghij": return ("bottom", col)
    return row                                                # a rail or an off-board terminal

class Board:
    def __init__(self):
        self.svg, self.over, self.links, self.used = [], [], {}, set()
        self.cols = 30
    def find(self, n):
        while n in self.links: n = self.links[n]
        return n
    def take(self, *holes):
        for h in holes:
            if h[0] in "abcdefghij":
                assert h not in self.used, f"hole used twice: {h}"
                self.used.add(h)
    def text(self, px, py, s, size=13, fill="#222", anchor="middle", bold=False):
        self.over.append(f'<text x="{px}" y="{py}" font-size="{size}" fill="{fill}" text-anchor="{anchor}"'
                         f'{" font-weight=\"bold\"" if bold else ""}>{s}</text>')
    def wire(self, a, b, color, via=()):
        self.take(a, b)
        na, nb = self.find(node(a)), self.find(node(b))
        if na != nb: self.links[na] = nb
        (x1, y1), (x2, y2) = pt(a), pt(b)
        path = " L".join(f"{px},{py}" for px, py in [(x1, y1), *via, (x2, y2)])
        self.svg.append(f'<path d="M{path}" stroke-linejoin="round" stroke="{color}" stroke-width="5" stroke-linecap="round" fill="none"/>')
    def resistor(self, a, b, value, label_dx=0, label_dy=0):
        self.take(a, b)
        (x1, y1), (x2, y2) = pt(a), pt(b)
        mx, my = (x1 + x2)/2, (y1 + y2)/2
        vert = x1 == x2
        self.svg.append(f'<path d="M{x1},{y1} L{x2},{y2}" stroke="#888" stroke-width="3"/>')
        w, h = (12, 30) if vert else (32, 12)
        self.over.append(f'<rect x="{mx-w/2}" y="{my-h/2}" width="{w}" height="{h}" rx="5" fill="#e8d3a2" stroke="#7a6a45"/>')
        for i, c in enumerate(BANDS[value]):
            o = -9 + 6*i
            bx, by, bw, bh = (mx-6, my+o, 12, 3) if vert else (mx+o, my-6, 3, 12)
            self.over.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="{c}"/>')
    def opto(self, c):
        for h in (("e", c), ("e", c+1), ("f", c), ("f", c+1)): self.take(h)
        left, top = x(c) - 11, Y["e"] - 5
        self.over.append(f'<rect x="{left}" y="{top}" width="{P+22}" height="{Y["f"]-Y["e"]+10}" rx="3" fill="#333"/>')
        self.over.append(f'<circle cx="{left+6}" cy="{Y["f"]-5}" r="3" fill="#fff"/>')
        for n, row, col in ((4, "e", c), (3, "e", c+1), (1, "f", c), (2, "f", c+1)):
            self.text(x(col), Y[row] + (11 if row == "e" else 1), n, 11, "#fff")
    def transistor(self, c):
        for i, name in enumerate("CBE"): self.take(("g", c+i))
        self.over.append(f'<rect x="{x(c)-10}" y="{Y["g"]-11}" width="{2*P+20}" height="20" rx="8" fill="#555"/>')
        for i, name in enumerate("CBE"): self.text(x(c+i), Y["g"]+4, name, 12, "#fff", bold=True)
    def check(self, groups):
        """Each group is one electrical net: all connected, and no two groups joined."""
        roots = []
        for g in groups:
            r = {self.find(node(h)) for h in g}
            assert len(r) == 1, f"not connected: {g}"
            roots.append(r.pop())
        assert len(set(roots)) == len(roots), "short between two nets"
    def save(self, name, title, height, note=""):
        W, cols = x(self.cols) + 70, self.cols
        bg = [f'<rect width="{W}" height="{height}" fill="#fff"/>',
              f'<rect x="30" y="112" width="{W-60}" height="440" rx="10" fill="#f3f0e8" stroke="#bbb"/>',
              f'<rect x="40" y="{Y["e"]+14}" width="{W-80}" height="{Y["f"]-Y["e"]-28}" fill="#ddd8ca"/>']
        for row, color, mark in (("T", BLU, "COM"), ("+", RED, "+5 V"), ("-", BLU, "GND")):
            bg.append(f'<path d="M{x(1)-8},{Y[row]-11} H{x(cols)+8}" stroke="{color}" stroke-width="2"/>')
            self.text(W-36, Y[row]+4, mark, 11, color, "end", True)
        for row in Y:
            for col in range(1, cols+1):
                bg.append(f'<rect x="{x(col)-3}" y="{Y[row]-3}" width="6" height="6" fill="#8a867c"/>')
        for row in "abcdefghij": self.text(52, Y[row]+4, row, 11, "#777")
        for col in range(1, cols+1):
            if col == 1 or col % 5 == 0: self.text(x(col), Y["a"]-13, col, 10, "#777")
        self.text(W/2, height-14, note + "2N2222A pinouts differ between makers: check the datasheet for E, B and C.", 13)
        open(name, "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" '
                              f'font-family="sans-serif"><title>{title}</title>' + "".join(bg + self.svg + self.over) + "</svg>\n")

def channel(b, c):
    """One channel starting at column c, driven through column c+5. Returns its nets, input first."""
    b.opto(c); b.transistor(c+2)
    b.wire(("h", c+1), ("h", c+2), YEL)                 # LED cathode to collector
    b.resistor(("j", c), ("+", c), "330 Ω")             # R3
    b.resistor(("i", c+3), ("i", c+5), "1k")            # R1
    b.resistor(("j", c+3), ("-", c+3), "5.1k")          # R2
    b.wire(("h", c+4), ("-", c+4), BLK)                 # emitter to GND
    b.text(x(c)-18, Y["+"]-10, "R3", 12, bold=True)
    b.text(x(c+5)+17, Y["i"]+4, "R1", 12, bold=True)
    b.text(x(c+3)-15, Y["-"]-9, "R2", 12, bold=True)
    return [[("i", c+5)], [("i", c+3), ("g", c+3), ("j", c+3)],
            [("f", c+1), ("g", c+2)], [("f", c), ("j", c)]]

def box(b, px, py, w, label, sub=""):
    b.over.append(f'<rect x="{px}" y="{py}" width="{w}" height="50" rx="8" fill="#eee" stroke="#999"/>')
    b.text(px+w/2, py+(22 if sub else 30), label, 15, bold=True)
    if sub: b.text(px+w/2, py+40, sub, 12)

def legend(b, y):
    b.text(x(1), y, "R1 1 kΩ · R2 5.1 kΩ · R3 330 Ω · opto: HCPL-817 / LTV-816, dot marks pin 1", 13, anchor="start")

def switch(b, a, c):
    """A switch (or a jumper) between two columns."""
    b.take(a, c)
    (x1, y1), (x2, _) = pt(a), pt(c)
    b.over.append(f'<rect x="{x1-9}" y="{y1-11}" width="{x2-x1+18}" height="22" rx="4" fill="#1565c0"/>')
    b.over.append(f'<circle cx="{(x1+x2)/2}" cy="{y1}" r="7" fill="#eee"/>')

def single():
    b, c = Board(), 12
    # closing the switch joins its two columns
    nets = channel(b, c)
    switch(b, ("h", c+5), ("h", c+7))
    b.wire(("j", c+7), ("+", c+7), RED)
    b.text(x(c+7)+80, Y["h"]+4, "switch or jumper", 13, bold=True)
    src5, gnd = ("src5", (x(3), 600)), ("gnd", (x(5), 600))
    direction, common = ("dir", (x(c), 70)), ("com", (x(c+3), 70))
    b.wire(("+", 3), src5, RED); b.wire(("-", 5), gnd, BLK)
    b.wire(("a", c), direction, ORG); b.wire(("a", c+1), common, BLU)
    nets[0] = [("h", c+5), ("i", c+5)]
    nets += [[("+", 1), ("j", c+7), ("h", c+7), src5], [("-", 1), ("h", c+4), gnd],
             [("e", c), direction], [("e", c+1), common]]
    b.check(nets)
    box(b, x(c)-60, 20, 200, "Drive HC/CCD jack", "one direction pin, common")
    box(b, x(2)-10, 600, 150, "5 V source", "USB charger or 3 AA")
    legend(b, 690)
    b.save("1_first_test_optocoupler_breadboard.svg", "One optocoupler channel with a switch", 730)

def pico(b):
    """Pico 2 across the gap in rows c and h, columns 1 to 20, USB to the left."""
    for col in range(1, 21): b.take(("c", col), ("h", col))
    b.over.append(f'<rect x="{x(1)-11}" y="{Y["c"]-9}" width="{19*P+22}" height="{Y["h"]-Y["c"]+18}" rx="6" fill="#1b7f4b"/>')
    b.over.append(f'<rect x="{x(1)-16}" y="{Y["e"]}" width="30" height="{Y["f"]-Y["e"]}" rx="3" fill="#bbb"/>')
    for col in range(1, 21):
        for row in "ch":
            b.over.append(f'<circle cx="{x(col)}" cy="{Y[row]}" r="4" fill="#d4af37"/>')
    for col, name in ((1, "VBUS"), (3, "GND")):
        b.text(x(col), Y["c"]+18, name, 9, "#fff")
    for col, name in ((3, "GND"), (4, "GP2"), (5, "GP3"), (6, "GP4"), (7, "GP5")):
        b.over.append(f'<text transform="translate({x(col)+3},{Y["h"]-9}) rotate(-90)" font-size="9" fill="#fff">{name}</text>')
    b.text(x(11), Y["e"]+P, "Raspberry Pi Pico 2", 15, "#fff", bold=True)
    b.text(x(1)+22, Y["e"]+P*0.8, "USB", 10, "#fff")

def four():
    b, nets = Board(), []
    b.cols = 50
    pico(b)
    minus, common = [("-", 1), ("h", 3)], [("T", 1)]
    for n, (c, color) in enumerate(zip((23, 30, 37, 44), (GRN, YEL, "#7b1fa2", "#00838f")), 1):
        pin, lane = n+3, 612 - 14*n                       # GP2..GP5 sit in columns 4..7
        nets_c = channel(b, c)
        b.wire(("j", pin), ("j", c+5), color, via=[(x(pin), lane), (x(c+5), lane)])
        nets_c[0] = [("h", pin), ("i", c+5)]
        nets += nets_c
        direction = (f"dir{n}", (x(c), 70))
        b.wire(("a", c), direction, ORG); b.wire(("a", c+1), ("T", c+1), BLU)
        b.text(x(c), 55, f"DIR {n}", 14, bold=True)
        nets.append([("e", c), direction])
        minus.append(("h", c+4)); common.append(("e", c+1))
    edge = x(1) - 26
    b.wire(("a", 1), ("+", 1), RED, via=[(edge, Y["a"]), (edge, Y["+"])])    # VBUS, top to bottom
    b.wire(("j", 3), ("-", 3), BLK)                                           # Pico GND
    com = ("com", (x(50), 70))
    b.wire(("T", 50), com, BLU); b.text(x(50), 55, "COM", 14, bold=True)
    nets += [[("c", 1), ("+", 1)], minus, common + [com]]
    b.check(nets)
    legend(b, 640)
    b.save("2_four_channel_pico_optocoupler_breadboard_labeled.svg", "Four optocoupler channels and a Pico 2 on a breadboard",
           680, "Full-size boards often split the rails halfway: bridge them. ")

single(); four()
