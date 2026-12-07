"""The Wargaming Game Center, as far as the client lets this mod see it.

Everything about the Game Center lives here, because what it can and cannot
be asked is the one thing about this mod that keeps being rediscovered. What
it CANNOT be asked is in `accounts/__init__.py`: there is no call that lists
its accounts or chooses one, which is why this mod keeps a list of its own.

What it can be asked is here: who it signed in as, and whether its login mode
still holds the form.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.accounts.wgc')


def user_name():
    """The Game Center account's login, when the client was launched by it.

    A Game Center login never fills `_preferences['login']` -- the whole
    point of it is that the player typed nothing -- so without this the only
    accounts this mod could ever learn are the ones signed in by hand.
    """
    try:
        import WGC
    except ImportError:
        return ''
    try:
        return WGC.getUserName() or ''
    except Exception:
        _logger.debug('WGC.getUserName failed', exc_info=True)
        return ''


def user_id():
    """The Game Center account's database id as text, or ''.

    The same id the store files accounts under: the client hands its token
    back with `WGC.storeToken2(token2, BigWorld.player().databaseID)`, so
    the two agree. Read so that the account the Game Center is holding is
    offered once -- as the list's first row, the client's own -- and not a
    second time as a stored account with the same name under it.
    """
    try:
        import WGC
    except ImportError:
        return ''
    try:
        found = WGC.getUserId()
        return '%d' % int(found) if found else ''
    except Exception:
        _logger.debug('WGC.getUserId failed', exc_info=True)
        return ''


def available():
    """Whether there is a Game Center here to sign in through at all."""
    try:
        import WGC
    except ImportError:
        return False
    try:
        return bool(WGC.getUserId())
    except Exception:
        _logger.debug('WGC.getUserId failed', exc_info=True)
        return False


def current_account():
    """The account the Game Center holds right now: {dbid, name, realm}, or None.

    `getUserId`/`getUserName` are a cache. The player can switch account in the
    Game Center app without relaunching the game, and until the game asks the
    Game Center to prepare a login the cache stays on the old account. Measured
    in the client: after switching to Easily in the app, `getUserId` still read
    the launch account until a `prepare` call, after which it read Easily with
    a fresh token. So a caller that wants the current account calls `refresh()`
    first; and `one_click_login` refreshes again itself, so a momentarily stale
    name on screen never signs in the wrong account.
    """
    try:
        import WGC
    except ImportError:
        return None
    try:
        uid = WGC.getUserId()
        if not uid:
            return None
        return {
            'dbid': '%d' % int(uid),
            'name': WGC.getUserName() or '',
            'realm': (WGC.getRealm() or '').upper(),
        }
    except Exception:
        _logger.debug('WGC.current_account failed', exc_info=True)
        return None


def refresh():
    """Pull the account the player selected in the Game Center app forward.

    `WGC.prepareLogin()` is the call that re-reads the active account, NOT
    `WGC.prepare()`. Measured in the client on 2026-12-07, Game Center form up,
    switching account in the app: `prepare()` kept returning the old account
    call after call, while `prepareLogin()` flipped `getUserId`/`getUserName`
    to the switched-to one on the next try. It is the same call the client's
    own `Manager.tryPrepareWGCLogin` makes, and it re-syncs without starting a
    login. Best-effort: a client with no Game Center has no WGC module, and a
    refusal just leaves the cached account showing -- cosmetic, because the
    sign-in refreshes again.
    """
    try:
        import WGC
    except ImportError:
        return False
    try:
        WGC.prepareLogin()
        return True
    except Exception:
        _logger.debug('WGC.prepareLogin failed', exc_info=True)
        return False


def open_game_center():
    """Bring up the Game Center app so the player can switch account.

    The one thing a mod cannot do through the WGC module is CHOOSE an account:
    its nineteen calls read the current one and prepare it, and none selects or
    lists. The choice lives in the Game Center app, so this opens it. The
    `wgc://` protocol is registered to the Game Center executable and the app
    is single-instance, so the URL focuses the running app rather than starting
    a second. `os.startfile` is the Windows shell-open. Best-effort: there is
    nothing to fall back to, so a refusal is reported and dropped.
    """
    try:
        import os
        os.startfile('wgc://')
        return True
    except Exception:
        _logger.warning('could not open the Game Center', exc_info=True)
        return False


def one_click_login(session, connection, host, done=None):
    """Sign in as the account the Game Center holds now, with no password.

    This is the client's OWN Game Center login path, and the only token2 login
    that works. `WGC.prepareToken()` makes the Game Center mint a fresh token
    for its active account; `WGC.loginData()` carries that token WITH the
    session it is paired to; `initiateConnection(params, '', host)` sends it,
    exactly as `_WgcModeManager.__wgcConnect` does.

    Replaying a token this mod stored cannot stand in for it. A token2 is
    refused ("Invalid token2", status 68) unless the session it came with is
    presented too, and that session is the Game Center's -- alive, account-
    bound and rotating. Both were measured the hard way; see accounts/README.

    `prepareToken` moves `WGC.processingState()` toward LOGIN_IN_PROGRESS. The
    client polls for that before reading loginData, so this does too, bounded,
    and reports through `done(True|False)` so the list can redraw.
    """
    try:
        import WGC
        import constants
    except ImportError:
        _logger.info('no Game Center to sign in through')
        _finish(done, False)
        return
    states = constants.WGC_STATE
    try:
        WGC.prepareToken()
    except Exception:
        _logger.exception('WGC.prepareToken failed')
        _finish(done, False)
        return

    tries = {'left': 40}

    def step():
        try:
            state = WGC.processingState()
        except Exception:
            _logger.exception('WGC.processingState failed')
            _finish(done, False)
            return
        if state == states.LOGIN_IN_PROGRESS:
            _connect(WGC, connection, host, done)
            return
        if state == states.WAITING_TOKEN_1 and tries['left'] > 0:
            tries['left'] -= 1
            session.callback(0.05, step)
            return
        # OFF, READY_TO_LOGIN, DISABLED, ERROR, LOGGEDIN, or out of tries: the
        # Game Center is not in a state to hand over a token.
        try:
            WGC.printLastError()
        except Exception:
            pass
        _logger.info('the Game Center did not become ready to sign in (state %r)', state)
        _finish(done, False)

    step()


def _connect(WGC, connection, host, done):
    try:
        params = dict(WGC.loginData() or {})
    except Exception:
        _logger.exception('WGC.loginData failed')
        _finish(done, False)
        return
    if not params.get('token2'):
        _logger.info('the Game Center gave no token to sign in with')
        _finish(done, False)
        return
    try:
        connection.initiateConnection(params, '', host or '')
    except Exception:
        _logger.exception('initiateConnection through the Game Center failed')
        _finish(done, False)
        return
    _logger.info('signing in as the Game Center account')
    _finish(done, True)


def _finish(done, ok):
    if done is not None:
        try:
            done(ok)
        except Exception:
            _logger.exception('the sign-in callback failed')


def mode(view):
    """The Game Center's login mode while it still holds the login, or None.

    Matched by name and by its own flag rather than by an import: the class
    lives under `gui.Scaleform.daapi.view.login.login_modes`, a client without
    the Game Center has no such mode at all, and `__wgcStoredUserSelected` is
    what the mode itself asks before taking any login (`WgcMode.doLogin`).
    Once it is False the mode delegates everything to its fallback, which is
    the ordinary credentials mode, and there is nothing left to hand back.
    """
    found = getattr(view, '_loginMode', None)
    if found is None or type(found).__name__ != 'WgcMode':
        return None
    return found if getattr(found, '_WgcMode__wgcStoredUserSelected', False) else None


def mend_login(session, view):
    """Make the stopped Game Center mode answer the form's own login.

    True when the patch is in, False when there was no such mode to patch.

    `WgcMode` hands everything to its fallback once the player takes the
    login back -- `onPopulate`, `updateForm` and `doLogin` all delegate when
    `__wgcStoredUserSelected` is False -- everything except the `login`
    property, which answers '' instead. That is what `LoginView.update`
    builds the Email field from, so an account picked here whose token had
    expired came up with an EMPTY address and the player had to type it
    after all: the one chore this mod exists to remove. Measured in the
    client, with the address sitting in `_preferences['login']` where the
    client's own credentials mode would have read it.

    Patched on the class the moment a mode of that kind is seen, and given
    back by the session like every other hook.
    """
    found = getattr(view, '_loginMode', None) if view is not None else None
    if found is None or type(found).__name__ != 'WgcMode':
        return False
    session.patch(type(found), 'login', _fallback_login)
    return True


def _fallback_login(original):
    """`WgcMode.login`, answering the fallback mode once the WGC has let go.

    One property, restored by identity on close like every other patch.
    """
    def login(held):
        if getattr(held, '_WgcMode__wgcStoredUserSelected', False):
            return original.fget(held)
        fallback = getattr(held, '_fallbackMode', None)
        if fallback is None:
            return original.fget(held)
        return fallback.login

    return property(login)
