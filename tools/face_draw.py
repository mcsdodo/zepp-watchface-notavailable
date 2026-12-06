"""Drawing rules of the A2 face, shared by tools/build_assets.py (the face images),
tools/render_preview.py and tools/mockups/a2_evolve.py (the mockup).

All geometry comes from face/watchface/layout.js (read_layout). 466 px design
space, center 233; angles: 0 = 12 o'clock, clockwise.
"""
import json
import math
import os

from PIL import Image, ImageDraw, ImageFont

C = 233
SS = 4  # supersampling for drawn shapes

WHITE = (240, 240, 240)
CAP = (190, 195, 200)       # sunrise / sunset glyphs
PANEL = (110, 114, 118)     # panel lines
DIM_TICK = (44, 46, 48)     # unlit tick, unlit arc track
ALARM_OFF = (92, 96, 100)   # alarm glyph when no alarm is on


def rgb_of(hexc):
    return ((hexc >> 16) & 255, (hexc >> 8) & 255, hexc & 255)


def tint(im, rgb):
    """Same shape (alpha), new color."""
    out = Image.new('RGBA', im.size, rgb + (0,))
    out.putalpha(im.getchannel('A'))
    return out


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def polar(r, deg):
    a = math.radians(deg)
    return C + r * math.sin(a), C - r * math.cos(a)


