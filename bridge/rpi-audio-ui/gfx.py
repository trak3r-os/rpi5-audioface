# SPDX-License-Identifier: GPL-3.0-or-later
"""Type, shapes and pictures for the 128x64 display, drawn for this project pixel by pixel. Everything draws on a
sh1106.Canvas; render.py puts screens together with it. tests/test_render.py checks it.

Fonts: BODY (capitals 7 pixels high) for everything quiet, TITLE (10, two-pixel stems) for what is being acted on,
HUGE (TITLE at twice the size) for a level or the time, TINY (5, capitals and digits) for the mixer's strips."""

import functools
import math

import sh1106

W, H = sh1106.WIDTH, sh1106.HEIGHT
M = 2   # text keeps this far from the glass edge
ELLIPSIS = "\u2026"

# One glyph per line: the character, then its pixel rows from the cap line down. Rows after the baseline are
# descenders; missing rows are blank.

BODY_ART = r"""
! # # # # # . #
" #.# #.#
# .#.#. .#.#. ##### .#.#. ##### .#.#. .#.#.
$ ..#.. .#### #.#.. .###. ..#.# ####. ..#..
% ##..# ##..# ...#. ..#.. .#... #..## #..##
& .##.. #..#. #.#.. .#... #.#.# #..#. .##.#
' # #
( .# #. #. #. #. #. #. .#
) #. .# .# .# .# .# .# #.
* ..... ..#.. #.#.# .###. #.#.# ..#..
+ ..... ..... ..#.. ..#.. ##### ..#.. ..#..
, .. .. .. .. .. .# .# #.
- .... .... .... ####
. .. .. .. .. .. ## ##
/ ...# ...# ..#. ..#. .#.. .#.. #...
0 .###. #...# #...# #...# #...# #...# .###.
1 ..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.
2 .###. #...# ....# ...#. ..#.. .#... #####
3 .###. #...# ....# ..##. ....# #...# .###.
4 ...#. ..##. .#.#. #..#. ##### ...#. ...#.
5 ##### #.... ####. ....# ....# #...# .###.
6 ..##. .#... #.... ####. #...# #...# .###.
7 ##### ....# ...#. ...#. ..#.. ..#.. ..#..
8 .###. #...# #...# .###. #...# #...# .###.
9 .###. #...# #...# .#### ....# ...#. .##..
: .. .. ## ## .. ## ##
; .. .. .# .. .. .# .# #.
< .... ...# ..#. .#.. #... .#.. ..#. ...#
= .... .... #### .... ####
> .... #... .#.. ..#. ...# ..#. .#.. #...
? .###. #...# ....# ..##. ..#.. ..... ..#..
@ .#####. #.....# #.###.# #.#.#.# #.####. #...... .#####.
A .###. #...# #...# ##### #...# #...# #...#
B ####. #...# #...# ####. #...# #...# ####.
C .###. #...# #.... #.... #.... #...# .###.
D ####. #...# #...# #...# #...# #...# ####.
E ##### #.... #.... ####. #.... #.... #####
F ##### #.... #.... ####. #.... #.... #....
G .###. #...# #.... #.### #...# #...# .###.
H #...# #...# #...# ##### #...# #...# #...#
I ### .#. .#. .#. .#. .#. ###
J ...# ...# ...# ...# ...# #..# .##.
K #...# #..#. #.#.. ##... #.#.. #..#. #...#
L #... #... #... #... #... #... ####
M #...# ##.## #.#.# #.#.# #...# #...# #...#
N #...# ##..# #.#.# #.#.# #..## #...# #...#
O .###. #...# #...# #...# #...# #...# .###.
P ####. #...# #...# ####. #.... #.... #....
Q .###. #...# #...# #...# #.#.# #..#. .##.#
R ####. #...# #...# ####. #.#.. #..#. #...#
S .#### #.... #.... .###. ....# ....# ####.
T ##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..
U #...# #...# #...# #...# #...# #...# .###.
V #...# #...# #...# #...# .#.#. .#.#. ..#..
W #...# #...# #...# #.#.# #.#.# ##.## #...#
X #...# #...# .#.#. ..#.. .#.#. #...# #...#
Y #...# #...# .#.#. ..#.. ..#.. ..#.. ..#..
Z ##### ....# ...#. ..#.. .#... #.... #####
[ ## #. #. #. #. #. #. ##
\ #... #... .#.. .#.. ..#. ..#. ...#
] ## .# .# .# .# .# .# ##
^ ..#.. .#.#. #...#
_ ..... ..... ..... ..... ..... ..... ..... #####
` #. .#
a ..... ..... .###. ....# .#### #...# .####
b #.... #.... ####. #...# #...# #...# ####.
c .... .... .### #... #... #... .###
d ....# ....# .#### #...# #...# #...# .####
e ..... ..... .###. #...# ##### #.... .####
f ..## .#.. #### .#.. .#.. .#.. .#..
g ..... ..... .#### #...# #...# #...# .#### ....# .###.
h #.... #.... ####. #...# #...# #...# #...#
i # . # # # # #
j .# .. .# .# .# .# .# .# #.
k #... #... #..# #.#. ##.. #.#. #..#
l #. #. #. #. #. #. .#
m ....... ....... ######. #..#..# #..#..# #..#..# #..#..#
n ..... ..... ####. #...# #...# #...# #...#
o ..... ..... .###. #...# #...# #...# .###.
p ..... ..... ####. #...# #...# #...# ####. #.... #....
q ..... ..... .#### #...# #...# #...# .#### ....# ....#
r .... .... #.## ##.. #... #... #...
s .... .... .### #... .##. ...# ###.
t .#.. .#.. #### .#.. .#.. .#.. ..##
u ..... ..... #...# #...# #...# #...# .####
v ..... ..... #...# #...# .#.#. .#.#. ..#..
w ....... ....... #..#..# #..#..# #..#..# #..#..# .##.##.
x ..... ..... #...# .#.#. ..#.. .#.#. #...#
y ..... ..... #...# #...# #...# #...# .#### ....# .###.
z .... .... #### ...# .##. #... ####
{ ..# .#. .#. #.. .#. .#. .#. ..#
| # # # # # # # # #
} #.. .#. .#. ..# .#. .#. .#. #..
~ ..... ..... ..... .#..# #.##.
→ ...... ...#.. ....#. ###### ....#. ...#..
° .#. #.# .#.
… ..... ..... ..... ..... ..... ..... #.#.#
"""

