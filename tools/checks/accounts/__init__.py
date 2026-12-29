# -*- coding: utf-8 -*-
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

Split by subject so no one file runs long:
  - `settings`    -- the 'remember me' box, owned by the mod.
  - `store`       -- the account store's round trip, and the no-crypt client.
  - `login`       -- the capture at the garage, the token2 login, the default.
  - `screen`      -- the login screen found by asking, and the secrecy of rows.
  - `selector`    -- the Python/AS3 contract of the dropdown.
  - `game_center` -- the one-click login and the two Game Center buttons.
  - `sign_in`     -- no sign-in token ever reaches game.log.
  - `credential`  -- no Wargaming credential in any address of ours.
  - `repeat`      -- a repeat Continue mid-sign-in is ignored.
  - `retry`       -- a timed-out sign-in's deadline does not cancel the retry.
  - `switch`      -- a switch mid-sign-in saves nothing under the wrong account.
  - `window`      -- the in-game link window fits, has a way out, and a door.
  - `insist`      -- the window opens itself, and stays off an unsupported realm.
Shared fakes and constants live in `_helpers`.
"""
from __future__ import absolute_import

from checks.accounts.credential import (
    check_no_wargaming_credential_in_our_addresses)
from checks.accounts.game_center import (check_account_game_center,
                                         check_account_wgc)
from checks.accounts.insist import (
    check_link_opens_itself,
    check_the_link_is_off_on_an_unsupported_realm)
from checks.accounts.login import (check_account_capture,
                                   check_account_default,
                                   check_account_login)
from checks.accounts.repeat import (
    check_a_repeat_continue_while_signing_in_is_ignored)
from checks.accounts.retry import (
    check_a_stale_sign_in_timer_does_not_cancel_a_retry)
from checks.accounts.screen import (check_account_screen,
                                    check_account_secrecy)
from checks.accounts.selector import check_account_selector
from checks.accounts.settings import check_account_settings
from checks.accounts.sign_in import check_no_sign_in_token_is_ever_opened
from checks.accounts.store import (check_account_store,
                                   check_accounts_without_crypt)
from checks.accounts.switch import (
    check_a_switch_before_the_link_saves_writes_nothing,
    check_a_switch_during_the_token_fetch_opens_no_sign_in)
from checks.accounts.window import (check_link_window_door,
                                    check_link_window_fits,
                                    check_link_window_way_out)

__all__ = [
    'check_account_settings',
    'check_account_store',
    'check_accounts_without_crypt',
    'check_account_capture',
    'check_account_login',
    'check_account_default',
    'check_account_screen',
    'check_account_secrecy',
    'check_account_selector',
    'check_account_wgc',
    'check_account_game_center',
    'check_no_sign_in_token_is_ever_opened',
    'check_no_wargaming_credential_in_our_addresses',
    'check_a_repeat_continue_while_signing_in_is_ignored',
    'check_a_stale_sign_in_timer_does_not_cancel_a_retry',
    'check_a_switch_during_the_token_fetch_opens_no_sign_in',
    'check_a_switch_before_the_link_saves_writes_nothing',
    'check_link_window_fits',
    'check_link_window_way_out',
    'check_link_window_door',
    'check_link_opens_itself',
    'check_the_link_is_off_on_an_unsupported_realm',
]
