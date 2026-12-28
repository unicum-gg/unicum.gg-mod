# -*- coding: utf-8 -*-
"""Checks for each surface the mod draws on.

Split by surface so no one file runs long:
  - `lobby`    -- the contacts list and the skirmish room, each redrawn once
    its languages arrive, and the room carrying no extras.
  - `battle`   -- the battle panels, the team order, and the icon markers.
  - `profile`  -- the profile title, flagged only when its SWF can render it.
  - `badges`   -- a rating drawn into the one image of its badge.
  - `skirmish` -- the room sort saved and restored, and the detachment
    settings carried on the data channel.
"""
from __future__ import absolute_import

from checks.surfaces.badges import check_badges
from checks.surfaces.battle import (check_battle_panels, check_icon_markers,
                                     check_team_order)
from checks.surfaces.lobby import check_contacts_redraw, check_skirmish_room
from checks.surfaces.profile import check_profile_title
from checks.surfaces.skirmish import check_room_sort, check_skirmish_settings

__all__ = [
    'check_badges',
    'check_battle_panels',
    'check_icon_markers',
    'check_team_order',
    'check_contacts_redraw',
    'check_profile_title',
    'check_room_sort',
    'check_skirmish_room',
    'check_skirmish_settings',
]
