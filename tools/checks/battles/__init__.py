# -*- coding: utf-8 -*-
"""Checks for the battles the mod sends: what is extracted, what is never sent
twice, and what the client is allowed to forget.

Split by subject so no one file runs long:
  - `extract`  -- what one battle's results turn into, over one life and many.
  - `squads`   -- platoons numbered by the client's own finder.
  - `store`    -- the queue on disk, which battles are still worth asking
    about, and what the server's answer lets the client forget.
  - `reporter` -- the patch on the client's own results, the announcement, and
    the blame a refused body earns.
  - `routing`  -- a battle goes to the account that played it, never another's.
  - `setting`  -- the box that stops the upload, per account.
  - `security` -- no upload ever carries a Wargaming credential.
The sample results and arena, and the fake client the reporter and routing
checks drive, live in `_helpers`.
"""
from __future__ import absolute_import

from checks.battles.extract import (check_battle_lives, check_battle_tanks,
                                     check_battles)
from checks.battles.reporter import (check_announced_battles,
                                      check_battle_blame, check_battle_reporter)
from checks.battles.routing import (
    check_battles_go_to_the_account_that_played_them)
from checks.battles.security import check_no_upload_carries_a_wargaming_token
from checks.battles.setting import check_battle_setting
from checks.battles.squads import check_battle_squads
from checks.battles.store import (check_battle_answer, check_battle_claims,
                                  check_battle_queue)

__all__ = [
    'check_battles',
    'check_battle_lives',
    'check_battle_tanks',
    'check_battle_squads',
    'check_battle_claims',
    'check_battle_answer',
    'check_battle_queue',
    'check_announced_battles',
    'check_battle_reporter',
    'check_battle_blame',
    'check_battles_go_to_the_account_that_played_them',
    'check_battle_setting',
    'check_no_upload_carries_a_wargaming_token',
]
