// Layout of the watch face (design A2).
//
// Coordinates are in the 466 px design space (center 233). The face draws
// everything with OFFSET added, which centers the 466 px design on the
// 480 px screen of the T-Rex 3 Pro (48mm). Angles: 0 = 12 o'clock, clockwise.
// tools/build_assets.py and tools/render_preview.py read this file too
// (read_layout): keep every value a plain number, string, list or object.
// watchface/gen.js holds the values that the builder computes from the images.

// DEMO = true: every data field shows the fixed sample value below, the same
// values as the cover image. Use it in the simulator, which can only
// mock heart rate, calories and steps. Set it to false for the real watch.
// The time is always the real time.
export const DEMO = false;
export const DEMO_VALUES = {
  weatherIcon: 3, // index in weather/<color>/: 3 = sun
  weather: '12', min: '4', max: '15',
  battery: 75, steps: '6200', sleep: 84, stress: 32,
  paiWeek: 78, // the weekly PAI of the right arc; pai above is today's PAI of a field
  hum: '52', sun: '17.58', alarm: '07.00', km: '5.2', kcal: '312', bpm: '72',
  pai: '45', stairs: '12', uv: '3', alt: '461', press: '1010',
  // Daylight bar: DEMO has no sunrise; 07:05 is assumed (minutes after midnight).
  sunrise: 425, sunset: 1078,
};

export const OFFSET = 7;
export const CENTER = 233;
// Inner room (operator, 2026-12-02): the bezel dashes go to the screen edge, so the
// tick-bar ring and the side arcs moved out 12 px (r0 191 -> 203), and the other parts
// spread out from the center by k = 203 / 191: offsets from 233 times k, rounded, so
// left/right pairs stay mirrored. Images keep their size. The time block (time, colon,
// time edit box) moved by one shift (-2), the date block by +1 in y only (its lines are
// centered on x 233). The values before this change are in git (commit 7c63239).

export const COLORS = ['orange', 'red', 'ice', 'olive', 'nardo'];
export const ACCENT_HEX = {
  orange: 0xff9933,
  red: 0xff5a5a,
  ice: 0xa0d7f5,
  olive: 0xbec878,
  nardo: 0xaaafb4,
};
export const DEFAULT_COLOR = 'orange';

// Time sizes (S2). scale is relative to the 54 x 90 digit cell; the builder renders the
// digit images of each size from the font. M is 1.1 since the
// inner room change (operator, 2026-12-02: "make the TIME bit bigger", then once more: 1.2,
// then "increase the time size by 20%": 1.44, with no bar values). At 1.44 the M time ink is
// x 76-388, y 155-241 (all hours): 16 px from the battery icon. The AOD time uses the same sizes.
// Keep in sync with TIME_SIZES in tools/build_assets.py.
export const TIME_SIZES = {
  S: { scale: 0.8, hourRight: 221, minuteLeft: 247 },
  M: { scale: 1.44, hourRight: 221, minuteLeft: 247 },
};
export const DEFAULT_TIME_SIZE = 'M';
// Vertical center of the time digits. The colon is in the background.
export const TIME_CY = 205;
// The colon squares of the backgrounds move up by this much (main: y 213-257 before the move).
export const COLON_DY = -28; // colon center = TIME_CY + 2
export const DIGIT_W = 54;
export const DIGIT_H = 90;
export const DIGIT_SPACE = -2;

// Date under the time: line 1 "26 NOV" (day in the accent color, month), line 2
// "(48) THU moon". Each line is centered on x 233 as a group; a hidden part (S3, S4)
// leaves no gap. Ink sizes of the images: gen.js.
export const DATE = {
  y1: 258, // top of line 1: 37 px under the ink of the M time
  dayMonthGap: 9, // day digits to month ink; bottoms aligned
  lineGap: 6, // line 1 bottom to line 2 top
  partGap: 8, // gap between the parts of line 2 (ink to ink); parts centered vertically
};

// Status glyphs (16 alarm, 17 phone), each on a 28 px image, this far left and right of the center,
// vertically centered on the two date lines (gen.js TILE_Y).
export const TILE = { dx: 98, size: 28 };
// Tap zones (operator, 2026-12-02): the only interactions of the face. Each one is an
// invisible IMG_CLICK on the normal screen; a tap opens the system app of the data type.
// index.js makes the zones, build_assets.py their transparent images
// (tiles/<id>_tap.png), doc_page.py the "Interactions" section, layout_check.py checks
// them. Add, change or remove a tap here only. x, y, w, h: 466 design space.
// checked: true after the operator saw the tap open the app on the watch.
// alarm: a square centered on the alarm glyph (233 - TILE.dx, tileY 286.5), the biggest
// clear of other ink (+ 2 px): "100%" at x 91-96, R6 under it, the week number at x 179
// (operator: "grow significantly in all axes, centering the square on the icon").
// battery, pai: the arc and its icon, x 18-74 and 392-448, y 160-300, so the center is
// near the bar. They end 2 px before the ink of the M time (x 76-388).
export const TAP_ZONES = [
  { id: 'alarm', part: 'R5-left', opens: 'Alarm app', type: 'ALARM_CLOCK', x: 93, y: 245, w: 84, h: 84, checked: true },
  { id: 'battery', part: 'left bar', opens: 'Battery app', type: 'BATTERY', x: 18, y: 160, w: 56, h: 140, checked: true },
  { id: 'pai', part: 'right bar', opens: 'PAI app', type: 'PAI_WEEKLY', x: 392, y: 160, w: 56, h: 140, checked: false },
];

