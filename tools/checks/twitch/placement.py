# -*- coding: utf-8 -*-
"""Where the Twitch chat shows in battle and how big it is drawn, and the
window the garage panel becomes on the battle-queue screen."""
from __future__ import absolute_import

from checks.common import check


def check_battle_choice():
    """Where the Twitch chat shows in battle, and the window's own place over one."""
    import os
    import tempfile
    from checks.common import REPO
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings
    from unicum.twitch import settings as twitch_settings
    from unicum.twitch.settings import PANEL_CHOICES, SECTION as twitch_section, _PANEL_LABELS
    from unicum.twitch.garage import PanelRect
    from unicum.twitch.window.placing import (battle_place, units_per_rem,
                                              window_place)

    check('every panel place has a label of its own',
          len(_PANEL_LABELS) == len(PANEL_CHOICES) == 4)


    settings = Settings(Session(generation=0), store=os.path.join(tempfile.mkdtemp(), 'settings.json'))
    settings.add_section(twitch_section)

    def shows(place):
        settings.update({'twitch': {'panel': place}})
        return (twitch_settings.shows_in_garage(settings), twitch_settings.shows_window_in_battle(settings))

    check('each panel place turns on only what it names',
          [shows(place) for place in PANEL_CHOICES]
          == [(False, False), (True, False), (False, True), (True, True)])
    # The two lines are each other's business and nobody else's: the panel in
    # battle used to live inside the battle chat's choice, so one could not be
    # had without a word about the other.
    settings.update({'twitch': {'panel': 'off', 'battleChat': True}})
    check('the battle chat stands without the panel, and the panel without it',
          twitch_settings.shows_in_battle(settings) and not twitch_settings.shows_window_in_battle(settings))
    settings.update({'twitch': {'panel': 'battle', 'battleChat': False}})
    check('and the other way round',
          twitch_settings.shows_window_in_battle(settings) and not twitch_settings.shows_in_battle(settings))
    settings.update({'twitch': {'panel': 'both', 'battleChat': True}, 'enabled': False})
    check('the mod off shows the chat neither way',
          not twitch_settings.shows_in_battle(settings) and not twitch_settings.shows_window_in_battle(settings)
          and not twitch_settings.shows_in_garage(settings))

    # 644 hangar pixels for 322 rem: two pixels to the rem, and the hangar is
    # as wide as the main window, so a rem is worth two of its units as well.
    rect = PanelRect(left=0, top=0, width=644, height=440, screen_width=1920, screen_height=1080,
                     folded=False, rem_width=322, rem_height=220, own_left=0, own_top=0)
    panel = units_per_rem(rect, (1920, 1080), (322, 220), None)
    check('a rem is measured on the garage panel, once it has reported', panel == 2.0)
    check('over a battle the window goes where the player dragged it to there',
          battle_place([50, 60], (1920, 1080), (322, 220), panel) == (100, 120))
    # The garage panel's own corner is the minimap's in battle, so a window with
    # no place of its own takes the one window_place gives an unknown window:
    # the right of the screen halfway down, clear of the minimap and the ears.
    check('and without one, to the right of the screen halfway down',
          battle_place(None, (1920, 1080), (322, 220), panel)
          == window_place(None, (1920, 1080), (322, 220)) == (1552, 430))

    # A client that starts in a battle, which is what a reconnect after a crash
    # or a restart is, has never drawn a hangar. Nothing could say what a rem
    # was worth, so the place the player chose was thrown away and the window
    # sprang back to the fallback on the next tick. Its own page is the measure
    # left: it is laid out at the size in rem the state gives it.
    page = units_per_rem(None, (1920, 1080), (644, 440), [322, 220])
    check('without a garage the window measures a rem on its own page', page == 2.0)
    check('so the place the player chose survives a battle the client started in',
          battle_place([50, 60], (1920, 1080), (322, 220), page) == (100, 120))
    # _end_gesture writes the place by this same division, so a drag comes back
    # to the pixel it was let go at, whichever of the two did the measuring.
    check('the place it writes and the place it reads are the same place',
          battle_place([int(round(900 / page)), int(round(500 / page))],
                       (1920, 1080), (322, 220), page) == (900, 500))
    check('and with nothing to measure at all it falls back rather than guess',
          units_per_rem(None, (1920, 1080), (322, 220), None) is None
          and battle_place([50, 60], (1920, 1080), (322, 220), None)
          == window_place(None, (1920, 1080), (322, 220)))

    def read(name):
        with open(os.path.join(REPO, 'src', 'unicum', 'twitch', 'window', name)) as handle:
            return handle.read()

    where, placing, window = read('where.py'), read('placing.py'), read('window.py')
    # The garage panel's setting used to gate the window everywhere, a battle
    # included, so the choice could not have been asked for there.
    check('the window asks the setting that goes with where the player is',
          'shows_in_garage(self._settings) and self._wanted()' not in where
          and 'return twitch_settings.shows_window_in_battle(self._settings)' in where
          and 'if self._loading:' in where)
    # Taken after _PANEL_ITEMS, a move over a battle would carry the garage
    # panel along with it and lose the place the player chose there.
    check('a move over a battle is taken before the garage panel sees it',
          placing.index("item == 'twitchMove' and self._own_place()")
          < placing.index('elif item in _PANEL_ITEMS:'))
    # _in_battle() is true on a loading screen as well, and there the window
    # still stands at the garage panel's place: a drag taken for the battle's
    # own place would be saved and then snap back on the next tick. So every
    # site that reads or writes a place asks the one predicate.
    check('every place over a battle asks the one predicate',
          'def _own_place(self):' in placing
          and placing.count('self._own_place()') == 3
          and window.count('self._own_place()') == 2)
    # battle_place used to take the garage panel's rect and throw the place
    # away when there was none, which is every battle a reconnected client
    # starts in: the window has to be able to place itself without a hangar.
    own = placing.split('def battle_place')[1].split('\ndef ')[0]
    check('the battle place no longer waits on a garage that may never come',
          'def battle_place(position, main_size, window_size, per_rem)' in placing
          and 'rect' not in own)
    check('and the place written and the place read take the one measure',
          'def units_per_rem(' in placing and 'def _per_rem(self):' in placing
          and 'own_per_rem = self._per_rem()' in placing
          and 'self._per_rem()' in window)