TITLE_ART = r"""
! ## ## ## ## ## ## ## .. ## ##
" ##.## ##.## ##.##
# ........ .##..##. .##..##. ######## .##..##. .##..##. ######## .##..##. .##..##.
$ ..##.. .##### ##.... ##.... .####. ....## ....## #####. ..##..
% ###....## ###...##. ###...##. .....##.. ....##... ....##... ...##.... ..##..### ..##..### .##...###
& .###... ##.##.. ##.##.. .###... .###... ##.##.# ##..### ##..##. ##..### .###.##
' ## ## ##
( ..## .##. .##. ##.. ##.. ##.. ##.. ##.. .##. .##. ..##
) ##.. .##. .##. ..## ..## ..## ..## ..## .##. .##. ##..
* ....... ...#... .#.#.#. ..###.. .#.#.#. ...#...
+ ...... ...... ...... ..##.. ..##.. ###### ###### ..##.. ..##..
, ... ... ... ... ... ... ... ... .## .## .## ##.
- ..... ..... ..... ..... ..... ##### #####
. .. .. .. .. .. .. .. .. ## ##
/ ....## ....## ...##. ...##. ..##.. ..##.. .##... .##... ##.... ##....
0 .####. ##..## ##..## ##..## ##..## ##..## ##..## ##..## ##..## .####.
1 ..##.. .###.. ####.. ..##.. ..##.. ..##.. ..##.. ..##.. ..##.. ..##..
2 .####. ##..## ....## ....## ...##. ..##.. .##... ##.... ##.... ######
3 .####. ##..## ....## ....## ..###. ....## ....## ....## ##..## .####.
4 ...##. ..###. ..###. .####. .#.##. ##.##. ###### ...##. ...##. ...##.
5 ###### ##.... ##.... #####. ....## ....## ....## ....## ##..## .####.
6 ..###. .##... ##.... ##.... #####. ##..## ##..## ##..## ##..## .####.
7 ###### ....## ....## ...##. ...##. ..##.. ..##.. .##... .##... .##...
8 .####. ##..## ##..## ##..## .####. ##..## ##..## ##..## ##..## .####.
9 .####. ##..## ##..## ##..## ##..## .##### ....## ....## ...##. .###..
: .. .. .. ## ## .. .. .. ## ##
; ... ... ... .## .## ... ... ... .## .## .## ##.
< ...... ....## ...##. ..##.. .##... ##.... .##... ..##.. ...##. ....##
= ...... ...... ...... ###### ###### ...... ###### ######
> ...... ##.... .##... ..##.. ...##. ....## ...##. ..##.. .##... ##....
? .####. ##..## ....## ....## ...##. ..##.. ..##.. ...... ..##.. ..##..
@ ..######.. .##....##. ##..####.# ##.##.##.# ##.##.##.# ##.##.##.# ##..#####. ##........ .##....##. ..######..
A ..###.. ..###.. .##.##. .##.##. ##...## ##...## ####### ##...## ##...## ##...##
B ######. ##...## ##...## ##...## ######. ##...## ##...## ##...## ##...## ######.
C .#####. ##...## ##..... ##..... ##..... ##..... ##..... ##..... ##...## .#####.
D ######. ##...## ##...## ##...## ##...## ##...## ##...## ##...## ##...## ######.
E ###### ##.... ##.... ##.... #####. ##.... ##.... ##.... ##.... ######
F ###### ##.... ##.... ##.... #####. ##.... ##.... ##.... ##.... ##....
G .#####. ##...## ##..... ##..... ##.#### ##...## ##...## ##...## ##...## .#####.
H ##...## ##...## ##...## ##...## ####### ##...## ##...## ##...## ##...## ##...##
I ## ## ## ## ## ## ## ## ## ##
J ....## ....## ....## ....## ....## ....## ....## ##..## ##..## .####.
K ##...## ##..##. ##.##.. ####... ###.... ####... ##.##.. ##..##. ##...## ##...##
L ##.... ##.... ##.... ##.... ##.... ##.... ##.... ##.... ##.... ######
M ##.....## ###...### ####.#### ##.###.## ##..#..## ##.....## ##.....## ##.....## ##.....## ##.....##
N ##...## ###..## ###..## ####.## ##.#.## ##.#### ##..### ##..### ##...## ##...##
O .#####. ##...## ##...## ##...## ##...## ##...## ##...## ##...## ##...## .#####.
P ######. ##...## ##...## ##...## ##...## ######. ##..... ##..... ##..... ##.....
Q .#####. ##...## ##...## ##...## ##...## ##...## ##...## ##.#.## ##..##. .###.##
R ######. ##...## ##...## ##...## ######. ##.##.. ##..##. ##..##. ##...## ##...##
S .#####. ##...## ##..... ##..... .#####. .....## .....## .....## ##...## .#####.
T ######## ...##... ...##... ...##... ...##... ...##... ...##... ...##... ...##... ...##...
U ##...## ##...## ##...## ##...## ##...## ##...## ##...## ##...## ##...## .#####.
V ##...## ##...## ##...## ##...## ##...## .##.##. .##.##. .##.##. ..###.. ..###..
W ##..##..## ##..##..## ##..##..## ##..##..## ##..##..## ##..##..## ##..##..## ##..##..## .########. ..##..##..
X ##...## ##...## .##.##. .##.##. ..###.. ..###.. .##.##. .##.##. ##...## ##...##
Y ##....## ##....## .##..##. .##..##. ..####.. ...##... ...##... ...##... ...##... ...##...
Z ####### .....## .....## ....##. ...##.. ..##... .##.... ##..... ##..... #######
[ #### ##.. ##.. ##.. ##.. ##.. ##.. ##.. ##.. ##.. ####
\ ##.... ##.... .##... .##... ..##.. ..##.. ...##. ...##. ....## ....##
] #### ..## ..## ..## ..## ..## ..## ..## ..## ..## ####
^ ..##.. .####. ##..##
_ ...... ...... ...... ...... ...... ...... ...... ...... ...... ...... ######
` ##. .##
a ...... ...... ...... .####. ....## .##### ##..## ##..## ##..## .#####
b ##.... ##.... ##.... #####. ##..## ##..## ##..## ##..## ##..## #####.
c ..... ..... ..... .#### ##... ##... ##... ##... ##... .####
d ....## ....## ....## .##### ##..## ##..## ##..## ##..## ##..## .#####
e ...... ...... ...... .####. ##..## ##..## ###### ##.... ##.... .#####
f ..### .##.. .##.. ##### .##.. .##.. .##.. .##.. .##.. .##..
g ...... ...... ...... .##### ##..## ##..## ##..## ##..## ##..## .##### ....## ....## .####.
h ##.... ##.... ##.... #####. ##..## ##..## ##..## ##..## ##..## ##..##
i ## ## .. ## ## ## ## ## ## ##
j ..## ..## .... ..## ..## ..## ..## ..## ..## ..## ..## ..## ###.
k ##.... ##.... ##.... ##..## ##.##. ####.. ###... ####.. ##.##. ##..##
l ##. ##. ##. ##. ##. ##. ##. ##. ##. .##
m .......... .......... .......... #########. ##..##..## ##..##..## ##..##..## ##..##..## ##..##..## ##..##..##
n ...... ...... ...... #####. ##..## ##..## ##..## ##..## ##..## ##..##
o ...... ...... ...... .####. ##..## ##..## ##..## ##..## ##..## .####.
p ...... ...... ...... #####. ##..## ##..## ##..## ##..## ##..## #####. ##.... ##.... ##....
q ...... ...... ...... .##### ##..## ##..## ##..## ##..## ##..## .##### ....## ....## ....##
r ..... ..... ..... ##.## ####. ##... ##... ##... ##... ##...
s ..... ..... ..... .#### ##... ##... .###. ...## ...## ####.
t ..... .##.. .##.. ##### .##.. .##.. .##.. .##.. .##.. ..###
u ...... ...... ...... ##..## ##..## ##..## ##..## ##..## ##..## .#####
v ...... ...... ...... ##..## ##..## ##..## ##..## .####. .####. ..##..
w .......... .......... .......... ##..##..## ##..##..## ##..##..## ##..##..## ##..##..## .########. ..##..##..
x ...... ...... ...... ##..## ##..## .####. ..##.. .####. ##..## ##..##
y ...... ...... ...... ##..## ##..## ##..## ##..## ##..## ##..## .##### ....## ....## .####.
z ...... ...... ...... ###### ....## ...##. ..##.. .##... ##.... ######
{ ...## ..##. ..##. ..##. ..##. ##... ..##. ..##. ..##. ..##. ...##
| ## ## ## ## ## ## ## ## ## ## ## ## ##
} ##... .##.. .##.. .##.. .##.. ...## .##.. .##.. .##.. .##.. ##...
~ ....... ....... ....... ....... .##..## ####### ##..##.
… ........ ........ ........ ........ ........ ........ ........ ........ ##.##.## ##.##.##
"""

