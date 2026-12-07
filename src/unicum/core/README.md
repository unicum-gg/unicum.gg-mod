# unicum.gg: In-Battle Stats, Ratings & Twitch for WoT

Player ratings and language flags across the game, straight from unicum.gg, and your Twitch chat in battle and in the garage.

**In battle**

- Each player's rating (WN7, WN8 or WNx, overall or last 30 days) and the flags of the languages their clan speaks: in the players panel, the Tab screen, the loading screen and by the names above vehicles.
- Team averages on the Tab and loading screens.
- Per battle mode, choose whose ratings you see: allies, enemies, or both.
- Optionally, per screen: show ratings only while Alt is held.
- Optionally (off by default), announce your own reload in the team chat after a shot, as F8 does.

**Battle results**

- Both teams' ratings and language flags beside the results table, outside the rows, so no name is cut shorter.
- Each team's average rating on its header line.

**In the garage**

- Ratings and flags in the contacts list, profile windows, skirmish rooms and the Stronghold detachment list.
- A unicum.gg button in the vehicle menu: the tank's page, its marks, history and videos, your current build.
- A unicum.gg card under the mission cards to link your account, and a Twitch chat panel you can move, resize, fold or close.

**Twitch (for streamers)**

- Your Twitch chat, with its badges, in the battle chat and in the garage panel.
- Write in your Twitch chat from the game: the battle chat's TO TWITCH channel (Tab), a message starting with !t, or the garage panel.

**What the mod sends, and to whom**

- To unicum.gg: the account ids and clan tags of the players on your screen, to get their ratings and languages, and your nickname, to find the Twitch channel linked to it.
- The battles this client plays, the replay file the game already wrote for each one, and how you have set your tanks up: equipment, directives, crew skills, field modifications, ammunition and consumables, for every vehicle in your garage. That is what fills your own unicum.gg page, and it is how the mod stays free with no ads. There is no switch for it: it is the exchange. What you can turn off is the showing, not the sending - Hide my battles from my page for any linked account, Hide my loadouts from my page for supporters - which keeps them counting towards what the site can say about a tank while taking your name off them.
- One short-lived token, to prove whose those uploads are. The game mints it, it is good for seconds and for one use, and the mod sends it to unicum.gg, which spends it at Wargaming's own gateway to confirm which account this client plays on. It is not a password, it signs nobody in anywhere, and nothing else is done with it.
- Linking your account (Connect) is a separate thing and optional. It opens your own browser and signs you in with the game's Wargaming web sign-in; that token goes from the game to Wargaming only. The game then keeps a random key in mods/configs/unicum/account.json, which only lets it see which account it is linked to and write in your own Twitch chat.
- The Twitch chat is read anonymously from Twitch. Messages you write go through unicum.gg with the Twitch permission you granted, which you can revoke in your Twitch settings.
- If you have the Mod Error Reporter installed, this mod hands it the errors it catches, so they reach its dashboard. Without it, nothing is sent and nothing changes.

**Fair play**

Public statistics and your own reload only: nothing about enemy positions, reload timers or anything the game hides.

**More from unicum.gg**

- [Statistics](https://wgmods.net/8265/)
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
2. Start the game. The first start restarts it once, to register the folders it draws into.

Settings: the unicum.gg tab in the game's own settings window.

Optional: modsListApi adds the mod to its menu.
