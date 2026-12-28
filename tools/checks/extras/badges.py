# -*- coding: utf-8 -*-
"""The Scaleform markup badges drawn beside a rating: the career figures,
the tank a player brought, the grey stand-in, and the text fallbacks."""
from __future__ import absolute_import

from checks.common import check
from checks.extras._helpers import (
    _Entry, _Record, _Scales, _Settings, _VehicleScales, _badges)


def check_extras_badges():
    import os
    import tempfile

    tmp = tempfile.mkdtemp()
    badges = _badges(tmp, _Scales())
    entry = _Entry({'total': {'battles': 161762, 'winrate': 58.7},
                    'recent': {'battles': 72, 'winrate': 52.7}})

    out = badges.extras(entry, _Settings(winrate='total', battles='total'), 'battle')
    check('both figures are drawn as badges, not as text',
          out.count('<IMG') == 2 and '<font' not in out)
    check('the win rate badge is painted on its own band', '59pct.4a92b7.' in out)
    # The one pill with no scale behind it. A colour invented for it would
    # claim a meaning the site does not publish.
    check('the battle count badge takes the one neutral band', '161k.4a4a4a.' in out)
    check('they are separated, since two touching images show a seam', '/> <IMG' in out)
    check('with a leading space, since they follow the rating badge', out.startswith(' '))

    # Named with the width they were drawn at, like every other size in a
    # badge's name: a badge already on disk is never drawn again, so the
    # same figure in a wider column has to be a file nobody has.
    written = sorted(os.listdir(tmp))
    wide = [name for name in written if name.startswith('161k.4a4a4a.')]
    check('each badge is a real file on disk',
          any(name.startswith('59pct.4a92b7.') for name in written) and len(wide) == 1)
    check('and a PNG at that',
          open(os.path.join(tmp, wide[0]), 'rb').read(8) == '\x89PNG\r\n\x1a\n')

    # Drawn once and reused: the whole reason the label is rounded.
    before = len(os.listdir(tmp))
    badges.extras(_Entry({'total': {'battles': 161999, 'winrate': 58.9}}),
                  _Settings(winrate='total', battles='total'), 'battle')
    check('a nearby count reuses the badge already drawn', len(os.listdir(tmp)) == before)

    out = badges.extras(entry, _Settings(winrate='total', battles='total', decimal=True), 'battle')
    check('the decimal setting reaches the badge', '58-7pct.4a92b7.' in out)


def check_vehicle_badges():
    """The pills a battle row shows for the tank its player brought."""
    import tempfile

    badges = _badges(tempfile.mkdtemp(), _VehicleScales())
    settings = _Settings(battles='total')

    out = badges.vehicle(_Record(), settings, 'battle')
    check('the rating on this tank is drawn as a badge',
          'wnx.1934.4a92b7.' in out and out.count('<IMG') == 2)
    check('the count of battles on it comes with it, on the neutral band',
          '70.4a4a4a.' in out)
    check('it leads with a space, like every group that follows a name',
          out.startswith(' '))

    # The same drawing as the career rating: same metric, same value, same
    # file. A second set of files for the same number would drift from the
    # first the day one scale changes.
    check('and the career rating draws the very same file',
          badges.markup('wnx', 1933.6) in out)

    # The tank's whole record, which is what the site sends for a mode it
    # publishes no per-vehicle block about. Still about this tank, so still
    # worth drawing -- in grey, which already means "true, but not the figure
    # you asked for" on the row beside it.
    out = badges.vehicle(_Record(scope='overall'), settings, 'battle')
    check('the tank\'s whole record is drawn, as text rather than pills',
          '<IMG' not in out and '1934' in out and '70' in out)
    check('and it carries its battle count, which a career fallback never does',
          out.count('#8a8a8a') == 2)
    check('a pair the site has never stored draws nothing',
          badges.vehicle(_Record(known=False), settings, 'battle') == '')
    check('and no record at all draws nothing', badges.vehicle(None, settings, 'battle') == '')
    # The one place a surface's choice about battle counts is overridden,
     # and the figure beside it is the reason: a career count is twenty
     # thousand and says nothing a reader did not assume, while a count on one
     # tank is four or four hundred and is the whole difference between a
     # rating worth reading and noise.
    check('the count on this tank is drawn even where career counts are off',
          badges.vehicle(_Record(), _Settings(), 'battle').count('<IMG') == 2)
    check('a tank with no battles on it has only its rating to show',
          badges.vehicle(_Record(battles=0), _Settings(), 'battle').count('<IMG') == 1)
    # A skirmish, a stronghold, the global map: Wargaming's expected values
    # are computed on random battles alone, so those modes have no WN rating
    # per vehicle and never will. The win rate is what survives.
    out = badges.vehicle(_Record(wnx=None), settings, 'battle')
    check('a mode the WN scales do not measure shows the win rate on the tank',
          '59pct.4a92b7.' in out and out.count('<IMG') == 2)
    check('and the rating takes precedence wherever there is one',
          '59pct' not in badges.vehicle(_Record(), settings, 'battle'))
    check('with neither, the count speaks alone',
          badges.vehicle(_Record(wnx=None, winrate=None), settings, 'battle').count('<IMG') == 1)
    check('and a surface showing nothing draws nothing here either',
          badges.vehicle(_Record(), _Settings(rated=False), 'battle') == '')


def check_plain_rating():
    """The grey number a row falls back to, and why it is not a pill."""
    import tempfile

    class Settings(object):
        def __init__(self, value=1933.6):
            self._value = value

        def rating(self, entry, surface):
            return self._value

    badges = _badges(tempfile.mkdtemp(), _VehicleScales())
    out = badges.plain(None, Settings(), 'battle')
    check('the stand-in is text, not a badge', '<IMG' not in out and '1934' in out)
    check('and grey, so it does not read as a figure on a scale', '#8a8a8a' in out)
    check('it leads with a space, like every group that follows a name', out.startswith(' '))
    check('no rating to stand in for draws nothing', badges.plain(None, Settings(None), 'battle') == '')


def check_extras_fallbacks():
    import tempfile
    from unicum.statistics.badges import Badges

    entry = _Entry({'total': {'battles': 161762, 'winrate': 58.7}})
    plain = _badges(tempfile.mkdtemp(), _Scales())

    low = _Entry({'total': {'battles': 10, 'winrate': 48.0}})
    out = plain.extras(low, _Settings(winrate='total'), 'battle')
    check('a win rate off the painted range still shows, as text',
          '48%' in out and '<font' in out)

    # A client whose resource folder was made after it started cannot load
    # any badge; the figures must still reach the player.
    mute = Badges(scales=_Scales(), directory='', drawable=lambda path: False)
    out = mute.extras(entry, _Settings(winrate='total', battles='total'), 'battle')
    check('a client that cannot draw badges falls back to text',
          '59%' in out and '161k' in out and '<IMG' not in out)
    check('and that text is in the client own font', "face='$FieldFont'" in out)

    check('either figure can be off on its own',
          '%' not in plain.extras(entry, _Settings(battles='total'), 'battle'))
    check('both off draws nothing at all', plain.extras(entry, _Settings(), 'battle') == '')
    check('a surface turned off entirely draws nothing',
          plain.extras(entry, _Settings(winrate='total', battles='total', rated=False), 'battle') == '')
    check('a player the server knows nothing about draws nothing',
          plain.extras(_Entry({}, known=False), _Settings(battles='total'), 'battle') == '')
    check('nor does one whose window the server has not filled',
          plain.extras(_Entry({'total': {}}), _Settings(winrate='total', battles='total'), 'battle') == '')