TINY_ART = r"""
A .#. #.# ### #.# #.#
B ##. #.# ##. #.# ##.
C .## #.. #.. #.. .##
D ##. #.# #.# #.# ##.
E ### #.. ##. #.. ###
F ### #.. ##. #.. #..
G .## #.. #.# #.# .##
H #.# #.# ### #.# #.#
I # # # # #
J ..# ..# ..# #.# .#.
K #.# #.# ##. #.# #.#
L #.. #.. #.. #.. ###
M #...# ##.## #.#.# #...# #...#
N #..# ##.# #.## #..# #..#
O ### #.# #.# #.# ###
P ### #.# ### #.. #..
Q ### #.# #.# ### ..#
R ##. #.# ##. #.# #.#
S .## #.. .#. ..# ##.
T ### .#. .#. .#. .#.
U #.# #.# #.# #.# ###
V #.# #.# #.# #.# .#.
W #...# #...# #.#.# ##.## #...#
X #.# #.# .#. #.# #.#
Y #.# #.# .#. .#. .#.
Z ### ..# .#. #.. ###
0 ### #.# #.# #.# ###
1 .# ## .# .# .#
2 ### ..# ### #.. ###
3 ### ..# .## ..# ###
4 #.# #.# ### ..# ..#
5 ### #.. ### ..# ###
6 ### #.. ### #.# ###
7 ### ..# ..# .#. .#.
8 ### #.# ### #.# ###
9 ### #.# ### ..# ###
- .. .. ##
. . . . . #
/ ..# ..# .#. #.. #..
+ ... .#. ### .#.
% #.# ..# .#. #.. #.#
"""


