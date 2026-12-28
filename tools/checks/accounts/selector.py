# -*- coding: utf-8 -*-
"""Every name the Python half pushes is a name the view actually has."""
from __future__ import absolute_import

import os
import re

from checks.common import REPO, check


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
