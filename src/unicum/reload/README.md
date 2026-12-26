# unicum.gg Reload Announcer: Press F8 For You

Tells your team you are reloading, by itself, with the game's own message. After the shot that starts a reload it sends the exact chat command F8 sends, and it stays quiet when the game would refuse it anyway.

**What it does**

- Sends the game's own "Reloading!" command to your team after a shot that starts a reload. The text, the seconds left and the shells in your magazine are the client's own: this only chooses when to send.
- With a single-shot gun, after every shot. With a clip or an autoloader, only after the shot that empties the magazine, which is far less talking.
- Also after you change shell type, and after you reload a partial clip on purpose, because those are deliberate acts your team is better off knowing about.
- Never spams: the game refuses the same chat command twice within five seconds, so a reload shorter than that is never announced, and neither is anything within five seconds of the last one.
- Silent while you watch a replay, and once your vehicle is destroyed.

**What it needs**

- The unicum.gg core, which ships inside this archive.

**Settings**

One dropdown, "Announce reloading", with three choices: **Never**, **Every gun**, **Autoloaders only**.

Installed on its own, from this page, it starts on **Every gun**: the announcer is what you came for, so it announces every reload from your first battle. Set it to **Never** to silence it, or to **Autoloaders only** for magazine guns alone. (Installed as part of the unicum.gg pack it starts on **Never** instead, since there it is one surface among several and nobody asked for their team chat to be written in.)

**Honest limits**

- It announces your own reload and nothing else. It reads nothing about other vehicles and says nothing about them.
- It does not change, shorten or translate the message. Your team sees exactly what F8 produces.
- "Autoloaders only" really means magazine guns: ordinary clip guns count too, not autoloaders alone.
- A shell swap and a manual clip reload are announced on both "on" settings, including "Autoloaders only", and including on a single-shot gun whose ordinary shots you chose not to announce. Only "Never" silences everything.
- Fast-firing guns will announce much less often than they reload, because of the game's own five-second limit.
- It never predicts a reload, it observes one. A key press the game ignores brings no reload and is silently dropped.
- It adds no key binding and replaces nothing: F8 and the radial menu keep working exactly as before. It draws nothing on screen, has no panel and no timer, and does nothing at all in the garage.

**What it sends**

- Over the network, exactly one thing, and only while announcing is on: the game's own "Reloading!" chat command, through the game's own chat, to your own team. On its own it is on from the start (see Settings); in the pack it waits until you turn it on.
- Nothing to unicum.gg. No account, no lookup, no upload, no telemetry. This is one of the few parts of the mod that asks the site for nothing at all.
- The unicum.gg core ships inside this archive and is not optional. The core does send the battles this client plays, your vehicle setups (which tanks your garage holds, how each is equipped, and your marks of excellence) and the replay file the client already wrote, which is what puts them on your unicum.gg page. When: a battle's result and its replay file once the battle is over and you are back in the garage, your tank setups while you are in the garage, and nothing at all while you are in a battle.
- None of that happens until you link an account and turn it on yourself: linking alone sends nothing. The mod offers the link when you are in the garage without one, and you can close it; everything this archive installs works without it. Each of the three is off until you enable it, from the single box on the link screen (which turns all three on at once) or its own box in the mod's settings, under What this mod sends, kept per account and not per computer. The replays ride with the battles: turning the replays on turns the battles on too, and turning the battles off takes the replays with them. Nothing of a kind leaves your client until you turn it on; unticking it stops everything of that kind not yet gone, the rest of a replay already going out included, but cannot recall what the site already has.

**Fair play**

It presses a button the game already gives you, on your own vehicle, with the game's own message. It reads nothing the game hides.

**More from unicum.gg**

- [The full pack](https://wgmods.net/7928/)
- [Statistics](https://wgmods.net/8265/)
- [Twitch](https://wgmods.net/8266/)
- [Detachment Sort](https://wgmods.net/8267/)
- [Player names on Minimap](https://wgmods.net/8311/)

Links
[Website](https://unicum.gg)
[Discord](https://discord.gg/Hqbfb8YPbU)
[Source code](https://github.com/unicum-gg/unicum.gg-mod)
[Support the project](https://unicum.gg/support)

## Installation

1. Unzip the archive into your World of Tanks folder. Everything it holds goes into mods/{client}/.
2. Start the game.
3. On its own it announces every reload from the start. To change that, open the unicum.gg settings, Reload, and set "Announce reloading" to **Never** or **Autoloaders only**.

Settings: the unicum.gg tab in the game's own settings window, under Reload.
