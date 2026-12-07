"""Choosing a stored account, and what to do when its token is dead.

THE CLIENT'S OWN PATH, SEEDED

A login with a relogin token is not a mode this mod invents: it is what the
client does for its own "remember me". `Manager.initiateLogin` reads
`_preferences['token2']` and, finding one, sends `auth_method: 'token2'`
instead of `'basic'`; `connection_mgr.__setConnectionData` then forces the
password to `''` rather than hashing one. So the whole of signing in as a
stored account is to put its token where the client already looks, and let
the client's own CONNECT button do the rest.

That is also why the handling of everything that can go wrong is already
written: `LoginView._populate` subscribes the view to `connectionMgr.onRejected`,
`onQueued` and `onKickWhileLoginReceived` before this mod does anything, so a
rejected login draws the game's own error, a queue draws the game's own queue
dialog, and a ban draws the ban dialog.

WHY THE CONNECT BUTTON IS INTERCEPTED AT `initiateLogin`

Because the button does not go to one place. `LoginView.onLogin` hands the
form's own fields to `self._loginMode.doLogin(...)`, and which mode that is
decides everything: `CredentialsMode` ends at
`_loginManager.initiateLogin(...)`, while `WgcMode` ends at
`_loginManager.tryWgcLogin(serverName)` -- which asks the Game Center for ITS
token and never looks at the form at all. Reading the form's fields back out
would therefore be trusting a form whose contents the active mode may ignore.

`initiateLogin` is where every credentials login arrives, with the arguments
that are actually sent, so that is where the chosen account replaces them.
The Game Center's own path never reaches it, which is why choosing an account
hands the login back to the form first -- see `select`.

WHY `rememberUser` IS FORCED

Because the answer's token2 is `temporary: '0'` -- a LASTING one -- only for a
login that asked to be remembered. A temporary token signs in once and leaves
this mod with nothing to store, so the list would quietly stop working after
each use. The client's own remember-me tick does the same thing to the same
preference; a player using an account selector has asked for exactly that.

WHAT A DEAD TOKEN LOOKS LIKE

`SESSION_END`. The client normalises it: `__serverResponseHandler` reads the
LoginApp's `errorMessage`, and when it is one of `INVALID_TOKEN2_EXPIRED`
("Token2 expires time", "Invalid token2") it rewrites the status to
`SESSION_END` before announcing the rejection. So the mod does not have to
match server text. `LOGIN_REJECTED_INVALID_PASSWORD` is taken too, because
that is the other status the client's own Game Center retry
(`_WgcModeManager.checkWgcCouldRetry`) treats as "this token is no good".
"""
from __future__ import absolute_import

import logging

from unicum.accounts import store, wgc
from unicum.accounts.gc_card import GcCard

_logger = logging.getLogger('unicum.accounts.switching')

#: The row that gives the form back to the client, so the player can sign in
#: as somebody the list has never seen.
OTHER = '-other-'


def _statuses():
    """The two rejection statuses that mean the token, not the player."""
    try:
        from connection_mgr import LOGIN_STATUS
    except ImportError:
        return ('SESSION_END', 'LOGIN_REJECTED_INVALID_PASSWORD')
    return (LOGIN_STATUS.SESSION_END, LOGIN_STATUS.LOGIN_REJECTED_INVALID_PASSWORD)


def _login_manager():
    from helpers import dependency
    from skeletons.gui.login_manager import ILoginManager
    return dependency.instance(ILoginManager)


def _connection_manager():
    from helpers import dependency
    from skeletons.connection_mgr import IConnectionManager
    return dependency.instance(IConnectionManager)


def _fallback_host():
    try:
        from predefined_hosts import AUTO_LOGIN_QUERY_URL
    except ImportError:
        return ''
    return AUTO_LOGIN_QUERY_URL


def _selected_server():
    """The host chosen in the form's server dropdown, or ''; it wins over the rest."""
    try:
        selected = _login_manager().servers.selectedServer
    except Exception:
        selected = None
    if selected and isinstance(selected, dict):
        return selected.get('data') or ''
    return ''


def server_for(entry):
    """Which server to sign in to: the one on screen, then the account's stored one."""
    return _selected_server() or entry.get('server') or _fallback_host()


