"""Checks for the Twitch chat: reading IRC lines, what the battle chat shows, and its settings."""

from checks.common import check


def check_twitch():
    from unicum.core.settings import validate
    from unicum.core.settings_window.codec import from_window, to_window
    from unicum.twitch.protocol import Message, format_message, parse_line
    from unicum.twitch.queueing import ChatQueue, linked_channel, linked_url

    line = ('@badge-info=;color=#1E90FF;display-name=Some\\sOne;mod=0 '
            ':someone!someone@someone.tmi.twitch.tv PRIVMSG #unicum :gg <b>wp</b> & co')
    kind, message = parse_line(line)
    check('a chat line gives its display name, colour and text',
          kind == 'message' and message == Message('Some One', '#1E90FF', 'gg <b>wp</b> & co', (), 'someone'))
    check('without tags, the nick is the name', parse_line(
        ':viewer!viewer@viewer.tmi.twitch.tv PRIVMSG #unicum :hi')[1] == Message('viewer', None, 'hi', (), 'viewer'))
    check('a /me keeps its words', parse_line(
        ':viewer!v@v PRIVMSG #unicum :\x01ACTION waves\x01')[1].text == 'waves')
    check('a ping is answered with its server', parse_line('PING :tmi.twitch.tv') == ('ping', ':tmi.twitch.tv'))
    # Twitch says this before it closes a connection on a server it is
    # restarting. Ignoring it left the mod holding a socket nobody was
    # on the other end of, for ten hours (chat.py says more).
    check('a reconnection order is read', parse_line(':tmi.twitch.tv RECONNECT') == ('reconnect', None))
    check('other lines are ignored', parse_line(':tmi.twitch.tv 001 justinfan1 :Welcome, GLHF!') is None)
    check('a colour that is not one is left out',
          parse_line('@color=red;display-name=X :x!x@x PRIVMSG #c :t')[1].color is None)

    html = format_message(Message('A<b>', None, 'x & <font>'))
    check('names and text cannot inject markup',
          'A&lt;b&gt;' in html and 'x &amp; &lt;font&gt;' in html and '<b>' not in html)
    check('the Glitch stands before the name when the icon is installed, else the word',
          format_message(Message('a', None, 'b'), icon=True).startswith(
              '<IMG SRC="img://gui/maps/icons/unicum/twitch.png"')
          and '>Twitch</font>' in format_message(Message('a', None, 'b')))
    check('a long message is cut', len(format_message(Message('a', None, u'x' * 500))) < 400)

    queue = ChatQueue()
    for index in range(4):
        queue.add(Message('a', None, str(index)), in_battle=True)
    check('a few messages are shown two at a time', [m.text for m in queue.take()] == ['0', '1'])
    queue = ChatQueue()
    for index in range(45):
        queue.add(Message('a', None, str(index)), in_battle=True)
    queue.add(Message('a', None, 'garage'), in_battle=False)
    taken = queue.take()
    check('what a battle loading held is caught up faster, the oldest dropped past the queue',
          [m.text for m in taken] == ['5', '6', '7', '8', '9'] and len(queue.pending) == 35)
    check('messages outside a battle are kept but not queued', queue.history[-1].text == 'garage')

    check_battle_opening()
    check_battle_choice()
    check_text_size()

    import copy
    from unicum.core.settings.validating import _merge
    from unicum.twitch import settings as twitch_settings
    from unicum.twitch.settings import PANEL_CHOICES, SECTION as twitch_section
    sections = (twitch_section,)
    check('a channel is read from a name, "#Name" or its link',
          [twitch_section.validate({'twitch': {'channel': value}})['twitch']['channel'] for value in
           ('Unicum_GG', '#unicum_gg', 'https://www.twitch.tv/unicum_gg/', 'no spaces!', 42)] ==
          ['unicum_gg', 'unicum_gg', 'unicum_gg', '', ''])
    # The channel is set by the account link, not typed in the window, so it is
    # not a window variable and does not round trip; the panel choice does.
    values = validate({'twitch': {'channel': 'unicum_gg', 'panel': 'battle'}}, sections)
    window = to_window(values, sections=sections)
    merged = copy.deepcopy(values)
    _merge(merged, from_window(window, sections=sections))
    check('the panel choice goes to the window and back',
          window['twitchPanel'] == PANEL_CHOICES.index('battle')
          and validate(merged, sections) == values)
    # The two settings this one replaces: a tick box for the garage, and the
    # window half of the battle chat's choice, which is how the panel over a
    # battle answered to a line that never mentioned it. Every pair of the old
    # two is one of the four places, so no file loses the panel it had.
    check('the panel keeps the places its two old settings named',
          [twitch_section.validate({'twitch': twitch})['twitch']['panel'] for twitch in
           ({'garage': True, 'battle': 'window'}, {'garage': True, 'battle': 'chat'},
            {'garage': False, 'battle': 'both'}, {'garage': False, 'battle': 'off'},
            {}, {'panel': 'nonsense'})]
          == ['both', 'garage', 'battle', 'off', 'garage', 'garage'])
    # A tick box again, and `battleChat` means what it meant when it last was
    # one, so the oldest files and the newest need no rule between them.
    check('and the battle chat is a tick box again, whichever spelling said so',
          [twitch_section.validate({'twitch': twitch})['twitch']['battleChat'] for twitch in
           ({'battleChat': True}, {'battleChat': False}, {'battle': 'both'},
            {'battle': 'window'}, {'battle': 'off'}, {})]
          == [True, False, True, False, False, True])
    check('a place of its own over a battle is kept, and a bad one dropped',
          [twitch_section.validate({'twitch': {'battlePosition': value}})['twitch']['battlePosition']
           for value in ([40, 500], [-5, 99999], 'x', None)]
          == [[40, 500], [0, 10000], None, None])

    check('the linked channel is read from the player answer',
          linked_channel({'twitchLogin': 'Unicum_GG'}) == 'unicum_gg' and linked_channel({'twitchLogin': None}) == ''
          and linked_channel([]) == '')
    check('the player is asked for by an escaped nickname',
          linked_url('https://unicum.gg/', 'eu', 'a b/c') == 'https://unicum.gg/api/eu/players/a%20b%2Fc')
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings
    import os, tempfile
    settings = Settings(Session(generation=0), store=os.path.join(tempfile.mkdtemp(), 'settings.json'))
    settings.add_section(twitch_section)
    check('without a typed channel, the linked one is followed',
          twitch_settings.channel(settings) == '' and twitch_settings.channel(settings, 'Linked') == 'linked')
    settings.update({'twitch': {'channel': 'typed'}})
    check('a typed channel wins over the linked one', twitch_settings.channel(settings, 'linked') == 'typed')
    settings.update({'enabled': False})
    check('the mod off follows no channel', twitch_settings.channel(settings, 'linked') == ''
          and not twitch_settings.shows_in_battle(settings))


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

    panel_css, panel_js = read('twitch_panel.css'), read('twitch_panel.js')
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

