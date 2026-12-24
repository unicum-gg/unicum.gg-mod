# -*- coding: utf-8 -*-
"""The ratings readers, over the settings store, owned by the mod.

This was the bulk of `core/settings/reading.py` until the ratings left the core
(which draws none now). Every surface that draws a rating is handed one of these
in place of the store itself (`products._start_statistics`): it answers the
ratings questions -- which metric, over which window, what a row's figure is,
what it is called -- and delegates everything else (the master switch, the
uploads, the listeners, the extended-info key) straight to the store it wraps.

`settings.alt_only` stays the store's: the minimap reads it too, so it is the
one ratings-adjacent reader that is not ratings' alone.
"""
from __future__ import absolute_import

from unicum.core.settings import CAREER_ONLY, WINDOWS


class Reader(object):
    """Wraps the settings store, adding the ratings readers.

    `__getattr__` hands every other call -- `enabled` and the surfaces through
    `__getitem__`, `on_change`, `alt_only`, `uploads` -- to the store, so a
    surface uses this exactly as it used the store before the split.
    """

    def __init__(self, store):
        self._store = store

    def __getattr__(self, name):
        return getattr(self._store, name)

    def __getitem__(self, key):
        return self._store[key]

    def _get(self, key, default=None):
        try:
            return self._store[key]
        except KeyError:
            return default

    def shows_team(self, mode, ally):
        """Whether a battle of this kind shows the allies' (or enemies') ratings and flags."""
        teams = self._store['modes'].get(mode, self._store['modes']['other'])
        return teams['allies' if ally else 'enemies']

    def shows_flags(self, surface):
        return self._store['enabled'] and self._store[surface]['flags']

    def metric(self, surface):
        """The mod's rating when this surface shows it, or None."""
        if self._store['enabled'] and self._store[surface]['rating']:
            return self._store['metric']
        return None

    def extra(self, name, surface):
        """Which window `name` ('battles' or 'winrate') is shown in here, or None.

        Tied to the surface drawing ANYTHING, not to it drawing a rating: the
        contacts list and the profile show names and flags and no rating by
        default, and a player who asked for battle counts wants them there too.
        """
        if not self.shows(surface):
            return None
        window = self._get(name)
        return window if window in WINDOWS else None

    def winrate_decimal(self):
        """Whether a win rate is drawn to a tenth of a point."""
        return self._store['winrateDecimal']

    def shows_average(self, surface):
        return self.metric(surface) is not None and self._store[surface].get('average', False)

    def shows(self, surface):
        """Whether the mod draws anything on this surface."""
        return self.shows_flags(surface) or self.metric(surface) is not None

    def window_of(self, metric):
        """The window this rating is read over: the career, or what was chosen.

        Wargaming's two are career figures and nothing else (CAREER_ONLY), so
        the 30-day choice does not reach them.
        """
        return 'total' if metric in CAREER_ONLY else self._store['window']

    def figures(self, surface):
        """What this surface's rows are about: 'career', 'tank' or 'both'.

        'career' for a surface that was never given the choice, so a caller can
        ask any of them without knowing which ones carry it.
        """
        return self._store[surface].get('figures', 'career')

    def rests_on_tank(self, surface):
        """Whether a row shows the tank when no key is held."""
        return self.figures(surface) == 'tank'

    def swaps_figures(self, surface):
        """Whether the extended info key (Alt) shows the other of the two."""
        return self.figures(surface) != 'career'

    def wants_vehicle(self, surface):
        """Whether this surface needs a per-vehicle record fetched at all."""
        return self.figures(surface) != 'career'

    def vehicle_metric(self, surface):
        """The rating a per-vehicle figure uses, or None; WNX stands in for Wargaming's two."""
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
