# -*- coding: utf-8 -*-
"""Checks for the win rate and battle count badges drawn beside a rating.

Split by subject so no one file runs long:
  - `labels`   -- the label a badge carries, the masks it is drawn from, and
    the width a tag's own text does not add.
  - `badges`   -- the Scaleform markup badges for a career and for a tank.
  - `figures`  -- the same figures wrapped for a page, and the columns a row
    holds open when it has no figure for one.
  - `alt`      -- the extended-info (Alt) key that puts a row on its tank.
  - `averages` -- the line a side's average draws under the same columns.
  - `settings` -- the stored win-rate and battle-count settings, and the
    window a figure is read over.
The shared fakes the badge and figure checks drive live in `_helpers`.
"""
from __future__ import absolute_import

from checks.extras._helpers import _Record, _VehicleScales, _badges
from checks.extras.alt import (check_a_tank_is_asked_for_before_alt,
                               check_alt_swaps_to_the_tank)
from checks.extras.averages import (check_a_side_average_keeps_its_columns,
                                    check_the_columns_hold_the_average_too)
from checks.extras.badges import (check_extras_badges, check_extras_fallbacks,
                                  check_plain_rating, check_vehicle_badges)
from checks.extras.figures import (check_columns_hold_their_place,
                                   check_page_figures)
from checks.extras.labels import (check_badge_glyphs, check_battle_count,
                                  check_marker_width_ignores_tags,
                                  check_winrate_label)
from checks.extras.settings import check_entry_stat, check_extras_setting

__all__ = [
    'check_battle_count',
    'check_winrate_label',
    'check_marker_width_ignores_tags',
    'check_badge_glyphs',
    'check_extras_badges',
    'check_vehicle_badges',
    'check_plain_rating',
    'check_extras_fallbacks',
    'check_page_figures',
    'check_columns_hold_their_place',
    'check_alt_swaps_to_the_tank',
    'check_a_tank_is_asked_for_before_alt',
    'check_a_side_average_keeps_its_columns',
    'check_the_columns_hold_the_average_too',
    'check_extras_setting',
    'check_entry_stat',
    '_VehicleScales',
    '_badges',
    '_Record',
]