def check_battle_opening():
    """The chat a battle opens on: what was said before it, not an empty screen."""
    from unicum.twitch import queueing as twitch
    from unicum.twitch.protocol import Message
    from unicum.twitch.queueing import _REPLAY, _REPLAY_SECONDS, ChatQueue

    class Clock(object):
        """Stands in for the module's `time`, so an age can be arranged."""

        def __init__(self):
            self.now = 1000.0

        def time(self):
            return self.now

    clock = Clock()
    real, twitch.time = twitch.time, clock
    try:
        queue = ChatQueue()
        for index in range(_REPLAY + 5):
            queue.add(Message('a', None, str(index)), in_battle=False)
        queue.open_battle()
        check('a battle opens on the last of the chat, oldest first',
              [m.text for m in queue.pending] == [str(i) for i in range(5, _REPLAY + 5)])

        queue = ChatQueue()
        queue.add(Message('a', None, 'stale'), in_battle=False)
        clock.now += _REPLAY_SECONDS + 1.0
        queue.add(Message('a', None, 'fresh'), in_battle=False)
        queue.open_battle()
        check('chat from long before the battle is left out', [m.text for m in queue.pending] == ['fresh'])

        queue = ChatQueue()
        queue.add(Message('a', None, 'garage'), in_battle=False)
        queue.add(Message('a', None, 'loading'), in_battle=True)
        queue.open_battle()
        check('what arrived while the battle loaded is shown once, not twice',
              [m.text for m in queue.pending] == ['garage', 'loading'])

        queue = ChatQueue()
        queue.add(Message('a', None, 'not kept'), in_battle=True, keep=False)
        queue.open_battle()
        check('with nothing said before it, a battle opens on an empty chat', not queue.pending)
    finally:
        twitch.time = real

    check_loading_screen_hold()


def check_loading_screen_hold():
    """Nothing is written while the battle loads: that chat goes with the screen."""
    import os
    import tempfile
    from unicum.twitch import chat as twitch
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings
    from unicum.twitch.chat import _LOADING_HOLD, TwitchChat
    from unicum.twitch.protocol import Message
    from unicum.twitch.settings import SECTION as twitch_section

    def loading(shown):
        return type('FiredEvent', (object,), {'ctx': {'isShown': shown}})()

    session = Session(generation=0)
    settings = Settings(session, store=os.path.join(tempfile.mkdtemp(), 'settings.json'))
    settings.add_section(twitch_section)
    chat = TwitchChat(session, settings, None)
    shown = []
    chat._show = shown.extend
    in_battle, twitch._in_battle = twitch._in_battle, lambda: True
    chat_shown, twitch._battle_chat_shown = twitch._battle_chat_shown, lambda: True
    try:
        chat._queue.add(Message('a', None, 'from the garage'), in_battle=False)
        chat._on_avatar()
        chat._flush()
        check('nothing is written while the battle is still loading', not shown)
        chat._on_loading(loading(True))
        chat._flush()
        check('nor while its loading screen is up', not shown)
        chat._on_loading(loading(False))
        chat._flush()
        check('the chat a battle opens on arrives once the loading screen is gone',
              [m.text for m in shown] == ['from the garage'])

        del shown[:]
        chat._on_avatar()
        chat._loading_until -= _LOADING_HOLD + 1.0
        chat._queue.add(Message('a', None, 'later'), in_battle=True)
        chat._flush()
        check('a loading screen that never reports itself over cannot silence a whole battle',
              [m.text for m in shown] == ['later'])
    finally:
        twitch._in_battle = in_battle
        twitch._battle_chat_shown = chat_shown
        session.close()


