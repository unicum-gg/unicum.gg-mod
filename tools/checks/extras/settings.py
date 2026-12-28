# -*- coding: utf-8 -*-
"""The stored win-rate and battle-count settings, and the window each figure
is read over."""
from __future__ import absolute_import

from checks.common import check


def check_entry_stat():
    """Unlike a rating, these never fall back to the other window."""
    from unicum.core.api.entry import Entry

    entry = Entry(known=True, ratings={'total': {'battles': 22565, 'winrate': 59.5},
                                       'recent': {'battles': None, 'winrate': None}})
    check('a figure comes from the window it was asked for',
          entry.stat('battles', 'total') == 22565)
    check('and a window the server has not filled says so, rather than lying',
          entry.stat('battles', 'recent') is None)
    check('a window that does not exist at all is the same answer',
          entry.stat('battles', 'nonsense') is None)
    check('while a rating still falls back to the career value',
          Entry(known=True, ratings={'total': {'wnx': 3274}, 'recent': {'wnx': None}})
          .rating('wnx', 'recent') == 3274)


def check_extras_setting():
    import os
    import tempfile
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings, validate
    # The win rate and battle-count settings, and the reader that answers which
    # window each is shown over, are the Statistics mod's now: driven with its
    # section registered and read through the Reader the surfaces get.
    from unicum.statistics.settings import SECTION as statistics_section
    from unicum.statistics.reading import Reader
    S = (statistics_section,)

    check('battles are shown over a whole career by default', validate({}, S)['battles'] == 'total')
    check('so is the win rate', validate({}, S)['winrate'] == 'total')
    check('and the win rate is a whole percent', validate({}, S)['winrateDecimal'] is False)
    check('a nonsense value falls back to the default',
          validate({'battles': 'yesterday'}, S)['battles'] == 'total')
    check('and a real one survives', validate({'battles': 'recent'}, S)['battles'] == 'recent')
    check('the decimal survives a round trip',
          validate({'winrateDecimal': True}, S)['winrateDecimal'] is True)

    store_obj = Settings(Session(generation=0),
                         store=os.path.join(tempfile.mkdtemp(), 'settings.json'))
    store_obj.add_section(statistics_section)
    settings = Reader(store_obj)
    check('a fresh install draws both over the career',
          settings.extra('battles', 'battle') == 'total'
          and settings.extra('winrate', 'battle') == 'total')
    check('and to a whole percent', not settings.winrate_decimal())
    settings.update({'battles': 'off'})
    check('off means nothing to draw', settings.extra('battles', 'battle') is None)
    check('and leaves the win rate alone', settings.extra('winrate', 'battle') == 'total')
    # Deliberately NOT tied to the rating: contacts and the profile show a
    # name and a flag by default, and a player who asks for battle counts in
    # the garage means those two screens above all.
    settings.update({'battle': {'rating': False}})
    check('a surface showing flags but no rating still draws them',
          settings.extra('winrate', 'battle') == 'total')
    settings.update({'battle': {'rating': False, 'flags': False}})
    check('a surface turned off entirely draws nothing',
          settings.extra('winrate', 'battle') is None)
    settings.update({'enabled': False})
    check('the mod off draws nothing anywhere',
          settings.extra('winrate', 'contacts') is None)
