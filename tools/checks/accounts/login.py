# -*- coding: utf-8 -*-
"""The capture at the garage, the token2 login the client's own button sends,
and the selector opening on the newest account until the player picks one."""
from __future__ import absolute_import

import os

from checks.accounts._helpers import (OTHER, TOKEN, _Player, _connection,
                                      _login_manager, _settings)
from checks.common import check
from checks.fakes import FakeLoginView


def check_account_capture(workdir, bigworld):
    """An account is written down at the garage, not at the login answer."""
    from unicum.accounts import capture, store
    from unicum.core.runtime.session import Session

    os.chdir(workdir)
    store.forget_all()
    manager = _login_manager()
    connection = _connection()
    manager._preferences.clear()
    manager._preferences['login'] = 'who@example.com'
    manager._preferences['server_name'] = 'eu1'

    session = Session(0)
    held = capture.Capture(session, _settings(True))
    check('the capture installs', held.install())

    from PlayerEvents import g_playerEvents
    connection.onLoggedOn({'name': '_Winnie', 'token2': TOKEN})
    check('the login answer alone stores nothing', not store.load())

    bigworld.entity = _Player(554095149)
    g_playerEvents.onAccountShowGUI()
    kept = store.load()
    check('the garage is what writes it down, against the account id',
          len(kept) == 1 and kept[0]['dbid'] == '554095149'
          and kept[0]['token2'] == TOKEN and kept[0]['name'] == '_Winnie')
    check('and the realm is the one a token2 is scoped to', kept[0]['realm'] == 'EU')

    # A login that never reaches the garage leaves nothing behind: a token
    # that was not good for a session is not worth keeping, and a held token
    # must not outlive its own connection waiting for somebody else's garage.
    store.forget_all()
    connection.onLoggedOn({'name': '_Winnie', 'token2': TOKEN})
    connection.onDisconnected()
    g_playerEvents.onAccountShowGUI()
    check('a login dropped before the garage is not remembered', not store.load())

    # An answer with no token cannot be replayed, and that is not a failure:
    # an offline login and a social one both do it.
    connection.onLoggedOn({'name': '_Winnie'})
    g_playerEvents.onAccountShowGUI()
    check('an answer with no token is not remembered', not store.load())

    # The Game Center never fills `_preferences['login']` -- the whole point
    # of it is that the player typed nothing -- so without WGC.getUserName()
    # the only accounts this mod could learn are the hand-typed ones.
    import sys
    import types
    wgc = types.ModuleType('WGC')
    wgc.getUserName = lambda: 'gamecenter@example.com'
    sys.modules['WGC'] = wgc
    manager._preferences['login'] = ''
    try:
        connection.onLoggedOn({'name': '_Winnie', 'token2': TOKEN})
        g_playerEvents.onAccountShowGUI()
        kept = store.load()
        check('a Game Center login is remembered under the name it gives',
              len(kept) == 1 and kept[0]['login'] == 'gamecenter@example.com')
    finally:
        del sys.modules['WGC']

    store.forget_all()
    session.close()
    connection.onLoggedOn({'name': '_Winnie', 'token2': TOKEN})
    bigworld.entity = _Player(554095149)
    g_playerEvents.onAccountShowGUI()
    check('and a closed session remembers nothing at all', not store.load())

    # Off is off: the switch has to stop the capture, not just hide the list.
    session = Session(0)
    capture.Capture(session, _settings(False)).install()
    connection.onLoggedOn({'name': '_Winnie', 'token2': TOKEN})
    g_playerEvents.onAccountShowGUI()
    check('with the switch off nothing is written', not store.load())
    session.close()
    bigworld.entity = None


