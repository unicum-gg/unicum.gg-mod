# -*- coding: utf-8 -*-
"""The ratings settings, owned by the mod, not the core.

The ratings are what unicum.gg draws, and until the split the core carried all
of it: which rating, over which window, what each surface shows, whose stats
per mode, which screens wait for Alt, and the legacy migration of files written
before any of these were choices. It is this mod's now, registered as a section
like every other mod's, so a player without the Statistics archive has a core
that knows nothing of ratings.

The bare vocabulary stays shared data in the core (`METRICS`, `SURFACES`,
`MODES` and the rest, and the labels in `settings_window/labels.py`): tuples the
window and the checks read, imported here. What moved is the DEFAULTS, the
validation, the window mapping and the rows -- everything that is a choice or a
rule rather than a name. The rows live in `settings_rows.py` to keep this file
under the size limit; the preview a player sees is drawn from the badges and
flag files the mod hands over at install (`follow`), through the data channel.
"""
from __future__ import absolute_import

from unicum.core import manifest

from unicum.core.settings import (AVERAGED, EXTRAS, FIGURE_CHOICES, FIGURED,
                                   MAX_FLAGS, METRICS, MODES, SURFACES, WINDOWS)
from unicum.core.settings_window.labels import SHOW_CHOICES, TEAM_CHOICES, _ALT_KEYS

_MANIFEST = manifest.beside(__file__)
KEY = _MANIFEST['key']
LINKAGE = _MANIFEST['mod_id']
TITLE = u'unicum.gg [%s]' % _MANIFEST['label']

#: Where a rating shows unless the player says otherwise: contact rows and the
#: profile title are names first.
_RATED_BY_DEFAULT = ('skirmishRoom', 'battle', 'stronghold', 'battleResults')

#: Where each surface's figures start. The battle rests on the career with Alt
#: showing the tank; everywhere else the career alone. Nothing new is asked of
#: the site until somebody asks for it.
_FIGURES_DEFAULT = {'battle': 'both'}

#: The battle screens whose Alt key this mod owns, matching the window's
#: `_ALT_SCREENS`/`_ALT_KEYS` (markers, players list, tab, loading, results,
#: skirmish room, stronghold). The minimap owns its own `altOnly` key.
_ALT_DEFAULT = dict((key, False) for key in _ALT_KEYS)


def _bool(value, default):
    return value if isinstance(value, bool) else default


def _figures(value, default):
    return value if value in FIGURE_CHOICES else default


#: Keys of a surface dict that are not switches, and how each is read.
_SURFACE_READERS = {'figures': _figures}


def _surface_default(surface):
    values = {'flags': True, 'rating': surface in _RATED_BY_DEFAULT}
    if surface in AVERAGED:
        values['average'] = True
    if surface in FIGURED:
        values['figures'] = _FIGURES_DEFAULT.get(surface, 'career')
    return values


def _defaults():
    values = {'metric': 'wnx', 'window': 'recent', 'battles': 'total', 'winrate': 'total',
              'winrateDecimal': False, 'maxFlags': MAX_FLAGS,
              'altOnly': dict(_ALT_DEFAULT),
              'modes': dict((mode, {'allies': True, 'enemies': True}) for mode in MODES)}
    for surface in SURFACES:
        values[surface] = _surface_default(surface)
    return values


#: The window variable for a per-surface choice, a mode and a battle screen.
def _show_key(surface):
    return surface + 'Show'


def _figures_key(surface):
    return surface + 'Figures'


def _mode_key(mode):
    return 'mode%s' % (mode[0].upper() + mode[1:])


def _alt_key(key):
    return 'altOnly' + key.capitalize()


def _choice_of(choices, first, second):
    for index, (_, a, b) in enumerate(choices):
        if a == first and b == second:
            return index
    return 0


def _index(value, options):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < len(options):
        return int(value)
    return None


def _figures_legacy(raw, migrated):
    """`onTank`, the switch this choice grew out of, read as a choice."""
    for surface in FIGURED:
        given = raw.get(surface)
        if not isinstance(given, dict) or 'figures' in given:
            continue
        if given.get('onTank') is True:
            section = dict(migrated.get(surface) or given)
            section['figures'] = 'tank'
            migrated[surface] = section
    return migrated


def _migrate(raw):
    """Read settings.json as earlier versions wrote the ratings.

    First one switch per surface with global flags and ratings switches, then a
    rating per surface ("none", "wn8", ...). The one rating kept is the first a
    surface showed.
    """
    migrated = dict(raw)
    if any(isinstance(raw.get(s), bool) for s in SURFACES):
        for surface in SURFACES:
            shown = raw.get(surface) is not False
            rated = shown and raw.get('ratings') is not False and surface in _RATED_BY_DEFAULT
            migrated[surface] = {'flags': shown and raw.get('flags') is not False, 'rating': rated,
                                 'average': rated and raw.get('averages') is not False}
    chosen = [raw[s].get('rating') for s in SURFACES
              if isinstance(raw.get(s), dict) and raw[s].get('rating') in METRICS + ('none',)]
    if chosen:
        rated = [rating for rating in chosen if rating != 'none']
        if 'metric' not in raw and rated:
            migrated['metric'] = rated[0]
        for surface in SURFACES:
            section = dict(migrated[surface]) if isinstance(migrated.get(surface), dict) else {}
            if isinstance(section.get('rating'), basestring):
                section['rating'] = section['rating'] != 'none'
                migrated[surface] = section
    return _figures_legacy(raw, migrated)


