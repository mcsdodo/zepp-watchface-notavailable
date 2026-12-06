"""Small data icons for the watch face: solid shapes in one color.

Each function draws on a supersampled canvas and returns an RGBA image of
size (w, h) in one color. Used by build_assets.py; run alone for a preview sheet:

    python3 -I tools/icons.py out.png
"""
import math
import sys

from PIL import Image, ImageDraw

K = 8  # supersampling


def _canvas(w, h):
    im = Image.new('L', (w * K, h * K), 0)
    return im, ImageDraw.Draw(im)


def _finish(mask, w, h, rgb):
    a = mask.resize((w, h), Image.LANCZOS)
    out = Image.new('RGBA', (w, h), tuple(rgb) + (255,))
    out.putalpha(a)
    return out


def _p(pts):
    return [(x * K, y * K) for x, y in pts]


def flame(rgb, w=16, h=18):
    m, d = _canvas(w, h)
    d.ellipse(_p([(2, 7.2), (14, 17.6)]), fill=255)
    d.polygon(_p([(2.3, 12.5), (3.2, 8), (6.6, 3.6), (7.4, 0.4), (10, 4.4), (11.2, 2.8), (13.6, 8), (13.7, 12.5)]), fill=255)
    # inner flame cut out
    d.ellipse(_p([(5.2, 11.2), (10.8, 16.4)]), fill=0)
    d.polygon(_p([(5.4, 13.6), (8, 8.2), (10.6, 13.6)]), fill=0)
    return _finish(m, w, h, rgb)