// Tick bars: ticks between radius r0 and r1, pitch in degrees. Lit from a0 to a1.
// The color of a tick is fixed by its position (dark to full accent); the last lit
// tick is full accent. The dim ticks are in the background.
export const BAR_RING = { r0: 203, r1: 216, pitch: 2.6, tickW: 3 };
// One bar, on top. The bottom bar (23, step goal, a0 224 to a1 136) is gone (operator,
// 2026-12-02, confirmed): the sleep and stress rings of R7 and a taller R8 panel use its room.
export const BARS = {
  day: { a0: -44, a1: 44 }, // 3, daylight: lit from sunrise up to now
};
// Bezel second dashes (1): 60 dashes that end at r1, at the edge of the 480 px screen
// (radius 240: a radius is the same number in the design space and on the screen).
// Grey dashes (len, w) are in the background. Every fifth dash (len5, w5) is in the
// accent color: bezel/<color>_<k>.png, positions in gen.js. AOD: aodGrey and aod5.
// Operator, 2026-12-02, on the watch: the source dashes ended about 1 mm inside the
// edge, and the one-second dashes were too dark to see. Lengths 9 and 14 (source: 7 and
// 12) leave 9.5 px from the tick bars (r1 216) to the five-second dashes.
export const BEZEL = {
  r1: 239.5, len: 9, w: 2.4, len5: 14, w5: 4,
  grey: 0x64686c, aodGrey: 0x34373a, aod5: 0x6a6e72,
};
// Seconds pointer (2): a white dash on the bezel, as long as a five-second dash and a
// little wider, so it covers one. Pivot at the image bottom, on the screen center.
export const POINTER = { w: 6, dashW: 4.6 };

// Sunrise and sunset glyphs (4), in the background, just past the ends of the daylight bar.
export const CAP_ANG = 49;

// Side arcs (18, 19): thick arcs, lit from a0. One image for each 5 % step.
// 19 is the weekly PAI, target 100 (operator, 2026-12-02); it was the step goal before
// the step goal moved to the bottom bar (23).
export const ARCS = {
  r: 209.5,
  w: 11,
  steps: 20,
  bat: { a0: 244, a1: 296 },
  pai: { a0: 116, a1: 64 },
};
// Arc icons (centers): no values (operator, 2026-12-02: "remove the percentage and number
// from battery/pai"), the icons at the vertical center of the arcs, about 11 px from their inside edge.
export const SIDE = {
  batIcon: { cx: 50, cy: 233 },
  paiIcon: { cx: 416, cy: 233 },
};

// Sleep and stress rings of R7 (24, 26):
// a dim track, lit clockwise from 12 o'clock in one image for each 5 % step (score / 100),
// the value in the ring and the icon at the outer side. (cx, cy): ring center; the
// icon center is (iconCx, cy). RING: stroke radius r, stroke width w, image size (square).
// Inner radius r - w / 2 = 23: the ink of "100" in v24 (40 x 20) fits.
export const RING = { r: 25, w: 4, size: 62, steps: 20 };
export const SLEEP = { cx: 138, cy: 392, iconCx: 99 };
export const STRESS = { cx: 328, cy: 392, iconCx: 367 };

// Trapezoid panels around the top field (5) and the steps (27): a line from x0 to
// x1, the sides go out toward the bezel and end at radius rEnd. Top panel: line at y top.
// Bottom panel (R8): line at y bot from bx0 to bx1; taller and lower than the top panel,
// because the bottom bar is gone (operator, 2026-12-02; before: bot 379, x0-x1, rEnd 194).
export const PANEL = { x0: 196, x1: 270, top: 86, rEnd: 194, bot: 384, bx0: 186, bx1: 280, brEnd: 216 };

// No text labels on the fixed fields (operator, 2026-11-26): icons only.
// Weather condition icon size (weather/<color>/<n>.png):
export const WEATHER_ICON = { w: 32, h: 31 };

