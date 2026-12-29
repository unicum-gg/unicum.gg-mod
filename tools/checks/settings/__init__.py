# -*- coding: utf-8 -*-
"""Checks for the settings: the file, the window's translation, and a live change.

Split by subject so no one file runs long:
  - `store`        -- settings.json created, validated and saved; a section
    registering over it; a rejected upload; the res_mods version; a live edit.
  - `preview`      -- the sample battle row the window draws.
  - `window`       -- the window's values and settings.json translating both ways.
  - `registration` -- registering the page with the API, the third-party page
    following the installed products, and the announcer's first-run default.
"""
from __future__ import absolute_import

from checks.settings.preview import check_settings_preview
from checks.settings.registration import (
    check_announcing_starts_on_only_when_the_mod_is_alone,
    check_api_page_follows_products,
    check_settings_registration)
from checks.settings.store import (
    check_a_rejected_upload_entry_stays_rejected,
    check_live_settings,
    check_res_mods_version,
    check_section_registration_keeps_saved_values,
    check_settings)
from checks.settings.supporter import (
    check_a_non_supporter_who_ticks_hide_loadouts_is_offered_the_unlock,
    check_the_settings_tab_forces_a_redraw_after_a_refusal)
from checks.settings.window import (
    check_settings_window,
    check_the_dev_unlink_button_is_stripped_from_a_release)

__all__ = [
    'check_settings',
    'check_section_registration_keeps_saved_values',
    'check_a_rejected_upload_entry_stays_rejected',
    'check_res_mods_version',
    'check_live_settings',
    'check_settings_preview',
    'check_settings_window',
    'check_the_dev_unlink_button_is_stripped_from_a_release',
    'check_a_non_supporter_who_ticks_hide_loadouts_is_offered_the_unlock',
    'check_the_settings_tab_forces_a_redraw_after_a_refusal',
    'check_settings_registration',
    'check_api_page_follows_products',
    'check_announcing_starts_on_only_when_the_mod_is_alone',
]
