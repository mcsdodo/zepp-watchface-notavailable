---
name: reviewing-face-changes
description: Use before you change anything that the maintainer sees on the watch face - a position, a size, a gap, a color, an image, a ring, a field - or anything that the face does - a tap zone, a setting, an option, a default - and for any request such as "move X up", "make the time bigger", "more room", "darker ticks", "a tap on X opens Y", "add an option to X". The maintainer reviews the change on a "Before / after" tab of the documentation page before it goes to the watch. Also use when the maintainer confirms ("ok", "keep it", "remove the tab") or rejects a change under review. Not for a code-only fix that does not change the look.
---

# Reviewing a change to the face

## Overview

The maintainer decides about a change from the documentation page, not from the watch. The page is the source of truth of the functionality: the "What you can change" table (each setting and option, with its default) and the "Interactions" section (each tap zone). A change that the maintainer sees, and a change of what the face does (a tap, a setting, an option, a default), go through one loop:

1. Change, rebuild, check with [tools/layout_check.py](../../../tools/layout_check.py).
2. Make the documentation page with a "Before / after" tab against the build that is on the watch. Publish it if the artefact variable is set.
3. Stop. Wait for the maintainer.
4. Confirmed: make the page again without the tab, then install. Rejected: revert.

## Settings

| Variable | What | If not set |
|---|---|---|
| `FACE_DEV` | The folder for logs, previews, the page and `installed.rev` (the commit that is on the watch). | `~/.cache/zepp-watchface` |
| `FACE_DOC_ARTIFACT` | The slug (UUID) of the design artefact that shows the documentation page. | Not set or empty: make the page in `$FACE_DEV` and do not publish (step 9). |

Set them in `.claude/settings.local.json` (gitignored), key `env`: copy [.claude/settings.local.json.example](../../settings.local.json.example). The personal facts of the maintainer (the watch, the accounts) are in `CLAUDE.local.md` (gitignored), if it exists. Its facts come before the general steps here.

## Steps

Run all commands from the repository root.

1. Run the setup check. Stop if it prints a `[missing]` line: give the line and its fix to the maintainer.
   ```sh
   python3 -I tools/check_setup.py --task build
   ```
   For step 7 (a `zeus build` of a copy) the task `zeus` must pass too.
2. Read the REF, the commit that is on the watch:
   - The first word of `$FACE_DEV/installed.rev`, if the file exists. [tools/deploy.py](../../../tools/deploy.py) writes it after each bridge install.
   - Else ask the maintainer which build is on the watch.
   - Else use the last release tag.
   - If the word ends in `+dirty`, the watch has uncommitted changes on top of that commit. Tell the maintainer.
   - REF must be the first commit of this repository or a later one. An older commit cannot draw the face.
3. Change the values in [face/watchface/layout.js](../../../face/watchface/layout.js), not fixed numbers in the tools.
   - A tap zone: add, change or remove its entry in `TAP_ZONES` only. `index.js`, the builder, the page and the checks read that list. Give `part` a name of the Names table in [docs/DEVELOPMENT.md](../../../docs/DEVELOPMENT.md).
   - A setting or an option: change [face/watchface/index.js](../../../face/watchface/index.js) (`FIELDS`, `LISTS`, `*_TYPES`). Do not change a type id: the watch stores it. If a part gets or loses a setting, update `SETTINGS`, `SET_TYPES` and `PART_FUNCS` in [tools/doc_page.py](../../../tools/doc_page.py). Read its header comment first.
4. Rebuild the images:
   ```sh
   python3 -I tools/build_assets.py
   ```
5. Run the checks:
   ```sh
   python3 -I tools/layout_check.py
   ```
   - With `installed.rev`, the first line is `[info] REF = ...`. Without a REF there is no part 5 (parts that moved since REF): give the REF with `--ref REF`. A REF that is not a commit of this repository gives `[info] REF ... not in this repository, no compare`.
   - Fix each `[FAIL]` line before you continue.
   - Compare the gaps in part 4 with the REF lines. Tell the maintainer each gap that got smaller by more than 3 px.
   - The time check covers every hour (00-23) and the widest side texts. The renders show only 10:09.
   - Part 7 checks the tap zones. A `[note]` line names each zone that nobody checked on a watch yet.
6. Look at the render yourself: `python3 -I tools/render_preview.py face/assets/common.r face "$FACE_DEV/face.png"`. Look at 3x crops of the places that changed.
7. If `index.js` changed, build a copy to check that it compiles: `zeus build` in a copy of `face/` under `$FACE_DEV`, never in `face/`.
8. Commit by path. Read `git status` first, and do not use `git commit -a`. Write "Not confirmed by the maintainer yet" in the commit body.
9. Make the page with the tab:
   ```sh
   python3 -I tools/doc_page.py "$FACE_DEV/face-doc.html" --compare REF --note '<b>R7:</b> ...'
   ```
   - `--note` says on the tab what the change is. The rest of the page describes the face as it is: no dates, no "was" values.
   - The tab has a "Functionality" table: each option, default and tap zone that changed. Read it before you go on. It must list exactly the functional changes of the request, and nothing else. A tap zone is invisible on the watch, so the "Tap zones" pictures and this table are the only way the maintainer sees it.
   - Do not name the face in prose on the page or in `--note`: write "the watch face".
   - If `FACE_DOC_ARTIFACT` is set and not empty: copy the page to the session scratchpad (the publish tool attaches only files from folders that the session can read). Call `get_artifact` with the slug immediately before `publish_files`: another session can publish too. Call `publish_files` with the slug, `base_version` from `get_artifact`, and the file as `index.html`.
   - If `FACE_DOC_ARTIFACT` is not set or empty: do not call `get_artifact` or `publish_files`, and do not make a new artefact. Tell the maintainer the path of the page.
10. Give the maintainer the page (the artefact link with `#compare`, or the file path), the gaps that got smaller, and the tightest place. Stop. Do not install.

## When the maintainer answers

| Answer | Do |
|---|---|
| A new change ("a bit more", "move X too") | Steps 3-10 again. REF stays the same: the watch did not change |
| Confirmed ("ok", "keep it", "remove the tab", or an install request) | Make the page without `--compare` (publish it if the variable is set). Then install with the [deploying-watchface](../deploying-watchface/SKILL.md) skill. If the change added or moved a tap zone, ask the maintainer to try the tap on the watch |
| The maintainer reports that a tap works on the watch ("the alarm tap opens alarms") | Set `checked: true` on that zone in `TAP_ZONES`, commit, make the page without the tab. The zone leaves "Not verified yet" |
| Rejected | `git revert` the commits of the change. Rebuild, make the page without the tab |

## Rules

- One "before" for the whole review: the watch build. Do not compare against the previous round.
- Do not install a change under review, unless the maintainer asks for it. An install request is a confirmation.
- The simulator can show the watch build at the same time: run `zeus dev` from a copy of REF under `$FACE_DEV` (`git archive REF face | tar -x -C "$FACE_DEV/ref"`), not from `face/`, because `zeus dev` rebuilds on each change in its folder.
- The tab is only a review tool. The page has no tab when no review is open.
