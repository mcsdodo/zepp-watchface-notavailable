"""The documentation page of the watch face (the design artifact, see CLAUDE.md).

    python3 -I tools/doc_page.py OUT.html [--compare REF [--note HTML]]

The page describes the face as it is: no dates and no history. A change under review goes on the "Before / after" tab only
(--compare REF; --note: what the change is, as HTML).

The page is the source of truth of the functionality: what each part can change, to
which values, and which area opens which app. It shows them from the same data that the
face code uses, so the page and the watch cannot differ. A change to them goes on the
"Before / after" tab first, with the "Functionality" table. This script writes one HTML
page with all images embedded:
  - geometry, defaults, edit boxes and tap zones (TAP_ZONES) from
    face/watchface/layout.js and gen.js,
  - field options, option lists and edit types from face/watchface/index.js (the
    FIELDS ... LISTS and *_TYPES blocks run under node),
  - every face image from render_preview.render() and the built face/assets/common.r.
The prose (what each part shows, why it is built so) is in this file; check it against
index.js when the face changes. The review skill (.claude/skills/reviewing-face-changes) publishes OUT.html.
"""
import base64
import html
import io
import json
import math
import os
import re
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render_preview as RP  # noqa: E402

TASK = os.path.dirname(HERE)
FACE = os.path.join(TASK, 'face')
ASSETS = os.path.join(FACE, 'assets', 'common.r')
L = RP.read_layout(os.path.join(FACE, 'watchface', 'layout.js'))
G = RP.read_layout(os.path.join(FACE, 'watchface', 'gen.js'))
APP = json.load(open(os.path.join(FACE, 'app.json'), encoding='utf-8'))
C = L['CENTER']
O = L['OFFSET']  # the renders are the 480 px screen; design coordinates are at O on them
BZ = L['BEZEL']
COLORS = L['COLORS']
HEX = {c: '#%06x' % L['ACCENT_HEX'][c] for c in COLORS}

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
FONT_B = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
_FONTS = {}


def font(bold, size):
    """DejaVu Sans (bold or not) for the labels of the page images.

    The Linux path first, then the file name (Pillow also looks in the font folders of the system),
    then the default font of Pillow, so the page builds on a machine with no DejaVu. Only the
    labels on the page images change then, not the face."""
    key = (bold, size)
    if key not in _FONTS:
        path = FONT_B if bold else FONT
        f = None
        for name in (path, os.path.basename(path)):
            try:
                f = ImageFont.truetype(name, size)
                break
            except OSError:
                pass
        if f is None:
            try:
                f = ImageFont.load_default(size=size)  # Pillow 10.1 or later
            except TypeError:
                f = ImageFont.load_default()
        _FONTS[key] = f
    return _FONTS[key]
MARK = (0, 200, 255)
SET = (255, 210, 60)


# ---- data from index.js ----

def code_data(src=None, lay=None):
    """FIELDS, LISTS (keys in watch order), FONT_HAS and the edit types of index.js, run under node.
    src, lay: the index.js text and layout of another commit (default: this face)."""
    lay = lay or L
    if src is None:
        src = open(os.path.join(FACE, 'watchface', 'index.js'), encoding='utf-8').read()

    def block(start, end):
        a = src.index(start)
        return src[a:src.index(end, a)]
    js = ('const DT = new Proxy({}, { get: () => 1 });'
          'const COLORS = %s; const TIME_SIZES = %s;' % (json.dumps(lay['COLORS']), json.dumps(lay['TIME_SIZES']))
          + block('const FIELDS = [', 'function fieldsFor')
          + block('const COLOR_TYPES', '// Moon phase 0-29')
          + block('const FONT_HAS = {', '};') + '};'
          + 'console.log(JSON.stringify({FIELDS, FONT_HAS,'
          + ' LISTS: Object.fromEntries(Object.entries(LISTS).map(([k, v]) => [k, v.map((f) => f.key)])),'
          + ' TYPES: Object.fromEntries(["COLOR_TYPES", "TIME_TYPES", "WEEKNUM_TYPES", "MOON_TYPES", "PCT_TYPES",'
          + ' "SLEEP_TYPES", "STRESS_TYPES"].filter((n) => eval("typeof " + n) !== "undefined").map((n) => [n, eval(n)]))}));')
    out = subprocess.run(['node', '-e', js], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


CODE = code_data()
FIELDS = {f['key']: f for f in CODE['FIELDS']}
FIELDS['none'] = {'key': 'none', 'type': 100299, 'title': 'None'}
TITLE = {k: f['title'] for k, f in FIELDS.items()}
SLOT_NO = {'wx': 5, 'tl': 6, 'tr': 7, 'r2a': 8, 'r2b': 9, 'r2c': 10, 'r5a': 20, 'r5b': 21, 'r5c': 22, 'stp': 27}
SLOTS = L['SLOTS']


def list_of(sl):
    return 'mid' if sl.get('mid') else sl['kind']


# ---- small helpers ----

def esc(t):
    return html.escape(t, quote=True)


def uri(im):
    if isinstance(im, str):
        im = Image.open(im)
    b = io.BytesIO()
    im.save(b, 'PNG', optimize=True)
    return 'data:image/png;base64,' + base64.b64encode(b.getvalue()).decode('ascii')


def polar(r, deg):
    a = math.radians(deg)
    return C + r * math.sin(a), C - r * math.cos(a)


def render(**kw):
    return RP.render(ASSETS, FACE, **kw)


def asset(p):
    return os.path.join(ASSETS, p)


def text_width(font, text, unit):
    """textWidth() of index.js."""
    fw = L['FONT_W'][font]
    w = 0
    for ch in text:
        w += fw['dot'] if ch == '.' else fw.get('neg', fw['digit']) if ch == '-' else fw['digit']
    return w + (fw['unit'] if unit else 0)


# ---- renders ----

def round_face(im):
    """The 480 px render on a round black dial, so it reads as a watch."""
    out = Image.new('RGBA', im.size, (0, 0, 0, 0))
    mask = Image.new('L', im.size, 0)
    ImageDraw.Draw(mask).ellipse([0, 0, im.width - 1, im.height - 1], fill=255)
    out.paste(im, (0, 0), mask)
    return out


def date_anchor(part):
    pos = RP.date_positions(L, G, 3, 10, 48, True, True)
    ink = {'weeknum': G['INK']['weeknum'][47], 'week': G['INK']['week'][3], 'moon': G['INK']['moon']}[part]
    x, y = pos[part]
    return x + ink[0] + ink[2] / 2, y + ink[1] + ink[3] / 2


def anchors():
    """Point of each numbered element, in the 466 px design space."""
    s = {sl['id']: (sl['cx'], sl['cy']) for sl in SLOTS}
    ar, B, T = L['ARCS'], L['BARS'], L['TIME_SIZES']['M']
    ty = G['DATE_GEN']['tileY']
    mid_r = (L['BAR_RING']['r0'] + L['BAR_RING']['r1']) / 2
    return {
        1: polar(BZ['r1'] - BZ['len'] / 2, 318), 2: polar(BZ['r1'] - BZ['len5'] / 2, 37 * 6), 3: polar(mid_r, (B['day']['a0'] + B['day']['a1']) / 2 + 30),
        4: polar(mid_r, -L['CAP_ANG']), 5: s['wx'], 6: s['tl'], 7: s['tr'], 8: s['r2a'], 9: s['r2b'], 10: s['r2c'],
        11: (T['hourRight'] - L['DIGIT_W'], L['TIME_CY']), 12: (C, L['DATE']['y1'] + G['DATE_GEN']['h1'] / 2),
        13: date_anchor('weeknum'), 14: date_anchor('week'), 15: date_anchor('moon'),
        16: (C - L['TILE']['dx'], ty), 17: (C + L['TILE']['dx'], ty),
        18: polar(ar['r'], 255), 19: polar(ar['r'], 105), 20: s['r5a'], 21: s['r5b'], 22: s['r5c'],
        24: (L['SLEEP']['cx'], L['SLEEP']['cy']),
        26: (L['STRESS']['cx'], L['STRESS']['cy']), 27: s['stp'],
    }


def badge(d, xy, label, f, rgb=MARK):
    x, y = xy
    d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=rgb + (255,))
    d.text((x, y + 1), label, font=f, fill=(0, 0, 0, 255), anchor='mm')


def numbered(face):
    """The face at 1.4x with a badge for each element in the margin and a leader line."""
    k, mx, my = 1.4, 250, 40
    fw = round(face.width * k)
    W, H = fw + 2 * mx, fw + 2 * my
    im = Image.new('RGBA', (W, H), (11, 12, 14, 255))
    im.alpha_composite(face.resize((fw, fw), Image.LANCZOS), (mx, my))
    d = ImageDraw.Draw(im)
    f_num, f_txt = font(True, 14), font(False, 15)
    pts = anchors()
    for side in 'LR':
        items = sorted([e for e in ELEMENTS if e['side'] == side], key=lambda e: pts[e['n']][1])
        for i, e in enumerate(items):
            by = my + 20 + (H - 2 * my - 40) * i / max(1, len(items) - 1)
            bx = mx - 24 if side == 'L' else mx + fw + 24
            px, py = mx + (pts[e['n']][0] + O) * k, my + (pts[e['n']][1] + O) * k
            d.line([(bx, by), (px, py)], fill=MARK + (170,), width=1)
            d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=MARK + (255,))
            badge(d, (bx, by), str(e['n']), f_num)
            if side == 'L':
                d.text((bx - 20, by + 1), e['short'], font=f_txt, fill=(225, 228, 230, 255), anchor='rm')
            else:
                d.text((bx + 20, by + 1), e['short'], font=f_txt, fill=(225, 228, 230, 255), anchor='lm')
    return im.convert('RGB')


def field_box(sl):
    """fieldBox() of index.js."""
    b = L['KIND_BOX'][sl['kind']]
    return (sl['cx'] - b['w'] / 2, sl['cy'] - b['h'] / 2 + b['dy'], b['w'], b['h'])


def setting_boxes(lay=None):
    lay = lay or L
    return [(s['n'], lay[s['box']]) for s in SETTINGS if s['box']]


