# -*- coding: utf-8 -*-
"""Checks for the loadouts the mod sends: what changes, and what is never sent twice.

Split by subject so no one file runs long:
  - `builds`      -- the rules that decide what a sweep sends: fingerprints,
    and the build a vehicle keeps when a device is taken off it.
  - `store`       -- the on-disk store keyed by account, and the odd shapes
    older builds and other mods wrote that it must survive.
  - `crew`        -- the crew a vehicle is read with when its own seats are
    empty, and the count that keeps an absent crew from emptying it.
  - `withdrawals` -- the request a player owes when they untick the box:
    per account, surviving a switch, and stopping the batches still in hand.
  - `garage`      -- the inventory read as a statement of what is owned.
  - `setting`     -- the per-account loadout box and the older install-wide key.
  - `battle`      -- the sender a vehicle entering a battle drives.
The sample accounts, the record builders and the fake session, link and
switch the uploader checks share live in `_helpers`.
"""
from __future__ import absolute_import

from checks.loadouts.battle import check_a_vehicle_going_to_battle_stripped
from checks.loadouts.builds import (
    check_a_stripped_vehicle_keeps_the_build_it_was_played_with,
    check_demounting, check_loadouts)
from checks.loadouts.crew import check_crew_away, check_crew_from_last_battle
from checks.loadouts.garage import check_garage_statement
from checks.loadouts.setting import check_loadout_setting
from checks.loadouts.store import check_loadout_store
from checks.loadouts.withdrawals import (
    check_legacy_withdrawal_is_never_guessed_at, check_loadouts_stop_mid_sweep,
    check_withdrawal, check_withdrawal_is_cancelled_by_ticking_back,
    check_withdrawal_is_per_account,
    check_withdrawal_survives_a_switch_mid_delay)

__all__ = [
    'check_loadouts',
    'check_loadout_store',
    'check_a_stripped_vehicle_keeps_the_build_it_was_played_with',
    'check_demounting',
    'check_crew_from_last_battle',
    'check_crew_away',
    'check_withdrawal_survives_a_switch_mid_delay',
    'check_withdrawal_is_cancelled_by_ticking_back',
    'check_withdrawal_is_per_account',
    'check_legacy_withdrawal_is_never_guessed_at',
    'check_loadouts_stop_mid_sweep',
    'check_withdrawal',
    'check_loadout_setting',
    'check_garage_statement',
    'check_a_vehicle_going_to_battle_stripped',
]
