---
name: deploying-watchface
description: Use when the maintainer asks to deploy, install, push or "put on the watch" the watch face, asks for the QR code, asks to install "through the bridge" or "without the QR", asks for a watch screenshot or the watch log, or when zeus bridge says "No connectable online App or Simulator." or zeus preview stops at "Which device would you like to preview?". Also use to check if the phone bridge or the simulator tunnel (port 7650) is up.
---

# Deploying the watch face

## Overview

One tool does the checks, the install through the Developer Bridge, the QR code fallback, a watch screenshot and the watch log: [tools/deploy.py](../../../tools/deploy.py). The bridge code is in [tools/bridge.py](../../../tools/bridge.py). Do not drive `zeus bridge` or `zeus preview` by hand: both are interactive and fail without a terminal.

The tool installs `face/` of this repository. Run it from the repository root.

**The facts of the maintainer** (the watch, the Zepp account, the name of the phone client, the simulator computer) are in `CLAUDE.local.md` at the repository root, if the file exists. Read it first. Its facts come before the general steps here. Never copy them into a tracked file.

| Setting | Default | What |
|---|---|---|
| `FACE_DEV` | `~/.cache/zepp-watchface` | The logs, the watch screenshots, the QR log, the watch log and `installed.rev` |

**The bridge is not a network link between this computer and the phone.** The zeus CLI, the Zepp App and the simulator each connect out to a Zepp cloud relay. The relay puts the clients of one Zepp account in one room. The CLI sees only its own room. "No connectable online App or Simulator." means: the room has no phone app and no simulator. It is not a network fault.

## Steps

1. Run the setup check. Stop if it prints a `[missing]` line: give the line and its fix to the maintainer.
   ```sh
   python3 -I tools/check_setup.py --task watch
   ```
   The tool is [tools/check_setup.py](../../../tools/check_setup.py).
2. Run the checks of the tool. They install nothing:
   ```sh
   python3 -I tools/deploy.py --check
   ```
3. Read each `[FAIL]` line and do what the table below says. Stop at a failed check.
4. An install needs the maintainer's yes. A deploy request is a yes. If the room has a phone app, install:
   ```sh
   python3 -I tools/deploy.py
   ```
   With more than one phone or tablet in the room, add `--client NAME` (the name from step 2).
5. If the tool wrote a watch screenshot, look at it with the Read tool. Tell the maintainer what it shows.
6. If the bridge failed, the tool prints a QR code. Give it to the maintainer as in "QR code" below.

Other modes:

| Mode | Command | What |
|---|---|---|
| QR code only | `--qr` | No bridge |
| No fallback | `--no-qr` | Exit code 2 if the bridge fails |
| Screenshot only | `--screenshot` | Connect, take a screenshot to `$FACE_DEV/watch-<time>.png`, no install |
| Watch log | `--log SECONDS` | Install, then record the watch log (below) |
| Uncommitted changes | `--allow-dirty` | Install the working tree on purpose (the maintainer decides) |
| Another watch | `--device NAME` | The device name of `zeus preview -t` (default `Amazfit T-Rex 3 Pro (48mm)`) |

## The watch log (`--log`)

The bridge shows the log of the face only for a face that it installed in the same session. So `--log SECONDS` installs first, then keeps the session open for SECONDS.

1. Do steps 1 to 3 of "Steps" above: the setup check, `--check`, and the `[FAIL]` lines. `--log` installs the committed face first, so it needs the maintainer's yes for an install. If the request was only for the log, ask for that yes first.
2. Start it in the background (the Bash tool with `run_in_background`). A tool timeout ends the tool before the log is saved. The install alone can take up to 300 s.
   ```sh
   python3 -I tools/deploy.py --log 180
   ```
3. While it runs, ask the maintainer to use the face on the watch. For a screenshot at a given moment, create the trigger file. The tool takes the screenshot and deletes the file:
   ```sh
   touch "${FACE_DEV:-$HOME/.cache/zepp-watchface}/shot-now"
   ```
4. At the end, the tool writes `$FACE_DEV/watchlog-<time>.txt` (the terminal text and the relay messages) and the screenshots `$FACE_DEV/watch-<time>-<n>.png`. Read them.
   - A SIGTERM during the log also writes the watchlog file (the log until the stop).
   - A SIGTERM before the install result writes no watchlog file. Then read `$FACE_DEV/bridge-<time>.log` (the terminal) and `$FACE_DEV/bridge-ws-<time>.log` (the relay messages).

The tool ends each bridge session with the bridge command `exit`. Never kill the bridge process or the tool: a killed CLI made the phone leave the room. If you must stop the tool, send it SIGTERM (it then sends `exit` too). If the CLI does not end 20 s after `exit`, the tool closes the terminal of the CLI. The CLI then gets SIGHUP and ends. That is not a clean end: the phone can leave the bridge room.

## What the output means