def check_twitch_badges():
    from unicum.twitch.protocol import Message, format_message, parse_line
    from unicum.twitch.badges import ChatBadges, badges_url, parse_badges, read_badges, res_path

    line = '@badges=subscriber/12,moderator/1;display-name=M :m!m@m PRIVMSG #c :hey'
    check('a chat line names its badges', parse_line(line)[1].badges == ('subscriber/12', 'moderator/1'))
    check('a badge that cannot be a file name is left out',
          parse_badges('subscriber/12,../x/1,vip/,a.b/1,broadcaster/1') == ('subscriber/12', 'broadcaster/1'))
    check('no badges tag, no badges', parse_line(':v!v@v PRIVMSG #c :hi')[1].badges == ())

    badges = read_badges({'badges': [
        {'set': 'subscriber', 'version': '12', 'image1x': 'https://static-cdn.jtvnw.net/a/1', 'channel': True},
        {'set': 'moderator', 'version': '1', 'image1x': 'https://static-cdn.jtvnw.net/b/1', 'channel': False},
        {'set': 'evil', 'version': '1', 'image1x': 'file:///c:/x', 'channel': False},
        {'set': '..', 'version': '1', 'image1x': 'https://x/y', 'channel': False},
    ]})
    check('the badges answer keeps the images it can fetch and file',
          badges == {'subscriber/12': ('https://static-cdn.jtvnw.net/a/1', True),
                     'moderator/1': ('https://static-cdn.jtvnw.net/b/1', False)})
    check('every badge lies in the one folder, a channel image under its login, a global one once for all',
          res_path('license__', 'subscriber/12', True) == 'gui/maps/icons/unicum/twitch/badges/license__.subscriber.12.png'
          and res_path('license__', 'moderator/1', False) == 'gui/maps/icons/unicum/twitch/badges/global.moderator.1.png')
    check('the badges are asked for by channel',
          badges_url('https://unicum.gg/', 'license__') == 'https://unicum.gg/api/twitch/license__/badges')

    html = format_message(Message('M', None, 'hey', ('moderator/1',)), icon=True, badges='<IMG SRC="b"/>')
    check('badges are drawn between the Glitch and the name', '/> <IMG SRC="b"/><font' in html)

    class Session(object):
        def fetch(self, url, callback, timeout=None):
            pass

    known = set(['gui/maps/icons/unicum/twitch/badges/global.moderator.1.png'])
    chat = ChatBadges(Session(), drawable=lambda path: path in known)
    chat.follow('license__')
    markup = chat.markup(('moderator/1', 'vip/1'))
    check('only the badges the client can load are drawn',
          markup.count('<IMG') == 1 and 'global.moderator.1.png' in markup)


def check_linked_channel():
    """The lookup that tells the hangar card whether a Twitch is linked.

    Reported from Discord on 2026-09-24: a player linked Twitch with the game
    running and the card kept offering Connect. The site had answered "no
    channel" at startup, which is a perfectly good answer, and the lookup had
    treated it as final.
    """
    import sys
    from unicum.twitch.queueing import LinkedChannel

    class Player(object):
        name = 'okuni'

    class Clock(object):
        """Just enough BigWorld: who the player is, and what time it is."""

        now = 1000.0

        def player(self):
            return Player()

        def time(self):
            return self.now

    class Response(object):
        def __init__(self, body):
            self.responseCode, self.body = 200, body

    class Session(object):
        def __init__(self):
            self.waiting = []

        def fetch(self, url, callback, timeout=None):
            self.waiting.append(callback)

        def answer(self, body):
            self.waiting.pop()(Response(body))

    clock, session = Clock(), Session()
    held = sys.modules.get('BigWorld')
    sys.modules['BigWorld'] = clock
    try:
        channel = LinkedChannel(session)
        channel.get()
        check('the linked channel is asked for', len(session.waiting) == 1)

        session.answer('{"twitchLogin": null}')
        check('a player with no channel is not called linked', channel.get() == '')
        check('and nothing is asked again within the minute', len(session.waiting) == 0)

        clock.now += 61.0
        check('but the question comes back, so linking mid-session is noticed',
              channel.get() == '' and len(session.waiting) == 1)

        session.answer('{"twitchLogin": "Okuni"}')
        check('a channel, once found, is lower-cased and kept', channel.get() == 'okuni')

        clock.now += 600.0
        channel.get()
        check('and is not asked for again', len(session.waiting) == 0)
    finally:
        if held is None:
            sys.modules.pop('BigWorld', None)
        else:
            sys.modules['BigWorld'] = held


