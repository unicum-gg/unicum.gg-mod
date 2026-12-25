"""The minimap's vehicle labels, written with the player as well as the tank.

One mod of unicum.gg (tools/mods.py). The client writes the VEHICLE under
each blip and nothing else, and one method decides it:
`ArenaVehiclesPlugin._getDisplayedName`. `names.py` wraps that method, so the
choice becomes the player's own.

`minimapNames` and `altOnly['minimap']` are STORED in the core, with every
other setting, because the settings window is the core's and one file holds
them all. But they are DRAWN on this mod's own page: its sub-tab of the game's
settings window and its entry in the third-party one, both keyed 'minimap'
(settings_window/native.py, settings_window/window.py).

Those two are not the same question, and answering the first one twice is the
mistake this paragraph used to make: the lines were drawn under the ratings'
own guard, so the one mod whose whole purpose is that dropdown showed it only
to a player who had also installed the ratings archive, while its README told
them to go and set it. A core without this archive still stores the value and
simply never relabels anything.
"""


def install(session, settings, alt):
    """Relabel the minimap's blips, and nothing else."""
    from unicum.minimap import names
    names.install(session, settings, alt)


def setup(session, shared):
    """The minimap's labels, written with the player as well as the tank."""
    from unicum.minimap.settings import SECTION
    from unicum.core.extended_info import ExtendedInfo
    shared.settings.add_section(SECTION)
    session.on_close(lambda: shared.settings.drop_section(SECTION.KEY))
    # Its own reader of the extended info key, and not the one Statistics
    # builds, because a mod may not see another mod: this archive installs
    # without that one.
    alt = ExtendedInfo(session)
    alt.install()
    install(session, shared.settings, alt)
