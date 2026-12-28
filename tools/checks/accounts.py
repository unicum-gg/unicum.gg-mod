"""The account selector: the store, the capture, the switch, and the screen.

What matters here is not that a list renders. It is that a credential is
handled correctly, and three of these checks exist because getting one of
them wrong would be invisible from inside the game:

  * the file on disk must not be readable as the list it holds, or the mod
    would have traded a password for a plaintext token and nobody would know;
  * the token must never reach the log, which is the one place in this repo
    where everything else is written down on purpose;
  * the login the client ends up sending must carry `auth_method: token2` and
    an EMPTY password, because a token2 login that falls back to `basic` with
    an empty password is a login attempt with a blank password.
"""
from __future__ import absolute_import

import json
import logging
import os
import re

from checks.client import service
from checks.common import check, REPO
from checks.fakes import FakeLoginView, FakeWaiting

#: A token shaped like the real thing: the LoginApp returns
#: `<dbid>:<number>:<number>`, observed in game.log. Only its shape matters,
#: and that it is a long distinctive string the log can be searched for.
TOKEN = '554095149:5285782835120793702:33197676258142274051188995070758496781'
OTHER = '518080300:1111111111111111111:22222222222222222222222222222222222222'


class _Catcher(logging.Handler):
    """Everything the mod logs, as text, so a secret can be searched for."""

    def __init__(self):
        logging.Handler.__init__(self)
        self.lines = []

    def emit(self, record):
        # getMessage() is the formatted line, arguments and all, which is the
        # only form worth searching: a token passed as an argument would not
        # appear in record.msg.
        try:
            self.lines.append(record.getMessage())
        except Exception:
            self.lines.append(str(record.msg))


class _Player(object):
    def __init__(self, dbid):
        self.databaseID = dbid


def _login_manager():
    return service('skeletons.gui.login_manager', 'ILoginManager')


def _connection():
    return service('skeletons.connection_mgr', 'IConnectionManager')


def _settings(remember):
    """A settings stand-in: the one key this mod reads, and `update`."""

    class _Settings(object):
        def __init__(self):
            self.values = {'accounts': {'remember': remember}, 'enabled': True}
            self.listeners = []

        def __getitem__(self, key):
            return self.values[key]

        def update(self, changes):
            for key, value in changes.items():
                self.values[key].update(value)
            for listener in self.listeners:
                listener()

        def on_change(self, listener):
            self.listeners.append(listener)

    return _Settings()


def check_account_settings(workdir):
    """The 'remember me' box, owned by the mod and registered with the core.

    The core carries no accounts default now: the section validates the key,
    keeps the old `accounts.remember` nest so a file written before the split
    still reads, and the window draws the box only when the section is
    registered. The selector and the capture read the key straight from the
    store (`_settings` above stands in for that); this proves the section that
    feeds it.
    """
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings, validate
    from unicum.core.settings_window.codec import from_window, to_window
    from unicum.core.settings_window.native import native_page
    from unicum.accounts.settings import SECTION, VAR

    check('the core on its own knows nothing of the accounts key',
          'accounts' not in validate({}))
    check('the box starts off, keeping the old nested key',
          SECTION.defaults() == {'accounts': {'remember': False}}
          and SECTION.validate({'accounts': {'remember': True}}) == {'accounts': {'remember': True}}
          and SECTION.validate({'accounts': {'remember': 'yes'}}) == {'accounts': {'remember': False}}
          and SECTION.validate({}) == {'accounts': {'remember': False}})

    store = os.path.join(workdir, 'account-settings', 'settings.json')
    settings = Settings(Session(generation=0), store=store)
    settings.add_section(SECTION)
    check('registering the section brings the key into the store at its default',
          settings['accounts'] == {'remember': False})
    sections = settings.sections()

    settings.update({'accounts': {'remember': True}})
    window = to_window(settings.values(), sections=sections)
    check('the box goes to the window and reads back',
          window[VAR] is True
          and from_window({VAR: True}, sections=sections) == {'accounts': {'remember': True}}
          and from_window({VAR: 'x'}, sections=sections) == {})

    def tabs(page):
        return [line.split(u'\t')[1] for line in page.split(u'\n') if line.startswith(u'tab\t')]

    mine = native_page(settings.values(), installed={'core', 'accounts'}, sections=sections)
    check('the native tab draws an Accounts sub-tab with the box, with that archive',
          u'Accounts' in tabs(mine)
          and any(line.startswith(u'checkbox\t%s\t' % VAR) for line in mine.split(u'\n')))
    without = native_page(settings.values(), installed={'core', 'statistics'}, sections=sections)
    check('and nothing of it for a player without the archive',
          u'Accounts' not in tabs(without)
          and not any(line.startswith(u'checkbox\t%s\t' % VAR) for line in without.split(u'\n')))


def check_account_store(workdir):
    """The list survives a round trip, rotates, is capped, and is unreadable."""
    from unicum.accounts import store

    os.chdir(workdir)
    store.forget_all()

    check('this client can encrypt, so the mod can work', store.available())
    check('an account is remembered',
          store.remember('554095149', '_Winnie', 'who@example.com', 'EU', 'eu1', TOKEN))
    kept = store.load()
    check('and comes back whole',
          len(kept) == 1 and kept[0]['name'] == '_Winnie'
          and kept[0]['token2'] == TOKEN and kept[0]['realm'] == 'EU')

    with open(store.PATH, 'rb') as handle:
        raw = handle.read()
    check('the file is not the list it holds',
          TOKEN not in raw and 'who@example.com' not in raw and '_Winnie' not in raw)
    try:
        json.loads(raw)
        plain = True
    except ValueError:
        plain = False
    check('and is not JSON at all', not plain)

    # The LoginApp issues a new token with every login, so the row has to be
    # replaced rather than added to. A second row for one account would mean
    # the list offering a token the server had already rotated away.
    store.remember('554095149', '_Winnie', 'who@example.com', 'EU', 'eu2', OTHER)
    kept = store.load()
    check('signing in again replaces the token rather than adding a row',
          len(kept) == 1 and kept[0]['token2'] == OTHER and kept[0]['server'] == 'eu2')

    store.remember('518080300', 'Someone', 'two@example.com', 'ASIA', 'asia1', OTHER)
    check('another realm is stored but never offered to this client',
          len(store.load()) == 2 and [row['dbid'] for row in store.for_realm('EU')]
          == ['554095149'])

    for index in range(store.MAX_ACCOUNTS + 3):
        store.remember('900%d' % index, 'N%d' % index, 'n%d@example.com' % index,
                       'EU', 'eu1', OTHER)
    check('the list is capped at %d, the Game Center ceiling' % store.MAX_ACCOUNTS,
          len(store.load()) == store.MAX_ACCOUNTS)

    # A token that the server refused: the account is still worth offering as
    # a name to fill the form with, so only the token goes.
    store.forget_all()
    store.remember('554095149', '_Winnie', 'who@example.com', 'EU', 'eu1', TOKEN)
    store.expired('554095149')
    kept = store.load()
    check('an expired token leaves the account and takes only the token',
          len(kept) == 1 and kept[0]['token2'] == '' and kept[0]['login'] == 'who@example.com')

    store.forget('554095149')
    check('forgetting one drops it', not store.load())

    store.remember('554095149', '_Winnie', 'who@example.com', 'EU', 'eu1', TOKEN)
    store.forget_all()
    check('and forgetting them all takes the file with them',
          not store.load() and not os.path.isfile(store.PATH))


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


