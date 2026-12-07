"""Layout checks of the face, against the build that is on the watch.

Usage (from the repository root):
    python3 -I tools/layout_check.py [--ref REF]

REF: a git commit. Default: the first word of $FACE_DEV/installed.rev, which the deploy
script writes after each bridge install. FACE_DEV is the folder of the dev files
(default ~/.cache/zepp-watchface). Without a REF, or if REF is not a commit of this
repository, only this build.

Reports (466 px design space; renders with the demo values, orange):
  1. Edit boxes that overlap.                                         FAIL
  2. Time ink for every hour and minute (S and M) against the battery
     and weekly PAI texts at their widest (100 %, 999).                FAIL below 4 px
  3. Sun glyphs to the nearest field ink (fields 8 and 10).            note
  4. Ink runs and the gaps between them in three vertical strips,
     this build and REF.                                               info
  5. Parts that moved, with the distance from the center.             info
  6. Sleep and stress rings: "100" in the ring, the ring and its icon
     to the five-second dashes, the ring to the R8 panel sides.        FAIL below 4 px
  7. Tap zones (TAP_ZONES): each one fully on the round screen, no
     overlap between two zones, its image tiles/<id>_tap.png at its
     size, unique ids. Zones not checked on the watch yet.             FAIL / note
Exit code 1 if a FAIL line is printed.
"""
import math
import os
import subprocess
import sys

from typing import Any

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render_preview as RP  # noqa: E402

REPO = os.path.dirname(HERE)
FACE = os.path.join(REPO, 'face')
ASSETS = os.path.join(FACE, 'assets', 'common.r')
# The same rule as tools/deploy.py: not set or empty means the default, and ~ is expanded.
INSTALLED = os.path.join(os.path.expanduser(os.environ.get('FACE_DEV') or '~/.cache/zepp-watchface'), 'installed.rev')
L = RP.read_layout(os.path.join(FACE, 'watchface', 'layout.js'))
C, O = L['CENTER'], L['OFFSET']
WIDE: Any = dict(values=dict(battery=100, paiWeek=999))
STRIPS = (('left', 120, 175), ('center', 205, 261), ('right', 291, 346))
fails = []


def say(tag, msg):
    print('[%s] %s' % (tag, msg))
    if tag == 'FAIL':
        fails.append(msg)


def arr(im):
    return np.asarray(im.convert('RGB')).astype(int)


# ---- 1. edit boxes ----

def edit_boxes(lay):
    boxes = []
    for sl in lay['SLOTS']:
        b = lay['KIND_BOX'][sl['kind']]
        boxes.append((sl['id'], (sl['cx'] - b['w'] / 2, sl['cy'] - b['h'] / 2 + b['dy'], b['w'], b['h'])))
    for k, v in lay.items():
        if k.startswith('EDIT_') and k.endswith('_BOX'):
            boxes.append((k[5:-4].lower(), (v['x'], v['y'], v['w'], v['h'])))
    return boxes


def check_boxes():
    boxes = edit_boxes(L)
    bad = [(na, nb) for i, (na, a) in enumerate(boxes) for nb, b in boxes[i + 1:]
           if a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]]
    if bad:
        say('FAIL', 'edit boxes overlap: %s' % bad)
    else:
        say('ok', '%d edit boxes, no overlap' % len(boxes))


# ---- 2. time against the side texts ----

def ink_box(path):
    a = np.asarray(Image.open(path).convert('RGBA'))[..., 3]
    ys, xs = np.where(a > 60)
    return xs.min(), xs.max(), ys.min(), ys.max()


