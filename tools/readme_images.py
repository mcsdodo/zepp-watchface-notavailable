"""Make the images of README.md in docs/images/ from the built assets.

    python3 -I tools/readme_images.py [docs/images]

Run it from the repository root after tools/build_assets.py. Each image is a
render of tools/render_preview.py (480 x 480, round), with the demo values.
"""
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_preview as RP  # noqa: E402

ASSETS = 'face/assets/common.r'
FACE = 'face'

# File name: the arguments of render_preview.render().
IMAGES = {
    'cover.png': dict(color='orange', size='M'),
    'ice-small-time.png': dict(color='ice', size='S'),
    'red-temp-humidity.png': dict(color='red', size='M', fields_override={'r5b': 'temphum'}),
    'olive-options-off.png': dict(color='olive', size='M', weeknum=False, moon=False, sleep=False, stress=False),
    'nardo-aod.png': dict(color='nardo', size='M', aod=True),
}


def round_image(im):
    mask = Image.new('L', im.size, 0)
    ImageDraw.Draw(mask).ellipse([0, 0, im.width - 1, im.height - 1], fill=255)
    out = Image.new('RGBA', im.size, (0, 0, 0, 0))
    out.paste(im, (0, 0), mask)
    return out


def main(out):
    os.makedirs(out, exist_ok=True)
    for name, kw in IMAGES.items():
        round_image(RP.render(ASSETS, FACE, **kw)).save(os.path.join(out, name))
        print('wrote', os.path.join(out, name))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join('docs', 'images'))
