// The watch face for the T-Rex 3 Pro (48mm). A tick bar (daylight), thick side arcs (battery, weekly
// PAI), the date under the time, status tiles, sleep and stress rings, ten editable data fields.
// Zepp OS new API (@zos/ui, @zos/sensor), API_LEVEL 2.1+.
// Images: face/assets/common.r and watchface/gen.js, built by tools/build_assets.py.
// tools/render_preview.py draws the same face offline; keep the two in sync.
// Edit groups: the pattern of the Zepp OS watch face API.

import * as ui from '@zos/ui';
import * as sensor from '@zos/sensor';
import {
  DEMO,
  DEMO_VALUES as DV,
  OFFSET as O,
  CENTER,
  COLORS,
  DEFAULT_COLOR,
  TIME_SIZES,
  DEFAULT_TIME_SIZE,
  TIME_CY,
  DIGIT_W,
  DIGIT_H,
  DIGIT_SPACE,
  DATE,
  TILE,
  TAP_ZONES,
  ARCS,
  SIDE,
  RING,
  SLEEP,
  STRESS,
  WEATHER_ICON,
  ICON_GAP,
  ICON_SIZE,
  FONT_W,
  SLOTS,
  KIND_BOX,
  KIND_FONT,
  EDIT_TIME_BOX,
  EDIT_COLOR_BOX,
  EDIT_WEEKNUM_BOX,
  EDIT_MOON_BOX,
  EDIT_SLEEP_BOX,
  EDIT_STRESS_BOX,
  EDIT_TIP,
} from './layout';
import { TICKS, ARC_POS, BEZEL_POS, INK, DATE_GEN as DG } from './gen';

// Everything is also drawn in edit mode (ONLY_EDIT). The edit frames do not show the
// option previews on this device (simulator, 2026-11-26: with the framed widgets
// ONLY_NORMAL the frames stayed empty), so the live values are the only content there.
// A frame shows a new choice only after edit mode ends (the face rebuilds then).
const NORMAL = ui.show_level.ONLY_NORMAL | ui.show_level.ONLY_EDIT;
const EDIT = ui.show_level.ONLY_EDIT;
const ONLY_NORMAL = ui.show_level.ONLY_NORMAL;
const AOD = ui.show_level.ONAL_AOD;
const DT = ui.data_type || {};

