"""Build the assets of the watch face.

Usage (from the watchface folder; the argument is optional):
    python3 -I tools/build_assets.py [face/assets/common.r]

The output folder is committed, so face/ deploys as it is. Run this again after
a change to the images, the icons or layout.js (the cover is a render of the face).
The build reads only the files of tools/ and face/watchface/layout.js: the digits and
the labels come from the Oxanium font (tools/fonts/oxanium, SIL OFL 1.1), the weather
icons and the Bluetooth rune from an MDI subset font (tools/fonts/mdi, Apache 2.0);
everything else is drawn in code.

The images are in the 466 px design space. The face code places them with a 7 px
offset on the 480 px screen of the T-Rex 3 Pro (48mm). The two backgrounds are 480 px:
their bezel dashes go to the screen edge.
Design A2: the geometry comes from watchface/layout.js, the drawing
rules from tools/face_draw.py. The builder also writes watchface/gen.js: the image
positions and ink sizes that the face code needs.
"""
import json
import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import face_draw as FD  # noqa: E402
from render_preview import read_layout  # noqa: E402

COLORS = ['orange', 'red', 'ice', 'olive', 'nardo']
ACCENT_RGB = {
    'orange': (255, 153, 51),
    'red': (255, 90, 90),
    'ice': (160, 215, 245),
    'olive': (190, 200, 120),
    'nardo': (170, 175, 180),
}
WHITE = (255, 255, 255)
# Time sizes: scale of the 54 x 90 digit cell. Keep in sync with watchface/layout.js.
TIME_SIZES = {'S': 0.8, 'M': 1.44}
# The always-on screen: the time at 0.8 x its normal color, the day and the labels at 0.67 x.
AOD_TIME = 0.8
AOD_DATE = 0.67
# Colon squares in the backgrounds (466 space): 12 x 11 px at x 227-238, the lower one
# 34 px under the upper one. Top of the upper square before COLON_DY: main, AOD.
COLON_X = (227, 238)
COLON_TOP = {'main': 213, 'aod': 201}
COLON_RGB = {'main': (90, 97, 107), 'aod': (26, 26, 28)}
BATTERY_RGB = (181, 178, 181)

LABEL_GREY = (153, 160, 166)


def dim(rgb, f):
    return tuple(int(round(c * f)) for c in rgb)


# --- Oxanium: digits and labels ---------------------------------------------------

OXANIUM = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts', 'oxanium', 'Oxanium[wght].ttf')
WGHT = 550   # weight axis of the variable font
K = 4        # supersampling of the text
TRACK = 4    # letter spacing of the weekday and month labels (px)
_oxa = {}


def oxa(size):
    if size not in _oxa:
        f = ImageFont.truetype(OXANIUM, size)
        f.set_variation_by_axes([WGHT])
        _oxa[size] = f
    return _oxa[size]


def mask_of(ch, size):
    """Alpha mask of ch at font size (supersampled px), cropped to the ink, and the ink box
    relative to the baseline origin: (x0, y0, x1, y1), y < 0 above the baseline."""
    f = oxa(size)
    pad = size
    im = Image.new('L', (size * 3 + pad * 2, size * 2 + pad * 2), 0)
    ImageDraw.Draw(im).text((pad, pad + size), ch, font=f, fill=255, anchor='ls')
    b = im.getbbox()
    return im.crop(b), (b[0] - pad, b[1] - pad - size, b[2] - pad, b[3] - pad - size)


def size_for(ink_h):
    """Supersampled font size whose '8' is ink_h px high."""
    best = None
    for s in range(int(ink_h * K * 1.1), int(ink_h * K * 1.8)):
        _, b = mask_of('8', s)
        d = abs((b[3] - b[1]) - ink_h * K)
        if best is None or d < best[0]:
            best = (d, s)
    return best[1]


def place(mask, w, h, x, y, rgb):
    """mask (supersampled) at (x, y) (supersampled px) on a w x h image, reduced."""
    big = Image.new('L', (w * K, h * K), 0)
    big.paste(mask, (int(round(x)), int(round(y))))
    a = big.resize((w, h), Image.LANCZOS)
    out = Image.new('RGBA', (w, h), rgb + (255,))
    out.putalpha(a)
    return out


# Digit sets: cell w, h; top row and height of the digit ink; the widest digit ink that
# the layout allows (the time sets: the tap zones and EDIT_TIME_BOX in layout.js).
SETS = {
    'time_M': (78, 130, 15, 87, 60),
    'time_S': (43, 72, 8, 49, 33),
    'day': (19, 32, 4, 20, 15),
    'v24': (15, 26, 3, 16, 12),
    't22': (14, 24, 3, 15, 11),
    't26': (17, 28, 4, 17, 12),
    'st26': (17, 28, 4, 17, 12),
}
# Ink center offset from the cell center (px): the time ink is x 76-388 at M (layout.js).
INK_DX = {'time_M': -2, 'time_S': -1}
REPORT = []