class Font:
    """Glyphs as (width, rows), a row being a string. `cap` is the height above the baseline."""

    def __init__(self, art, cap, descent, gap, space):
        self.cap, self.descent, self.gap = cap, descent, gap
        self.glyphs = {" ": (space, ())}
        for line in art.strip("\n").split("\n"):
            char, *rows = line.split(" ")
            assert len({len(r) for r in rows}) == 1, f"uneven rows in {char!r}"
            assert len(rows) <= cap + descent, f"too many rows in {char!r}"
            self.glyphs[char] = (len(rows[0]), rows)

    def glyph(self, char):
        return self.glyphs.get(char) or self.glyphs.get(char.upper()) or self.glyphs["?" if "?" in self.glyphs else "-"]

    @functools.lru_cache(maxsize=2048)
    def width(self, text):
        return sum(self.glyph(c)[0] + self.gap for c in text) - (self.gap if text else 0)

    def doubled(self):
        """This font at twice the size with the corners smoothed (the Scale2x rule)."""
        big = Font.__new__(Font)
        big.cap, big.descent, big.gap = self.cap * 2, self.descent * 2, self.gap * 2
        big.glyphs = {}
        for char, (width, rows) in self.glyphs.items():
            def at(x, y):
                return 0 <= y < len(rows) and 0 <= x < width and rows[y][x] == "#"
            out = []
            for y in range(len(rows)):
                pair = ["", ""]
                for x in range(width):
                    p, a, b, c, d = at(x, y), at(x, y - 1), at(x + 1, y), at(x - 1, y), at(x, y + 1)
                    q = [a if c == a and c != d and a != b else p, b if a == b and a != c and b != d else p,
                         c if d == c and d != b and c != a else p, d if b == d and b != a and d != c else p]
                    pair[0] += "".join(".#"[v] for v in q[:2])
                    pair[1] += "".join(".#"[v] for v in q[2:])
                out += pair
            big.glyphs[char] = (width * 2, out)
        return big