def time_extent(size):
    s = L['TIME_SIZES'][size]
    hd = os.path.join(ASSETS, 'fonts/time_%s_h' % size)
    md = os.path.join(ASSETS, 'fonts/time_%s_m_orange' % size)
    dw, dh = RP.jround(54 * s['scale']), RP.jround(90 * s['scale'])
    sp = RP.jround(-2 * s['scale'])
    top = L['TIME_CY'] - RP.jround(dh / 2)
    hx = s['hourRight'] - (2 * dw + sp)
    h = {d: ink_box(os.path.join(hd, '%d.png' % d)) for d in range(10)}
    m = {d: ink_box(os.path.join(md, '%d.png' % d)) for d in range(10)}
    left = hx + min(h[d][0] for d in (0, 1, 2))             # hour tens: 0-2
    right = s['minuteLeft'] + dw + sp + max(m[d][1] for d in range(10))
    y0 = top + min(h[d][2] for d in range(10))
    y1 = top + max(h[d][3] for d in range(10))
    return left, right, y0, y1


def region_ink(a, x0, y0, x1, y1, th=70):
    sub = a[y0 + O:y1 + O, x0 + O:x1 + O].max(axis=2) > th
    ys, xs = np.where(sub)
    if not len(xs):
        return None
    return xs.min() + x0, xs.max() + x0, ys.min() + y0, ys.max() + y0


def check_time():
    """Gap from the time ink (all hours) to the battery and PAI icons (no bar values)."""
    S = L['SIDE']
    for size in L['TIME_SIZES']:
        a = arr(RP.render(ASSETS, FACE, size=size, pointer=None, **WIDE))
        tl, tr, ty0, ty1 = time_extent(size)
        bi, gi = S['batIcon'], S['paiIcon']
        # Search only the icon's own box: a wider area takes in the time digits or the arc.
        bat = region_ink(a, bi['cx'] - 12, bi['cy'] - 10, bi['cx'] + 12, bi['cy'] + 10)
        pai = region_ink(a, gi['cx'] - 12, gi['cy'] - 10, gi['cx'] + 12, gi['cy'] + 10)
        for name, box, gap in (('battery icon', bat, tl - bat[1] - 1 if bat else None),
                               ('PAI icon', pai, pai[0] - tr - 1 if pai else None)):
            if box is None:
                say('note', 'time %s: no ink found for the %s' % (size, name))
                continue
            vertical = box[2] <= ty1 and ty0 <= box[3]
            msg = 'time %s (ink x %d-%d, y %d-%d, all hours) to %s: %d px%s' % (
                size, tl, tr, ty0, ty1, name, gap, '' if vertical else ' (no common rows)')
            say('FAIL' if vertical and gap < 4 else 'ok', msg)


# ---- 3. sun glyphs ----

def check_caps():
    a = arr(RP.render(ASSETS, FACE, pointer=None))
    R = L['BAR_RING']
    r = (R['r0'] + R['r1']) / 2
    for ang, sid in ((-L['CAP_ANG'], 'r2a'), (L['CAP_ANG'], 'r2c')):
        cx, cy = C + r * math.sin(math.radians(ang)), C - r * math.cos(math.radians(ang))
        sl = next(s for s in L['SLOTS'] if s['id'] == sid)

        def pts(x0, y0, x1, y1):
            sub = a[y0 + O:y1 + O, x0 + O:x1 + O].max(axis=2) > 90
            ys, xs = np.where(sub)
            return set(zip((xs + x0).tolist(), (ys + y0).tolist()))
        cap = pts(int(cx - 13), int(cy - 12), int(cx + 13), int(cy + 12))
        fld = pts(sl['cx'] - 50, sl['cy'] - 16, sl['cx'] + 50, sl['cy'] + 16) - cap
        if cap and fld:
            d = min(math.hypot(p[0] - q[0], p[1] - q[1]) for p in cap for q in fld)
            say('note' if d < 6 else 'ok', 'sun glyph at %d deg to field %s ink: %.1f px' % (ang, sid, d))


# ---- 4. strips ----

def runs(a, x0, x1, y0=40, y1=430, th=70):
    m = a[y0 + O:y1 + O, x0 + O:x1 + O].max(axis=(1, 2)) > th
    out, start = [], None
    for i, v in enumerate(m):
        if v and start is None:
            start = i
        if not v and start is not None:
            out.append((start + y0, i - 1 + y0))
            start = None
    if start is not None:
        out.append((start + y0, y1))
    return out