def edit_boxes(face, lay=None):
    """Edit boxes over the dimmed face at 1.4x: blue = fields (element number), yellow = S1-S8.
    lay: the layout of the boxes (default: this face's layout.js)."""
    lay = lay or L
    k = 1.4
    fw = round(face.width * k)
    base = face.copy()
    base.alpha_composite(Image.new('RGBA', face.size, (0, 0, 0, 150)))
    im = Image.new('RGBA', (fw + 40, fw + 40), (11, 12, 14, 255))
    im.alpha_composite(base.resize((fw, fw), Image.LANCZOS), (20, 20))
    d = ImageDraw.Draw(im)
    f = font(True, 13)

    def rect(box, label, rgb):
        x, y, w, h = box
        p = [20 + (x + O) * k, 20 + (y + O) * k, 20 + (x + w + O) * k, 20 + (y + h + O) * k]
        d.rectangle(p, outline=rgb + (255,), width=2)
        d.text((p[0] + 4, p[1] + 2), label, font=f, fill=rgb + (255,))
    for sl in lay['SLOTS']:
        rect(field_box(sl), str(SLOT_NO[sl['id']]), MARK)
    for n, b in setting_boxes(lay):
        rect((b['x'], b['y'], b['w'], b['h']), n, SET)
    return im.convert('RGB')


def overlaps():
    boxes = [(str(SLOT_NO[sl['id']]), field_box(sl)) for sl in SLOTS]
    boxes += [(n, (b['x'], b['y'], b['w'], b['h'])) for n, b in setting_boxes()]
    bad = []
    for i, (na, a) in enumerate(boxes):
        for nb, b in boxes[i + 1:]:
            if a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]:
                bad.append((na, nb))
    return bad


def crop3(face, cx, cy, r=20, k=3):
    """3x crop of the render around the design point (cx, cy)."""
    cx, cy = cx + O, cy + O
    return face.crop((round(cx - r), round(cy - r), round(cx + r), round(cy + r))).resize((2 * r * k, 2 * r * k), Image.LANCZOS)


def tiles_sheet(on, off):
    """3x crops of the two status glyphs. Top row: on/connected. Bottom row: off/disconnected."""
    k, r, g = 3, 20, 12
    ty = G['DATE_GEN']['tileY']
    im = Image.new('RGBA', (2 * 2 * r * k + g, 2 * 2 * r * k + g), (11, 12, 14, 255))
    for j, face in enumerate((on, off)):
        for i, dx in enumerate((-L['TILE']['dx'], L['TILE']['dx'])):
            im.alpha_composite(crop3(face, C + dx, ty, r, k), (i * (2 * r * k + g), j * (2 * r * k + g)))
    return im.convert('RGB')


# ---- tap zones ----

TAP = (255, 90, 160)


def taps(lay=None):
    """The tap zones of a layout. A layout from before TAP_ZONES (commits bf491f6 to
    1432503) has ALARM_TAP (a square on the alarm glyph) and BATTERY_TAP."""
    lay = lay or L
    if 'TAP_ZONES' in lay:
        return lay['TAP_ZONES']
    out = []
    if 'ALARM_TAP' in lay:
        a = lay['ALARM_TAP']
        out.append(dict(id='alarm', part='R5-left', opens='Alarm app', type='ALARM_CLOCK', checked=False, w=a['w'], h=a['h'],
                        x=math.floor(C - lay['TILE']['dx'] - a['w'] / 2 + 0.5),
                        y=math.floor(G['DATE_GEN']['tileY'] - a['h'] / 2 + 0.5)))
    if 'BATTERY_TAP' in lay:
        out.append(dict(lay['BATTERY_TAP'], id='battery', part='left bar', opens='Battery app', type='BATTERY', checked=False))
    return out


def tap_no(part):
    """The number (T1, T2, ...) of the tap zone on a part, for the texts."""
    return ', '.join('T%d' % (i + 1) for i, z in enumerate(taps()) if z['part'] == part) or 'no tap zone'


def tap_text(z):
    return '%s (data_type.%s), x %d, y %d, %d x %d px' % (z['opens'], z['type'], z['x'], z['y'], z['w'], z['h'])


def tap_image(face, lay=None):
    """The face at 1.4x with each tap zone as a numbered dashed box (only on this picture)."""
    zones = taps(lay)
    k = 1.4
    fw = round(face.width * k)
    im = Image.new('RGBA', (fw + 40, fw + 40), (11, 12, 14, 255))
    im.alpha_composite(face.resize((fw, fw), Image.LANCZOS), (20, 20))
    fill = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    df = ImageDraw.Draw(fill)
    f = font(True, 15)
    for i, z in enumerate(zones):
        x0, y0 = 20 + (z['x'] + O) * k, 20 + (z['y'] + O) * k
        x1, y1 = x0 + z['w'] * k, y0 + z['h'] * k
        df.rectangle([x0, y0, x1, y1], fill=TAP + (45,))
    im.alpha_composite(fill)
    for i, z in enumerate(zones):
        x0, y0 = 20 + (z['x'] + O) * k, 20 + (z['y'] + O) * k
        x1, y1 = x0 + z['w'] * k, y0 + z['h'] * k
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) // 8))
            for j in range(0, n, 2):
                t0, t1 = j / n, min(1, (j + 1) / n)
                d.line([(a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0),
                        (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)], fill=TAP + (255,), width=3)
        lab = 'T%d' % (i + 1)
        tw = d.textlength(lab, font=f)
        d.rounded_rectangle([x0 + 4, y0 + 4, x0 + tw + 16, y0 + 26], 6, fill=TAP + (255,))
        d.text((x0 + 10, y0 + 15), lab, font=f, fill=(0, 0, 0, 255), anchor='lm')
    return im.convert('RGB')


# ---- text: elements and settings ----

B, AR, TK = L['BARS'], L['ARCS'], G['TICKS']
DV = L['DEMO_VALUES']


def slot_el(sid, name, short, side):
    sl = next(s for s in SLOTS if s['id'] == sid)
    lk = list_of(sl)
    return dict(n=SLOT_NO[sid], name=name, short=short, side=side,
                what='Editable data field: icon in front of the value, the group centered on (%d, %d).' % (sl['cx'], sl['cy']),
                data='List "%s", %d options. Default: %s.' % (lk, len(CODE['LISTS'][lk]), TITLE[sl['def']]),
                edit='S6, edit id %d' % (111 + SLOTS.index(sl)))


ELEMENTS = [
    dict(n=1, name='Bezel second dashes', short='Bezel dashes', side='L',
         what='60 dashes, one for each second, out to the screen edge (r %g). Grey, %g px long; every fifth dash is %g px long and in the accent color (bezel/<color>_<k>.png). The grey ones are part of bg/main.png, which is 480 px.' % (BZ['r1'], BZ['len'], BZ['len5']),
         data='Fixed image.', edit='-'),
    dict(n=2, name='Seconds pointer', short='Seconds pointer', side='L',
         what='TIME_POINTER with icons/sec_white.png (%d x %d, pivot at the bottom): a white dash on the bezel, as long as a five-second dash and a little wider, so it covers one. White in every accent color. Created last, so that it draws over the bezel dashes. Normal screen only (not in edit mode, not on AOD).' % (L['POINTER']['w'], C + O),
         data='The system turns it with the seconds.', edit='-'),
    dict(n=3, name='Top bar: daylight', short='Top bar', side='R',
         what='%d ticks from %d to %d deg, lit from the left. Lit part = (now - sunrise) / (sunset - sunrise). No lit tick before sunrise, after sunset, or without sun times.' % (len(TK['day']), B['day']['a0'], B['day']['a1']),
         data='Weather sensor, tideData.data[0] sunrise and sunset. Once a minute.', edit='-'),
    dict(n=4, name='Sunrise and sunset glyphs', short='Sunrise / sunset glyphs', side='L',
         what='Grey glyphs just past the two ends of the top bar (%d deg). Part of bg/main.png.' % L['CAP_ANG'],
         data='Fixed images.', edit='-'),
    slot_el('wx', 'Top panel field', 'R1 top panel', 'R'),
    slot_el('tl', 'Upper corner, left', 'R2-left', 'L'),
    slot_el('tr', 'Upper corner, right', 'R2-right', 'R'),
    slot_el('r2a', 'Upper row, left', 'R3-left', 'L'),
    slot_el('r2b', 'Upper row, middle', 'R3-mid', 'R'),
    slot_el('r2c', 'Upper row, right', 'R3-right', 'R'),
    dict(n=11, name='Time', short='Time', side='L',
         what='Hours in white, minutes in the accent color, with leading zeros. The colon squares are in the background. Vertical center y %d. No seconds digits.' % L['TIME_CY'],
         data='IMG_TIME. In edit mode four IMG digit images (24 h), because IMG_TIME is not drawn there.', edit='S2'),
    dict(n=12, name='Day and month', short='Day and month', side='L',
         what='Day of the month in the accent color, then the month in white, %d px apart, bottoms aligned. The line is centered on x %d as a group, so it moves with the month width.' % (L['DATE']['dayMonthGap'], C),
         data='Day 01-31, month JAN-DEC (lang/month_en).', edit='-'),
    dict(n=13, name='Week number', short='Week number', side='L',
         what='"(48)" in grey, the first part of the second date line. Its digits are as high as the weekday letters and have the same top and bottom. The parts of this line are %d px apart and centered on x %d as a group; a hidden part leaves no gap.' % (L['DATE']['partGap'], C),
         data='ISO week 1-53, computed from the date (weeknum/<n>.png).', edit='S3'),
    dict(n=14, name='Weekday', short='Weekday', side='R',
         what='Weekday in white, in the middle of the second date line.', data='MON-SUN (lang/week_en).', edit='-'),
    dict(n=15, name='Moon phase', short='Moon phase', side='R',
         what='Moon phase image, the last part of the second date line. Normal screen only, not on AOD.',
         data='30 phases (0 = new, 15 = full), computed from the date and the mean synodic month.', edit='S4'),
    dict(n=16, name='Alarm glyph', short='Alarm glyph', side='L',
         what='Alarm clock, left of the date. Accent color: an alarm is set. Dim grey: no alarm. It does not show the alarm time. A tap on it opens the alarm app (Interactions, %s).' % tap_no('R5-left'),
         data='tiles/alarm_off.png, with IMG_STATUS system_status.CLOCK (tiles/alarm_<color>.png) over it.', edit='-'),
    dict(n=17, name='Phone glyph', short='Phone glyph', side='R',
         what='Bluetooth glyph, right of the date. Accent color: the phone is connected. Red with a slash: disconnected.',
         data='tiles/bt_<color>.png, with IMG_STATUS system_status.DISCONNECT (tiles/bt_off.png) over it.', edit='-'),
    dict(n=18, name='Left bar: battery', short='Left bar', side='L',
         what='Thick arc from %d to %d deg, lit from the bottom in %d steps of 5 %%. Battery icon at the middle of the arc, no value. One of the two side bars. A tap on it opens the battery app (Interactions, %s).' % (AR['bat']['a0'], AR['bat']['a1'], AR['steps'], tap_no('left bar')),
         data='Battery sensor, getCurrent(), 0-100 %.', edit='-'),
    dict(n=19, name='Right bar: weekly PAI', short='Right bar', side='R',
         what='Thick arc from %d to %d deg, lit from the bottom; full from 100 (the weekly PAI target). PAI icon at the middle of the arc, no value. Without a value only the dim track and the icon show. A tap on it opens the PAI app (Interactions, %s).' % (AR['pai']['a0'], AR['pai']['a1'], tap_no('right bar')),
         data='Pai sensor, getTotal(): the weekly PAI. getTotal() is in the Zepp OS showcase app, not verified on the watch yet. The field option PAI shows today\'s PAI (getToday()).', edit='-'),
    slot_el('r5a', 'Lower row, left', 'R6-left', 'L'),
    slot_el('r5b', 'Lower row, middle', 'R6-mid', 'R'),
    slot_el('r5c', 'Lower row, right', 'R6-right', 'R'),
    dict(n=24, name='Sleep ring', short='R7-left sleep', side='L',
         what='A ring (radius %g, %g px wide) with the sleep score in it, 0 too (a new watch has no score yet), and the crescent icon at its outer side. The dim track is a full circle; the lit part goes clockwise from 12 o\'clock, score / 100, in %d steps of 5 %%, dark to full accent as the side bars.' % (L['RING']['r'], L['RING']['w'], L['RING']['steps']),
         data='Sleep sensor, getInfo().score, 0-100. Once a minute.', edit='S7'),
    dict(n=26, name='Stress ring', short='R7-right stress', side='R',
         what='The same ring with the stress value, 0 too, and the bolt icon at its outer side.', data='Stress sensor, getCurrent().value, 0-100. Once a minute.', edit='S8'),
    slot_el('stp', 'Bottom panel field', 'R8 bottom panel', 'L'),
]
ELEMENTS.sort(key=lambda e: e['n'])