def check_twitch_send():
    import hashlib
    from unicum.core.game_link import connect_url, new_secret, read_me, secret_hash
    from unicum.twitch.sending import command_text, failure_html, failure_of

    check('only a message starting with !t goes to Twitch, without the prefix',
          command_text('!t salut le chat ') == 'salut le chat' and command_text('!T gg') == 'gg'
          and command_text('gg wp') is None and command_text('!t   ') is None and command_text('!tank') is None)
    check('a message longer than Twitch takes is cut', len(command_text('!t ' + 'x' * 900)) == 500)

    class Response(object):
        def __init__(self, code, body):
            self.responseCode, self.body = code, body

    check('a posted message is no failure', failure_of(Response(200, '{"status": "sent"}')) is None)
    check('the reasons a message was not posted are told apart',
          failure_of(Response(401, '{"error": "not_linked"}')) == ('unlinked_client', None)
          and failure_of(Response(403, '{"status": "missing_scope"}')) == ('missing_scope', None)
          and failure_of(Response(200, '{"status": "dropped", "reason": "AutoMod"}')) == ('dropped', 'AutoMod')
          and failure_of(Response(502, 'not json')) == ('failed', None))
    check('a drop reason cannot inject markup', '&lt;b&gt;' in failure_html('dropped', '<b>'))

    secret = new_secret()
    check('the secret is 64 hex characters and only its SHA-256 travels',
          len(secret) == 64 and connect_url('https://unicum.gg/', 'eu', secret)
          == 'https://unicum.gg/api/connect/game/%s?region=eu' % hashlib.sha256(secret).hexdigest()
          and secret not in connect_url('https://unicum.gg', 'eu', secret) and len(secret_hash(secret)) == 64)
    # No Wargaming credential in an address of ours, in any part of it. This
    # one is a barrier rather than a description: the fragment it forbids was
    # shipped, was read by a moderator as the mod handing a token to its own
    # site, and is not to come back. `proof.connect_url` argues it.
    url = connect_url('https://unicum.gg', 'na', secret, '1001')
    check('the linking address carries no Wargaming credential and no fragment',
          url == 'https://unicum.gg/api/connect/game/%s?region=na&account=1001'
          % hashlib.sha256(secret).hexdigest()
          and '#' not in url and 'token' not in url)
    check('the account answer gives its name, Twitch access and channel, a refusal nothing',
          read_me(Response(200, '{"name": "Winnie", "twitch": "ready", "twitchLogin": "License__"}'))
          == ('Winnie', 'ready', 'license__')
          and read_me(Response(200, '{"name": "Winnie", "twitch": "not_linked", "twitchLogin": null}'))
          == ('Winnie', 'not_linked', None)
          and read_me(Response(401, '{"error": "not_linked"}')) is None)


def check_regions():
    from unicum.core.config import region_of
    check('the region follows the client realm, EU for any other',
          [region_of(r) for r in ('EU', 'NA', 'ASIA', 'CT', None)] == ['eu', 'na', 'asia', 'eu', 'eu'])


def check_twitch_receiver():
    from unicum.twitch.sending import RECEIVER_ID, RECEIVER_ORDER, is_twitch_receiver, receiver_vo

    vo = receiver_vo()
    check('the Twitch receiver sorts after the client receivers on both sides',
          vo['orderIndex'] == RECEIVER_ORDER > 3 and vo['clientId'] == RECEIVER_ID and vo['isEnabled'])
    receivers = [(1, None, True), (2, None, True), (RECEIVER_ID, None, True)]
    check('only the Twitch receiver index sends to Twitch',
          is_twitch_receiver(receivers, 2) and not is_twitch_receiver(receivers, 0)
          and not is_twitch_receiver(receivers, 5) and not is_twitch_receiver(None, 0))


def check_echo_guard():
    from unicum.twitch.queueing import EchoGuard

    guard = EchoGuard()
    guard.expect(u'gg', 100.0)
    check('a message sent from the game is not shown again when Twitch echoes it',
          guard.consume('license__', 'license__', u'gg', 101.5)
          and not guard.consume('license__', 'license__', u'gg', 102.0))
    guard.expect(u'hello', 200.0)
    check('someone else saying the same is shown', not guard.consume('viewer', 'license__', u'hello', 201.0))
    check('an echo that never came is forgotten', not guard.consume('license__', 'license__', u'hello', 260.0))


def check_own_message():
    from unicum.twitch.protocol import (Message, appearance_of, own_message,
                                        parse_line)

    first = own_message(None, 'license__', u'gg')
    check('before any of their messages, the player wears the broadcaster badge',
          first == Message('license__', None, u'gg', ('broadcaster/1',), 'license__'))
    seen = parse_line('@badges=broadcaster/1,subscriber/12;color=#FF4500;display-name=License__ '
                      ':license__!license__@license__ PRIVMSG #license__ :hi')[1]
    shown = own_message(appearance_of(seen), 'license__', u'gg')
    check('then with the name, colour and badges Twitch last showed them with',
          shown == Message('License__', '#FF4500', u'gg', ('broadcaster/1', 'subscriber/12'), 'license__'))
    check('while the channel is unknown, the message still has a name',
          own_message(None, '', u'gg').name == 'You')
    check('an appearance from another channel is not used',
          own_message(appearance_of(seen), 'other', u'gg').badges == ('broadcaster/1',))


