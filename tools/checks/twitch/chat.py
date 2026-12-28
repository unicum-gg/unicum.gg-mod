# -*- coding: utf-8 -*-
"""Reading the IRC lines Twitch sends and showing the live chat: the message
protocol and the queue, the battle replay and the loading-screen hold, badges,
echoes, the player's own line and the channel the account link names."""
from __future__ import absolute_import

from checks.common import check
from checks.twitch.placement import check_battle_choice, check_text_size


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
