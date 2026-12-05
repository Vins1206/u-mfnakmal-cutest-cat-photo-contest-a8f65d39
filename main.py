# Cutest Cat Photo Contest — procedural kitten portrait (pure stdlib)
#
# Draws one 1024x1024 PNG of an orange tabby kitten peeking out of a
# woven basket, paws on the rim, a butterfly on its ear and a ball of
# yarn beside it. No Pillow, no numpy: every pixel is painted with
# plain Python and the PNG is encoded by hand (zlib + struct).
#
# Run:  python3 main.py            -> writes /output/entry.png
#       OUTPUT_PATH=out.png python3 main.py   (local override)

import math
import os
import random
import struct
import sys
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- palette
CREAM_TOP = (255, 233, 201)
CREAM_BOT = (255, 214, 163)
GLOW = (255, 246, 224)
FUR = (246, 168, 92)        # warm orange tabby
FUR_DARK = (217, 126, 43)   # tabby stripes
FUR_DEEP = (190, 102, 28)
FUR_LIGHT = (255, 227, 179)  # muzzle / chest cream
FUR_PALE = (255, 240, 210)
PINK = (255, 159, 176)      # inner ear
PINK_DEEP = (232, 93, 117)  # nose / yarn
BLUSH = (255, 140, 140)
BROWN = (122, 74, 18)       # outlines / whiskers
DARK = (26, 18, 16)
IRIS = (242, 183, 5)        # honey-amber eyes
IRIS_DEEP = (214, 138, 10)
BASKET = (176, 122, 69)
BASKET_DARK = (138, 90, 46)
BASKET_LIGHT = (201, 143, 82)
YARN = (232, 93, 117)
YARN_LIGHT = (255, 122, 144)
BOW = (232, 74, 95)
LEAF = (120, 170, 90)
WHITE = (255, 255, 255)


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def blend(dst, src, alpha):
    """Blend src colour over dst colour, alpha 0..1."""
    return tuple(int(round(dst[i] + (src[i] - dst[i]) * alpha)) for i in range(3))