# ---- names of the parts (the glossary; keep in sync with "Names" in docs/DEVELOPMENT.md) ----
# Rows R1-R8 from top to bottom; a field in a row: R3-left, R3-mid, R3-right. The parts
# around the rows are bars with a direction, and the bezel. Change: data = the user
# picks what the field shows; on/off = show or hide only; fixed = no setting.
NAMES = [
    dict(id='R1', name='top panel', y=SLOTS[0]['cy'], parts='The top panel field (5) in its trapezoid panel.',
         change='data: list "weather" (S6)'),
    dict(id='R2', name='upper corners', y=SLOTS[1]['cy'], parts='R2-left (6), R2-right (7).',
         change='data: list "corner" (S6)'),
    dict(id='R3', name='upper row', y=SLOTS[3]['cy'], parts='R3-left (8), R3-mid (9), R3-right (10).',
         change='data: lists "row" and "mid" (S6)'),
    dict(id='R4', name='time', y=L['TIME_CY'], parts='Hours, colon, minutes (11).',
         change='size: Time S or Time M (S2)'),
    dict(id='R5', name='date', y=G['DATE_GEN']['tileY'],
         parts='Line 1: day and month (12). Line 2: week number (13), weekday (14), moon phase (15). '
               'R5-left: alarm glyph (16). R5-right: phone glyph (17). The glyphs are as high as both lines.',
         change='on/off: week number (S3), moon phase (S4). The other parts are fixed.'),
    dict(id='R6', name='lower row', y=SLOTS[6]['cy'], parts='R6-left (20), R6-mid (21), R6-right (22).',
         change='data: lists "row" and "mid" (S6)'),
    dict(id='R7', name='lower corners', y=L['SLEEP']['cy'], parts='R7-left: sleep ring (24). R7-right: stress ring (26). Each ring has its value in it and its icon at the outer side.',
         change='on/off: sleep (S7), stress (S8)'),
    dict(id='R8', name='bottom panel', y=SLOTS[9]['cy'], parts='The bottom panel field (27) in its trapezoid panel.',
         change='data: list "steps" (S6)'),
    dict(id='top bar', name='', parts='Daylight ticks (3), sunrise and sunset glyphs (4).', change='fixed'),
    dict(id='left bar', name='', parts='Battery (18), with its icon.', change='fixed'),
    dict(id='right bar', name='', parts='Weekly PAI (19), with its icon.', change='fixed'),
    dict(id='bezel', name='', parts='Second dashes (1) and the seconds pointer (2).', change='fixed'),
]
# The part name of each element.
PART = {1: 'bezel', 2: 'bezel', 3: 'top bar', 4: 'top bar', 5: 'R1', 6: 'R2-left', 7: 'R2-right',
        8: 'R3-left', 9: 'R3-mid', 10: 'R3-right', 11: 'R4', 12: 'R5 line 1', 13: 'R5 line 2', 14: 'R5 line 2',
        15: 'R5 line 2', 16: 'R5-left', 17: 'R5-right', 18: 'left bar', 19: 'right bar', 20: 'R6-left',
        21: 'R6-mid', 22: 'R6-right', 24: 'R7-left', 26: 'R7-right', 27: 'R8'}
for _e in ELEMENTS:
    _e['part'] = PART[_e['n']]


def pill(d, xy, label, f, rgb, anchor):
    """A rounded label; anchor 'r': xy is its right end, 'l': its left end."""
    x, y = xy
    tw = d.textlength(label, font=f)
    x0 = x - tw - 16 if anchor == 'r' else x
    d.rounded_rectangle([x0, y - 12, x0 + tw + 16, y + 12], 12, fill=rgb + (255,))
    d.text((x0 + 8 + tw / 2, y + 1), label, font=f, fill=(0, 0, 0, 255), anchor='mm')
    return x0, x0 + tw + 16


def names_image(face):
    """The face at 1.4x: a line and a label for each row R1-R8, and a label for each bar and the bezel."""
    k, mx, my = 1.4, 230, 30
    fw = round(face.width * k)
    W, H = fw + 2 * mx, fw + 2 * my
    im = Image.new('RGBA', (W, H), (11, 12, 14, 255))
    im.alpha_composite(face.resize((fw, fw), Image.LANCZOS), (mx, my))
    lines = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dl = ImageDraw.Draw(lines)
    d = ImageDraw.Draw(im)
    f_b, f_t = font(True, 14), font(False, 15)

    def sp(p):
        return mx + (p[0] + O) * k, my + (p[1] + O) * k

    # Each line stops before the leftmost part of its row, so it does not cross the values.
    fx = lambda *ids: min(field_box(sl)[0] for sl in SLOTS if sl['id'] in ids)
    x0 = {'R1': fx('wx'), 'R2': fx('tl'), 'R3': fx('r2a'), 'R4': L['EDIT_TIME_BOX']['x'],
          'R5': C - L['TILE']['dx'] - L['TILE']['size'] / 2, 'R6': fx('r5a'), 'R7': L['EDIT_SLEEP_BOX']['x'], 'R8': fx('stp')}
    for n in NAMES:
        if not n['id'].startswith('R'):
            continue
        x, y = sp((x0[n['id']] - 4, n['y']))
        dl.line([(mx - 20, y), (x, y)], fill=MARK + (150,), width=2)
        dl.ellipse([x - 3, y - 3, x + 3, y + 3], fill=MARK + (255,))
    im.alpha_composite(lines)
    for n in NAMES:
        if n['id'].startswith('R'):
            y = sp((0, n['y']))[1]
            x0, _ = pill(d, (mx - 20, y), n['id'], f_b, MARK, 'r')
            d.text((x0 - 8, y + 1), n['name'], font=f_t, fill=(225, 228, 230, 255), anchor='rm')
    mid_r = (L['BAR_RING']['r0'] + L['BAR_RING']['r1']) / 2
    bars = [('top bar', polar(mid_r, 30), 'R'), ('bezel', polar(BZ['r1'] - BZ['len'] / 2, 63), 'R'),
            ('right bar', polar(AR['r'], 90), 'R'),
            ('left bar', polar(AR['r'], 270), 'L')]
    for label, p, side in bars:
        px, py = sp(p)
        by = py
        if side == 'R':
            bx = mx + fw + 20
            d.line([(bx, by), (px, py)], fill=SET + (200,), width=1)
            pill(d, (bx, by), label, f_b, SET, 'l')
        else:
            bx = mx - 20
            d.line([(bx, by), (px, py)], fill=SET + (200,), width=1)
            pill(d, (bx, by), label, f_b, SET, 'r')
        d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=SET + (255,))
    return im.convert('RGB')


def types_text(key, default):
    return ', '.join(('<b>%s</b>' if t['key'] == default else '%s') % esc(t['title']) for t in CODE['TYPES'][key])