def check_account_screen(bigworld):
    """The login screen is found by asking, and nothing is taken from the client.

    The patch this replaced leaked in a real client: another mod re-hooks
    `LoginView._populate` every time the form is built, so ours stopped being
    the top of the chain and `Session.close` had to leave it there. Hence the
    last assertion, which is the whole point of the design: the client's class
    comes out of a session exactly as it went in, because nothing was ever
    taken from it.
    """
    from frameworks.wulf import WindowStatus
    from helpers import dependency
    from skeletons.gui.impl import IGuiLoader
    from unicum.accounts import screen
    from unicum.core.runtime.session import Session
    from gui.Scaleform.daapi.view.login.LoginView import LoginView
    from checks.fakes import FakeWindow

    manager = dependency.instance(IGuiLoader).windowsManager
    manager.windows = []
    before = dict(LoginView.__dict__)

    session = Session(0)
    form = screen.LoginScreen(session)
    seen = []
    form.on_change(seen.append)
    form.install()
    check('with no login window the screen is down',
          not form.up and form.view is None and not seen)

    view = LoginView()
    # Still loading: the form is not up until the client says it is, and a
    # view handed over mid-load is a view with nothing in it yet.
    manager.windows = [FakeWindow('login', view, WindowStatus.DESTROYING)]
    bigworld.run_pending()
    check('a window that is not loaded is not the login screen', not form.up)

    manager.windows = [FakeWindow('login', view, WindowStatus.LOADED)]
    bigworld.run_pending()
    check('the form the client opened is found on the next look',
          form.up and form.view is view and seen[-1] is view)

    manager.windows = [FakeWindow('lobby', LoginView(), WindowStatus.LOADED)]
    bigworld.run_pending()
    check('another window of the client is not it',
          not form.up and seen[-1] is None)

    manager.windows = [FakeWindow('login', view, WindowStatus.LOADED)]
    bigworld.run_pending()
    check('and the form is picked up again when it comes back', form.view is view)

    session.close()
    check('after the session the screen lets go', not form.up)
    check('and the view class of the client was never touched',
          dict(LoginView.__dict__) == before)
    manager.windows = []


def check_account_secrecy(workdir):
    """No token reaches the log, and none reaches the dropdown's rows."""
    from unicum.accounts import capture, screen, selector, store, switching
    from unicum.core.runtime.session import Session

    os.chdir(workdir)
    store.forget_all()
    catcher = _Catcher()
    root = logging.getLogger('unicum.accounts')
    root.addHandler(catcher)
    try:
        manager = _login_manager()
        manager._preferences.clear()
        manager._preferences['login'] = 'who@example.com'
        session = Session(0)
        capture.Capture(session, _settings(True)).install()
        switcher = switching.Switcher(session)
        switcher.install()
        from PlayerEvents import g_playerEvents
        _connection().onLoggedOn({'name': '_Winnie', 'token2': TOKEN})
        import BigWorld
        BigWorld.entity = _Player(554095149)
        g_playerEvents.onAccountShowGUI()
        switcher.select('554095149')
        _connection().onRejected('SESSION_END', {})
        BigWorld.entity = None
        written = '\n'.join(catcher.lines)
        check('nothing the mod logs carries a token',
              TOKEN not in written and written)
        session.close()
    finally:
        root.removeHandler(catcher)

    # What reaches the dropdown is a list of rows to draw. A token has no
    # business being drawable, and a full address no more: the login screen is
    # the one screen a player films without thinking about it. The e-mail is
    # drawn masked -- enough to tell two accounts apart, and no more.
    store.forget_all()
    store.remember('554095149', '_Winnie', 'who@example.com', 'EU', 'eu1', TOKEN)
    session = Session(0)
    switcher = switching.Switcher(session)
    form = screen.LoginScreen(session)
    form._view = FakeLoginView()
    chooser = selector.AccountSelector(session, _settings(True), form, switcher)
    rows = chooser._rows()
    flat = ''.join(dbid + label for dbid, label in rows)
    check('the rows carry no token', TOKEN not in flat)
    check('the full address is never drawn, only a masked one',
          'who@example.com' not in flat and 'w***@example.com' in flat)
    check('the stored account comes first, the way out to a typed login last',
          rows[0][0] == '554095149' and rows[-1][0] == selector.CLIENT)
    check('and it is named by its nickname beside the masked e-mail',
          rows[0] == ('554095149', '_Winnie - w***@example.com'))

    # A Game Center account carries no e-mail: WGC hands back only the
    # nickname, which capture stored as the login. With nothing to show and
    # nothing to tell it apart -- and its own card and button elsewhere -- it
    # is left out of the list entirely. This is the live _Winnie case.
    store.forget_all()
    store.remember('554095149', '_Winnie', '_Winnie', 'EU', 'eu1', TOKEN)
    check('an account with no e-mail is left out of the list', chooser._rows() == [])

    store.forget_all()
    store.remember('554095149', '_Winnie', 'who@example.com', 'EU', 'eu1', TOKEN)
    store.expired('554095149')
    check('an account with no token left says so rather than vanishing',
          chooser._rows()[0][0] == '554095149'
          and 'password needed' in chooser._rows()[0][1])

    store.forget_all()
    check('and with nothing stored there is no dropdown at all',
          chooser._rows() == [])
    session.close()