def strips(name, im):
    a = arr(im)
    print('  %s' % name)
    for sname, x0, x1 in STRIPS:
        r = runs(a, x0, x1)
        print('    %-6s x %d-%d  runs %s' % (sname, x0, x1, ' '.join('%d-%d' % t for t in r)))
        print('    %-6s           gaps %s' % ('', [r[i + 1][0] - r[i][1] - 1 for i in range(len(r) - 1)]))


# ---- 6. sleep and stress rings ----

def seg_dist(p, a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    t = max(0.0, min(1.0, ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)))
    return math.hypot(p[0] - ax - t * (bx - ax), p[1] - ay - t * (by - ay))


def check_rings():
    R, P, B = L['RING'], L['PANEL'], L['BEZEL']
    dash = B['r1'] - B['len5']
    inner, outer = R['r'] - R['w'] / 2, R['r'] + R['w'] / 2
    ink = math.hypot(40 / 2, 20 / 2)  # "100" in v24: ink 40 x 20, centered
    say('ok' if inner - ink >= 0 else 'FAIL', '"100" ink corners to the ring inside: %.1f px' % (inner - ink))
    for sx, dx in ((P['bx0'], -36), (P['bx1'], 36)):
        t = 0.0
        while math.hypot(sx + dx * t - C, P['bot'] + 51 * t - C) < P['brEnd']:
            t += 0.002
        side = ((sx, P['bot']), (sx + dx * t, P['bot'] + 51 * t))
        for name in ('SLEEP', 'STRESS'):
            q = L[name]
            if (q['cx'] < C) != (dx < 0):
                continue
            g = seg_dist((q['cx'], q['cy']), *side) - outer
            say('ok' if g >= 4 else 'FAIL', '%s ring to the R8 panel side: %.1f px' % (name.lower(), g))
    for name in ('SLEEP', 'STRESS'):
        q = L[name]
        g = dash - (math.hypot(q['cx'] - C, q['cy'] - C) + outer)
        say('ok' if g >= 4 else 'FAIL', '%s ring to the five-second dashes (r %g): %.1f px' % (name.lower(), dash, g))
        iw, ih = L['ICON_SIZE'][name.lower()]
        far = max(math.hypot(q['iconCx'] + sx * iw / 2 - C, q['cy'] + sy * ih / 2 - C) for sx in (-1, 1) for sy in (-1, 1))
        say('ok' if dash - far >= 4 else 'FAIL', '%s icon to the five-second dashes: %.1f px' % (name.lower(), dash - far))


# ---- 5. moved parts ----

# ---- 7. tap zones ----

def check_taps():
    zones = L.get('TAP_ZONES', [])
    R = 240  # radius of the round screen, the same in the design space
    ids = [z['id'] for z in zones]
    if len(set(ids)) != len(ids):
        say('FAIL', 'tap zone ids are not unique: %s' % ids)
    for z in zones:
        corners = [(z['x'], z['y']), (z['x'] + z['w'], z['y']), (z['x'], z['y'] + z['h']), (z['x'] + z['w'], z['y'] + z['h'])]
        far = max(math.hypot(x - C, y - C) for x, y in corners)
        say('FAIL' if far > R else 'ok', 'tap %s (%s, %d, %d, %d x %d): farthest corner r %.1f (screen edge %d)' % (
            z['id'], z['part'], z['x'], z['y'], z['w'], z['h'], far, R))
        path = os.path.join(ASSETS, 'tiles', '%s_tap.png' % z['id'])
        if not os.path.exists(path) or Image.open(path).size != (z['w'], z['h']):
            say('FAIL', 'tap %s: tiles/%s_tap.png missing or not %d x %d (run build_assets.py)' % (z['id'], z['id'], z['w'], z['h']))
        if not z.get('checked'):
            say('note', 'tap %s: not checked on the watch yet (checked: false)' % z['id'])
    for i, a in enumerate(zones):
        for b in zones[i + 1:]:
            if a['x'] < b['x'] + b['w'] and b['x'] < a['x'] + a['w'] and a['y'] < b['y'] + b['h'] and b['y'] < a['y'] + a['h']:
                say('FAIL', 'tap zones %s and %s overlap' % (a['id'], b['id']))