SETTINGS = [
    dict(n='S1', name='Accent color', id='101', box='EDIT_COLOR_BOX', opts=types_text('COLOR_TYPES', L['DEFAULT_COLOR']),
         note='A hidden area under the battery icon. Nothing is drawn there on the normal screen; in edit mode a dot in the current color marks it. Colors the minutes, the day, the icons, the status glyphs, the lit parts of the bars and rings and the R8 value, and on AOD the minutes and the day.'),
    dict(n='S2', name='Time size', id='102', box='EDIT_TIME_BOX', opts=types_text('TIME_TYPES', L['DEFAULT_TIME_SIZE']),
         note='S is %gx, M is %gx of the 54 x 90 px digit cell (digit images rendered from the font at each size). Any other stored choice falls back to M.' % (L['TIME_SIZES']['S']['scale'], L['TIME_SIZES']['M']['scale'])),
    dict(n='S3', name='Week number', id='103', box='EDIT_WEEKNUM_BOX', opts=types_text('WEEKNUM_TYPES', 'on'),
         note='Shows or hides the week number (13). The box is fixed at its place for THU in week 48; the number itself moves with the weekday width.'),
    dict(n='S4', name='Moon phase', id='104', box='EDIT_MOON_BOX', opts=types_text('MOON_TYPES', 'on'),
         note='Shows or hides the moon phase (15). Fixed box, as S3.'),
    dict(n='S6', name='Field data', id='111-120', box=None, opts='One option list for each field kind (table below).',
         note='One group for each of the ten fields: 5, 6, 7, 8, 9, 10, 20, 21, 22, 27 (edit ids 111-120 in this order). The box is centered on the field (corners: 3 px lower); its size depends on the field kind.'),
    dict(n='S7', name='Sleep value', id='121', box='EDIT_SLEEP_BOX', opts=types_text('SLEEP_TYPES', 'show'),
         note='R7-left. None: no ring, no icon, no value (24).'),
    dict(n='S8', name='Stress value', id='122', box='EDIT_STRESS_BOX', opts=types_text('STRESS_TYPES', 'show'),
         note='R7-right. None: no ring, no icon, no value (26).'),
]

# Options of each setting: the *_TYPES block of index.js and the default.
SET_TYPES = {'S1': ('COLOR_TYPES', lambda lay: lay['DEFAULT_COLOR']), 'S2': ('TIME_TYPES', lambda lay: lay['DEFAULT_TIME_SIZE']),
             'S3': ('WEEKNUM_TYPES', lambda lay: 'on'), 'S4': ('MOON_TYPES', lambda lay: 'on'),
             'S7': ('SLEEP_TYPES', lambda lay: 'show'),
             'S8': ('STRESS_TYPES', lambda lay: 'show')}
# What each part of NAMES can change: its fields (S6) and its settings. 'face': the whole face.
PART_FUNCS = {'face': ([], ['S1']), 'R1': (['wx'], []), 'R2': (['tl', 'tr'], []), 'R3': (['r2a', 'r2b', 'r2c'], []),
              'R4': ([], ['S2']), 'R5': ([], ['S3', 'S4']), 'R6': (['r5a', 'r5b', 'r5c'], []),
              'R7': ([], ['S7', 'S8']), 'R8': (['stp'], []), 'top bar': ([], []), 'left bar': ([], []),
              'right bar': ([], []), 'bezel': ([], [])}
SET_NAME = {s['n']: s['name'] for s in SETTINGS}


def functions(lay=None, code=None):
    """The functionality as {item: text}, in page order: the options and the default of
    each setting and each field, and each tap zone. The compare tab diffs two of these."""
    lay, code = lay or L, code or CODE
    titles = {f['key']: f['title'] for f in code['FIELDS']}
    titles['none'] = 'None'
    out = {}
    for n, (key, dflt) in SET_TYPES.items():
        ts = code['TYPES'].get(key, [])
        out['%s %s: options' % (n, SET_NAME[n])] = ', '.join(t['title'] for t in ts)
        d = dflt(lay)
        out['%s %s: default' % (n, SET_NAME[n])] = next((t['title'] for t in ts if t['key'] == d), d)
    for sl in lay['SLOTS']:
        name = PART[SLOT_NO[sl['id']]]
        out['%s (field %d): options' % (name, SLOT_NO[sl['id']])] = ', '.join(titles.get(k, k) for k in code['LISTS'][list_of(sl)])
        out['%s (field %d): default' % (name, SLOT_NO[sl['id']])] = titles.get(sl['def'], sl['def'])
    for z in taps(lay):
        out['Tap on %s' % z['part']] = tap_text(z)
    return out


def change_cell(part):
    """The "Options" cell of the "What you can change" table: each field and setting of
    the part with its options, the default in bold."""
    fields, sets = PART_FUNCS[part]
    lines = []
    for sid in fields:
        sl = next(x for x in SLOTS if x['id'] == sid)
        opts = ', '.join(('<b>%s</b>' if k == sl['def'] else '%s') % esc(TITLE[k]) for k in CODE['LISTS'][list_of(sl)])
        lines.append('<b>%s</b> (S6): %s' % (esc(PART[SLOT_NO[sid]]), opts))
    for n in sets:
        key, dflt = SET_TYPES[n]
        lines.append('<b>%s %s</b>: %s' % (n, esc(SET_NAME[n]), types_text(key, dflt(L))))
    return '<br>'.join(lines) or '-'


def tap_cell(part):
    zs = [(i, z) for i, z in enumerate(taps()) if z['part'] == part or z['part'].startswith(part + '-')]
    return '<br>'.join('T%d %s: %s' % (i + 1, esc(z['part']), esc(z['opens'])) for i, z in zs) or '-'


# Format and data source of each option (FIELDS in index.js).
FORMAT = {
    'weather': ('Condition icon (29 images) and the current temperature with deg', 'Data type WEATHER_CURRENT (system-drawn)'),
    'hum': ('Digits and %', 'Data type HUMIDITY (system-drawn)'),
    'sun': ('Next sunrise or sunset, HH:MM; the icon shows which (in DEMO always the sunset icon). After sunset without data for tomorrow: today\'s sunrise', 'Weather sensor, tideData'),
    'alarm': ('Next alarm, HH:MM', 'Data type ALARM_CLOCK (system-drawn)'),
    'km': ('km with one decimal', 'Distance sensor, m / 1000'),
    'kcal': ('Digits', 'Calorie sensor'),
    'bpm': ('Digits; empty when the last value is 0', 'HeartRate sensor, getLast()'),
    'pai': ('Digits; 0 when the sensor has no value', 'Pai sensor, getToday()'),
    'week': ('1-53', 'ISO week, computed from the date'),
    'stairs': ('Digits', 'Data type FLOOR (system-drawn)'),
    'uv': ('Digits', 'Data type UVI (system-drawn)'),
    'min': ('Digits, minus, deg', 'Weather sensor, forecast for today, low'),
    'max': ('Digits, minus, deg', 'Weather sensor, forecast for today, high'),
    'alt': ('Digits in m. No minus in R2, R3, R6 and R8 (their fonts have none)', 'Barometer sensor, getAltitude()'),
    'press': ('Digits in hPa', 'Barometer sensor, getAirPressure()'),
    'temphum': ('Current temperature with deg, then humidity with %', 'Data types WEATHER_CURRENT and HUMIDITY (system-drawn)'),
    'steps': ('Digits', 'Step sensor'),
    'none': ('Nothing. In edit mode the frame still marks the field', '-'),
}
# The widest value we expect for each option (a choice, not a sensor limit).
WIDEST = {'weather': '-12', 'hum': '100', 'sun': '17.58', 'alarm': '07.00', 'km': '12.5', 'kcal': '2450',
          'bpm': '180', 'pai': '150', 'week': '53', 'stairs': '120', 'uv': '11', 'min': '-12', 'max': '-12',
          'alt': '2654', 'press': '1013', 'temphum': '-12 / 100', 'steps': '12345'}
KIND_TEXT = {
    'weather': ('R1 top panel', 'Value font t26: digits, minus, deg. No dot, no %, so no distance, humidity or HH:MM.'),
    'corner': ('R2 upper corners', 'No HH:MM options, no temp + humidity, and no altitude, air pressure or steps: they are wider than the corner, the room between R1 and the sunrise glyph.'),
    'row': ('R3 and R6, left and right field', 'Every option except Weather (R1 only) and temp + humidity, which is too wide next to a neighbor field.'),
    'mid': ('R3-mid and R6-mid', 'Every option except Weather (R1 only).'),
    'steps': ('R8 bottom panel', 'Value font st26 in the accent color: digits and dot. No unit and no minus, so no temperatures, humidity or HH:MM.'),
}


def kind_font(kind, key):
    f = FIELDS[key]
    return L['KIND_FONT'].get(kind) or f['font']


def width(kind, key):
    """Icon + gap + the widest value, by the rules of index.js (groupGeo, textWidth, buildTempHum)."""
    if key == 'none':
        return None
    f = FIELDS[key]
    if key == 'temphum':
        t, h = WIDEST[key].split(' / ')
        iw = L['ICON_SIZE']['temphum'][0]
        return iw + L['ICON_GAP'] + text_width('v24t', t, True) + 4 + text_width('v24p', h, True)
    font = kind_font(kind, key)
    unit = bool(f.get('unit')) and 'unit' in CODE['FONT_HAS'][font]
    if f['icon'] == 'weather':
        iw, gap = L['WEATHER_ICON']['w'], 6
    else:
        iw, gap = L['ICON_SIZE'][f['icon']][0], L['ICON_GAP']
    return iw + gap + text_width(font, WIDEST[key], unit)


# ---- HTML ----