def check_account_login(workdir):
    """Choosing sets the form; the client's own button sends the token2 login.

    The button is not this mod's, and that is the point of the design: what
    is checked here is that `initiateLogin` leaves with the chosen account's
    credentials whatever the form happened to hold, because the form's own
    fields are not trustworthy -- the Game Center's mode ignores them
    entirely.
    """
    from unicum.accounts import store, switching
    from unicum.core.runtime.session import Session
    from checks.fakes import WgcMode

    os.chdir(workdir)
    store.forget_all()
    store.remember('554095149', '_Winnie', 'who@example.com', 'EU', 'eu1', TOKEN)
    manager = _login_manager()
    manager._preferences.clear()
    manager.params = None

    original = type(manager).__dict__['initiateLogin']
    mended = WgcMode.__dict__['login']
    session = Session(0)
    switcher = switching.Switcher(session)
    switcher.install()
    mode = WgcMode()
    view = FakeLoginView(mode)
    switcher.follow_view(view)

    check('nothing is chosen to begin with', switcher.chosen == '')

    # The one thing `WgcMode` does NOT delegate once the login is handed
    # back. `LoginView.update` builds the Email field from it, so without
    # this an account whose token has expired comes up with an empty
    # address and the player types it after all. See `_mend_wgc_login`.
    mode._fallbackMode.login = 'typed@example.com'
    check("the Game Center's own account is still its answer while it holds it",
          mode.login == 'gamecenter@example.com')
    mode._WgcMode__wgcStoredUserSelected = False
    check('and the form\'s own login once it has let go', mode.login == 'typed@example.com')
    mode._WgcMode__wgcStoredUserSelected = True

    check('choosing a stored account is taken', switcher.select('554095149'))
    # `WgcMode.doLogin` ends at `tryWgcLogin`, which asks the Game Center for
    # ITS token and never reads the form. So the login is handed back first,
    # through the client's own "Switch Account".
    check('and the Game Center is asked to hand the login back',
          mode.handed_back == 1)
    # The account is shown by the selector on the e-mail form, not by drawing
    # the Game Center (filled) card: that card has no selector on it, and
    # forcing it from every tick flip-flopped with the client's own e-mail
    # form. So choosing seeds the login and token for the client's CONNECT and
    # leaves the form where it is.
    check('the chosen account is seeded for the client\'s CONNECT, not drawn on a card',
          manager._preferences['login'] == 'who@example.com'
          and manager._preferences['token2'] == TOKEN
          and view.filled is None)
    check('but nothing is sent: the player presses CONNECT', manager.params is None)

    # The client's own button, with whatever the form happened to hold.
    manager.initiateLogin('typed@example.com', 'typed', 'eu9', False, False)
    params = manager.params
    check('the client is asked for a token2 login',
          params is not None and params['auth_method'] == 'token2'
          and params['token2'] == TOKEN)
    check('as the account chosen, not whatever the form carried',
          params['login'] == 'who@example.com')
    check('with no password, whatever the method', params['password'] == '')
    # rememberUser True is what makes the LoginApp issue a LASTING token2. A
    # temporary one would sign in once and leave nothing to store, so the
    # list would quietly stop working after each use.
    check('and asking to be remembered, so the next token lasts',
          params['temporary'] == '0')
    check('the server chosen on screen wins over the stored one',
          params['server_name'] == 'login.p1.worldoftanks.eu:20016')
    check('while an attempt is in flight the list says so', switcher.busy)

    _connection().onLoggedOn({'name': '_Winnie', 'token2': OTHER})
    check('a login that lands ends the attempt', not switcher.busy)

    # The rejection that means the token, not the player.
    switcher.select('554095149')
    manager.initiateLogin('', '', 'eu1', False, False)
    _connection().onRejected('SESSION_END', {})
    kept = store.load()
    check('a rejected token is dropped and the account kept',
          len(kept) == 1 and kept[0]['token2'] == '' and kept[0]['name'] == '_Winnie')
    check('and the form is filled with its login for the player to finish',
          manager._preferences['login'] == 'who@example.com' and view.redrawn)
    check('with no token left in the preferences to replay',
          manager._preferences['token2'] == '')

    # A row with no token is a name, not a login: it fills the form and the
    # player types the password, which must then be sent as a password.
    manager.params = None
    check('an account whose token is gone is still chooseable',
          switcher.select('554095149') and manager._preferences['token2'] == ''
          and manager.params is None)
    manager.initiateLogin('who@example.com', 'typed', 'eu1', False, True)
    check('and the client sends what the player typed, as a basic login',
          manager.params['auth_method'] == 'basic'
          and manager.params['password'] == 'typed')

    # The Email is filled once, on the choice, not on every tick. `show` runs
    # every tick to keep the login seeded; a redraw each time wiped the
    # password the player was typing (the "rollback" on the password box).
    before = view.redrawn
    switcher.show()
    switcher.show()
    check('a token-less account is redrawn once, not on every tick',
          view.redrawn == before)

    # Everything else is about the server or the account, not the token: a
    # queue, a ban, a periphery that is down. The client has already told the
    # player, and the token must survive it.
    store.remember('554095149', '_Winnie', 'who@example.com', 'EU', 'eu1', TOKEN)
    switcher.select('554095149')
    manager.initiateLogin('', '', 'eu1', False, False)
    _connection().onRejected('LOGIN_REJECTED_BAN', {})
    check('a ban leaves the token alone', store.load()[0]['token2'] == TOKEN)
    # `Manager.initiateLogin` picks the method with
    # `isToken2Login = isSocialToken2Login or self._preferences['token2']`,
    # so a token left in there after a failed attempt would make the next
    # sign-in a token2 login whatever the player typed -- their own login and
    # password replaying somebody else's dead ticket.
    check('and the preferences keep no token from the attempt either',
          manager._preferences['token2'] == '')

    switcher.select('554095149')
    switcher.select(switching.OTHER)
    check('the row that hands the form back clears the choice and the token',
          switcher.chosen == '' and manager._preferences['token2'] == '')

    # A screen that goes away takes the choice with it: a seeded token must
    # never outlive the form it was seeded for.
    switcher.select('554095149')
    switcher.follow_view(None)
    check('and so does the login screen closing',
          switcher.chosen == '' and manager._preferences['token2'] == '')

    switcher.follow_view(view)
    switcher.select('554095149')
    session.close()
    check('a reload leaves no seeded token behind',
          manager._preferences['token2'] == '')
    check('and the client has its own login call back, by identity',
          type(manager).__dict__['initiateLogin'] is original)
    check("and the Game Center mode its own `login`, by identity",
          type(mode).__dict__['login'] is mended)
    mode._WgcMode__wgcStoredUserSelected = False
    check('so it answers the client\'s own empty address again after a reload',
          mode.login == '')
    mode._WgcMode__wgcStoredUserSelected = True
    manager.params = None
    manager.initiateLogin('typed@example.com', 'typed', 'eu9', False, False)
    check('so a login after the reload is the player\'s own again',
          manager.params['login'] == 'typed@example.com')

    store.forget_all()


