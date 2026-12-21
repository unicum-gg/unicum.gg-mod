# -*- coding: utf-8 -*-
"""Every question a surface asks the settings while it draws.

The other half of store.py, which holds the file, the products it switches
on and off, and the listeners. This half answers: which rating this surface
shows, over which window, whether it waits for Alt, whether it rests on the
tank, what the column is called. No state of its own -- `self._values` is
the store's -- which is why it is a mixin and not an object: a reader asks
one Settings, as it always did.

Split out on 2026-12-21, when store.py went past the line this repo holds a
module to. The name is the one `tools/checks/extras.py` had already given
the double it stands in for.
"""
from __future__ import absolute_import

from unicum.core.settings.defaults import CAREER_ONLY, DEFAULTS, WINDOWS
from unicum.core.settings.validating import twitch_channel


class Reading(object):
    """Mixed into `Settings`; reads `self._values` and nothing else."""

    def alt_only(self, surface):
        """Whether a surface waits for Alt: 'markers' above tanks, the 'panel' of players,
        the 'tab' screen or the 'loading' screen, team averages included, the battle
        'results', or the 'skirmishRoom'. A surface that never waits says so."""
        return self._values['altOnly'].get(surface, False)

    def minimap_names(self):
        """What the minimap writes beside a vehicle: one of MINIMAP_NAME_CHOICES."""
        return self._values['minimapNames']

    def room_sort(self):
        """The order a detachment list opens in: 'last', or one of ROOM_SORT_CHOICES."""
        return self._values['roomSort']

    def shows_auto_reload(self):
        """Whether reloads are announced at all."""
        return self._values['enabled'] and self._values['autoReload'] != 'off'

    def reload_floor(self):
        """The shortest reload announced in seconds; 0 is every one.

        Spacing them is a separate guard: the chat cooldown."""
        try:
            return float(self._values['reloadFloor'])
        except (TypeError, ValueError):
            return float(DEFAULTS['reloadFloor'])

    def announces_reload(self, magazine):
        """Whether this reload is announced: `magazine` for a clip or autoloader.

        A gun that fires one shell at a time reloads after every shot, which
        is a great deal of announcing; an autoloader only when its magazine
        runs out. So the two can be chosen apart.
        """
        if not self.shows_auto_reload():
            return False
        return self._values['autoReload'] == 'all' or bool(magazine)

    def twitch_channel(self, linked=''):
        """The Twitch channel to follow, or '' when there is none or the mod is off.

        The one typed in the settings wins; without one, `linked`, the channel
        the player linked to their account on unicum.gg.
        """
        if not self._values['enabled']:
            return ''
        return self._values['twitch']['channel'] or twitch_channel(linked)

    def shows_twitch_in_battle(self):
        """Whether the game's own battle chat carries the Twitch messages."""
        return self._values['enabled'] and self._values['twitch']['battleChat']

    def shows_twitch_window_in_battle(self):
        """Whether the chat panel stays up over the battle itself.

        Not the battle's loading screen: there the panel stands in for the one
        the queue screen took away, so the garage's half asks for it.
        """
        return self._values['enabled'] and self._values['twitch']['panel'] in ('battle', 'both')

    def shows_twitch_in_garage(self):
        """Whether the chat panel shows in the garage, and so in the queue."""
        return self._values['enabled'] and self._values['twitch']['panel'] in ('garage', 'both')

    def shows_team(self, mode, ally):
        """Whether a battle of this kind shows the allies' (or enemies') ratings and flags."""
        teams = self._values['modes'].get(mode, self._values['modes']['other'])
        return teams['allies' if ally else 'enemies']

    def shows_flags(self, surface):
        return self._values['enabled'] and self._values[surface]['flags']

    def metric(self, surface):
        """The mod's rating when this surface shows it, or None."""
        if self._values['enabled'] and self._values[surface]['rating']:
            return self._values['metric']
        return None

    def extra(self, name, surface):
        """Which window `name` ('battles' or 'winrate') is shown in here, or None.

        Tied to the surface drawing ANYTHING, not to it drawing a rating.
        They were tied to the rating at first, on the reasoning that they are
        read beside it. That was wrong in the one place it mattered: the
        contacts list and the profile show names and flags by default and no
        rating, so a player who asked for battle counts in the garage got
        them everywhere except the two garage screens they actually open.

        A surface turned off entirely still shows nothing, which is what
        "Nothing" in its dropdown means.
        """
        if not self.shows(surface):
            return None
        window = self._values.get(name)
        return window if window in WINDOWS else None

    def winrate_decimal(self):
        """Whether a win rate is drawn to a tenth of a point."""
        return self._values['winrateDecimal']

    def shows_average(self, surface):
        return self.metric(surface) is not None and self._values[surface].get('average', False)

    def shows(self, surface):
        """Whether the mod draws anything on this surface."""
        return self.shows_flags(surface) or self.metric(surface) is not None

    def window_of(self, metric):
        """The window this rating is read over: the career, or what was chosen.

        Wargaming's two are career figures and nothing else (CAREER_ONLY in
        defaults.py), so the 30-day choice does not reach them. Decided here
        rather than left to `Entry.rating`'s own fallback: that one is for a
        30-day value not computed YET, and reads as "this will fill in",
        while these two are never going to have one.
        """
        return 'total' if metric in CAREER_ONLY else self._values['window']

    def figures(self, surface):
        """What this surface's rows are about: 'career', 'tank' or 'both'.

        'career' for a surface that was never given the choice, so a caller
        can ask any of them without knowing which ones carry it.
        """
        return self._values[surface].get('figures', 'career')

    def rests_on_tank(self, surface):
        """Whether a row shows the tank when no key is held."""
        return self.figures(surface) == 'tank'

    def swaps_figures(self, surface):
        """Whether the extended info key (Alt) shows the other of the two.

        Only where both are wanted. Under 'career' the key has nothing to
        swap to and must not pretend otherwise -- that choice is also the one
        that asks the site for nothing.
        """
        return self.figures(surface) != 'career'

    def wants_vehicle(self, surface):
        """Whether this surface needs a per-vehicle record fetched at all.

        The read behind it is the heaviest this mod asks for, so a player who
        chose the career must never pay for it.
        """
        return self.figures(surface) != 'career'

    def vehicle_metric(self, surface):
        """The rating a per-vehicle figure on this surface uses, or None.

        The chosen one, unless it is one of Wargaming's two: those are career
        account figures and have no per-vehicle value at all (CAREER_ONLY in
        defaults.py), so a reader who chose PR would get a blank where the
        question is loudest. WNX stands in, which is the same fallback the
        site makes on its own per-vehicle surfaces.
        """
        metric = self.metric(surface)
        if metric is None:
            return None
        return 'wnx' if metric in CAREER_ONLY else metric

    def label(self, surface):
        """The surface's rating as named on screen: "30d WN8", or "WN8" for lifetime."""
        metric = self.metric(surface)
        if metric is None:
            return None
        prefix = '30d ' if self.window_of(metric) == 'recent' else ''
        return prefix + metric.upper()

    def rating(self, entry, surface):
        """A player's or clan's rating as chosen for this surface, or None."""
        metric = self.metric(surface)
        if entry is None or metric is None:
            return None
        return entry.rating(metric, self.window_of(metric))