def check_account_selector():
    """Every name the Python half pushes is a name the view actually has.

    This is the failure the GFx proxy makes invisible. Writing to a property
    the view does not declare is not an error and raises nothing: the write
    simply goes nowhere, the dropdown stays empty, and the log says not one
    word about it. The same is true of calling a method that is not there,
    except that one at least raises -- into the `except` of a tick, which
    logs it once every half second and is its own kind of silence.

    So the two halves are compared as text. They cannot be compared any other
    way from outside the game: one is Python and the other is a movie, and
    nothing short of a running client links them.
    """
    source = os.path.join(REPO, 'src', 'unicum', 'accounts', 'selector.py')
    with open(source) as handle:
        python = handle.read()
    with open(os.path.join(REPO, 'as3', 'src', 'unicum', 'LobbyView.as')) as handle:
        view = handle.read()
    with open(os.path.join(REPO, 'as3', 'src', 'unicum', 'LoginAccounts.as')) as handle:
        row = handle.read()

    written = sorted(set(re.findall(r'view\.(\w+)\s*=(?!=)', python)))
    check('the Python half pushes something at all', len(written) >= 4)
    missing = [name for name in written if 'function set %s(' % name not in view]
    check('every property it writes is declared on the view%s'
          % ('' if not missing else ': ' + ', '.join(missing)), not missing)

    called = sorted(set(re.findall(r'view\.(\w+)\(', python)))
    absent = [name for name in called if 'function %s(' % name not in view]
    check('and every method it calls is answered by the view%s'
          % ('' if not absent else ': ' + ', '.join(absent)), not absent)

    # The form is found by what it carries, not by what it is called: a
    # renamed client class must fail loudly at one place rather than quietly
    # everywhere. `server` is also the thing the row sits under, so the test
    # and the purpose are the same fact.
    #
    # Named here as well as there because the first name tried, `serversDD`,
    # was a real member of a different window (`lobby.window.PrimeTime`) and
    # the sweep silently never matched: a wrong name here is a feature that
    # draws nothing, in a client that has to be restarted to find out.
    check('the form is found by its server dropdown',
          'field(target, "server") is DisplayObject' in row)
    check('and by a second field, so another screen cannot pass for it',
          'field(target, "submit") is DisplayObject' in row)
    check('the row sits under that same dropdown',
          'field(form, "server")' in row)
    check('and nothing imports a client login class to do it',
          'import net.wg.gui.login' not in row)
    # The view stack hides the form it is leaving instead of removing it, so
    # both forms answer the test above and only one is in front of the
    # player. Without this the row stayed on the Game Center form and
    # vanished the moment the email form came up.
    check('a form the stack has put away is let go',
          'hidden(this._form)' in row)
    check('and a form that is not on screen is never taken',
          '!hidden(DisplayObject(target))' in row)
    # The client's own component, so the row is the client's dropdown rather
    # than a drawing of one. The skirmish room's sort uses the same two names.
    check("the row is the client's own dropdown, with its own skins",
          'getComponent("DropdownMenuUI", DropdownMenu)' in row
          and '"DropdownMenu_ScrollingList"' in row)
    # The selector is the e-mail form's alone, not the Game Center card's: the
    # card has no password box and does carry a changeAccount button, so the
    # row is kept off it. Without this the selector drew on the card too, under
    # its "Account:" line -- a selector the mockup never puts there.
    check('the row is taken only on the form with a password box',
          'field(target, "pass") is DisplayObject' in row)
    check('and never on the Game Center card',
          '!(field(target, "changeAccount") is DisplayObject)' in row)
    # The line the selector stands on, and the line that opens below it for a
    # typed login, are the e-mail form's own e-mail box.
    check('the line the row stands on is the form\'s own e-mail box',
          'field(form, "login")' in row)
    # The e-mail line opens only for "Other account...", matched by VALUE so
    # the row may sit at the bottom of the list rather than at a fixed place.
    check('the e-mail line is keyed to the Other-account row by value',
          'this.accountChosen == this.accountOther' in row)
    # And it is shown, untouched, when there is no selector at all. This is
    # the bug that cost a login: `remember` is off by DEFAULT, so the list was
    # empty, so the selector was hidden -- and the e-mail line was hidden with
    # it, leaving a form with no account to pick and nowhere to type one. The
    # only way back in was the Game Center button. Seen in the client on
    # 2026-12-08, before the mod had a hub page, so no player met it.
    check('the e-mail box is shown for the Other-account row, and when there is no selector',
          'this._native = !hasRows' in row
          and 'var theirs:Boolean = this._other || this._native' in row
          and 'this._theirRow.visible = theirs' in row
          and 'this._theirLabel.visible = theirs' in row)
    check('and nothing of ours moves it when it is the only line there',
          'var shift:Number = this._other ? step : 0' in row)
    check('and given back when the row goes',
          'this._theirRow.visible = true' in row)
    # The native offsets are measured only from truly-native positions --
    # collapsed AND not shifted the frame before -- so switching Other-account
    # and a stored account back and forth cannot walk the form down a line each
    # time, which it did when the measure keyed on `!_other` alone.
    check('the shift is measured only when nothing is shifted, so it cannot pile up',
          '!this._other && !this._shifted' in row)
    # Only the e-mail/password stack moves down with the line: password, its
    # label, the remember tick and submit. The "Create account" and "Unable to
    # login" links stay put -- moving them read as the form's corner shifting.
    check('only the e-mail/password stack shifts with the line, not the links',
          '["pass", "passwordTF", "rememberPwdCheckbox", "submit"]' in row)
    # The selector draws its own line and is always on screen when there are
    # rows, rather than standing in for the e-mail box as it once did.
    check('the selector is shown whenever there are rows',
          'this._dropdown.visible = hasRows' in row)
    # Python names which row is the Other-account one, so the view need not
    # hardcode a position for it.
    check('and Python tells the view which row that is',
          'view.accountOther' in python)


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