BODY = Font(BODY_ART, 7, 2, 1, 3)
TITLE = Font(TITLE_ART, 10, 3, 1, 4)
TINY = Font(TINY_ART, 5, 0, 1, 2)
HUGE = TITLE.doubled()


def text(c, x, y, string, font=BODY, on=True, right=None, center=None, limit=None):
    """Draws from the cap line `y`; `right` is the last column, `center` the middle. Cut with dots at `limit`."""
    if limit is not None:
        string = clip(string, limit, font)
    if right is not None:
        x = right - font.width(string) + 1
    elif center is not None:
        x = center - font.width(string) // 2
    for char in string:
        width, rows = font.glyph(char)
        for dy, row in enumerate(rows):
            for dx, bit in enumerate(row):
                if bit == "#":
                    c.pixel(x + dx, y + dy, on)
        x += width + font.gap
    return x - font.gap


def overflows(string, limit):
    """Whether a name does not fit in `limit` pixels even in the small size (name() then cuts or scrolls it)."""
    return BODY.width(string) > limit


def name(c, x, y, string, limit, on=True, tick=0):
    """A device or scene name: in the title font if it fits, else in the body font on the same baseline, else cut
    with dots or, with a `tick`, scrolling."""
    font = TITLE if TITLE.width(string) <= limit else BODY
    if tick and font.width(string) > limit:
        string = window(string, limit, font, tick)
    return text(c, x, y + TITLE.cap - font.cap, string, font, on, limit=limit)


@functools.lru_cache(maxsize=512)
def clip(string, limit, font):
    """The text cut to `limit` pixels, ending in three dots."""
    if font.width(string) <= limit:
        return string
    room = limit - font.width(ELLIPSIS) - font.gap
    while string and font.width(string) > room:
        string = string[:-1]
    return string.rstrip() + ELLIPSIS


def window(string, limit, font, tick):
    """A name too long for its place, `tick` steps later: it rests at the start (whole: the caller cuts it with dots),
    scrolls to its end, rests, and starts again."""
    last = next((n for n in range(len(string)) if font.width(string[n:]) <= limit), 0)
    start = min(max(tick % (last + 8) - 4, 0), last)
    if not start:
        return string
    string = string[start:]
    while font.width(string) > limit:
        string = string[:-1]
    return string


