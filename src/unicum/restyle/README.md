# unicum.gg Restyle: The Old Screens, In The New Client's Clothes

Half of the game's interface was rebuilt and the other half was not. Open the settings, a dialog or a context menu and a brushed khaki panel from 2011 lands on top of a 2025 hangar. This redraws that panel, and everything in it, in the material the modern screens are made of.

**What it does**

- Redraws the window frame, the title bar and the content area of every old screen, out of the client's own surface texture and its own border pattern rather than a flat colour.
- Redraws the tab strip, the group boxes, the push buttons, the checkbox, the dropdown, the slider and the scrollbar, each from the rule the modern client styles its own with.
- Lets the hangar through. The old screens sat on an opaque plate over a curtain that hid the scene completely; the window is translucent now and the curtain is lifted, so the garage stays visible behind it.
- Keeps the accent colours that mean something. A tab with news in it still glows, an alert is still orange, a gold toggle is still gold.

**What it does not do**

- It patches no game code and re-authors no screen. It replaces the art three shared libraries are drawn with, and every screen that uses them follows.
- Because those libraries are shared, the windows the MODERN client draws change too. That is the point of the leverage and it is also the thing to look at before deciding you want it.
- It is built against the client version it was released for. After a game update it has to be rebuilt, like any mod that replaces a client file.

**Installing**

Unzip into the game folder and restart the client. The archives go to `mods/<version>/`, and the client indexes them at startup, so a running client will not pick them up.