def digit_set(key, dst, rgb, extra=()):
    """dst/0.png .. 9.png and the extra glyphs: (file, kind, cell width)."""
    w, h, top, ink_h, max_w = SETS[key]
    s = size_for(ink_h)
    base = (top + ink_h) * K  # baseline row (supersampled)
    os.makedirs(dst, exist_ok=True)
    widest = 0
    for d in '0123456789':
        m, b = mask_of(d, s)
        widest = max(widest, b[2] - b[0])
        x = (w * K - m.width) / 2 + INK_DX.get(key, 0) * K
        place(m, w, h, x, base + b[1], rgb).save(os.path.join(dst, d + '.png'))
    REPORT.append('%-16s size %5.1f px, widest digit ink %4.1f px (limit %d)'
                  % (os.path.basename(dst), s / K, widest / K, max_w))
    for name, kind, cw in extra:
        if kind in ('dot', 'colon'):
            m, b = mask_of('.' if kind == 'dot' else ':', s)
            im = place(m, cw, h, 3 * K, base + b[1], rgb)
        elif kind == 'neg':
            m, b = mask_of('-', s)
            im = place(m, cw, h, 2 * K, base + b[1], rgb)
        elif kind == 'inv':  # "--": two minus signs
            m, b = mask_of('-', s)
            big = Image.new('L', (m.width * 2 + 2 * K, m.height), 0)
            big.paste(m, (0, 0))
            big.paste(m, (m.width + 2 * K, 0))
            im = place(big, cw, h, 2 * K, base + b[1], rgb)
        elif kind == 'pct':  # % with ink 10 px high, on the baseline
            m, b = mask_of('%', int(s * 10 / ink_h))
            im = place(m, cw, h, 2 * K, base + b[1], rgb)
        elif kind == 'deg':  # degree sign at the digit top + 1
            m, b = mask_of('\u00b0', s)
            im = place(m, cw, h, 2 * K, (top + 1) * K, rgb)
        else:
            raise ValueError(kind)
        im.save(os.path.join(dst, name + '.png'))


def digit_fonts(out):
    """fonts/: the time sets (S, M, normal and AOD), the day, and the value fonts."""
    F = os.path.join(out, 'fonts')
    for k in TIME_SIZES:
        key = 'time_' + k
        digit_set(key, os.path.join(F, 'time_%s_h' % k), WHITE)
        digit_set(key, os.path.join(F, 'aod_%s_h' % k), dim(WHITE, AOD_TIME))
        for c in COLORS:
            digit_set(key, os.path.join(F, 'time_%s_m_%s' % (k, c)), ACCENT_RGB[c])
            digit_set(key, os.path.join(F, 'aod_%s_m_%s' % (k, c)), dim(ACCENT_RGB[c], AOD_TIME))
    for c in COLORS:
        digit_set('day', os.path.join(F, 'day_' + c), ACCENT_RGB[c])
        digit_set('day', os.path.join(F, 'aod_day_' + c), dim(ACCENT_RGB[c], AOD_DATE))
        digit_set('st26', os.path.join(F, 'st26_' + c), ACCENT_RGB[c], [('dot', 'dot', 10)])
    digit_set('v24', os.path.join(F, 'v24'), WHITE, [('dot', 'dot', 9), ('inv', 'inv', 20)])
    digit_set('v24', os.path.join(F, 'v24c'), WHITE, [('dot', 'colon', 9), ('inv', 'inv', 20), ('neg', 'neg', 11)])
    digit_set('v24', os.path.join(F, 'v24p'), WHITE, [('dot', 'dot', 9), ('inv', 'inv', 20), ('unit', 'pct', 16)])
    digit_set('v24', os.path.join(F, 'v24t'), WHITE,
              [('dot', 'dot', 9), ('inv', 'inv', 20), ('neg', 'neg', 11), ('unit', 'deg', 12)])
    digit_set('t22', os.path.join(F, 't22'), WHITE, [('inv', 'inv', 19), ('neg', 'neg', 11), ('unit', 'deg', 12)])
    digit_set('t26', os.path.join(F, 't26'), WHITE, [('inv', 'inv', 22), ('neg', 'neg', 12), ('unit', 'deg', 13)])


WEEK = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN']
MONTH = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC']