def check_accounts_without_crypt(workdir):
    """A client that cannot encrypt stores nothing, rather than storing plainly."""
    import BigWorld
    from unicum.accounts import store

    os.chdir(workdir)
    store.forget_all()
    # Taken off the CLASS and put back as the plain function it is there:
    # restoring the bound method read off the instance would leave a class
    # attribute that binds a second time.
    engine = BigWorld.__class__
    held = engine.__dict__['wg_cpdata']
    del engine.wg_cpdata
    try:
        check('a client with no crypt call cannot store', not store.available())
        check('and writes nothing at all',
              not store.remember('1', 'n', 'l@example.com', 'EU', 'eu1', TOKEN)
              and not os.path.isfile(store.PATH))
        check('and offers nothing', not store.load() and not store.for_realm('EU'))
    finally:
        engine.wg_cpdata = held
    check('with the call back, it works again', store.available())
def check_no_sign_in_token_is_ever_opened():
    """The client never writes a Wargaming sign-in token into game.log.

    Wargaming refused the release on 2026-12-11: "the in-game account link
    puts a Wargaming sign-in token into a URL that the game logs in full."
    Measured on a real client: 308 such lines in one player's journal.

    The defect was the logging, and what fixes it is WHICH client call the
    address is given to. `BrowserController.load()` writes its address into
    the journal six times (INIT, CREATE, READY, DESTROYED, and the
    controller's "Creating"/"Showing"); `WebBrowser.navigate()` writes
    nothing, and nothing anywhere records where the browser then goes.
    Measured 2026-12-12: 424 INFO lines from `WebBrowser`, no DEBUG at all,
    not one navigation, and neither Wargaming's OpenID nor our own callback
    in the file although both were visited.

    So the window is opened blank and navigated. This walks that rule with a
    browser that behaves as the client's does, including the part that bites:
    `navigate` assigns its argument over the attribute the DESTROYED line
    reads, so it has to be put back or the token arrives in the journal at
    the end having stayed out of it all the way through.

    And a failure here must not strand the player. Every way this can fail
    returns False, which is the caller's signal to use the player's own
    browser instead of leaving a window sitting on a blank page.
    """
    from unicum.core.game_link import blank_first, in_game

    TOKEN = 'WGTOKEN'
    address = ('https://eu.wargaming.net/id/signin/token/?account_id=1&token=%s'
               '&continue_on_failure=1&next=https%%3A%%2F%%2Fexample.invalid'
               % TOKEN)

    class Event(object):
        """The client's `Event`, which is what `onReady` is."""

        def __init__(self):
            self._handlers = []

        def __iadd__(self, handler):
            self._handlers.append(handler)
            return self

        def __isub__(self, handler):
            if handler in self._handlers:
                self._handlers.remove(handler)
            return self

        def __call__(self, *args):
            for handler in list(self._handlers):
                handler(*args)

    class Browser(object):
        """A `WebBrowser` as far as this rule is concerned.

        It reproduces the two behaviours that decide whether the rule works,
        both read off the client's own source:

        `navigate` overwrites the attribute behind `initializationUrl`, which
        is what the DESTROYED line reads, so something has to put it back;
        and `ready` calls `loadURL(initializationUrl)` ITSELF, after the
        callback that hands the browser over, so a navigation made before
        that is simply undone. The first version of `blank_first` navigated
        straight away and the window stayed blank in a real client. This
        fake is what would have caught it.
        """

        def __init__(self):
            self._WebBrowser__baseUrl = blank_first.BLANK
            self.showing = blank_first.BLANK
            self.isReady = False
            self.onReady = Event()

        initializationUrl = property(lambda self: self._WebBrowser__baseUrl)

        def navigate(self, url):
            self._WebBrowser__baseUrl = url
            self.showing = url

        def ready(self, success=True):
            """What the client does once the browser exists."""
            self.isReady = True
            self.showing = self._WebBrowser__baseUrl
            self.onReady(self.showing, success)

    # The real order: the browser is handed over, THEN the client readies it.
    browser = Browser()
    check('a browser that is not ready yet is taken on, not refused',
          blank_first.go(browser, address) is True)
    check('and nothing is navigated before the client has readied it',
          browser.showing == blank_first.BLANK)
    browser.ready()
    check('once ready, the browser is showing the address with the token',
          browser.showing == address)
    check('and the address the DESTROYED line reads holds no token',
          browser.initializationUrl == blank_first.BLANK
          and TOKEN not in browser.initializationUrl)

    # A browser already ready when we get it is navigated on the spot.
    browser = Browser()
    browser.isReady = True
    check('a browser already ready is sent straight away',
          blank_first.go(browser, address) and browser.showing == address)
    check('with the same address left behind for the journal',
          browser.initializationUrl == blank_first.BLANK)

    # A browser that failed to be made is the way out, not a retry.
    browser, went_out = Browser(), []
    check('a browser that is not ready is taken on',
          blank_first.go(browser, address, lambda: went_out.append(True)) is True)
    browser.ready(success=False)
    check('and a failed creation falls back instead of navigating',
          went_out == [True] and browser.showing == blank_first.BLANK)

    check('the page the window is opened on is blank, so there is nothing to log',
          'wargaming' not in blank_first.BLANK and '?' not in blank_first.BLANK)

    class Renamed(object):
        """A client that renamed the attribute, so the write cannot take."""

        initializationUrl = blank_first.BLANK

        def __init__(self):
            self.went_to = None

        def navigate(self, url):
            self.went_to = url

        @property
        def _WebBrowser__baseUrl(self):
            return blank_first.BLANK

    stubborn = Renamed()
    check('a client that will not let the address be put back is a refusal',
          blank_first.go(stubborn, address) is False)
    check('and a browser the client would not hand over is a refusal too',
          blank_first.go(None, address) is False
          and blank_first.send(None, 1, address) is False)

    # The window itself: `load()` is handed the blank page and never the
    # address, and a refusal from above sends the player out rather than
    # leaving them in front of a blank window.
    source = open(os.path.join(REPO, 'src/unicum/core/game_link/in_game.py')).read()
    check('the window is opened on the blank page, not on the real address',
          'controller.load(url=blank_first.BLANK,' in source
          and 'controller.load(url=url' not in source)

    went_out = []
    window = in_game.Window(go_to=address, instead=lambda: went_out.append(True))
    window._go()
    check('with no client to navigate with, the player is sent to their browser',
          went_out == [True])

    held = blank_first.send
    try:
        blank_first.send = lambda controller, browser_id, url, failed=None: True
        went_out = []
        window = in_game.Window(go_to=address, instead=lambda: went_out.append(True))
        window._go()
        check('and when the navigation takes, they are left in the game',
              went_out == [])
    finally:
        blank_first.send = held

    # AND NOTHING OF OURS WRITES ONE EITHER. The client's journal is not the
    # only one: the mod logs into the same file, and a logger of ours put six
    # lines of this token into a real game.log on 2026-12-09. That logger has
    # gone, and what guards the next one is `_without_token`, which matched
    # `access_token` alone and let the plain `token` of Wargaming's sign-in
    # straight through.
    from unicum.core.game_link.addresses import _without_token

    shapes = {'as the first parameter': 'https://x/?token=%s' % TOKEN,
              'as a later one': 'https://x/?a=1&token=%s' % TOKEN,
              'spelled access_token': 'https://x/?a=1&access_token=%s' % TOKEN,
              'spelled with a prefix': 'https://x/?a=1&wgni_token=%s' % TOKEN,
              'in the real chain': address}
    for where, shape in sorted(shapes.items()):
        check('a log line of ours drops the token, %s' % where,
              TOKEN not in _without_token(shape))
    kept = _without_token(address)
    check('and keeps everything in it that is not a credential',
          'account_id=1' in kept and 'continue_on_failure=1' in kept)