@functools.lru_cache(maxsize=512)
def wrap(string, limit, font=BODY):
    """The text in lines of at most `limit` pixels, broken at spaces where it can be."""
    lines, line = [], ""
    for word in string.split():
        while font.width(word) > limit:   # an identity or a path: broken anywhere
            if line:
                lines.append(line)
                line = ""
            cut = next(n for n in range(len(word), 0, -1) if font.width(word[:n]) <= limit)
            lines.append(word[:cut])
            word = word[cut:]
        if line and font.width(f"{line} {word}") > limit:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return tuple(lines + [line] if line else lines)


def box(c, x0, y0, x1, y1, on=True):
    c.rect(x0, y0, x1, y1, fill=True, on=on)


def rbox(c, x0, y0, x1, y1, r=2, fill=True, on=True, t=1):
    """A box with rounded corners: solid, or an outline `t` thick."""
    cut = {0: (), 1: (1,), 2: (2, 1), 3: (3, 2, 1), 4: (4, 2, 1, 1)}[r]
    for y in range(y0, y1 + 1):
        d = min(y - y0, y1 - y)
        inset = cut[d] if d < len(cut) else 0
        for x in range(x0 + inset, x1 - inset + 1):
            c.pixel(x, y, on)
    if not fill:
        rbox(c, x0 + t, y0 + t, x1 - t, y1 - t, max(r - t, 0), True, not on)


def disc(c, cx, cy, r, on=True):
    """A filled circle around the point (cx, cy), which may be a half pixel."""
    for y in range(int(cy - r) - 1, int(cy + r) + 2):
        for x in range(int(cx - r) - 1, int(cx + r) + 2):
            if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                c.pixel(x, y, on)


def stroke(c, points, width=2, on=True):
    """A polyline with a square pen."""
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for n in range(int(steps) + 1):
            x, y = round(x0 + (x1 - x0) * n / steps), round(y0 + (y1 - y0) * n / steps)
            box(c, x, y, x + width - 1, y + width - 1, on)


def arc(c, cx, cy, r, a0, a1, width=2, on=True):
    """An arc from a0 to a1 degrees (0 = right, clockwise on the screen)."""
    for y in range(int(cy - r) - 1, int(cy + r) + 2):
        for x in range(int(cx - r) - 1, int(cx + r) + 2):
            if r - width < math.hypot(x - cx, y - cy) <= r:
                angle = math.degrees(math.atan2(y - cy, x - cx)) % 360
                if (angle - a0) % 360 <= a1 - a0:
                    c.pixel(x, y, on)


def art(c, x, y, rows, on=True):
    for dy, row in enumerate(rows.split()):
        for dx, bit in enumerate(row):
            if bit == "#":
                c.pixel(x + dx, y + dy, on)


# 28x28 icons, drawn from their top left corner

def icon_routing(c, x, y):
    """A patch cable between two sockets."""
    for cx, cy in ((x + 5.5, y + 5.5), (x + 21.5, y + 21.5)):
        disc(c, cx, cy, 6)
        disc(c, cx, cy, 3.6, False)
        disc(c, cx, cy, 1.6)
    stroke(c, [(x + 12, y + 5), (x + 18, y + 5), (x + 20, y + 7), (x + 20, y + 10), (x + 18, y + 12),
               (x + 8, y + 14), (x + 6, y + 16), (x + 6, y + 19), (x + 8, y + 21), (x + 14, y + 21)], 2)


def icon_levels(c, x, y):
    for n, cap in enumerate((15, 4, 10)):
        cx = x + 1 + n * 10
        box(c, cx + 2, y + 0, cx + 3, y + 27)
        box(c, cx - 1, y + cap - 1, cx + 6, y + cap + 7, False)
        rbox(c, cx - 1, y + cap, cx + 6, y + cap + 6, 1)
        box(c, cx + 1, y + cap + 3, cx + 4, y + cap + 3, False)


def icon_scenes(c, x, y):
    for n, (dx, dy) in enumerate(((0, 0), (15, 0), (0, 15), (15, 15))):
        rbox(c, x + dx, y + dy, x + dx + 12, y + dy + 12, 2, fill=n == 1, t=2)


