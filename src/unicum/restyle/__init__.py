"""The client's old screens, redrawn in the material of its new ones.

One mod of unicum.gg (tools/mods.py), and the only one whose payload is not
code. What it ships is five of the client's OWN shared libraries, rebuilt
from the copies the installed client carries: the window frame and title bar,
the tab strip and group boxes, the buttons, the checkbox and the scrollbar,
the context menu, and the curtain the ESC menu lays over the hangar.
They go back in at the paths the client reads them from, so every old screen
picks them up and not a line of game code is patched. dev/redesign holds the
tools that draw them and the measurements they are drawn from.

So the only code here is the one thing a bitmap cannot do for itself. A
Scaleform window cannot blur what is behind it; the engine can, and the client
already turns its own blur on behind its own legacy views. `blur.py` does the
same behind the restyled ones.
"""


def install(session, settings):
    """The one thing the art cannot do for itself.

    The libraries are mounted by the client and need nothing from here. What
    does need code is the backdrop: a Scaleform bitmap cannot blur what is
    behind it, and the window is translucent now, so without this it shows a
    perfectly sharp garage.
    """
    from unicum.restyle import blur
    blur.install(session, settings)


def setup(session, shared):
    """The old screens, redrawn in the material of the new ones.

    The art is mounted by the client, so there is nothing for this to install
    beyond the backdrop blur. It is a mod of its own because every mod is
    discovered and installed from its own package now.
    """
    install(session, shared.settings)
