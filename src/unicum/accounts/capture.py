"""Remembering an account, once it has actually signed in.

Two moments, and both are needed.

`connectionMgr.onLoggedOn` carries the LoginApp's answer, which is where the
new `token2` is and the only place it ever appears. But it does not say which
account it belongs to: the response has a nickname, not a database id, and the
nickname is not a key -- it can be bought and changed.

`g_playerEvents.onAccountShowGUI` is the garage, by which time
`BigWorld.player().databaseID` is the id. So the token waits between the two
and is written down with the id.

That is the client's OWN order for this. `gui/login/Manager.py`'s
`_WgcModeManager.__onAccountDone` holds `token2` from the login response and
hands it to `WGC.storeToken2(token2, BigWorld.player().databaseID)` at
`onAccountShowGUI`, for exactly this reason. Nothing here parses the token to
get the id out of it, even though its first field looks like one: an opaque
credential's shape is not a promise.

A login that never reaches the garage therefore stores nothing, which is the
right way round: a token that was never good for a session is not worth
keeping.
"""
from __future__ import absolute_import

import logging

import BigWorld

from unicum.accounts import store, wgc

_logger = logging.getLogger('unicum.accounts.capture')


def realm():
    """The realm this client logs in to, as the login params spell it.

    `AUTH_REALM` is what `connection_mgr.__setConnectionData` puts in the
    params, so it is the realm a token2 is scoped to. `CURRENT_REALM` is the
    fallback for a client that has only ever had that one.
    """
    try:
        import constants
    except ImportError:
        return ''
    return str(getattr(constants, 'AUTH_REALM', None)
               or getattr(constants, 'CURRENT_REALM', None) or '')


def _login_manager():
    from helpers import dependency
    from skeletons.gui.login_manager import ILoginManager
    return dependency.instance(ILoginManager)


def _connection_manager():
    from helpers import dependency
    from skeletons.connection_mgr import IConnectionManager
    return dependency.instance(IConnectionManager)


class Capture(object):
    """Holds a login's token between the answer and the garage."""

    def __init__(self, session, settings):
        self._session = session
        self._settings = settings
        self._pending = None
        self._remembered = False

    def install(self):
        if not store.available():
            _logger.info('this client has no wg_cpdata; accounts are not remembered')
            return False
        connection = _connection_manager()
        self._session.subscribe(connection.onLoggedOn, self._on_logged_on)
        # Dropped on a disconnect, so a token is never held longer than the
        # login it belongs to. Without it the held token would survive until
        # the next garage, whenever that came and whoever it belonged to.
        self._session.subscribe(connection.onDisconnected, self._on_disconnected)
        from PlayerEvents import g_playerEvents
        self._session.subscribe(g_playerEvents.onAccountShowGUI, self._on_account)
        self._remembered = self._remembering()
        self._settings.on_change(self._on_settings)
        return True

    def _on_settings(self):
        """Turned off means gone, not "stop adding to it".

        A list of relogin tokens nobody asked to keep is the thing to be rid
        of, so the file goes with the setting rather than outliving it on
        disk until somebody turns it back on.
        """
        now = self._remembering()
        if self._remembered and not now:
            store.forget_all()
            _logger.info('accounts are no longer remembered; the stored ones are gone')
        self._remembered = now

    def _on_disconnected(self, *_):
        self._pending = None

    def _remembering(self):
        return bool(self._settings['accounts'].get('remember'))

    def _on_logged_on(self, response):
        """Hold the token the LoginApp just issued, if there is one."""
        self._pending = None
        if not self._remembering() or not isinstance(response, dict):
            return
        token2 = response.get('token2') or ''
        if not token2:
            # A login that returns no token2 cannot be replayed, and that is
            # not a failure: an offline login and a social one both do it.
            return
        manager = _login_manager()
        try:
            login = manager.getPreference('login') or ''
            server = manager.getPreference('server_name') or ''
        except Exception:
            _logger.exception('could not read the login preferences')
            return
        self._pending = {
            'name': response.get('name') or '',
            'login': login or wgc.user_name(),
            'server': server,
            'token2': token2,
        }

    def _on_account(self, *_):
        """At the garage, write the held token down against the account id."""
        pending, self._pending = self._pending, None
        if pending is None or not self._remembering():
            return
        dbid = _database_id()
        if not dbid:
            _logger.info('no account id at the garage; this login is not remembered')
            return
        if not pending['login']:
            _logger.info('account %s signed in without a login this mod can replay; '
                         'not remembered', dbid)
            return
        if store.remember(dbid, pending['name'], pending['login'], realm(),
                          pending['server'], pending['token2']):
            _logger.info('remembered %s (%s) on %s', pending['name'], dbid, realm())


def _database_id():
    player = BigWorld.player()
    found = getattr(player, 'databaseID', None) if player is not None else None
    return str(found) if found else ''
