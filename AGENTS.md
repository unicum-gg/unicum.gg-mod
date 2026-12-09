# What this is

A World of Tanks client mod for [unicum.gg](https://unicum.gg): language flags and ratings next to player and clan names, on the client's own screens. Client 2.4.0.0 EU, Python 2.7 inside the game. Everything the mod shows comes from the unicum.gg API; the mod holds no game data of its own.

Read `README.md` for the feature table and setup, `CONTRIBUTING.md` for commits.

# Layout

- **`dev/mod_unicum_dev.py.in`**, the bootstrap. The only file the client loads, packaged once as a `.wotmod`. It watches `src/` and reloads the package in place. Changing it needs a client restart; nothing else in the repo does, except the resource files below.
- **`src/unicum/`**, everything reloadable.
  - `__init__.py`: `start()` / `stop()`. Builds the shared services and installs each surface.
  - `settings.py`: `settings.json`, the one source of truth for what is shown; every surface takes it and redraws on `on_change`. `settings_window.py` mirrors it into modsSettingsApi when that mod is installed, never as a dependency; `mods_list.py` adds the mod to modsListApi's menu the same way, and `tank_button.py` adds a button and menu to the hangar's vehicle menu through openwg_gameface (its Gameface files and layout declaration are in `res/`); `build.py` writes the vehicle's setup as the site's `setup` token, whose format lives in unicum-gg/unicum.gg `config-url.ts`.
  - `runtime/session.py`: the ownership registry, see [Hot reload](#hot-reload).
  - `api/`: the unicum.gg client. `resolve.py` (batched lookup), `entry.py` (one player or clan), `store.py` (disk cache), `scales.py` (rating colours), `http.py` (what counts as an answer).
  - Surfaces: `lobby.py` (contacts, profile title, skirmish room), `battle.py` (players panel, Tab, loading screen), `name_markers.py` (the vehicle markers above tanks), `modes.py` (which kind of battle, and whose ratings it shows), `auto_reload.py` (announces the player's reload in chat), `twitch.py` (the player's Twitch chat, read anonymously over IRC and shown in the battle chat), `twitch_badges.py` (the viewers' chat badges, downloaded into one flat resource folder so they draw without a restart), `game_link.py` (links the game to the player's unicum.gg account, in the game's own window or in their browser; the game's Wargaming web token is put in wargaming.net's address and in no address of ours), `twitch_send.py` (the battle chat's TO TWITCH receiver and `!t`, posting to the player's Twitch chat through unicum.gg), `twitch_panel.py` + `web/hangar/twitch_panel.js` (the garage's Twitch chat panel, run by the tank button's Gameface loader), `browser.py` + `web/stronghold/*.js` (the Stronghold detachment list, a web page), `room_sort.py` (saves the skirmish room's members order), `views.py` (loads the AS3 views and reloads them when their SWF changes).
  - `textures.py`: flag PNGs, as `img://` paths for Scaleform and data URIs for web pages.
  - `local_settings.py`: gitignored, points `API_BASE` at a local server.
- **`as3/`**, one AS3 view per app: `LobbyView.as` (made of `TitleHtml.as`, and `RoomTools.as` + `MembersSection.as` for the skirmish room's members sort and average) built into `unicum.lobby.swf`, `TeamNamesHtml.as` (with `VehicleMarkers.as`, the icon columns) into `unicum.battle.swf`. `markers/` is added to the client's `battleVehicleMarkersApp.swf` (`UnicumMarkersApp.as`, `MarkersBoot.as`) and built into `unicum.markers.classes.swf` (the marker subclasses), `NameMarkerView.as` into `unicum.markers.swf`; `stubs/` stands in for client classes at compile time only. One per app because a second view in an app's service layer destroys the first.
- **`tools/`**: `install_dev.py`, `build_as3.py`, `flags/` (Flagpack SVG to PNG), `selftest.py` + `checks/`.

# Commands

| Command | What it does |
|---|---|
| `python tools/install_dev.py --game "C:/Games/World_of_Tanks_EU"` | Installs the bootstrap, flag PNGs and SWFs into a client, and creates the folder the client draws rating badges into. Python 3. |
| `python tools/build_release.py --version x.y.z` | Builds one archive per mod into `dist/mods/` (entry `dev/mod_unicum_entry.py.in`, the package compiled with Python 2.7, and whatever `mods.SHIPS` gives that mod), then the zip a player downloads, `dist/unicum.gg_<version>_wot_<client>.zip`, carrying every mod that ships and openwg_gameface. `gg.unicum_<version>.wotmod` is the core and nothing else. Package resources must be read through `resources.py`, never `open()` beside `__file__`: inside a `.wotmod` they are only in the client's virtual tree. |
| `cd tools/flags && npm install && npm run build` | Rasterises the flags into `build/flags`. |
| `python tools/build_as3.py --game "C:/Games/World_of_Tanks_EU"` | Fetches Apache Royale and the client's `.swc` files into `build/as3`, compiles the SWFs and the patched `battleVehicleMarkersApp.swf` (from the client's own packages); `--install` copies them into the client, where a running client reloads them, except the patched app, which needs a restart. Needs Java 11+. |
| `python2.7 tools/selftest.py` | The test suite, Python 2.7, against fake client modules and a real API. Set `UNICUM_API_BASE` to test against another server than production. |
| `powershell -File tools/multilaunch/new_instance.ps1 -Name <worktree>` | Builds a second game directory under `C:/Games/wot-instances`, so this worktree gets a client of its own instead of taking over the one client. Junctions the 97 GB of `res`, copies only `mods` and `res_mods`: 393 MB. Then `install_dev.py --game <instance>`. |
| `powershell -File tools/multilaunch/launch.ps1 -Instance <dir>` | Starts that instance's client, releasing the two WGC locks that otherwise refuse a second one. Reports which `src/` its stub watches, because a client bound to the wrong worktree looks exactly like a mod that will not load. |

## One client per worktree

Several worktrees share one game install, and the installed bootstrap holds ONE
absolute `src/` path, so whoever ran `install_dev.py` last owns the client.
Worse, the priority stub is the loose one in `res_mods`, not the `.wotmod`, so
reinstalling only the archive silently leaves the client on someone else's
branch.

An instance directory fixes it for good. Measured on 2026-12-06: the engine
takes its root from WHERE THE EXE LIVES, not from the working directory, and a
`mklink /J` junction is enough for it to root itself at the junction's path. So
an instance launched through its own junctioned `win64/WorldOfTanks.exe` gets
its own `res_mods`, `mods`, `game.log`, `settings.json` and API cache, while
sharing the heavy data. Two clients then run side by side on two branches, each
with a log only its own agent reads.

What it does not solve: one Wargaming account holds one session, so a second
client signing in drops the first. A second instance wants a second account,
selected in WGC before launching.

Logs go to `game.log` in the game directory (not `python.log`), under loggers named `unicum.*`. Read it after every change: a reload that failed says so there and nowhere else.

# Hot reload

The whole design rests on one property: after `stop()`, every game function is back, by identity. So nothing takes ownership of anything directly. Every patch, callback, subscription, request and teardown goes through the `Session` handed to `install()`, and `Session.close()` gives it all back before the package is purged and reimported.

- **Patch with `session.patch(holder, name, build)`.** It restores what the owner's `__dict__` held, which is what makes classmethods and inherited methods come back right. A hook that survives a reload stacks under the next one and runs code whose module globals are gone; the log then says `LEAK`, and only a client restart clears it.
- **Never `BigWorld.callback` or `BigWorld.fetchURL` directly.** Use `session.callback` / `session.fetch`, which are gated on `session.alive`.
- **Share, don't duplicate, services.** One `Lookup`, one `FlagCache`, one `RatingScales` per start, passed to every surface. Two lookups once overwrote each other's disk store.
- **`start()` rolls back on failure**, so a half-installed load never orphans its patches.
- Saving a file mid-edit triggers a reload of a broken state. That is expected and recovers on the next save; do not "fix" the watcher.

# Rules learned the hard way

**Mark names at the presentation layer, never in a shared accessor.** A value used by several screens reaches plain-text fields too, and `<IMG>` markup then shows as characters. Each hook sits where the field is known to be rendered as `htmlText`:

- contacts: `ContactConverter.makeBaseUserProps`
- skirmish room: `StrongholdBattleRoom.as_setMembersS` **and** `as_updateRallyS` (going into battle redraws through the second one)
- battle: `VehicleInfoComponent.addVehicleInfo`, not `player_format.getRegionCode`, which also feeds the damage panel
- vehicle markers: `MarkersManager.createMarker`, swapping the client's marker symbol for our subclass of it
- profile title: `ProfileWindow.as_setInitDataS`, and only when `views.html_titles()` says the SWF made the title HTML

**The client's Python has no ctypes.** `import ctypes` raises `No module named
_ctypes`, and there is no `win32api` either, so no mod can call a single Win32
entry point in the client's own process. Measured on 2026-12-06 on 2.4.2.1,
from inside: what it does have is `subprocess`, `msvcrt`, `tempfile` and
`socket`, and a spawned child reaches named kernel objects normally. So
anything needing the operating system is a child process, not an FFI call.
`sys.argv` is `['']` there; `sys.executable` is the real binary.

**Leave a field untouched when there is nothing to add.** Some VOs type `region` as Object, and `''` is a cast error where `None` is not. Onslaught logs `incorrect cast value` for a string there but assigns it anyway, so flags still draw.

**The vehicle markers movie is its own world.** `battleVehicleMarkersApp.swf` is a separate movie, not the battle app, and the engine's canvas makes markers only from classes defined in it, calling into them natively: a marker that is not a real subclass of the client's marker symbol classes brings the client down. Those classes come from libraries the app loads after it starts, so a class extending them only verifies once they are in: ours load from `UnicumMarkersApp.onLibsLoadingComplete`, before the app registers with Python. `WG.doLog` rejects calls from mod code; report through an `ExternalInterface` callback Python logs. Images there load with a `Loader` and a path relative to `gui/flash` (`../maps/...`).

**Scaleform images must exist when the client starts.** `img://` resolves through ResMgr, indexed at boot. A URL is treated as a SWF export name and never fetched; a memory texture (`wg_addScaleformTexture`) draws only one image at a time.

**The GFx proxy is fragile.** It reads AS3 getters and `parent`, but interface-typed getters (`window`, `wrapper`) come back `None`. Walking the display tree down from the app root crashed the client with an access violation. Anything Python cannot reach goes through a small AS3 view instead (`as3/`).

**The Stronghold list is a React web page in CEF.** `WebBrowser.executeJavascript` is dead code; `loadURL('javascript:...')` works and the page answers through `console.log`, read from `onConsoleMessage`. Anything sent that way must not contain `%` or `#`, which is why scripts and payloads travel base64-encoded, and the JS must stay ASCII (`atob`). React reuses rows by changing their text and re-renders anything added, so the content script rescans on every mutation, prunes what no longer matches, writes only what differs, and never moves React's nodes (sorting uses CSS `order`). Its columns are addressed by position among the site's own cells, never by English titles.

**Network failure is not an answer.** A timeout, 403 or 5xx must not be cached as "unknown": that once blanked every flag. Only a 200 (or a 404 on a per-entity route) is an answer; failures back off and retry.

**Stale beats blank.** Cached answers are drawn however old while the refresh runs in the background.

# API

`GET /api/{region}/resolve?players=&clans=&tags=` (≤ 100 per kind) returns languages, flag codes, lifetime and 30-day ratings and win rates per player and clan; see the OpenAPI document at `/api/openapi.json` on the server. Absent means the server holds nothing; a 30-day win rate of `null` with recent battles means "not computed yet", so `Entry.rating()` falls back to lifetime. `GET /api/ratings/scales` gives the site's colour bands; each scale declares its unit, and callers say which unit their value is in. Flag codes are Flagpack codes (`GB-UKM`), not ISO.

Every request leaves named, `unicum.gg-mod/<region>/<version> (+https://unicum.gg) WoT/<client build>`, set once in `session.fetch` because that is the only place the mod's traffic passes through (`runtime/agent.py`). It is the shape the site uses for its own outbound requests (`bot-headers.ts` there), the Googlebot-style form a WAF reads, and it is what lets the API tell one version of the mod from the next instead of seeing an unnamed client. `BigWorld.fetchURL` sends nothing of its own: the headers the caller hands it are the whole request.

The API lives in [unicum-gg/unicum.gg](https://github.com/unicum-gg/unicum.gg). If the mod needs data no endpoint serves, the endpoint is added there first; the mod never scrapes the site.

# Conventions

- Keep files under ~400 lines. When one grows past that, split it into modules instead of letting it sprawl.
- No section divider comments (e.g. `# --- X ---`, `// ------`). Split the file instead.
- English only in code, comments and anything shown in the client.
- Python 2.7 in `src/` and `tools/checks/`, Python 3 in the other tools.
- Comments explain why, and keep the history of a decision when the obvious alternative was tried and failed.
- A change to a surface comes with a check in `tools/checks/`, and the suite passes before a commit.
- **A commit that changes nothing a player runs takes an emoji from `release.py`'s `TOOLING` set (👷 ✅ 💚 🚨 🔨), whatever it adds or fixes.** That set is the only thing that keeps a commit out of the player-facing changelog, because the type cannot: `add` and `improve` are both read by players. Judging it by path does NOT work, since `dev/` holds the entry point and `dev/descriptions/` the text a hub page shows, while `tools/flags` and `tools/badges` generate shipped images: both trees are half player-facing. So it is a declaration of intent, and it has been got wrong twice, once with `🚧 update` on a workflow and once with `✨ add` on a build script, each time announcing a repository change to players as a feature.
- **Every file of `src/` belongs to one mod, declared in `tools/mods.py`.** The mod is becoming a core plus one archive per mod, each with its own hub page, and the core is the condition of installing any of them: it carries the account link, the uploads, the settings window and the shared canvas. Direction is the rule `tools/checks/boundaries.py` enforces: a mod may take anything from the core, the core may take nothing from a mod, and mods may not see each other, because a player installs one archive without the others and a deferred import of a module that is not installed is an ImportError caught and retried forever. The crossings that exist are declared in `mods.DEBTS` and the check asserts that list exactly, so a new one fails the build and a paid one has to be deleted. The package stays ONE `unicum` namespace split across archives, measured in the live client on 2026-12-01 with two throwaway archives: the one shipping only `unicum_probe/extra.pyc` imported the package whose `__init__.pyc` came from the other, read a name out of it, and `ResMgr` listed the merged directory as `['__init__.pyc', 'extra.pyc']`. The same probe showed the archives are MOUNTED alphabetically but their `init()` run in an undefined order (the loader iterates a `set`), so the core comes up on first use, idempotently, whichever mod asks first. **A mod that is not finished says so in `mods.IN_DEVELOPMENT`**, and that status is the only thing that keeps it out of a release: the pack is built from `mods.shipped()`, `release_check.py` fails if an unfinished archive is in a release, the hub tools skip it, and `release.py` keeps a commit that only touches it out of the player notes. It is not the same fact as `hub=None`, which a finished mod can be waiting on, nor as `config.DISABLED_MODS`, which is one developer's machine; a mod in development may not carry a hub page, and `mods.py` asserts it. Everything else still applies to it: it is built one archive at a time so it can be tested as a player would receive it, it answers to the boundary check, and the developer install reads `src/` whole, so it keeps running here.
