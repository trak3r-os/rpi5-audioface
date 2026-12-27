"""Drawing kit for the overview film: an antialiased 1920x1080 canvas with a transform stack, easing helpers, cables
with the signal moving inside, the front panel, and the gear (all drawn here, no photos).

Everything is drawn at S times the output size and reduced, which gives smooth edges with plain Pillow. Coordinates are
pixels of a 1920x1080 frame; `Cv.at()` pushes a translation, a scale and an opacity, so that a drawing made around
(0, 0) can be shown at any place and size.

The colours, the front panel and the lettering are those of the project's web pages (tools/manual/*.css). The letters
are Titillium Web, under the SIL Open Font License 1.1: tools/hosts/akai-force-panel/fonts/OFL.txt.
"""
import math
from contextlib import contextmanager
from functools import cache
from pathlib import Path as File

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, S = 1920, 1080, 2
ROOT = File(__file__).resolve().parents[2]
TITILLIUM = ROOT / "tools/hosts/akai-force-panel/fonts"
DEJAVU = File("/usr/share/fonts/truetype/dejavu")

BERRY, WINE, NIGHT, BOARD = "#b3123f", "#8d0c30", "#140a0e", "#171316"
PAPER, TINT, LINE, INK, QUIET, WHITE = "#ffffff", "#f7edf0", "#e6d5da", "#1c1115", "#66535a", "#ffffff"
GOLD, BRASS, ICE, ROSE, GLASS = "#dcb75f", "#b98a2c", "#d5f5ff", "#ffd3de", "#02090d"
METAL, STEEL, KEYCAP = "#cfc8cb", "#8d8589", "#352d31"


# ------------------------------------------------------------------------------------------------ easing

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def seg(t, a, b):
    """Progress 0..1 of time t through the window [a, b]."""
    return clamp((t - a) / (b - a)) if b > a else (1.0 if t >= a else 0.0)


def e_out(p):
    return 1 - (1 - clamp(p)) ** 3


def e_io(p):
    p = clamp(p)
    return p * p * (3 - 2 * p)


def e_back(p, s=1.4):
    """Ease-out with a small overshoot."""
    q = clamp(p) - 1
    return 1 + (s + 1) * q ** 3 + s * q ** 2


def lerp(a, b, p):
    return a + (b - a) * p


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def mix(c1, c2, a):
    """Colour c1 at opacity a over colour c2."""
    if a >= 0.999:
        return c1
    return "#%02x%02x%02x" % tuple(round(x * a + y * (1 - a)) for x, y in zip(rgb(c1), rgb(c2)))


# ------------------------------------------------------------------------------------------------ canvas