| Line | Meaning | Action |
|---|---|---|
| `[FAIL] no local zeus CLI` | `npm ci` was not done in `face/` | Run `cd face && npm ci`. It does not change `package-lock.json` |
| `[FAIL] zeus is not logged in` | No CLI login | The maintainer logs in once, in a terminal: `cd face && npx zeus login`. See "Facts" for the login with no browser |
| `[FAIL] DEMO = true` | The watch would show sample values | Tell the maintainer. Set `DEMO = false` in [face/watchface/layout.js](../../../face/watchface/layout.js) only if they agree |
| `[FAIL] uncommitted changes in face/ or tools/` | The build uses the working tree. Another session can have work in progress there | Do not install. Ask the maintainer: commit, or `--allow-dirty` to install the changes on purpose |
| `[FAIL] FACE_DEV ... is the placeholder of the example file or not an absolute path` | `FACE_DEV` has the placeholder of `.claude/settings.local.json.example`, or a path that is not absolute | Ask the maintainer to set `FACE_DEV` to an absolute path in `.claude/settings.local.json`, for example `$HOME/.cache/zepp-watchface` written out in full |
| `[FAIL] git status failed` | The folder is not a git checkout | Clone the repository with git |
| `[note] the bridge room is not checked` | A check above failed, so the tool did not open the bridge room | Fix the `[FAIL]` lines first, then run `--check` again |
| `[note] simulator port 127.0.0.1:7650: closed` | Only `zeus dev` needs it | Nothing for a watch install |
| `name='CLI' ... (this CLI)` and nothing else, then `[FAIL] no phone app and no simulator in the room, on all addresses of the relay. ...` | The relay works, but the phone app is not in the room of this account. Not a network fault | Ask the maintainer for the account ID in the Zepp App (Profile). Compare it with the userID of the `[ok] zeus login` line. Different IDs: the maintainer runs `zeus logout`, then `zeus login` with the account of the app (in `face/`, in a terminal). Same IDs: turn Bridge off and on in Developer Mode. Then run `--check` again |
| `name='simulator' type=debug` | The simulator bridge is in the room | A `simulator` client gets a dev build, not the watch. The tool does not choose it unless you give `--client simulator`. The 7650 tunnel is a different link (`zeus dev`) |
| `[FAIL] cannot choose a client` | More than one phone client | Run again with `--client NAME` |
| `name='<phone app>' type=debug status=online` | The phone app is in the room | Install |
| `[info] no phone in the room of ..., next relay address` | Normal. The relay host has more than one address, and each has its own room for the same account. DNS gives the CLI a random address. The tool tries each address | Nothing |
| `[FAIL] connect: 1006: Client already bound` | Another `zeus bridge` session is connected to the phone | Wait for its install to end, then run again |
| `[ok] installed on the watch through '<phone app>': "Install watchface result: success."` | The relay confirmed the install. The tool wrote `installed.rev` | Look at the screenshot |
| `[FAIL] install: ...` | No success message in 300 s, or an error | Quote the `[relay]` lines and the log paths to the maintainer |
| `[note] zeus bridge did not end ... The tool closed its terminal: the CLI got SIGHUP ...` | The CLI did not end after `exit`, for example because it was still busy with an install. The tool closed the terminal of the CLI, and the CLI got SIGHUP. The phone can leave the bridge room | Tell the maintainer. Read the bridge log. Run `--check` before the next install |

## QR code

- Paste the QR lines in a code block.
- Give the expiry time. A QR code is valid for 7 days.
- Tell the maintainer where to scan: Zepp App, Profile, the watch, Developer Mode, scan. A phone camera app does not work.
- A QR code install does not write `installed.rev`: nothing tells the tool that the maintainer scanned the code.

## Facts

- `zeus login --no-browser` reads the callback address from stdin, so it fails as a `!` command in Claude Code. Run it in a pseudo-terminal in the background, give the maintainer the login URL, and type the callback address that they paste. Each run has a new localhost port: an older URL does not work.
- The `zeus login` page takes an email and a password only. A Zepp account with Google or Apple sign-in needs a bound email and a password first ([docs/DEVELOPMENT.md](../../../docs/DEVELOPMENT.md), "Install on a watch").
- `zeus preview` needs `-t "Amazfit T-Rex 3 Pro (48mm)"`, the device name. The [face/app.json](../../../face/app.json) target `common` is not a valid `-t` value. Without a valid `-t`, the device prompt crashes when stdin is not a terminal.
- Bridge `install --device amazfittrex3pro48mm` builds for the watch only. The CLI compares names without non-alphanumerics, so the token needs no quotes.
- An install takes about 80 s: about 20 s for the checks, the relay, the connect and the build, then about 60 s until the relay says "Install watchface result: success.".
- After an install that the relay confirmed, the tool writes the commit to `$FACE_DEV/installed.rev` (`<commit>[+dirty] <time>`). The [reviewing-face-changes](../reviewing-face-changes/SKILL.md) skill and [tools/layout_check.py](../../../tools/layout_check.py) use it as "before".
- `screenshot` writes a 480 x 480 PNG of the watch screen (Zepp OS 2.0 or later). The tool moves it to `$FACE_DEV/watch-<time>.png`.
- Logs go to `$FACE_DEV`: `bridge-*.log` (the terminal), `bridge-ws-*.log` (the raw relay messages), `preview-*.log`. Never write logs into `face/`: `zeus dev` rebuilds on every file there.
- The bridge command `exit` ends the CLI with `process.exit(0)` (zeus-cli 1.10.3, `modules/bridge.js`). The bridge has no `disconnect` command. Its commands: `connect`, `install`, `uninstall`, `screenshot`, `clear`, `exit`.
- [tools/wshook.js](../../../tools/wshook.js) logs the relay messages through `node --require`. Do not edit `face/node_modules/`.
- The simulator tunnel: if the simulator runs on another computer, an SSH reverse tunnel carries its port 7650 to this computer ([docs/DEVELOPMENT.md](../../../docs/DEVELOPMENT.md), "Simulator"). `--check` shows if the port is open here.
