# -*- coding: utf-8 -*-
"""Checks for the battle options: whose ratings each mode shows, and reload
announcements.

Split by subject so no one file runs long:
  - `modes`    -- whose ratings a battle of each kind shows.
  - `alt`      -- the battle ratings that wait for the extended-info (Alt) key.
  - `minimap`  -- the minimap labels' two settings.
  - `reload`   -- the announcer's settings, owned by the mod, and its deciding.
  - `overheat` -- the gun overheating, which reaches no reload report at all.
  - `results`  -- who the post-battle results decorate, and with what.
"""
from __future__ import absolute_import

from checks.battle_options.alt import check_alt_only
from checks.battle_options.minimap import check_minimap_settings
from checks.battle_options.modes import check_battle_modes
from checks.battle_options.overheat import check_overheated_gun
from checks.battle_options.reload import (check_reload_announcer,
                                          check_reload_settings)
from checks.battle_options.results import check_battle_results

__all__ = [
    'check_battle_modes',
    'check_alt_only',
    'check_minimap_settings',
    'check_reload_settings',
    'check_reload_announcer',
    'check_overheated_gun',
    'check_battle_results',
]