def check_text_size():
    """How big the chat is drawn, in the panel and in the game's own battle chat.

    Two renderers, two settings, and one thing they owe each other: the step
    called normal has to leave both exactly as they were, so a player who
    never opens this sees nothing change.
    """
    import os
    from checks.common import REPO
    from unicum.core.settings import validate
    from unicum.core.settings_window.codec import from_window, to_window
    from unicum.twitch.settings import (TEXT_SIZE_CHOICES, SECTION as twitch_section,
                                        _TEXT_SIZE_LABELS as TEXT_SIZE_LABELS)
    from unicum.twitch.protocol import Message, format_message
    sections = (twitch_section,)

    check('every text size step has a label of its own',
          len(TEXT_SIZE_LABELS) == len(TEXT_SIZE_CHOICES) == 4)
    values = validate({'twitch': {'panelText': 'larger', 'battleText': 'nonsense'}}, sections)
    check('a step that is not one falls back to the step that changes nothing',
          values['twitch']['panelText'] == 'larger'
          and values['twitch']['battleText'] == 'normal')
    bare = validate({'twitch': {'channel': 'someone'}}, sections)['twitch']
    check('and a settings file written before the setting existed reads as normal',
          bare['panelText'] == 'normal' and bare['battleText'] == 'normal')
    check('both steps go to the window by index and come back',
          to_window(values, sections=sections)['twitchPanelText'] == TEXT_SIZE_CHOICES.index('larger')
          and from_window({'twitchPanelText': 0, 'twitchBattleText': 2}, sections=sections)['twitch']
          == {'panelText': 'small', 'battleText': 'large'})
    check('an index out of range is ignored',
          'twitch' not in from_window({'twitchPanelText': 9}, sections=sections))

    # The battle chat asks the game for a step up or down from the size it
    # draws with, because that size follows the player's interface scale and a
    # number of ours would fight it. At normal it asks for nothing at all.
    message = Message('viewer', None, 'hello', (), 'viewer')
    plain = format_message(message)
    check('a battle chat line carries no size at normal',
          'font size' not in plain and format_message(message, size='normal') == plain)
    check('and a step asks the chat for one, relative to the size the game draws',
          "<font size='+2'>" in format_message(message, size='large')
          and "<font size='+4'>" in format_message(message, size='larger')
          and "<font size='-2'>" in format_message(message, size='small'))
    wrapped = format_message(message, size='large')
    check('with the whole line inside it, the name and the text both',
          wrapped.startswith("<font size='+2'>") and wrapped.endswith('</font>')
          and plain in wrapped)

    def read(name):
        with open(os.path.join(REPO, 'src', 'unicum', 'twitch', 'web', 'hangar', name)) as handle:
            return handle.read()

    # The panel sheet is two files now (twitch_panel.css + its .list half,
    # split for the 400-line limit); the hangar reads both in order, so the
    # checks below read them as the one sheet they compose into.
    panel_css = read('twitch_panel.css') + read('twitch_panel.list.css')
    panel_js = read('twitch_panel.js')
    # A class composed in the render, not a property set on the node:
    # renderFrame rewrites className outright, and the panel has already lost
    # a layer that way (check_borrowed_decor).
    composed = panel_js.split('root.className = "UnicumTwitchPanel"')[-1].split(';')[0]
    check('the panel composes its text size class into every render',
          'TEXT_CLASSES[data.textSize]' in composed)
    check('and the steps the script names are the steps the sheet styles',
          all(('.UnicumTwitchPanel__text_%s {' % step) in panel_css
              for step in TEXT_SIZE_CHOICES if step != 'normal')
          and 'text_normal' not in panel_css + panel_js)
    # One number per step, on the root, and the rules derive the rest from it,
    # so a step cannot be half applied. 18 = 14 + 4 and 16 = 14 + 2 are the
    # sheet's own figures, kept as the relation they always were.
    check('the chat rules take their size from that one property',
          'font-size: var(--chat-text);' in panel_css
          and 'line-height: calc(var(--chat-text) + 4rem);' in panel_css
          and panel_css.count('calc(var(--chat-text) + 2rem)') == 2)
    check('and normal is the size the sheet always drew',
          '--chat-text: 14rem;' in panel_css)
    with open(os.path.join(REPO, 'src', 'unicum', 'twitch', 'garage.py')) as handle:
        check("the panel's state carries the step, or no class is ever composed",
              "'textSize': settings['twitch']['panelText']" in handle.read())


