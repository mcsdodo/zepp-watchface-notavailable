"""Render a still image of the watch face (design A2) from the built assets,
watchface/layout.js and watchface/gen.js.

Used by build_assets.py for cover.png and icon.png (the face picker and the
edit-mode screen show the cover). Also the check without the simulator:

    python3 -I tools/render_preview.py face/assets/common.r face OUT.png [color] [size] [pct|icons]

The render shows the demo values (DEMO_VALUES in layout.js) at 10:09:37,
Thursday 26 November (week 48). It mirrors the drawing rules of
watchface/index.js; keep them in sync.
"""
import json
import math
import os
import re
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def read_layout(path):
    """Every `export const NAME = value;` of layout.js (or gen.js) as Python data."""
    src = open(path, encoding='utf-8').read()

    def parse(t):
        t = re.sub(r'//.*', '', t)
        t = re.sub(r'([{,\s])(\w+):', r'\1"\2":', t)
        t = t.replace("'", '"')
        t = re.sub(r',(\s*[}\]])', r'\1', t)
        t = re.sub(r'0x([0-9a-fA-F]+)', lambda mm: str(int(mm.group(1), 16)), t)
        return json.loads(t)

    out = {}
    for m in re.finditer(r'^export const (\w+) = ', src, re.M):
        name, rest = m.group(1), src[m.end():]
        if rest[0] in '{[':
            close = '}' if rest[0] == '{' else ']'
            one = re.match(r'([{\[][^\n]*[}\]]);', rest)
            mm = one or re.search(r'\n\%s;' % close, rest)
            t = one.group(1) if one else rest[:mm.start() + 2]
        else:
            t = rest[:rest.index(';')]
        try:
            out[name] = parse(t)
        except ValueError:
            pass
    return out


def jround(x):
    """Math.round of JavaScript (half up), as in the face code."""
    return int(math.floor(x + 0.5))


FONT_H = {'v24': 26, 'v24p': 26, 'v24c': 26, 'v24t': 26, 't22': 24, 't26': 28, 'st26': 28}
# Field options: (icon, font, unit), as FIELDS in watchface/index.js.
OPTS = {
    'hum': ('hum', 'v24p', True), 'sun': ('sunset', 'v24c', False), 'alarm': ('alarm', 'v24c', False),
    'km': ('km', 'v24', False), 'kcal': ('kcal', 'v24', False), 'bpm': ('bpm', 'v24', False),
    'pai': ('pai', 'v24', False), 'week': ('week', 'v24', False), 'stairs': ('stairs', 'v24', False),
    'uv': ('uv', 'v24', False), 'min': ('min', 't22', True), 'max': ('max', 't22', True),
    'alt': ('altitude', 'v24', False), 'press': ('pressure', 'v24', False), 'steps': ('steps', 'v24', False),
    'weather': ('weather', 't26', True),
}