def word(text, s, track):
    ms = [mask_of(ch, s) for ch in text]
    w = sum(m.width for m, _ in ms) + track * (len(ms) - 1)
    y0 = min(b[1] for _, b in ms)
    y1 = max(b[3] for _, b in ms)
    big = Image.new('L', (w, y1 - y0), 0)
    x = 0
    for m, b in ms:
        big.paste(m, (x, b[1] - y0))
        x += m.width + track
    return big, y0


def lang_images(out):
    """lang/week_en, month_en and their AOD sets: 72 x 23, capitals 13 px high (rows 4-16).
    Weekdays right-aligned (ink to x 71), months left-aligned (ink from x 2)."""
    _, bH = mask_of('H', 100 * K)
    s = int(round(100 * K * 13 * K / (bH[3] - bH[1])))
    for words, d, right, g, ga in ((WEEK, 'week', True, 252, 169), (MONTH, 'month', False, 238, 160)):
        for aod, grey in ((False, g), (True, ga)):
            dst = os.path.join(out, 'lang', '%s_%sen' % (d, 'aod_' if aod else ''))
            os.makedirs(dst, exist_ok=True)
            for i, t in enumerate(words):
                m, y0 = word(t, s, TRACK * K)
                x = 71 * K - m.width if right else 2 * K
                place(m, 72, 23, x, 17 * K + y0, (grey,) * 3).save(os.path.join(dst, '%d.png' % i))
    REPORT.append('%-16s size %5.1f px, tracking %d px' % ('lang', s / K, TRACK))


# --- MDI weather icons -----------------------------------------------------------

# Zepp OS weather index (docs.zepp.com, newAPI sensor Weather, "index") -> MDI name.
WEATHER_MDI = [
    ('Cloudy', 'weather-cloudy'),
    ('Showers', 'weather-partly-rainy'),
    ('Snow Showers', 'weather-partly-snowy'),
    ('Sunny', 'weather-sunny'),
    ('Overcast', 'cloud'),
    ('Light Rain', 'weather-rainy'),
    ('Light Snow', 'weather-snowy'),
    ('Moderate Rain', 'weather-rainy'),
    ('Moderate Snow', 'weather-snowy'),
    ('Heavy Snow', 'weather-snowy-heavy'),
    ('Heavy Rain', 'weather-pouring'),
    ('Sandstorm', 'weather-dust'),
    ('Rain and Snow', 'weather-snowy-rainy'),
    ('Fog', 'weather-fog'),
    ('Hazy', 'weather-hazy'),
    ('T-Storms', 'weather-lightning'),
    ('Snowstorm', 'weather-snowy-heavy'),
    ('Floating dust', 'weather-dust'),
    ('Very Heavy Rainstorm', 'weather-pouring'),
    ('Rain and Hail', 'weather-hail'),
    ('T-Storms and Hail', 'weather-lightning-rainy'),
    ('Heavy Rainstorm', 'weather-pouring'),
    ('Dust', 'weather-dust'),
    ('Heavy sand storm', 'weather-dust'),
    ('Rainstorm', 'weather-pouring'),
    ('Unknown', 'minus'),
    ('Cloudy Nighttime', 'weather-night-partly-cloudy'),
    ('Showers Nighttime', 'weather-rainy'),  # MDI 7.4.47 has no night rain icon
    ('Sunny Nighttime', 'weather-night'),
]


def weather_icons(out, L):
    """weather/<color>/0-28.png: the MDI glyph (24-unit view box at 30 px, ink about 25 px)
    centered on the WEATHER_ICON cell, in the accent color."""
    W, H = L['WEATHER_ICON']['w'], L['WEATHER_ICON']['h']
    view = 30
    for c in COLORS:
        dst = os.path.join(out, 'weather', c)
        os.makedirs(dst, exist_ok=True)
        for i, (_, name) in enumerate(WEATHER_MDI):
            m = FD.mdi_mask(name, view * K)
            place(m, W, H, (W - view) / 2 * K, (H - view) / 2 * K, ACCENT_RGB[c]).save(os.path.join(dst, '%d.png' % i))


# --- drawn icons and the colon -----------------------------------------------------

def battery_icon(out):
    """icons/battery.png, 19 x 9: a rounded outline 17 x 9, a fill bar and a 2 x 4 nub."""
    big = Image.new('L', (19 * K, 9 * K), 0)
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([0, 0, 17 * K - 1, 9 * K - 1], radius=2 * K, outline=255, width=int(1.3 * K))
    d.rectangle([3 * K, 3 * K, 12 * K, 6 * K - 1], fill=255)
    d.rectangle([17 * K, int(2.5 * K), 19 * K - 1, int(6.5 * K)], fill=255)
    im = Image.new('RGBA', (19, 9), BATTERY_RGB + (255,))
    im.putalpha(big.resize((19, 9), Image.LANCZOS))
    os.makedirs(os.path.join(out, 'icons'), exist_ok=True)
    im.save(os.path.join(out, 'icons', 'battery.png'))