def check_twitch_panel():
    from unicum.twitch.protocol import Message
    from unicum.twitch.garage import state

    class Settings(object):
        """The twitch settings as validate() makes them, with a few set here.

        Built from the defaults rather than written out, because state() reads
        them by name: a dict written by hand went stale the first time a key
        was added to the settings, and took the suite down with a KeyError
        instead of failing a check.
        """

        def __getitem__(self, key):
            from unicum.twitch.settings import SECTION as twitch_section
            if key == 'enabled':
                return True
            return dict(twitch_section.validate({})['twitch'], garageCollapsed=True,
                        garagePosition=None, garageSize=[400, 300], panelText='large')

    class Chat(object):
        channel = 'license__'
        joined = True
        history = [Message('Viewer', '#FF0000', u'gg', ('moderator/1',), 'viewer'),
                   Message('license__', None, u'thanks', (), 'license__')]

        def badge_sources(self, badges):
            return ['gui/maps/icons/unicum/twitch/badges/global.%s.png' % key.replace('/', '.') for key in badges]

    class Link(object):
        secret = None

    data = state(Settings(), Chat(), Link(), 'img://gui/maps/icons/unicum/twitch.png')
    check('the garage panel gets the chat with its badges as images, and the player own lines marked',
          data['messages'][0]['badges'] == ['img://gui/maps/icons/unicum/twitch/badges/global.moderator.1.png']
          and not data['messages'][0]['own'] and data['messages'][1]['own']
          and data['collapsed'] and not data['linked'] and data['channel'] == 'license__')
    check('the panel is told whether the chat is joined', data['joined'])
    check('and how big to draw the chat, which the panel turns into a class',
          data['textSize'] == 'large')
    check('the panel is told how large the player made it', data['size'] == [400, 300])


def check_panel_position():
    from unicum.core.settings import validate
    from unicum.twitch.garage import parse_position
    from unicum.twitch.settings import SECTION as twitch_section
    sections = (twitch_section,)

    check('a dragged panel position is read in rem, and anything else puts it back in its place',
          parse_position('1200.4,310') == [1200, 310] and parse_position('') is None
          and parse_position('a,b') is None and parse_position(None) is None)
    check('the panel position survives the settings file, and a bad one is dropped',
          validate({'twitch': {'garagePosition': [40, 50]}}, sections)['twitch']['garagePosition'] == [40, 50]
          and validate({'twitch': {'garagePosition': 'left'}}, sections)['twitch']['garagePosition'] is None)


def check_panel_size():
    from unicum.core.settings import validate
    from unicum.twitch.garage import parse_size
    from unicum.twitch.settings import MAX_PANEL, MIN_PANEL, SECTION as twitch_section
    sections = (twitch_section,)

    check('a panel dragged by its corner is read in rem, and anything else puts its size back',
          parse_size('400.6,301') == [401, 301] and parse_size('') is None
          and parse_size('wide,tall') is None and parse_size(None) is None)
    check('a size is held between what a chat needs and what a screen holds',
          parse_size('10,10') == list(MIN_PANEL) and parse_size('9000,9000') == list(MAX_PANEL))
    check('the panel size survives the settings file, and a bad one is dropped',
          validate({'twitch': {'garageSize': [400, 300]}}, sections)['twitch']['garageSize'] == [400, 300]
          and validate({'twitch': {'garageSize': 'large'}}, sections)['twitch']['garageSize'] is None)


def check_channel_label():
    from unicum.twitch.settings import channel_label

    check('the Twitch section names the channel followed, and says when writing needs Connect',
          channel_label(u'license__', True) == u'Channel: license__'
          and channel_label(u'license__', False) == u'Channel: license__ (Connect to write in it)'
          and channel_label(u'', False) == u'Channel: not linked')



