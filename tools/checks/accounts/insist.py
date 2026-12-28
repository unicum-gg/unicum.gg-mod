# -*- coding: utf-8 -*-
"""The link window opens on its own, once per connection, and then lets go --
and nothing offers it at all on a realm the site cannot sign a player in on."""
from __future__ import absolute_import

import os

from checks.common import check


def check_link_opens_itself():
    """The window opens on its own, once per connection, and then lets go.

    An unlinked client is a mod that does nothing, so waiting for a click on
    a card the player can ignore leaves them with something switched off that
    never said so. But it used to come back every two minutes until it got an
    answer, and a client that could not draw the window was sent to
    Wargaming's sign-in with nothing read at all. Wargaming's review of the
    mods asked for neither (2026-12-09).

    So four things hold: it only acts with no account behind the client, it
    asks ONCE per sign-in whatever the player does with the window, it never
    opens a browser by itself, and a logout takes the window away.
    """
    import sys
    import time

    from unicum.core.game_link import entry_window, insist

    class Link(object):
        secret = None
        linking = False
        opened = 0

        def connect(self, done=None, twitch=True):
            self.opened += 1
            self.done = done

    class Session(object):
        def repeat(self, seconds, call):
            self.every = seconds

    class Helpers(object):
        here = True

        def isPlayerAccount(self):
            return self.here

    asked = []
    forgotten = []
    outcome = [entry_window.ASKED]
    held = {'ask': entry_window.ask, 'forget': entry_window.forget,
            'helpers': sys.modules.get('helpers')}
    helpers = Helpers()
    sys.modules['helpers'] = helpers

    def ask(link, done=None, twitch=False):
        asked.append(link)
        return outcome[0]

    entry_window.ask = ask
    entry_window.forget = lambda *args: forgotten.append(True)
    try:
        link = Link()
        gate = insist.Insist(Session(), link)

        helpers.here = False
        gate._tick()
        check('it waits for the garage', not asked)
        check('and a client with no account behind it holds no window',
              len(forgotten) == 1)

        helpers.here = True
        gate._tick()
        check('and offers the link once it is there', len(asked) == 1)

        for _ in range(5):
            gate._tick()
        check('once per connection, whatever the player did with the window',
              len(asked) == 1)
        check('and never a browser of its own', link.opened == 0)

        # A garage that is not ready yet is the one case that does not spend
        # the offer: the next tick is five seconds away.
        waiting = insist.Insist(Session(), Link())
        outcome[0] = entry_window.NOT_YET
        waiting._tick()
        waiting._tick()
        check('a garage still drawing itself is asked again', len(asked) == 3)
        waiting._waiting_since = time.time() - insist._PATIENCE - 1
        waiting._tick()
        check('and dropped for this connection once it never arrives',
              waiting._offered and len(asked) == 4)

        outcome[0] = entry_window.ASKED
        signed_in = Link()
        signed_in.secret = 'linked'
        insist.Insist(Session(), signed_in)._tick()
        check('a linked client is never asked at all', len(asked) == 4)
    finally:
        entry_window.ask = held['ask']
        entry_window.forget = held['forget']
        if held['helpers'] is None:
            sys.modules.pop('helpers', None)
        else:
            sys.modules['helpers'] = held['helpers']


def check_the_link_is_off_on_an_unsupported_realm():
    """On a realm the site cannot sign a player in on, nothing offers the link.

    unicum.gg signs a player in only on EU, NA and ASIA: the three realms it
    holds a Wargaming application for, which its own /api/game/sign-in answers
    for and no other. `config.region_of` reads an unknown realm as EU so a
    READ still has a server to ask, but LINKING must not: sending the player's
    game token to EU's sign-in from, say, the Chinese realm is what Wargaming's
    review refused on 2026-12-22.

    So linking keys off `config.LINKABLE`, the realm itself and not the read
    region. Off a supported realm: the garage card is not drawn, nothing opens
    itself to offer the link, and connect() asks Wargaming for no token even if
    something reaches it.
    """
    import sys
    import tempfile
    import types

    from unicum.core import account_card, config
    from unicum.core.game_link import insist
    from unicum.core.game_link.link import GameLink

    check('EU, NA and ASIA are the realms the link may run on',
          all(realm in config._REALM_REGIONS for realm in ('EU', 'NA', 'ASIA')))
    check('an unknown realm is not one of them, and reads as EU only for a read',
          'CN' not in config._REALM_REGIONS and config.region_of('CN') == 'eu'
          and config.region_of('RU') == 'eu' and config.region_of(None) == 'eu')

    class Session(object):
        def __init__(self):
            self.touched = []

        def repeat(self, seconds, call):
            self.touched.append(('repeat', seconds))

        def callback(self, delay, fn):
            pass

        def on_close(self, func):
            self.touched.append(('on_close',))

    class Link(object):
        secret = None
        linking = False
        name = None
        card_hidden = False

    saved = config.LINKABLE
    held = {'helpers': sys.modules.get('helpers'),
            'requesters': sys.modules.get('gui.shared.utils.requesters'),
            'token_type': getattr(sys.modules.get('constants'), 'TOKEN_TYPE', None)}
    try:
        config.LINKABLE = False
        session = Session()
        check('the account card is not drawn off a supported realm',
              account_card.install(session, Link()) is None and not session.touched)
        session = Session()
        check('nothing opens itself to offer the link off a supported realm',
              insist.install(session, Link()) is None and not session.touched)

        # connect() asks for no Wargaming token even if it is reached. A
        # recorder stands in for the game's token requester: off a supported
        # realm connect() must not consult it, on one it does.
        requested = []

        class Requester(object):
            def isInProcess(self):
                return False

            def request(self, timeout=0.0):
                requested.append(timeout)
                return lambda received: None

        requesters = types.ModuleType('gui.shared.utils.requesters')
        requesters.getTokenRequester = lambda kind: Requester()
        sys.modules['gui.shared.utils.requesters'] = requesters
        helpers = types.ModuleType('helpers')
        helpers.isPlayerAccount = lambda: True
        sys.modules['helpers'] = helpers
        sys.modules['constants'].TOKEN_TYPE = type('TOKEN_TYPE', (object,), {'WGNI': 'wgni'})

        store = os.path.join(tempfile.mkdtemp(), 'account.json')
        link = GameLink(Session(), store=store)
        link._account = '1'

        link.connect(done=None, twitch=False)
        check('connect asks for no token off a supported realm', requested == [])

        config.LINKABLE = True
        link.connect(done=None, twitch=False)
        check('connect does ask for a token on a supported realm (control)',
              requested == [10.0])
    finally:
        config.LINKABLE = saved
        for name, mod in (('helpers', held['helpers']),
                          ('gui.shared.utils.requesters', held['requesters'])):
            if mod is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = mod
        if held['token_type'] is None:
            if hasattr(sys.modules.get('constants'), 'TOKEN_TYPE'):
                del sys.modules['constants'].TOKEN_TYPE
        else:
            sys.modules['constants'].TOKEN_TYPE = held['token_type']
