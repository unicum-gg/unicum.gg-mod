# unicum.gg Twitch: Your Twitch Chat Inside World of Tanks

Your own Twitch chat in the game: the messages with your viewers' badges in the battle chat, a panel in the garage you can move and resize, and a way to write back without leaving the battle.

**In battle**

- Your chat in the game's own battle chat: the Twitch logo, the viewer's badges, their name in the colour they chose, then what they wrote.
- A battle opens on what you missed rather than a blank screen: up to ten messages from the last ten minutes while you were in the garage.
- A busy chat is paced so it cannot flood you, and messages said while the loading screen is up are held back and released together, because a line written there is thrown away with the screen.
- Or the chat panel itself over the battle, with its own place on screen. The panel and the battle chat are each their own setting, so you can have one, the other, both or neither.
- While the game holds the mouse for aiming, that window cannot be clicked, dragged or typed in, so it can never spoil a shot.

**Writing back**

- A TO TWITCH receiver next to the game's TO TEAM and TO ALL, which Tab cycles to like the others.
- Or start any message with `!t ` from any receiver: it is taken out before the game sends it, so your team never sees it.
- Your own message appears at once, drawn as Twitch draws it, instead of waiting for Twitch to echo it back.
- If it does not reach Twitch, a red line underneath says why.

**In the garage**

- A chat panel under the mission cards, with the channel in its header and a field to write in at the bottom.
- Move it, resize it, fold it to its header, put it back where it started, or close it. Where and how big you left it is remembered.
- It follows you onto the battle queue screen and the loading screen as a window of its own, so the chat never disappears between battles.
- It shortens itself rather than slide behind the tank carousel when the screen is short, and comes back to your size on a screen with room.

**Viewer badges**

Subscriber, moderator, VIP, broadcaster and the rest are drawn as images, both Twitch's global badges and your channel's own. Each is downloaded the first time a message carries it and then kept.

**What it needs**

- The unicum.gg core, which ships inside this archive.
- To read a chat: a channel. Either the one linked to your unicum.gg account, or any channel name you write in the settings file.
- To write in your chat: your unicum.gg account linked with Connect, which opens your own browser, signs you in with the game's Wargaming sign-in and then asks Twitch for permission to post as you. Nothing to type.
- A third-party Gameface library for the garage panel and the pop-out window. Without it the battle chat still works and nothing else appears.

**Honest limits**

- Read-only on Twitch: it cannot moderate, ban, time out, whisper or run commands. The only thing ever written is a message you typed.
- Ordinary chat messages only. Subscriptions, raids, bits, announcements, joins, bans and deletions are ignored, so a message a moderator deletes stays on your screen.
- Emotes are shown as the text they are written as; only badges are drawn as images.
- One channel at a time.
- Twitch sends no history when you join, so a quiet channel stays blank however long you are connected. The panel says so rather than look broken.
- Battle chat lines are cut at 200 characters; what you send is cut at 500.

**What it sends**

- To Twitch: nothing identifying. The chat is joined anonymously, under a random guest name, with no account and no password.
- To unicum.gg: your in-game nickname, once, to find which Twitch channel you linked; and the channel's name, to fetch the badge images, because that list needs a Twitch token the mod cannot carry.
- A message you typed is posted through unicum.gg, which holds the Twitch permission you granted. Only ever a message you sent yourself.
- You can revoke that permission in your Twitch account settings at any time. With no channel linked and none written in the settings, nothing connects and nothing is asked.
- The unicum.gg core ships inside this archive and is not optional. The core does send the battles this client plays, your vehicle setups (which tanks your garage holds, how each is equipped, and your marks of excellence) and the replay file the client already wrote, which is what puts them on your unicum.gg page. When: a battle's result and its replay file once the battle is over and you are back in the garage, your tank setups while you are in the garage, and nothing at all while you are in a battle.
- None of that happens until you link an account and turn it on yourself: linking alone sends nothing. The mod offers the link when you are in the garage without one, and you can close it; everything this archive installs works without it. Each of the three is off until you enable it, from the single box on the link screen (which turns all three on at once) or its own box in the mod's settings, under What this mod sends, kept per account and not per computer. The replays ride with the battles: turning the replays on turns the battles on too, and turning the battles off takes the replays with them. Nothing of a kind leaves your client until you turn it on; unticking it stops everything of that kind not yet gone, the rest of a replay already going out included, but cannot recall what the site already has.

**Fair play**

It reads your own Twitch chat and shows it to you. It reads nothing from the game that the game does not already show you, and it never writes in the game's own chat.

**More from unicum.gg**

- [The full pack](https://wgmods.net/7928/)
- [Statistics](https://wgmods.net/8265/)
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
2. Start the game. The first start restarts it once, to register the panel and the badge folder.
3. Open the unicum.gg settings, Twitch, and press Connect.

Settings: the unicum.gg tab in the game's own settings window, under Twitch.
