# Watchface NotAvailable

A Zepp OS watch face for the Amazfit T-Rex 3 Pro (48mm). Read [README.md](./README.md) (what the face shows, install) and [docs/DEVELOPMENT.md](./docs/DEVELOPMENT.md) (the parts and their names, the tools, the simulator) before you change the face.

## Rules

- Run the tools from the repository root. They find `face/` next to `tools/`.
- Before a task, run `python3 -I tools/check_setup.py --task build|zeus|watch`. If it prints a `[missing]` line, stop and give its fix to the maintainer. [docs/DEVELOPMENT.md](./docs/DEVELOPMENT.md), "Set up for development", has the steps.
- Keep logs, previews and copies outside `face/`, in `$FACE_DEV` (default `~/.cache/zepp-watchface`). `zeus dev` watches every file in `face/` and rebuilds on each change.
- Change positions, sizes and defaults in [face/watchface/layout.js](./face/watchface/layout.js), not as fixed numbers in the tools. Do not edit `face/watchface/gen.js` or `face/assets/`: [tools/build_assets.py](./tools/build_assets.py) makes them.
- After a change to `layout.js`, the images or the icons, run `python3 -I tools/build_assets.py` and commit `face/assets/` with the change. The build must stay reproducible: after a build of a clean checkout, `git status --porcelain face` is empty. Use Pillow 12.3.0 ([tools/requirements.txt](./tools/requirements.txt)): another version changes some images.
- Do not change the option type ids in `index.js` (100001 to 100342: `*_TYPES` and `FIELDS`). The watch stores them, and a change resets the settings of the users.
- Use the names of the parts (R1-R8, the bars, the bezel) of [docs/DEVELOPMENT.md](./docs/DEVELOPMENT.md), "Names of the parts".
- The build reads only `tools/` (with the fonts in `tools/fonts/`) and `face/watchface/layout.js`. Do not add an image that is not drawn by code or rendered from a font with a free licence. Add each new third-party file to [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md).

## Review loop and the documentation page

[tools/doc_page.py](./tools/doc_page.py) makes the documentation page of the face: one HTML file with every part, setting, option list, tap zone and icon. The page is the source of truth of the functionality. Do not edit it by hand.

A change that you can see on the watch, and a change of what the face does (a tap, a setting, an option, a default), go through the [reviewing-face-changes](./.claude/skills/reviewing-face-changes/SKILL.md) skill: a "Before / after" tab on the page, then a stop for the maintainer.

The page can be published as a design artefact. The slug of the artefact is in the env variable `FACE_DOC_ARTIFACT`. If the variable is not set or empty, make the page in `$FACE_DEV` and do not publish.

Rules for the page:

- Do not name the face in prose on the page: write "the watch face". The name is only in the title and the heading of the page (the same text as `appName` in `face/app.json`).
- The page describes the face as it is: no dates and no "was" values. A change under review goes on the "Before / after" tab only.

## Install on a watch

Use the [deploying-watchface](./.claude/skills/deploying-watchface/SKILL.md) skill. It runs [tools/deploy.py](./tools/deploy.py): the checks, the install through the Developer Bridge, the QR code fallback, a watch screenshot, and the watch log (`--log`). An install needs the maintainer's yes. An install request is a yes.

## Git

- Commit by path; do not use `git commit -a`. Use Conventional Commit subjects.
- The maintainer decides when to push. Do not push without the maintainer's yes.
- Push release tags by name only (`git push origin vX.Y.Z`). Never use `--tags` or `--follow-tags`, and do not set `push.followTags`: a local tag must not go to GitHub by accident.
- Do not run `gh release create`, `gh repo edit` or other `gh` commands that change GitHub without the maintainer's yes.
- Do not commit `.claude/settings.local.json` or `CLAUDE.local.md`.

## Personal settings

- `.claude/settings.local.json` (gitignored): the `env` variables `FACE_DOC_ARTIFACT` and `FACE_DEV`. Copy [.claude/settings.local.json.example](./.claude/settings.local.json.example); [docs/DEVELOPMENT.md](./docs/DEVELOPMENT.md), "Settings", says what each key does.
- `CLAUDE.local.md` (gitignored): the personal facts of the maintainer, for example the watch, the accounts, the simulator computer and its addresses. If the file exists, its facts come before the general steps of the skills. Never copy them into a tracked file.
