# Watchface NotAvailable

A Zepp OS watch face for the Amazfit T-Rex 3 Pro (48mm). Read [README.md](./README.md) (what the face shows, install) and [docs/DEVELOPMENT.md](./docs/DEVELOPMENT.md) (the parts and their names, the tools, the simulator) before you change the face.

## Rules

- Run the tools from the repository root. They find `face/` next to `tools/`.
- Keep logs, previews and copies outside `face/`, in `$FACE_DEV` (default `~/.cache/zepp-watchface`). `zeus dev` watches every file in `face/` and rebuilds on each change.
- Change positions, sizes and defaults in [face/watchface/layout.js](./face/watchface/layout.js), not as fixed numbers in the tools. Do not edit `face/watchface/gen.js` or `face/assets/`: [tools/build_assets.py](./tools/build_assets.py) makes them.
- After a change to `layout.js`, the images or the icons, run `python3 -I tools/build_assets.py` and commit `face/assets/` with the change. The build must stay reproducible: after a build of a clean checkout, `git status --porcelain face` is empty.
- Do not change the option type ids in `index.js` (100001 to 100342: `*_TYPES` and `FIELDS`). The watch stores them, and a change resets the settings of the users.
- Use the names of the parts (R1-R8, the bars, the bezel) of [docs/DEVELOPMENT.md](./docs/DEVELOPMENT.md), "Names of the parts".
- The build reads only `tools/` (with the fonts in `tools/fonts/`) and `face/watchface/layout.js`. Do not add an image that is not drawn by code or rendered from a font with a free licence. Add each new third-party file to [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md).

## Review loop and the documentation page

[tools/doc_page.py](./tools/doc_page.py) makes the documentation page of the face: one HTML file with every part, setting, option list, tap zone and icon. The page is the source of truth of the functionality. Do not edit it by hand.

A change that you can see on the watch, and a change of what the face does (a tap, a setting, an option, a default), go through the [reviewing-face-changes](./.claude/skills/reviewing-face-changes/SKILL.md) skill: a "Before / after" tab on the page, then a stop for the maintainer.

The page can be published as a design artefact. The slug of the artefact is in the env variable `FACE_DOC_ARTIFACT`. If the variable is not set, make the page in `$FACE_DEV` and do not publish.

## Personal settings

- `.claude/settings.local.json` (gitignored): the `env` variables `FACE_DOC_ARTIFACT` and `FACE_DEV`.
- `CLAUDE.local.md` (gitignored): personal instructions, for example the install on your watch or a deploy skill.