class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    # -- low level ------------------------------------------------------
    def _idx(self, x, y):
        return (y * self.w + x) * 3

    def set(self, x, y, colour):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._idx(x, y)
            self.px[i:i + 3] = bytes(colour)

    def get(self, x, y):
        i = self._idx(x, y)
        return (self.px[i], self.px[i + 1], self.px[i + 2])

    def blend_px(self, x, y, colour, alpha):
        if alpha <= 0:
            return
        if alpha >= 1:
            self.set(x, y, colour)
            return
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._idx(x, y)
            for k in range(3):
                self.px[i + k] = clamp(
                    int(round(self.px[i + k] + (colour[k] - self.px[i + k]) * alpha)))

    def hline(self, x0, x1, y, colour):
        """Solid horizontal run (clipped)."""
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = self._idx(x0, y)
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(colour) * n

    def vgrad(self, top, bottom):
        for y in range(self.h):
            t = y / max(1, self.h - 1)
            self.hline(0, self.w - 1, y, lerp(top, bottom, t))

    # -- shapes ---------------------------------------------------------
    def ellipse(self, cx, cy, rx, ry, colour, alpha=1.0):
        """Filled ellipse with a 1px feathered edge."""
        if rx <= 0 or ry <= 0:
            return
        y0 = max(0, int(math.floor(cy - ry)))
        y1 = min(self.h - 1, int(math.ceil(cy + ry)))
        for y in range(y0, y1 + 1):
            dy = (y - cy) / ry
            if abs(dy) >= 1:
                continue
            dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
            x_left = cx - dx
            x_right = cx + dx
            if alpha >= 1.0:
                self.hline(math.ceil(x_left), math.floor(x_right), y, colour)
                # feather the two edge pixels
                self.blend_px(int(math.floor(x_left)), y, colour,
                              x_left - math.floor(x_left) + 0.35
                              if x_left - math.floor(x_left) > 0 else 0.5)
                self.blend_px(int(math.ceil(x_right)), y, colour,
                              math.ceil(x_right) - x_right + 0.35
                              if math.ceil(x_right) - x_right > 0 else 0.5)
            else:
                for x in range(max(0, int(math.floor(x_left))),
                               min(self.w - 1, int(math.ceil(x_right))) + 1):
                    self.blend_px(x, y, colour, alpha)

    def circle(self, cx, cy, r, colour, alpha=1.0):
        self.ellipse(cx, cy, r, r, colour, alpha)

    def disc(self, cx, cy, r, colour, alpha=1.0):
        """Alias used for small soft dots."""
        self.circle(cx, cy, r, colour, alpha)

    def radial_glow(self, cx, cy, r, colour, peak=0.55):
        """Soft radial glow: strongest at centre, fading to 0 at r."""
        x0 = max(0, int(cx - r))
        x1 = min(self.w - 1, int(cx + r))
        y0 = max(0, int(cy - r))
        y1 = min(self.h - 1, int(cy + r))
        for y in range(y0, y1 + 1):
            dy = (y - cy) / r
            for x in range(x0, x1 + 1):
                dx = (x - cx) / r
                d = dx * dx + dy * dy
                if d >= 1:
                    continue
                a = peak * (1.0 - d) * (1.0 - d)
                self.blend_px(x, y, colour, a)

    def polygon(self, points, colour, alpha=1.0):
        """Scanline-filled polygon (no AA on edges, used for small props)."""
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(self.h - 1, int(math.ceil(max(ys))))
        n = len(points)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1p = points[i]
                x2, y2p = points[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    t = (y - y1p) / (y2p - y1p) if y2p != y1p else 0
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                if alpha >= 1.0:
                    self.hline(xs[k], xs[k + 1], y, colour)
                else:
                    for x in range(max(0, int(xs[k])),
                                   min(self.w - 1, int(xs[k + 1])) + 1):
                        self.blend_px(x, y, colour, alpha)

    def thick_line(self, x0, y0, x1, y1, width, colour, alpha=1.0):
        """A thick straight segment, drawn as a chain of discs."""
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist / max(1.0, width * 0.4)) + 1)
        r = width / 2.0
        for s in range(steps + 1):
            t = s / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, colour, alpha)

    def curve(self, points, width, colour, alpha=1.0):
        """Polyline through points (quadratic smoothing via midpoints)."""
        if len(points) < 2:
            return
        for i in range(len(points) - 1):
            self.thick_line(points[i][0], points[i][1],
                            points[i + 1][0], points[i + 1][1],
                            width, colour, alpha)

    def bezier(self, p0, p1, p2, width, colour, alpha=1.0, steps=24):
        pts = []
        for s in range(steps + 1):
            t = s / steps
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            pts.append((x, y))
        self.curve(pts, width, colour, alpha)

    def heart(self, cx, cy, s, colour, alpha=1.0):
        """Heart centred at (cx, cy), size s (half-width)."""
        self.circle(cx - s * 0.45, cy - s * 0.35, s * 0.55, colour, alpha)
        self.circle(cx + s * 0.45, cy - s * 0.35, s * 0.55, colour, alpha)
        self.polygon([(cx - s, cy - s * 0.15), (cx + s, cy - s * 0.15),
                      (cx, cy + s * 1.05)], colour, alpha)

    def sparkle(self, cx, cy, s, colour, alpha=0.9):
        self.polygon([(cx, cy - s), (cx + s * 0.28, cy - s * 0.28),
                      (cx + s, cy), (cx + s * 0.28, cy + s * 0.28),
                      (cx, cy + s), (cx - s * 0.28, cy + s * 0.28),
                      (cx - s, cy), (cx - s * 0.28, cy - s * 0.28)],
                     colour, alpha)

    # -- PNG ------------------------------------------------------------
    def to_png(self):
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)  # filter: none
            raw += self.px[y * stride:(y + 1) * stride]
        comp = zlib.compress(bytes(raw), 6)

        def chunk(typ, data):
            c = struct.pack(">I", len(data)) + typ + data
            c += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
            return c

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


# ---------------------------------------------------------------- helpers
def fluffy_edge(cv, cx, cy, rx, ry, colour, n=46, r=26, squash=1.0):
    """Scalloped fur rim: overlapping discs around an ellipse."""
    for i in range(n):
        t = 2 * math.pi * i / n
        x = cx + math.cos(t) * rx
        y = cy + math.sin(t) * ry * squash
        cv.circle(x, y, r, colour)


