"""The Game Center card raised over the e-mail form, and its one-click CONNECT.

Split out of `switching.py`, which was two things in one file: choosing a
stored account for the client's own CONNECT (that stays there), and this --
drawing the native Game Center (filled) card on demand and making its CONNECT
and Switch Account one-click and reversible.

The way in is the e-mail form's "use the Game Center account" button
(accounts/use_gc), the mirror of the native Switch Account that has no button
of its own. Raising the card only DISPLAYS it and arms the one-click; nothing
is sent until the player presses CONNECT, exactly as the native card behaves.

The card owns the mode patch (doLogin, changeAccount) because those are what it
re-wires; the `Switcher` composes one as its public `card`, and callers
(accounts/use_gc) reach it as `switcher.card`. Everything still goes through
the one `Session` the Switcher was handed, so a reload gives it all back.
"""
from __future__ import absolute_import

import logging

from unicum.accounts import wgc

_logger = logging.getLogger('unicum.accounts.gc_card')


def connection_manager():
    """The client's connection manager, which a Game Center login sends through.

    The same one the client's own `_WgcModeManager.__wgcConnect` reaches at
    `connectionMgr.initiateConnection`.
    """
    from unicum.accounts import switching
    try:
        return switching._connection_manager()
    except Exception:
        _logger.exception('no connection manager to sign in through')
        return None


def current_host():
    """The server on screen, or the client's auto-login fallback.

    A Game Center login carries no server of its own, so it signs in to
    whichever the dropdown shows -- the same one `tryWgcLogin(serverName)` uses.
    """
    from unicum.accounts import switching
    return switching._selected_server() or switching._fallback_host()


class GcCard(object):
    """The Game Center card over the e-mail form: raise it, arm it, take it down."""

    def __init__(self, switcher):
        self._switcher = switcher
        self._session = switcher._session
        self._armed = False  # whether the card's CONNECT signs in one-click
        self._mode_patched = False  # whether the login mode's doLogin is taken

    @property
    def armed(self):
        return self._armed

    def show(self, name):
        """Draw the card over the e-mail form, and arm its CONNECT.

        Any stored-account choice is dropped so the two do not both fill the
        form, and the card is drawn ONCE rather than re-asserted:
        `LoginView.update` does not run on its own while the screen idles (the
        server pings only rebuild the server list), so the card stays until the
        player acts, and the native Switch Account can take it down without
        this putting it straight back.
        """
        switcher = self._switcher
        view = switcher._view
        if view is None:
            return False
        if switcher._chosen:
            switcher._chosen = ''
            switcher._unseed()
        self._armed = True
        try:
            view.as_showFilledLoginFormS({'haveToken': True,
                                          'userName': name or '',
                                          'icoPath': '',
                                          'socialId': ''})
        except Exception:
            _logger.exception('could not draw the Game Center card')
            self._armed = False
            return False
        _logger.info('the Game Center card is up; its CONNECT will sign in one-click')
        return True

    def disarm(self):
        """Stop carrying the Game Center one-click on CONNECT.

        Called when the player leaves the card -- its native Switch Account
        brings the e-mail form back, which accounts/use_gc sees -- so the
        e-mail form's own CONNECT is the client's credentials login again.
        """
        self._armed = False

    def patch_mode(self, view):
        """Take the login mode's doLogin and changeAccount, for the shown card.

        The card drawn by `show` sits over whatever mode holds the login, and
        its CONNECT and Switch Account have to be made to one-click and to go
        back. So doLogin signs in through the Game Center while armed, and
        changeAccount redraws the e-mail form when the card is not the native
        one; otherwise both are the client's own call, the native startup card
        included (its `__wgcStoredUserSelected` is how changeAccount tells them
        apart).

        Patched on whatever mode is there, NOT only `WgcMode`: a client that
        restarts with the Game Center not yet back -- as it does after a crash
        -- comes up on `CredentialsMode` with the Game Center still reachable
        (`wgc.available`), so the card can still be raised, and its Switch
        Account would be dead if only WgcMode were patched. Measured live
        2026-12-07: a post-crash start logged no patch and the card's Switch
        Account did nothing. Done once, idempotently, as `follow_view` asks it
        on every view it is handed.
        """
        if self._mode_patched:
            return True
        found = getattr(view, '_loginMode', None) if view is not None else None
        name = type(found).__name__ if found is not None else 'none'
        if name not in ('WgcMode', 'CredentialsMode'):
            # An unknown mode: leave it be, and let a later view (a reload that
            # brings the Game Center mode in) be patched instead.
            return False
        self._session.patch(type(found), 'doLogin', self._wrap_do_login)
        self._session.patch(type(found), 'changeAccount', self._wrap_change_account)
        self._mode_patched = True
        _logger.info('the login mode %s is patched (doLogin, changeAccount)', name)
        return True

    def _wrap_change_account(self, original):
        """A working Switch Account on the card, whatever mode holds the login.

        The native Switch Account only works from the Game Center card at
        startup, where the mode still holds the login (`__wgcStoredUserSelected`
        True): it stops the mode and draws the e-mail form. The card this mod
        draws (show) sits over the ALREADY-stopped Game Center mode, or over a
        plain credentials mode after a crash -- and in both the native
        changeAccount does nothing (a stopped WgcMode delegates to the
        credentials fallback, whose changeAccount is a no-op), so the card's
        Switch Account is dead.

        So this keys on the mode's own flag, NOT on `armed`: anything but the
        native startup card goes back to the e-mail form, which is what the
        native stop would have drawn. A credentials mode has no such flag, so
        the getattr default (False) sends it the same way -- right, because its
        changeAccount is only ever reached from a card this mod put up. Keying
        on `armed` was not enough: a reload (every file save is one) resets it
        while the card stays on screen, leaving a Switch Account that did
        nothing.
        """
        card = self

        def changeAccount(mode):
            stored = getattr(mode, '_WgcMode__wgcStoredUserSelected', False)
            if stored:
                # The native startup card: let the client stop the mode.
                return original(mode)
            # A card this mod raised, over a stopped or credentials mode: the
            # native path is a no-op, so redraw the e-mail form and drop the
            # carried one-click.
            card._armed = False
            view = getattr(mode, '_view', None)
            if view is not None:
                try:
                    view.update()
                except Exception:
                    _logger.exception('could not return to the e-mail form')

        return changeAccount

    def _wrap_do_login(self, original):
        """`WgcMode.doLogin`, a one-click while the card is armed."""
        card = self

        def doLogin(mode, userName, password, serverName, isSocialToken2Login):
            if card._armed:
                card._one_click_login()
                return
            return original(mode, userName, password, serverName,
                            isSocialToken2Login)

        return doLogin

    def _one_click_login(self):
        """Sign in as the account the Game Center holds, as the native card does.

        The client's own credentials path puts the login spinner up before it
        reaches the connection; this takes that path's place, so it shows the
        spinner too and takes it back down if the Game Center never becomes
        ready -- otherwise a failed one-click would leave it turning. A win
        draws the garage and a rejection draws the client's own error, both
        through handlers `LoginView` already has.
        """
        connection = connection_manager()
        if connection is None:
            return
        host = current_host()
        try:
            from gui.Scaleform.Waiting import Waiting
        except ImportError:
            Waiting = None
        if Waiting is not None:
            try:
                if not Waiting.isOpened('login'):
                    Waiting.show('login')
            except Exception:
                _logger.exception('could not show the login spinner')

        def done(ok):
            if ok or Waiting is None:
                return
            try:
                Waiting.hide('login')
            except Exception:
                _logger.exception('could not hide the login spinner')

        wgc.one_click_login(self._session, connection, host, done)
