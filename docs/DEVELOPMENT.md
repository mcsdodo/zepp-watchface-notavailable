# Development

This file is for people who change the face. [README.md](../README.md) has what the face shows, the settings and the install steps.

## Set up for development

### Steps from a fresh clone

Linux or macOS, with Python 3.10 (see below). Run these commands from an empty folder:

```sh
git clone https://github.com/mcsdodo/zepp-watchface-notavailable.git
cd zepp-watchface-notavailable
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r tools/requirements.txt
(cd face && npm ci)
python3 -I tools/check_setup.py
```

- The tools run with `python3 -I`, which ignores the user site-packages (`pip install --user`). So install the Python packages in a venv (`.venv/` is gitignored) or system-wide. In a new terminal, activate the venv again: `. .venv/bin/activate`.
- [tools/requirements.txt](../tools/requirements.txt) pins Pillow 9.0.1: that version made the committed images. Other Pillow versions draw some glyphs a little differently, and the build then changes 6 to 14 images. Pillow 9.0.1 has wheels for Python 3.7 to 3.10, so make the venv with Python 3.10. If `python3` is a newer version, use `python3.10 -m venv .venv` (for example from pyenv or uv).
- `npm ci` installs the Zeus CLI of [face/package-lock.json](../face/package-lock.json) into `face/node_modules/`. It does not change the lock file. Do not use `npm install`: it can change the lock file, and then the deploy tool sees uncommitted changes.
- For an install on a watch, also log in once, in a terminal: `cd face && npx zeus login`. See "Install on a watch" below. Until you log in, the setup check of all tasks ends with exit code 1 and a `[missing] zeus login` line. `--task build` and `--task zeus` do not need the login.

### What each task needs

| Task | Needs | Setup check |
|---|---|---|
| Make the images, run the checks, make the documentation page | Python 3.10, Pillow 9.0.1, numpy, git, Node.js. fontTools only for [make_mdi_subset.py](../tools/make_mdi_subset.py). | `--task build` |
| Build with Zeus, run the simulator (`zeus build`, `zeus dev`) | Node.js 22 or later with npm (the `engines` field of the Zeus CLI), `npm ci` in `face/`. For `zeus dev` also the Zepp OS Simulator (see "Simulator"). | `--task zeus` |
| Install on a watch | Linux or macOS for [deploy.py](../tools/deploy.py): the bridge needs a pseudo-terminal (on Windows, use WSL or the QR code of `npx zeus preview`). The Zeus parts, a `zeus login` with the same Zepp account as the Zepp App on the phone, the Zepp App with Developer Mode on. With the bridge: Bridge on in Developer Mode. | `--task watch`, with `--bridge` also the bridge room |
| Publish the documentation page (optional) | `FACE_DOC_ARTIFACT` (see "Settings"). Without it, the review skill makes the page in `$FACE_DEV` only. | shown in each task |

### The setup check

```sh
python3 -I tools/check_setup.py              # all tasks
python3 -I tools/check_setup.py --task build # or zeus, watch, all
python3 -I tools/check_setup.py --task watch --bridge
```

- Each line starts with `[ok]`, `[missing]` or `[optional]`. A `[missing]` line ends with `fix:` and the command or step that fixes it.
- The exit code is 0 when the task has every part it needs. An `[optional]` line does not change the exit code.
- `--bridge` opens the bridge room once, reads the list of clients and ends the session. It does not connect and does not install. With `--bridge`, a room with no phone app is a `[missing]` line.
- The check never prints the login or the account.

### Settings

The tools and the skills read two environment variables. Both are optional.

| Variable | What | If not set |
|---|---|---|
| `FACE_DEV` | The folder for logs, previews, the documentation page, watch screenshots and `installed.rev` (the commit that is on the watch). Use an absolute path: the skills use the value in shell commands as it is, with no `~` expansion. The setup check prints `[missing]` for a path that is not absolute, and for the placeholder of the example file. | Not set or empty: `~/.cache/zepp-watchface` |
| `FACE_DOC_ARTIFACT` | The slug (UUID) of the design artefact that shows the documentation page. Only for a maintainer who publishes the page. | Empty or not set: the review skill makes the page in `$FACE_DEV` and does not publish it. |