// Editable data fields (S6). The defaults are the operator's choices in the simulator (2026-12-01). Each shows an icon in front of its value; the group of
// icon + gap + value is centered on cx, and the value is centered vertically on cy.
export const ICON_GAP = 4;
// R3 (r2a-r2c) and the time moved 10 px down (operator, 2026-12-02: sunrise/sunset in R3-right
// touched the sunset glyph of the top bar): 10.8 px from the glyph, 14.1 px on the left.
// R3-right shows sunrise/sunset by default. R5 did not move.
export const SLOTS = [
  { id: 'wx', kind: 'weather', cx: 231, cy: 60, def: 'weather' }, // 5
  { id: 'tl', kind: 'corner', cx: 151, cy: 81, def: 'min' }, // 6
  { id: 'tr', kind: 'corner', cx: 315, cy: 81, def: 'max' }, // 7
  { id: 'r2a', kind: 'row', cx: 121, cy: 124, def: 'press' }, // 8
  { id: 'r2b', kind: 'row', cx: 233, cy: 124, def: 'alt', mid: true }, // 9
  { id: 'r2c', kind: 'row', cx: 345, cy: 124, def: 'sun' }, // 10
  { id: 'r5a', kind: 'row', cx: 121, cy: 342, def: 'km' }, // 20
  { id: 'r5b', kind: 'row', cx: 233, cy: 342, def: 'stairs', mid: true }, // 21
  { id: 'r5c', kind: 'row', cx: 345, cy: 342, def: 'kcal' }, // 22
  { id: 'stp', kind: 'steps', cx: 233, cy: 412, def: 'steps' }, // 27
];
// Edit box (w, h), vertical shift (dy) and preview prefix of each field kind.
// Keep in sync with tools/build_assets.py.
export const KIND_BOX = {
  row: { w: 100, h: 34, dy: 0, pre: 'slot' },
  corner: { w: 64, h: 26, dy: 3, pre: 'corner' },
  weather: { w: 86, h: 34, dy: 0, pre: 'wx' },
  steps: { w: 100, h: 40, dy: 0, pre: 'stp' }, // 100 wide: clear of the sleep and stress boxes
};
// Value font of a field kind; null = the field's own font.
export const KIND_FONT = { row: null, corner: null, weather: 't26', steps: 'st26' };
// Ink center of each font, px below the value top: icons are centered on it.
export const INK_CENTER = { v24: 10, v24p: 10, v24c: 10, v24t: 10, t22: 10, t26: 12, st26: 12 };
// Icon sizes (w, h) of dicons/<key>_<color>.png from tools/icons.py.
// Keep in sync with tools/icons.py.
export const ICON_SIZE = {
  hum: [14, 18], sunrise: [20, 18], sunset: [20, 18], alarm: [18, 18], km: [18, 16],
  kcal: [16, 18], pai: [18, 16], week: [16, 16], stairs: [18, 16], uv: [18, 18],
  min: [16, 18], max: [16, 18], bpm: [18, 16], stress: [16, 18], sleep: [14, 18],
  altitude: [20, 14], pressure: [18, 16], temphum: [18, 18], steps: [18, 20],
};
// Glyph widths of the value fonts: digit, dot or colon, unit.
export const FONT_W = {
  v24: { digit: 15, dot: 9, unit: 0 },
  v24p: { digit: 15, dot: 9, unit: 16 },
  v24c: { digit: 15, dot: 9, unit: 0 },
  t22: { digit: 14, dot: 0, unit: 12, neg: 11 },
  t26: { digit: 17, dot: 0, unit: 13, neg: 12 },
  st26: { digit: 17, dot: 10, unit: 0 },
  v24t: { digit: 15, dot: 9, unit: 12, neg: 11 },
};

// Edit group boxes (466 space), x, y, w, h. Settings S1-S4 (S5 was removed with the
// bar values on 2026-12-02).
// S1 accent color: a hidden area under the battery icon (operator, 2026-11-26:
// "not the battery itself"). Nothing is drawn there on the normal screen; in edit
// mode a dot in the current accent color marks it.
export const EDIT_COLOR_BOX = { x: 48, y: 262, w: 50, h: 36 };
export const EDIT_TIME_BOX = { x: 71, y: 150, w: 322, h: 97 }; // the ink of the M time (all hours) + 5 px
// S3 and S4: fixed boxes on the week number and the moon phase (their place for THU).
export const EDIT_WEEKNUM_BOX = { x: 174, y: 294, w: 46, h: 23 }; // week 48 ink x 179-215 + 5 px
export const EDIT_MOON_BOX = { x: 266, y: 292, w: 27, h: 27 }; // moon ink x 273-288, 7 px left and 5 px right
// S7, S8: show the sleep ring (24) and the stress ring (26), or nothing. Icon and ring.
export const EDIT_SLEEP_BOX = { x: 89, y: 363, w: 81, h: 58 };
export const EDIT_STRESS_BOX = { x: 296, y: 363, w: 81, h: 58 };
// The tip over a selected edit box (the name of the option): image size, text margin,
// y offset from the top of the box. build_assets.py draws edit/tip.png in this size.
export const EDIT_TIP = { w: 128, h: 30, margin: 8, dy: -34 };
