# Releasing

How a change reaches players, and what a mod needs before it can. Read this
first: it front-loads the requirements this repo otherwise discovers at build
time, or not at all.

## Before anything

- `git pull` this repo **and** the site repo (`unicum.gg`). A stale checkout has
  sent whole sessions sideways.
- Decide what is shipping. `IN_DEVELOPMENT` in `tools/mods.py` is the one status a
  release obeys: a mod named there reaches no player (left out of the pack,
  refused by the release check, skipped by the hub tools, kept out of the player
  notes). A mod **graduates** by leaving that set, and a mod that is not ready
  **joins** it.

## Shipping a mod (or graduating it from development)

Before the build will let a mod out, it needs:

1. **`README.md`** — its hub page and `meta.xml` description. The build fails
   without it (`description()` in `tools/build_mods.py`); its first paragraph is
   the portal summary.
2. **`README.ru.md`** — the Russian hub listing. Not yet a hard gate (statistics
   and twitch still lack one), but expected: `selftest` prints a note listing
   every shipped mod missing it. Write it to match the **final** English, and do
   not forget it.
3. **A settled hub title** — `Mod.title` in `tools/mods.py`. A working title is
   fine while in development; settle it before shipping, since it is the name a
   player reads.
4. Both READMEs are **public text**: the author writes or approves them, and they
   are never shipped unseen.

Then `selftest` green, build green.

## Cutting a release

1. Merge the change to `main`. Feature PRs are **rebase**-merged (commits kept
   linear); only the release PR is **squashed** (`🔖 release X.Y.Z (#NN)`).
2. `release-pr.yml` keeps the release PR (`release/next`). Never hand-write one.
3. Merging that release PR runs `release.yml`: it builds on the live client's
   files, checks it, tags `vX.Y.Z`, and attaches the archives to a GitHub release.
4. The site's download button serves the newest release automatically, so cutting
   a newer version moves players onto it with no site change.

## Publishing to wgmods (manual)

The GitHub release does not reach the hub by itself.

- The pack is page `7928`; each standalone mod has its own page (statistics 8265,
  twitch 8266, reload 8264, skirmish 8267, minimap 8311).
- A new mod needs a new hub page before it has an id to reference; a page with no
  approved version is a 404 to the public.
- Publish with `tools/publish_hub.py`. The session is short-lived and local, never
  a CI secret.

## A mod's page on the site

Only once its hub page has an **approved** version (the catalogue shows a mod only
when the hub approves it).

- Add a `ModEntry` to `apps/web/src/services/mod/catalog.ts` (key, title, hub id,
  features, screenshots).
- Add the **English** i18n keys under its block in
  `apps/web/src/locales/en/app/mods/detail/page.json`; the translation CI fills
  the other 35. Never run `translate` yourself.
- New site copy is the author's, like the READMEs.

## The player-notes gap

A mod graduating from development ships code whose commits were suppressed from
the notes while it was in development. Add a changelog line for its **debut** by
hand, or players get the feature with no note.
