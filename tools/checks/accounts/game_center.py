# -*- coding: utf-8 -*-
"""The Game Center one-click login, and the two Game Center buttons on the
login screen with the card they reach."""
from __future__ import absolute_import

import os
import re

from checks.accounts._helpers import TOKEN
from checks.common import REPO, check
from checks.fakes import FakeLoginView


def check_account_wgc(workdir):
    """The Game Center one-click: prepareToken, wait for the state, then connect.

    The only token2 login that works is the client's own, through the LIVE
    Game Center token -- a stored token is refused without the session it was
    paired with. So this checks that `one_click_login` drives the Game Center
    the way `_WgcModeManager.__wgcConnect` does, and that `open_game_center`
    opens the app (the WGC module cannot pick an account; the app does).
    """
    import sys
    import types
    from unicum.accounts import wgc

    params = {'token2': TOKEN, 'session': 'abc',
              'allowed_peripheries': '201,202,203', 'auth_method': 'token2', 'login': ''}
    state = {'value': 2}  # LOGIN_IN_PROGRESS straight away, as measured in game
    calls = {'prepareToken': 0}

    class _Stub(object):
        alive = True
        def callback(self, delay, fn):
            pass

    fake = types.ModuleType('WGC')
    fake.getUserId = lambda: 501872956
    fake.getUserName = lambda: 'Easily'
    fake.getRealm = lambda: 'eu'
    fake.prepare = lambda: None
    fake.prepareToken = lambda: calls.__setitem__('prepareToken', calls['prepareToken'] + 1)
    fake.processingState = lambda: state['value']
    fake.loginData = lambda: dict(params)
    fake.printLastError = lambda: None

    consts = types.ModuleType('constants')

    class _S(object):
        OFF = 0
        READY_TO_LOGIN = 1
        LOGIN_IN_PROGRESS = 2
        WAITING_TOKEN_1 = 3
        DISABLED = 4
        ERROR = 5
        LOGGEDIN = 6
    consts.WGC_STATE = _S

    prev_wgc = sys.modules.get('WGC')
    prev_const = sys.modules.get('constants')
    sys.modules['WGC'] = fake
    sys.modules['constants'] = consts
    try:
        check('the current Game Center account reads id, name and realm',
              wgc.current_account() == {'dbid': '501872956', 'name': 'Easily', 'realm': 'EU'})
        check('the Game Center is available when it holds an account', wgc.available())

        sent = []

        class _Conn(object):
            def initiateConnection(self, p, password, server):
                sent.append((p, password, server))

        done = []
        wgc.one_click_login(_Stub(), _Conn(), 'login.eu:20016', done.append)
        check('a fresh token is asked for with prepareToken', calls['prepareToken'] == 1)
        check('the connect carries the Game Center loginData, with a blank password',
              len(sent) == 1 and sent[0][0].get('token2') == TOKEN
              and sent[0][1] == '' and sent[0][2] == 'login.eu:20016')
        check('and the one-click reports success', done == [True])

        # No token to hand over: no connection attempt, reported as a failure.
        stripped = dict(params)
        stripped.pop('token2')
        fake.loginData = lambda: stripped
        sent2 = []

        class _Conn2(object):
            def initiateConnection(self, p, pw, s):
                sent2.append(1)

        done2 = []
        wgc.one_click_login(_Stub(), _Conn2(), 'h', done2.append)
        check('no token means no connection attempt and a reported failure',
              not sent2 and done2 == [False])

        # Opening the Game Center is the shell-open of wgc://, not an account pick.
        opened = []
        import os as _os
        held = getattr(_os, 'startfile', None)
        _os.startfile = lambda url: opened.append(url)
        try:
            check('opening the Game Center shells out to wgc://',
                  wgc.open_game_center() and opened == ['wgc://'])
        finally:
            if held is not None:
                _os.startfile = held
            else:
                try:
                    del _os.startfile
                except AttributeError:
                    pass
    finally:
        if prev_wgc is not None:
            sys.modules['WGC'] = prev_wgc
        else:
            sys.modules.pop('WGC', None)
        if prev_const is not None:
            sys.modules['constants'] = prev_const
        else:
            sys.modules.pop('constants', None)