def eye(cv, cx, cy, rx, ry):
    """One huge glossy kitten eye, looking slightly up at the viewer."""
    # white of the eye
    cv.ellipse(cx, cy, rx, ry, WHITE)
    # iris: concentric honey rings
    for k in range(9, 0, -1):
        t = k / 9.0
        col = lerp(IRIS_DEEP, IRIS, t)
        cv.ellipse(cx, cy - ry * 0.06, rx * 0.82 * t, ry * 0.86 * t, col)
    # dark rim of iris
    cv.ellipse(cx, cy - ry * 0.06, rx * 0.84, ry * 0.88, (90, 50, 8), alpha=0.0)
    # pupil: tall oval, slightly up — smaller than the iris so the
    # honey colour reads, with a dark rim for definition
    cv.ellipse(cx, cy - ry * 0.10, rx * 0.26, ry * 0.44, DARK)
    # glossy highlights: one big, one small
    cv.circle(cx - rx * 0.34, cy - ry * 0.42, rx * 0.26, WHITE)
    cv.circle(cx + rx * 0.30, cy + ry * 0.34, rx * 0.13, WHITE, alpha=0.95)
    # upper lash line
    cv.bezier((cx - rx * 0.95, cy - ry * 0.28), (cx, cy - ry * 1.18),
              (cx + rx * 0.95, cy - ry * 0.28), 7, BROWN, alpha=0.85)
    # three little lashes at the outer corner
    for dx, dy, ln in ((-1, 0, 1.0), (-0.8, -0.35, 0.85), (-0.55, -0.6, 0.7)):
        sx = cx + dx * rx
        sy = cy + dy * ry
        cv.thick_line(sx, sy, sx - 16 * ln, sy - 20 * ln, 5, BROWN, alpha=0.8)


def stripe(cv, x, y, length, angle_deg, width, colour=FUR_DARK):
    a = math.radians(angle_deg)
    dx = math.cos(a) * length / 2
    dy = math.sin(a) * length / 2
    px, py = -dy, dx
    n = math.hypot(px, py) or 1
    px, py = px / n * width / 2, py / n * width / 2
    cv.polygon([(x - dx + px, y - dy + py), (x + dx + px, y + dy + py),
                (x + dx - px, y + dy - py), (x - dx - px, y - dy - py)],
               colour)


def paw(cv, cx, cy, rx, ry):
    """A front paw with three pink toe beans along its lower edge."""
    cv.ellipse(cx, cy, rx, ry, FUR)
    cv.ellipse(cx, cy + ry * 0.18, rx * 0.82, ry * 0.62, FUR_LIGHT)
    # toe beans in an arc along the bottom edge
    for dx, dy in ((-0.45, 0.52), (0.0, 0.62), (0.45, 0.52)):
        cv.ellipse(cx + dx * rx, cy + dy * ry, rx * 0.15, ry * 0.18, PINK_DEEP)
    cv.ellipse(cx, cy + ry * 0.28, rx * 0.26, ry * 0.20, PINK_DEEP, alpha=0.9)


def butterfly(cv, cx, cy, s, flip=1):
    """Tiny pastel butterfly, wings tilted, hovering by the ear."""
    for side in (-1, 1):
        w = s * (1.15 if side == flip else 0.95)
        cv.ellipse(cx + side * s * 0.62, cy - s * 0.42, w * 0.62, s * 0.55,
                   (255, 183, 213) if side == flip else (255, 205, 225))
        cv.ellipse(cx + side * s * 0.55, cy + s * 0.42, w * 0.45, s * 0.38,
                   (255, 205, 225) if side == flip else (255, 183, 213))
    cv.ellipse(cx, cy, s * 0.14, s * 0.55, (90, 60, 40))
    cv.bezier((cx, cy - s * 0.5), (cx - s * 0.3, cy - s * 1.0),
              (cx - s * 0.55, cy - s * 1.15), 3, (90, 60, 40))
    cv.bezier((cx, cy - s * 0.5), (cx + s * 0.3, cy - s * 1.0),
              (cx + s * 0.55, cy - s * 1.15), 3, (90, 60, 40))


