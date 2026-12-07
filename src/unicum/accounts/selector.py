"""The account selector in the login form: the Python half of it.

The dropdown itself is AS3 (`as3/src/unicum/LoginAccounts.as`), because it is
the client's own `DropdownMenu`, with the client's own skins, added to the
client's own form. What stays here is what AS3 cannot do: read the store,
name the rows, and act on a pick.

It is the e-mail form's account chooser: the stored accounts, and "Other
account..." to type one the list has never seen. The way back to the Game
Center account is NOT here -- that is a button of its own (accounts/game_center
for the Game Center card, and the e-mail form's "use the Game Center account"
button), because a row that signed in on a pick, in a list that also covered
the Email box, is the design the player turned down.

WHY THE TWO HALVES DO NOT ARRIVE TOGETHER

Python reloads the moment a file is saved; a changed AS3 class reaches only a
client that restarts (`core/views.py`). So this asks the view whether it can
draw the row at all -- `takesAccounts()` -- and a view too old to answer
raises, which reads as no. Everything that might want tuning is pushed as a
property for the same reason.
"""
from __future__ import absolute_import

import logging

from unicum.accounts import capture, store, switching
from unicum.core import views

_logger = logging.getLogger('unicum.accounts.selector')

_TICK_SECONDS = 0.5

#: The row that gives the form back to the client, so the player can type an
#: account the list has never seen. Its dbid is the switcher's OTHER sentinel.
CLIENT = switching.OTHER

#: Fallbacks for the two words on screen, used when the client has no string
#: of its own under that name. English, like everything the mod shows.
_ACCOUNT = u'Account'
_OTHER = u'Other account...'
_NEEDS_PASSWORD = u'%s (password needed)'

#: "dx,dy,width" for the row, read by LoginAccounts.place. Empty means "under
#: the server dropdown, as wide as it is", which is what the form wants. It
#: lives here rather than in the movie so a correction costs a save and not a
#: client restart; see the module comment.
_PLACEMENT = u''


def _client_text(path, fallback):
    """One of the client's own strings, or ours when it has no such name."""
    try:
        from gui.impl import backport
        from gui.impl.gen import R
        found = path(R)
        return backport.text(found()) or fallback
    except Exception:
        return fallback


def _mask(login):
    """An e-mail shown as a hint beside the name, not in full: "a***@gmail.com".

    The account is the player's own and the screen is theirs, so this is for
    telling two of their accounts apart at a glance, not for secrecy; it is
    masked all the same, because a login screen is read over a shoulder and on
    a stream. ASCII only: the login form's font draws no "bullet" or "middle
    dot", so a mask of those came out as empty boxes.
    """
    login = login or u''
    at = login.find(u'@')
    if at <= 0:
        return login[:1] + u'***' if login else u''
    return login[0] + u'***' + login[at:]


def _hint(name, login):
    """The " - e***@host" that follows the name, or "" when there is none.

    A Game Center account carries no e-mail: WGC hands us only its nickname,
    which capture stored as the login, so there is nothing to mask and nothing
    to disambiguate -- the name already is the login. Only a real e-mail (an
    "@", and not merely the name over again) earns the hint; otherwise the row
    is the name alone, not the name beside a meaningless "x***".
    """
    login = login or u''
    if u'@' not in login or login == name:
        return u''
    return u' - %s' % _mask(login)