def check_account_game_center(workdir):
    """The two Game Center buttons on the login screen, and the card they reach.

    The native client goes Game Center -> e-mail and never back, and cannot
    change which Game Center account is active. `use_gc` adds the way back -- a
    button that draws the card with its one-click CONNECT armed -- and
    `game_center` adds the way to change account -- a button that opens the
    Game Center app. Both are AS3-bridged, so the first failure is the GFx one
    `check_account_selector` describes: a property the view does not declare is
    written to nowhere and says nothing. So the two halves are compared as
    text, and the one-click wiring is then exercised against the login view.
    """
    import sys
    import types
    from unicum.core.runtime.session import Session
    from unicum.accounts import screen, switching, use_gc
    from checks.fakes import WgcMode

    # Every property the Python half writes, and every method it calls, is
    # answered by the view -- the contract that quietly draws nothing when it
    # breaks. Both buttons forward through LobbyView, so that is the one view.
    with open(os.path.join(REPO, 'as3', 'src', 'unicum', 'LobbyView.as')) as handle:
        view = handle.read()
    for module in ('use_gc', 'game_center'):
        with open(os.path.join(REPO, 'src', 'unicum', 'accounts',
                               module + '.py')) as handle:
            python = handle.read()
        written = sorted(set(re.findall(r'view\.(\w+)\s*=(?!=)', python)))
        missing = [name for name in written if 'function set %s(' % name not in view]
        check('%s: every property it writes is declared on the view%s'
              % (module, '' if not missing else ': ' + ', '.join(missing)),
              written and not missing)
        called = sorted(set(re.findall(r'view\.(\w+)\(', python)))
        absent = [name for name in called if 'function %s(' % name not in view]
        check('%s: every method it calls is answered by the view%s'
              % (module, '' if not absent else ': ' + ', '.join(absent)),
              not absent)

    # The way back: clicking "use the Game Center account" draws the card for
    # the account the Game Center holds now, arms its one-click CONNECT, and
    # sends nothing until the player presses it.
    os.chdir(workdir)

    class _Settings(object):
        def __getitem__(self, key):
            return {'enabled': True, 'accounts': {'remember': False}}[key]

        def on_change(self, listener):
            pass

    fake = types.ModuleType('WGC')
    fake.getUserId = lambda: 501872956
    fake.getUserName = lambda: 'Easily'
    fake.getRealm = lambda: 'eu'
    fake.prepare = lambda: None
    fake.prepareLogin = lambda: None
    prev_wgc = sys.modules.get('WGC')
    sys.modules['WGC'] = fake
    try:
        session = Session(0)
        switcher = switching.Switcher(session)
        switcher.install()
        # One live view, as in production: the screen's view and the switcher's
        # are the same object, and `show_gc` draws on the switcher's.
        view = FakeLoginView(WgcMode())
        switcher.follow_view(view)
        form = screen.LoginScreen(session)
        button = use_gc.UseGameCenterButton(session, _Settings(), form, switcher)

        button._on_click()
        check('clicking it draws the Game Center card', view.filled is not None)
        check('named after the account the Game Center holds now',
              view.filled.get('userName') == 'Easily')
        check('with its one-click CONNECT armed, and the card up for the player',
              switcher.card.armed and button._showing_card)

        # Leaving the card -- the native Switch Account brings the e-mail form
        # back, which use_gc sees -- disarms it: CONNECT is the client's login
        # again.
        switcher.card.disarm()
        check('leaving the card disarms the one-click', not switcher.card.armed)
        session.close()
    finally:
        if prev_wgc is not None:
            sys.modules['WGC'] = prev_wgc
        else:
            sys.modules.pop('WGC', None)
