# unicum.gg Detachment Sort: Order the Skirmish Member List

A sort dropdown over the detachment member list in the Stronghold battle room, with the game's own orders plus two of its own, and it remembers your choice every time the client rebuilds the list.

**What it does**

- Adds a sort dropdown at the right-hand end of the member list's header, built from the game's own control and skin so it reads as part of the window.
- Six orders. Four are the game's own, under its own names: by time added, by vehicle type, by readiness, by name. Two are added: the unicum.gg rating you chose, and the personal rating the room already prints.
- The rating order is named after your choice, so it reads "By 30d WNX", "By WN8", "By PR" and relabels itself the moment you change it.
- It remembers the order you picked. The client rebuilds that list on almost anything, someone joining, readying up, the detachment going into battle, and every rebuild loses the order. Yours is put back each time, and kept for the next session.
- Empty and closed seats go last, and ties keep their seat order, so the list never jitters.

**It moves rows, not data**

Sorting moves what you see and nothing else. Each seat keeps its number, its player and its buttons, and what the client draws beside a row moves with it. A button never acts on a different player from the one you are looking at. Your detachment mates each see their own order.

**What it needs**

- The unicum.gg core, which ships inside this archive.
- For the rating order, the unicum.gg Statistics archive, which is what fetches the members' ratings. Without it that order is not offered at all.

**Settings**

One dropdown in the unicum.gg tab of the game's own settings window: **Order the member list opens in**.

It starts on **Last one I picked**, the mod as it has always been. Pin an order instead and every room opens there; your own is kept meanwhile and comes back when you drop the pin.

**Honest limits**

- Which rating that order uses is the Statistics setting: set the skirmish room to show no rating and it leaves the menu.
- The two added orders are English only. The game's own four are shown in your language, because those names are read from the client's own translations.
- Only the fifteen member seats are sorted. The volunteers list beside them is left alone.
- When a detachment list first appears there can be up to half a second before your order takes hold.

**What it sends**

- Nothing. It opens no connection and contains no network code at all. The only things it writes anywhere are one small local file holding the name of the order you picked, and your settings.
- The unicum.gg core ships inside this archive and is not optional. The core does send the battles this client plays, your vehicle setups (which tanks your garage holds, how each is equipped, and your marks of excellence) and the replay file the client already wrote, which is what puts them on your unicum.gg page. When: a battle's result and its replay file once the battle is over and you are back in the garage, your tank setups while you are in the garage, and nothing at all while you are in a battle.
- None of that happens until you link an account and turn it on yourself: linking alone sends nothing. The mod offers the link when you are in the garage without one, and you can close it; everything this archive installs, the sort included, works without it. Each of the three is off until you enable it, from the single box on the link screen (which turns all three on at once) or its own box in the mod's settings, under What this mod sends, kept per account and not per computer. The replays ride with the battles: turning the replays on turns the battles on too, and turning the battles off takes the replays with them. Nothing of a kind leaves your client until you turn it on; unticking it stops everything of that kind not yet gone, the rest of a replay already going out included, but cannot recall what the site already has.

**Fair play**

It reorders a list the game already shows you, on your own screen. It reveals nothing that was not already on it.

**More from unicum.gg**

- [The full pack](https://wgmods.net/7928/)
- [Statistics](https://wgmods.net/8265/)
- [Twitch](https://wgmods.net/8266/)
- [Reload Announcer](https://wgmods.net/8264/)
- [Player names on Minimap](https://wgmods.net/8311/)

Links
[Website](https://unicum.gg)
[Discord](https://discord.gg/Hqbfb8YPbU)
[Source code](https://github.com/unicum-gg/unicum.gg-mod)
[Support the project](https://unicum.gg/support)

## Installation

1. Unzip the archive into your World of Tanks folder. Everything it holds goes into mods/{client}/.
2. Start the game and open a detachment room. The dropdown is above the member list.

For the rating order, install unicum.gg Statistics as well.
