"""Make the MDI glyph font of the face: only the glyphs that the builder draws.

    python3 -I tools/make_mdi_subset.py MDI_DIR APACHE_TXT

APACHE_TXT is the text of the Apache License 2.0
(https://www.apache.org/licenses/LICENSE-2.0.txt). MDI_DIR holds the two MDI npm
packages, unpacked (outside the repository):

    mkdir -p MDI_DIR && cd MDI_DIR
    npm pack @mdi/font@7.4.47 @mdi/svg@7.4.47
    mkdir font svg
    tar xzf mdi-font-7.4.47.tgz -C font && tar xzf mdi-svg-7.4.47.tgz -C svg

The script writes:
  - tools/fonts/mdi/mdi-face-subset.ttf  the subset of materialdesignicons-webfont.ttf
  - tools/fonts/mdi/glyphs.json          the MDI name of each glyph and its code point
  - tools/fonts/mdi/LICENSE.txt          the license of the MDI package and the Apache-2.0 text

tools/build_assets.py reads only these files, so the build needs no network and no MDI
package. The outlines and the metrics stay as in the MDI font. A glyph with the MDI tag
"Brand / Logo" stops the script: brand glyphs are not under the MDI license.

Needs fontTools. Do not edit the output files by hand: run this script again.
"""
import json
import os
import sys

from fontTools import subset
from fontTools.ttLib import TTFont

VERSION = '7.4.47'
# The glyphs of the face: the weather icons (WEATHER_MDI in build_assets.py) and the
# Bluetooth rune of the status glyph (face_draw.bt_glyph).
NAMES = [
    'weather-cloudy', 'weather-partly-rainy', 'weather-partly-snowy', 'weather-sunny', 'cloud',
    'weather-rainy', 'weather-snowy', 'weather-snowy-heavy', 'weather-pouring', 'weather-dust',
    'weather-snowy-rainy', 'weather-fog', 'weather-hazy', 'weather-lightning', 'weather-hail',
    'weather-lightning-rainy', 'minus', 'weather-night-partly-cloudy', 'weather-night',
    'bluetooth',
]

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'fonts', 'mdi')


def main(mdi_dir, apache_txt):
    ttf = os.path.join(mdi_dir, 'font', 'package', 'fonts', 'materialdesignicons-webfont.ttf')
    meta_path = os.path.join(mdi_dir, 'svg', 'package', 'meta.json')
    for pkg in ('font', 'svg'):
        with open(os.path.join(mdi_dir, pkg, 'package', 'package.json'), encoding='utf-8') as f:
            v = json.load(f)['version']
        if v != VERSION:
            sys.exit('@mdi/%s is %s, not %s' % (pkg, v, VERSION))
    with open(meta_path, encoding='utf-8') as f:
        meta = {i['name']: i for i in json.load(f)}
    glyphs = {}
    for name in NAMES:
        if 'Brand / Logo' in meta[name].get('tags', []):
            sys.exit('%s is a brand glyph: not under the MDI license' % name)
        glyphs[name] = int(meta[name]['codepoint'], 16)

    font = TTFont(ttf)
    opts = subset.Options()
    opts.layout_features = []
    opts.name_IDs = ['*']
    opts.notdef_outline = True
    sub = subset.Subsetter(opts)
    sub.populate(unicodes=sorted(glyphs.values()))
    sub.subset(font)
    os.makedirs(OUT, exist_ok=True)
    # recalcTimestamp False: the same input gives the same bytes. recalcBBoxes False: keep
    # the glyph boxes of the MDI font (xMin 0), so Pillow places the glyphs as in that font.
    font.recalcTimestamp = False
    font.recalcBBoxes = False
    font.save(os.path.join(OUT, 'mdi-face-subset.ttf'))
    with open(os.path.join(OUT, 'glyphs.json'), 'w', encoding='utf-8') as f:
        json.dump({n: '%X' % c for n, c in sorted(glyphs.items())}, f, indent=1)
        f.write('\n')

    with open(os.path.join(mdi_dir, 'font', 'package', 'LICENSE'), encoding='utf-8') as f:
        lic = f.read().strip()
    with open(apache_txt, encoding='utf-8') as f:
        apache = f.read().strip()
    with open(os.path.join(OUT, 'LICENSE.txt'), 'w', encoding='utf-8') as f:
        f.write('MDI %s (@mdi/font, @mdi/svg): the glyphs of mdi-face-subset.ttf\n\n%s\n\n'
                '--------------------------------------------------------------------------\n\n%s\n'
                % (VERSION, lic, apache))
    print('wrote %d glyphs to %s' % (len(glyphs), OUT))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