class Switcher(object):
    """Which stored account the form is set to, and what became of it."""

    def __init__(self, session):
        self._session = session
        self._attempt = None  # the dbid of the account being signed in
        self._chosen = ''     # the dbid the player picked in the dropdown
        self._view = None
        self._on_outcome = None
        self._mended = False  # whether `wgc.mend_login` has run
        self._filled_for = None  # dbid `show` last filled the form for; see `show`
        # The Game Center card over the e-mail form, and its one-click CONNECT.
        self.card = GcCard(self)

    def install(self):
        connection = _connection_manager()
        self._session.subscribe(connection.onRejected, self._on_rejected)
        self._session.subscribe(connection.onLoggedOn, self._on_logged_on)
        manager = _login_manager()
        self._session.patch(type(manager), 'initiateLogin', self._wrap_initiate)
        self._session.on_close(self._give_back)
        return True

    def follow_view(self, view):
        """The live login view, or None once it is gone."""
        self._view = view
        if not self._mended:
            self._mended = wgc.mend_login(self._session, view)
        self.card.patch_mode(view)
        if view is None:
            # The screen the choice belonged to is gone. Nothing may outlive
            # it, least of all a seeded token (see `_unseed`) or a carried
            # one-click (see `card.show`).
            self.card.disarm()
            if self._chosen:
                self.clear()

    def follow_outcome(self, listener):
        """Called with no arguments after an attempt ends, to redraw."""
        self._on_outcome = listener

    @property
    def busy(self):
        return self._attempt is not None

    @property
    def chosen(self):
        return self._chosen

    def select(self, dbid):
        """Set the form to a stored account, for the client's CONNECT button.

        Nothing is sent here. The form is filled and the token is put where
        `initiateLogin` looks, and then the player presses the client's own
        button -- which is what they asked for, and what keeps the queue, the
        ban dialog and every error message the client's own.
        """
        if dbid == OTHER:
            self.clear()
            return True
        entry = self._entry(dbid)
        if entry is None:
            _logger.info('no stored account %s to choose', dbid)
            return False
        view = self._view
        if view is None:
            _logger.info('no login form to put %s in', dbid)
            return False
        mode = wgc.mode(view)
        if mode is not None:
            # The Game Center holds the login, and its CONNECT asks the Game
            # Center for its own token rather than reading the form. Handing
            # it back is the client's own "Switch Account", warning and all;
            # `WgcMode.changeAccount` only stops the mode, where
            # `SocialMode.changeAccount` would clear and write the player's
            # preferences, so this is called ONLY for the mode matched above.
            _logger.info('the Game Center holds the login; handing it back to the form')
            try:
                view.changeAccount()
            except Exception:
                _logger.exception('the Game Center would not hand the login back')
                return False
        self._chosen = dbid
        self._filled_for = None  # a fresh choice: `show` fills it once
        # A stored account is an e-mail-form choice, so the Game Center card
        # is not what CONNECT should sign in as any more.
        self.card.disarm()
        try:
            _login_manager()._preferences['login'] = entry['login']
        except Exception:
            _logger.exception('could not put %s in the form', dbid)
        if entry['token2']:
            try:
                _login_manager()._preferences['token2'] = entry['token2']
            except Exception:
                _logger.exception('could not seed the relogin token')
                return False
            _logger.info('%s (%s) is set in the form, token and all', entry['name'], dbid)
        else:
            # Known, but nothing to replay. The form gets its login and the
            # player gets the password field, which is the whole of what this
            # can honestly offer for it.
            self._unseed()
            _logger.info('%s (%s) has no token left; the form will ask for the password',
                         entry['name'], dbid)
        self.show()
        return True

    def clear(self):
        """Give the form back to the client, as it would be without this mod."""
        if self._chosen:
            _logger.info('the form is the client\'s again')
        self._chosen = ''
        self.card.disarm()
        self._unseed()
        view = self._view
        if view is not None:
            try:
                view.update()
            except Exception:
                _logger.exception('the login view would not redraw')

    def show(self):
        """Keep the chosen account seeded for the client's own CONNECT button.

        The account is SHOWN by the selector (accounts/selector) on the e-mail
        form now; all this does is keep the client's `_preferences` seeded with
        the account's login and, when it has one, its relogin token, so the
        client's own CONNECT signs in as the chosen account. Re-asserted every
        tick rather than once because the client redraws the form for its own
        reasons -- `LoginView.update` runs on a changed server list, on the
        remember tick and on every populate -- and can clear what was seeded.

        It does NOT draw the Game Center (filled) card for a token account any
        more. That card carries no selector in the mockup's design, so forcing
        it here from every tick left the player on a card with no way back to
        the list and flip-flopped with the client's own e-mail form -- the
        "rollback" the list showed the moment a stored account was chosen. The
        e-mail form stays the e-mail form; the card is reached only by the
        "use the Game Center account" button (accounts/use_gc, via `card.show`).
        """
        entry = self._chosen_entry()
        view = self._view
        if entry is None or view is None:
            return
        try:
            prefs = _login_manager()._preferences
            prefs['login'] = entry['login']
            if entry['token2']:
                prefs['token2'] = entry['token2']
        except Exception:
            _logger.exception('could not keep %s seeded in the form', entry['dbid'])
        if not entry['token2'] and self._filled_for != entry['dbid']:
            # No token to replay: redraw ONCE, on the choice, to fill the Email
            # the player finishes with a password. Not every tick -- `show` is
            # re-asserted every tick, and a redraw each time wiped the password
            # being typed (the "rollback"); the seeded login above keeps the
            # Email filled through the client's own populates.
            self._filled_for = entry['dbid']
            try:
                view.update()
            except Exception:
                _logger.exception('the login view would not redraw')

    def _entry(self, dbid):
        dbid = str(dbid or '')
        for row in store.load():
            if row['dbid'] == dbid:
                return row
        return None

    def _chosen_entry(self):
        return self._entry(self._chosen) if self._chosen else None

    def _wrap_initiate(self, original):
        """`initiateLogin` with the chosen account's own credentials.

        The form's fields are not trusted to carry them: see the module
        comment. With nothing chosen this is the client's call, untouched.
        """
        switcher = self

        def initiateLogin(manager, email, password, serverName,
                          isSocialToken2Login, rememberUser):
            entry = None
            try:
                entry = switcher._chosen_entry()
            except Exception:
                _logger.exception('could not read the chosen account')
            if entry is not None:
                email = entry['login']
                serverName = server_for(entry) or serverName
                if entry['token2']:
                    # A token2 login carries no password, and the client
                    # blanks it anyway (`__setConnectionData`).
                    password = ''
                    rememberUser = True
                switcher._attempt = entry['dbid']
                _logger.info('signing in as %s (%s) on %s',
                             entry['name'], entry['dbid'], serverName)
            return original(manager, email, password, serverName,
                            isSocialToken2Login, rememberUser)

        return initiateLogin

    def _unseed(self):
        """Take the token back out of the client's preferences.

        `Manager.initiateLogin` decides the method with
        `isToken2Login = isSocialToken2Login or self._preferences['token2']`
        -- read from the client's own bytecode -- so ANY token left in there
        makes the next sign-in a token2 login, whatever the player typed. A
        token left behind by a failed attempt would therefore turn their own
        login and their own password into a replay of a dead ticket, and the
        error they would be shown would be about the ticket.

        Every way out of an attempt clears it except success, where the
        client has just written the NEW token2 from the answer into the same
        place: clearing after that would throw away the player's remember-me.
        """
        try:
            _login_manager()._preferences['token2'] = ''
        except Exception:
            _logger.exception('could not take the relogin token back out')

    def _give_back(self):
        """On a reload: the form must not keep a choice whose code is gone."""
        self.card.disarm()
        if self._chosen:
            self._chosen = ''
            self._unseed()

    def prefill(self, entry):
        """Put an account's login in the form, for the player to finish.

        `update()` is the view's own redraw: it reads the login back out of
        the preferences through the login mode's `login` property, so this
        fills the field the same way the client fills it at startup.
        """
        manager = _login_manager()
        try:
            manager._preferences['login'] = entry['login']
        except Exception:
            _logger.exception('could not fill the login form')
            return
        # The form the player is about to use is a form with a password in
        # it, which is a `basic` login and not a replay of anything.
        self._unseed()
        view = self._view
        if view is not None:
            try:
                view.update()
            except Exception:
                _logger.exception('the login view would not redraw')

    def _on_logged_on(self, _response):
        self._attempt = None
        self._announce()

    def _on_rejected(self, status, _response=None):
        dbid, self._attempt = self._attempt, None
        if dbid is None:
            return
        # Before anything else, and whatever the reason: the attempt is over
        # and the seed must not outlive it.
        self._unseed()
        if status in _statuses():
            _logger.info('the stored token for %s is no good (%s); '
                         'keeping the account and asking for the password',
                         dbid, status)
            store.expired(dbid)
            entry = self._entry(dbid)
            if entry is not None:
                self.prefill(entry)
        else:
            # Anything else is about the server or the account, not the
            # token: a queue, a ban, a periphery that is down. The client
            # already told the player; the token stays.
            _logger.info('the login for %s was rejected: %s', dbid, status)
        self._announce()

    def _announce(self):
        if self._on_outcome is None:
            return
        try:
            self._on_outcome()
        except Exception:
            _logger.exception('could not redraw the account list')