def check_links_per_account(workdir):
    import json
    import os
    from unicum.core.game_link import GameLink, connect_url, read_store

    class Session(object):
        def repeat(self, interval, callback):
            pass

        def fetch(self, *args, **kwargs):
            pass

    secret_a, secret_b = 'a' * 64, 'b' * 64
    store = os.path.join(workdir, 'account-links.json')
    with open(store, 'w') as handle:
        json.dump({'secret': secret_a}, handle)
    logged_in = ['1001']
    link = GameLink(Session(), store=store, account_id=lambda: logged_in[0])
    link._follow_account()
    # It used to be handed to whoever signed in first, which is a guess about
    # whose it was, and a wrong guess signed that account's uploads and the
    # deletion of its loadouts with somebody else's link. The account links
    # itself instead, in one click, and then the link is theirs by
    # construction. Wargaming's review refused three releases over links and
    # requests acting for an account that did not own them.
    check('a link saved before links were per account is given to nobody',
          link.secret is None
          and read_store(json.load(open(store)))[0].get('1001') is None)
    # So the account links itself, which is the one click the garage offers,
    # and from here the two accounts are told apart by their own links.
    link._linked('1001', secret_a, 'First', 'ready')
    check('an account that links itself holds its own secret',
          link.secret == secret_a
          and read_store(json.load(open(store)))[0] == {'1001': secret_a})
    logged_in[0] = '2002'
    link._follow_account()
    check('another account logged in reads as not linked', link.secret is None)
    link._linked('2002', secret_b, 'Other', 'ready')
    link.hide_card()
    logged_in[0] = '1001'
    link._follow_account()
    check('switching back finds the first account link, and its card still shown',
          link.secret == secret_a and not link.card_hidden)
    logged_in[0] = '2002'
    link._follow_account()
    check('the card closed on one account stays closed for it', link.card_hidden and link.secret == secret_b)
    link.show_card()
    check('the settings window brings a closed card back', not link.card_hidden)
    logged_in[0] = '1001'
    link._follow_account()
    link.show_card()
    check('bringing back a card that is shown changes nothing', not link.card_hidden)
    logged_in[0] = '2002'
    link._follow_account()
    check('the site is told which account the game is logged in with',
          '&account=2002' in connect_url('https://unicum.gg', 'eu', secret_b, '2002'))


def check_unlinked_client_has_no_credential(workdir):
    """A client nobody signed in for signs nothing, and old proofs are not used.

    It used to sign with a secret the site minted in exchange for a Wargaming
    token, so that uploads worked for every player and not only the ones who
    linked. Wargaming's developer rules forbid that exchange outright -- "It
    is strictly prohibited to pass access token or any private user data to
    third parties" -- and a release was rejected over it on 2026-12-08.

    Two things are asserted here. An unlinked client has nothing to sign with,
    which is the whole behaviour change. And an account.json written by an
    older version, which still carries the `proofs` it was given, is read
    without them and saved without them: those secrets were bought with a
    token that should never have left the device, and keeping them would be
    keeping the proceeds.
    """
    import json
    import os

    from checks.common import REPO
    from unicum.core.game_link import GameLink

    class Session(object):
        def repeat(self, interval, callback):
            pass

        def callback(self, delay, func):
            pass

        def fetch(self, *args, **kwargs):
            pass

    minted = 'u1.eyJyIjoiZXUiLCJhIjoxMDAxfQ.c2lnbmF0dXJlLWhlcmU'
    link_secret = 'a' * 64

    store = os.path.join(workdir, 'unlinked.json')
    with open(store, 'w') as handle:
        json.dump({'links': {'1001': link_secret}, 'proofs': {'2002': minted}}, handle)
    logged_in = ['1001']
    link = GameLink(Session(), store=store, account_id=lambda: logged_in[0])
    link._follow_account()
    check('a linked account still signs its uploads with its link',
          link.secret == link_secret)
    logged_in[0] = '2002'
    link._follow_account()
    check('an account with no link has nothing to sign with',
          link.secret is None)
    check('and the mod can no longer ask the client for a token at all',
          not os.path.exists(os.path.join(REPO, 'src/unicum/core/game_link/minted.py')))
    link._save()
    kept = json.load(open(store))
    check('a proof an older version stored is dropped rather than carried on',
          'proofs' not in kept and kept['links'] == {'1001': link_secret})


def check_account_in_battle():
    """Which account the client is logged in with, in a battle it started in.

    databaseID lives on the lobby's player entity and the avatar carries
    none, so a client that reconnects straight into a battle, after a crash
    or a restart, has had no lobby to ask: the account read as unknown for
    the whole battle, which left no name, no card, and a Twitch chat it
    could read but not write in. The arena knows, the server having named
    the account on the player's own vehicle.
    """
    import sys
    import types
    from checks.fakes import FakeVInfo
    from unicum.core.game_link import proof

    class FakeArenaDP(object):
        def getVehicleInfo(self, vID=None):
            """The player's own vehicle, which is what no vID means (arena_dp.py)."""
            return FakeVInfo(4242)

    class FakeProvider(object):
        def getArenaDP(self):
            return FakeArenaDP()

    class FakeAccount(object):
        """The lobby's player entity, which carries the id itself."""
        databaseID = 1001

    bigworld, dependency = sys.modules['BigWorld'], sys.modules['helpers.dependency']
    held, instance = sys.modules.get('skeletons.gui.battle_session'), dependency.instance
    try:
        session = types.ModuleType('skeletons.gui.battle_session')
        session.IBattleSessionProvider = type('IBattleSessionProvider', (object,), {})
        sys.modules['skeletons.gui.battle_session'] = session
        sys.modules['skeletons.gui'].battle_session = session
        replay = types.ModuleType('BattleReplay')
        replay.g_replayCtrl = type('ReplayCtrl', (object,), {'isPlaying': False})()
        sys.modules['BattleReplay'] = replay
        provider = FakeProvider()
        # Still keyed by interface: asking for the wrong service has to fail
        # here as loudly as it does in the rest of the suite.
        dependency.instance = lambda interface: (provider
                                                 if interface is session.IBattleSessionProvider
                                                 else instance(interface))

        check('in a battle the arena says which account the player is',
              proof.current_account_id() == '4242')
        bigworld.player = lambda: FakeAccount()
        check('and a lobby still answers for itself', proof.current_account_id() == '1001')
        del bigworld.player
        replay.g_replayCtrl.isPlaying = True
        check('a replay is never read as an account, being whoever recorded it',
              proof.current_account_id() is None)
    finally:
        dependency.instance = instance
        sys.modules.pop('BattleReplay', None)
        if held is None:
            sys.modules.pop('skeletons.gui.battle_session', None)
            delattr(sys.modules['skeletons.gui'], 'battle_session')
        else:
            sys.modules['skeletons.gui.battle_session'] = held
        if 'player' in bigworld.__dict__:
            del bigworld.player