def check_no_wargaming_credential_in_our_addresses(workdir):
    """Clicking Connect, both ways, and what each browser is handed.

    The rule this stands guard over is Wargaming's, quoted in their developer
    rules: "It is strictly prohibited to pass access token or any private user
    data to third parties". We are the third party. A release was rejected on
    2026-12-08 for sending the token with uploads, which is gone
    (`checks/battles.check_no_upload_carries_a_wargaming_token`); this is the
    other half, the one that survived that fix.

    It survived because it looked safe and was argued in a comment: the token
    rode in the FRAGMENT of our own linking address, and a fragment is never
    put in a request, so no server of ours could receive it. All true, and all
    beside the point. What a reviewer reads is a Wargaming credential in a
    string pointing at unicum.gg, and the page on the other end is ours, so
    its script holds the token whatever the network did. The fragment is gone.

    Two paths, because the mod has two browsers:
      - the player's own, the only one that can go on to Twitch: OUR address
        is first, and it carries no credential at all, in no part of itself.
        Nothing is even asked of the client, so there is no token to leak.
      - the game's own window: Wargaming's address is first, since that
        browser refuses ours, and the game's web token is their query
        parameter. That is allowed -- it goes to them and to nobody else --
        and what makes it safe from the client's journal is that the address
        is navigated to rather than opened, which
        `check_no_sign_in_token_is_ever_opened` walks end to end.

    So the thing to assert here is the DIVISION: the token may appear in
    their address and must appear in none of ours.
    """
    import sys
    import types as modules
    import urllib

    from unicum.core import config
    from unicum.core.game_link import link as link_module, proof
    from unicum.core.game_link.link import GameLink

    #: What the site answers when the mod asks where Wargaming's sign-in is.
    #: Their own address, as `wot/auth/login/` really resolves it.
    OPENID = ('https://eu.wargaming.net/id/openid/?openid.mode=checkid_setup'
              '&openid.return_to=https%3A%2F%2Funicum.gg%2Fapi%2Fid%2Fcomplete')

    asked = {}
    answer = {'code': 200, 'body': '{"url": "%s"}' % OPENID}

    class Answered(object):
        """The client's response object, as `session.fetch` hands it over."""

        def __init__(self):
            self.responseCode = answer['code']
            self.body = answer['body']

    class Session(object):
        def repeat(self, interval, callback):
            pass

        def fetch(self, url, callback=None, **kwargs):
            asked['url'] = url
            if callback is not None:
                callback(Answered())

    class Requester(object):
        """The client's token requester, counting what was asked of it."""

        def __init__(self):
            self.asked = 0

        def isInProcess(self):
            return False

        def request(self, timeout=None):
            self.asked += 1

            def answer(callback):
                callback(Answer())
            return answer

    class Answer(object):
        def isValid(self):
            return True

        def getDatabaseID(self):
            return 554095149

        def getToken(self):
            return TOKEN

    opened = {}

    class FakeAttempt(object):
        """Stands in for `Attempt`, which would open a browser."""

        def __init__(self, link, secret, done, twitch, account, share=True):
            opened['secret'] = secret

        def start(self, inside, outside):
            opened['inside'], opened['outside'] = inside, outside

        def cancel(self):
            pass

    TOKEN = 'WGTOKEN'
    requester = Requester()
    held = dict((name, sys.modules.get(name)) for name in
                ('helpers', 'constants', 'gui', 'gui.shared',
                 'gui.shared.utils', 'gui.shared.utils.requesters'))
    held_attempt = link_module.Attempt
    try:
        helpers = modules.ModuleType('helpers')
        helpers.isPlayerAccount = lambda: True
        sys.modules['helpers'] = helpers
        constants = modules.ModuleType('constants')

        class TokenType(object):
            WGNI = 'WGNI'
        constants.TOKEN_TYPE = TokenType
        sys.modules['constants'] = constants
        for name in ('gui', 'gui.shared', 'gui.shared.utils'):
            sys.modules[name] = modules.ModuleType(name)
        requesters = modules.ModuleType('gui.shared.utils.requesters')
        requesters.getTokenRequester = lambda kind: requester
        sys.modules['gui.shared.utils.requesters'] = requesters
        link_module.Attempt = FakeAttempt

        link = GameLink(Session(), store=workdir + '/credential-links.json',
                        account_id=lambda: '554095149')
        link._follow_account()

        link.connect(twitch=True)
        check("the player's browser is sent to our page, and nowhere else first",
              opened['outside'].startswith(config.API_BASE.rstrip('/')
                                           + '/api/connect/game/'))
        check('which carries no Wargaming credential, in no part of the address',
              '#' not in opened['outside'] and 'token' not in opened['outside']
              and TOKEN not in opened['outside'])
        check('and the game window gets no address while a chain goes on to Twitch',
              opened['inside'] is None)
        check('nothing was asked of the client, so there is no token to leak',
              requester.asked == 0)

        # And the other way of asking, which used to open the game's own
        # window on wargaming.net's sign-in-by-token, is the same chain now.
        # The token never reached our server there either; the CLIENT wrote
        # the address it opened into game.log in full, four lines per attempt,
        # token in clear. Wargaming's review refused the release for it on
        # 2026-12-11 and asked for this flow instead.
        # Linking the account alone is the path the garage card takes, and the
        # one that opens the game's own window. Its first address has to be
        # Wargaming's, because that browser refuses ours.
        opened.clear()
        link.connect(twitch=False)
        check("the game's own window is sent to Wargaming's own sign-in",
              opened['inside'].startswith('https://' + config.REGION
                                          + '.wargaming.net/id/'))
        check('which is where the token goes, and the only address holding it',
              TOKEN in opened['inside'])
        check('it forwards to the sign-in the site resolved, and to nothing else',
              urllib.quote_plus(OPENID) in opened['inside'])
        # The callback that comes back to us is composed by the SITE now, out
        # of what was asked here: a redirect_uri taken from a caller would be
        # a way to have Wargaming deliver an access token anywhere.
        check('which the site was asked for, with the hash of our secret',
              asked['url'].startswith(config.API_BASE.rstrip('/')
                                      + '/api/game/sign-in?')
              and proof.secret_hash(opened['secret']) in asked['url']
              and 'region=' + config.REGION in asked['url']
              and 'account=554095149' in asked['url'])
        check('and that question carried no credential of the game\'s either',
              TOKEN not in asked['url'] and 'token' not in asked['url'])
        check('the client was asked for that token once, and once only',
              requester.asked == 1)
        check("the player's own browser is still offered our page as the way out",
              opened['outside'].startswith(config.API_BASE.rstrip('/')
                                           + '/api/connect/game/'))
        check('and OUR address carries no credential, in no part of it',
              TOKEN not in opened['outside'] and '#' not in opened['outside']
              and 'token' not in opened['outside'])

        # An answer that does not name a Wargaming address opens no window at
        # all. The player goes to their own browser, which is a chain that
        # works, rather than to a window on somebody else's page holding the
        # game's own token.
        for refused in ('{"url": "https://unicum.gg/api/connect/game/x"}',
                        '{"url": "https://eu.wargaming.net.example.com/id/"}',
                        '{"url": "javascript:alert(1)"}',
                        '{"nothing": true}',
                        'not json at all'):
            answer['body'] = refused
            opened.clear()
            link.connect(twitch=False)
            check('no window on an answer that is not theirs: %s' % refused[:44],
                  opened.get('inside') is None
                  and opened['outside'].startswith(config.API_BASE.rstrip('/')))
        answer['body'] = '{"url": "%s"}' % OPENID
        answer['code'] = 503
        opened.clear()
        link.connect(twitch=False)
        check('nor on a site that did not answer at all',
              opened.get('inside') is None)
        answer['code'] = 200
    finally:
        link_module.Attempt = held_attempt
        for name, module in held.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module