# ---------------------------------------------------------------- picture
def draw():
    rng = random.Random(20261206)
    cv = Canvas(W, H)

    # --- warm sunny backdrop -------------------------------------------
    cv.vgrad(CREAM_TOP, CREAM_BOT)
    cv.radial_glow(250, 210, 420, GLOW, peak=0.75)
    cv.radial_glow(790, 830, 380, (255, 200, 130), peak=0.28)

    # soft bokeh dots, out of focus, never competing with the cat
    for (bx, by, br, col, al) in [
            (150, 330, 30, (255, 255, 255), 0.28),
            (880, 260, 38, (255, 255, 255), 0.24),
            (920, 520, 24, (255, 190, 170), 0.30),
            (90, 620, 28, (255, 210, 150), 0.25),
            (830, 120, 22, (255, 255, 255), 0.28),
            (60, 180, 18, (255, 255, 255), 0.25),
            (960, 700, 30, (255, 220, 180), 0.20)]:
        cv.circle(bx, by, br, col, alpha=al)

    # tiny floating hearts + sparkles in the air
    for (hx, hy, hs, al) in [(140, 430, 16, 0.55), (905, 380, 13, 0.5),
                             (840, 640, 11, 0.45), (120, 760, 12, 0.4)]:
        cv.heart(hx, hy, hs, (255, 120, 150), alpha=al)
    for (sx, sy, ss) in [(300, 150, 12), (700, 130, 10), (940, 440, 11),
                         (80, 480, 9), (620, 90, 8)]:
        cv.sparkle(sx, sy, ss, WHITE, alpha=0.75)

    # --- floor shadow ----------------------------------------------------
    cv.ellipse(512, 948, 330, 42, (190, 120, 60), alpha=0.28)

    # --- basket (behind the cat, rim low so the kitten towers over it) --
    cv.polygon([(196, 700), (828, 700), (772, 960), (252, 960)], BASKET)
    cv.ellipse(512, 700, 318, 62, BASKET_LIGHT)
    # weave: horizontal bands + vertical strands
    for y in (760, 820, 880, 930):
        cv.thick_line(214, y, 810, y, 10, BASKET_DARK, alpha=0.55)
    for x in range(268, 772, 52):
        cv.bezier((x, 712), (x + 8, 830), (x - 6, 955), 9, BASKET_DARK, alpha=0.4)
    # rim: light band with a soft inner shadow, no dark hole
    cv.ellipse(512, 694, 312, 54, BASKET_LIGHT, alpha=0.95)
    cv.ellipse(512, 702, 282, 42, BASKET_DARK, alpha=0.22)

    # --- tail curling up beside the basket ------------------------------
    cv.bezier((742, 930), (860, 860), (880, 700), 46, FUR)
    cv.bezier((742, 930), (860, 860), (880, 700), 46, FUR_LIGHT, alpha=0.0)
    for (tx, ty, ang) in [(838, 838, 55), (868, 780, 70), (878, 716, 85)]:
        stripe(cv, tx, ty, 52, ang, 20)
    cv.circle(882, 668, 26, FUR)

    # --- body: sitting kitten, chest forward -----------------------------
    cv.ellipse(512, 780, 235, 190, FUR)
    cv.ellipse(512, 800, 150, 150, FUR_LIGHT)
    # tabby stripes on the shoulders
    stripe(cv, 350, 700, 70, -35, 16)
    stripe(cv, 674, 700, 70, 35, 16)
    stripe(cv, 330, 770, 60, -55, 14)
    stripe(cv, 694, 770, 60, 55, 14)

    # --- yarn ball by the left paw ---------------------------------------
    cv.circle(232, 884, 62, YARN)
    cv.bezier((182, 848), (232, 824), (282, 852), 6, YARN_LIGHT)
    cv.bezier((176, 884), (232, 864), (288, 888), 6, (200, 60, 90))
    cv.bezier((184, 922), (232, 940), (282, 920), 6, YARN_LIGHT)
    cv.bezier((196, 830), (232, 918), (268, 934), 5, (200, 60, 90), alpha=0.8)
    cv.circle(214, 858, 10, WHITE, alpha=0.4)
    # loose strand curling up to the left paw
    cv.bezier((290, 862), (350, 812), (392, 770), 6, YARN)

    # --- ears -------------------------------------------------------------
    # left ear (viewer left)
    cv.polygon([(352, 400), (322, 216), (470, 316)], FUR)
    cv.polygon([(372, 372), (352, 262), (440, 322)], PINK)
    cv.polygon([(372, 372), (352, 262), (440, 322)], (255, 120, 150), alpha=0.35)
    # right ear
    cv.polygon([(672, 400), (702, 216), (554, 316)], FUR)
    cv.polygon([(652, 372), (672, 262), (584, 322)], PINK)
    # ear tufts
    for (tx, ty) in [(330, 250), (346, 232), (694, 250), (678, 232)]:
        cv.circle(tx, ty, 12, FUR_LIGHT, alpha=0.9)

    # --- head: big, round, fluffy ----------------------------------------
    fluffy_edge(cv, 512, 520, 252, 228, FUR, n=52, r=30)
    cv.ellipse(512, 520, 252, 228, FUR)
    # cream muzzle + cheeks
    cv.ellipse(512, 596, 168, 118, FUR_LIGHT)
    cv.ellipse(512, 560, 200, 96, FUR_PALE, alpha=0.55)
    # forehead tabby stripes
    stripe(cv, 512, 330, 64, 90, 18)
    stripe(cv, 452, 342, 56, 68, 15)
    stripe(cv, 572, 342, 56, 112, 15)
    stripe(cv, 402, 380, 48, 48, 13)
    stripe(cv, 622, 380, 48, 132, 13)
    # cheek stripes
    stripe(cv, 300, 560, 44, 18, 11)
    stripe(cv, 724, 560, 44, 162, 11)
    stripe(cv, 306, 606, 40, 8, 10)
    stripe(cv, 718, 606, 40, 172, 10)

    # --- eyes: huge, honey-amber, looking up at you ----------------------
    eye(cv, 408, 508, 62, 72)
    eye(cv, 616, 508, 62, 72)

    # --- blush ------------------------------------------------------------
    cv.ellipse(330, 606, 34, 20, BLUSH, alpha=0.5)
    cv.ellipse(694, 606, 34, 20, BLUSH, alpha=0.5)

    # --- nose + mouth ------------------------------------------------------
    cv.ellipse(512, 568, 26, 15, PINK_DEEP)
    cv.polygon([(512, 580), (488, 562), (536, 562)], PINK_DEEP)
    cv.circle(506, 562, 7, (255, 150, 168), alpha=0.6)
    # little "w" mouth
    cv.bezier((512, 582), (496, 606), (478, 600), 6, BROWN, alpha=0.85)
    cv.bezier((512, 582), (528, 606), (546, 600), 6, BROWN, alpha=0.85)

    # --- whiskers: short, softly curved, never crossing the background ---
    for side in (-1, 1):
        base_x = 512 + side * 158
        for dy, tilt in ((-16, -18), (4, -2), (24, 12)):
            cv.bezier((base_x, 592 + dy),
                      (base_x + side * 55, 590 + dy + tilt * 0.35),
                      (base_x + side * 118, 584 + dy + tilt),
                      3, (110, 78, 48), alpha=0.55)

    # --- bow on the right ear ----------------------------------------------
    bx, by = 640, 330
    cv.polygon([(bx, by), (bx + 52, by - 30), (bx + 52, by + 30)], BOW)
    cv.polygon([(bx, by), (bx - 52, by - 30), (bx - 52, by + 30)], BOW)
    cv.circle(bx, by, 15, (200, 40, 60))
    cv.circle(bx - 4, by - 4, 5, WHITE, alpha=0.6)

    # --- butterfly resting ON the left ear tip ------------------------------
    butterfly(cv, 336, 244, 34, flip=1)

    # --- front paws up on the basket rim ------------------------------------
    paw(cv, 420, 716, 62, 46)
    paw(cv, 604, 716, 62, 46)

    # --- a few soft fur strokes on the head for texture ----------------------
    for i in range(60):
        x = 300 + rng.random() * 424
        y = 330 + rng.random() * 330
        # only strokes inside the head ellipse
        if ((x - 512) / 250) ** 2 + ((y - 520) / 226) ** 2 > 0.92:
            continue
        ln = 8 + rng.random() * 10
        ang = rng.uniform(-0.6, 0.6)
        cv.thick_line(x, y, x + math.cos(ang) * ln, y + math.sin(ang) * ln + 4,
                      2, FUR_DARK, alpha=0.16)

    # --- gentle vignette to keep the eye on the cat --------------------------
    cv.radial_glow(512, 512, 760, (255, 220, 170), peak=0.0)
    return cv


def main():
    out = os.environ.get("OUTPUT_PATH", "/output/entry.png")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    cv = draw()
    data = cv.to_png()
    with open(out, "wb") as f:
        f.write(data)
    size = len(data)
    print(f"wrote {out}: {W}x{H} PNG, {size} bytes "
          f"({size / 1048576:.2f} MiB, limit 1048576)")
    assert size <= 1048576, "image over the 1 MiB cap"
    assert W <= 1024 and H <= 1024
    return 0


if __name__ == "__main__":
    sys.exit(main())
