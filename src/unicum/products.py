# -*- coding: utf-8 -*-
"""One installer per mod, and the order they come up in.

Lifted out of `unicum/__init__.py` when adding a mod pushed that file past the
400-line limit `checks/sizes.py` keeps: the seam that brings the core up and
the list of what installs on top of it are two different jobs, and this is the
second. Each function takes the session it installs into and the `_Shared` the
core built, imports its own archive's modules -- so a mod that is not installed
raises ImportError here and is skipped, not at import of this file -- and wires
them to the core's surfaces. Nothing here reaches back into the seam.
"""
from __future__ import absolute_import


def _start_statistics(session, shared):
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


def _start_twitch(session, shared):
    """The Twitch chat, in the garage panel and over the battle.

    This wires itself INTO the core's two settings surfaces rather than the
    core reaching for it: the core must not name a mod, and a player can
    have the core without this archive, in which case neither window is ever
    told about a chat.
    """
    from unicum import twitch
    from unicum.twitch import garage, sending, window
    from unicum.twitch.settings import SECTION
    chat = twitch.install(session, shared.settings, shared.link)
    # The section holds the live chat and link so its channel line reads off
    # them; the window and tab learn the channel through the section's render
    # data now, not a follow_twitch of their own.
    SECTION.follow(chat, shared.link)
    shared.settings.add_section(SECTION)
    session.on_close(lambda: shared.settings.drop_section(SECTION.KEY))
    sender = sending.install(session, shared.link, chat)
    garage.install(session, shared.settings, chat, shared.link, sender)
    window.install(session, shared.settings, chat, shared.link)


def _start_reload(session, shared):
    """Announcing your own reload in the team chat."""
    from unicum.reload import announcer
    from unicum.reload.settings import SECTION
    shared.settings.add_section(SECTION)
    session.on_close(lambda: shared.settings.drop_section(SECTION.KEY))
    announcer.install(session, shared.settings)


def _start_restyle(session, shared):
    """The old screens, redrawn in the material of the new ones.

    The art is mounted by the client, so there is nothing for this to install
    yet. It is here because every mod is installed from here, and because the
    one thing a bitmap cannot do -- blur what is behind it -- lands in this
    package when it lands.
    """
    from unicum import restyle
    restyle.install(session, shared.settings)


def _start_skirmish(session, shared):
    """The detachment member list's own sort, kept across its refreshes."""
    from unicum.skirmish import sorting
    from unicum.skirmish.settings import SECTION
    shared.settings.add_section(SECTION)
    session.on_close(lambda: shared.settings.drop_section(SECTION.KEY))
    sorting.install(session, shared.settings)


def _start_accounts(session, shared):
    """The accounts this PC signs in with, listed on the login screen.

    It asks the site for nothing, so it takes neither the lookup nor the
    link: the settings are the whole of what it needs from the core, plus
    the Gameface canvas, which it reaches through the core's own layouts.
    """
    from unicum import accounts
    from unicum.accounts.settings import SECTION
    shared.settings.add_section(SECTION)
    session.on_close(lambda: shared.settings.drop_section(SECTION.KEY))
    accounts.install(session, shared.settings)


def _start_minimap(session, shared):
    """The minimap's labels, written with the player as well as the tank."""
    from unicum import minimap
    from unicum.minimap.settings import SECTION
    from unicum.core.extended_info import ExtendedInfo
    shared.settings.add_section(SECTION)
    session.on_close(lambda: shared.settings.drop_section(SECTION.KEY))
    # Its own reader of the extended info key, and not the one Statistics
    # builds, because a mod may not see another mod: this archive installs
    # without that one. The cost is two boolean assignments per key event,
    # and the two readers always agree because they read the same two
    # sources. Sharing one would mean lifting it into the core, which is a
    # separate job: `watch_outside_battle` counts up with nothing to count
    # it back down, and today only the mod session ending bounds it.
    alt = ExtendedInfo(session)
    alt.install()
    minimap.install(session, shared.settings, alt)


def _start_discord(session, shared):
    """A Discord Rich Presence for what the player is doing."""
    from unicum import discord
    discord.install(session, shared.settings)


#: Every mod, in the order they are installed. Ratings first, because it is
#: the one a player is most likely to be looking at while the rest come up.
ORDERED = (
    ('statistics', _start_statistics),
    ('twitch', _start_twitch),
    ('reload', _start_reload),
    ('skirmish', _start_skirmish),
    ('minimap', _start_minimap),
    # Draws nothing and speaks only to the local Discord, so its order is
    # free; here it simply follows the other garage-and-battle readers.
    ('discord', _start_discord),
    # Before restyle and after the rest: it is the only mod whose surface is
    # the LOGIN screen, so it is the first thing a player sees of the pack and
    # the one most worth having up before the form is drawn.
    ('accounts', _start_accounts),
    # Last, and it costs nothing to be: its archive is art the client has
    # already mounted by the time anything here runs.
    ('restyle', _start_restyle),
)