def check_a_repeat_continue_while_signing_in_is_ignored(workdir):
    """A second Continue, while Wargaming is still handing out the sign-in
    token, is ignored rather than cancelling and restarting the link.

    This is the exact edge Wargaming refused the link for TWICE -- 0.21.2 and
    0.21.3 -- and no test caught it, because the token requester the other link
    checks fake answers synchronously, so the window where a token is still
    being fetched never stays open across a second click. This one HOLDS the
    token: the first click asks for it and the answer is kept back, a second
    click lands while it is pending, and only then is the token delivered.

    The old guard cancelled the request in flight on the second click and then
    bailed on `isInProcess`, so both clicks died and account linking sat idle.
    The fix: the repeat is a no-op, the first request lands with the sharing
    choice it began with, and Back still cancels even mid-fetch.
    """
    import sys
    import types as modules

    from unicum.core.game_link import link as link_module
    from unicum.core.game_link.link import GameLink

    #: A real Wargaming sign-in address, so `read_sign_in` accepts it and the
    #: attempt starts; the same shape as the other link check uses.
    SIGN_IN = ('https://eu.wargaming.net/id/openid/?openid.mode=checkid_setup'
               '&openid.return_to=https%3A%2F%2Funicum.gg%2Fapi%2Fid%2Fcomplete')
    opened = []

    class FakeAttempt(object):
        """Stands in for `Attempt`: records the sharing choice it was made with
        and whether it was cancelled, and never opens a browser."""

        def __init__(self, link, secret, done, twitch, account, share=True):
            self.share = share
            self.cancelled = False

        def start(self, inside, outside):
            opened.append(self)

        def cancel(self):
            self.cancelled = True

    class Answered(object):
        def __init__(self):
            self.responseCode = 200
            self.body = '{"url": "%s"}' % SIGN_IN

    class Session(object):
        def repeat(self, interval, callback):
            pass

        def fetch(self, url, callback=None, **kwargs):
            # The site resolves the sign-in address synchronously; that is not
            # the asynchrony this test is about (the token requester is).
            if callback is not None:
                callback(Answered())

    class DeferredRequester(object):
        """The client's token requester, but HOLDING its callback instead of
        answering at once, so a click can arrive while a token is still being
        fetched -- the real client's asynchrony, which the synchronous fake in
        the other link checks cannot show."""

        def __init__(self):
            self.asked = 0
            self._pending = []
            self._in = False

        def isInProcess(self):
            return self._in

        def request(self, timeout=None):
            self.asked += 1
            self._in = True

            def answer(callback):
                self._pending.append(callback)
            return answer

        def deliver(self):
            self._in = False
            pending, self._pending = self._pending, []
            for callback in pending:
                callback(Token())

    class Token(object):
        def isValid(self):
            return True

        def getDatabaseID(self):
            return 554095149

        def getToken(self):
            return 'WGTOKEN'

    requester = DeferredRequester()
    held = dict((name, sys.modules.get(name)) for name in
                ('helpers', 'constants', 'gui', 'gui.shared',
                 'gui.shared.utils', 'gui.shared.utils.requesters'))
    held_attempt = link_module.Attempt
    try:
        helpers = modules.ModuleType('helpers')
        helpers.isPlayerAccount = lambda: True
        sys.modules['helpers'] = helpers
        constants = modules.ModuleType('constants')

        class TokenType(object):
            WGNI = 'WGNI'
        constants.TOKEN_TYPE = TokenType
        sys.modules['constants'] = constants
        for name in ('gui', 'gui.shared', 'gui.shared.utils'):
            sys.modules[name] = modules.ModuleType(name)
        requesters = modules.ModuleType('gui.shared.utils.requesters')
        requesters.getTokenRequester = lambda kind: requester
        sys.modules['gui.shared.utils.requesters'] = requesters
        link_module.Attempt = FakeAttempt

        link = GameLink(Session(), store=workdir + '/repeat-links.json',
                        account_id=lambda: '554095149')
        link._follow_account()

        # First Continue, sharing ON: the token is asked for and held back.
        link.connect(twitch=False, share=True)
        check('the first Continue asks Wargaming for exactly one token',
              requester.asked == 1)
        check('and nothing opens while that token is still being fetched',
              opened == [])

        # Second Continue, sharing OFF, while the first token is still pending:
        # it must be ignored -- no second token, the first request untouched.
        link.connect(twitch=False, share=False)
        check('a repeat Continue mid-fetch asks for no second token',
              requester.asked == 1)

        # The held token lands: exactly one sign-in opens, and it carries the
        # FIRST click's sharing choice, not the repeat's.
        requester.deliver()
        check('exactly one sign-in opens when the held token lands',
              len(opened) == 1)
        check('and it keeps the sharing choice the first click began with',
              bool(opened) and opened[0].share is True)

        # Back still cancels, even mid-fetch: a token that lands after it
        # opens nothing.
        del opened[:]
        link.connect(twitch=False, share=True)
        check('a fresh Continue starts another token fetch',
              requester.asked == 2)
        link.cancel_connect()
        requester.deliver()
        check('Back mid-fetch cancels: a token landing after it opens nothing',
              opened == [])
    finally:
        link_module.Attempt = held_attempt
        for name, module in held.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module

