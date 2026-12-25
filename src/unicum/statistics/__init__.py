# -*- coding: utf-8 -*-
"""Ratings and language flags, wherever the game draws a player's name.

One mod of unicum.gg (tools/mods.py): the battle players panel, the
Tab and loading screens, the markers above vehicles, the battle results, the
contacts list, profile windows, skirmish rooms and the Stronghold detachment
list.

Installed by `unicum.start(mod='statistics')`, in a session of its own, on
top of a core that is already up. Nothing here is imported by the core at
module level: a player can have the core and not this archive. `setup` is the
mod's entry point, discovered by the seam beside this package's `mod.json`.
"""
from __future__ import absolute_import


def setup(session, shared):
    """Ratings and language flags, wherever a player's name is drawn.

    The ratings infrastructure is this mod's own: the lookup that resolves a
    name to the site's figures, the rating scales, the flag textures and the
    badges drawn from the scales. The core built them for every player once,
    in its own seam; they are built here now and held for the life of this
    session, so a client without this archive carries none of it and the core
    draws no rating. The settings that drive them are a section registered with
    the store, and the ratings readers the surfaces ask (which metric, over
    which window, what a row's figure is) are a `Reader` over that store, the
    half of the old core store that drew.
    """
    from unicum.statistics import battle, battle_results, browser, lobby, tab_screen
    from unicum.statistics.badges import Badges
    from unicum.statistics.reading import Reader
    from unicum.statistics.settings import SECTION
    from unicum.core import config
    from unicum.core.api.resolve import Lookup
    from unicum.core.api.scales import RatingScales
    from unicum.core.extended_info import ExtendedInfo
    from unicum.core.textures import FlagCache
    lookup = Lookup(session, config.REGION)
    scales = RatingScales(session)
    flags = FlagCache(session)
    badges = Badges(scales)
    # The section holds the badges and flag files so both settings windows draw
    # their ratings preview with the same ones the battle draws with; the
    # windows learn the preview through the section's render data now, not a
    # follow_badges of their own.
    SECTION.follow(badges, flags)
    shared.settings.add_section(SECTION)
    session.on_close(lambda: shared.settings.drop_section(SECTION.KEY))
    settings = Reader(shared.settings)
    # One reader of the extended info key for every surface that can wait for
    # it: the battle screens, the skirmish room and the stronghold.
    alt = ExtendedInfo(session)
    alt.install()
    browser.install(session, lookup, flags, scales, settings, alt)
    battle.install(session, lookup, flags, badges, settings, alt)
    battle_results.install(session, lookup, flags, badges, scales, settings)
    tab_screen.install(session, lookup, flags, badges, scales, settings, alt)
    lobby.install(session, lookup, flags, badges, settings, alt)