CSS = r"""
/* Layout: one reading column on a watch-black ground; face images on black, tables scroll in their own box. */
:root {
  --bg: #0b0c0e; --panel: #15171a; --fg: #e6e8ea; --muted: #9aa0a6; --accent: #ff9933; --line: #2a2d31; --mark: #00c8ff; --set: #ffd23c; --tap: #ff5aa0;
  --display: "Space Grotesk", system-ui, sans-serif; --body: "Inter", system-ui, sans-serif; --mono: ui-monospace, SFMono-Regular, Menlo, monospace;
  color-scheme: dark;
}
body { background: var(--bg); color: var(--fg); font-family: var(--body); line-height: 1.55; }
.wrap { max-width: 1040px; margin: 0 auto; padding-block: 28px 56px; padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); display: grid; gap: 28px; }
h1, h2, h3 { font-family: var(--display); text-wrap: balance; margin: 0; }
h1 { font-size: 2rem; letter-spacing: -0.01em; }
h2 { font-size: 1.3rem; }
h3 { font-size: 1.05rem; }
p { margin: 0; max-width: 72ch; color: var(--muted); }
p b, li b, td b { color: var(--fg); font-weight: 600; }
code { font-family: var(--mono); font-size: 0.86em; color: var(--fg); background: var(--panel); border-radius: 4px; padding: 1px 5px; overflow-wrap: anywhere; }
section { display: grid; gap: 14px; min-width: 0; }
ul { margin: 0; padding-left: 1.1em; color: var(--muted); max-width: 80ch; }
li + li { margin-top: 5px; }
.tabs { display: flex; gap: 4px; border-bottom: 1px solid var(--line); flex-wrap: wrap; }
.tabs button { font: 500 0.95rem var(--display); color: var(--muted); background: none; border: 0; border-bottom: 2px solid transparent; padding: 10px 14px; margin-bottom: -1px; cursor: pointer; }
.tabs button:hover { color: var(--fg); }
.tabs button[aria-selected="true"] { color: var(--fg); border-bottom-color: var(--accent); }
.tabs button:focus-visible, .swatches button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 4px; }
.panel { display: grid; gap: 40px; }
.hero { display: grid; grid-template-columns: minmax(0, 400px) minmax(0, 1fr); gap: 32px; align-items: center; }
.hero img { width: 100%; height: auto; display: block; }
.hero .facts { display: grid; gap: 14px; }
dl.spec { margin: 0; display: grid; grid-template-columns: max-content 1fr; gap: 6px 16px; font-size: 0.92rem; }
dl.spec dt { color: var(--muted); }
dl.spec dd { margin: 0; color: var(--fg); font-variant-numeric: tabular-nums; }
@media (max-width: 720px) { .hero { grid-template-columns: 1fr; } }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 18px; }
.grid.wide { grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); }
figure { margin: 0; display: grid; gap: 8px; justify-items: center; align-content: start; min-width: 0; }
figure img { width: 100%; max-width: 300px; height: auto; display: block; }
figcaption { color: var(--muted); font-size: 0.88rem; text-align: center; max-width: 36ch; }
figcaption b { color: var(--fg); font-weight: 600; }
.big img { max-width: 1100px; border: 1px solid var(--line); border-radius: 8px; }
.big figcaption { max-width: none; }
.crop img { max-width: 180px; border: 1px solid var(--line); border-radius: 6px; }
.tbl { overflow-x: auto; border: 1px solid var(--line); border-radius: 8px; }
table { border-collapse: collapse; width: 100%; font-size: 0.88rem; min-width: 720px; }
th, td { text-align: left; vertical-align: top; padding: 8px 10px; border-bottom: 1px solid var(--line); }
th { color: var(--muted); font-weight: 600; font-size: 0.76rem; text-transform: uppercase; letter-spacing: 0.05em; white-space: nowrap; }
tr:last-child td { border-bottom: 0; }
td { color: var(--muted); }
td.n { font: 700 0.95rem var(--display); color: var(--fg); white-space: nowrap; font-variant-numeric: tabular-nums; }
td.name { color: var(--fg); font-weight: 600; min-width: 120px; }
td.num { font-variant-numeric: tabular-nums; white-space: nowrap; }
td .over { color: var(--accent); font-weight: 600; }
.notes { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 14px 28px; }
.notes div { display: grid; gap: 4px; align-content: start; }
.notes h3 { font-size: 0.98rem; }
.notes p { font-size: 0.92rem; }
.open li { padding-left: 2px; }
.key { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 6px; vertical-align: baseline; }
.swatches { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.swatches button { font: 500 0.88rem var(--body); color: var(--fg); background: var(--panel); border: 1px solid var(--line); border-radius: 999px; padding: 6px 12px 6px 8px; display: inline-flex; gap: 8px; align-items: center; cursor: pointer; }
.swatches button[aria-pressed="true"] { border-color: var(--fg); }
.swatches i { width: 14px; height: 14px; border-radius: 50%; display: inline-block; }
.igrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(116px, 1fr)); gap: 10px; }
.icell { background: #000; border: 1px solid var(--line); border-radius: 8px; padding: 14px 8px 10px; display: grid; justify-items: center; gap: 6px; min-width: 0; }
.icell .stage { height: 64px; display: flex; align-items: center; justify-content: center; }
.icell img { display: block; image-rendering: auto; }
.icell b { font-size: 0.82rem; color: var(--fg); font-weight: 600; text-align: center; }
.icell small { font-size: 0.72rem; color: var(--muted); font-family: var(--mono); text-align: center; overflow-wrap: anywhere; }
.icell span { font-size: 0.72rem; color: var(--muted); text-align: center; }
.igrid.small { grid-template-columns: repeat(auto-fill, minmax(72px, 1fr)); }
.igrid.small .stage { height: 44px; }
.src { font-size: 0.85rem; }
.ba { display: grid; gap: 12px; justify-items: center; }
.ba-switch { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; }
.ba-switch button { font: 500 0.92rem var(--body); color: var(--fg); background: var(--panel); border: 1px solid var(--line); border-radius: 999px; padding: 10px 16px; min-height: 44px; cursor: pointer; }
.ba-switch button[aria-pressed="true"] { border-color: var(--accent); color: var(--accent); }
.ba-switch button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.ba-img { width: 100%; max-width: 480px; height: auto; display: block; image-rendering: auto; }
.ba-cap { text-align: center; font-size: 0.88rem; }
"""

JS = r"""
(function () {
  var tabs = Array.prototype.slice.call(document.querySelectorAll('.tabs [role="tab"]'));
  var names = tabs.map(function (t) { return t.getAttribute('data-tab'); });
  function show(name, focus) {
    if (names.indexOf(name) < 0) name = names[0];
    tabs.forEach(function (t) {
      var on = t.getAttribute('data-tab') === name;
      t.setAttribute('aria-selected', on ? 'true' : 'false');
      t.tabIndex = on ? 0 : -1;
      document.getElementById('panel-' + t.getAttribute('data-tab')).hidden = !on;
      if (on && focus) t.focus();
    });
  }
  tabs.forEach(function (t, i) {
    t.addEventListener('click', function () {
      show(t.getAttribute('data-tab'));
      try { history.replaceState(null, '', '#' + t.getAttribute('data-tab')); } catch (e) {}
    });
    t.addEventListener('keydown', function (e) {
      var d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
      if (!d) return;
      e.preventDefault();
      show(tabs[(i + d + tabs.length) % tabs.length].getAttribute('data-tab'), true);
    });
  });
  window.addEventListener('hashchange', function () { show(location.hash.slice(1)); });
  show(location.hash.slice(1));
  var ba = document.querySelector('.ba-img'), baBtns = Array.prototype.slice.call(document.querySelectorAll('.ba-switch button')), timer = null;
  function baShow(which) {
    ba.src = ba.getAttribute('data-' + which);
    ba.alt = 'The face, ' + which + ' the change';
    baBtns.forEach(function (b) { if (b.getAttribute('data-ba') !== 'blink') b.setAttribute('aria-pressed', b.getAttribute('data-ba') === which ? 'true' : 'false'); });
  }
  baBtns.forEach(function (b) {
    b.addEventListener('click', function () {
      var k = b.getAttribute('data-ba');
      if (k === 'blink') {
        if (timer) { clearInterval(timer); timer = null; b.setAttribute('aria-pressed', 'false'); return; }
        b.setAttribute('aria-pressed', 'true');
        timer = setInterval(function () { baShow(ba.src === ba.getAttribute('data-before') ? 'after' : 'before'); }, 1000);
        return;
      }
      baShow(k);
    });
  });
  var btns = Array.prototype.slice.call(document.querySelectorAll('.swatches button'));
  btns.forEach(function (b) {
    b.addEventListener('click', function () {
      var c = b.getAttribute('data-color');
      btns.forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      document.querySelectorAll('img[data-' + c + ']').forEach(function (im) { im.src = im.getAttribute('data-' + c); });
    });
  });
})();
"""


def fig(im, caption, alt, cls=''):
    return '<figure class="%s"><img alt="%s" src="%s"><figcaption>%s</figcaption></figure>' % (cls, esc(alt), uri(im), caption)


def table(head, rows):
    h = ''.join('<th>%s</th>' % c for c in head)
    body = ''.join('<tr>%s</tr>' % ''.join(rows_cell(c) for c in r) for r in rows)
    return '<div class="tbl"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (h, body)


def rows_cell(c):
    if isinstance(c, tuple):
        cls, t = c
        return '<td class="%s">%s</td>' % (cls, t)
    return '<td>%s</td>' % c


def icell(path_fmt, title, label, scale=2, colored=True, note=''):
    """One icon cell. path_fmt has {c} for the accent color when colored."""
    p0 = asset(path_fmt.format(c=COLORS[0]))
    im = Image.open(p0)
    w, h = im.width, im.height
    data = ''
    if colored:
        data = ' '.join('data-%s="%s"' % (c, uri(asset(path_fmt.format(c=c)))) for c in COLORS)
    return ('<div class="icell"><div class="stage"><img alt="%s" src="%s" width="%d" height="%d" %s></div>'
            '<b>%s</b><small>%s, %d x %d</small>%s</div>') % (
        esc(title), uri(p0), w * scale, h * scale, data, esc(title), esc(label), w, h,
        '<span>%s</span>' % note if note else '')


# ---- before / after (--compare REF) ----

# The widest option of each field with its widest value (the "Widest values" image).
WIDE_KW = dict(values=dict(battery=100, paiWeek=999, sleep=100, stress=100, weather='-12', hum='100', kcal='2450',
                           steps='12345', sunrise=0, sunset=610),
               fields_override={'wx': 'steps', 'tl': 'kcal', 'tr': 'kcal', 'r2a': 'steps', 'r2b': 'temphum', 'r2c': 'steps',
                                'r5a': 'steps', 'r5b': 'temphum', 'r5c': 'steps'})

def flat(v, path=''):
    """layout.js value as {path: scalar}; SLOTS entries by their id."""
    out = {}
    if isinstance(v, dict):
        for k, x in v.items():
            out.update(flat(x, '%s.%s' % (path, k) if path else k))
    elif isinstance(v, list) and v and all(isinstance(x, dict) and 'id' in x for x in v):
        for x in v:
            out.update(flat({k: y for k, y in x.items() if k != 'id'}, '%s[%s]' % (path, x['id'])))
    elif isinstance(v, list):
        out[path] = json.dumps(v)
    else:
        out[path] = v
    return out


