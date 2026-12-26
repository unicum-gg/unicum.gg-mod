# unicum.gg Discord Presence: Show What You Are Playing

Puts what you are doing in World of Tanks on your Discord profile, by itself. In a battle it shows your tank, the map and the mode, with the score, your damage and assist, your kills and your health as they change; in the garage it shows the tank you are sitting in. You choose what it shows, and it reads nothing the game hides.

**What it does**

- In a battle, a Rich Presence card with your tank, the map and the mode, and a line that keeps up with the battle: the score, your damage and assist (the combined figure players chase), your kills and your remaining health.
- A timer counting up from the start of the battle. Hiding a field does not restart it, so turning your tank off mid-battle leaves the clock where it was.
- In the garage, the tank you are on, and whether you are in a platoon or searching for a battle.
- One switch per field, so you choose exactly what shows: tank, map, mode, score, kills, damage, health and platoon.
- The card also carries a fixed "View on unicum.gg" button linking to the site. It is always there and is not one of the switches.
- Nothing automated, nothing drawn in the game: it only writes to the Discord app already running on your computer.

**What it needs**

- The unicum.gg core, which ships inside this archive.
- The Discord desktop app running on the same computer. No account to set up and no login through the mod: it talks to the app that is already open, and if Discord is not running there is simply no card.

**Settings**

A switch, "Discord presence", and one switch per field (tank, map, mode, score, kills, damage, health, platoon). It also follows the pack-wide unicum.gg switch: turn the whole mod off and the card goes dark like every other surface.

**Honest limits**

- It shows your own battle and your own garage, and nothing about anyone else. It reads no other vehicle.
- It shows only what the game already gives you about your own vehicle: the score, your damage and assist, your kills, your health. It reveals nothing the game hides, no enemy positions and no reload timers.
- It writes to the local Discord app only. If Discord is closed there is no card, and the game is untouched either way.
- It changes nothing in the game and draws nothing on screen.

**What it sends**

- To Discord, on your own computer: the fields you chose to show, handed to the Discord app over its own local connection. Through this feature it goes nowhere else and to no server of ours: no account, no lookup, no telemetry. (The "View on unicum.gg" button is a plain link Discord draws; following it is your click, in your browser.)
- The unicum.gg core ships inside this archive and is not optional. The core does send the battles this client plays, your vehicle setups (which tanks your garage holds, how each is equipped, and your marks of excellence) and the replay file the client already wrote, which is what puts them on your unicum.gg page. When: a battle's result and its replay file once the battle is over and you are back in the garage, your tank setups while you are in the garage, and nothing at all while you are in a battle.
- None of that happens until you link an account and turn it on yourself: linking alone sends nothing. The mod offers the link when you are in the garage without one, and you can close it; everything this archive installs works without it. Each of the three is off until you enable it, from the single box on the link screen (which turns all three on at once) or its own box in the mod's settings, under What this mod sends, kept per account and not per computer. The replays ride with the battles: turning the replays on turns the battles on too, and turning the battles off takes the replays with them. Nothing of a kind leaves your client until you turn it on; unticking it stops everything of that kind not yet gone, the rest of a replay already going out included, but cannot recall what the site already has.

**Fair play**

It reads only what the game already shows you about your own vehicle and writes it to your own Discord. It reads nothing the game hides and automates nothing.

**More from unicum.gg**

- [The full pack](https://wgmods.net/7928/)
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
2. Start the game, with Discord open on the same computer.
3. Your Discord profile shows what you are playing. To choose what it shows, open the unicum.gg settings, Discord, and turn fields on or off.

Settings: the unicum.gg tab in the game's own settings window, under Discord.