@cache
def blurred(w, h, r, blur):
    """The soft shadow of a rounded box, an eighth of its size."""
    pad = blur * 2
    small = Image.new("L", (max(1, (w + 2 * pad) // 8), max(1, (h + 2 * pad) // 8)))
    ImageDraw.Draw(small).rounded_rectangle([pad / 8, pad / 8, (pad + w) / 8, (pad + h) / 8], r / 8, fill=255)
    return small.filter(ImageFilter.GaussianBlur(blur / 16))


class Cv:
    _fonts = {}

    def __init__(self, bg=PAPER):
        self.bg = bg
        self.im = Image.new("RGB", (W * S, H * S), bg)
        self.d = ImageDraw.Draw(self.im)
        self.ox = self.oy = 0.0
        self.k = 1.0
        self.a = 1.0

    # transform stack ------------------------------------------------------------------------------
    @contextmanager
    def at(self, x=0.0, y=0.0, s=1.0, a=1.0):
        saved = (self.ox, self.oy, self.k, self.a)
        self.ox += x * self.k
        self.oy += y * self.k
        self.k *= s
        self.a *= a
        try:
            yield self
        finally:
            self.ox, self.oy, self.k, self.a = saved

    def col(self, c):
        return mix(c, self.bg, self.a) if self.a < 0.999 else c

    def px(self, x, y):
        return ((self.ox + x * self.k) * S, (self.oy + y * self.k) * S)

    def lw(self, w):
        return max(1, round(w * abs(self.k) * S))

    def box(self, x0, y0, x1, y1):
        """Two corners in canvas pixels, in order: a negative scale turns a drawing half way round."""
        (a, b), (c, d) = self.px(x0, y0), self.px(x1, y1)
        return [min(a, c), min(b, d), max(a, c), max(b, d)]

    # primitives -----------------------------------------------------------------------------------
    def rect(self, x0, y0, x1, y1, fill=None, outline=None, r=0, w=2):
        r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
        self.d.rounded_rectangle(self.box(x0, y0, x1, y1), r * abs(self.k) * S, fill=self.col(fill) if fill else None,
                                 outline=self.col(outline) if outline else None, width=self.lw(w))

    def shadow(self, x0, y0, x1, y1, r=20, blur=40, dy=22, alpha=0.35):
        k = abs(self.k) * S
        w, h, b = (max(8, round(v * k)) for v in (x1 - x0, y1 - y0, blur))
        mask = blurred(w, h, round(r * k), b)
        size = (w + 4 * b, h + 4 * b)
        X, Y = self.box(x0, y0, x1, y1)[:2]
        Y += dy * k
        mask = mask.resize(size, Image.Resampling.BILINEAR).point([round(v * alpha * self.a) for v in range(256)])
        self.im.paste("#000000", (round(X) - 2 * b, round(Y) - 2 * b), mask)

    def circle(self, x, y, r, fill=None, outline=None, w=2):
        self.d.ellipse(self.box(x - r, y - r, x + r, y + r), fill=self.col(fill) if fill else None,
                       outline=self.col(outline) if outline else None, width=self.lw(w))

    def arc(self, x, y, r, a0, a1, color, w=6):
        (a, b), (c, d) = self.px(x - r, y - r), self.px(x + r, y + r)
        self.d.arc([a, b, c, d], a0, a1, fill=self.col(color), width=self.lw(w))

    def pie(self, x, y, r, a0, a1, fill):
        (a, b), (c, d) = self.px(x - r, y - r), self.px(x + r, y + r)
        self.d.pieslice([a, b, c, d], a0, a1, fill=self.col(fill))

    def poly(self, pts, fill):
        self.d.polygon([self.px(x, y) for x, y in pts], fill=self.col(fill))

    def line(self, pts, color, w=6, caps=True):
        P = [self.px(x, y) for x, y in pts]
        if len(P) > 6 and caps:       # a curve: its outline, as thick lines of many pieces leave cracks
            half = w * abs(self.k) * S / 2
            self.d.polygon(aside(P, half) + aside(P, -half)[::-1], fill=self.col(color))
        else:
            self.d.line(P, fill=self.col(color), width=self.lw(w), joint="curve")
        if caps:
            rr = w * abs(self.k) * S / 2
            for x, y in (P[0], P[-1]):
                self.d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=self.col(color))

    def font(self, size, bold=False, mono=False):
        key = (max(1, round(size)), bold, mono)
        if key not in Cv._fonts:
            path = DEJAVU / "DejaVuSansMono.ttf" if mono else \
                TITILLIUM / f"TitilliumWeb-{'SemiBold' if bold else 'Regular'}.ttf"
            Cv._fonts[key] = ImageFont.truetype(str(path), key[0])
        return Cv._fonts[key]

    def tw(self, s, size, bold=False, mono=False):
        """Width of a string at the given size (ignores the current scale)."""
        return self.font(size * S, bold, mono).getlength(s) / S

    def text(self, x, y, s, size=48, color=INK, bold=False, mono=False, anchor="ls"):
        """`y` is the baseline, or the middle of the small letters with an anchor that ends in "m"."""
        if anchor[1] == "m":
            anchor, y = anchor[0] + "s", y + size * 0.3
        self.d.text(self.px(x, y), s, font=self.font(size * self.k * S, bold, mono), fill=self.col(color),
                    anchor=anchor)

    def pic(self, img, x, y, w, smooth=True, r=0):
        """Paste an image with its corner at (x, y), w wide. Returns its height."""
        h = w * img.height / img.width
        (a, b), (c, d) = self.px(x, y), self.px(x + w, y + h)
        a, b, c, d = round(a), round(b), round(c), round(d)
        if c <= a or d <= b:
            return h
        made = img.resize((c - a, d - b), Image.Resampling.BICUBIC if smooth else Image.Resampling.NEAREST)
        mask = None
        if self.a < 0.999 or r:
            mask = Image.new("L", made.size, 0 if r else round(255 * self.a))
            if r:
                ImageDraw.Draw(mask).rounded_rectangle([0, 0, made.width - 1, made.height - 1], r * self.k * S,
                                                       fill=round(255 * self.a))
        self.im.paste(made, (a, b), mask)
        return h

    def done(self):
        return self.im.reduce(S)


# ------------------------------------------------------------------------------------------------ cables

def bezier(p0, p1, p2, p3, n=48):
    return [tuple((1 - u) ** 3 * a + 3 * u * (1 - u) ** 2 * b + 3 * u * u * (1 - u) * c + u ** 3 * d
                  for a, b, c, d in zip(p0, p1, p2, p3)) for u in (i / n for i in range(n + 1))]


class Path:
    """A polyline that knows its length, so that a part of it can be drawn."""

    def __init__(self, pts):
        self.p = [tuple(p) for p in pts]
        self.cum = [0.0]
        for a, b in zip(self.p, self.p[1:]):
            self.cum.append(self.cum[-1] + math.dist(a, b))
        self.L = self.cum[-1]

    def at(self, d):
        d = clamp(d, 0, self.L)
        i = next((n for n in range(1, len(self.cum)) if self.cum[n] >= d), len(self.cum) - 1)
        a, b = self.p[i - 1], self.p[i]
        u = (d - self.cum[i - 1]) / max(1e-6, self.cum[i] - self.cum[i - 1])
        return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)

    def part(self, d0, d1):
        return [self.at(d0), *(p for p, d in zip(self.p, self.cum) if d0 < d < d1), self.at(d1)]


def across(a, b, bend=0.5):
    """A cable that leaves and arrives level, as on the web page."""
    dx = (b[0] - a[0]) * bend
    return Path(bezier(a, (a[0] + dx, a[1]), (b[0] - dx, b[1]), b))


def upright(a, b, bend=0.5):
    """The same, for one that leaves and arrives from above or below."""
    dy = (b[1] - a[1]) * bend
    return Path(bezier(a, (a[0], a[1] + dy), (b[0], b[1] - dy), b))


def wire(c, path, prog=1.0, t=0.0, flow=1.0, color=BERRY, inside=WHITE, w=16, speed=190.0, both=False, gap=62.0):
    """A cable, drawn up to `prog`, with the signal moving inside it: from its start to its end, or backwards with a
    negative speed; `both` puts one lane each way."""
    if prog <= 0.002:
        return
    end = path.L * clamp(prog)
    c.line(path.part(0, end), color, w)
    if flow <= 0.01:
        return
    ink, dash = mix(inside, color, flow), gap * 0.34
    for lane in ((-1, 1) if both else (0,)):
        way = speed * (lane or 1)
        d = (t * way) % gap - gap
        while d < end:
            d0, d1 = max(d, 3), min(d + dash, end - 3)
            if d1 - d0 > 2:
                pts = path.part(d0, d1)
                if lane:
                    pts = aside(pts, lane * w * 0.22)
                c.line(pts, ink, w * (0.2 if lane else 0.3))
            d += gap


def aside(pts, off):
    """The same line, `off` to its side."""
    out = []
    for i, (x, y) in enumerate(pts):
        (xa, ya), (xb, yb) = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        n = math.hypot(xb - xa, yb - ya) or 1
        out.append((x - (yb - ya) / n * off, y + (xb - xa) / n * off))
    return out


def plug(c, x, y, way="right", body=BOARD, s=1.0):
    """The end of a USB cable, with its tip at (x, y)."""
    dx, dy = {"right": (1, 0), "left": (-1, 0), "down": (0, 1), "up": (0, -1)}[way]
    with c.at(x, y, s):
        for a, b, half, fill in ((-18, 0, 9, METAL), (-62, -18, 15, body)):
            xs, ys = sorted((dx * a, dx * b)), sorted((dy * a, dy * b))
            c.rect(xs[0] - half * abs(dy), ys[0] - half * abs(dx), xs[1] + half * abs(dy), ys[1] + half * abs(dx), fill,
                   r=5)


# ------------------------------------------------------------------------------------------------ the front panel

@cache
def cap(size):
    """The top of the knob: light falling from one side."""
    y, x = np.mgrid[0:size, 0:size] / max(1, size - 1)
    p = ((x + y) / 2)[..., None]
    top, low = np.array(rgb("#f4f1f3")), np.array(rgb("#b9b2b5"))
    return Image.fromarray((top * (1 - p) + low * p).astype("uint8"))


@cache
def disc(size):
    big = Image.new("L", (size * 2, size * 2))
    ImageDraw.Draw(big).ellipse([0, 0, size * 2 - 1, size * 2 - 1], fill=255)
    return big.reduce(2)


def knob(c, x, y, r, angle=0.0, press=0.0):
    """The encoder: a milled ring, a cap, and a line that shows where it points."""
    c.shadow(x - r, y - r, x + r, y + r, r, blur=r * 0.22, dy=r * (0.16 - 0.1 * press), alpha=0.75)
    with c.at(x, y, 1 - 0.045 * press):
        c.circle(0, 0, r, "#7f787b")
        for step in range(45):
            c.pie(0, 0, r, step * 8 + angle, step * 8 + 4 + angle, "#b7b2b4")
        inner = r * 0.83
        X, Y = c.px(-inner, -inner)
        size = round(2 * inner * c.k * S)
        c.im.paste(cap(size), (round(X), round(Y)), disc(size))
        a = math.radians(angle - 90)
        c.line([(r * d * math.cos(a), r * d * math.sin(a)) for d in (0.42, 0.7)], BERRY, r * 0.095)


OLED_AT = (-358, -156, 512)      # where the picture is on the panel: left, top and width


def panel(c, img, angle=0.0, press=0.0, back=0.0, bg=BERRY, shadow=0.55):
    """The front panel, 796x460 around (0, 0): the OLED, the encoder and its two buttons."""
    if shadow:
        c.shadow(-398, -230, 398, 230, 20, blur=46, dy=26, alpha=shadow)
    c.rect(-398, -230, 398, 230, BOARD, r=20)
    for x in (-370, 370):
        c.circle(x, -202, 14, GOLD)
        c.circle(x, -202, 9, bg)
    for pin in range(9):
        c.circle(28 * (pin - 4), -202, 7, GOLD)
        c.circle(28 * (pin - 4), -202, 3, BOARD)
    c.rect(-370, -168, 166, 112, GLASS, "#3a3337", r=7, w=1)
    if img is not None:
        c.pic(img, *OLED_AT, smooth=False)
    knob(c, 282, -32, 88, angle, press)
    for x, label, lit in ((-370, "Confirm", 0.0), (-232, "Back", back)):
        c.rect(x, 142, x + 122, 196, mix(ICE, KEYCAP, lit), r=9)
        c.text(x + 61, 168, label, 23, mix(NIGHT, WHITE, lit), anchor="mm")


# ------------------------------------------------------------------------------------------------ the gear
# Each is drawn around (0, 0) at scale 1; `t` moves its lights, `on` is whether sound goes through it.

def small_knob(c, x, y, r, a, body="#2d262a", mark=WHITE):
    c.circle(x, y, r, body)
    c.line([(x, y), (x + r * 0.8 * math.cos(a), y + r * 0.8 * math.sin(a))], mark, max(2, r * 0.22))


def leds(c, x, y, n, level, h=9, gap=4, w=14, on=GOLD, top=BERRY, off="#3b3337"):
    """A column of n lights from y upwards."""
    for i in range(n):
        lit = level * n > i
        c.rect(x - w / 2, y - (i + 1) * (h + gap) + gap, x + w / 2, y - i * (h + gap),
               (top if i >= n - 1 else on) if lit else off, r=2)


def beatwave(t, k, on=1.0):
    return on * (0.25 + 0.7 * abs(math.sin(t * math.pi / 0.6 * (1 if k % 2 else 0.5) + k * 1.7)))


def mixer(c, t=0.0, on=1.0):
    """A small desk seen from above, 300x220."""
    c.rect(-150, -110, 150, 110, "#2a2327", r=16)
    c.rect(-150, -110, 150, -92, "#3a3136", r=9)
    for i in range(5):
        x = -116 + i * 46
        for k in range(3):
            small_knob(c, x, -66 + k * 32, 11, i * 1.1 + k * 2 + 0.6, [GOLD, METAL, METAL][k], "#2a2327")
        c.rect(x - 3, 22, x + 3, 98, "#120d10", r=3)
        y = 60 + 24 * math.sin(i * 2.1 + 0.5)
        c.rect(x - 13, y - 9, x + 13, y + 9, WHITE, r=4)
        c.line([(x - 9, y), (x + 9, y)], BERRY, 3, caps=False)
    for k in range(2):
        leds(c, 112 + k * 20, 98, 13, beatwave(t, k + 1, on))


def piano(c, x0, y0, x1, y1, n, press=()):
    kw = (x1 - x0) / n
    c.rect(x0 - 3, y0 - 3, x1 + 3, y1 + 3, "#120d10", r=4)
    for i in range(n):
        c.rect(x0 + i * kw + 1, y0, x0 + (i + 1) * kw - 1, y1, ROSE if i in press else "#fbf7f8", r=3)
    for i in range(n - 1):
        if i % 7 in (0, 1, 3, 4, 5):
            x = x0 + (i + 1) * kw
            c.rect(x - kw * 0.29, y0, x + kw * 0.29, y0 + (y1 - y0) * 0.6, "#1d1619", r=2)


def tune(t, on=1.0):
    """The keys that are down: a little pattern, one per beat."""
    return ((2, 4, 6, 9, 8, 4, 6, 1)[int(t / 0.6) % 8],) if on > 0.5 and t % 0.6 < 0.42 else ()


def synth(c, t=0.0, on=1.0):
    """A desktop synth with keys, 340x200."""
    c.rect(-170, -100, 170, 100, "#efe6e9", r=16)
    c.rect(-170, -100, 170, 100, None, "#cdbfc4", r=16, w=3)
    c.rect(-150, -82, -46, -26, GLASS, r=5)
    c.line([(-142 + i * 4, -54 + 17 * on * math.sin(t * 6 + i * 0.42) * math.sin(i * 0.131)) for i in range(25)],
           ICE, 3, caps=False)
    for i in range(6):
        small_knob(c, -22 + i * 33, -54, 12, i * 1.3 + 0.7 + (t if i == 2 else 0), BERRY if i == 2 else "#2d262a")
    piano(c, -150, -6, 150, 84, 11, tune(t, on))


def keyboard(c, t=0.0, on=1.0):
    """A MIDI keyboard, 380x130."""
    c.rect(-190, -65, 190, 65, "#2a2327", r=14)
    for i in range(4):
        c.rect(-176 + (i % 2) * 30, -48 + (i // 2) * 30, -150 + (i % 2) * 30, -22 + (i // 2) * 30,
               BERRY if on and int(t / 0.3) % 4 == i else "#4a3f44", r=5)
    small_knob(c, -162, 36, 11, 0.8, METAL, "#2a2327")
    small_knob(c, -132, 36, 11, 2.4, METAL, "#2a2327")
    piano(c, -104, -48, 176, 50, 12, tune(t + 0.6, on))


def pedal(c, t=0.0, on=1.0):
    """A guitar processor, 250x190."""
    c.rect(-125, -95, 125, 95, "#7d7378", r=16)
    c.rect(-125, -95, 125, 87, "#938a8e", r=16)
    c.rect(-104, -78, 24, -10, GLASS, r=6)
    for i in range(11):
        h = 6 + 46 * beatwave(t, i, on)
        c.rect(-95 + i * 10.4, -18 - h, -88 + i * 10.4, -18, ICE, r=1)
    for i in range(2):
        small_knob(c, 58 + i * 40, -44, 15, 1 + i * 2, BOARD)
    for i in range(4):
        x = -88 + i * 59
        c.circle(x, 42, 21, METAL)
        c.circle(x, 42, 14, "#e9e3e6")
        c.circle(x, 8, 4, BERRY if i == 1 and on else "#5e5459")


def speaker(c, t=0.0, on=1.0, wave=BERRY):
    """A powered monitor, 130x190, with its sound."""
    push = on * max(0.0, 1 - (t % 0.6) / 0.25)
    c.rect(-65, -95, 65, 95, "#2a2327", r=14)
    c.circle(0, -52, 20, "#4a3f44")
    c.circle(0, -52, 9, METAL)
    c.circle(0, 30, 46, "#4a3f44")
    c.circle(0, 30, 38 + 1.5 * push, "#1a1417")
    c.circle(0, 30, 15 + 3 * push, METAL)
    c.circle(0, 84, 3, GOLD if on else "#4a3f44")
    if on > 0.05:
        for i in range(2):
            p = (t / 1.2 + i / 2) % 1
            c.arc(40, 0, 58 + 60 * p, -38, 38, mix(wave, c.bg, on * (1 - p) * clamp(p * 6)), 8)


def laptop(c, t=0.0, on=1.0, tracks=5, since=0.0):
    """A computer that records from the second `since`, 420x290."""
    c.rect(-186, -150, 186, 98, "#2a2327", r=16)
    c.rect(-172, -136, 172, 84, "#fbf6f7", r=5)
    c.rect(-172, -136, 172, -112, "#eadde1", r=5)
    c.poly([(-160, -131), (-160, -117), (-149, -124)], BERRY if on else STEEL)
    head = -100 + ((t - since) * 46) % 262 if on else -100
    h = 184 / tracks
    for k in range(tracks):
        y = -106 + k * h
        c.rect(-172, y, -106, y + h - 4, "#eadde1")
        c.circle(-156, y + h / 2 - 2, 5, BERRY)
        c.rect(-144, y + h / 2 - 5, -144 + 32 * beatwave(t, k, on), y + h / 2 + 1, INK, r=2)
        end = head if on else -100
        if end > -98:
            c.rect(-100, y + 1, end, y + h - 5, ROSE, r=3)
            mid, amp = y + h / 2 - 2, h * 0.34
            n = int((end + 100) / 5)
            for i in range(n):
                a = amp * (0.2 + 0.8 * abs(math.sin(i * (0.33 + 0.07 * k) + k) * math.sin(i * 0.11 + 2 * k)))
                c.line([(-97 + i * 5, mid - a), (-97 + i * 5, mid + a)], BERRY, 2.5, caps=False)
    c.line([(head, -110), (head, 80)], INK, 2.5, caps=False)
    c.rect(-218, 98, 218, 122, METAL, r=11)
    c.rect(-218, 98, 218, 107, "#e2dcdf", r=4)
    c.rect(-38, 98, 38, 106, "#a79fa3", r=4)


def usb_c(c, x, y, way="down", w=44, h=30):
    """A USB-C socket seen from above, open to that side."""
    c.rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2, METAL, r=7)
    lip = y + h / 2 - 7 if way == "down" else y - h / 2
    c.rect(x - w / 2 + 6, lip, x + w / 2 - 6, lip + 7, "#2a2327", r=3)


def pi5(c, t=0.0, on=1.0, cooler=False):
    """A Raspberry Pi 5 from above at 5 px per mm: 425x280, its USB-A and Ethernet sockets to the right."""
    c.rect(-212, -140, 212, 140, "#1d7a49", r=16)
    c.rect(-212, -140, 212, 140, None, "#155c37", r=16, w=3)
    for x in (-195, 95):
        for y in (-122, 122):
            c.circle(x, y, 13, GOLD)
            c.circle(x, y, 7.5, c.bg)
    c.rect(-177, -136, 78, -109, "#1b1518", r=3)
    for i in range(20):
        for y in (-129, -116):
            c.rect(-173 + i * 12.6, y - 3, -167 + i * 12.6, y + 3, GOLD)
    c.rect(-172, -94, -112, -42, METAL, r=4)                                  # wireless module
    c.rect(-96, -52, 2, 46, METAL, r=8)                                       # processor
    c.rect(-84, -40, -10, 34, "#e8e2e5", r=5)
    c.rect(22, -56, 72, 12, "#1b1518", r=3)                                   # memory
    c.rect(24, 34, 74, 84, "#1b1518", r=3)                                    # input and output chip
    c.rect(-198, -28, -184, 50, "#efe6e9", r=3)                               # flat cable to the left
    for x in (-34, 4):
        c.rect(x, 76, x + 13, 138, "#efe6e9", r=3)                            # cameras and displays
    for i in range(16):
        c.rect(-160 + (i * 37) % 68, 0 + (i * 23) % 72, -152 + (i * 37) % 68, 5 + (i * 23) % 72, "#0f4a2b", r=1)
    for y0, y1 in ((-134, -62), (-44, 28)):                                   # USB-A
        c.rect(118, y0, 226, y1, METAL, "#a59da1", r=5, w=2)
        c.rect(128, y0 + 12, 214, y1 - 12, "#dcd5d8", r=3)
    c.rect(112, 48, 224, 130, "#dcd5d8", "#a59da1", r=5, w=2)                 # Ethernet
    usb_c(c, -156, 131)
    c.rect(-100, 118, -66, 146, METAL, r=5)                                   # one of the two small HDMI sockets
    c.circle(-204, 78, 4, "#7be08f" if on and int(t * 6) % 5 else "#1d5a36")
    c.circle(-204, 92, 4, "#ff5a5a" if not on else "#5a2020")
    if cooler:
        active_cooler(c, t, on)


PI_USB = ((226, -98), (226, -26), (226, 10))              # USB-A sockets, to the right
PI_USBC = (-156, 146)                                     # the USB-C socket, below


def active_cooler(c, t=0.0, on=1.0):
    """A heat sink with a fan, over the processor."""
    c.shadow(-150, -72, 84, 92, 8, blur=12, dy=6, alpha=0.4)
    c.rect(-150, -72, 84, 92, "#ded7da", r=9)
    for i in range(10):
        c.rect(-142 + i * 11, -62, -137 + i * 11, 82, "#a79fa3", r=2)
    c.circle(20, 10, 60, "#2a2327")
    c.circle(20, 10, 53, "#120d10")
    for k in range(7):
        a = t * 9 * on + k * math.tau / 7
        c.line([(20 + d * math.cos(a + d * 0.016), 10 + d * math.sin(a + d * 0.016)) for d in (18, 28, 38, 48)],
               "#5b5055", 11)
    c.circle(20, 10, 19, "#3a3136")
    c.circle(20, 10, 6, BERRY)


def dac(c, t=0.0, on=1.0):
    """The pHAT DAC: half the size of the Pi, with a line output. 325x150."""
    c.rect(-162, -75, 162, 75, "#221c1f", r=14)
    for x in (-146, 146):
        for y in (-59, 59):
            c.circle(x, y, 11, GOLD)
            c.circle(x, y, 6.5, c.bg)
    for i in range(20):
        for y in (-64, -51):
            c.circle(-120 + i * 12.6, y, 4, GOLD)
    c.rect(-40, -18, 8, 26, "#0c090a", r=3)
    c.rect(32, -6, 52, 10, "#6b6064", r=2)
    c.rect(66, -4, 80, 14, "#6b6064", r=2)
    c.rect(-128, 26, -72, 88, "#0c090a", r=5)                                 # the jack
    c.rect(-118, 82, -82, 98, METAL, r=4)
    c.text(100, 44, "DAC", 30, WHITE, True, anchor="mm")


def splitter(c, t=0.0, on=1.0):
    """The power and data splitter: supply and host to the left, the Pi to the right. 300x170."""
    c.rect(-150, -85, 150, 85, "#2a2327", r=14)
    c.line([(-116, -42), (30, -42), (52, -14), (116, -8)], GOLD, 7)
    c.line([(-116, 42), (30, 42), (52, 14), (116, 8)], ROSE, 7)
    for x, y in ((-140, -42), (-140, 42), (140, 0)):
        c.rect(x - 16, y - 23, x + 16, y + 23, METAL, r=7)
        side = 1 if x > 0 else -1
        c.rect(x + side * 12 - 4, y - 16, x + side * 12 + 4, y + 16, "#120d10", r=3)


SPLIT_POWER, SPLIT_HOST, SPLIT_PI = (-156, -42), (-156, 42), (156, 0)


def supply(c, t=0.0, on=1.0):
    """A wall supply, 150x150."""
    c.rect(-75, -75, 75, 75, "#f4eef0", r=24)
    c.rect(-75, -75, 75, 75, None, "#d8c9ce", r=24, w=3)
    c.text(0, -8, "27 W", 46, INK, True, anchor="mm")
    c.text(0, 34, "USB-C", 28, QUIET, anchor="mm")


def card(c, t=0.0, on=1.0):
    """A microSD card, 76x104."""
    c.poly([(-38, -52), (18, -52), (38, -30), (38, 52), (-38, 52)], "#2a2327")
    for i in range(5):
        c.rect(-31 + i * 11, -46, -24 + i * 11, -28, GOLD, r=1)
    c.text(0, 14, "SD", 32, WHITE, True, anchor="mm")


def network(c, t=0.0, on=1.0, color=BERRY):
    """A stream on the network."""
    c.circle(0, 44, 11, color if on else STEEL)
    for i, r in enumerate((38, 70, 102)):
        lit = 0.25 + 0.75 * clamp(1 - abs(((t / 0.6) % 4) - i) / 1.6) if on else 0.25
        c.arc(0, 44, r, 228, 312, mix(color if on else STEEL, c.bg, lit), 13)


def pads(c, t=0.0, on=1.0, jacks=None):
    """A groovebox with a touch screen and 64 pads, 480x540. `jacks`: how much sound its own outputs have."""
    c.rect(-240, -270, 240, 270, "#1d171a", r=24)
    c.rect(-240, -270, 240, 270, None, "#3a3136", r=24, w=3)
    c.rect(-208, -236, 104, -62, "#0a0608", r=8)
    colors = BERRY, GOLD, ICE, ROSE, "#e0567c"
    for i in range(8):
        for j in range(4):
            lit = 0.35 + 0.65 * abs(math.sin(t * math.pi / 1.2 + i * 0.9 + j * 1.7)) if on else 0.2
            c.rect(-198 + i * 37.5, -226 + j * 40, -166 + i * 37.5, -192 + j * 40,
                   mix(colors[(i * 3 + j) % 5], "#0a0608", lit), r=4)
    for i in range(8):
        small_knob(c, 134 + (i % 2) * 52, -218 + (i // 2) * 48, 17, i * 1.3 + 0.5, "#3a3136")
    step = int(t / 0.3) % 8 if on else -1
    for r in range(8):
        for k in range(8):
            lit = 0.95 if k == step and (r * 5 + k * 3) % 4 else 0.16 + 0.34 * ((r * 7 + k * 5) % 3 == 0)
            x, y = -206 + k * 52.4, -38 + r * 36
            c.rect(x, y, x + 45, y + 29, mix(colors[(r + k) % 5], "#2a2327", lit), r=5)
    if jacks is not None:
        for k in range(5):
            c.circle(-180 + k * 44, -270, 11, mix(GOLD, "#4a3f44", jacks), "#0a0608", w=3)


# ------------------------------------------------------------------------------------------------ helpers for scenes

def show(c, fn, x, y, t, t0, s=1.0, dur=0.45, shadow=None, **kw):
    """Brings a drawing in at t0. `shadow`: its size, for one that lies on the table. Returns how far it is in."""
    p = seg(t, t0, t0 + dur)
    if p <= 0:
        return 0.0
    with c.at(x, y + 36 * (1 - e_out(p)), s * (0.86 + 0.14 * e_back(p)), clamp(p * 2.4)):
        if shadow:
            w, h = shadow
            c.shadow(-w / 2, -h / 2, w / 2, h / 2, 16, blur=26, dy=14, alpha=0.3)
        fn(c, t, **kw)
    return p
