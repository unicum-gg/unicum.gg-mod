# -*- coding: utf-8 -*-
"""The login screen is found by asking and nothing is taken from the client,
and no token reaches the log or the dropdown's rows."""
from __future__ import absolute_import

import logging
import os

from checks.accounts._helpers import (TOKEN, _Catcher, _Player, _connection,
                                      _login_manager, _settings)
from checks.common import check
from checks.fakes import FakeLoginView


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