- In a shell, `export` them.
- For Claude Code, copy [.claude/settings.local.json.example](../.claude/settings.local.json.example) to `.claude/settings.local.json` (gitignored) and fill in the values. Claude Code sets the `env` values for its commands. JSON has no comments, so the meaning of each key is in the table above.
- Personal instructions (for example your watch, your accounts, your simulator computer) go in `CLAUDE.local.md` at the repository root (gitignored). Claude Code reads it together with [CLAUDE.md](../CLAUDE.md).

## Install on a watch

[tools/deploy.py](../tools/deploy.py) installs `face/` of this repository through the Developer Bridge, with checks first. If the bridge fails, it prints a QR code. Run it from the repository root:

```sh
python3 -I tools/check_setup.py --task watch
python3 -I tools/deploy.py --check   # the checks, then the bridge room; no install
python3 -I tools/deploy.py           # install
```

- The checks: the zeus login, `DEMO = false` in [layout.js](../face/watchface/layout.js), and no uncommitted changes in `face/` or `tools/` (the build uses the working tree; `--allow-dirty` installs them on purpose).
- The tool opens the bridge room only when the checks pass. Until you log in with `zeus login`, `--check` ends with exit code 1 at the `[FAIL] zeus is not logged in` line. It does not check the bridge room then.
- The install counts only when the terminal or the bridge relay says `Install watchface result: success.`. Then the tool writes `$FACE_DEV/installed.rev` and takes a watch screenshot. A QR code install does not write `installed.rev`: nothing tells the tool that you scanned the code.
- Options: `--client NAME` (more than one phone in the room), `--qr` (QR code only), `--no-qr`, `--screenshot` (a screenshot only, no install), `--device NAME` (default `Amazfit T-Rex 3 Pro (48mm)`), `--log SECONDS` (below).
- `--log SECONDS`: install, then keep the bridge session open for SECONDS. The tool records the watch log of the face to `$FACE_DEV/watchlog-<time>.txt` (also after a SIGTERM during the log). To take a screenshot during the log, create the file `$FACE_DEV/shot-now` (`touch "$FACE_DEV/shot-now"`). At the end the tool ends the session with the bridge command `exit`.
- If the CLI does not end 20 s after `exit`, the tool closes the terminal of the CLI. The CLI then gets SIGHUP and ends. That is not a clean end: the phone can leave the bridge room. Run `python3 -I tools/deploy.py --check` before the next install.
- Logs go to `$FACE_DEV`: `bridge-*.log` (the terminal), `bridge-ws-*.log` (the relay messages), `preview-*.log`, `watch-*.png`.
- The [deploying-watchface](../.claude/skills/deploying-watchface/SKILL.md) skill explains each line of the output and what to do.

How the bridge works: the zeus CLI, the Zepp App and the simulator each connect out to a Zepp cloud relay. The relay puts the clients of one Zepp account in one room. It is not a network link between your computer and the phone. So `zeus login` and the Zepp App must use the same account. The relay host has more than one address, and each address has its own room. The tool tries each address until it finds the phone.

The zeus login:

