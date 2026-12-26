# unicum.gg Statistics: Player Ratings & Language Flags for WoT

Every player's rating and the languages their clan speaks, from unicum.gg, on the screens where you actually need them: the players panel, the Tab screen, the loading screen, above the tanks, the battle results, your contacts, the skirmish room and the Stronghold detachment list.

**In battle**

- Each player's rating badge and language flags in the players panel, beside the vehicle icon, outside the row so no name is cut shorter.
- The same on the Tab screen and on the loading screen, with each team's average rating after the team's name.
- Rating and flags by the names above vehicles in the 3D world.
- Five ratings to choose from: WN7, WN8 and WNx, which unicum.gg computes from per-vehicle records, plus PR and WTR, which are Wargaming's own career figures. Over the last 30 days or the whole career.
- A win rate badge and a battle count badge beside the rating, each with its own period.
- Career figures, or what that player has done on the tank they brought in the mode being played, or both: the career at rest and the tank while Alt is held.
- Per battle mode, choose whose figures you see: both teams, allies only, enemies only, or nobody. Random, Ranked, Onslaught, Stronghold, Frontline, training rooms and anything else, each on its own.
- Per screen, choose whether the figures are always on or only while Alt is held.

**Battle results**

- Both teams' ratings and flags in two columns beside the tables, outside the rows, with each team's average on its header line.
- A REPLAY tab that plays the battle back as moving dots on the map, with a clock and the dead marked. It is fetched from unicum.gg, so it fills itself in about a minute after the battle ends.

**In the garage**

- Flags, and the figures if you want them, pinned to the right of every row of your contacts list, with the names re-laid-out so nothing runs underneath.
- Flags and figures after the player's name in any profile window.
- In the skirmish detachment room: each member's rating in the room's own Rating column, their flags in a column beside it, and the detachment's average next to the title.
- In the Stronghold window: each clan's flags on its detachment row, and the detachment list's Rating column rewritten to the rating you chose, made sortable with the site's own arrow.

**What it needs**

- The unicum.gg core, which ships inside this archive. No account, no sign-in: every lookup is anonymous.
- A third-party Gameface library for two screens only, the random battle's Tab screen and the battle results. Without it those two are left untouched and everything else works.
- One client restart on the first start, which the mod asks for itself.

**Honest limits**

- Nothing is computed in your client and nothing hidden is read. Every figure is what unicum.gg answers for a public account id or clan tag; a player the site has never seen simply shows no badge.
- PR and WTR are single career numbers from Wargaming, so they have no 30-day value.
- WN ratings per vehicle exist for random battles only, because their scales are built on random battles. Elsewhere you get a win rate on the tank instead.
- Wargaming publishes no per-vehicle statistics for Frontline, Onslaught, Steel Hunter or the current Ranked format, so "on the tank" there is the vehicle's whole record, drawn quieter to say so.
- In the skirmish room and on the Stronghold detachment list the Rating column is taken over rather than added, so Wargaming's personal rating is replaced there.
- The first paint of a battle has no badges: the rows are drawn at once and the answers arrive over the network a fraction of a second later.

**What it sends**

- To unicum.gg: the public account ids and clan tags of the players on your screen, batched, to get their ratings and languages back. No token, no account of yours, no headers.
- Only if you ask for figures on the tank: account id and vehicle id pairs, with the mode being played.
- Nothing else. Answers are cached on your disk for a week so a game start draws before the network answers.
- Setting a screen to "Nothing", or a mode to "Nobody", stops that screen asking at all.
- The unicum.gg core ships inside this archive and is not optional. The core does send the battles this client plays, your vehicle setups (which tanks your garage holds, how each is equipped, and your marks of excellence) and the replay file the client already wrote, which is what puts them on your unicum.gg page. When: a battle's result and its replay file once the battle is over and you are back in the garage, your tank setups while you are in the garage, and nothing at all while you are in a battle.
- None of that happens until you link an account and turn it on yourself: linking alone sends nothing. The mod offers the link when you are in the garage without one, and you can close it; everything this archive installs works without it. Each of the three is off until you enable it, from the single box on the link screen (which turns all three on at once) or its own box in the mod's settings, under What this mod sends, kept per account and not per computer. The replays ride with the battles: turning the replays on turns the battles on too, and turning the battles off takes the replays with them. Nothing of a kind leaves your client until you turn it on; unticking it stops everything of that kind not yet gone, the rest of a replay already going out included, but cannot recall what the site already has.

**Fair play**

Public statistics only: nothing about enemy positions, reload timers, or anything the game hides from you.

**More from unicum.gg**

- [The full pack](https://wgmods.net/7928/)
- [Twitch](https://wgmods.net/8266/)
- [Reload Announcer](https://wgmods.net/8264/)
- [Detachment Sort](https://wgmods.net/8267/)
- [Player names on Minimap](https://wgmods.net/8311/)

Links
[Website](https://unicum.gg)
[Discord](https://discord.gg/Hqbfb8YPbU)
[Source code](https://github.com/unicum-gg/unicum.gg-mod)
[Support the project](https://unicum.gg/support)

## Installation

1. Unzip the archive into your World of Tanks folder. Everything it holds goes into mods/{client}/.
2. Start the game. The first start restarts it once, to register what it draws.

Settings: the unicum.gg tab in the game's own settings window, under Statistics.