def check_account_default(workdir):
    """The selector opens on the newest account, until the player picks one.

    "The first choice selected by default": on the first draw the most-recent
    stored account -- the first row -- is chosen for the player and the form is
    seeded for it, so the client's own CONNECT is one press away. The player's
    own pick wins from the moment they make one, the typed-login row included.
    """
    from unicum.accounts import screen, selector, store, switching
    from unicum.core.runtime.session import Session

    os.chdir(workdir)
    store.forget_all()
    store.remember('554095149', '_Winnie', 'who@example.com', 'EU', 'eu1', TOKEN)
    store.remember('518080300', 'Someone', 'two@example.com', 'EU', 'eu2', OTHER)
    manager = _login_manager()
    manager._preferences.clear()

    session = Session(0)
    switcher = switching.Switcher(session)
    switcher.install()
    view = FakeLoginView()
    form = screen.LoginScreen(session)
    form._view = view
    chooser = selector.AccountSelector(session, _settings(True), form, switcher)
    first = chooser._rows()[0][0]

    # Before the switcher has the form the default cannot seed, so it is not
    # marked as taken: a tick too early is tried again on the next one, not
    # lost for good.
    chooser._default_pick()
    check('with no form yet, the default is held back rather than lost',
          chooser._picked_dbid is None and switcher.chosen == '')

    switcher.follow_view(view)
    chooser._default_pick()
    check('the newest stored account is chosen for the player on the first draw',
          chooser._picked_dbid == first and switcher.chosen == first)
    check('and the form is seeded for it, so CONNECT is one press away',
          manager._preferences['login'])
    check('the selector shows that row as the chosen one',
          chooser._chosen_dbid(chooser._rows()) == first)

    # Twice is once: the default stands aside the moment anything is chosen.
    chooser._default_pick()
    check('the default is taken only once', switcher.chosen == first)

    # The player's own pick wins -- the typed-login row included -- and the
    # default never reasserts over it.
    chooser._on_pick(selector.CLIENT)
    chooser._default_pick()
    check('the player picking the typed-login row is not overridden',
          chooser._picked_dbid == selector.CLIENT and switcher.chosen == '')

    session.close()
    store.forget_all()
