# -*- coding: utf-8 -*-
"""Checks for the replay archive: what is copied, what is offered, and when.

The property worth protecting here is an ORDER, not a timing. A copy is made as
soon as the client's file exists, because the default setting writes every
battle to `replay_last_battle.wotreplay` and overwrites the one before it, but
the copy is not OFFERED until the battle's own results have reached the server:
a replay whose battle has no row yet is refused, and that refusal used to be
read as a verdict and delete the player's only copy. Three battles went that
way in one evening, on a race the replay won by two to seventeen seconds and
lost exactly once, by 137 milliseconds.

Split by subject so no one file runs long:
  - `deciding` -- whether a copy is sent at all, which answers end its
    life, when it is offered, and when it is let go of.
  - `accounts` -- a replay is owned by the account that played it, so a
    cleanup or a refusal touches only that account's copies.
  - `sending`  -- the transfer stops the moment the box is unticked, the
    account switched, or a battle joined.
  - `files`    -- reading a `.wotreplay` off disk.
The fakes the checks share -- the session, the settings box, the account
link, and the two builders -- live in `_helpers`.
"""
from __future__ import absolute_import

from checks.replays.accounts import (
    check_a_box_off_drops_only_the_account_that_set_it,
    check_a_box_off_is_caught_after_an_account_switch,
    check_a_closed_archive_drops_only_that_account,
    check_replays_go_to_the_account_that_played_them)
from checks.replays.deciding import (
    check_replay_answers,
    check_replay_confirmation,
    check_replay_deadlines,
    check_replay_disowning,
    check_replay_retries,
    check_replay_wrong_copy,
    check_replays_follow_the_battles)
from checks.replays.files import check_replay_large_results
from checks.replays.sending import (
    check_a_paused_account_does_not_send_on_the_drain,
    check_a_switch_stops_the_transfer,
    check_nothing_is_sent_during_a_battle,
    check_replay_stops_mid_upload)

__all__ = [
    'check_replays_follow_the_battles',
    'check_replay_answers',
    'check_replay_wrong_copy',
    'check_replay_confirmation',
    'check_replay_deadlines',
    'check_replay_retries',
    'check_replay_disowning',
    'check_replays_go_to_the_account_that_played_them',
    'check_a_box_off_drops_only_the_account_that_set_it',
    'check_a_closed_archive_drops_only_that_account',
    'check_a_box_off_is_caught_after_an_account_switch',
    'check_a_paused_account_does_not_send_on_the_drain',
    'check_a_switch_stops_the_transfer',
    'check_nothing_is_sent_during_a_battle',
    'check_replay_stops_mid_upload',
    'check_replay_large_results',
]