class _Statistics(object):
    KEY = KEY
    LINKAGE = LINKAGE
    TITLE = TITLE

    def __init__(self):
        # What the settings windows' preview draws with, handed over at install
        # (`follow`): the same badges and flag files a battle draws with. None
        # until then, which is every moment before the mod is up.
        self._badges = None
        self._textures = None

    def follow(self, badges, textures):
        self._badges = badges
        self._textures = textures

    def defaults(self):
        return _defaults()

    def validate(self, raw):
        raw = _migrate(raw)
        default = _defaults()
        values = {
            'metric': raw.get('metric') if raw.get('metric') in METRICS else default['metric'],
            'window': raw.get('window') if raw.get('window') in WINDOWS else default['window'],
            'battles': raw.get('battles') if raw.get('battles') in EXTRAS else default['battles'],
            'winrate': raw.get('winrate') if raw.get('winrate') in EXTRAS else default['winrate'],
            'winrateDecimal': _bool(raw.get('winrateDecimal'), default['winrateDecimal']),
            'maxFlags': default['maxFlags'],
        }
        max_flags = raw.get('maxFlags')
        if isinstance(max_flags, int) and not isinstance(max_flags, bool):
            values['maxFlags'] = min(max(max_flags, 1), MAX_FLAGS)
        alt = raw.get('altOnly') if isinstance(raw.get('altOnly'), dict) else {}
        values['altOnly'] = dict((key, _bool(alt.get(key), False)) for key in _ALT_KEYS)
        modes = raw.get('modes') if isinstance(raw.get('modes'), dict) else {}
        values['modes'] = {}
        for mode in MODES:
            given = modes.get(mode) if isinstance(modes.get(mode), dict) else {}
            values['modes'][mode] = dict((team, _bool(given.get(team), d))
                                         for team, d in default['modes'][mode].items())
        for surface in SURFACES:
            given = raw.get(surface) if isinstance(raw.get(surface), dict) else {}
            values[surface] = dict((key, _SURFACE_READERS.get(key, _bool)(given.get(key), d))
                                   for key, d in default[surface].items())
        return values

    def to_window(self, values, window, data=None):
        window['metric'] = METRICS.index(values['metric'])
        window['window'] = WINDOWS.index(values['window'])
        window['winrate'] = EXTRAS.index(values['winrate'])
        window['battles'] = EXTRAS.index(values['battles'])
        window['winrateDecimal'] = values['winrateDecimal']
        window['maxFlags'] = values['maxFlags']
        for key in _ALT_KEYS:
            window[_alt_key(key)] = 1 if values['altOnly'][key] else 0
        for mode in MODES:
            teams = values['modes'][mode]
            window[_mode_key(mode)] = _choice_of(TEAM_CHOICES, teams['allies'], teams['enemies'])
        for surface in SURFACES:
            window[_show_key(surface)] = _choice_of(SHOW_CHOICES, values[surface]['rating'],
                                                    values[surface]['flags'])
        for surface in FIGURED:
            window[_figures_key(surface)] = FIGURE_CHOICES.index(values[surface]['figures'])

    def from_window(self, raw, data=None):
        changes = {}
        if isinstance(raw.get('winrateDecimal'), bool):
            changes['winrateDecimal'] = raw['winrateDecimal']
        alt = dict((key, bool(raw[_alt_key(key)])) for key in _ALT_KEYS
                   if _index(raw.get(_alt_key(key)), (False, True)) is not None)
        if alt:
            changes['altOnly'] = alt
        if _index(raw.get('metric'), METRICS) is not None:
            changes['metric'] = METRICS[raw['metric']]
        if _index(raw.get('window'), WINDOWS) is not None:
            changes['window'] = WINDOWS[raw['window']]
        for key in ('winrate', 'battles'):
            if _index(raw.get(key), EXTRAS) is not None:
                changes[key] = EXTRAS[raw[key]]
        if isinstance(raw.get('maxFlags'), (int, float)) and not isinstance(raw.get('maxFlags'), bool):
            changes['maxFlags'] = int(raw['maxFlags'])
        for surface in SURFACES:
            index = _index(raw.get(_show_key(surface)), SHOW_CHOICES)
            if index is not None:
                _, rating, flags = SHOW_CHOICES[index]
                changes[surface] = {'rating': rating, 'flags': flags}
                if surface in AVERAGED:
                    changes[surface]['average'] = rating
        for surface in FIGURED:
            index = _index(raw.get(_figures_key(surface)), FIGURE_CHOICES)
            if index is not None:
                changes.setdefault(surface, {})['figures'] = FIGURE_CHOICES[index]
        modes = {}
        for mode in MODES:
            index = _index(raw.get(_mode_key(mode)), TEAM_CHOICES)
            if index is not None:
                _, allies, enemies = TEAM_CHOICES[index]
                modes[mode] = {'allies': allies, 'enemies': enemies}
        if modes:
            changes['modes'] = modes
        return changes

    def data(self, settings):
        """The preview rows for every surface, drawn with the live badges.

        None of it is a setting, so it rides the data channel rather than the
        window vars: the rows are the mod's own badge markup, computed from the
        drawing handed over at install and the settings as they stand now.
        """
        from unicum.statistics import settings_rows
        from unicum.statistics.reading import Reader
        if self._badges is None:
            return {'preview': {}}
        # The preview asks the ratings readers (metric, figures, win rate), so
        # the store is wrapped the way every ratings surface's is.
        drawing = (self._badges, self._textures, Reader(settings))
        return {'preview': dict((surface, settings_rows.preview_rows(drawing, surface))
                                for surface in settings_rows.PREVIEW_SURFACES)}

    def page(self, ctx, data=None):
        from unicum.statistics import settings_rows
        return settings_rows.page(ctx, data or {})

    def native(self, ctx, data=None):
        from unicum.statistics import settings_rows
        settings_rows.native(ctx, data or {})


SECTION = _Statistics()