def points(lay):
    S = lay['SIDE']
    p = {'field %s' % s['id']: (s['cx'], s['cy']) for s in lay['SLOTS']}
    p.update({k: (v['cx'], v['cy']) for k, v in S.items()})
    p.update({'sleep': (lay['SLEEP']['cx'], lay['SLEEP']['cy']), 'stress': (lay['STRESS']['cx'], lay['STRESS']['cy']),
              'time center': (C, lay['TIME_CY']), 'date top': (C, lay['DATE']['y1']), 'alarm glyph': (C - lay['TILE']['dx'], C)})
    return p


def moved(LB):
    pb, pa = points(LB), points(L)
    rows = [(k, pb[k], pa[k]) for k in pa if k in pb and pb[k] != pa[k]]
    if not rows:
        print('  no part moved')
    for k, b, a in rows:
        rb, ra = math.hypot(b[0] - C, b[1] - C), math.hypot(a[0] - C, a[1] - C)
        print('  %-14s %-12s -> %-12s r %.1f -> %.1f (%+.1f)' % (k, '%g, %g' % b, '%g, %g' % a, rb, ra, ra - rb))


def face_tree(ref):
    """The git tree id of face/ at commit ref, or of the working tree if ref is None.
    The working tree goes through a copy of the index, so the real index stays as it is."""
    git = ['git', '-C', RP.repo_top()]
    if ref:
        return subprocess.run(git + ['rev-parse', RP.ref_path(ref, 'face')], capture_output=True, text=True).stdout.strip()
    import shutil
    import tempfile
    gitdir = subprocess.run(git + ['rev-parse', '--absolute-git-dir'], capture_output=True, text=True).stdout.strip()
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, 'index'))
        shutil.copy(os.path.join(gitdir, 'index'), env['GIT_INDEX_FILE'])
        prefix = subprocess.run(['git', '-C', FACE, 'rev-parse', '--show-prefix'],
                                capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(git + ['add', '-A', '--', prefix], env=env, check=True)
        return subprocess.run(git + ['write-tree', '--prefix=' + prefix], env=env,
                              capture_output=True, text=True).stdout.strip()


def main():
    args = sys.argv[1:]
    ref = None
    if '--ref' in args:
        ref = args[args.index('--ref') + 1]
    elif os.path.exists(INSTALLED):
        ref = open(INSTALLED).read().split()[0]
        if ref.endswith('+dirty'):
            ref = ref[:-6]
            say('note', 'the watch build had uncommitted changes on top of %s' % ref)
        say('info', 'REF = %s, the build on the watch (%s)' % (ref, INSTALLED))
    if ref:
        top = RP.repo_top()
        if top is None or subprocess.run(['git', '-C', top, 'cat-file', '-e', ref + '^{commit}'],
                                         capture_output=True).returncode:
            say('info', 'REF %s not in this repository, no compare' % ref)
            ref = None
    if ref:
        same = face_tree(None) == face_tree(ref)
        if same:
            say('info', 'face/ in the working tree is the same as %s: there is no change to review' % ref)
    print('== 1. edit boxes')
    check_boxes()
    print('== 2. time to the side icons')
    check_time()
    print('== 3. sun glyphs')
    check_caps()
    print('== 4. ink runs in vertical strips (design y)')
    strips('this build', RP.render(ASSETS, FACE, pointer=None))
    if ref:
        ims, LB = RP.ref_renders(ref, {'face': {'pointer': None}})
        strips(ref, ims['face'])
        print('== 5. parts that moved since %s' % ref)
        moved(LB)
    print('== 6. sleep and stress rings')
    check_rings()
    print('== 7. tap zones')
    check_taps()
    print('== %s' % ('FAIL: %d' % len(fails) if fails else 'all checks passed'))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