def check_error_reporting():
    """The mod hands its logged exceptions to an error reporter, when one is installed."""
    import logging
    import sys
    from unicum.core import reporting
    from unicum.core.runtime.session import Session

    class FakeReporter(object):
        def __init__(self):
            self.calls = []

        def report_exception(self, mod_name, mod_version, exc_info, context, source):
            self.calls.append((mod_name, mod_version, exc_info[0], context, source))

        def ours(self):
            # The session this check installs, told apart from the mod's own,
            # which the harness started earlier and reports under its version.
            return [call for call in self.calls if call[1] == VERSION]

    VERSION = '9.9.9'
    session = Session(generation=0)
    logger = logging.getLogger('unicum.checks.reporting')
    reporter = FakeReporter()
    sys.modules['gui.mods.mod_error_reporter'] = reporter
    entry = type(sys)('gui.mods.mod_unicum')
    sys.modules['gui.mods.mod_unicum'] = entry
    try:
        reporting.install(session, VERSION)
        logger.info('nothing to report')
        check('a message without an exception is not reported', not reporter.ours())
        try:
            raise ValueError('boom')
        except ValueError:
            logger.exception('something failed')
        check('the released entry point is what an error is reported under',
              len(reporter.ours()) == 1 and reporter.ours()[0][0] == 'gui.mods.mod_unicum'
              and reporter.ours()[0][2] is ValueError)
        check('the report carries which logger failed and what it said',
              reporter.ours()[0][3]['logger'] == 'unicum.checks.reporting'
              and reporter.ours()[0][3]['message'] == 'something failed')

        del sys.modules['gui.mods.mod_unicum']
        sys.modules['gui.mods.mod_unicum_dev'] = type(sys)('gui.mods.mod_unicum_dev')
        try:
            raise ValueError('again')
        except ValueError:
            logger.exception('failed again')
        check('the development bootstrap is reported under its own name',
              reporter.ours()[-1][0] == 'gui.mods.mod_unicum_dev')

        del sys.modules['gui.mods.mod_error_reporter']
        before = len(reporter.ours())
        try:
            raise ValueError('nobody listening')
        except ValueError:
            logger.exception('failed with no reporter installed')
        check('without a reporter installed, nothing is sent', len(reporter.ours()) == before)

        session.close()
        sys.modules['gui.mods.mod_error_reporter'] = reporter
        try:
            raise ValueError('after the session')
        except ValueError:
            logger.exception('failed after the session closed')
        check('a closed session reports nothing more', len(reporter.ours()) == before)
    finally:
        session.close()
        for name in ('gui.mods.mod_error_reporter', 'gui.mods.mod_unicum', 'gui.mods.mod_unicum_dev'):
            sys.modules.pop(name, None)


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