def points(lay):
    """Named points (466 space) of the parts that move, for the distance-from-center column."""
    S = lay['SIDE']
    pts = {'Field %d (%s)' % (SLOT_NO[sl['id']], sl['id']): (sl['cx'], sl['cy']) for sl in lay['SLOTS']}
    pts.update({'Battery icon': (S['batIcon']['cx'], S['batIcon']['cy']),
                'Right arc icon': (S['paiIcon' if 'paiIcon' in S else 'goalIcon']['cx'], S['paiIcon' if 'paiIcon' in S else 'goalIcon']['cy']),
                **({'Battery %': (S['batValue']['cx'], S['batValue']['cy'])} if 'batValue' in S else {}),
                **({'Right arc value': (S['paiValue']['cx'], S['paiValue']['cy'])} if 'paiValue' in S else {}),
                'Sleep value': (lay['SLEEP']['cx'], lay['SLEEP']['cy']), 'Stress value': (lay['STRESS']['cx'], lay['STRESS']['cy']),
                'Alarm glyph': (C - lay['TILE']['dx'], None), 'Phone glyph': (C + lay['TILE']['dx'], None)})
    return pts


def compare_panel(w, ref, now, note=None):
    """The "Before / after" tab."""
    before, LB = RP.ref_renders(ref, {
        'face': {'pointer': None}, 'wide': WIDE_KW, 'aod': {'aod': True}})
    after = {'face': render(pointer=None), 'wide': render(**WIDE_KW), 'aod': render(aod=True)}
    w('<div class="panel" id="panel-compare" role="tabpanel" aria-labelledby="tab-compare" hidden>')
    w('<section><h2>Before and after</h2>')
    w('<p><b>Before</b> is commit <code>%s</code>, the build on the watch, drawn by the tools of that commit. '
      '<b>After</b> is the face in this build. The tables below list each change of the functionality, each moved part and each changed value.</p>' % esc(ref))
    if note:
        w('<p>%s</p>' % note)
    # Functionality: options, defaults and tap zones, before and after.
    try:
        src = subprocess.run(['git', '-C', RP.repo_top(), 'show', RP.ref_path(ref, 'face/watchface/index.js')],
                             capture_output=True, text=True, check=True).stdout
        fb, fa = functions(LB, code_data(src, LB)), functions()
        rows = [[('name', esc(k)), esc(fb.get(k, '-')), esc(fa.get(k, '-'))]
                for k in list(fa) + [k for k in fb if k not in fa] if fb.get(k) != fa.get(k)]
        w('<h3>Functionality</h3><p>Each option, default and tap zone that is different (What you can change, Interactions). '
          '"-": the item does not exist on that side.</p>')
        w(table(['Item', 'Before', 'After'], rows) if rows else '<p><b>No change</b> of the functionality.</p>')
    except (subprocess.CalledProcessError, ValueError, KeyError) as e:
        w('<p><b>Functionality:</b> not compared (the code of %s cannot be read: %s).</p>' % (esc(ref), esc(str(e)[:80])))
    w('<div class="ba"><div class="ba-switch" role="group" aria-label="Show">'
      '<button type="button" data-ba="before" aria-pressed="false">Before</button>'
      '<button type="button" data-ba="after" aria-pressed="true">After</button>'
      '<button type="button" data-ba="blink" aria-pressed="false">Switch every second</button></div>'
      '<img class="ba-img" alt="The face, after the change" src="%s" data-before="%s" data-after="%s">'
      '<p class="ba-cap">Same place, same size: switch to see each move. Demo values, orange, no seconds pointer.</p></div>' % (
          uri(round_face(after['face'])), uri(round_face(before['face'])), uri(round_face(after['face']))))
    w('</section>')
    w('<section><h2>Side by side</h2><div class="grid wide">')
    for key, title in (('wide', 'Widest values'), ('aod', 'Always-on display')):
        w(fig(round_face(before[key]), '<b>Before:</b> %s' % title, '%s, before' % title))
        w(fig(round_face(after[key]), '<b>After:</b> %s' % title, '%s, after' % title))
    w('</div><div class="grid wide">')
    w(fig(tap_image(before['face'], LB), '<b>Before:</b> tap zones', 'Tap zones, before', 'big'))
    w(fig(tap_image(after['face']), '<b>After:</b> tap zones', 'Tap zones, after', 'big'))
    w('</div><div class="grid wide">')
    w(fig(edit_boxes(before['face'], LB), '<b>Before:</b> edit boxes', 'Edit boxes, before', 'big'))
    w(fig(edit_boxes(after['face']), '<b>After:</b> edit boxes. %s' % (
        'No box overlaps another.' if not overlaps() else 'Overlaps: %s.' % esc(str(overlaps()))), 'Edit boxes, after', 'big'))
    w('</div></section>')
    # distance from the center
    pb, pa = points(LB), points(L)
    rows = []
    for name in pa:
        (xb, yb), (xa, ya) = pb[name], pa[name]
        rb = math.hypot(xb - C, (yb if yb is not None else C) - C)
        ra = math.hypot(xa - C, (ya if ya is not None else C) - C)
        pos = lambda x, y: '%g' % x if y is None else '%g, %g' % (x, y)
        rows.append([('name', name), pos(xb, yb), pos(xa, ya), ('num', '%.1f -> %.1f' % (rb, ra)),
                     ('num', '%+.1f' % (ra - rb))])
    w('<section><h2>Distance from the center</h2><p>The points of the parts, before and after. '
      'Alarm and phone glyphs: x only.</p>')
    w(table(['Part', 'Before (x, y)', 'After (x, y)', 'Radius', 'Change'], rows))
    w('</section>')
    fb, fa = flat(LB), flat(L)
    rows = [[('name', k), esc(str(fb.get(k, '-'))), esc(str(fa.get(k, '-')))]
            for k in sorted(set(fb) | set(fa)) if fb.get(k) != fa.get(k)]
    w('<section><h2>Every changed value in layout.js</h2><p>466 px design space, center 233. Radii are the same on the 480 px screen. '
      'A value with "-" before is new in layout.js.</p>')
    w(table(['Value', 'Before', 'After'], rows))
    w('</section></div>')