def check_link_window_fits():
    """The window is as tall as the screen can hold, and never taller.

    Wargaming's confirmation page puts its button just below the fold of the
    650 this used to ask for, and the window is not resizable, so the player
    had to guess that there was more page. It is taller now, but a ceiling
    matters as much as the gain: the client does not shrink a window to fit,
    so a height a 768-tall screen cannot hold would put the same button under
    the bottom of the screen, where scrolling cannot reach it at all.
    """
    import sys
    from unicum.core.game_link import in_game

    held = sys.modules.get('GUI')

    class Screen(object):
        height = 1440

        def screenResolution(self):
            return (2560, self.height)

    screen = Screen()
    sys.modules['GUI'] = screen
    try:
        check('a tall screen gets the button in the window',
              in_game.size() == (in_game.WIDTH, in_game.TALL))
        screen.height = 768
        width, height = in_game.size()
        check('and the smallest screen the game supports still holds the window',
              height <= 768 and height >= in_game.SHORT)
        screen.height = 600
        check('a screen smaller than the game allows is not made worse',
              in_game.size() == (in_game.WIDTH, in_game.SHORT))
        del sys.modules['GUI']
        check('a client that will not say falls back to the size that always fitted',
              in_game.size() == (in_game.WIDTH, in_game.SHORT))
    finally:
        if held is None:
            sys.modules.pop('GUI', None)
        else:
            sys.modules['GUI'] = held


def check_link_window_way_out():
    """The first screen can be left, which is the whole of the offer.

    The window has no cross of its own: it is drawn WINDOW_FULLSCREEN so the
    client's olive caption and close button make way for the browser inside
    it. That left every exit to the page, and the page drew its only one over
    Wargaming's pages (`.back` is `display: none` until a browser is
    showing). So the opening screen -- the one every player meets, every
    sign-in -- had no way out at all, and the only move on it was Continue.

    Measured in the running client on 2026-12-09, by the only person who
    could ask: "quelle croix ?". Wargaming's review had already said it in
    other words.

    What it is now is a few words of the sentence under the button, which is
    the sentence that says why leaving costs nothing. So this asserts the
    three things that make it an exit rather than a decoration: it is in that
    note, it answers the click, and the only thing that moves under the
    pointer is its colour.
    """
    import io
    import os

    from checks.common import check, REPO

    where = os.path.join(REPO, 'res', 'gui', 'gameface', 'mods', 'unicum', 'LinkWindow')
    style = io.open(os.path.join(where, 'LinkWindow.css'), encoding='utf-8').read()
    page = io.open(os.path.join(where, 'LinkWindow.js'), encoding='utf-8').read()
    content = io.open(os.path.join(where, 'content.js'), encoding='utf-8').read()

    check('the way out is under the note, and only its first words the click',
          'const leave = div("leave", column);' in page
          and 'leaveLink.textContent = "Leave this for now";' in page
          and 'and it comes back next time you are in the garage.' in page)
    check('and it is "Leave this for now" that closes the window',
          'leaveLink.addEventListener("click", () => send("cancel"));' in page)
    # The prompt is one general line and names no single feature of the pack:
    # whoever installed one archive and nothing else is not sold something
    # another archive draws, and a list of things they do not have reads as a
    # warning.
    check('the prompt is one general line, and the button shares as it links',
          "unicum.gg's mods are used with a unicum.gg account." in page
          and 'cta.textContent = "Continue with Wargaming";' in page)
    said = page[page.index('const lead = document.createElement("p");'):
                page.index('column.appendChild(lead);')]
    for other in ('minimap', 'flag', 'rating', 'battles', 'replays', 'loadouts'):
        check('and does not name the %s, which most readers do not have' % other,
              other not in said)
    rule = style[style.index('.leave-link {'):]
    rule = rule[:rule.index('}')]
    check('only "Leave this for now" is the click, revealed by the pointer',
          'cursor: pointer' in rule and 'text-decoration' not in rule)
    check('and it brightens on hover',
          '.leave-link:hover { color: #f5f5f5; }' in style)
    # The link screen (2026-12-27): no consent box. It details what is shared
    # right above the button; the primary links AND shares, and a quiet line
    # below it links without sharing. Each upload has its own box in the
    # settings afterwards.
    check('there is no consent box and the primary is not gated',
          'div("consent"' not in page
          and 'let sharing' not in page
          and 'cta.classList.add("off")' not in page)
    check('the primary links and shares the moment it is pressed',
          'cta.addEventListener("click", () => send("continue"));' in page)
    check('and a quiet line links without sharing',
          'const decline = div("decline", column);' in page
          and 'declineLink.textContent = "Continue without sharing";' in page
          and 'declineLink.addEventListener("click", () => send("continue_noshare"));'
          in page)
    drule = style[style.index('.decline-link {'):]
    drule = drule[:drule.index('}')]
    check('the quiet line is the muted grey of the rest, the pointer apart',
          'color: #5f5f5f' in drule and 'cursor: pointer' in drule)
    # The disclosure Wargaming's review asked for lives on the card (content.js):
    # what sharing sends, including that a replay carries the battle's chat.
    check('the card says what sharing sends, chat included',
          'battle' in content and 'replay' in content
          and 'chat' in content and 'vehicles are set up' in content)
    # The last screen leads to the site: the player's own page and the site,
    # beside the Discord, each opened in the player's own browser.
    check('the last screen offers the unicum.gg links and the Discord',
          '"Open your unicum.gg page"' in page
          and '"Explore unicum.gg"' in page
          and '"Join the Discord"' in page)
    consent = io.open(os.path.join(REPO, 'src', 'unicum', 'core', 'game_link',
                                   'consent.py'), encoding='utf-8').read()
    check('a non-Twitch link writes the sharing choice for the given account',
          'dict((kind, bool(share)) for kind in UPLOAD_KINDS)' in consent
          and 'def record(account, share' in consent)
    # The ending belongs to the window, not to whoever opened it. The
    # automatic offer drew it and the account card's Connect did not, so
    # linking from the card left the site's own /connect/done page showing
    # inside our window, with its header under ours and its own Back to the
    # garage button (screenshot from the client, 2026-12-09).
    source = io.open(os.path.join(REPO, 'src', 'unicum', 'core', 'game_link',
                                  'entry_window.py'), encoding='utf-8').read()
    check("the window hands the link ITS OWN ending, not the caller's",
          'link.connect(ended, twitch=twitch, share=share)' in source
          and 'link.connect(done' not in source)
    check('and the site links are built as our own addresses',
          'addresses.profile_url(' in source and 'addresses.home_url(' in source)
    check('and draws the last screen before the caller hears about it',
          'window.finished(name)' in source
          and source.index('window.finished(name)') < source.index('done(name, twitch_state)'))
    # The sharing choice is recorded by the link attempt, with ITS OWN account,
    # only on a non-Twitch link that actually landed and chose to share -- never
    # the account merely signed in now, which a switch mid-sign-in could change
    # (CodeRabbit, PR #66), and never in the entry window before the sign-in.
    attempt = io.open(os.path.join(REPO, 'src', 'unicum', 'core', 'game_link',
                                   'attempt.py'), encoding='utf-8').read()
    check('the attempt writes the sharing choice for its own account on a non-Twitch link',
          'if not self._twitch:' in attempt
          and 'consent.record(self._account, self._share)' in attempt)
    check('and the entry window never records it from the signed-in account',
          'consent.record' not in source)

    check('and the bar keeps its one job, the page it is drawn over',
          '.panel.reading .back { display: block; }' in style
          and 'back.textContent = "Cancel";' in page)


