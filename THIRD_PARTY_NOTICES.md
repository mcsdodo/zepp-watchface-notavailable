# Third-party notices

The code of this watch face is under the MIT licence ([LICENSE](./LICENSE)). The parts below come from other projects and keep their own licences.

## Oxanium (font)

- Project: Oxanium, by The Oxanium Project Authors, <https://github.com/sevmeyer/oxanium>.
- Licence: SIL Open Font License, Version 1.1. Full text with the copyright notice: [tools/fonts/oxanium/OFL.txt](./tools/fonts/oxanium/OFL.txt).
- File in this repository: [tools/fonts/oxanium/Oxanium[wght].ttf](./tools/fonts/oxanium/), the variable font, not changed.
- Use: [tools/build_assets.py](./tools/build_assets.py) renders the digits, the weekday and month labels and the week numbers of the face from this font, into the PNG images of `face/assets/common.r/`. The OFL says: "The requirement for fonts to remain under this license does not apply to any document created using the Font Software." So the images are not under the OFL. The font itself is not in the built face.

## Material Design Icons (MDI)

- Project: Material Design Icons 7.4.47 (`@mdi/font`, `@mdi/svg`), by Pictogrammers, <https://pictogrammers.com/>.
- Licence: Apache License 2.0 for the icons and the fonts. Full text: [LICENSES/Apache-2.0.txt](./LICENSES/Apache-2.0.txt). The Pictogrammers licence text of the package: [tools/fonts/mdi/LICENSE.txt](./tools/fonts/mdi/LICENSE.txt).
- Files in this repository:
  - [tools/fonts/mdi/mdi-face-subset.ttf](./tools/fonts/mdi/mdi-face-subset.ttf): a changed file. It is a subset of `materialdesignicons-webfont.ttf` with only the 20 glyphs of the face. [tools/make_mdi_subset.py](./tools/make_mdi_subset.py) makes it from the MDI packages.
  - [tools/fonts/mdi/glyphs.json](./tools/fonts/mdi/glyphs.json): the MDI name and the code point of each glyph in the subset.
- Use: `build_assets.py` renders the weather icons (`face/assets/common.r/weather/`) and the Bluetooth rune of the phone glyph (`tiles/bt_*.png`) from the subset font.
- The subset has no glyph of the MDI "Brand / Logo" category: `make_mdi_subset.py` stops if a glyph has that tag.