class AccountSelector(object):
    """Draws the stored accounts in the login form, and acts on a pick."""

    def __init__(self, session, settings, screen, switcher):
        self._session = session
        self._settings = settings
        self._screen = screen
        self._switcher = switcher
        self._pushed = None
        self._told = None
        self._asked = False
        self._takes = False
        self._found = False
        # The row the player picked, shown as chosen in the selector. None
        # until the first draw, when the newest stored account is chosen for
        # them (see `_default_pick`); their own pick wins from then on, and is
        # OTHER once they ask to type one in.
        self._picked_dbid = None

    def install(self):
        self._session.repeat(_TICK_SECONDS, self._tick)
        self._settings.on_change(self._redraw)
        self._switcher.follow_outcome(self._redraw)
        _logger.info('installed')
        return True

    def _redraw(self):
        """Next tick, push again whatever the state now is."""
        self._pushed = None

    def _wanted(self):
        return self._screen.up and self._settings['enabled']

    def _tick(self):
        try:
            view = views.lobby_view()
            if view is None:
                return
            if not self._takes_accounts(view):
                return
            if self._wanted() and not self._found:
                # The ADDED event the view listens on fires before the form's
                # own components are built, so one sweep can walk past a form
                # whose server dropdown is still null. This half is the one
                # that knows the screen is up, so it is the one that says
                # "look again".
                view.findAccountForm()
            self._default_pick()
            self._push(view)
            self._report(view)
            picked = view.takeAccountPick()
            if picked:
                self._on_pick(picked)
                self._pushed = None
            elif self._wanted():
                # The form is redrawn by the client for its own reasons, so
                # the choice is put back on every tick. See `Switcher.show`.
                self._switcher.show()
        except Exception:
            _logger.exception('the account selector failed on a tick')

    def _takes_accounts(self, view):
        """Whether the loaded view is new enough to draw the row."""
        if self._asked:
            return self._takes
        self._asked = True
        try:
            self._takes = bool(view.takesAccounts())
        except Exception:
            self._takes = False
        if not self._takes:
            _logger.info('the loaded lobby view cannot draw the account row; '
                         'it appears after the next client start')
        return self._takes

    def _rows(self):
        """(dbid, label) for the stored accounts, or none when off."""
        if not self._wanted():
            return []
        return self._manual_rows()

    def _manual_rows(self):
        """(dbid, label) for the stored accounts, then "Other account..." last.

        Stored accounts first, newest first; "Other account..." at the BOTTOM,
        the way the mockup draws it, so the common case -- a stored account --
        is at the top of the list and the typed-login escape hatch is where a
        list ends. Each label is the name with the e-mail masked beside it, to
        tell two accounts of the same nickname apart.

        An account with no e-mail is left out entirely: the Game Center account
        whose stored login is the nickname WGC hands back has nothing to show
        and nothing to tell it apart, and it already has its own card and the
        "use the Game Center account" button, so it is not a row here.

        No stored account means no selector at all: a dropdown holding only
        "Other account..." is a control with no choice in it, so the native
        e-mail form is left exactly as the client draws it.
        """
        rows = []
        if not self._settings['accounts'].get('remember'):
            return rows
        entries = sorted(store.for_realm(capture.realm()),
                         key=lambda e: e.get('seen') or 0, reverse=True)
        for entry in entries:
            if u'@' not in (entry['login'] or u''):
                continue
            name = entry['name'] or entry['login']
            label = u'%s%s' % (name, _hint(name, entry['login']))
            rows.append((entry['dbid'],
                         label if entry['token2'] else _NEEDS_PASSWORD % label))
        if not rows:
            return []
        rows.append((CLIENT, _client_text(
            lambda R: R.strings.menu.login.changeAccount, _OTHER)))
        return rows

    def _chosen_dbid(self, rows):
        """The row to show as chosen: the player's pick, if it is still a row.

        `_default_pick` seeds this with the newest account on the first draw,
        so the selector opens on that account rather than on no row; '' only
        while there is nothing to choose, or a past pick that is no longer a
        row.
        """
        picked = self._picked_dbid
        if picked is not None and picked in [dbid for dbid, _label in rows]:
            return picked
        return u''

    def _default_pick(self):
        """Open on the newest stored account, so CONNECT is one step away.

        Only before the player has touched the dropdown, and only once there
        is an account to open on: the most-recent account -- the first row,
        the way a browser opens on the last login -- is chosen for them, and
        `switcher.select` seeds the form for it, so a token account is a
        one-click sign-in and a token-less one has its e-mail already filled.
        Their own pick wins from the moment they make one; "Other account..."
        is a pick like any other.

        Marked as taken only when `select` took it, so a tick before the form
        is wired is tried again on the next one rather than lost.
        """
        if self._picked_dbid is not None:
            return
        first = next((dbid for dbid, _label in self._rows() if dbid != CLIENT),
                     None)
        if first is not None and self._switcher.select(first):
            _logger.info('opening on the most-recent account %s', first)
            self._picked_dbid = first

    def _push(self, view):
        rows = self._rows()
        lines = u'\n'.join(u'%s\t%s' % (dbid, label) for dbid, label in rows)
        chosen = self._chosen_dbid(rows)
        # The view itself is part of what was pushed, because a view that
        # reloads is a new and empty one: its SWF changing destroys the
        # window and loads another (core/views.py), and the rows went with
        # the old one. Pushing only on a change of rows then leaves the
        # dropdown empty for the rest of the session -- which is exactly how
        # this was found, the view reporting "0 accounts" with four stored.
        state = (view, lines, chosen)
        if state == self._pushed:
            return
        self._pushed = state
        view.accountLines = lines
        view.accountChosen = chosen
        # The dbid that opens the e-mail line, matched by value in the view so
        # the row may sit at the bottom rather than at a fixed position.
        view.accountOther = CLIENT
        view.accountsEnabled = bool(rows)
        view.accountLabel = _client_text(lambda R: R.strings.menu.login.account, _ACCOUNT)
        view.accountPlacement = _PLACEMENT

    def _report(self, view):
        """What the view made of it, said once per change rather than per tick."""
        try:
            said = view.takeAccountReport()
        except Exception:
            return
        self._found = said.startswith('form ')
        if said != self._told:
            self._told = said
            _logger.info('%s', said)

    def _on_pick(self, dbid):
        _logger.info('the player picked %s', dbid)
        self._picked_dbid = dbid
        self._switcher.select(dbid)
