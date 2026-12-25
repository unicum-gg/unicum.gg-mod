"""The accounts this PC signs in with, listed on the login screen.

One mod of unicum.gg (tools/mods.py), and the only one that asks the site
for nothing at all: no account, no lookup, no network. Installed by
`unicum.start(mod='accounts')`.

WHAT IT IS NOT: A GAME CENTER ACCOUNT PICKER

That cannot be built, and the reason is worth keeping here so nobody spends an
evening looking for it again. The Game Center hands the client exactly ONE
account -- the one that was active when it launched the game -- and there is no
call for any other. Both halves of that interface were read out of the
binaries of client 2.4.2.1:

  * the `WGC` Python module (lib `wot_wgc/wgc.cpp` in `win64/WorldOfTanks.exe`)
    publishes eighteen functions: prepare, prepareLogin, prepareToken,
    loginData, storeToken2, onToken2Expired, onServerResponse, processingState,
    getUserName, getUserId, getGame, getRealm, getPublication, isAccountComplete,
    isLaunchedFromWGC, requestCompleteAccount, notifyRestart, printLastError.
    `getUserName` and `getUserId` are singular, and nothing lists or chooses.

  * the IPC behind it (`win64/wgc_api.dll`, `Ipc::Commands::*`) carries
    CheckApiVersion, CheckLoginIsEnabled, CompleteAccount, GetAccountAttribute,
    GetAuthenticationOption, GetGameInstallationState, GetGameLanguage,
    GetHardwareId, GetLoginInfo, GetOverlayParams, GetWGCLanguage,
    HighlightRunningGame, LoadSpaToken2, NotifyGameRestart, OpenPremiumSpectate,
    OpenStorefront, PurchaseItem, QuerySpaToken1, ReportOverlayInitResult,
    SaveSpaToken2, SendStatEvent, SpaToken2Data, UpdateGame, VerifyGameImported,
    VerifyIntegrity, VerifyLegalDocsAccepted, VerifyLogin. `GetLoginInfo` is
    the launch account's, and there is no enumeration and no switch.

So the Game Center's own list is unreachable, and this mod keeps its own
instead, out of what the client already gives it: the relogin token the
LoginApp returns to every successful sign-in.

THE PIECES

  store.py      the accounts on disk, encrypted with the client's own DPAPI
  capture.py    writing one down, between the login answer and the garage
  switching.py  setting the form to a stored account, and a dead token's fallback
  wgc.py        the Game Center: who it signed in as, and its login mode
  screen.py     when the login form is up, and the view drawing it
  selector.py   the rows, pushed to the dropdown the lobby view draws

WHERE THE DROPDOWN ITSELF IS

In the core's `unicum.lobby.swf` (`as3/src/unicum/LoginAccounts.as`), because
it is the client's own DropdownMenu added to the client's own form, and that
form is a view of the `scaleform/lobby` app -- the one that movie is loaded
into. The same bargain the skirmish room's sort dropdown already makes: the
core owns the canvas, a mod drives it. A core too old to draw the row says so
through `takesAccounts()` and the mod simply draws nothing.

NOTHING IS KEPT UNTIL THE PLAYER ASKS. `accounts.remember` starts False, and
turning it off again erases the file rather than merely stopping new
entries.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.accounts')


def install(session, settings):
    """List the stored accounts on the login screen, and keep the list."""
    from unicum.accounts import (capture, game_center, screen, selector,
                                 switching, use_gc)
    held = capture.Capture(session, settings)
    held.install()
    switcher = switching.Switcher(session)
    switcher.install()
    form = screen.LoginScreen(session)
    form.on_change(switcher.follow_view)
    form.install()
    selector.AccountSelector(session, settings, form, switcher).install()
    game_center.GameCenterButton(session, settings, form).install()
    use_gc.UseGameCenterButton(session, settings, form, switcher).install()
    return form


def setup(session, shared):
    """List the stored accounts on the login screen, and keep the list.

    It asks the site for nothing, so it takes neither the lookup nor the
    link: the settings are the whole of what it needs from the core, plus
    the Gameface canvas, which it reaches through the core's own layouts.
    """
    from unicum.accounts.settings import SECTION
    shared.settings.add_section(SECTION)
    session.on_close(lambda: shared.settings.drop_section(SECTION.KEY))
    install(session, shared.settings)