def icon_midi(c, x, y):
    disc(c, x + 13.5, y + 13.5, 14)
    disc(c, x + 13.5, y + 13.5, 11.7, False)
    for px, py in ((4, 13), (7, 7), (12, 4), (18, 7), (21, 13)):
        box(c, x + px, y + py + 1, x + px + 2, y + py + 3)
    box(c, x + 11, y + 23, x + 16, y + 27)


def icon_system(c, x, y):
    for py in range(28):
        for px in range(28):
            dx, dy = px - 13.5, py - 13.5
            r, a = math.hypot(dx, dy), math.atan2(dy, dx)
            a -= round(a / (math.pi / 4)) * math.pi / 4   # the angle from the nearest tooth
            tooth = r * math.cos(a) <= 13.6 and abs(r * math.sin(a)) <= 2.6
            if (r <= 10 or tooth) and r > 4.7:
                c.pixel(x + px, y + py)


def icon_power(c, x, y):
    arc(c, x + 13.5, y + 15.5, 12.2, -52, 232, 3)
    box(c, x + 12, y + 0, x + 15, y + 13)


def icon_check(c, x, y):
    """A signal trace: is there sound?"""
    stroke(c, [(x, y + 14), (x + 5, y + 14), (x + 9, y + 4), (x + 14, y + 24), (x + 18, y + 9), (x + 21, y + 14),
               (x + 26, y + 14)], 2)


# 22x16 pictures of what is at the end of a cable

def device_box(c, x, y):
    rbox(c, x, y, x + 21, y + 15, 2, fill=False)
    box(c, x + 3, y + 3, x + 9, y + 6)
    for px in (13, 17):
        box(c, x + px, y + 3, x + px + 1, y + 4)
    for n in range(4):
        box(c, x + 3 + n * 4 + n // 2, y + 9, x + 5 + n * 4 + n // 2, y + 12)


def device_host(c, x, y):
    rbox(c, x + 3, y, x + 18, y + 11, 1, fill=False, t=2)
    rbox(c, x, y + 13, x + 21, y + 15, 1)


def device_dac(c, x, y):
    box(c, x + 3, y + 5, x + 6, y + 10)
    for n in range(5):
        box(c, x + 7 + n, y + 5 - n, x + 7 + n, y + 10 + n)
    arc(c, x + 10, y + 7.5, 7, -45, 45)


def device_net(c, x, y):
    disc(c, x + 10.5, y + 6.5, 1.8)
    box(c, x + 10, y + 7, x + 11, y + 15)
    for r in (6, 10):
        arc(c, x + 10.5, y + 6.5, r, -40, 40)
        arc(c, x + 10.5, y + 6.5, r, 140, 220)


def device_keys(c, x, y):
    rbox(c, x, y + 1, x + 21, y + 14, 1, fill=False)
    for n in range(1, 5):
        c.line(x + n * 4 + n // 4, y + 9, x + n * 4 + n // 4, y + 14)
    for n in range(1, 5):
        box(c, x + n * 4 - 1 + n // 4, y + 2, x + n * 4 + 1 + n // 4, y + 8)


ICONS = {"audio": icon_routing, "levels": icon_levels, "scenes": icon_scenes, "midi": icon_midi,
         "check": icon_check, "system": icon_system, "power": icon_power}
DEVICES = {"box": device_box, "host": device_host, "dac": device_dac, "net": device_net, "keys": device_keys}

GLYPHS = {
    "check": "........## .......### ......###. ##...###.. ###.###... .#####.... ..###..... ...#......",
    "alert": "....##.... ....##.... ...####... ...#..#... ..##..##.. ..##..##.. .########. .###..###. ####..####"
             " ##########",
    "plug": "..#...#... ..#...#... ..#...#... #########. #########. #########. .#######.. ..#####... ....#....."
            " ....#.....",
    "play": "##.... ####.. ###### ####.. ##....",
    "host": ".########. .#......#. .#......#. .#......#. .########. .......... ##########",
    "wait": "######## .#....#. .######. ..####.. ...##... ..#..#.. .#.##.#. ########",
    "info": "...####... ..######.. .###..###. .########. .###..###. .###..###. .###..###. .########. ..######.."
            " ...####...",
    "unplug": "..#...#..# ..#...#.#. ..#...##.. #####.#... ####.#.##. ###.#.###. .#.#.####. ..#.####.. .#..##....."
              " #...##....",
}
