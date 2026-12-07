# Watchface NotAvailable

A watch face for the Amazfit T-Rex 3 Pro (48mm), on Zepp OS (API level 2.1). Black background, one accent color, a large time, and ten data fields that you select on the watch.

![The watch face in orange: time 10:09, the date, ten data fields, the battery bar at the left, the PAI bar at the right, sleep and stress rings at the bottom](https://raw.githubusercontent.com/mcsdodo/zepp-watchface-notavailable/main/docs/images/cover.png)

## What the face shows

From top to bottom:

- **Top bar:** daylight ticks. The lit part goes from sunrise to now. Sunrise and sunset glyphs are at its two ends.
- **Top panel:** one data field (default: the weather icon and the current temperature).
- **Upper corners and upper row:** five data fields (defaults: min and max temperature, air pressure, altitude, next sunrise or sunset).
- **Time:** hours in white, minutes in the accent color. Two sizes.
- **Date:** day and month, then the week number, the weekday and the moon phase. At the left, an alarm glyph (accent color when an alarm is set). At the right, a phone glyph (red with a slash when the phone is disconnected).
- **Lower row:** three data fields (defaults: distance, floors, calories).
- **Lower corners:** a sleep score ring and a stress ring, each with its value.
- **Bottom panel:** one data field (default: steps).
- **Left bar:** battery level. **Right bar:** weekly PAI, full at 100.
- **Bezel:** one dash for each second, and a white seconds pointer.

The always-on display shows the time and the two date lines only.

| Small time, ice | Temperature and humidity, red | Week number, moon and rings off, olive | Always-on display |
|---|---|---|---|
| ![The face in ice blue with the small time](https://raw.githubusercontent.com/mcsdodo/zepp-watchface-notavailable/main/docs/images/ice-small-time.png) | ![The face in red with temperature and humidity side by side in the lower middle field](https://raw.githubusercontent.com/mcsdodo/zepp-watchface-notavailable/main/docs/images/red-temp-humidity.png) | ![The face in olive with no week number, no moon phase and no sleep and stress rings](https://raw.githubusercontent.com/mcsdodo/zepp-watchface-notavailable/main/docs/images/olive-options-off.png) | ![The always-on display: grey time and date on black](https://raw.githubusercontent.com/mcsdodo/zepp-watchface-notavailable/main/docs/images/nardo-aod.png) |

The images are renders of the face with sample values, made by [tools/readme_images.py](./tools/readme_images.py).

## Settings

Long-press the face to open edit mode. Then tap a box and select an option.

| Setting | Options | Default |
|---|---|---|
| Accent color (a hidden box under the battery icon) | orange, red, ice, olive, nardo | orange |
| Time size | Time S, Time M | Time M |
| Week number | Week no. on, Week no. off | on |
| Moon phase | Moon on, Moon off | on |
| Sleep ring, stress ring | Sleep / Stress, None | Sleep / Stress |
| Top panel field | Calories, Heart rate, PAI, Week number, Floors, UV index, Min temp, Max temp, Altitude, Air pressure, Steps, Weather | Weather |
| Upper corner fields | Humidity, Distance, Calories, Heart rate, PAI, Week number, Floors, UV index, Min temp, Max temp, None | Min temp, Max temp |
| Upper and lower row fields | Humidity, Sunrise/Sunset, Alarm, Distance, Calories, Heart rate, PAI, Week number, Floors, UV index, Min temp, Max temp, Altitude, Air pressure, Steps, None. The middle fields also have Temp + humidity. | Air pressure, Altitude, Sunrise/Sunset; Distance, Floors, Calories |
| Bottom panel field | Distance, Calories, Heart rate, PAI, Week number, Floors, UV index, Altitude, Air pressure, Steps | Steps |

Each field shows an icon in front of its value. The face has no text labels.

## Taps

| Tap on | Opens |
|---|---|
| The alarm glyph (left of the date) | The alarm app |
| The left bar | The battery app |
| The right bar | The PAI app (not checked on a watch yet) |

The tap zones work on the normal screen only, not on the always-on display and not in edit mode.

## Install

You need a Zepp developer account, the Zepp App on your phone with Developer Mode on, Node.js 22 or later, and the Zeus CLI (in `face/package.json`).

```sh
cd face
npm ci
npx zeus login
npx zeus preview -t "Amazfit T-Rex 3 Pro (48mm)"
```

Scan the QR code in the Zepp App: Profile, your watch, Developer Mode. The `-t` value is the device name. Without `-t`, the CLI asks for the device.

You can also install with the Developer Bridge (`npx zeus bridge`, then `connect` and `install`). See the [Zepp OS docs](https://docs.zepp.com/docs/guides/faq/developer-bridge-mode/). [tools/deploy.py](./tools/deploy.py) does this with checks first: [docs/DEVELOPMENT.md](./docs/DEVELOPMENT.md#install-on-a-watch), "Install on a watch".

## Build

The images in `face/assets/common.r/` are committed, so `face/` installs as it is. To make them again after a change, first do the setup steps in [docs/DEVELOPMENT.md](./docs/DEVELOPMENT.md) ("Steps from a fresh clone"). Then, with the venv active (`. .venv/bin/activate`), run:

```sh
python3 -I tools/build_assets.py
cd face && npx zeus build
```

`build_assets.py` needs Python 3.10 or later with Pillow 12.3.0 ([tools/requirements.txt](./tools/requirements.txt)): another Pillow version changes some images. The checks need numpy (`tools/layout_check.py`), and the documentation page needs Node.js (`tools/doc_page.py`). [docs/DEVELOPMENT.md](./docs/DEVELOPMENT.md) has the setup steps from a fresh clone, the setup check (`tools/check_setup.py`), the names of the parts, the tools, the simulator setup and the known pitfalls.

## Credits and licence

- Inspired by [novvember/amazfit-watchfaces](https://github.com/novvember/amazfit-watchfaces).
- The code is under the MIT licence: [LICENSE](./LICENSE).
- Digits and labels: the [Oxanium](https://github.com/sevmeyer/oxanium) font, SIL Open Font License 1.1.
- Weather icons and the Bluetooth rune: [Material Design Icons](https://pictogrammers.com/), Apache License 2.0.
- Details: [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md).