def check_borrowed_decor():
    """The account card and the Twitch panel are drawn by the hangar.

    Painted by us they were both wrong, and in the same way: a fill and a
    border read off `background-color`, which is not where a hangar card keeps
    either. A card's fill is a border-image of the ui_kit's noise, and its
    hover moves three layers at once. So both wear the hangar's own classes and
    the values stay the client's. Those class names carry a per-build hash,
    which is why none of them may be written down in our own files.
    """
    import os
    import re
    from checks.common import REPO

    # One file from each mod: the card is the core's and the panel is
    # Twitch's, and they wear the same borrowed hangar classes.
    def read(mod, name):
        with open(os.path.join(REPO, 'src', 'unicum', mod, 'web', 'hangar', name)) as handle:
            return handle.read()

    card_js, card_css = read('core', 'account_card.js'), read('core', 'account_card.css')
    panel_js, panel_css = read('twitch', 'twitch_panel.js'), read('twitch', 'twitch_panel.css')

    # A hashed class name, as opposed to the documenting comments, which spell
    # the hash `<h>`, and to the stable halves the code looks the classes up by.
    hashed = re.compile(r'(?:Card|QuestCard)_[A-Za-z_]*[0-9a-f]{6,}\b')

    def written_down(text, css):
        bare = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
        if not css:
            bare = re.sub(r'//[^\n]*', '', bare)
        return hashed.findall(bare)

    for name, text, css in (('account_card.css', card_css, True),
                            ('account_card.js', card_js, False),
                            ('twitch_panel.css', panel_css, True),
                            ('twitch_panel.js', panel_js, False)):
        check('%s names no class of the client\'s, which would last one build' % name,
              not written_down(text, css))

    # What they look up instead, each the half of a class name that survives a
    # build: the card takes all three layers and the two classes the hover
    # hangs off, the panel takes the one layer that draws a card at rest.
    for needle in ('hoverBg', 'Card_border_', 'Card_borderHelper_', 'Card_card__enabled_'):
        check('the card finds the decor by "%s"' % needle, needle in card_js)
    check('the panel takes the layer that draws a card at rest',
          'Card_borderHelper_' in panel_js and 'Card_borderHelper_' in panel_css)
    # A chat panel is not a button, and the hangar lights a card up because a
    # card opens something.
    check('and not the hover a card has', 'Card_card__enabled_' not in panel_js)

    # A mission card's edge at rest is this one layer: the Card_border_ beside
    # it is transparent until the pointer arrives and the veil is at 0. So the
    # panel wears the same border as the card only by writing no strength of
    # its own and taking the client's, whatever a build changes it to. Every
    # value tried here instead -- a widget's full strength, the .45 the client
    # gives a card under the pointer -- read as a lighter edge than the card's,
    # because that is exactly what it was.
    layer_rule = panel_css.split('[class*="Card_borderHelper_"]')[-1].split('}')[0]
    # Without the comments: the one above says the word out loud.
    layer_decls = re.sub(r'/\*.*?\*/', '', layer_rule, flags=re.S)
    check("the panel writes no strength of its own, so its border is the card's",
          'opacity' not in layer_decls)
    check('and pins it over its border rather than inside it', '-1rem' in layer_rule)

    # The panel's border holds its box: the list's height is the panel's less
    # the header, the footer and those two rems, so the border stays declared
    # and the fallback only colours it in.
    check('the panel keeps its border declared and transparent',
          'border: 1rem solid rgba(255, 255, 255, 0)' in panel_css)
    check('and the fallback colours it rather than adding one',
          'border-color:' in panel_css.split('__plain')[-1])

    # render rewrites className outright, so a class merely added to the node
    # is dropped by the next render, and the next chat message to arrive is a
    # render. That is what left the chat window with no edge at all: its
    # fallback class was wiped on the first draw, and the border underneath is
    # declared transparent, so nothing was left to see.
    composed = panel_js.split('root.className = "UnicumTwitchPanel"')[-1].split(';')[0]
    check('the panel composes its edge class into every render',
          'state.decor.base' in composed and 'UnicumTwitchPanel__plain' in composed)
    # The window has an edge of its own and needs no fallback fill behind it.
    check('and leaves the fallback to the garage, which is the only place it fits',
          'windowed ? ""' in composed)

    # The window can borrow nothing: no card to read a class off, and
    # TwitchWindow.html links no stylesheet to hold the rule. So it grafts the
    # layer and carries the texture, and these are the only values in the mod
    # copied from the hangar's sheet rather than taken from it.
    noise_rule = panel_css.split('.UnicumTwitchPanel_noise {')[-1].split('}')[0]
    check('the window grafts its own noise layer, at the client values',
          'UnicumTwitchPanel_noise' in panel_js and 'PANEL_ICONS.card_noise' in panel_js
          and '1/1rem repeat' in panel_js
          and 'opacity: 0.25' in noise_rule and 'z-index: 1' in noise_rule
          and '-1rem' in noise_rule)
    check('and only in the window, the garage having the hangar to borrow from',
          'windowed && PANEL_ICONS.card_noise' in panel_js)
    # Only the ring a slice of 1 samples: the whole texture is 66 KB.
    # The panel's own image, so it lives with the panel.
    ring = os.path.join(REPO, 'src', 'unicum', 'twitch', 'web', 'hangar',
                        'panel_icons', 'card_noise.png')
    check('the texture it carries is the ring alone',
          os.path.exists(ring) and os.path.getsize(ring) < 8000)

    # Nothing to borrow from: a hangar showing no mission, and the Twitch
    # window of the battle queue, which is a window of the client's own.
    check('the card falls back to a plain look of its own',
          'UnicumAccountCard__plain' in card_js and '.UnicumAccountCard__plain' in card_css)
    check('so does the panel',
          'UnicumTwitchPanel__plain' in panel_js and '.UnicumTwitchPanel__plain' in panel_css)

    # The borrowed layer covers the whole of either, so the content has to
    # claim its place over it: the hangar's own cards carry the same line.
    check('the card\'s content sits above the borrowed layers', 'z-index: 2' in card_css)
    check('the panel\'s does too', 'z-index: 2' in panel_css)

    # The hangar gives its mission column 241rem or 319rem depending on the
    # screen, so neither may hold a width of its own as the answer.
    check('both measure the hangar\'s mission column',
          'function column(' in card_js and 'function column(' in panel_js)
