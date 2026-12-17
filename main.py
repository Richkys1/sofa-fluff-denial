# SPDX-License-Identifier: MIT
"""Sofa Fluff Denial - a deterministic, stdlib-only editorial cartoon.

Draws a golden retriever sitting proudly in the remains of a sofa cushion,
pretending nothing happened, and writes a 1024x1024 PNG to /output/entry.png
(or ./output/entry.png when /output is not writable, for local checks).
Rendered at 2x and box-downsampled for smooth edges. No randomness beyond a
fixed-seed generator, so every run produces byte-identical output.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersample factor
CW, CH = W * SS, H * SS
buf = bytearray(CW * CH * 3)

# ---------------------------------------------------------------- palette
INK    = (58, 38, 28)
WALL_T = (246, 219, 184)
WALL_B = (232, 183, 140)
FLOOR_T = (150, 98, 62)
FLOOR_B = (110, 68, 42)
RUG    = (168, 62, 58)
RUG_D  = (138, 44, 46)
SOFA   = (31, 111, 107)
SOFA_D = (22, 82, 80)
SOFA_L = (52, 140, 133)
CUSH   = (217, 84, 62)      # the exploded cushion: coral red
CUSH_D = (172, 58, 42)
CUSH_L = (238, 120, 92)
FLUFF  = (255, 252, 244)
FLUFF_S = (226, 216, 198)
FLUFF_D = (196, 182, 160)
GOLD   = (222, 160, 72)
GOLD_D = (188, 122, 44)
GOLD_DD = (150, 92, 32)
CREAM  = (250, 228, 180)
CREAM_D = (232, 196, 138)
NOSE   = (52, 36, 34)
COLLAR = (192, 48, 52)
TEAL_TXT = (38, 70, 72)


def blend(x, y, c, a):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        if a >= 1.0:
            buf[i], buf[i + 1], buf[i + 2] = c
        else:
            buf[i]     = int(buf[i]     + (c[0] - buf[i])     * a)
            buf[i + 1] = int(buf[i + 1] + (c[1] - buf[i + 1]) * a)
            buf[i + 2] = int(buf[i + 2] + (c[2] - buf[i + 2]) * a)


def span(y, x0, x1, c, a=1.0):
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(x0)); x1 = min(CW - 1, int(x1))
    if x1 < x0:
        return
    if a >= 1.0:
        row = bytes(c) * (x1 - x0 + 1)
        i = (y * CW + x0) * 3
        buf[i:i + len(row)] = row
    else:
        # blend toward c via per-channel translation tables (C speed)
        key = (c, round(a, 4))
        tables = _alpha_tables.get(key)
        if tables is None:
            tables = [bytes(int(v + (c[k] - v) * a) for v in range(256))
                      for k in range(3)]
            _alpha_tables[key] = tables
        i = (y * CW + x0) * 3
        n = (x1 - x0 + 1) * 3
        seg = bytearray(buf[i:i + n])
        for k in range(3):
            seg[k::3] = bytes(seg[k::3]).translate(tables[k])
        buf[i:i + n] = seg


_alpha_tables = {}


def rect(x, y, w, h, c, a=1.0):
    for yy in range(int(y * SS), int((y + h) * SS)):
        span(yy, x * SS, (x + w) * SS - 1, c, a)


def vgrad(x, y, w, h, top, bot):
    for j in range(int(h * SS)):
        t = j / max(1, h * SS - 1)
        c = tuple(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
        span(int(y * SS) + j, x * SS, (x + w) * SS - 1, c)


def ellipse(cx, cy, rx, ry, c, a=1.0, rot=0.0):
    if rot == 0.0:  # fast path: one sqrt per row
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            dy = (yy / SS - cy) / ry
            if -1.0 <= dy <= 1.0:
                dx = rx * math.sqrt(1.0 - dy * dy)
                span(yy, (cx - dx) * SS, (cx + dx) * SS, c, a)
        return
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.sqrt((rx * cr) ** 2 + (ry * sr) ** 2)
    exty = math.sqrt((rx * sr) ** 2 + (ry * cr) ** 2)
    for yy in range(int((cy - exty) * SS), int((cy + exty) * SS) + 1):
        dy = yy / SS - cy
        # solve quadratic for x extent on this row
        # ((dx*cr+dy*sr)/rx)^2 + ((-dx*sr+dy*cr)/ry)^2 = 1
        A = (cr / rx) ** 2 + (sr / ry) ** 2
        B = 2 * dy * (cr * sr / rx ** 2 - sr * cr / ry ** 2)
        Cc = (dy * sr / rx) ** 2 + (dy * cr / ry) ** 2 - 1
        disc = B * B - 4 * A * Cc
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        x0 = cx + (-B - sq) / (2 * A)
        x1 = cx + (-B + sq) / (2 * A)
        span(yy, x0 * SS, x1 * SS, c, a)


def poly(pts, c, a=1.0):
    P = [(x * SS, y * SS) for x, y in pts]
    ys = [p[1] for p in P]
    for yy in range(max(0, int(min(ys))), min(CH - 1, int(max(ys))) + 1):
        nodes = []
        n = len(P)
        for i in range(n):
            x0, y0 = P[i]; x1, y1 = P[(i + 1) % n]
            if (y0 <= yy < y1) or (y1 <= yy < y0):
                nodes.append(x0 + (yy - y0) / (y1 - y0) * (x1 - x0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(yy, nodes[i], nodes[i + 1], c, a)


def bez(p0, p1, p2, p3, n=28):
    out = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        out.append((u**3 * p0[0] + 3 * u*u*t * p1[0] + 3 * u*t*t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u*u*t * p1[1] + 3 * u*t*t * p2[1] + t**3 * p3[1]))
    return out


def blob(cx, cy, rx, ry, wobble, phase=0.0):
    pts = []
    for i in range(40):
        t = i / 40 * 2 * math.pi
        r = 1 + wobble * math.sin(3 * t + phase) + wobble * 0.6 * math.sin(5 * t + phase * 2)
        pts.append((cx + rx * r * math.cos(t), cy + ry * r * math.sin(t)))
    return pts


def line(pts, c, width=4.0, a=1.0):
    """Thick polyline as offset quads with round joints (fast, no per-step discs)."""
    r = width / 2
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]; x1, y1 = pts[i + 1]
        d = math.hypot(x1 - x0, y1 - y0)
        if d < 0.01:
            continue
        nx, ny = -(y1 - y0) / d * r, (x1 - x0) / d * r
        poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
              (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], c, a)
    for x, y in pts:
        ellipse(x, y, r, r, c, a)


def outline(pts, c=INK, width=4.5, a=1.0):
    line(pts + [pts[0]], c, width, a)


class Rng:
    def __init__(self, seed):
        self.s = seed & 0x7FFFFFFF
    def next(self):
        self.s = (1103515245 * self.s + 12345) & 0x7FFFFFFF
        return self.s / 0x7FFFFFFF
    def rng(self, lo, hi):
        return lo + self.next() * (hi - lo)


def fluff_pile(cx, cy, rx, ry, seed, puffs=26, scale=1.0):
    """A cloud of cushion stuffing: shaded base, bright tops, soft curls."""
    rng = Rng(seed)
    circles = []
    for _ in range(puffs):
        ang = rng.rng(0, 2 * math.pi)
        d = math.sqrt(rng.next())
        px = cx + math.cos(ang) * rx * d
        py = cy + math.sin(ang) * ry * d - (1 - d) * ry * 0.35
        pr = rng.rng(16, 40) * scale * (1.15 - 0.5 * d)
        circles.append((py, px, pr))
    circles.sort()
    for py, px, pr in circles:                      # shadow silhouette
        ellipse(px, py + pr * 0.22, pr, pr * 0.82, FLUFF_D)
    for py, px, pr in circles:                      # mid tone
        ellipse(px, py, pr, pr * 0.85, FLUFF_S)
    for py, px, pr in circles:                      # lit tops
        ellipse(px - pr * 0.18, py - pr * 0.28, pr * 0.72, pr * 0.55, FLUFF)
    for py, px, pr in circles[::3]:                 # curl strokes
        arc = [(px + pr * 0.45 * math.cos(t), py + pr * 0.34 * math.sin(t))
               for t in [i / 10 * 2.2 + 0.4 for i in range(11)]]
        line(arc, FLUFF_D, 2.6, 0.75)


def fluff_bit(cx, cy, r, seed):
    rng = Rng(seed)
    for k in range(5):
        ang = k / 5 * 2 * math.pi + rng.rng(-0.3, 0.3)
        ellipse(cx + math.cos(ang) * r * 0.45, cy + math.sin(ang) * r * 0.38,
                r * rng.rng(0.5, 0.75), r * 0.5, FLUFF_S)
    ellipse(cx - r * 0.15, cy - r * 0.2, r * 0.62, r * 0.48, FLUFF)


# ------------------------------------------------------------------- scene
def room():
    vgrad(0, 0, W, 700, WALL_T, WALL_B)
    vgrad(0, 700, W, H - 700, FLOOR_T, FLOOR_B)
    rect(0, 692, W, 10, (196, 146, 104))                    # skirting
    for i in range(9):                                       # floor boards
        y = 716 + i * 38
        line([(0, y), (W, y - 14)], (92, 56, 34), 3, 0.55)
    for x in range(60, W, 170):
        line([(x, 706), (x - 46, 1024)], (92, 56, 34), 3, 0.4)
    # window, top left, daylight spilling in
    poly([(58, 64), (300, 64), (300, 330), (58, 330)], (255, 244, 214))
    poly([(58, 64), (300, 64), (300, 330), (58, 330)], (0, 0, 0), 0)  # noop keep order
    rect(58, 64, 242, 266, (253, 238, 200))
    ellipse(128, 140, 44, 44, (255, 214, 110))               # sun
    ellipse(128, 140, 58, 58, (255, 228, 150), 0.45)
    ellipse(238, 122, 34, 18, (255, 252, 246), 0.9)          # clouds outside
    ellipse(262, 132, 26, 14, (255, 252, 246), 0.9)
    ellipse(112, 262, 30, 15, (255, 252, 246), 0.85)
    for x in (58, 172, 288):
        rect(x, 56, 14, 282, (250, 246, 238))
    for y in (56, 188, 322):
        rect(50, y, 258, 14, (250, 246, 238))
    outline([(50, 56), (308, 56), (308, 338), (50, 338)], (150, 110, 78), 5)
    poly([(308, 120), (760, 430), (700, 560), (308, 330)], (255, 240, 200), 0.20)
    # crooked framed picture, top right: a very dignified bone
    cx, cy, ang = 852, 168, 0.16
    def rot(x, y):
        return (cx + x * math.cos(ang) - y * math.sin(ang),
                cy + x * math.sin(ang) + y * math.cos(ang))
    frame = [rot(-108, -84), rot(108, -84), rot(108, 84), rot(-108, 84)]
    poly(frame, (120, 78, 48)); outline(frame, INK, 5)
    inner = [rot(-90, -66), rot(90, -66), rot(90, 66), rot(-90, 66)]
    poly(inner, (240, 226, 196))
    bx, by = rot(0, 0)
    line([rot(-46, 20), rot(46, -20)], (250, 248, 240), 26)
    for dx, dy in ((-52, 8), (-40, 32), (52, -8), (40, -32)):
        px, py = rot(dx, dy)
        ellipse(px, py, 17, 17, (250, 248, 240))
    # rug
    rug = blob(512, 884, 448, 104, 0.012, 1.0)
    poly(rug, RUG_D)
    poly(blob(512, 878, 436, 96, 0.012, 1.0), RUG)
    poly(blob(512, 878, 372, 74, 0.012, 2.0), (186, 84, 72))
    poly(blob(512, 878, 300, 54, 0.012, 3.0), RUG)
    for i in range(26):
        t = i / 26 * 2 * math.pi
        ellipse(512 + 404 * math.cos(t), 878 + 84 * math.sin(t), 7, 5, (240, 196, 130), 0.8)


def sofa():
    # shadow
    ellipse(512, 828, 470, 58, (70, 40, 26), 0.35)
    # back
    back = bez((96, 640), (84, 420), (150, 352), (300, 344)) + \
           bez((300, 344), (460, 330), (564, 330), (724, 344))[1:] + \
           bez((724, 344), (874, 352), (940, 420), (928, 640))[1:]
    poly(back + [(928, 660), (96, 660)], SOFA)
    poly(back + [(928, 660), (96, 660)], SOFA)  # solid base
    # back cushion seams / tufting
    for x in (300, 512, 724):
        line(bez((x, 356), (x - 8, 470), (x - 8, 560), (x, 648)), SOFA_D, 6, 0.8)
    for x in (200, 406, 618, 824):
        for y in (430, 540):
            ellipse(x, y, 9, 9, SOFA_D, 0.85)
            ellipse(x - 2, y - 3, 4, 4, SOFA_L, 0.9)
    line(bez((110, 620), (360, 596), (664, 596), (914, 620)), SOFA_L, 10, 0.5)
    # seat base
    seat = [(96, 640), (928, 640), (946, 780), (78, 780)]
    poly(seat, SOFA_D)
    poly([(96, 640), (928, 640), (936, 712), (88, 712)], SOFA)
    # arms
    for sgn, x0 in ((-1, 96), (1, 928)):
        arm = blob(x0 + sgn * 6, 586, 74, 128, 0.03, x0)
        poly(arm, SOFA)
        poly(blob(x0 + sgn * 2, 560, 58, 104, 0.03, x0 + 2), SOFA_L)
        ellipse(x0 + sgn * 4, 486, 56, 40, SOFA_L)
        outline(blob(x0 + sgn * 6, 586, 74, 128, 0.03, x0), SOFA_D, 6, 0.9)
    # legs
    for x in (150, 842):
        poly([(x, 776), (x + 34, 776), (x + 28, 832), (x + 6, 832)], (92, 56, 34))
    # surviving throw pillows, squashed at the far ends
    for cx, cy, col, dark, ph in ((196, 566, (238, 178, 84), (204, 140, 54), 0.4),
                                  (828, 566, (120, 170, 196), (88, 132, 158), 2.2)):
        p = blob(cx, cy, 86, 76, 0.05, ph)
        poly(p, col); outline(p, dark, 6)
        ellipse(cx, cy, 10, 10, dark)


def torn_cushion(cx, cy, flip, seed):
    """One half of the exploded coral cushion, stuffing bursting out.
    Local u runs toward the dog (the torn mouth), v runs down; the whole
    half is tipped outward as if the blast knocked it sideways."""
    s = flip
    ang = -s * 0.13
    def P(u, v):
        x, y = u * s, v
        return (cx + x * math.cos(ang) - y * math.sin(ang),
                cy + x * math.sin(ang) + y * math.cos(ang))
    # body: rounded outer shell, jagged torn edge facing the dog
    teeth = [(34, -72), (2, -40), (42, -10), (6, 22), (44, 56), (12, 86)]
    shell = [(-104, 92), (-146, 58), (-156, -6), (-140, -66), (-92, -96), (-24, -102)]
    body = [P(u, v) for u, v in teeth + shell]
    poly(body, CUSH)
    # dotted fabric pattern + piping + centre button, so it reads as upholstery
    for u in (-118, -78, -38):
        for v in (-58, -14, 30, 68):
            px, py = P(u + (8 if v in (-14, 68) else 0), v)
            ellipse(px, py, 7, 7, CUSH_L, 0.75)
    pipe = [P(u, v) for u, v in [(-96, 78), (-132, 48), (-140, -4), (-126, -56),
                                  (-86, -82), (-28, -88)]]
    line(pipe, CUSH_D, 5, 0.85)
    bx, by = P(-72, -2)
    ellipse(bx, by, 11, 11, CUSH_D)
    ellipse(bx - 3, by - 3, 4, 4, CUSH_L)
    line([P(-138, -72), P(-70, -94), P(8, -84)], CUSH_L, 11, 0.8)   # top light
    # dark torn mouth just inside the teeth
    mouth = [P(u, v) for u, v in teeth] + [P(-34, 66), P(-22, 6), P(-30, -58)]
    poly(mouth, (96, 34, 28))
    # fabric flaps peeling back from the tear
    for (u0, v0, u1, v1, u2, v2) in ((28, -72, 84, -116, 52, -44),
                                      (40, -4, 102, -26, 58, 22),
                                      (30, 62, 92, 104, 52, 40)):
        flap = [P(u0, v0), P(u1, v1), P(u2, v2)]
        poly(flap, CUSH); outline(flap, CUSH_D, 4)
    outline(body, CUSH_D, 6)
    # stuffing erupting from the mouth, spilling toward the dog
    mx, my = P(72, 2)
    fluff_pile(mx, my, 70, 96, seed, puffs=26, scale=0.95)
    # a spring that has escaped, bouncing above the tear
    spring = [P(6 + i * 9, -118 + (15 if i % 2 else -15)) for i in range(9)]
    line(spring, (120, 124, 130), 5)


def dog():
    cx = 512
    # tail, wagging out to the left with motion arcs
    tail = bez((408, 742), (300, 760), (238, 700), (252, 612)) + \
           bez((252, 612), (300, 668), (356, 690), (420, 700))[1:]
    poly(tail, GOLD_D); outline(tail, GOLD_DD, 5)
    for r in (58, 86):
        arc = [(252 + r * math.cos(t), 612 + r * 0.8 * math.sin(t))
               for t in [2.6 + i / 12 * 1.5 for i in range(13)]]
        line(arc, INK, 4, 0.45)
    # haunches
    for sgn in (-1, 1):
        h = blob(cx + sgn * 138, 726, 104, 108, 0.04, sgn * 2)
        poly(h, GOLD); outline(h, GOLD_DD, 5)
        poly(blob(cx + sgn * 150, 756, 76, 76, 0.04, sgn), GOLD_D)
    # torso: chest out, very proud
    torso = bez((cx - 118, 800), (cx - 150, 620), (cx - 128, 486), (cx - 78, 420)) + \
            bez((cx - 78, 420), (cx - 30, 392), (cx + 30, 392), (cx + 78, 420))[1:] + \
            bez((cx + 78, 420), (cx + 128, 486), (cx + 150, 620), (cx + 118, 800))[1:]
    poly(torso + [(cx + 118, 812), (cx - 118, 812)], GOLD)
    outline(torso + [(cx + 118, 812), (cx - 118, 812)], GOLD_DD, 5)
    # cream chest ruff, zig-zag fluff edge
    chest = []
    for i in range(17):  # U-shaped bib: down the left, under, up the right
        t = i / 16
        ang = math.pi * t
        chest.append((cx - 90 * math.cos(ang) * (1 if i % 2 else 0.96),
                      456 + 298 * (math.sin(ang) ** 0.9) * (1 if i % 2 else 0.985)))
    chest = [(cx - 64, 428)] + chest + [(cx + 64, 428), (cx + 30, 400), (cx - 30, 400)]
    poly(chest, CREAM)
    for i in range(7):  # chest fur strokes
        x = cx - 54 + i * 18
        line(bez((x, 520 + (i % 3) * 40), (x - 6, 580 + (i % 3) * 40),
                 (x + 6, 640 + (i % 3) * 30), (x, 700)), CREAM_D, 4, 0.8)
    # straight front leg (his left, our right of chest) planted firmly
    leg = bez((cx + 40, 600), (cx + 34, 680), (cx + 38, 740), (cx + 44, 792)) + \
          bez((cx + 44, 792), (cx + 70, 806), (cx + 96, 800), (cx + 98, 780))[1:] + \
          bez((cx + 98, 780), (cx + 100, 700), (cx + 96, 640), (cx + 88, 600))[1:]
    poly(leg, GOLD); outline(leg, GOLD_DD, 5)
    poly(blob(cx + 70, 762, 27, 34, 0.04, 2), CREAM)          # cream sock
    paw = blob(cx + 72, 800, 54, 30, 0.05, 1)
    poly(paw, CREAM); outline(paw, GOLD_DD, 5)
    for dx in (-20, 0, 20):
        line([(cx + 72 + dx, 784), (cx + 72 + dx, 806)], GOLD_DD, 4)
    # raised front paw: the universal "who, me?" shrug
    arm_path = bez((cx - 78, 516), (cx - 168, 492), (cx - 212, 424), (cx - 220, 344))
    line(arm_path, GOLD, 58)
    line([(x - 27, y + 6) for x, y in arm_path], GOLD_DD, 4.5)
    line([(x + 27, y - 4) for x, y in arm_path[6:]], GOLD_DD, 4.5)
    pad = blob(cx - 222, 316, 46, 54, 0.05, 3)
    poly(pad, CREAM); outline(pad, GOLD_DD, 5)
    ellipse(cx - 222, 332, 20, 16, (214, 138, 128))          # main pad
    for dx, dy in ((-30, -22), (-10, -34), (12, -34), (30, -20)):
        ellipse(cx - 222 + dx, 316 + dy, 10, 13, (214, 138, 128))
    # hind paws splayed forward in the fluff
    for sgn in (-1, 1):
        p = blob(cx + sgn * 168, 826, 66, 34, 0.05, sgn * 3)
        poly(p, CREAM); outline(p, GOLD_DD, 5)
        for dx in (-26, 0, 26):
            line([(cx + sgn * 168 + dx, 806), (cx + sgn * 168 + dx, 834)], GOLD_DD, 4)
    # collar + tag
    collar = bez((cx - 92, 404), (cx - 40, 448), (cx + 40, 448), (cx + 92, 404)) + \
             bez((cx + 92, 404), (cx + 40, 478), (cx - 40, 478), (cx - 92, 404))[1:]
    poly(collar, COLLAR); outline(collar, (140, 30, 34), 4)
    ellipse(cx, 468, 21, 21, (246, 196, 84)); outline(blob(cx, 468, 21, 21, 0, 0), (176, 128, 40), 4)
    ellipse(cx, 468, 6, 6, (176, 128, 40))
    # ---- head, chin up
    hy = 292
    for sgn in (-1, 1):                                       # floppy ears
        ear = bez((cx + sgn * 96, hy - 96), (cx + sgn * 178, hy - 60),
                  (cx + sgn * 186, hy + 66), (cx + sgn * 138, hy + 138)) + \
              bez((cx + sgn * 138, hy + 138), (cx + sgn * 104, hy + 60),
                  (cx + sgn * 96, hy - 20), (cx + sgn * 96, hy - 96))[1:]
        poly(ear, GOLD_D); outline(ear, GOLD_DD, 5)
        for i in range(4):
            line(bez((cx + sgn * (118 + i * 14), hy - 40 + i * 8),
                     (cx + sgn * (142 + i * 12), hy + 30),
                     (cx + sgn * (136 + i * 10), hy + 92),
                     (cx + sgn * (124 + i * 8), hy + 124)), GOLD_DD, 4, 0.65)
    head = blob(cx, hy, 138, 124, 0.025, 0.7)
    poly(head, GOLD); outline(head, GOLD_DD, 5)
    poly(blob(cx, hy - 58, 104, 66, 0.03, 2.0), (236, 182, 96))   # forehead light
    for sgn in (-1, 1):                                       # cheeks
        poly(blob(cx + sgn * 92, hy + 52, 58, 52, 0.05, sgn), (232, 174, 90))
    # muzzle
    muz = blob(cx, hy + 62, 78, 56, 0.03, 1.4)
    poly(muz, CREAM); outline(muz, CREAM_D, 4)
    ellipse(cx, hy + 34, 34, 25, NOSE)                        # nose
    ellipse(cx - 12, hy + 26, 12, 8, (120, 96, 92))
    line([(cx, hy + 58), (cx, hy + 76)], INK, 5)
    # smug, lopsided "not me" smile
    line(bez((cx, hy + 76), (cx - 26, hy + 94), (cx - 52, hy + 92), (cx - 66, hy + 74)), INK, 6)
    line(bez((cx, hy + 76), (cx + 30, hy + 96), (cx + 58, hy + 90), (cx + 70, hy + 66)), INK, 6)
    ellipse(cx + 72, hy + 62, 6, 6, INK)
    # eyes glancing sideways, away from the evidence; brows raised high
    for sgn in (-1, 1):
        ex = cx + sgn * 58
        ellipse(ex, hy - 26, 27, 31, (255, 252, 246))
        outline(blob(ex, hy - 26, 27, 31, 0, 0), INK, 4.5)
        ellipse(ex - 13, hy - 30, 13, 16, (44, 30, 24))       # pupils look left
        ellipse(ex - 17, hy - 38, 5, 6, (255, 255, 255))
        line(bez((ex - 30, hy - 84), (ex - 8, hy - 100), (ex + 18, hy - 100), (ex + 32, hy - 82)), GOLD_DD, 8)
        line(bez((ex - 28, hy - 52), (ex, hy - 66), (ex + 28, hy - 52), (ex + 28, hy - 52)), INK, 5)
    # a tell-tale fluff moustache + tuft worn like a wig
    fluff_bit(cx - 52, hy + 96, 20, 21)
    fluff_bit(cx + 50, hy + 100, 17, 23)
    fluff_pile(cx + 6, hy - 126, 92, 40, 31, puffs=18, scale=0.8)
    # scrap of coral fabric draped over one ear
    scrap = [(cx + 122, hy - 104), (cx + 172, hy - 88), (cx + 160, hy - 22),
             (cx + 146, hy - 58), (cx + 132, hy - 30)]
    poly(scrap, CUSH); outline(scrap, CUSH_D, 4)


def explosion():
    # flying fluff + motion arcs around the sofa
    bits = [(150, 386, 28), (372, 140, 28), (660, 128, 26),
            (884, 316, 26), (918, 470, 22), (104, 478, 24),
            (452, 96, 20), (574, 88, 22), (700, 300, 18), (316, 320, 18)]
    for i, (x, y, r) in enumerate(bits):
        fluff_bit(x, y, r, 100 + i * 7)
    for x, y, r, a0 in ((660, 128, 46, 3.9), (150, 386, 48, 2.2), (884, 316, 48, 4.2)):
        arc = [(x + r * math.cos(a0 + i / 12 * 1.6), y + r * 0.8 * math.sin(a0 + i / 12 * 1.6))
               for i in range(13)]
        line(arc, INK, 4, 0.4)
    # small coral fabric scraps mid-air
    for x, y, s, ph in ((724, 262, 36, 2.0), (596, 168, 24, 4.0), (196, 430, 26, 1.2)):
        pts = blob(x, y, s, s * 0.62, 0.22, ph)
        poly(pts, CUSH); outline(pts, CUSH_D, 4)


def foreground():
    # great drifts of fluff across the seat and floor, dog enthroned in it
    fluff_pile(238, 700, 190, 66, 41, puffs=30)
    fluff_pile(786, 700, 190, 66, 43, puffs=30)
    fluff_pile(512, 862, 330, 56, 47, puffs=34)
    fluff_pile(140, 884, 170, 54, 53, puffs=26)
    fluff_pile(884, 884, 170, 54, 59, puffs=26)
    fluff_pile(372, 816, 130, 44, 61, puffs=22, scale=0.9)
    fluff_pile(652, 816, 130, 44, 67, puffs=22, scale=0.9)
    # wagging tail sweeping through the fluff, delighted with itself
    tail = bez((392, 768), (292, 806), (208, 788), (176, 712))
    line(tail, GOLD_D, 40)
    line(tail[-6:], CREAM, 34)
    line([(x, y + 19) for x, y in tail], GOLD_DD, 4.5)
    line([(x, y - 19) for x, y in tail[4:]], GOLD_DD, 4.5)
    for r in (44, 68):
        arc = [(176 + r * math.cos(t), 712 + r * 0.82 * math.sin(t))
               for t in [2.9 + i / 12 * 1.4 for i in range(13)]]
        line(arc, INK, 4, 0.45)
    # paw prints pressed into the fluff, leading away from the scene
    for x, y, s in ((330, 916, 1.0), (262, 940, 0.9), (700, 920, 1.0), (772, 944, 0.9)):
        ellipse(x, y, 17 * s, 13 * s, FLUFF_D, 0.9)
        for dx in (-16, 0, 16):
            ellipse(x + dx * s, y - 17 * s, 7 * s, 9 * s, FLUFF_D, 0.9)


# ------------------------------------------------------------------- text
GLYPH = {
    'I': [[(.5, 0), (.5, 1)], [(.15, 0), (.85, 0)], [(.15, 1), (.85, 1)]],
    'H': [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .5), (1, .5)]],
    'A': [[(0, 1), (.5, 0), (1, 1)], [(.22, .62), (.78, .62)]],
    'V': [[(0, 0), (.5, 1), (1, 0)]],
    'E': [[(1, 0), (0, 0), (0, 1), (1, 1)], [(0, .5), (.8, .5)]],
    'N': [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    'O': None,  # ellipse
    'D': [[(0, 0), (0, 1)], [(0, 0), (.55, .06), (.92, .3), (.92, .7), (.55, .94), (0, 1)]],
    'W': [[(0, 0), (.22, 1), (.5, .25), (.78, 1), (1, 0)]],
    'T': [[(0, 0), (1, 0)], [(.5, 0), (.5, 1)]],
    'S': [[(.9, .18), (.55, 0), (.18, .14), (.16, .4), (.5, .52), (.84, .62), (.82, .88), (.45, 1), (.1, .84)]],
    'P': [[(0, 1), (0, 0), (.72, 0), (.95, .22), (.72, .48), (0, .48)]],
    '.': None,
    ' ': [],
}


def caption():
    text = "I HAVE NO IDEA HOW THIS HAPPENED."
    rect(0, 952, W, 72, (250, 240, 220))
    rect(0, 952, W, 6, TEAL_TXT)
    cw, ch, adv = 21, 36, 26.5
    x = (W - adv * len(text) + (adv - cw)) / 2
    y = 970
    for ch_ in text:
        if ch_ == 'O':
            pts = [(x + cw / 2 + cw / 2 * math.cos(t), y + ch / 2 + ch / 2 * math.sin(t))
                   for t in [i / 24 * 2 * math.pi for i in range(25)]]
            line(pts, TEAL_TXT, 6.5)
        elif ch_ == '.':
            ellipse(x + cw / 2, y + ch - 3, 4.5, 4.5, TEAL_TXT)
        else:
            for stroke in GLYPH[ch_]:
                line([(x + px * cw, y + py * ch) for px, py in stroke], TEAL_TXT, 6.5)
        x += adv


def vignette():
    for i in range(46):
        a = 0.16 * (1 - i / 46)
        rect(0, i * 2, W, 2, (70, 40, 24), a)
        rect(0, H - 92 - i * 2, W, 2, (70, 40, 24), a * 0.7)
        rect(i * 2, 0, 2, H, (70, 40, 24), a)
        rect(W - 2 - i * 2, 0, 2, H, (70, 40, 24), a)


def downsample():
    """2x2 box average. Each byte is widened to a 16-bit lane inside a big
    int, so the four samples of every output channel sum with no carry
    between lanes; a 48-bit shift adds the neighbouring pixel."""
    row_len = CW * 3
    mask = int.from_bytes(b"\x00\xff" * row_len, "big")
    out = bytearray(W * H * 3)
    for y in range(H):
        lanes = []
        for dy in range(SS):
            row = buf[(y * SS + dy) * row_len:(y * SS + dy + 1) * row_len]
            wide = bytearray(row_len * 2)
            wide[1::2] = row
            lanes.append(int.from_bytes(wide, "big"))
        total = lanes[0] + lanes[1]          # vertical pair, per byte
        total = total + (total << 48)        # + horizontal neighbour pixel
        exp = ((total >> 2) & mask).to_bytes(row_len * 2, "big")
        o = y * W * 3
        out[o:o + W * 3:3] = exp[1::12]
        out[o + 1:o + W * 3:3] = exp[3::12]
        out[o + 2:o + W * 3:3] = exp[5::12]
    return bytes(out)


def write_png(path, raw):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    scan = b"".join(b"\x00" + raw[y * W * 3:(y + 1) * W * 3] for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(scan, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    room()
    sofa()
    torn_cushion(272, 602, 1, 71)     # left half, mouth toward the dog
    torn_cushion(752, 602, -1, 73)    # right half
    explosion()
    dog()
    foreground()
    vignette()
    caption()
    out_dir = "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        probe = os.path.join(out_dir, ".probe")
        with open(probe, "wb") as f:
            f.write(b"ok")
        os.remove(probe)
    except OSError:
        out_dir = os.path.join(os.getcwd(), "output")
        os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, downsample())
    print(f"wrote {path} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
