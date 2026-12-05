"""The minimap's vehicle labels, written with the player as well as the tank.

One mod of unicum.gg (tools/mods.py). The client writes the VEHICLE under
each blip and nothing else, and one method decides it:
`ArenaVehiclesPlugin._getDisplayedName`. `names.py` wraps that method, so the
choice becomes the player's own.

It owns no setting. `minimapNames` lives in the core with the rest of the
settings window, so the line stays where a player already looks for it
whether or not this archive is installed -- the arrangement the core already
uses for the Twitch window's layout. A core without this archive simply
never relabels anything.
"""


def install(session, settings, alt):
    """Relabel the minimap's blips, and nothing else."""
    from unicum.minimap import names
    names.install(session, settings, alt)