- `cd face && npx zeus login` opens a browser. On a computer with no browser, use `npx zeus login --no-browser`: it prints a login URL. After the login, the browser goes to a `http://localhost:<port>/login/callback?...` URL. If that page does not open, copy the full URL and paste it in the terminal.
- The login page takes an email and a password only. If your Zepp account uses Google or Apple sign-in, first bind an email and set a password for the account:
  1. On a computer, open <https://user.huami.com/privacy2/#/bindEmail> in a browser.
  2. Log in with Google or Apple.
  3. Bind an email address to the account.
  4. Set a password.

  Then use that email and password in `zeus login` and in the simulator. The source is the Zepp OS FAQ "third-party login": the [Chinese page](https://github.com/zepp-health/zeppos-docs/blob/main/i18n/zh-cn/docusaurus-plugin-content-docs/current/guides/faq/third-party-login.md) has these steps. The [English page](https://github.com/zepp-health/zeppos-docs/blob/main/docs/guides/faq/third-party-login.md) gives a different way: bind the email in the Zepp App, log out of the app, then set a password with "Forgot password" on the login page.

## Folders

| Folder | What | Edit by hand? |
|---|---|---|
| [face/](../face/) | The Zeus project: [app.json](../face/app.json), [app.js](../face/app.js), [watchface/](../face/watchface/) (code and layout), `assets/common.r/` (all images, committed). `face/` installs as it is, with no build step. | Code yes, `assets/` no |
| [tools/](../tools/) | Python scripts that make `face/assets/common.r/`, check the layout, and draw the face offline. | Yes |
| [tools/fonts/](../tools/fonts/) | The Oxanium font and the MDI subset font. The build reads only these fonts. | No, see below |
| [docs/images/](./images/) | The README images. | No, run [tools/readme_images.py](../tools/readme_images.py) |

## How it fits together

```text
tools/fonts/ (Oxanium, MDI subset)
   |  tools/build_assets.py   digits and labels from Oxanium, weather icons from MDI,
   |                          battery, colon and status glyphs, week numbers, moon phases,
   |                          data icons (tools/icons.py), edit frames and previews,
   v                          cover and icon (tools/render_preview.py)
face/assets/common.r/   +   face/watchface/layout.js + index.js + gen.js (generated)
   |
   |  cd face && npx zeus dev       -> Zepp OS Simulator (live reload)
   |  cd face && npx zeus preview   -> QR code -> Zepp App, Developer Mode -> watch
   v  cd face && npx zeus build     -> dist/*.zab
```

- [face/watchface/layout.js](../face/watchface/layout.js) holds every position, size, default, edit box and tap zone, and the `DEMO` switch. The builder, the preview and the checks read it too.
- [face/watchface/index.js](../face/watchface/index.js) holds the face code: edit groups, widgets, sensors, and the option lists (`FIELDS`, `LISTS`, `*_TYPES`).
- `face/watchface/gen.js` is generated by the builder (tick and arc positions, ink boxes of the date images). Do not edit it.
- [tools/face_draw.py](../tools/face_draw.py) holds the drawing rules of the ticks, arcs, panels and glyphs. [tools/icons.py](../tools/icons.py) draws the data icons.

## Tools

Run all commands from the repository root. The tools find `face/` next to `tools/`.

| Job | Command |
|---|---|
| Make all images again (it deletes `face/assets/common.r/` first) | `python3 -I tools/build_assets.py` |
| Check the edit boxes, gaps, rings and tap zones | `python3 -I tools/layout_check.py [--ref REF]` |
| Draw the face offline | `python3 -I tools/render_preview.py face/assets/common.r face OUT.png [color] [S\|M]` |
| Make the documentation page (one HTML file) | `python3 -I tools/doc_page.py OUT.html [--compare REF [--note HTML]]` |
| Make the README images | `python3 -I tools/readme_images.py` |
| Make the MDI subset font again | `python3 -I tools/make_mdi_subset.py MDI_DIR APACHE_TXT` (read its docstring) |
| Check the setup for a task | `python3 -I tools/check_setup.py [--task build\|zeus\|watch\|all] [--bridge]` |
| Install on a watch (bridge, QR code fallback) | `python3 -I tools/deploy.py [--check] [--screenshot] [--log SECONDS] [--qr]` |

What each tool needs (Python 3, from the imports of the scripts):

| Tool | Needs |
|---|---|
| `build_assets.py`, `render_preview.py`, `readme_images.py` | Pillow |
| `layout_check.py` | Pillow, numpy |
| `doc_page.py` | Pillow, Node.js. It draws the labels of its images with DejaVu Sans when the system has it, else with the default font of Pillow. |
| `make_mdi_subset.py` | fontTools |
| `check_setup.py` | Python 3 only |
| `deploy.py` (with `bridge.py`, `wshook.js`) | Linux or macOS, git, Node.js 22 or later, `npm ci` in `face/`, a zeus login |

To install the Python packages: see "Set up for development".

- After a change to `layout.js`, run `build_assets.py` once: the cover image is a render of the face.
- After a change to the images or icons, run `build_assets.py` and commit `face/assets/` with the change.
- The build is reproducible: a build of a clean checkout gives the same `face/assets/` as the commit. Check it with `git status --porcelain face` after the build. This needs Pillow 9.0.1 ([tools/requirements.txt](../tools/requirements.txt)): `check_setup.py --task build` checks the version.
- `layout_check.py` compares the gaps with the build of commit REF. Without `--ref`, it reads the first word of `$FACE_DEV/installed.rev` (default folder `~/.cache/zepp-watchface`). If there is no REF, or REF is not a commit of this repository, it skips the compare and does the other checks.
- `doc_page.py --compare REF` adds a "Before / after" tab against commit REF. It draws "before" with the tools of that commit. REF must be the first commit of this repository or a later one.
- `doc_page.py` reads the option lists from `index.js` with `node`.
- Keep logs and preview output outside `face/`: `zeus dev` watches every file in `face/` and rebuilds on each change. A good place is `$FACE_DEV`.

The documentation page is the full reference of the face: every part, setting, option list, tap zone and icon, with images from the build. [.claude/skills/reviewing-face-changes/SKILL.md](../.claude/skills/reviewing-face-changes/SKILL.md) is the review loop for a change that you can see on the watch.

## Names of the parts

Use these names in issues, commits and docs. The rows R1-R8 go from top to bottom. A field in a row has its position after the row: R3-left, R3-mid, R3-right. The parts around the rows are bars with a direction, and the bezel. The numbers in brackets are the element numbers of the documentation page.

| Name | Parts | What you can change |
|---|---|---|
| R1 top panel | weather field (5) in its trapezoid panel | data |
| R2 upper corners | R2-left (6), R2-right (7) | data |
| R3 upper row | R3-left (8), R3-mid (9), R3-right (10) | data |
| R4 time | hours, colon, minutes (11) | size S or M (S2) |
| R5 date | line 1: day and month (12); line 2: week number (13), weekday (14), moon phase (15); R5-left: alarm glyph (16); R5-right: phone glyph (17) | on/off: week number (S3), moon phase (S4); the other parts are fixed |
| R6 lower row | R6-left (20), R6-mid (21), R6-right (22) | data |
| R7 lower corners | R7-left: sleep ring (24); R7-right: stress ring (26); each ring has its value in it and its icon at the outer side | on/off (S7, S8) |
| R8 bottom panel | steps field (27) in its trapezoid panel | data |
| top bar | daylight ticks (3), sunrise and sunset glyphs (4) | fixed |
| left bar | battery (18) and its icon; a tap opens the battery app | fixed |
| right bar | weekly PAI (19) and its icon; a tap opens the PAI app | fixed |
| bezel | second dashes (1), seconds pointer (2) | fixed |

- data = you select what the field shows (S6); on/off = show or hide only; fixed = no setting.
- The accent color (S1) is for the full face, not for one row. Its edit box is under the battery icon.
- "Bar" is the name of a part. "Arc" and "tick" tell the shape: the left and right bars are thick arcs, the top bar is ticks. The R7 rings are not bars.
- The code uses older ids: `r2a`-`r2c` are R3, `r5a`-`r5c` are R6, `tl`/`tr` are R2, `wx` is R1, `stp` is R8, `ARCS` are the left and right bars, `BARS.day` is the top bar, `RING` and `SLEEP`/`STRESS` are the R7 rings.
- `NAMES` and `PART` in [tools/doc_page.py](../tools/doc_page.py) hold the same names for the documentation page. `TAP_ZONES` in `layout.js` uses them in `part`. If you change a name, change both.

## Edit groups

- Edit ids: 101 accent color, 102 time size, 103 week number, 104 moon phase, 111-120 the ten fields, 121 sleep ring, 122 stress ring.
- The option type ids (100001 to 100342, in `*_TYPES` and `FIELDS` of `index.js`) are stored on the watch. Do not change them: a change resets the settings of the users.
- Each group has the images `edit/<pre>_frame_on.png` (selected), `edit/<pre>_frame_off.png`, and one preview `edit/<pre>_<option key>.png` for each option. `build_assets.py` makes them.
- The face creates every group on every build. A group that is created only for some choices does not show in edit mode (simulator).
- "None" (type 100299): the field draws nothing. In edit mode its frame still marks it.

## Images

- Tick bars: one image for each tick and accent color (`ticks/<bar>/<color>_<i>.png`), and one in full accent for the last lit tick (`..._<i>e.png`). The dim ticks are in the background.
- Side arcs: one image for each 5 % step (`arcs/<arc>_<color>_<k>.png`), all the size of the arc box. The dim track is in the background.
- The face moves `IMG` widgets only. The field values are `TEXT_IMG` widgets centered on a fixed point; the icon moves with the value width. The day number is two digit images, so that the centered date line can move. `prop.X` and `prop.Y` on `TEXT_IMG` and `IMG_LEVEL` are not proven.
- Status glyphs: the alarm glyph is drawn dim, and an `IMG_STATUS` of type `CLOCK` draws the accent glyph over it. The phone glyph is drawn in the accent color, and an `IMG_STATUS` of type `DISCONNECT` draws the red glyph with a slash over it. The cut-outs of the glyphs are opaque black, so the status image hides the glyph under it.
- `render_preview.py` draws the face with the rules of `index.js`. Keep the two in sync. Use `jround()` in Python where `index.js` uses `Math.round` (JavaScript rounds .5 up, the Python `round()` rounds to even).

## Simulator

The Zepp OS Simulator is a desktop app (Windows, macOS, Linux): <https://docs.zepp.com/docs/guides/tools/simulator/download/>.

1. Start the simulator. Log in, download the "T-Rex 3 Pro (48mm)" device image and start it.
2. In `face/`: `npm ci`, then `npx zeus login` once (see "Install on a watch" for a computer with no browser).
3. In `face/`: `npx zeus dev`. Select "Amazfit T-Rex 3 Pro (48mm)". Each saved file starts a rebuild and a refresh.

If the code is on another computer than the simulator (for example a Linux VM and a Windows PC), use an SSH reverse tunnel to the simulator port 7650. The simulator does not accept LAN connections on that port. On the simulator computer, keep this open (`USER` and `CODE_HOST`: your login and the address of the computer with the code):

```sh
ssh -R 7650:127.0.0.1:7650 USER@CODE_HOST
```

On the computer with the code, run one `zeus dev` only, and write its log outside `face/`. On Linux, `script` keeps a copy of the terminal:

```sh
cd face
LOG="${FACE_DEV:-$HOME/.cache/zepp-watchface}"; mkdir -p "$LOG"
script -qfc './node_modules/.bin/zeus dev -t "Amazfit T-Rex 3 Pro (48mm)"' "$LOG/zeus-dev.log"
```

`python3 -I tools/deploy.py --check` shows if the tunnel port 7650 is open on the computer with the code. The Developer Bridge is a different link: in this setup it did not reach the simulator.

Facts:

- `zeus status` can say `simulator connect status: disconnected` when the link works. Trust the `zeus dev` output.
- `zeus dev` can replace `face/.gitignore` with its own template. Check `git status` after a `zeus dev` run.
- Keys of the simulator (the "Device Simulator" window must have the focus): Home = HOME, Enter = SELECT, arrow keys = UP and DOWN, End = SHORTCUT, the mouse wheel = the crown. BACK is `Backspace` on Windows (`delete` on a Mac). `Backspace` leaves edit mode.
- The simulator mocks only some sensors. Set `DEMO = true` in `layout.js` to show fixed sample values in the fields, bars, rings and the top bar. Set `DEMO = false` before an install on a watch.
- The simulator has no barometer and no system apps, so altitude, air pressure and the tap zones need a real watch.

## Zepp OS pitfalls (new API, `@zos/ui`)

- `TEXT_IMG` needs an explicit `h`. Without `h` the widget can draw nothing. `textImgProps()` sets `h` from `FONT_H`.
- Every field icon needs an `ICON_SIZE` entry in `layout.js`. A missing entry throws in `buildSlot`. Each build part runs in its own guard and logs `face: build <part> failed: <error>` to the simulator Console.
- `ui.widget.TEXT_IMG`, `ui.widget.IMG_TIME` and `ui.data_type` exist in a new-API watch face, although `@zeppos/device-types` 4.0.0 does not list them.
- An empty `TEXT_IMG` draws "0" on the watch. A value with no data is hidden, not emptied.
- `IMG_TIME` is not drawn in edit mode. The face draws four digit images there.