class Overlay:
    """Shapes drawn at SS x size in the box (x0, y0, w, h) of the 466 space, then
    scaled down. An integer box gives the same pixels as a full 466 overlay."""

    def __init__(self, box=(0, 0, 466, 466)):
        self.x0, self.y0, self.w, self.h = box
        self.im = Image.new('RGBA', (self.w * SS, self.h * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def _p(self, p):
        return ((p[0] - self.x0) * SS, (p[1] - self.y0) * SS)

    def line(self, p0, p1, rgb, w):
        self.d.line([self._p(p0), self._p(p1)], fill=rgb + (255,), width=round(w * SS))

    def dot(self, p, r, rgb):
        x, y = self._p(p)
        self.d.ellipse([x - r * SS, y - r * SS, x + r * SS, y + r * SS], fill=rgb + (255,))

    def image(self):
        return self.im.resize((self.w, self.h), Image.LANCZOS)

    def onto(self, canvas):
        canvas.alpha_composite(self.image(), (self.x0, self.y0))


# ---- tick bars ----

def bar_angles(L, name):
    """Tick angles of a bar, from its lit start a0 to a1."""
    a0, a1 = L['BARS'][name]['a0'], L['BARS'][name]['a1']
    n = int(round(abs(a1 - a0) / L['BAR_RING']['pitch'])) + 1
    return [a0 + (a1 - a0) * i / (n - 1) for i in range(n)]


def tick_color(i, n, accent):
    """Color fixed by position: dark (40 %) at the start, full accent at the end."""
    dark = tuple(round(v * 0.40) for v in accent)
    return lerp(dark, accent, i / max(1, n - 1))


def tick_box(L, a):
    """Integer box (x, y, w, h) that holds the tick at angle a."""
    R = L['BAR_RING']
    pts = [polar(R['r0'], a), polar(R['r1'], a)]
    m = R['tickW'] / 2 + 1
    x0 = math.floor(min(p[0] for p in pts) - m)
    y0 = math.floor(min(p[1] for p in pts) - m)
    x1 = math.ceil(max(p[0] for p in pts) + m)
    y1 = math.ceil(max(p[1] for p in pts) + m)
    return (x0, y0, x1 - x0, y1 - y0)


def draw_tick(ov, L, a, rgb):
    R = L['BAR_RING']
    ov.line(polar(R['r0'], a), polar(R['r1'], a), rgb, R['tickW'])


def tick_image(L, a, rgb):
    box = tick_box(L, a)
    ov = Overlay(box)
    draw_tick(ov, L, a, rgb)
    return box, ov.image()


def lit_count(n, frac):
    return round(n * max(0.0, min(1.0, frac)))


def draw_bar(ov, L, name, frac, accent):
    """The whole bar: lit ticks by position color, the last lit one full accent, the rest dim."""
    angs = bar_angles(L, name)
    n = len(angs)
    lit = lit_count(n, frac)
    for i, a in enumerate(angs):
        if i < lit:
            rgb = accent if i == lit - 1 else tick_color(i, n, accent)
        else:
            rgb = DIM_TICK
        draw_tick(ov, L, a, rgb)


# ---- side arcs ----

ARC_DOTS = 160


def arc_box(L, name):
    A = L['ARCS']
    a0, a1 = A[name]['a0'], A[name]['a1']
    pts = [polar(A['r'], a0 + (a1 - a0) * i / ARC_DOTS) for i in range(ARC_DOTS + 1)]
    m = A['w'] / 2 + 2
    x0 = math.floor(min(p[0] for p in pts) - m)
    y0 = math.floor(min(p[1] for p in pts) - m)
    x1 = math.ceil(max(p[0] for p in pts) + m)
    y1 = math.ceil(max(p[1] for p in pts) + m)
    return (x0, y0, x1 - x0, y1 - y0)


def draw_arc_track(ov, L, name):
    A = L['ARCS']
    a0, a1 = A[name]['a0'], A[name]['a1']
    for i in range(ARC_DOTS + 1):
        ov.dot(polar(A['r'], a0 + (a1 - a0) * i / ARC_DOTS), A['w'] / 2, DIM_TICK)


def draw_arc_lit(ov, L, name, frac, accent):
    """Lit part from a0, round caps, dark (35 %) to full accent over the lit length."""
    if frac <= 0:
        return
    A = L['ARCS']
    a0, a1 = A[name]['a0'], A[name]['a1']
    dark = tuple(round(v * 0.35) for v in accent)
    for i in range(ARC_DOTS + 1):
        t = i / ARC_DOTS
        if t > frac:
            break
        ov.dot(polar(A['r'], a0 + (a1 - a0) * t), A['w'] / 2, lerp(dark, accent, t / frac))


def arc_image(L, name, frac, accent):
    box = arc_box(L, name)
    ov = Overlay(box)
    draw_arc_lit(ov, L, name, frac, accent)
    return box, ov.image()


# ---- sleep and stress rings (24, 26) ----

RING_DOTS = 240


def _ring_dots(L, frac, rgb_at):
    """RING size x size image; dots on the stroke circle from 12 o'clock clockwise up to frac."""
    R = L['RING']
    h = R['size'] / 2
    ov = Overlay((0, 0, R['size'], R['size']))
    for i in range(RING_DOTS + 1):
        t = i / RING_DOTS
        if t > frac:
            break
        a = math.radians(360 * t)
        ov.dot((h + R['r'] * math.sin(a), h - R['r'] * math.cos(a)), R['w'] / 2, rgb_at(t))
    return ov.image()


def ring_track(L):
    """The dim full circle under the lit part."""
    return _ring_dots(L, 1.0, lambda t: DIM_TICK)


def ring_image(L, frac, accent):
    """Lit part from 12 o'clock, dark (35 %) to full accent over the lit length, as the side arcs."""
    dark = tuple(round(v * 0.35) for v in accent)
    return _ring_dots(L, frac, lambda t: lerp(dark, accent, t / frac))


# ---- static parts of the background ----

def panel_lines(ov, L):
    """Trapezoid panels, open at the outer side; the sides end at PANEL rEnd (top)
    and brEnd (bottom, R8)."""
    def to_radius(sx, sy, dx, dy, pr):
        t = 0.0
        while math.hypot(sx + dx * t - C, sy + dy * t - C) < pr:
            t += 0.002
        return sx + dx * t, sy + dy * t

    P = L['PANEL']
    top_y, bot_y = P['top'], P['bot']
    # The sides go out at a fixed slope: 36 px out for each 50 px up (or down).
    for sx, dx in ((P['x0'], -36), (P['x1'], 36)):
        ov.line((sx, top_y), to_radius(sx, top_y, dx, -50, P['rEnd']), PANEL, 1.2)
    for sx, dx in ((P['bx0'], -36), (P['bx1'], 36)):
        ov.line((sx, bot_y), to_radius(sx, bot_y, dx, 51, P['brEnd']), PANEL, 1.2)
    ov.line((P['x0'], top_y), (P['x1'], top_y), PANEL, 1.2)
    ov.line((P['bx0'], bot_y), (P['bx1'], bot_y), PANEL, 1.2)


def screen_box(L):
    """The whole 480 px screen as a box of the design space: (-OFFSET, -OFFSET, 480, 480)."""
    o = L['OFFSET']
    return (-o, -o, 2 * (C + o), 2 * (C + o))


def bezel_dash(L, k):
    """Dash k (0-59, one for each second): (angle, r0, r1, width, five-second?)."""
    B = L['BEZEL']
    five = k % 5 == 0
    return k * 6, B['r1'] - (B['len5'] if five else B['len']), B['r1'], B['w5'] if five else B['w'], five


def draw_bezel(ov, L, rgb, rgb5=None):
    """The 60 bezel dashes; rgb5 None: no five-second dashes (they are separate images)."""
    for k in range(60):
        a, r0, r1, w, five = bezel_dash(L, k)
        if five and rgb5 is None:
            continue
        ov.line(polar(r0, a), polar(r1, a), rgb5 if five else rgb, w)


def bezel_image(L, k, rgb):
    """Integer box (x, y, w, h) of the design space and the image of dash k."""
    a, r0, r1, w, _ = bezel_dash(L, k)
    pts = [polar(r0, a), polar(r1, a)]
    m = w / 2 + 1
    x0 = math.floor(min(p[0] for p in pts) - m)
    y0 = math.floor(min(p[1] for p in pts) - m)
    x1 = math.ceil(max(p[0] for p in pts) + m)
    y1 = math.ceil(max(p[1] for p in pts) + m)
    box = (x0, y0, x1 - x0, y1 - y0)
    ov = Overlay(box)
    ov.line(pts[0], pts[1], rgb, w)
    return box, ov.image()


def pointer_image(L, rgb=WHITE):
    """Seconds pointer: POINTER w x (C + OFFSET) px, the pivot at the bottom center. The dash
    covers a five-second dash: from the screen edge (r1) to r1 - len5."""
    B, P = L['BEZEL'], L['POINTER']
    h = C + L['OFFSET']
    im = Image.new('RGBA', (P['w'] * SS, h * SS), (0, 0, 0, 0))
    x = P['w'] / 2 * SS
    y0, y1 = (h - B['r1'] - 0.3) * SS, (h - B['r1'] + B['len5'] + 0.3) * SS
    ImageDraw.Draw(im).line([(x, y0), (x, y1)], fill=rgb + (255,), width=round(P['dashW'] * SS))
    return im.resize((P['w'], h), Image.LANCZOS)


def sun_caps(canvas, L, sunrise, sunset):
    """Sunrise and sunset glyphs (light grey) just past the ends of the daylight bar."""
    R = L['BAR_RING']
    r = (R['r0'] + R['r1']) / 2
    for im, ang in ((sunrise, -L['CAP_ANG']), (sunset, L['CAP_ANG'])):
        g = tint(im, CAP)
        x, y = polar(r, ang)
        canvas.alpha_composite(g, (int(round(x - g.width / 2)), int(round(y - g.height / 2))))


# ---- MDI glyphs (tools/fonts/mdi: the subset font of tools/make_mdi_subset.py) ----

MDI_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts', 'mdi')
_mdi = {}


def mdi_char(name):
    if 'names' not in _mdi:
        with open(os.path.join(MDI_DIR, 'glyphs.json'), encoding='utf-8') as f:
            _mdi['names'] = json.load(f)
    return chr(int(_mdi['names'][name], 16))


def mdi_mask(name, px):
    """The MDI glyph name in its em box (512 units: ascent 448, descent 64), px x px, as an
    alpha mask. The ink is centered horizontally; vertically the em box is used."""
    if px not in _mdi:
        _mdi[px] = ImageFont.truetype(os.path.join(MDI_DIR, 'mdi-face-subset.ttf'), px)
    im = Image.new('L', (px, px), 0)
    ImageDraw.Draw(im).text((0, round(px * 448 / 512)), mdi_char(name), font=_mdi[px], fill=255, anchor='ls')
    b = im.getbbox()
    out = Image.new('L', (px, px), 0)
    out.paste(im.crop((b[0], 0, b[2], px)), ((px - (b[2] - b[0])) // 2, 0))
    return out


# ---- status glyphs (16 alarm, 17 phone) ----
# Solid glyphs like the data icons, no tile background (operator, 2026-12-01). The cut-out
# parts are opaque black, not transparent: the IMG_STATUS image draws over the base glyph
# of the same shape and must hide it fully.

BT_OFF = (255, 106, 120)   # phone disconnected
BLACK = (0, 0, 0)
GLYPH_H = 26               # height of both glyphs on the face (px)
GLYPH_SS = 8               # supersampling of the status glyphs


def alarm_glyph(rgb, h=GLYPH_H):
    """A solid alarm clock: round body, two bells, two legs, black hands. h x h px."""
    k = GLYPH_SS
    s = h / 26
    im = Image.new('RGBA', (h * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = rgb + (255,)
    u = s * k
    d.pieslice([0, 0, 11 * u, 11 * u], 180, 270, fill=c)                  # left bell
    d.pieslice([15 * u, 0, 26 * u, 11 * u], 270, 360, fill=c)             # right bell
    d.line([(6 * u, 21 * u), (3 * u, 25 * u)], fill=c, width=round(2 * u))  # legs
    d.line([(20 * u, 21 * u), (23 * u, 25 * u)], fill=c, width=round(2 * u))
    d.ellipse([3 * u, 3 * u, 23 * u, 23 * u], fill=c)                     # body
    d.line([(13 * u, 7 * u), (13 * u, 13.5 * u)], fill=BLACK + (255,), width=round(2.2 * u))  # hands
    d.line([(13 * u, 13 * u), (17.5 * u, 16 * u)], fill=BLACK + (255,), width=round(2.2 * u))
    return im.resize((h, h), Image.LANCZOS)


def bt_glyph(rgb, crossed=False, h=GLYPH_H):
    """A solid rounded badge with the MDI Bluetooth rune cut out in black.
    crossed: a black slash for "disconnected", inside the badge."""
    k = GLYPH_SS
    w = round(h * 20 / 26)
    im = Image.new('RGBA', (w * k, h * k), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=round(h * 7 / 26 * k),
                                         fill=rgb + (255,))
    alpha = im.getchannel('A')
    rune = mdi_mask('bluetooth', round(h * 24 / 26) * k)
    im.paste(Image.new('RGBA', rune.size, BLACK + (255,)), ((w * k - rune.width) // 2, (h * k - rune.height) // 2), rune)
    if crossed:
        ImageDraw.Draw(im).line([(0.12 * w * k, 0.10 * h * k), (0.88 * w * k, 0.90 * h * k)],
                                fill=BLACK + (255,), width=2 * k)
        im.putalpha(alpha)  # the slash stays inside the badge
    return im.resize((w, h), Image.LANCZOS)


def status_image(glyph=None, size=28):
    """The glyph centered on a transparent size x size image (the place of the old tile)."""
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    if glyph is not None:
        im.alpha_composite(glyph, ((size - glyph.width) // 2, (size - glyph.height) // 2))
    return im


def ink(im):
    return im.crop(im.getbbox())
