"""The client's old screens, redrawn in the material of its new ones.

One mod of unicum.gg (tools/mods.py), and the only one whose payload is not
code. What it ships is three of the client's OWN shared libraries, rebuilt
from the copies the installed client carries: the window frame and title bar,
the tab strip and group boxes, the buttons, the checkbox and the scrollbar.
They go back in at the paths the client reads them from, so every old screen
picks them up and not a line of game code is patched. dev/redesign holds the
tools that draw them and the measurements they are drawn from.

So this package installs nothing yet, and says so rather than pretending. It
exists because a mod needs an entry point, and because the one thing a bitmap
cannot do belongs here: a Scaleform window cannot blur what is behind it, the
engine can, and turning the client's own blur on behind these windows is
Python.
"""
import logging

_logger = logging.getLogger(__name__)


def install(session, settings):
    """Nothing to install yet.

    The archive's art is mounted by the client, not by this, and a mod that
    logs its own name at startup for no reason is noise in a log other people
    read. One line at debug, so a player who goes looking can tell the
    archive is actually loaded.
    """
    _logger.debug('restyle: the libraries are mounted by the client, '
                  'nothing to install')
