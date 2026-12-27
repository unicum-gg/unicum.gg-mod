# unicum.gg Player names on Minimap: Who, Not Just What

The minimap writes the vehicle under each blip and nothing else. This lets you choose what it writes instead: the vehicle as the game has always written it, the player's name, or both together. Calling out who is pushing a flank wants the name of the person, not the model of their tank.

**What it does**

- Adds a choice of minimap label: the vehicle, the player, or the vehicle with the player in brackets, written as "Conqueror (_Winnie)".
- Applies everywhere the minimap draws a vehicle: the first time it appears, every respawn, and each time one is spotted again.
- Takes effect immediately when you change it, including in the middle of a battle. Without that, a tank sitting still in the open would keep its old label for the rest of the game.
- Uses the name the client itself shows, through the client's own call. That keeps the game's handling of bots, of players with no name, and of whatever it decides to show in a replay, rather than reading the raw name and showing something the game had chosen to hide.
- Starts behind the extended info key, the way the rest of the mod's battle surfaces can be put: "Minimap labels: when" chooses between **Always** and **While Alt is held**.

**What it needs**

- The unicum.gg core, which ships inside this archive.

**Settings**

Two dropdowns. **Minimap labels**, with three choices: **Vehicle**, **Player**, **Vehicle and player**. And **Minimap labels: when**, with two: **Always**, or **While Alt is held**.

It starts on **Player**, **While Alt is held**: hold Alt in your first battle and the names are there, and the minimap is the game's own the rest of the time. A minimap is small and read in a glance, which is why the names wait for the key rather than sit on it. Set it to **Always** if you would rather have them up the whole time.

**Honest limits**

- It only ever replaces a label the game was going to write anyway. If you have turned minimap labels off in the game's own settings, the client never asks for a label and this stays silent: it cannot put names on a minimap that was meant to stay bare.
- It changes the text and nothing else. The blips, their shapes, their colours, their positions and the minimap itself are the client's, untouched.
- It reads nothing the game hides. The name it writes is the one the client was already prepared to show for that vehicle.
- Long names make long labels. A minimap is small, and "Vehicle and player" writes the most of the three.

**What it sends**

- Nothing. This mod reads a name the client already has and writes it back on the minimap. It makes no request of its own.
- The unicum.gg core ships inside this archive. Once your account is linked, the core puts the battles this client plays, their replay files and your vehicle setups on your unicum.gg page, after each battle and in the garage, never during a battle. You link it with Create session in the garage (the game's own Wargaming sign-in); each of the three can be turned off in the mod's settings, per account.

**Fair play**

It rewrites a label the game had already decided to draw, using the name the game had already decided to show. It reveals nothing the game hides.

**More from unicum.gg**

- [The full pack](https://wgmods.net/7928/)
- [Statistics](https://wgmods.net/8265/)
- [Twitch](https://wgmods.net/8266/)
- [Reload Announcer](https://wgmods.net/8264/)
- [Detachment Sort](https://wgmods.net/8267/)

Links
[Website](https://unicum.gg)
[Discord](https://discord.gg/Hqbfb8YPbU)
[Source code](https://github.com/unicum-gg/unicum.gg-mod)
[Support the project](https://unicum.gg/support)

## Installation

1. Unzip the archive into your World of Tanks folder. Everything it holds goes into mods/{client}/.
2. Start the game.
3. Hold **Alt** in battle: the player names are on the minimap. The unicum.gg settings change what is written and whether it waits for the key.

Settings: the unicum.gg tab in the game's own settings window.