def page(compare=None, note=None):
    face = render()
    out = []
    w = out.append
    fdir_bytes = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(ASSETS) for f in fs)
    fdir_files = sum(len(fs) for _, _, fs in os.walk(ASSETS))
    ver = APP['app']['version']['name']
    api = APP['runtime']['apiVersion']['minVersion']

    w('<!DOCTYPE html>')
    w('<title>Watchface NotAvailable</title>')
    w('<meta name="claude:viewport-fit-sides" content="cover">')
    w('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&family=Space+Grotesk:wght@500;700&display=swap">')
    w('<style>%s</style>' % CSS)
    w('<div class="wrap">')
    w('<nav class="tabs" role="tablist" aria-label="Pages">'
      '<button type="button" role="tab" id="tab-face" data-tab="face" aria-controls="panel-face" aria-selected="true">The face</button>'
      '<button type="button" role="tab" id="tab-reference" data-tab="reference" aria-controls="panel-reference" aria-selected="false" tabindex="-1">Reference</button>'
      '<button type="button" role="tab" id="tab-icon-set" data-tab="icon-set" aria-controls="panel-icon-set" aria-selected="false" tabindex="-1">Icon set</button>'
      + ('<button type="button" role="tab" id="tab-compare" data-tab="compare" aria-controls="panel-compare" aria-selected="false" tabindex="-1">Before / after</button>' if compare else '')
      + '</nav>')

    # ---------------- tab 1: the face ----------------
    w('<div class="panel" id="panel-face" role="tabpanel" aria-labelledby="tab-face">')
    w('<section class="hero"><img alt="The watch face in orange at 10:09:37 on Thursday 26 November: the daylight ticks of the top bar, the weather panel, two corner fields, two rows of three fields, a big time with the date under it, alarm and Bluetooth glyphs, the battery and weekly PAI bars at the sides, the sleep and stress rings and the steps panel." src="%s">' % uri(round_face(face)))
    w('<div class="facts"><h1>Watchface NotAvailable</h1>')
    w('<p>A Zepp OS watch face for the Amazfit T-Rex 3 Pro (48mm). A tick bar on top, thick bars at the left and right, the date under the time, sleep and stress rings and a steps panel at the bottom. Ten data fields and seven other settings change on the watch. Icons, no text labels.</p>')
    w('<dl class="spec"><dt>App</dt><dd>%s %s, appId %d</dd>' % (esc(APP['app']['appName']), ver, APP['app']['appId']))
    w('<dt>API</dt><dd>Zepp OS new API (@zos/ui, @zos/sensor), API level %s</dd>' % api)
    w('<dt>Screen</dt><dd>480 px round; the face is drawn in a 466 px design space, %d px in from the edge. The backgrounds and the bezel dashes use the whole 480 px.</dd>' % O)
    w('<dt>Images</dt><dd>%d files, %.1f MB in face/assets/common.r</dd>' % (fdir_files, fdir_bytes / 1e6))
    w('<dt>State</dt><dd>Works in the Zepp OS Simulator and on the watch. The repo build has DEMO = %s.</dd></dl>' % ('true' if L['DEMO'] else 'false'))
    w('<p class="src">All images on this page are drawn from the built face by <code>tools/render_preview.py</code>, with the demo values at 10:09:37, Thursday 26 November (week 48).</p>')
    w('</div></section>')

    # Names
    w('<section><h2>Names</h2><p>Use these names when you talk about the face. The rows R1-R8 go from top to bottom. A field in a row has the position after the row: R3-left, R3-mid, R3-right. The parts around the rows are bars with a direction, and the bezel. Change: <b>data</b> = you select what the field shows; <b>on/off</b> = you can only show or hide it; <b>fixed</b> = no setting. The accent color (S1) is for the full face, not for one row. The numbers in brackets are the element numbers (next image).</p>')
    w(fig(names_image(face), '<span class="key" style="background:var(--mark)"></span>Blue: the rows R1-R8. <span class="key" style="background:var(--set)"></span>Yellow: the bars and the bezel.', 'The face at 1.4x with a line and a label for each row R1 to R8 in the left margin, and labels for the top, bottom, left and right bar and the bezel.', 'big'))
    w('</section>')

    # What you can change
    w('<section><h2>What you can change</h2><p>All the functionality of the face, one row for each part: what you can change in edit mode, to which values, and what a tap opens. Bold: the default. The S numbers are the edit groups (Edit mode, Reference tab). This table and the watch use the same data (layout.js, index.js).</p>')
    rows = [(('name', 'whole face'), 'The accent color of all parts.', 'data', change_cell('face'), '-')]
    for n in NAMES:
        rows.append((('name', esc(n['id'] + (' ' + n['name'] if n['name'] else ''))), esc(n['parts']), esc(n['change']),
                     change_cell(n['id']), tap_cell(n['id'])))
    w(table(['Name', 'Parts', 'Change', 'Options', 'Tap opens'], rows))
    w('</section>')

    # Interactions
    zones = taps()
    w('<section><h2>Interactions</h2><p>A tap in a zone opens the system app of its data type. The zones are invisible on the watch: the dashed boxes are only on this picture. Normal screen only: no zone on the always-on display and in edit mode. Long-press anywhere: edit mode. There are no other taps.</p>')
    w(fig(tap_image(render(pointer=None)), '<span class="key" style="background:var(--tap)"></span>Pink dashed boxes: the tap zones T1-T%d.' % len(zones),
          'The face at 1.4x with a numbered dashed box for each tap zone.', 'big'))
    w(table(['#', 'Part', 'Opens', 'Data type', 'Area (x, y, w, h)', 'Screen', 'Checked on the watch'],
            [(('n', 'T%d' % (i + 1)), ('name', esc(z['part'])), esc(z['opens']), ('num', esc(z['type'])),
              ('num', '%d, %d, %d, %d' % (z['x'], z['y'], z['w'], z['h'])), 'normal', 'yes' if z['checked'] else '<b>not yet</b>')
             for i, z in enumerate(zones)]))
    w('</section>')

    # Parts
    w('<section><h2>The parts</h2><p>Each number has one row in the element table on the Reference tab. Coordinates there are in the 466 px design space, center 233. Angles: 0 = 12 o\'clock, clockwise.</p>')
    w(fig(numbered(face), 'Blue numbers: the 27 elements. Fields 5-10, 20-22 and 27 are editable.', 'The face at 1.4x with 27 numbered markers; leader lines go from each marker in the left and right margin to its element.', 'big'))
    w('</section>')

    # Accent colors
    w('<section><h2>Accent color</h2><p>The accent color colors the minutes, the day, every data icon, the status glyphs, the lit parts of the bars and the R8 value. On AOD it colors the minutes and the day. The hours, the month, the weekday and the field values stay white. Change it in edit mode (S1).</p><div class="grid">')
    for c in COLORS:
        w(fig(round_face(render(color=c)), '<b>%s</b>%s' % (c, ', default' if c == L['DEFAULT_COLOR'] else ''), 'The face in the %s accent color' % c))
    w('</div></section>')

    # Edit mode
    w('<section><h2>Edit mode</h2>')
    w('<p>Long-press the face to edit it. In the simulator, Backspace leaves edit mode. Each box is one edit group. The frames show the live value of the current choice, not the option previews. A new choice shows after edit mode ends, because the face rebuilds then.</p>')
    bad = overlaps()
    edit_face = render(pointer=None)
    edit_face.alpha_composite(Image.open(asset('edit/color_%s.png' % L['DEFAULT_COLOR'])).convert('RGBA'),
                              (L['EDIT_COLOR_BOX']['x'], L['EDIT_COLOR_BOX']['y']))
    w(fig(edit_boxes(edit_face), '<span class="key" style="background:var(--mark)"></span>Blue: the ten field groups (S6), with the element number. <span class="key" style="background:var(--set)"></span>Yellow: settings S1-S4, S7, S8. As in edit mode: no seconds pointer, and the accent dot in box S1. %s' % ('No box overlaps another.' if not bad else 'Overlaps: %s.' % esc(str(bad))),
          'Edit boxes over the dimmed face: blue boxes with field numbers, yellow boxes S1 to S8.', 'big'))
    w('<div class="grid">')
    w(fig(round_face(render(size='S')), '<b>S2 Time S</b> (%gx). Default: M (%gx).' % (L['TIME_SIZES']['S']['scale'], L['TIME_SIZES']['M']['scale']), 'The face with the small time'))
    w(fig(round_face(render(weeknum=False, moon=False)), '<b>S3 and S4 off</b>: the second date line is the weekday only, centered.', 'The face with week number and moon phase hidden'))
    w(fig(round_face(render(sleep=False, stress=False, fields_override={'tl': 'none', 'tr': 'none'})), '<b>None</b> in R2-left and R2-right (S6), sleep and stress values off (R7, S7, S8).', 'The face with empty upper corners and no sleep and stress values'))
    w(fig(round_face(render(fields_override={'r5b': 'temphum'})), '<b>Temp + humidity</b> in R6-mid: two values side by side, "-1°81%".', 'The face with temperature 12 degrees and humidity 52 percent in the lower middle field'))
    w('</div></section>')

    # States
    worst = render(**WIDE_KW)
    empty = {k: '' for k in ('min', 'max', 'press', 'alt', 'bpm', 'km', 'kcal', 'steps')}
    nodata = render(values=dict(empty, paiWeek=None, sleep=0, stress=0, sunrise=0, sunset=0))
    w('<section><h2>States</h2><div class="grid wide">')
    w(fig(round_face(worst), '<b>Widest values.</b> The widest option of each field with its widest value (width table on the Reference tab), all bars and rings full, weekly PAI 999. Temp + humidity in a middle field overlaps wide outer fields; 5-digit steps are a little wider than the panels at their center.', 'Worst case with wide values in every field'))
    w(fig(round_face(nodata), '<b>No values</b> in the default fields. A sensor field that cannot read a value shows its icon alone, centered; a sensor that reads 0 shows 0. No lit ticks, no lit ring part (sleep and stress 0); the right bar shows its dim track and icon, no number. The system draws the data-type fields (here Weather and Floors, shown with their sample values): what it draws without data is not verified, and their icons stay at a typical width.', 'Every field shows only its icon, no tick is lit, the right bar has no number'))
    w(fig(round_face(render(aod=True)), '<b>Always-on display.</b> Time and the two date lines on bg/aod.png. No moon phase, bars, fields, glyphs or pointer.', 'The always-on screen: time and date only'))
    w(fig(tiles_sheet(face, render(alarm=False, phone=False)), '<b>Status glyphs</b> at 3x. Top: alarm set, phone connected. Bottom: no alarm, phone disconnected.', 'Status glyphs at 3x: accent alarm clock and Bluetooth glyph on top; dim alarm clock and red crossed Bluetooth glyph below.'))
    w('</div></section>')

    # Design notes
    sec = polar(BZ['r1'] - 12, 37 * 6)
    crops = (fig(crop3(render(pointer='orange'), *sec, 32), 'Orange pointer at 37 s: it looks like a five-second dash.', 'Orange pointer on the bezel', 'crop')
             + fig(crop3(face, *sec, 32), 'White pointer at 37 s: clearly separate.', 'White pointer on the bezel', 'crop'))
    w('<section><h2>Why it is built this way</h2><div class="notes">')
    notes = [
        ('White seconds pointer', 'An accent-colored pointer looks like one of the accent five-second dashes. White stays separate in every accent color (crops below).'),
        ('Bezel to the screen edge', 'The bezel dashes go out to the edge of the screen: light grey one-second dashes, bright enough to see on the watch, and accent five-second dashes.'),
        ('No seconds digits', 'The pointer on the bezel shows the seconds, so the time has no seconds digits under it.'),
        ('Time sizes S and M only', 'The date sits under the time, so a larger or split time would collide with it.'),
        ('Date lines centered as a group', 'Both date lines are centered on x 233 as a whole, so a long month or weekday stays centered. A hidden week number or moon leaves no gap.'),
        ('Hidden accent-color area', 'The accent color has its own small box under the battery icon, not on the battery itself. A group for the whole face blocks every other group in the simulator.'),
        ('Rings in R7, no bottom bar', 'The sleep score and the stress level are rings with the value in them. No bar runs along the bottom, so R8 is tall and the face shows no step goal. The right bar shows the weekly PAI.'),
        ('Option lists by the room of the field', 'Each field kind gets only the options that fit its room and its value font. The width table on the Reference tab has the numbers.'),
        ('Every edit group on every build', 'A group created only for some choices does not show in edit mode (simulator). All groups are created first, then the face is drawn from their choices.'),
        ('Status glyphs under IMG_STATUS', 'system_status has CLOCK (alarm on) and DISCONNECT, but no "connected" state. So the face draws the dim alarm glyph and the connected glyph, and IMG_STATUS draws its image over them. If IMG_STATUS or ui.system_status is missing, the face draws an empty image at both places.'),
        ('Only IMG widgets move', 'Field values are TEXT_IMG widgets centered on a fixed point; only the icon moves with the value width. The day is two digit images, so the centered date line can move. prop.X on TEXT_IMG is not proven.'),
        ('Data types for values without a sensor', 'Humidity, alarm, floors, UV and the current temperature have no @zos/sensor class. Those fields bind a TEXT_IMG to the system data type, and the icon stays at a typical width. An option drops out of every list if ui.data_type does not have its type; the counts on the Reference tab are the upper limit. If the default drops out, the field takes the first option of its list (Weather -> Calories in R1).'),
        ('Demo mode', 'With DEMO = true (layout.js) the fields, the left and right bars, the sleep and stress rings, the sun times of the top bar and the weather icon show the fixed sample values, because the simulator mocks only heart rate, calories and steps. The time, the date and the week number are always real. Set DEMO = false for the watch. With DEMO = false the battery still shows the sample 75 % if the Battery sensor class is missing.'),
    ]
    for t, d in notes:
        w('<div><h3>%s</h3><p>%s</p></div>' % (esc(t), esc(d)))
    w('</div><div class="grid">%s</div></section>' % crops)

    # Not verified
    w('<section class="open"><h2>Not verified yet</h2><ul>')
    for t in [
        'The single items below on the real watch: the face runs there, but nobody checked them one by one yet.',
        'IMG_STATUS CLOCK and DISCONNECT on the T-Rex 3 Pro (the build log line shows if they exist).',
        'Which data types ui.data_type has on the watch, and what the system draws in a data-type field without a value.',
        'Altitude and air pressure: the simulator has no barometer.',
        'If the seconds pointer moves in steps or sweeps, and if it covers the accent five-second dashes on the watch.',
        'If the grey bezel dashes are bright enough on the watch, and if the dash ends show at the round edge of the screen.',
        'If prop.VISIBLE hides a TEXT_IMG on the watch. An empty TEXT_IMG draws "0" on the watch, so a value without data is hidden, not emptied.',
        'The top bar and the sunrise/sunset field with real tideData (the simulator runs with DEMO = true).',
        '12 h time format.',
        'prop.X and prop.Y on TEXT_IMG and IMG_LEVEL; the face avoids them.',
        'Where the option previews (edit/*.png) show, if anywhere: the edit frames do not show them.',
    ] + ['Tap zone T%d (%s): if a tap opens the %s on the watch, and which page. The simulator has no system apps.' % (
            i + 1, z['part'], z['opens'].lower()) for i, z in enumerate(taps()) if not z['checked']]:
        w('<li>%s</li>' % esc(t))
    w('</ul><h3>Not built</h3><ul>')
    for t in ['Tap zones on the other parts: only the zones in the Interactions table exist.', 'Month and weekday images for other languages: English only.']:
        w('<li>%s</li>' % esc(t))
    w('</ul><p class="src">This page is made by <code>tools/doc_page.py</code>.</p></section>')
    w('</div>')

    # ---------------- tab 2: reference ----------------
    w('<div class="panel" id="panel-reference" role="tabpanel" aria-labelledby="tab-reference" hidden>')
    w('<section><h2>Elements</h2><p>The numbers of the image on the first tab. "Once a minute": the face updates these values each minute and when the screen comes back on.</p>')
    w(table(['#', 'Element', 'Name', 'What it shows', 'Data', 'Edit'],
            [(('n', str(e['n'])), ('name', esc(e['name'])), ('name', esc(e['part'])), esc(e['what']), esc(e['data']), esc(e['edit'])) for e in ELEMENTS]))
    w('</section>')

    w('<section><h2>Settings</h2><p>Option names as the watch shows them. Bold: the default. Box: x, y, w, h in the design space (layout.js).</p>')
    rows = []
    for s in SETTINGS:
        b = L[s['box']] if s['box'] else None
        rows.append((('n', s['n']), ('name', esc(s['name'])), ('num', s['id']), s['opts'],
                     ('num', '%d, %d, %d, %d' % (b['x'], b['y'], b['w'], b['h']) if b else 'each field'), esc(s['note'])))
    w(table(['#', 'Setting', 'Edit id', 'Options', 'Box', 'Note'], rows))
    w('</section>')

    w('<section><h2>Field option lists</h2><p>The lists of <code>LISTS</code> in index.js, in the order the watch shows them. Bold: the default of a field in that list.</p>')
    rows = []
    for k in ('weather', 'corner', 'row', 'mid', 'steps'):
        nums = [sl for sl in SLOTS if list_of(sl) == k]
        defs = {sl['def'] for sl in nums}
        opts = ', '.join(('<b>%s</b>' if o in defs else '%s') % esc(TITLE[o]) for o in CODE['LISTS'][k])
        fields = ', '.join('%d (%s)' % (SLOT_NO[sl['id']], esc(TITLE[sl['def']])) for sl in nums)
        rows.append((('n', k), ('name', esc(KIND_TEXT[k][0])), fields, esc(KIND_TEXT[k][1]), opts))
    w(table(['List', 'Kind', 'Fields (default)', 'Rule', 'Options'], rows))
    w('</section>')

    w('<section><h2>Options</h2><p>Width: icon + gap + the widest value we expect, by the width rules of index.js (<code>textWidth</code>, <code>FONT_W</code>, <code>ICON_SIZE</code>). Fields in a row are %d px apart (center to center). <span style="color:var(--accent);font-weight:600">Accent</span>: wider than 100 px.</p>' % (SLOTS[4]['cx'] - SLOTS[3]['cx']))
    rows = []
    for key in [f['key'] for f in CODE['FIELDS']] + ['none']:
        f = FIELDS[key]
        lists = [k for k in ('weather', 'corner', 'row', 'mid', 'steps') if key in CODE['LISTS'][k]]

        def wcell(kind, in_list):
            if not in_list or key == 'none':
                return ('num', '-')
            px = width(kind, key)
            return ('num', ('<span class="over">%d px</span>' if px > 100 else '%d px') % px)
        rows.append((('n', esc(key)), ('name', esc(f['title'])), ('num', str(f['type'])), esc(FORMAT[key][0]), esc(FORMAT[key][1]),
                     ('num', esc(WIDEST.get(key, '-'))),
                     wcell('row', any(k in lists for k in ('corner', 'row', 'mid'))), wcell('weather', 'weather' in lists),
                     wcell('steps', 'steps' in lists), ', '.join(lists)))
    w(table(['Key', 'Option', 'Type', 'Format', 'Data', 'Widest', 'R2, R3, R6', 'R1', 'R8', 'Lists'], rows))
    w('</section>')

    w('<section><h2>Files</h2><ul>')
    for t in [
        '<code>face/watchface/index.js</code>: the face code: edit groups, widgets, sensors, option lists.',
        '<code>face/watchface/layout.js</code>: every position, size, default, edit box and the DEMO switch. The builder and the preview read it too.',
        '<code>face/watchface/gen.js</code>: generated by the builder (tick and arc positions, ink boxes of the date images). Do not edit.',
        '<code>tools/build_assets.py</code>: makes face/assets/common.r: the digits and labels from the Oxanium font, the weather icons from an MDI subset font, the rest drawn in code; <code>tools/icons.py</code> draws the data icons; <code>tools/face_draw.py</code> holds the drawing rules of ticks, arcs, panels and glyphs.',
        '<code>tools/render_preview.py</code>: draws the face offline with the rules of index.js. All images on this page come from it.',
    ]:
        w('<li>%s</li>' % t)
    w('</ul></section>')
    w('</div>')

    # ---------------- tab 3: icon set ----------------
    w('<div class="panel" id="panel-icon-set" role="tabpanel" aria-labelledby="tab-icon-set" hidden><section>')
    w('<h1>Icon set</h1><p>Every icon of the face, from the built images in <code>face/assets/common.r</code>. Shown at 2x on black, the size on the watch in each label. Pick an accent color to see the icons in it.</p>')
    w('<div class="swatches" role="group" aria-label="Accent color">%s</div>' % ''.join(
        '<button type="button" data-color="%s" aria-pressed="%s"><i style="background:%s"></i>%s</button>' % (c, 'true' if i == 0 else 'false', HEX[c], c)
        for i, c in enumerate(COLORS)))
    w('<h2>Status glyphs (16, 17)</h2><p>Alarm: the face draws the dim glyph, and IMG_STATUS CLOCK draws the accent glyph over it when an alarm is set. Phone: the face draws the accent glyph, and IMG_STATUS DISCONNECT draws the red glyph over it when the phone is disconnected.</p><div class="igrid">')
    w(icell('tiles/alarm_{c}.png', 'Alarm set', 'tiles/alarm_<color>.png'))
    w(icell('tiles/alarm_off.png', 'No alarm', 'tiles/alarm_off.png', colored=False))
    w(icell('tiles/bt_{c}.png', 'Phone connected', 'tiles/bt_<color>.png'))
    w(icell('tiles/bt_off.png', 'Phone disconnected', 'tiles/bt_off.png', colored=False))
    w('</div>')
    w('<h2>Data icons</h2><p>In front of the field values, beside the sleep and stress values and the weekly PAI. Drawn by <code>tools/icons.py</code>.</p><div class="igrid">')
    use = {}
    for f in CODE['FIELDS']:
        if f['icon'] != 'weather':
            use.setdefault(f['icon'], []).append(f['title'])
    use.setdefault('sunrise', []).append('Sunrise/Sunset')
    use.setdefault('sleep', []).append('Sleep value (24)')
    use.setdefault('stress', []).append('Stress value (26)')
    use.setdefault('pai', []).append('Right bar (19)')
    for key in L['ICON_SIZE']:
        names = use.get(key, [])
        w(icell('dicons/%s_{c}.png' % key, names[0] if names else key, 'dicons/%s' % key, note=', '.join(names[1:])))
    w('</div>')
    w('<h2>Fixed images</h2><div class="igrid">')
    w(icell('icons/battery.png', 'Left bar (18)', 'icons/battery.png', colored=False))
    w(icell('bezel/{c}_0.png', 'Five-second dash (1)', 'bezel/<color>_0.png (12 of them)'))
    w(icell('weeknum/48.png', 'Week number (13)', 'weeknum/48.png', colored=False))
    w('</div>')
    w('<h2>Weather conditions</h2><p>The weather option shows one of these 29 images by the current weather (shown at 1x).</p><div class="igrid small">')
    for i in range(29):
        w(icell('weather/{c}/%d.png' % i, str(i), 'weather/%d' % i, scale=1))
    w('</div>')
    w('<h2>Moon phases (15)</h2><p>0 = new moon, 15 = full moon.</p><div class="igrid small">')
    for i in range(30):
        w(icell('moon_phase/%d.png' % i, str(i), 'moon_phase/%d' % i, scale=1, colored=False))
    w('</div></section></div>')

    if compare:
        compare_panel(w, compare, face, note)

    w('</div><script>%s</script>' % JS)
    return '\n'.join(out), bad


if __name__ == '__main__':
    # doc_page.py OUT.html [--compare REF [--note HTML]]: REF adds the "Before / after" tab
    # against that commit; --note says on that tab what the change is.
    args = sys.argv[1:]
    ref = note = None
    for flag in ('--compare', '--note'):
        if flag in args:
            i = args.index(flag)
            if flag == '--compare':
                ref = args[i + 1]
            else:
                note = args[i + 1]
            del args[i:i + 2]
    dst = args[0]
    text, bad = page(ref, note)
    banned = re.findall('[–—‘’“”…→ ]', text)
    if banned:
        sys.exit('banned glyphs in the page: %r' % sorted(set(banned)))
    with open(dst, 'w', encoding='utf-8') as fh:
        fh.write(text)
    print('wrote %s (%d bytes)%s' % (dst, len(text), '' if not bad else ', overlapping edit boxes: %s' % bad))