def check_twitch_window():
    """The Twitch window on the queue screen: the garage panel's state, place and size."""
    from unicum.twitch.garage import PanelRect, parse_rect
    from unicum.twitch.window.placing import (parse_size, resized,
                                              window_place, window_state)
    from unicum.twitch.window.where import is_queue_route

    rect = parse_rect('1500,600,322,220,1920,1080,0,322,220,1552,700')
    check('the garage panel reports its box, the screen, the fold, its size in rem and its own place',
          rect == PanelRect(1500, 600, 322, 220, 1920, 1080, False, 322, 220, 1552, 700))
    check('a report of an older shape or with an empty box is left out',
          parse_rect('1500,600,322,220,1920,1080,0,322,220') is None
          and parse_rect('1,2,0,4,5,6,0,7,8,9,10') is None and parse_rect(None) is None)
    state = window_state({'position': [10, 20], 'size': [400, 300], 'collapsed': True}, rect, 'fr')
    check('the window holds the panel in its corner at the garage panel\'s size, folded as it is',
          state == {'position': None, 'size': [322, 220], 'collapsed': True, 'lang': 'fr', 'covered': False,
                    'moved': True})
    check('the reset arrow shows only for a place or a size of the player\'s',
          window_state({'position': None, 'size': None}, rect)['moved'] is False)
    check('a resize keeps to the panel\'s bounds and to the room on screen',
          resized((322, 220), (100, -500), (2000, 2000)) == (422, 120)
          and resized((322, 220), (5000, 5000), (700, 900)) == (700, 900))
    check('every battle queue opens the window, and nothing else does',
          is_queue_route('subScope/subLayer/battleQueue/battleQueue')
          and is_queue_route('subScope/subLayer/battleQueue/battleStrongholdsQueue')
          and not is_queue_route('subScope/subLayer/hangar') and not is_queue_route('battleQueue')
          and not is_queue_route('subScope/subLayer/comp7/hangar/{root}') and not is_queue_route(None))
    check('before the garage panel has said, the window keeps the settings\' size',
          window_state({'position': None, 'size': [400, 300]}, None)['size'] == [400, 300])
    check('the window goes where the garage panel was, in the window system\'s units',
          window_place(rect, (1280, 720), (215, 147)) == (1000, 400))
    check('it stays on screen',
          window_place(PanelRect(1900, 1000, 322, 220, 1920, 1080, False, 322, 220, 0, 0), (1920, 1080), (322, 220))
          == (1598, 860))
    check('without a report, the right of the screen, halfway down',
          window_place(None, (1920, 1080), (322, 220)) == (1552, 430))
    check('the page\'s size is read in pixels, and nothing else',
          parse_size('322,220') == (322, 220) and parse_size('0,5') is None and parse_size('x') is None)
