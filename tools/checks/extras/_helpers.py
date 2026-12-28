# -*- coding: utf-8 -*-
"""The shared fakes the badge and figure checks drive: a fake entry,
settings, scales, a per-vehicle record, and a Badges that really draws
into a throwaway folder."""
from __future__ import absolute_import


class _Entry(object):
    def __init__(self, ratings, known=True):
        self.known = known
        self.ratings = ratings

    def stat(self, name, window):
        value = (self.ratings.get(window) or {}).get(name)
        return value if isinstance(value, (int, float)) else None


class _Settings(object):
    """Only what `extras` asks of the settings."""

    def __init__(self, winrate=None, battles=None, rated=True, decimal=False):
        self._winrate, self._battles = winrate, battles
        self._rated, self._decimal = rated, decimal

    def metric(self, surface):
        return 'wnx' if self._rated else None

    def vehicle_metric(self, surface):
        return self.metric(surface)

    def shows(self, surface):
        return self._rated

    def winrate_decimal(self):
        return self._decimal

    def extra(self, name, surface):
        if not self._rated:
            return None
        return self._winrate if name == 'winrate' else self._battles


class _Scales(object):
    def color(self, scale, value, unit=None):
        if scale != 'winrate' or unit != 'percent':
            return None
        return '#4A92B7' if value >= 56 else None


def _badges(tmp, scales=None):
    """A Badges that really draws, into a throwaway folder."""
    from unicum.statistics.badges import Badges
    return Badges(scales=scales, directory=tmp, res_path='gui/maps/icons/unicum/badges',
                  drawable=lambda path: True)


class _Record(object):
    """Only what `vehicle` asks of a per-vehicle record."""

    def __init__(self, scope='mode', battles=70, wnx=1933.6, known=True, winrate=58.7):
        self.known, self.scope, self.battles = known, scope, battles
        self.winrate = winrate
        self._wnx = wnx

    def rating(self, metric):
        return self._wnx if metric == 'wnx' else None


class _VehicleScales(object):
    def color(self, scale, value, unit=None):
        if scale == 'winrate':
            return '#4A92B7' if value >= 56 else None
        return '#4A92B7'
