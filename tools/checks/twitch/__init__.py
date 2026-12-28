# -*- coding: utf-8 -*-
"""Checks for the Twitch chat: reading IRC lines, what the battle chat shows,
and its settings.

Split by subject so no one file runs long:
  - `chat`      -- reading the IRC lines, the live chat and its queue, the
    battle replay and the loading-screen hold, badges, echoes, the player's
    own line and the linked channel.
  - `placement` -- where the chat shows in battle, how big it is drawn, and
    the window the garage panel becomes on the battle-queue screen.
  - `panel`     -- the garage panel's state, dragged place and size, the
    channel label, and the decor it borrows from the hangar card.
  - `sending`   -- posting to Twitch, the receiver, the region, the
    per-account game link, the account a battle is played under, and the
    error reporter.
"""
from __future__ import absolute_import

from checks.twitch.chat import (check_echo_guard, check_linked_channel,
                                 check_own_message, check_twitch,
                                 check_twitch_badges)
from checks.twitch.panel import (check_borrowed_decor, check_channel_label,
                                 check_panel_position, check_panel_size,
                                 check_twitch_panel)
from checks.twitch.placement import check_twitch_window
from checks.twitch.sending import (check_account_in_battle,
                                   check_error_reporting,
                                   check_links_per_account, check_regions,
                                   check_twitch_receiver, check_twitch_send,
                                   check_unlinked_client_has_no_credential)

__all__ = [
    'check_twitch',
    'check_twitch_badges',
    'check_linked_channel',
    'check_echo_guard',
    'check_own_message',
    'check_twitch_window',
    'check_twitch_panel',
    'check_panel_position',
    'check_panel_size',
    'check_channel_label',
    'check_borrowed_decor',
    'check_twitch_send',
    'check_regions',
    'check_twitch_receiver',
    'check_links_per_account',
    'check_unlinked_client_has_no_credential',
    'check_account_in_battle',
    'check_error_reporting',
]