def check_link_window_door():
    """The page's own "Back to the garage" takes the window away.

    The window has no close button of the client's own (see
    `check_link_window_way_out`), so the page draws every exit there is: the
    quiet one at the far edge of the bar, and this one at the end.

    What this is for is the ending: the page says "Back to the garage" and a
    page cannot close a window the client owns. So it asks for an address,
    and the one address that is a door is told apart from the ones that are
    links out. Without that split, pressing it opened unicum.gg's home page
    in the player's real browser and left the window exactly where it was.
    """
    import io
    import os

    from checks.common import check, REPO

    source = io.open(os.path.join(REPO, 'src', 'unicum', 'core', 'game_link',
                                  'in_game.py'), encoding='utf-8').read()
    # The addresses moved out of `in_game` when it outgrew the line limit;
    # the filter that answers them did not, because it closes the window.
    where = io.open(os.path.join(REPO, 'src', 'unicum', 'core', 'game_link',
                                 'addresses.py'), encoding='utf-8').read()

    check('the door is one of the addresses the page already uses',
          "CLOSE = OUT_PATH + '?to=close'" in where)
    check('and it is told apart from the links that open outside',
          'if url.startswith(door):' in source
          and 'outside.open_link(url)' in source)
    check('the window is taken away on the next tick, not inside the answer',
          'BigWorld.callback(0.0, self.close)' in source)
    # Twice, and each one is a different reason to stand in the way.
    # One covers the door and the links out, which share a return. The other
    # is the refusal: an ending the site would otherwise draw, under a second
    # header, in a window the mod is already answering in. Anything else must
    # be let through -- a filter that stops a navigation it does not
    # recognise is how CONFIRM came to do nothing for an hour on 2026-12-09.
    check('and the navigation is stopped for the door, the links and a refusal',
          source.count('BrowserFilterResult(stopNavigation=True)') == 2)

    # Neither way out of the window is a parameter of `load`, so both are
    # answered through the client's own hooks. What follows are the ways that
    # could go wrong: left answered for every window, answered for somebody
    # else's, or stranded on a dead module by a hot reload.
    sealed = io.open(os.path.join(REPO, 'src', 'unicum', 'core', 'game_link',
                                  'no_exit.py'), encoding='utf-8').read()

    check('the cross is taken off for one load, not for the alias',
          "config['canClose'] = False" in sealed
          and 'VIEW_ALIAS.BROWSER_WINDOW_MODAL' in sealed)
    check('and put back when the window arrives, when it does not, and on a clock',
          source.count('no_exit.opening(False)') == 2
          and 'BigWorld.callback(_CROSS_BACK_AFTER' in sealed)
    check('the escape key is refused through the hook the client asks with',
          'BrowserWindow.onTryClosing = onTryClosing' in sealed
          and 'return False' in sealed)
    check('and only for our own window, told apart by its browser id',
          "getattr(view, '_BrowserWindow__browserID', None) in _SEALED" in sealed
          and 'no_exit.unseal()' in source)
    # Sealed from the start, the window held the player on Wargaming's pages,
    # where we control nothing and a page that fails to load leaves no button
    # at all. It did that twice within ten minutes of being written. So the
    # refusal begins where our own page does, and that page always has a door.
    check('and only once the browser is back on a page of ours',
          'no_exit.seal(self._id)' in source
          and source.index('the browser is back on unicum.gg')
              < source.index('no_exit.seal(self._id)'))
    # Both patches and the deferred callback. A reload empties the globals of
    # the module a function was written in, so a name bound at definition
    # fires into None later: the thirty-second timer did exactly that, in the
    # log, minutes after it was added.
    check('every deferred call reads the live module, so a reload cannot strand it',
          sealed.count('from unicum.core.game_link import no_exit as live') == 3
          and 'BigWorld.callback(_CROSS_BACK_AFTER, _cross_back)' in sealed)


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