def colon_drawn(L, which):
    """Black 466 image with the two colon squares (COLON_X, COLON_TOP + COLON_DY)."""
    im = Image.new('RGBA', (466, 466), (0, 0, 0, 255))
    d = ImageDraw.Draw(im)
    y0 = COLON_TOP[which] + L['COLON_DY']
    for y in (y0, y0 + 34):
        d.rectangle([COLON_X[0], y, COLON_X[1], y + 10], fill=COLON_RGB[which] + (255,))
    return im


# --- edit-mode images ---------------------------------------------------------

def frame(w, h, color, width, radius=12):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle(
        [width // 2, width // 2, w - 1 - width // 2, h - 1 - width // 2],
        radius=radius, outline=color, width=width)
    return im


def compose_text(font_dir, text, hs=0, extra=None):
    """Compose digit images; extra maps a char to an image file name."""
    names = []
    for ch in text:
        if ch.isdigit():
            names.append(ch + '.png')
        else:
            names.append(extra[ch])
    ims = [Image.open(os.path.join(font_dir, n)).convert('RGBA') for n in names]
    w = sum(i.width for i in ims) + hs * (len(ims) - 1)
    h = max(i.height for i in ims)
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    x = 0
    for i in ims:
        out.paste(i, (x, h - i.height), i)
        x += i.width + hs
    return out


DIM = (33, 34, 38)


def screen_bg(img466, L, rgb, rgb5=None):
    """480 px screen image: img466 at OFFSET, and the bezel dashes out to the screen edge.
    rgb5 None: no five-second dashes (the face draws them in the accent color)."""
    o = L['OFFSET']
    box = FD.screen_box(L)
    out = Image.new('RGBA', (box[2], box[3]), (0, 0, 0, 255))
    out.alpha_composite(img466, (o, o))
    ov = FD.Overlay(box)
    FD.draw_bezel(ov, L, rgb, rgb5)
    out.alpha_composite(ov.image())
    return out


def bezel_images(L, out):
    """bezel/<color>_<k>.png: the 12 five-second dashes in each accent color.
    Returns their positions [[x, y], ...] in the design space (k = 0, 5, ..., 55)."""
    d = os.path.join(out, 'bezel')
    os.makedirs(d, exist_ok=True)
    pos = []
    for k in range(0, 60, 5):
        for c in COLORS:
            box, im = FD.bezel_image(L, k, ACCENT_RGB[c])
            im.save(os.path.join(d, '%s_%d.png' % (c, k // 5)))
        pos.append([box[0], box[1]])
    return pos


def a2_background(L, out):
    """Normal background (466): colon, panel lines, dim ticks and arc tracks, sun glyphs."""
    img = colon_drawn(L, 'main')
    ov = FD.Overlay()
    FD.panel_lines(ov, L)
    for name in L['BARS']:
        FD.draw_bar(ov, L, name, 0.0, FD.DIM_TICK)
    for name in ('bat', 'pai'):
        FD.draw_arc_track(ov, L, name)
    ov.onto(img)
    rise = Image.open(os.path.join(out, 'dicons/sunrise_orange.png')).convert('RGBA')
    sset = Image.open(os.path.join(out, 'dicons/sunset_orange.png')).convert('RGBA')
    FD.sun_caps(img, L, rise, sset)
    return img


def tick_images(L, out):
    """ticks/<bar>/<color>_<i>.png (lit, color by position) and <color>_<i>e.png (last lit
    tick, full accent). Returns the tick positions {bar: [[x, y], ...]}."""
    pos = {}
    for name in L['BARS']:
        angs = FD.bar_angles(L, name)
        n = len(angs)
        d = os.path.join(out, 'ticks', name)
        os.makedirs(d, exist_ok=True)
        pos[name] = []
        for i, a in enumerate(angs):
            for c in COLORS:
                acc = ACCENT_RGB[c]
                box, im = FD.tick_image(L, a, FD.tick_color(i, n, acc))
                im.save(os.path.join(d, '%s_%d.png' % (c, i)))
                FD.tick_image(L, a, acc)[1].save(os.path.join(d, '%s_%de.png' % (c, i)))
            pos[name].append([box[0], box[1]])
    return pos


def arc_images(L, out):
    """arcs/<arc>_<color>_<k>.png, k = 1..steps (k * 100 / steps %), all the size of the arc box."""
    d = os.path.join(out, 'arcs')
    os.makedirs(d, exist_ok=True)
    pos = {}
    steps = L['ARCS']['steps']
    for name in ('bat', 'pai'):
        for c in COLORS:
            for k in range(1, steps + 1):
                box, im = FD.arc_image(L, name, k / steps, ACCENT_RGB[c])
                im.save(os.path.join(d, '%s_%s_%d.png' % (name, c, k)))
        pos[name] = [box[0], box[1]]
    return pos


def ring_images(L, out):
    """rings/track.png and rings/<color>_<k>.png, k = 1..steps: the sleep and stress rings
    (24, 26), RING size x size. One set for both rings."""
    d = os.path.join(out, 'rings')
    os.makedirs(d, exist_ok=True)
    FD.ring_track(L).save(os.path.join(d, 'track.png'))
    steps = L['RING']['steps']
    for c in COLORS:
        for k in range(1, steps + 1):
            FD.ring_image(L, k / steps, ACCENT_RGB[c]).save(os.path.join(d, '%s_%d.png' % (c, k)))


def tile_images(out, L):
    """tiles/: the status glyphs (16 alarm, 17 phone), each on a 28 px transparent image.
    tiles/<id>_tap.png: the transparent images of the tap zones (TAP_ZONES)."""
    d = os.path.join(out, 'tiles')
    os.makedirs(d, exist_ok=True)
    for z in L['TAP_ZONES']:
        Image.new('RGBA', (z['w'], z['h']), (0, 0, 0, 0)).save(os.path.join(d, '%s_tap.png' % z['id']))
    FD.status_image().save(os.path.join(d, 'empty.png'))
    FD.status_image(FD.alarm_glyph(FD.ALARM_OFF)).save(os.path.join(d, 'alarm_off.png'))
    FD.status_image(FD.bt_glyph(FD.BT_OFF, crossed=True)).save(os.path.join(d, 'bt_off.png'))
    for c in COLORS:
        FD.status_image(FD.alarm_glyph(ACCENT_RGB[c])).save(os.path.join(d, 'alarm_%s.png' % c))
        FD.status_image(FD.bt_glyph(ACCENT_RGB[c])).save(os.path.join(d, 'bt_%s.png' % c))


def ink_box(path):
    im = Image.open(path).convert('RGBA')
    x0, y0, x1, y1 = im.getbbox()
    return [x0, y0, x1 - x0, y1 - y0]


def date_tables(L, out):
    """Ink boxes [left, top, w, h] of the date images and the derived line positions."""
    ink = {
        'month': [ink_box(os.path.join(out, 'lang/month_en/%d.png' % i)) for i in range(12)],
        'monthAod': [ink_box(os.path.join(out, 'lang/month_aod_en/%d.png' % i)) for i in range(12)],
        'week': [ink_box(os.path.join(out, 'lang/week_en/%d.png' % i)) for i in range(7)],
        'weekAod': [ink_box(os.path.join(out, 'lang/week_aod_en/%d.png' % i)) for i in range(7)],
        'weeknum': [ink_box(os.path.join(out, 'weeknum/%d.png' % n)) for n in range(1, 54)],
        'moon': ink_box(os.path.join(out, 'moon_phase/15.png')),
    }
    day = Image.open(os.path.join(out, 'fonts/day_orange/0.png'))
    D = L['DATE']
    h1 = max([day.height] + [b[3] for b in ink['month'] + ink['monthAod']])
    h2 = max([b[3] for b in ink['week'] + ink['weekAod'] + ink['weeknum']] + [ink['moon'][3]])
    y2 = D['y1'] + h1 + D['lineGap']
    gen = {'dayW': day.width, 'dayH': day.height, 'h1': h1, 'h2': h2, 'y2': y2, 'tileY': (D['y1'] + y2 + h2) / 2}
    return ink, gen


def write_gen(path, values):
    lines = ['// Generated by tools/build_assets.py from the images and layout.js. Do not edit.', '']
    for k, v in values.items():
        lines.append('export const %s = %s;' % (k, json.dumps(v, separators=(',', ':'))))
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')


def solid_box(im, cut=100):
    """Bounding box of the pixels with alpha > cut: the ink that the eye sees, without the
    soft edge. The weekday letters have a 3 px soft edge, the v24 digits a 1-3 px one."""
    return im.split()[3].point(lambda v: 255 if v > cut else 0).getbbox()


def make_week_numbers(v24_dir, dst, grey=LABEL_GREY, width=56, height=23, ink_top=4, ink_h=13):
    """"(1)" to "(53)". ink_top, ink_h: the solid ink of the digits, the same as the weekday
    letters (lang/week_en: rows 4-16), so the two parts of the second date line have the
    same size, top and bottom (operator, 2026-12-02)."""
    os.makedirs(dst, exist_ok=True)
    k = 4  # supersampling for the brackets

    def tint(im):
        t = Image.new('RGBA', im.size, grey + (255,))
        t.putalpha(im.split()[3])
        return t

    digits = {}  # digit: (image, rows of soft edge above the solid ink)
    for d in range(10):
        im = Image.open(os.path.join(v24_dir, '%d.png' % d)).convert('RGBA')
        full, solid = im.getbbox(), solid_box(im)
        im = im.crop(full)
        s = ink_h / (solid[3] - solid[1])
        h = round(im.height * s)
        digits[str(d)] = (tint(im.resize((max(1, round(im.width * s)), h), Image.LANCZOS)),
                          round((solid[1] - full[1]) * s))

    def bracket(left):
        w, h = 5, ink_h + 2
        big = Image.new('RGBA', (w * k, h * k), (0, 0, 0, 0))
        d = ImageDraw.Draw(big)
        box = [0, 0, (w * 2 - 1) * k, h * k - 1] if left else [-(w - 1) * k, 0, w * k - 1, h * k - 1]
        d.arc(box, 130 if left else -50, 230 if left else 50, fill=grey + (255,), width=2 * k)
        return big.resize((w, h), Image.LANCZOS)

    lb, rb = bracket(True), bracket(False)
    for n in range(1, 54):
        parts = [(lb, ink_top - 1)] + [(digits[c][0], ink_top - digits[c][1]) for c in str(n)] + [(rb, ink_top - 1)]
        total = sum(p.width for p, _ in parts) + 1 * (len(parts) - 1)
        im = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        x = width - total
        for p, y in parts:
            im.paste(p, (x, y), p)
            x += p.width + 1
        im.save(os.path.join(dst, '%d.png' % n))


def make_moon_phases(dst, count=30, d=15, width=17, height=23, top=4, lit=LABEL_GREY, dark=DIM):
    """Moon phase icons as seen from the northern hemisphere. Lit part in grey, dark part dim."""
    import math
    os.makedirs(dst, exist_ok=True)
    k = 4
    R = d * k / 2
    for p in range(count):
        f = p / count
        c = math.cos(2 * math.pi * f)
        big = Image.new('RGBA', (d * k, d * k), (0, 0, 0, 0))
        px = big.load()
        for yy in range(d * k):
            for xx in range(d * k):
                x = (xx + 0.5 - R) / R
                y = (yy + 0.5 - R) / R
                if x * x + y * y > 1:
                    continue
                edge = math.sqrt(1 - y * y)
                on = x > c * edge if f <= 0.5 else x < -c * edge
                px[xx, yy] = (lit if on else dark) + (255,)
        small = big.resize((d, d), Image.LANCZOS)
        im = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        im.paste(small, ((width - d) // 2, top - 1), small)
        im.save(os.path.join(dst, '%d.png' % p))


def main(out):
    face_dir = os.path.dirname(os.path.dirname(os.path.abspath(out)))
    L = read_layout(os.path.join(face_dir, 'watchface', 'layout.js'))
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)

    # Data icons in each accent color (tools/icons.py).
    from icons import ICONS
    dicons = os.path.join(out, 'dicons')
    os.makedirs(dicons)
    for key, fn in ICONS.items():
        for c in COLORS:
            fn(ACCENT_RGB[c]).save(os.path.join(dicons, '%s_%s.png' % (key, c)))

    # Digits, labels, weather icons, battery icon.
    digit_fonts(out)
    lang_images(out)
    weather_icons(out, L)
    battery_icon(out)

    # Backgrounds (466 x 466). Normal: A2 on black. AOD: the colon.
    os.makedirs(os.path.join(out, 'bg'))
    B = L['BEZEL']
    screen_bg(a2_background(L, out), L, FD.rgb_of(B['grey'])).convert('RGB').save(
        os.path.join(out, 'bg', 'main.png'))
    screen_bg(colon_drawn(L, 'aod'), L, FD.rgb_of(B['aodGrey']),
              FD.rgb_of(B['aod5'])).convert('RGB').save(os.path.join(out, 'bg', 'aod.png'))
    bezel = bezel_images(L, out)

    # Seconds pointer: a white dash on the bezel, out to the screen edge.
    FD.pointer_image(L).save(os.path.join(out, 'icons', 'sec_white.png'))

    ticks = tick_images(L, out)
    arcs = arc_images(L, out)
    ring_images(L, out)
    tile_images(out, L)

    # Week number images "(1)" to "(53)" and moon phases 0-29 for the second date line.
    make_week_numbers(os.path.join(out, 'fonts/v24'), os.path.join(out, 'weeknum'))
    make_moon_phases(os.path.join(out, 'moon_phase'))

    ink, date_gen = date_tables(L, out)
    write_gen(os.path.join(face_dir, 'watchface', 'gen.js'), {
        'TICKS': ticks, 'ARC_POS': arcs, 'BEZEL_POS': bezel, 'INK': ink, 'DATE_GEN': date_gen,
    })

    edit_images(L, out)

    # App icon and cover: a render of the face (orange). The face picker and the
    # edit-mode screen show the cover.
    from render_preview import cover
    cov = cover(out, face_dir, 'orange')
    cov.save(os.path.join(out, 'cover.png'))
    cov.resize((240, 240), Image.LANCZOS).save(os.path.join(out, 'icon.png'))
    n = sum(len(f) for _, _, f in os.walk(out))
    print('\n'.join(REPORT))
    print('assets written to', out, '(%d files)' % n)


def edit_images(L, out):
    """Edit mode: frames (select / unselect) for each box size, the tip, option previews."""
    e = os.path.join(out, 'edit')
    os.makedirs(e)
    orange = (255, 153, 51, 255)
    grey = (120, 120, 120, 255)

    def frames(pre, w, h, radius=10):
        frame(w, h, orange, 3, radius).save(os.path.join(e, '%s_frame_on.png' % pre))
        frame(w, h, grey, 2, radius).save(os.path.join(e, '%s_frame_off.png' % pre))

    KB = L['KIND_BOX']
    for kind, b in KB.items():
        frames(b['pre'], b['w'], b['h'])
    boxes = {'time': L['EDIT_TIME_BOX'], 'color': L['EDIT_COLOR_BOX'], 'weeknum': L['EDIT_WEEKNUM_BOX'],
             'moon': L['EDIT_MOON_BOX'],
             'sleepv': L['EDIT_SLEEP_BOX'], 'stressv': L['EDIT_STRESS_BOX']}
    for pre, b in boxes.items():
        frames(pre, b['w'], b['h'], 14 if pre == 'time' else 7)
    tw, th = L['EDIT_TIP']['w'], L['EDIT_TIP']['h']
    tip = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    ImageDraw.Draw(tip).rounded_rectangle([0, 0, tw - 1, th - 1], radius=th // 2, fill=(60, 60, 60, 255))
    tip.save(os.path.join(e, 'tip.png'))

    def fit(im, w, h):
        """im centered on a black w x h image; scaled down if it does not fit."""
        sc = min(1.0, (w - 4) / im.width, (h - 4) / im.height)
        if sc < 1:
            im = im.resize((max(1, round(im.width * sc)), max(1, round(im.height * sc))), Image.LANCZOS)
        bg = Image.new('RGBA', (w, h), (0, 0, 0, 255))
        bg.paste(im, ((w - im.width) // 2, (h - im.height) // 2), im)
        return bg

    def hcat(*ims, gap=4):
        ims = [i for i in ims if i is not None]
        w = sum(i.width for i in ims) + gap * (len(ims) - 1)
        h = max(i.height for i in ims)
        o = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        x = 0
        for i in ims:
            o.paste(i, (x, (h - i.height) // 2), i)
            x += i.width + gap
        return o

    # Time previews (S, M) at one scale, so S looks smaller than M.
    tb = boxes['time']
    bodies = {}
    for k in TIME_SIZES:
        hd = os.path.join(out, 'fonts/time_%s_h' % k)
        md = os.path.join(out, 'fonts/time_%s_m_orange' % k)
        bodies[k] = hcat(compose_text(hd, '10', -2), compose_text(md, '09', -2), gap=10)
    sc = min(min((tb['h'] - 6) / b.height, (tb['w'] - 10) / b.width) for b in bodies.values())
    for k, b in bodies.items():
        b = b.resize((round(b.width * sc), round(b.height * sc)), Image.LANCZOS)
        fit(b, tb['w'], tb['h']).save(os.path.join(e, 'time_%s.png' % k))

    def dash(b):
        im = Image.new('RGBA', (b['w'], b['h']), (0, 0, 0, 255))
        cx, cy = b['w'] // 2, b['h'] // 2
        ImageDraw.Draw(im).line([cx - 7, cy, cx + 7, cy], fill=(90, 90, 90, 255), width=2)
        return im

    # Data option previews for each field kind: icon in front of the value.
    dicons = os.path.join(out, 'dicons')
    v24, v24c, v24p, t22, t26 = (os.path.join(out, 'fonts', f) for f in ['v24', 'v24c', 'v24p', 't22', 't26'])
    st26 = os.path.join(out, 'fonts/st26_orange')
    U = {'u': 'unit.png'}
    vals = {
        'hum': ('hum', lambda f: compose_text(v24p, '52u', 0, U)),
        'sun': ('sunset', lambda f: compose_text(v24c, '17:58', 0, {':': 'dot.png'})),
        'alarm': ('alarm', lambda f: compose_text(v24c, '07:00', 0, {':': 'dot.png'})),
        'km': ('km', lambda f: compose_text(f, '5.2', 0, {'.': 'dot.png'})),
        'kcal': ('kcal', lambda f: compose_text(f, '312')),
        'bpm': ('bpm', lambda f: compose_text(f, '72')),
        'pai': ('pai', lambda f: compose_text(f, '45')),
        'week': ('week', lambda f: compose_text(f, '48')),
        'stairs': ('stairs', lambda f: compose_text(f, '12')),
        'uv': ('uv', lambda f: compose_text(f, '3')),
        'min': ('min', lambda f: compose_text(t26 if f == t26 else t22, '4u', 0, U)),
        'max': ('max', lambda f: compose_text(t26 if f == t26 else t22, '15u', 0, U)),
        'alt': ('altitude', lambda f: compose_text(f, '461')),
        'press': ('pressure', lambda f: compose_text(f, '1010')),
        'steps': ('steps', lambda f: compose_text(f, '6200')),
    }
    th = hcat(compose_text(os.path.join(out, 'fonts/v24t'), '12u', 0, U), compose_text(v24p, '52u', 0, U))
    for kind, b in KB.items():
        font = {'weather': t26, 'steps': st26}.get(kind, v24)
        for k, (icon, fn) in vals.items():
            if kind == 'steps' and k in ('hum', 'sun', 'alarm', 'min', 'max'):
                continue
            if kind == 'weather' and k in ('hum', 'sun', 'alarm', 'km'):
                continue
            ic = Image.open(os.path.join(dicons, '%s_orange.png' % icon)).convert('RGBA')
            fit(hcat(ic, fn(font)), b['w'], b['h']).save(os.path.join(e, '%s_%s.png' % (b['pre'], k)))
        if kind in ('row', 'corner'):
            dash(b).save(os.path.join(e, '%s_none.png' % b['pre']))  # "None"
        if kind == 'row':
            ic = Image.open(os.path.join(dicons, 'temphum_orange.png')).convert('RGBA')
            fit(hcat(ic, th), b['w'], b['h']).save(os.path.join(e, 'slot_temphum.png'))
    wicon = Image.open(os.path.join(out, 'weather/orange/3.png')).convert('RGBA')
    fit(hcat(wicon, compose_text(t26, '12u', 0, U), gap=6), KB['weather']['w'], KB['weather']['h']) \
        .save(os.path.join(e, 'wx_weather.png'))

    # Show / hide previews: week number, moon phase, side-arc percentages.
    def part(path, b):
        return fit(FD.ink(Image.open(path).convert('RGBA')), b['w'], b['h'])

    part(os.path.join(out, 'weeknum/48.png'), boxes['weeknum']).save(os.path.join(e, 'weeknum_on.png'))
    dash(boxes['weeknum']).save(os.path.join(e, 'weeknum_off.png'))
    part(os.path.join(out, 'moon_phase/10.png'), boxes['moon']).save(os.path.join(e, 'moon_on.png'))
    dash(boxes['moon']).save(os.path.join(e, 'moon_off.png'))
    for pre, icon, val in (('sleepv', 'sleep', '84'), ('stressv', 'stress', '32')):
        b = boxes[pre]
        ic = Image.open(os.path.join(dicons, '%s_orange.png' % icon)).convert('RGBA')
        fit(hcat(ic, compose_text(v24, val)), b['w'], b['h']).save(os.path.join(e, '%s_show.png' % pre))
        dash(b).save(os.path.join(e, '%s_none.png' % pre))

    # Accent color previews: a dot of the color, the size of the color box.
    cb = boxes['color']
    for c in COLORS:
        im = Image.new('RGBA', (cb['w'], cb['h']), (0, 0, 0, 255))
        cx, cy = cb['w'] // 2, cb['h'] // 2
        ImageDraw.Draw(im).ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=ACCENT_RGB[c] + (255,))
        im.save(os.path.join(e, 'color_%s.png' % c))


if __name__ == '__main__':
    out_default = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'face', 'assets', 'common.r')
    main(sys.argv[1] if len(sys.argv) > 1 else out_default)