def render(assets, face_dir, color='orange', size='M', fields_override=None, sleep=True, stress=True,
           weeknum=True, moon=True, values=None, alarm=True, phone=True, aod=False, pointer='white'):
    """fields_override: {slot id: field key}, to show another option in a slot.
    weeknum, moon: S3, S4. values: replaces entries of DEMO_VALUES (for example
    {'steps': '12345'}; '' = no value). alarm, phone: the status glyph states.
    aod: the always-on screen (only the widgets that index.js creates with ONAL_AOD).
    pointer: the color of the seconds pointer, 'white' (the face) or an accent color name;
    None: no pointer.
    Returns the 480 px screen. Design coordinates (466 space) are at OFFSET on it."""
    import face_draw as FD
    L = read_layout(os.path.join(face_dir, 'watchface', 'layout.js'))
    G = read_layout(os.path.join(face_dir, 'watchface', 'gen.js'))
    DV, D, DG, INK = dict(L['DEMO_VALUES'], **(values or {})), L['DATE'], G['DATE_GEN'], G['INK']
    A = assets.rstrip('/') + '/'
    canvas = Image.open(A + ('bg/aod.png' if aod else 'bg/main.png')).convert('RGBA')
    O = L['OFFSET']
    c = color

    def I(p):
        return Image.open(A + p).convert('RGBA')

    def put(p, x, y):
        im = I(p) if isinstance(p, str) else p
        canvas.alpha_composite(im, (int(x) + O, int(y) + O))

    def text(fdir, s, unit=False):
        if not s:
            return None
        names = ['%s/%s.png' % (fdir, ch) if ch.isdigit() else '%s/%s.png' % (fdir, 'neg' if ch == '-' else 'dot')
                 for ch in s] + (['%s/unit.png' % fdir] if unit else [])
        ims = [I(n) for n in names]
        out = Image.new('RGBA', (sum(i.width for i in ims), max(i.height for i in ims)))
        x = 0
        for i in ims:
            out.paste(i, (x, 0), i)
            x += i.width
        return out

    if aod:
        return render_aod(canvas, put, text, L, G, c, size, weeknum)

    # Five-second bezel dashes in the accent color (the grey ones are in bg/main.png).
    for k, xy in enumerate(G['BEZEL_POS']):
        put('bezel/%s_%d.png' % (c, k), *xy)

    # Tick bars and side arcs.
    now, sec = 10 * 60 + 9, 37
    fr = {'day': (now - DV['sunrise']) / (DV['sunset'] - DV['sunrise']) if DV['sunrise'] <= now < DV['sunset'] else 0}
    for name, pos in G['TICKS'].items():
        n = len(pos)
        lit = jround(n * max(0, min(1, fr[name])))
        for i in range(lit):
            put('ticks/%s/%s_%d%s.png' % (name, c, i, 'e' if i == lit - 1 else ''), *pos[i])
    steps = L['ARCS']['steps']
    for name, val in (('bat', DV['battery']), ('pai', DV['paiWeek'] or 0)):
        k = jround(min(100, val) * steps / 100)
        if k > 0:
            put('arcs/%s_%s_%d.png' % (name, c, k), *G['ARC_POS'][name])

    # Time.
    s = L['TIME_SIZES'][size]
    dw, dh = jround(54 * s['scale']), jround(90 * s['scale'])
    sp = jround(-2 * s['scale'])
    top = L['TIME_CY'] - jround(dh / 2)
    hd = 'fonts/time_%s_h' % size
    md = 'fonts/time_%s_m_%s' % (size, c)
    hx = s['hourRight'] - (2 * dw + sp)
    put(hd + '/1.png', hx, top)
    put(hd + '/0.png', hx + dw + sp, top)
    put(md + '/0.png', s['minuteLeft'], top)
    put(md + '/9.png', s['minuteLeft'] + dw + sp, top)

    # Date: Thursday 26 November, week 48, moon phase 17.
    for k, v in date_positions(L, G, 3, 10, 48, weeknum, moon).items():
        src = {'day': None, 'month': 'lang/month_en/10.png', 'weeknum': 'weeknum/48.png',
               'week': 'lang/week_en/3.png', 'moon': 'moon_phase/17.png'}[k]
        if k == 'day':
            put(text('fonts/day_%s' % c, '26'), *v)
        else:
            put(src, *v)

    # Status tiles: alarm on, phone connected.
    T = L['TILE']
    ty = jround(DG['tileY'] - T['size'] / 2)
    put('tiles/alarm_%s.png' % c if alarm else 'tiles/alarm_off.png', jround(233 - T['dx'] - T['size'] / 2), ty)
    put('tiles/bt_%s.png' % c, jround(233 + T['dx'] - T['size'] / 2), ty)
    if not phone:
        put('tiles/bt_off.png', jround(233 + T['dx'] - T['size'] / 2), ty)

    # Side arc icons (no values).
    S = L['SIDE']

    def centered(im, cx, cy):
        put(im, jround(cx - im.width / 2), jround(cy - im.height / 2))
    bat, pai = I('icons/battery.png'), I('dicons/pai_%s.png' % c)
    centered(bat, S['batIcon']['cx'], S['batIcon']['cy'])
    centered(pai, S['paiIcon']['cx'], S['paiIcon']['cy'])

    # Sleep and stress rings: track, lit part (5 % steps), value in the ring, icon outside.
    R = L['RING']
    for name, P in (('sleep', L['SLEEP']), ('stress', L['STRESS'])):
        if not {'sleep': sleep, 'stress': stress}[name]:
            continue  # S7, S8 "None"
        val = max(0, round(DV[name] or 0))  # always the number, 0 too (buildSleepStress)
        rx, ry = P['cx'] - R['size'] // 2, P['cy'] - R['size'] // 2
        put('rings/track.png', rx, ry)
        k = jround(min(100, val) * R['steps'] / 100)
        if k > 0:
            put('rings/%s_%d.png' % (c, k), rx, ry)
        v = text('fonts/v24', str(val))
        put(v, jround(P['cx'] - v.width / 2), P['cy'] - 12)  # v24 ink rows 2-22: ink center on cy
        ic = I('dicons/%s_%s.png' % (name, c))
        put(ic, jround(P['iconCx'] - ic.width / 2), jround(P['cy'] - ic.height / 2))

    # Data fields.
    for sl in L['SLOTS']:
        key = (fields_override or {}).get(sl['id'], sl['def'])
        if key == 'none':
            continue
        if key == 'temphum':
            ic = I('dicons/temphum_%s.png' % c)
            tv = text('fonts/v24t', DV['weather'], True)
            hv = text('fonts/v24p', DV['hum'], True)
            vy = sl['cy'] - 13
            left = jround(sl['cx'] - (ic.width + 4 + tv.width + 4 + hv.width) / 2)
            put(ic, left, vy + (26 - ic.height) // 2)
            put(tv, left + ic.width + 4, vy)
            put(hv, left + ic.width + 4 + tv.width + 4, vy)
            continue
        icon, font, unit = OPTS[key]
        kf = L['KIND_FONT'].get(sl['kind'])
        font = kf or font
        fdir = 'fonts/st26_%s' % c if font == 'st26' else 'fonts/' + font
        ic = I('weather/%s/%d.png' % (c, DV['weatherIcon'])) if icon == 'weather' else I('dicons/%s_%s.png' % (icon, c))
        v = text(fdir, DV[key], unit)
        group(put, ic, v, 6 if icon == 'weather' else L['ICON_GAP'], sl['cx'], sl['cy'], FONT_H[font])

    # Seconds pointer, white, at 37 s.
    if pointer is None:
        return canvas
    p = I('icons/sec_white.png')
    if pointer != 'white':
        p = FD.tint(p, FD.rgb_of(L['ACCENT_HEX'][pointer]))
    sc = canvas.width // 2
    holder = Image.new('RGBA', canvas.size)
    holder.paste(p, (sc - p.width // 2, sc - p.height), p)
    canvas.alpha_composite(holder.rotate(-sec * 6, center=(sc, sc), resample=Image.BICUBIC))
    return canvas


def render_aod(canvas, put, text, L, G, c, size, weeknum):
    """The AOD screen: bg/aod.png, the time and the two date lines (buildTime, buildDate).
    No moon phase on AOD, whatever S4 is."""
    s = L['TIME_SIZES'][size]
    dw, dh = jround(54 * s['scale']), jround(90 * s['scale'])
    sp = jround(-2 * s['scale'])
    top = L['TIME_CY'] - jround(dh / 2)
    hd = 'fonts/aod_%s_h' % size
    md = 'fonts/aod_%s_m_%s' % (size, c)
    hx = s['hourRight'] - (2 * dw + sp)
    put(hd + '/1.png', hx, top)
    put(hd + '/0.png', hx + dw + sp, top)
    put(md + '/0.png', s['minuteLeft'], top)
    put(md + '/9.png', s['minuteLeft'] + dw + sp, top)
    for k, v in date_positions(L, G, 3, 10, 48, weeknum, False, aod=True).items():
        if k == 'day':
            put(text('fonts/aod_day_%s' % c, '26'), *v)
        else:
            put({'month': 'lang/month_aod_en/10.png', 'weeknum': 'weeknum/48.png',
                 'week': 'lang/week_aod_en/3.png'}[k], *v)
    return canvas


def group(put, ic, v, gap, cx, cy, fh):
    """Icon + value, the group centered on (cx, cy); no value: the icon alone, centered.
    The value is centered on a fixed point, the icon moves with the value width.
    Same rule as groupGeo() in watchface/index.js."""
    h = max(ic.height, fh)
    gy = jround(cy - h / 2)
    if v is None:
        put(ic, jround(cx - ic.width / 2), gy + (h - ic.height) // 2)
        return
    vcx = cx + jround((ic.width + gap) / 2)
    vx = vcx - jround(v.width / 2)
    put(ic, vx - gap - ic.width, gy + (h - ic.height) // 2)
    put(v, vx, gy + (h - fh) // 2)


def date_positions(L, G, wd, mo, wn, show_weeknum, show_moon, aod=False):
    """Top-left image positions of the date parts. wd: weekday 0-6 (MON-SUN), mo: month 0-11.
    Same rule as layoutDate() in watchface/index.js."""
    D, DG, INK = L['DATE'], G['DATE_GEN'], G['INK']
    pos = {}
    m = INK['monthAod' if aod else 'month'][mo]
    w1 = 2 * DG['dayW'] + D['dayMonthGap'] + m[2]
    x = jround(233 - w1 / 2)
    bottom = D['y1'] + DG['h1']
    pos['day'] = (x, bottom - DG['dayH'])
    pos['month'] = (x + 2 * DG['dayW'] + D['dayMonthGap'] - m[0], bottom - (m[1] + m[3]))
    parts = ([('weeknum', INK['weeknum'][wn - 1])] if show_weeknum else []) \
        + [('week', INK['weekAod' if aod else 'week'][wd])] + ([('moon', INK['moon'])] if show_moon else [])
    w2 = sum(b[2] for _, b in parts) + D['partGap'] * (len(parts) - 1)
    x = jround(233 - w2 / 2)
    for k, b in parts:
        pos[k] = (x - b[0], DG['y2'] + (DG['h2'] - b[3]) // 2 - b[1])
        x += b[2] + D['partGap']
    return pos


def cover(assets, face_dir, color='orange'):
    """480 x 480 face image, round."""
    out = render(assets, face_dir, color)
    mask = Image.new('L', (480, 480), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, 479, 479], fill=255)
    round_out = Image.new('RGBA', (480, 480), (0, 0, 0, 0))
    round_out.paste(out, (0, 0), mask)
    return round_out


REF_SCRIPT = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import render_preview as RP
for name, kw in json.loads(sys.argv[3]).items():
    RP.render(sys.argv[2] + '/assets/common.r', sys.argv[2], **kw).save(sys.argv[4] + '/' + name + '.png')
"""


def repo_top():
    """The top folder of the git repository that holds tools/, or None outside git.
    Called only when a REF is used: the build must work in a folder that is not a git
    repository (build_assets.py imports this file)."""
    import subprocess
    r = subprocess.run(['git', '-C', os.path.dirname(os.path.abspath(__file__)), 'rev-parse', '--show-toplevel'],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def ref_tree(ref):
    """The git tree of the face folder at commit ref: REF:watchface after the move on
    2026-12-02, the repository root before it. It holds face/ and tools/."""
    import subprocess
    moved = subprocess.run(['git', '-C', repo_top(), 'cat-file', '-e', ref + ':watchface/tools'],
                           capture_output=True).returncode == 0
    return ref + ':watchface' if moved else ref


def ref_path(ref, path):
    """The git object name of path (for example 'face') at commit ref, before or after the move."""
    tree = ref_tree(ref)
    return tree + '/' + path if ':' in tree else tree + ':' + path


def ref_renders(ref, variants):
    """Renders of the face at git commit ref, made by that commit's own tools in another
    process, so this file's tools do not change them. Returns ({name: image}, layout)."""
    import shutil
    import subprocess
    import tempfile
    tmp = tempfile.mkdtemp(prefix='doc-compare-')
    try:
        arch = subprocess.Popen(['git', '-C', repo_top(), 'archive', ref_tree(ref), 'face', 'tools'], stdout=subprocess.PIPE)
        subprocess.run(['tar', '-x', '-C', tmp], stdin=arch.stdout, check=True)
        if arch.wait():
            sys.exit('git archive %s failed' % ref)
        subprocess.run([sys.executable, '-I', '-c', REF_SCRIPT, os.path.join(tmp, 'tools'), os.path.join(tmp, 'face'),
                        json.dumps(variants), tmp], check=True)
        out = {}
        for name in variants:
            im = Image.open(os.path.join(tmp, name + '.png')).convert('RGBA')
            if im.width == 466:  # renders before the 480 px screen render: put them on it
                full = Image.new('RGBA', (480, 480), (0, 0, 0, 255))
                full.alpha_composite(im, (7, 7))
                im = full
            out[name] = im
        return out, read_layout(os.path.join(tmp, 'face', 'watchface', 'layout.js'))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    a, face, dst = sys.argv[1:4]
    col = sys.argv[4] if len(sys.argv) > 4 else 'orange'
    siz = sys.argv[5] if len(sys.argv) > 5 else 'M'
    render(a, face, col, siz).save(dst)
    print('wrote', dst)
