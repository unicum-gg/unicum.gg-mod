# unicum.gg Restyle: The Old Windows, Redrawn

Half of the game's interface was rebuilt and the other half was not. Open the settings, a dialog or a group of options and a brushed khaki panel from 2011 lands on top of a modern hangar. This redraws that panel, and everything in it, in the material the new screens are made of, using the client's own textures and the client's own rules.

**What it does**

- Redraws the window frame, the title bar and the content area out of the client's own surface texture and its own border pattern, instead of the flat olive plate they have today.
- Redraws the controls inside them: the tab strip, the boxes drawn round a group of options, the OK and Cancel buttons, the checkbox, the dropdown, the slider, the scrollbar and the menu a right click opens. Each one follows the rule the modern client styles its own with, read out of the stylesheets the game ships.
- Lets the hangar through. An old window sat on an opaque plate over a curtain that hid the scene completely. The window is translucent now and the curtain is lifted, so your garage is still there behind it.
- Gives the spacing back. The client's own art leaves a margin round each control, and that margin is what separates a control from the one beside it, so every replacement keeps the one the piece it replaces had.
- Keeps the colours that mean something. A tab with news in it still glows, an alert is still orange, a gold toggle is still gold. Only the khaki goes.

**It replaces art, not screens**

Not one screen is re-authored. Five of the libraries the client draws its old windows from are rebuilt, from the copies your own client carries, and put back where the client reads them. Every screen drawn from them follows at once.

That is what makes it small, and it is also what makes the next line true.

**And it blurs the garage behind an open window**

A window made translucent shows whatever is behind it, perfectly sharp, which looks like a mistake rather than a window. Flash cannot blur its own backdrop, so this asks the game to, the way the client already does behind its own translucent panels: it hands the engine the window's box and the engine softens the garage inside it, at the radius the new interface uses for frosted glass. The box is the point. Nothing outside the window changes, so the rest of your garage stays exactly as sharp as it was. It goes on when a window opens and off when it closes, and it never runs in a battle.

**What it needs**

- The unicum.gg core, which ships inside this archive.

**Honest limits**

- Those libraries are shared with the MODERN screens, so the windows the new interface draws change too. That is the point of the method and it is the thing to look at before deciding you want it.
- It is built against one game version. After a game update it has to be rebuilt, like any mod that replaces a client file.
- The blur is the garage behind the window, which is the 3D scene. Any of the game's own interface sitting behind the glass, the pause menu's buttons for instance, stays sharp: that is drawn in Flash, and Flash has no box to confine a blur to.
- The blur is the one part that is code rather than art: it attaches to the settings window opening and closing. Everything else is files the game reads.
- It does not change the typefaces. The text in an old window is the client's own font at the client's own size, and only the art behind it is redrawn.
- It has no settings. It is on when the archive is installed and off when it is not.

**What it sends**

- Nothing. It contains no network code and opens no connection. It writes no file and reads nothing about you.
- The unicum.gg core ships inside this archive and is not optional. The core does send the battles this client plays, your vehicle setups (which tanks your garage holds, how each is equipped, and your marks of excellence) and the replay file the client already wrote, which is what puts them on your unicum.gg page. When: a battle's result and its replay file once the battle is over and you are back in the garage, your tank setups while you are in the garage, and nothing at all while you are in a battle.
- None of that happens until you link an account and turn it on yourself: linking alone sends nothing. The mod offers the link when you are in the garage without one, and you can close it; everything this archive installs works without it. Each of the three is off until you enable it, from the single box on the link screen (which turns all three on at once) or its own box in the mod's settings, under What this mod sends, kept per account and not per computer. The replays ride with the battles: turning the replays on turns the battles on too, and turning the battles off takes the replays with them. Nothing of a kind leaves your client until you turn it on; unticking it stops everything of that kind not yet gone, the rest of a replay already going out included, but cannot recall what the site already has.

**Fair play**

It changes the colour of the client's own art, on your own screen. Every window shows exactly what it showed before, in the same place, and it reveals nothing that was not already on it.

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
2. Start the game. The client reads its mods when it starts, so a game already running will not pick it up.
3. Open the settings. That window is the one to look at first.

It has no settings of its own: installing the archive is switching it on, removing it is switching it off.