const digits = (dir) => [0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((i) => `${dir}/${i}.png`);
const range = (n, f) => Array.from({ length: n }, (_, i) => f(i));
const pad2 = (n) => (n < 10 ? '0' + n : '' + n);
const log = (m) => console.log('face: ' + m);

// Sensors of @zos/sensor. A missing class gives null instead of a crash.
function makeSensor(name) {
  try {
    return sensor[name] ? new sensor[name]() : null;
  } catch (e) {
    log(`sensor ${name} failed: ${e}`);
    return null;
  }
}

// Data options of the editable fields. type ids are custom edit types (>= 100000).
// font: value font dir in row and corner fields (weather and steps fields use their
// own font, KIND_FONT); icon: key in ICON_SIZE.
// get(s): value text from the sensors (s), or null when not available.
// dt: data type name, for values that have no sensor (the widget binds to it).
// typical: text used to place the icon of a dt field (its real width is unknown).
const FIELDS = [
  { key: 'hum', type: 100201, title: 'Humidity', font: 'v24p', icon: 'hum', dt: 'HUMIDITY', typical: '52', unit: true },
  { key: 'sun', type: 100202, title: 'Sunrise/Sunset', font: 'v24c', icon: 'sunset', wide: true, colon: true, get: (s) => s.sunText() },
  { key: 'alarm', type: 100203, title: 'Alarm', font: 'v24c', icon: 'alarm', dt: 'ALARM_CLOCK', typical: '07.00', wide: true, colon: true },
  { key: 'km', type: 100204, title: 'Distance', font: 'v24', icon: 'km', dot: true, get: (s) => s.num('distance', (m) => (m / 1000).toFixed(1)) },
  { key: 'kcal', type: 100205, title: 'Calories', font: 'v24', icon: 'kcal', get: (s) => s.num('calorie') },
  { key: 'bpm', type: 100206, title: 'Heart rate', font: 'v24', icon: 'bpm', get: (s) => s.heart() },
  { key: 'pai', type: 100207, title: 'PAI', font: 'v24', icon: 'pai', get: (s) => s.pai() },
  { key: 'week', type: 100208, title: 'Week number', font: 'v24', icon: 'week', get: (s) => '' + s.isoWeek() },
  { key: 'stairs', type: 100209, title: 'Floors', font: 'v24', icon: 'stairs', dt: 'FLOOR', typical: '12' },
  { key: 'uv', type: 100210, title: 'UV index', font: 'v24', icon: 'uv', dt: 'UVI', typical: '3' },
  { key: 'min', type: 100211, title: 'Min temp', font: 't22', icon: 'min', unit: true, neg: true, get: (s) => s.forecast('low') },
  { key: 'max', type: 100212, title: 'Max temp', font: 't22', icon: 'max', unit: true, neg: true, get: (s) => s.forecast('high') },
  // Altitude, air pressure and steps (4-5 digits) are wider than a corner.
  { key: 'alt', type: 100213, title: 'Altitude', font: 'v24', icon: 'altitude', noCorner: true, get: (s) => s.baro('getAltitude') },
  { key: 'press', type: 100214, title: 'Air pressure', font: 'v24', icon: 'pressure', noCorner: true, get: (s) => s.baro('getAirPressure') },
  // Current temperature and humidity: two values side by side ("-1°81%").
  { key: 'temphum', type: 100215, title: 'Temp + humidity', font: 'v24t', icon: 'temphum',
    xwide: true, dt: 'WEATHER_CURRENT', dt2: 'HUMIDITY', typical: '12', typical2: '52' },
  { key: 'steps', type: 100216, title: 'Steps', font: 'v24', icon: 'steps', noCorner: true, get: (s) => s.num('step') },
  // Weather icon + current temperature: only in the top panel (needs the big icon).
  { key: 'weather', type: 100217, title: 'Weather', font: 't26', icon: 'weather', unit: true, neg: true, only: 'weather',
    dt: 'WEATHER_CURRENT', typical: '12' },
].filter((f) => (!f.dt || DT[f.dt] !== undefined) && (!f.dt2 || DT[f.dt2] !== undefined));

// Option list of a field by its kind and room (S6).
// Row middle: every general option. Row outer: no xwide. Corner: no wide, xwide or noCorner.
// Weather (font t26: digits, unit °, minus; no dot, no %): numbers and temperatures.
// Steps (font st26: digits and dot; no unit, no minus): plain numbers.
// "None": the field shows nothing (operator, 2026-12-01: corners and the two rows).
const NONE = { key: 'none', type: 100299, title: 'None' };
const general = FIELDS.filter((f) => !f.only);
const LISTS = {
  mid: general.concat([NONE]),
  row: general.filter((f) => !f.xwide).concat([NONE]),
  corner: general.filter((f) => !f.wide && !f.xwide && !f.noCorner).concat([NONE]),
  weather: FIELDS.filter((f) => f.only === 'weather'
    || (!f.only && !f.wide && !f.xwide && !f.dot && (!f.unit || f.font === 't22'))),
  steps: general.filter((f) => !f.wide && !f.xwide && !f.unit && !f.neg),
};
function fieldsFor(sl) {
  if (sl.kind === 'row') return sl.mid ? LISTS.mid : LISTS.row;
  return LISTS[sl.kind];
}

function textWidth(font, text, unit) {
  const fw = FONT_W[font];
  let w = 0;
  for (const ch of text) w += ch === '.' ? fw.dot : ch === '-' ? fw.neg || fw.digit : fw.digit;
  return w + (unit ? fw.unit : 0);
}

const COLOR_TYPES = COLORS.map((c, i) => ({ key: c, type: 100001 + i, title: c }));
// A stored choice of L (100103) or Split (100104) falls back to M.
const TIME_TYPES = Object.keys(TIME_SIZES).map((k, i) => ({ key: k, type: 100101 + i, title: 'Time ' + k }));
const WEEKNUM_TYPES = [{ key: 'on', type: 100301, title: 'Week no. on' }, { key: 'off', type: 100302, title: 'Week no. off' }];
const MOON_TYPES = [{ key: 'on', type: 100311, title: 'Moon on' }, { key: 'off', type: 100312, title: 'Moon off' }];
const SLEEP_TYPES = [{ key: 'show', type: 100331, title: 'Sleep' }, { key: 'none', type: 100332, title: 'None' }];
const STRESS_TYPES = [{ key: 'show', type: 100341, title: 'Stress' }, { key: 'none', type: 100342, title: 'None' }];

// Moon phase 0-29 (0 = new, 15 = full) from the mean synodic month and a known new moon.
function moonPhase(y, m, d) {
  const SYNODIC = 29.530588853;
  const days = (Date.UTC(y, m - 1, d, 12) - Date.UTC(2000, 0, 6, 18, 14)) / 86400000;
  const age = ((days % SYNODIC) + SYNODIC) % SYNODIC;
  return Math.round((age / SYNODIC) * 30) % 30;
}

function isoWeek(y, m, d) {
  const date = new Date(Date.UTC(y, m - 1, d));
  const dayNum = (date.getUTCDay() + 6) % 7;
  date.setUTCDate(date.getUTCDate() - dayNum + 3);
  const firstThursday = new Date(Date.UTC(date.getUTCFullYear(), 0, 4));
  const diff = (date - firstThursday) / 86400000;
  return 1 + Math.round((diff - 3 + ((firstThursday.getUTCDay() + 6) % 7)) / 7);
}

function img(src, x, y, level) {
  return ui.createWidget(ui.widget.IMG, { x: x + O, y: y + O, src, show_level: level || NORMAL });
}

// Edit box of a field (466 space): centered on the field, shifted by the kind's dy.
function fieldBox(sl) {
  const b = KIND_BOX[sl.kind];
  return { x: sl.cx - b.w / 2, y: sl.cy - b.h / 2 + b.dy, w: b.w, h: b.h };
}

// One edit group. pre names its images (build_assets.py, edit_images): the frames
// edit/<pre>_frame_on.png (selected) and edit/<pre>_frame_off.png, and one preview
// edit/<pre>_<option key>.png for each option.
function editGroup(editId, box, types, defKey, pre) {
  const optional = types.map((t) => ({
    type: t.type,
    title_en: t.title,
    title_sc: t.title,
    title_tc: t.title,
    preview: `edit/${pre}_${t.key}.png`,
  }));
  const def = types.find((t) => t.key === defKey) || types[0];
  const group = ui.createWidget(ui.widget.WATCHFACE_EDIT_GROUP, {
    edit_id: editId,
    x: box.x + O,
    y: box.y + O,
    w: box.w,
    h: box.h,
    select_image: `edit/${pre}_frame_on.png`,
    un_select_image: `edit/${pre}_frame_off.png`,
    tips_BG: 'edit/tip.png',
    tips_x: Math.round((box.w - EDIT_TIP.w) / 2),
    tips_y: EDIT_TIP.dy,
    tips_width: EDIT_TIP.w,
    tips_margin: EDIT_TIP.margin,
    default_type: def.type,
    optional_types: optional,
    count: optional.length,
  });
  const current = group.getProperty(ui.prop.CURRENT_TYPE);
  const chosen = types.find((t) => t.type === current) || def;
  return chosen.key;
}

// Height of each value font (px). TEXT_IMG gets an explicit h: with the new API a
// TEXT_IMG without h may draw nothing (2026-11-26: only icons showed in the simulator).
const FONT_H = { v24: 26, v24p: 26, v24c: 26, v24t: 26, t22: 24, t26: 28, st26: 28, day: 32, aod_day: 32 };
function fontHeight(fontDir) {
  const name = fontDir.replace('fonts/', '');
  const key = Object.keys(FONT_H).find((k) => name === k || name.startsWith(k + '_'));
  return key ? FONT_H[key] : 32;
}

// Text-mode TEXT_IMG props for a font. TEXT_IMG adds the unit image by itself,
// so a text never contains a unit character.
function textImgProps(fontDir, x, y, w, align, opts) {
  const p = {
    x: x + O,
    y: y + O,
    w,
    h: fontHeight(fontDir),
    font_array: digits(fontDir),
    h_space: 0,
    align_h: align,
    show_level: (opts && opts.level) || NORMAL,
  };
  if (opts && opts.dot) p.dot_image = `${fontDir}/dot.png`;
  if (opts && opts.neg) p.negative_image = `${fontDir}/neg.png`;
  if (opts && opts.inv) p.invalid_image = `${fontDir}/inv.png`;
  if (opts && opts.unit) {
    p.unit_en = `${fontDir}/unit.png`;
    p.unit_sc = p.unit_en;
    p.unit_tc = p.unit_en;
  }
  return p;
}

// Glyph files that each value font has (so we never point at a missing image).
const FONT_HAS = {
  v24: ['dot', 'inv'], v24p: ['dot', 'inv', 'unit'], v24c: ['dot', 'inv', 'neg'], v24t: ['dot', 'inv', 'unit', 'neg'],
  t22: ['inv', 'neg', 'unit'], t26: ['inv', 'neg', 'unit'], st26: ['dot'],
};

// Icon + value, the group centered on (cx, cy): the value is a TEXT_IMG centered on a
// fixed point (valueCx), and only the icon moves with the text width (the face moves
// IMG widgets only). An empty text: the icon alone, centered on cx.
// Same geometry as group() in tools/render_preview.py.
function groupGeo(iw, ih, gap, cx, cy, fh) {
  const h = Math.max(ih, fh);
  const gy = Math.round(cy - h / 2);
  return {
    valueCx: cx + Math.round((iw + gap) / 2),
    valueY: gy + Math.floor((h - fh) / 2),
    iconY: gy + Math.floor((h - ih) / 2),
    iconX: (tw) => (tw > 0 ? cx + Math.round((iw + gap) / 2) - Math.round(tw / 2) - gap - iw : Math.round(cx - iw / 2)),
  };
}

WatchFace({
  build() {
    this.s = {
      time: makeSensor('Time'),
      battery: makeSensor('Battery'),
      step: makeSensor('Step'),
      calorie: makeSensor('Calorie'),
      distance: makeSensor('Distance'),
      heart: makeSensor('HeartRate'),
      pai: makeSensor('Pai'),
      stress: makeSensor('Stress'),
      sleep: makeSensor('Sleep'),
      weather: makeSensor('Weather'),
      baro: makeSensor('Barometer'),
    };
    this.updaters = [];

    // Edit groups first: their choices decide what the face draws. Every group is
    // created on every build: a group created only for some choices did not show in
    // edit mode (simulator, 2026-11-26).
    const color = editGroup(101, EDIT_COLOR_BOX, COLOR_TYPES, DEFAULT_COLOR, 'color');
    const size = editGroup(102, EDIT_TIME_BOX, TIME_TYPES, DEFAULT_TIME_SIZE, 'time');
    const showWeekNum = editGroup(103, EDIT_WEEKNUM_BOX, WEEKNUM_TYPES, 'on', 'weeknum') === 'on';
    const showMoon = editGroup(104, EDIT_MOON_BOX, MOON_TYPES, 'on', 'moon') === 'on';
    const showSleep = editGroup(121, EDIT_SLEEP_BOX, SLEEP_TYPES, 'show', 'sleepv') === 'show';
    const showStress = editGroup(122, EDIT_STRESS_BOX, STRESS_TYPES, 'show', 'stressv') === 'show';
    const slotKeys = SLOTS.map((sl, i) => {
      const pre = KIND_BOX[sl.kind].pre;
      return editGroup(111 + i, fieldBox(sl), fieldsFor(sl), sl.def, pre);
    });

    // The backgrounds are 480 px (the whole screen), so they start at -OFFSET of the
    // design space: their bezel dashes go to the screen edge.
    img('bg/main.png', -O, -O, NORMAL);
    img('bg/aod.png', -O, -O, AOD);
    // Five-second bezel dashes (1) in the accent color; the grey ones are in bg/main.png.
    BEZEL_POS.forEach((p, k) => img(`bezel/${color}_${k}.png`, p[0], p[1], NORMAL));

    this.color = color;
    // Each part in its own try: one failing part does not stop the rest of the face.
    const guard = (name, fn) => {
      try {
        fn();
      } catch (e) {
        log(`build ${name} failed: ${e}`);
      }
    };
    log(`build: color=${color} size=${size} IMG_STATUS=${ui.widget.IMG_STATUS} `
      + `system_status=${!!ui.system_status} data_type=${!!ui.data_type}`);
    guard('bars', () => this.buildBars(color));
    guard('arcs', () => this.buildArcs(color));
    guard('time', () => this.buildTime(color, size));
    guard('date', () => this.buildDate(color, showWeekNum, showMoon));
    guard('tiles', () => this.buildTiles(color));
    guard('sleep/stress', () => this.buildSleepStress(color, showSleep, showStress));
    SLOTS.forEach((sl, i) => guard(`field ${sl.id}`, () => this.buildSlot(sl, slotKeys[i])));
    // Accent color area: nothing on the normal screen, a dot of the current color in edit mode.
    img(`edit/color_${color}.png`, EDIT_COLOR_BOX.x, EDIT_COLOR_BOX.y, EDIT);

    // The seconds pointer last, so it draws over the tick bars.
    ui.createWidget(ui.widget.TIME_POINTER, {
      second_centerX: CENTER + O,
      second_centerY: CENTER + O,
      // sec_white.png is 6 x 240: the pivot is at its bottom, the dash at the screen edge.
      second_posX: 3,
      second_posY: CENTER + O,
      second_path: 'icons/sec_white.png',
      show_level: ONLY_NORMAL,
    });
    // Tap zones last, over the widgets under them.
    guard('tap zones', () => this.buildTaps());

    const update = () => this.updaters.forEach((f) => {
      try {
        f();
      } catch (e) {
        log('update error: ' + e);
      }
    });
    if (this.s.time) this.s.time.onPerMinute(update);
    ui.createWidget(ui.widget.WIDGET_DELEGATE, { resume_call: update });
    update();
  },

  // ---- value helpers (all return text, or null when there is no value) ----

  num(name, fmt) {
    const sn = this.s[name];
    if (!sn) return null;
    const v = sn.getCurrent();
    if (v === undefined || v === null || Number.isNaN(v)) return null;
    return fmt ? fmt(v) : '' + Math.round(v);
  },

  heart() {
    const h = this.s.heart;
    if (!h) return null;
    const v = h.getLast();
    return v > 0 ? '' + v : null;
  },

  pai() {
    const p = this.s.pai;
    return p ? '' + Math.round(p.getToday() || 0) : null;
  },

  // Weekly PAI (target 100) for the right arc, or null. getTotal() is in the Zepp OS
  // showcase app (page/sensor/pai.js); not verified on the watch yet.
  paiWeek() {
    if (DEMO) return DV.paiWeek;
    const p = this.s.pai;
    if (!p || typeof p.getTotal !== 'function') return null;
    const v = p.getTotal();
    return v === undefined || v === null || Number.isNaN(v) ? null : Math.max(0, Math.round(v));
  },

  baro(fn) {
    const b = this.s.baro;
    if (!b) return null;
    const v = b[fn]();
    return v === undefined || v === null || Number.isNaN(v) ? null : '' + Math.round(v);
  },

  weatherData() {
    const w = this.s.weather;
    if (!w) return null;
    return (w.getForecastWeather ? w.getForecastWeather() : w.getForecast && w.getForecast()) || null;
  },

  forecast(which) {
    const f = this.weatherData();
    const today = f && f.forecastData && f.forecastData.count ? f.forecastData.data[0] : null;
    return today ? '' + today[which] : null;
  },

  // Today's sunrise and sunset in minutes after midnight, or null.
  sunTimes() {
    if (DEMO) return { rise: DV.sunrise, set: DV.sunset };
    const f = this.weatherData();
    const tide = f && f.tideData;
    if (!tide || !tide.count || !tide.data[0]) return null;
    const today = tide.data[0];
    return { rise: today.sunrise.hour * 60 + today.sunrise.minute, set: today.sunset.hour * 60 + today.sunset.minute };
  },

  // Next sunrise or sunset as "HH.MM" (the dot image of v24c is a colon).
  sunText() {
    const f = this.weatherData();
    const tide = f && f.tideData;
    const t = this.s.time;
    if (!tide || !tide.count || !tide.data[0] || !t) return null;
    const now = t.getHours() * 60 + t.getMinutes();
    const today = tide.data[0];
    const rise = today.sunrise.hour * 60 + today.sunrise.minute;
    const set = today.sunset.hour * 60 + today.sunset.minute;
    let ev = today.sunrise;
    this.sunIsSet = false;
    if (now >= rise && now < set) {
      ev = today.sunset;
      this.sunIsSet = true;
    } else if (now >= set && tide.data[1]) {
      ev = tide.data[1].sunrise;
    }
    return pad2(ev.hour) + '.' + pad2(ev.minute);
  },

  isoWeek() {
    const t = this.s.time;
    return isoWeek(t.getFullYear(), t.getMonth(), t.getDate());
  },

  // Sleep score and stress 0-100; 0 also when there is no data (a new watch has no sleep score).
  sleepScore() {
    if (DEMO) return DV.sleep;
    if (!this.s.sleep) return 0;
    this.s.sleep.updateInfo();
    return (this.s.sleep.getInfo() || {}).score || 0;
  },

  stressValue() {
    if (DEMO) return DV.stress;
    return this.s.stress ? (this.s.stress.getCurrent() || {}).value || 0 : 0;
  },

  // ---- tick bar (3) ----

  // One image for each tick (positions in gen.js). The dim ticks are in the background.
  // Lit ticks show their position color, the last lit tick the full accent (<i>e.png).
  buildBars(color) {
    const bar = (name, frac) => {
      const pos = TICKS[name];
      const n = pos.length;
      const ws = pos.map((p, i) => {
        const w = img(`ticks/${name}/${color}_${i}.png`, p[0], p[1], NORMAL);
        w.setProperty(ui.prop.VISIBLE, false);
        return w;
      });
      let last = 0;
      this.updaters.push(() => {
        const f = Math.max(0, Math.min(1, frac() || 0));
        const lit = Math.round(n * f);
        if (lit === last) return;
        ws.forEach((w, i) => {
          if (i < lit) w.setProperty(ui.prop.SRC, `ticks/${name}/${color}_${i}${i === lit - 1 ? 'e' : ''}.png`);
          w.setProperty(ui.prop.VISIBLE, i < lit);
        });
        last = lit;
      });
    };
    // Daylight: lit from sunrise to now; no lit tick before sunrise, after sunset, or
    // without sun times.
    bar('day', () => {
      const s = this.sunTimes();
      const t = this.s.time;
      if (!s || !t || s.set <= s.rise) return 0;
      const now = t.getHours() * 60 + t.getMinutes();
      return now >= s.rise && now < s.set ? (now - s.rise) / (s.set - s.rise) : 0;
    });
  },

  // ---- side arcs (18, 19) ----

  // One image for each 5 % step, the dim track is in the background. The battery icon
  // and the PAI icon at the middle of the arcs; no values.
  buildArcs(color) {
    const steps = ARCS.steps;
    const arc = (name) => {
      const w = img(`arcs/${name}_${color}_1.png`, ARC_POS[name][0], ARC_POS[name][1], NORMAL);
      w.setProperty(ui.prop.VISIBLE, false);
      return (pct) => {
        const k = Math.round((Math.min(100, Math.max(0, pct)) * steps) / 100);
        if (k > 0) w.setProperty(ui.prop.SRC, `arcs/${name}_${color}_${k}.png`);
        w.setProperty(ui.prop.VISIBLE, k > 0);
      };
    };
    const batArc = arc('bat');
    const paiArc = arc('pai');
    const icon = (src, iw, ih, p) => img(src, Math.round(p.cx - iw / 2), Math.round(p.cy - ih / 2));
    icon('icons/battery.png', 19, 9, SIDE.batIcon);
    icon(`dicons/pai_${color}.png`, ICON_SIZE.pai[0], ICON_SIZE.pai[1], SIDE.paiIcon);
    this.updaters.push(() => {
      batArc(DEMO || !this.s.battery ? DV.battery : this.s.battery.getCurrent());
      // Weekly PAI: the arc is full from 100. Without a value only the dim track shows.
      const pai = this.paiWeek();
      paiArc(pai === null ? 0 : pai);
    });
  },

  // ---- time (11) ----

  // Four digit images updated every minute. Used in edit mode (IMG_TIME is not drawn
  // there) and as the fallback when IMG_TIME is missing.
  timeImages(xs, dirs, top, level) {
    const ws = xs.map((x, i) => img(`${dirs[i]}/0.png`, x, top, level));
    this.updaters.push(() => {
      const t = this.s.time;
      const txt = pad2(t.getHours()) + pad2(t.getMinutes());
      ws.forEach((w, i) => w.setProperty(ui.prop.SRC, `${dirs[i]}/${txt[i]}.png`));
    });
  },

  // Hours and minutes. sets: [hourDir, minuteDir, level] for normal and AOD.
  drawTime(geo, sets) {
    const xs = [geo.hourX, geo.hourX + geo.dw + geo.sp, geo.minuteX, geo.minuteX + geo.dw + geo.sp];
    const hasImgTime = ui.widget.IMG_TIME !== undefined;
    if (!hasImgTime) log('IMG_TIME missing, time drawn with IMG widgets');
    sets.forEach(([hd, md, level]) => {
      const lv = level === NORMAL ? ONLY_NORMAL : level;
      if (!hasImgTime) {
        this.timeImages(xs, [hd, hd, md, md], geo.top, lv);
        return;
      }
      ui.createWidget(ui.widget.IMG_TIME, {
        hour_zero: 1, hour_startX: geo.hourX + O, hour_startY: geo.top + O, hour_array: digits(hd), hour_space: geo.sp, show_level: lv,
      });
      ui.createWidget(ui.widget.IMG_TIME, {
        minute_zero: 1, minute_startX: geo.minuteX + O, minute_startY: geo.top + O, minute_array: digits(md), minute_space: geo.sp, show_level: lv,
      });
      if (level === NORMAL) this.timeImages(xs, [hd, hd, md, md], geo.top, EDIT);
    });
  },

  // Time centered on TIME_CY; no seconds digits (the pointer shows the seconds).
  buildTime(color, sizeKey) {
    const size = TIME_SIZES[sizeKey] || TIME_SIZES[DEFAULT_TIME_SIZE];
    const key = TIME_SIZES[sizeKey] ? sizeKey : DEFAULT_TIME_SIZE;
    const dw = Math.round(DIGIT_W * size.scale);
    const dh = Math.round(DIGIT_H * size.scale);
    const sp = Math.round(DIGIT_SPACE * size.scale);
    this.drawTime({
      hourX: size.hourRight - (2 * dw + sp),
      minuteX: size.minuteLeft,
      top: TIME_CY - Math.round(dh / 2),
      dw,
      sp,
    }, [
      [`fonts/time_${key}_h`, `fonts/time_${key}_m_${color}`, NORMAL],
      [`fonts/aod_${key}_h`, `fonts/aod_${key}_m_${color}`, AOD],
    ]);
  },

  // ---- date (12-15) ----

  // Line 1: day + month; line 2: (week number) weekday (moon). Each line centered on
  // x 233 as a group; a hidden part leaves no gap. Positions from the ink boxes in gen.js.
  // Same rule as date_positions() in tools/render_preview.py.
  buildDate(color, showWeekNum, showMoon) {
    [[NORMAL, 'week_en', 'month_en', `fonts/day_${color}`, 'week', 'month'],
      [AOD, 'week_aod_en', 'month_aod_en', `fonts/aod_day_${color}`, 'weekAod', 'monthAod']]
      .forEach(([level, weekDir, monthDir, dayDir, weekInk, monthInk]) => {
        // The day as two digit images: the face moves IMG widgets only.
        const day = [img(`${dayDir}/0.png`, 0, 0, level), img(`${dayDir}/0.png`, 0, 0, level)];
        const month = img(`lang/${monthDir}/0.png`, 0, 0, level);
        const week = img(`lang/${weekDir}/0.png`, 0, 0, level);
        const weekNum = showWeekNum ? img('weeknum/1.png', 0, 0, level) : null;
        // No moon phase on AOD (operator, 2026-12-02), whatever S4 is.
        const moon = showMoon && level !== AOD ? img('moon_phase/0.png', 0, 0, level) : null;
        const at = (w, x, y) => {
          w.setProperty(ui.prop.X, x + O);
          w.setProperty(ui.prop.Y, y + O);
        };
        this.updaters.push(() => {
          const t = this.s.time;
          const y = t.getFullYear();
          const m = t.getMonth(); // 1-12
          const d = t.getDate();
          const wd = t.getDay(); // 1 = Monday ... 7 = Sunday
          const wn = isoWeek(y, m, d);
          const dd = pad2(d);
          day.forEach((w, i) => w.setProperty(ui.prop.SRC, `${dayDir}/${dd[i]}.png`));
          month.setProperty(ui.prop.SRC, `lang/${monthDir}/${m - 1}.png`);
          week.setProperty(ui.prop.SRC, `lang/${weekDir}/${wd - 1}.png`);
          if (weekNum) weekNum.setProperty(ui.prop.SRC, `weeknum/${wn}.png`);
          if (moon) moon.setProperty(ui.prop.SRC, `moon_phase/${moonPhase(y, m, d)}.png`);

          const mb = INK[monthInk][m - 1];
          let x = Math.round(CENTER - (2 * DG.dayW + DATE.dayMonthGap + mb[2]) / 2);
          const bottom = DATE.y1 + DG.h1;
          at(day[0], x, bottom - DG.dayH);
          at(day[1], x + DG.dayW, bottom - DG.dayH);
          at(month, x + 2 * DG.dayW + DATE.dayMonthGap - mb[0], bottom - (mb[1] + mb[3]));

          const parts = [];
          if (weekNum) parts.push([weekNum, INK.weeknum[wn - 1]]);
          parts.push([week, INK[weekInk][wd - 1]]);
          if (moon) parts.push([moon, INK.moon]);
          const w2 = parts.reduce((s, p) => s + p[1][2], 0) + DATE.partGap * (parts.length - 1);
          x = Math.round(CENTER - w2 / 2);
          parts.forEach(([w, b]) => {
            at(w, x - b[0], DG.y2 + Math.floor((DG.h2 - b[3]) / 2) - b[1]);
            x += b[2] + DATE.partGap;
          });
        });
      });
  },

  // ---- status tiles (16, 17) ----

  // Solid glyphs, no tile background (operator, 2026-12-01). Alarm: the dim glyph, and
  // IMG_STATUS CLOCK draws the accent glyph over it when an alarm is on. Phone: the
  // connected glyph, and IMG_STATUS DISCONNECT draws the red "disconnected" glyph over it
  // (its cut-outs are opaque black, so it hides the glyph under it). Without IMG_STATUS:
  // nothing (a "connected" icon that can never change would be wrong).
  buildTiles(color) {
    const y = Math.round(DG.tileY - TILE.size / 2);
    const xl = Math.round(CENTER - TILE.dx - TILE.size / 2);
    const xr = Math.round(CENTER + TILE.dx - TILE.size / 2);
    const st = ui.system_status;
    if (ui.widget.IMG_STATUS === undefined || !st) {
      img('tiles/empty.png', xl, y);
      img('tiles/empty.png', xr, y);
      return;
    }
    img('tiles/alarm_off.png', xl, y);
    ui.createWidget(ui.widget.IMG_STATUS, {
      x: xl + O, y: y + O, type: st.CLOCK, src: `tiles/alarm_${color}.png`, show_level: NORMAL,
    });
    img(`tiles/bt_${color}.png`, xr, y);
    ui.createWidget(ui.widget.IMG_STATUS, {
      x: xr + O, y: y + O, type: st.DISCONNECT, src: 'tiles/bt_off.png', show_level: NORMAL,
    });
  },

  // Invisible tap zones (TAP_ZONES): the system opens the app of the data type.
  // Normal screen only.
  buildTaps() {
    TAP_ZONES.forEach((z) => {
      if (ui.widget.IMG_CLICK === undefined || DT[z.type] === undefined) {
        log(`IMG_CLICK or data_type.${z.type} missing, no ${z.id} tap zone`);
        return;
      }
      ui.createWidget(ui.widget.IMG_CLICK, {
        x: z.x + O, y: z.y + O, w: z.w, h: z.h, src: `tiles/${z.id}_tap.png`, type: DT[z.type], show_level: ONLY_NORMAL,
      });
    });
  },

  // ---- sleep and stress rings (24, 26) ----

  // A dim track, the lit part in one image for each 5 % step (value / 100, clockwise from
  // 12 o'clock), the value in the ring and the icon at the outer side (iconCx).
  buildSleepStress(color, showSleep, showStress) {
    const one = (name, p, get, show) => {
      if (!show) return; // S7, S8 "None": no ring, no icon, no value
      const rx = p.cx - RING.size / 2;
      const ry = p.cy - RING.size / 2;
      img('rings/track.png', rx, ry);
      const lit = img(`rings/${color}_1.png`, rx, ry);
      lit.setProperty(ui.prop.VISIBLE, false);
      const [iw, ih] = ICON_SIZE[name];
      img(`dicons/${name}_${color}.png`, Math.round(p.iconCx - iw / 2), Math.round(p.cy - ih / 2));
      // v24 ink rows 2-22: the ink center is on cy.
      const value = ui.createWidget(ui.widget.TEXT_IMG, {
        ...textImgProps('fonts/v24', p.cx - 30, p.cy - 12, 60, ui.align.CENTER_H, {}),
        text: '',
      });
      this.updaters.push(() => {
        // Always the number, 0 too (operator, 2026-12-02: "there is NO number now, just the
        // moon").
        const v = Math.max(0, Math.round(get() || 0));
        value.setProperty(ui.prop.TEXT, '' + v);
        const k = Math.round((Math.min(100, v) * RING.steps) / 100);
        if (k > 0) lit.setProperty(ui.prop.SRC, `rings/${color}_${k}.png`);
        lit.setProperty(ui.prop.VISIBLE, k > 0);
      });
    };
    one('sleep', SLEEP, () => this.sleepScore(), showSleep);
    one('stress', STRESS, () => this.stressValue(), showStress);
  },

  // ---- data fields (5-10, 20-22, 27) ----

  // One data field: an icon in front of the value, the group centered on the field.
  buildSlot(slot, key) {
    const lv = NORMAL;
    const list = fieldsFor(slot);
    const f = list.find((x) => x.key === key) || list.find((x) => x.key === slot.def) || list[0];
    if (f.key === 'none') return; // "None": nothing; the edit frame still marks the field
    const color = this.color;
    const fontKey = KIND_FONT[slot.kind] || f.font;
    const fontDir = fontKey === 'st26' ? `fonts/st26_${color}` : `fonts/${fontKey}`;
    const has = FONT_HAS[fontKey];
    const [iw, ih] = f.icon === 'weather' ? [WEATHER_ICON.w, WEATHER_ICON.h] : ICON_SIZE[f.icon];
    const gap = f.icon === 'weather' ? 6 : ICON_GAP;
    const fh = FONT_H[fontKey];

    if (f.key === 'temphum') {
      this.buildTempHum(slot, f, lv);
      return;
    }

    const width = (t) => textWidth(fontKey, t, f.unit && has.includes('unit'));
    const g = groupGeo(iw, ih, gap, slot.cx, slot.cy, fh);
    // Start position from the demo value or the typical value. The weather IMG_LEVEL icon
    // stays there; plain image icons move later with the real value (IMG prop.X).
    const x0 = g.iconX(width(DEMO && DV[f.key] !== undefined ? DV[f.key] : f.typical || '0'));
    let icon;
    if (f.icon === 'weather') {
      // Weather condition icon; IMG_LEVEL levels start at 1 (level 1 = first image, 0 = nothing).
      icon = ui.createWidget(ui.widget.IMG_LEVEL, {
        x: x0 + O,
        y: g.iconY + O,
        image_array: range(29, (i) => `weather/${color}/${i}.png`),
        image_length: 29,
        ...(DEMO ? { level: DV.weatherIcon + 1 } : { type: DT.WEATHER_CURRENT }),
        show_level: lv,
      });
    } else {
      icon = img(`dicons/${f.icon}_${color}.png`, x0, g.iconY, lv);
    }
    const props = textImgProps(fontDir, g.valueCx - 70, g.valueY, 140, ui.align.CENTER_H, {
      level: lv,
      unit: f.unit && has.includes('unit'),
      dot: has.includes('dot'),
      neg: has.includes('neg'),
      inv: has.includes('inv'),
    });

    if (f.dt && !DEMO) {
      // No sensor for this value: bind the widget to the data type; the icon stays at the typical width.
      ui.createWidget(ui.widget.TEXT_IMG, { ...props, type: DT[f.dt] });
      return;
    }
    const value = ui.createWidget(ui.widget.TEXT_IMG, { ...props, text: '' });
    this.updaters.push(() => {
      let text = DEMO ? DV[f.key] : f.get ? f.get(this) : null;
      if (DEMO && f.key === 'week') text = '' + this.isoWeek();
      if (text === null || text === undefined) text = '';
      // An empty TEXT_IMG draws "0" on the watch: hide it instead (see buildSleepStress).
      value.setProperty(ui.prop.VISIBLE, text !== '');
      if (text) value.setProperty(ui.prop.TEXT, text);
      if (f.icon !== 'weather') icon.setProperty(ui.prop.X, g.iconX(text ? width(text) : 0) + O);
      if (DEMO && f.icon === 'weather') icon.setProperty(ui.prop.LEVEL, DV.weatherIcon + 1);
      if (f.key === 'sun' && !DEMO) icon.setProperty(ui.prop.SRC, `dicons/${this.sunIsSet ? 'sunset' : 'sunrise'}_${color}.png`);
    });
  },

  // Temperature + humidity: two widgets that meet at a fixed middle point (temperature
  // right-aligned, humidity left-aligned), so the pair stays together for any value.
  // Both have no sensor class: they bind to data types; the icon sits at the typical width.
  buildTempHum(slot, f, level) {
    const [iw, ih] = ICON_SIZE[f.icon];
    const tText = DEMO ? DV.weather : f.typical;
    const hText = DEMO ? DV.hum : f.typical2;
    const tw = textWidth('v24t', tText, true);
    const hw = textWidth('v24p', hText, true);
    const PAIR_GAP = 4;
    const vy = slot.cy - 13;
    const left = Math.round(slot.cx - (iw + ICON_GAP + tw + PAIR_GAP + hw) / 2);
    const mid = left + iw + ICON_GAP + tw + Math.round(PAIR_GAP / 2);
    img(`dicons/${f.icon}_${this.color}.png`, left, vy + Math.floor((26 - ih) / 2), level);
    const temp = textImgProps('fonts/v24t', mid - Math.round(PAIR_GAP / 2) - 80, vy, 80, ui.align.RIGHT,
      { unit: true, neg: true, inv: true, level });
    const hum = textImgProps('fonts/v24p', mid + Math.round(PAIR_GAP / 2), vy, 80, ui.align.LEFT,
      { unit: true, inv: true, level });
    if (DEMO) {
      ui.createWidget(ui.widget.TEXT_IMG, { ...temp, text: DV.weather });
      ui.createWidget(ui.widget.TEXT_IMG, { ...hum, text: DV.hum });
    } else {
      ui.createWidget(ui.widget.TEXT_IMG, { ...temp, type: DT[f.dt] });
      ui.createWidget(ui.widget.TEXT_IMG, { ...hum, type: DT[f.dt2] });
    }
  },
});