def ruler(rgb, w=18, h=16):
    m, d = _canvas(w, h)
    big = Image.new('L', (26 * K, 8 * K), 0)
    bd = ImageDraw.Draw(big)
    bd.rounded_rectangle([0, 0, 26 * K - 1, 8 * K - 1], radius=K, fill=255)
    for i, x in enumerate(range(3, 25, 3)):
        bd.rectangle([x * K, 0, x * K + K * 1.2, (4 if i % 2 else 2.8) * K], fill=0)
    big = big.rotate(35, expand=True, resample=Image.BICUBIC)
    m.paste(big, ((w * K - big.width) // 2, (h * K - big.height) // 2), big)
    return _finish(m, w, h, rgb)


def stairs(rgb, w=18, h=16):
    m, d = _canvas(w, h)
    pts = [(1, 15), (1, 11.5), (5.5, 11.5), (5.5, 7.5), (10, 7.5), (10, 3.5), (14.5, 3.5), (14.5, 0.5), (17, 0.5), (17, 15)]
    d.polygon(_p(pts), fill=255)
    return _finish(m, w, h, rgb)


def droplet(rgb, w=14, h=18):
    m, d = _canvas(w, h)
    d.ellipse(_p([(1.5, 6), (12.5, 17)]), fill=255)
    d.polygon(_p([(7, 0.5), (1.9, 9.8), (12.1, 9.8)]), fill=255)
    d.arc(_p([(3.5, 8.5), (10.5, 15)]), 100, 170, fill=0, width=int(1.4 * K))
    return _finish(m, w, h, rgb)


def sun_horizon(rgb, up, w=20, h=18):
    m, d = _canvas(w, h)
    d.pieslice(_p([(5, 5.4), (15, 15.4)]), 180, 360, fill=255)
    for ang in (200, 235, 270, 305, 340):
        a = math.radians(ang)
        x0, y0 = 10 + 6.4 * math.cos(a), 10.4 + 6.4 * math.sin(a)
        x1, y1 = 10 + 8.6 * math.cos(a), 10.4 + 8.6 * math.sin(a)
        d.line(_p([(x0, y0), (x1, y1)]), fill=255, width=int(1.4 * K))
    d.rectangle(_p([(0.5, 11), (19.5, 12.4)]), fill=255)
    # chevron under the horizon: up = sunrise, down = sunset
    if up:
        d.line(_p([(7, 17.2), (10, 14.2), (13, 17.2)]), fill=255, width=int(1.6 * K))
    else:
        d.line(_p([(7, 14.2), (10, 17.2), (13, 14.2)]), fill=255, width=int(1.6 * K))
    return _finish(m, w, h, rgb)


def alarm(rgb, w=18, h=18):
    m, d = _canvas(w, h)
    d.ellipse(_p([(2.5, 3), (15.5, 16)]), outline=255, width=int(1.8 * K))
    d.line(_p([(9, 6), (9, 9.8), (11.6, 11.4)]), fill=255, width=int(1.6 * K))
    d.pieslice(_p([(-0.5, -0.5), (6.5, 6.5)]), 180, 270, fill=255)
    d.pieslice(_p([(11.5, -0.5), (18.5, 6.5)]), 270, 360, fill=255)
    d.line(_p([(4.6, 14.6), (3, 17)]), fill=255, width=int(1.6 * K))
    d.line(_p([(13.4, 14.6), (15, 17)]), fill=255, width=int(1.6 * K))
    return _finish(m, w, h, rgb)


def bolt(rgb, w=16, h=18):
    m, d = _canvas(w, h)
    d.polygon(_p([(10.5, 0.3), (1.5, 10.6), (7, 10.6), (4.6, 17.7), (14.5, 6.6), (9, 6.6), (11.6, 0.3)]), fill=255)
    return _finish(m, w, h, rgb)


def pulse(rgb, w=18, h=16):
    m, d = _canvas(w, h)
    d.line(_p([(0.8, 9), (4.4, 9), (6.6, 2.6), (9.6, 14.2), (12, 6), (13.6, 9), (17.2, 9)]),
           fill=255, width=int(2.4 * K), joint='curve')
    return _finish(m, w, h, rgb)


def crescent(rgb, w=14, h=18):
    """Open to the right and symmetric top to bottom: the ink is on the left, at full
    height, like the other icons. (The first one opened up-right, so its ink sat low-left.)"""
    m, d = _canvas(w, h)
    d.ellipse(_p([(0.5, 0.5), (17.5, 17.5)]), fill=255)
    d.ellipse(_p([(5.6, 1.6), (20.4, 16.4)]), fill=0)
    return _finish(m, w, h, rgb)


def footprints(rgb, w=18, h=20):
    """Two shoe prints: left one lower, right one higher. Sole and heel are separate."""
    m, d = _canvas(w, h)
    for dx, dy in ((0, 5.5), (9.5, 0)):
        d.ellipse(_p([(dx + 0.8, dy + 0.5), (dx + 7.6, dy + 9.8)]), fill=255)     # sole
        d.ellipse(_p([(dx + 1.6, dy + 10.8), (dx + 6.8, dy + 14.4)]), fill=255)   # heel
    return _finish(m, w, h, rgb)


def calendar(rgb, w=16, h=16):
    m, d = _canvas(w, h)
    d.rounded_rectangle(_p([(1, 2.5), (15, 15)]), radius=1.5 * K, outline=255, width=int(1.6 * K))
    d.rectangle(_p([(1, 2.5), (15, 6.5)]), fill=255)
    d.rectangle(_p([(4, 0.5), (5.6, 4)]), fill=255)
    d.rectangle(_p([(10.4, 0.5), (12, 4)]), fill=255)
    for x in (4, 7.2, 10.4):
        d.rectangle(_p([(x, 9), (x + 1.8, 10.6)]), fill=255)
    return _finish(m, w, h, rgb)


def uv_sun(rgb, w=18, h=18):
    m, d = _canvas(w, h)
    d.ellipse(_p([(5, 5), (13, 13)]), fill=255)
    for i in range(8):
        a = math.radians(i * 45)
        d.line(_p([(9 + 5.6 * math.cos(a), 9 + 5.6 * math.sin(a)), (9 + 8.2 * math.cos(a), 9 + 8.2 * math.sin(a))]),
               fill=255, width=int(1.6 * K))
    return _finish(m, w, h, rgb)


def thermometer(rgb, up, w=16, h=18):
    m, d = _canvas(w, h)
    d.rounded_rectangle(_p([(3, 0.5), (7.4, 12)]), radius=2.2 * K, outline=255, width=int(1.5 * K))
    d.ellipse(_p([(1.2, 10.2), (9.2, 17.8)]), fill=255)
    d.rectangle(_p([(4.6, 5 if up else 8.5), (5.8, 12)]), fill=255)
    if up:
        d.polygon(_p([(12.5, 1), (9.5, 5.4), (15.5, 5.4)]), fill=255)
        d.rectangle(_p([(11.8, 5), (13.2, 9.5)]), fill=255)
    else:
        d.polygon(_p([(12.5, 9.5), (9.5, 5.1), (15.5, 5.1)]), fill=255)
        d.rectangle(_p([(11.8, 1), (13.2, 5.5)]), fill=255)
    return _finish(m, w, h, rgb)


def thermo_drop(rgb, w=18, h=18):
    """Thermometer with a droplet: current temperature + humidity."""
    m, d = _canvas(w, h)
    d.rounded_rectangle(_p([(2.6, 0.5), (7, 12)]), radius=2.2 * K, outline=255, width=int(1.5 * K))
    d.ellipse(_p([(0.8, 10.2), (8.8, 17.8)]), fill=255)
    d.rectangle(_p([(4.2, 5), (5.4, 12)]), fill=255)
    d.ellipse(_p([(10.4, 9), (17, 15.6)]), fill=255)
    d.polygon(_p([(13.7, 4), (10.8, 10.6), (16.6, 10.6)]), fill=255)
    return _finish(m, w, h, rgb)


def mountain(rgb, w=20, h=14):
    m, d = _canvas(w, h)
    d.polygon(_p([(0.5, 13.5), (7.5, 2), (11, 7.6), (13.5, 4.5), (19.5, 13.5)]), fill=255)
    d.polygon(_p([(7.5, 2), (5.6, 5.1), (7.5, 4.4), (9.2, 4.8)]), fill=0)
    return _finish(m, w, h, rgb)


def gauge(rgb, w=18, h=16):
    m, d = _canvas(w, h)
    d.arc(_p([(1, 1), (17, 17)]), 180, 360, fill=255, width=int(2.2 * K))
    for ang in (200, 235, 270, 305, 340):
        a = math.radians(ang)
        d.line(_p([(9 + 5 * math.cos(a), 9 + 5 * math.sin(a)), (9 + 6.4 * math.cos(a), 9 + 6.4 * math.sin(a))]),
               fill=255, width=int(1.2 * K))
    d.line(_p([(9, 9.5), (13.4, 4.6)]), fill=255, width=int(1.8 * K))
    d.ellipse(_p([(7, 7.5), (11, 11.5)]), fill=255)
    return _finish(m, w, h, rgb)


def heart(rgb, w=18, h=16):
    m, d = _canvas(w, h)
    d.ellipse(_p([(1, 1), (9.6, 9.6)]), fill=255)
    d.ellipse(_p([(8.4, 1), (17, 9.6)]), fill=255)
    d.polygon(_p([(1.5, 7), (9, 15.2), (16.5, 7), (9, 4)]), fill=255)
    return _finish(m, w, h, rgb)


ICONS = {
    'kcal': lambda c: flame(c),
    'km': lambda c: ruler(c),
    'stairs': lambda c: stairs(c),
    'hum': lambda c: droplet(c),
    'sunrise': lambda c: sun_horizon(c, True),
    'sunset': lambda c: sun_horizon(c, False),
    'alarm': lambda c: alarm(c),
    'pai': lambda c: pulse(c),
    'stress': lambda c: bolt(c),
    'week': lambda c: calendar(c),
    'uv': lambda c: uv_sun(c),
    'min': lambda c: thermometer(c, False),
    'max': lambda c: thermometer(c, True),
    'temphum': lambda c: thermo_drop(c),
    'altitude': lambda c: mountain(c),
    'pressure': lambda c: gauge(c),
    'bpm': lambda c: heart(c),
    'sleep': lambda c: crescent(c),
    'steps': lambda c: footprints(c),
}


if __name__ == '__main__':
    out = sys.argv[1]
    names = list(ICONS)
    sheet = Image.new('RGBA', (len(names) * 28, 28), (0, 0, 0, 255))
    for i, n in enumerate(names):
        ic = ICONS[n]((255, 153, 51))
        sheet.paste(ic, (i * 28 + (28 - ic.width) // 2, (28 - ic.height) // 2), ic)
    sheet.resize((sheet.width * 3, sheet.height * 3), Image.NEAREST).save(out)
    print(' '.join(names))
