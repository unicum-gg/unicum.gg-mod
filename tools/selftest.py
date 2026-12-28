"""Exercise the reload harness outside the game.

The client is a slow place to find out that a hook did not come back off.
This stands in fake BigWorld and client GUI modules, drives the bootstrap
through a full edit-and-reload cycle, and checks the one property the whole
design rests on: after stop(), the game's own function is back, by identity.

    python2.7 tools/selftest.py

Python 2.7, same as the client.
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mods

from checks.absences import (check_a_marker_says_a_word_without_losing_the_flags,
                             check_a_surface_cannot_quietly_stop_saying_them,
                             check_one_place_decides_what_a_row_says,
                             check_the_absent_words_answer_every_state,
                             check_the_tab_publishes_every_row)
from checks.redact import (check_logsafe_scrubs_every_credential,
                           check_the_filter_rewrites_a_record,
                           check_the_filter_is_wired_and_removed)
from checks.accounts import (check_account_capture, check_account_default,
                            check_account_game_center,
                            check_account_login,
                            check_account_selector, check_account_screen,
                            check_account_secrecy, check_account_settings, check_account_store,
                            check_account_wgc, check_accounts_without_crypt,
                            check_no_sign_in_token_is_ever_opened, check_link_opens_itself,
                            check_a_repeat_continue_while_signing_in_is_ignored,
                            check_no_wargaming_credential_in_our_addresses,
                            check_link_window_door,
                            check_link_window_fits,
                            check_link_window_way_out,
                            check_the_link_is_off_on_an_unsupported_realm)
from checks.agent import check_user_agent
from checks.api import (check_browser_scope, check_entries, check_lookup, check_request_pacing,
                        check_scales)
from checks.battle_options import (check_alt_only, check_battle_modes, check_battle_results,
                                   check_minimap_settings,
                                   check_overheated_gun, check_reload_announcer,
                                   check_reload_settings)
from checks.battles import check_no_upload_carries_a_wargaming_token
from checks.boundaries import (check_a_stale_archive_is_named_not_dropped_in_silence,
                               check_core_alone, check_one_product, check_package_assets,
                               check_product_entry, check_products,
                               check_shipped_mods_have_a_russian_listing)
from checks.client import install_fake_client
from checks.common import FLAG_CODES, REPO, check, render_stub
from checks.engine import FakeBigWorld
from checks.fakes import (
    FakeContact,
    FakeContactConverter,
    FakeContactsDataProvider,
    FakeProfileWindow,
    FakeSortieCandidatesLegionariesDP,
    FakeStrongholdBattleRoom,
    FakeVInfo,
    ORIGINAL_ADD_VEHICLE_INFO,
    ORIGINAL_BUILD_LIST,
    SENTINEL_REGION)
from checks.surfaces import (
    check_badges,
    check_battle_panels,
    check_icon_markers,
    check_team_order,
    check_contacts_redraw,
    check_profile_title,
    check_room_sort,
    check_skirmish_room,
    check_skirmish_settings)
from checks.imports import check_imports
from checks.linking import (check_a_finished_link_leaves_no_browser_behind,
                            check_a_link_out_cannot_be_opened_twice_over)
from checks.probes import check_probes
from checks.sizes import check_file_sizes
from checks.discord import (check_discord_clock_stays_put_when_fields_are_hidden,
                            check_discord_login_screen_says_signing_in,
                            check_discord_master_switch_also_silences_the_card,
                            check_discord_pipe_closes_once_and_refuses_use_after)
from checks.settings import (check_a_rejected_upload_entry_stays_rejected,
                             check_announcing_starts_on_only_when_the_mod_is_alone,
                             check_api_page_follows_products, check_live_settings,
                             check_res_mods_version, check_section_registration_keeps_saved_values,
                             check_settings,
                             check_settings_preview, check_settings_registration,
                             check_settings_window)
from checks.loadouts import (check_withdrawal_survives_a_switch_mid_delay,
                             check_withdrawal_is_cancelled_by_ticking_back,
                             check_a_stripped_vehicle_keeps_the_build_it_was_played_with,
                             check_a_vehicle_going_to_battle_stripped,
                             check_crew_away, check_crew_from_last_battle, check_demounting,
                             check_garage_statement,
                             check_loadout_setting, check_loadout_store, check_loadouts,
                             check_loadouts_stop_mid_sweep,
                             check_legacy_withdrawal_is_never_guessed_at,
                             check_withdrawal, check_withdrawal_is_per_account)
from checks.battles import (check_battles_go_to_the_account_that_played_them,
                            check_announced_battles, check_battle_answer, check_battle_blame, check_battle_claims, check_battle_lives, check_battle_tanks,
                            check_battle_queue, check_battle_reporter, check_battle_squads,
                            check_battle_setting, check_battles)
from checks.releasing import (check_a_client_release_goes_out_on_its_own,
                             check_a_version_cannot_reach_the_hub_without_notes,
                             check_every_page_gets_its_own_download,
                             check_the_page_changelog_is_written_and_read_back,
                             check_the_publisher_and_the_release_agree_on_where_zips_live,
                             check_the_release_attaches_the_page_zips)
from checks.replays import (check_a_box_off_drops_only_the_account_that_set_it,
                           check_a_box_off_is_caught_after_an_account_switch,
                           check_a_closed_archive_drops_only_that_account,
                           check_a_paused_account_does_not_send_on_the_drain,
                           check_a_switch_stops_the_transfer,
                           check_nothing_is_sent_during_a_battle,
                           check_replays_go_to_the_account_that_played_them,
                           check_replay_answers, check_replay_confirmation,
                           check_replay_deadlines, check_replay_disowning,
                           check_replay_large_results, check_replay_retries,
                           check_replay_stops_mid_upload,
                           check_replay_wrong_copy, check_replays_follow_the_battles)
from checks.extras import (check_a_side_average_keeps_its_columns,
                           check_a_tank_is_asked_for_before_alt,
                           check_the_columns_hold_the_average_too,
                           check_alt_swaps_to_the_tank, check_badge_glyphs,
                           check_battle_count, check_columns_hold_their_place,
                           check_entry_stat, check_extras_badges,
                           check_extras_fallbacks, check_extras_setting,
                           check_marker_width_ignores_tags, check_page_figures,
                           check_plain_rating,
                           check_vehicle_badges, check_winrate_label)
from checks.perf import check_perf_meter, check_perf_naming, check_perf_setting
from checks.tank_menu import (check_account_card_is_the_core_s,
                              check_account_card_link, check_menu_click_reaches_the_link,
                              check_state_reaches_a_later_model, check_tank_menu)
from checks.context_menu import check_a_stale_menu_hook_still_reaches_the_game
from checks.twitch import check_account_in_battle, check_borrowed_decor, check_error_reporting, check_links_per_account, check_unlinked_client_has_no_credential, check_channel_label, check_echo_guard, check_panel_position, check_own_message, check_panel_size, check_twitch_window, check_twitch_panel, check_regions, check_twitch, check_linked_channel, check_twitch_badges, check_twitch_receiver, check_twitch_send


def main():
    import imp
    import logging
    logging.basicConfig(level=logging.INFO,
                        format='       %(name)s: %(message)s')

    workdir = tempfile.mkdtemp(prefix='unicum-selftest-')
    original_cwd = os.getcwd()
    try:
        # A copy, so a test run never writes .pyc into the checkout. Without
        # what is never shipped, read from the manifest the release build
        # reads: a developer who turned a mod off in their own
        # `local_settings.py` otherwise tested a package no player has, and
        # the first assertion of this file failed on a hook the suite had
        # itself asked not to install.
        src_root = os.path.join(workdir, 'src')
        # Both spellings of each one. Python 2 imports a lone .pyc, and
        # `imp.load_source` leaves one beside the source, so excluding the
        # module by name alone let a developer's probe install itself into
        # every run of the suite -- where its own cost then landed in the
        # table the measuring check reads.
        names = [path.split('/')[-1] for path in mods.UNSHIPPED]
        unshipped = names + [name + 'c' for name in names if name.endswith('.py')]
        shutil.copytree(os.path.join(REPO, 'src'), src_root,
                        ignore=shutil.ignore_patterns(*unshipped))

        # The mod resolves its caches against the client's working directory.
        # Running from a scratch one keeps a test run from reading or writing
        # anything under the checkout.
        os.chdir(workdir)

        # Flags the mod can resolve, laid out as the client sees them. Only
        # their names matter: the cache offers what was on disk at startup.
        flags_dir = os.path.join(workdir, 'res_mods', '2.4.0.0', 'gui', 'maps',
                                 'icons', 'unicum', 'flags')
        os.makedirs(flags_dir)
        for code in FLAG_CODES:
            open(os.path.join(flags_dir, code + '.png'), 'wb').close()

        bigworld = FakeBigWorld()
        target = install_fake_client(bigworld)
        stub = imp.load_source('mod_unicum_dev', render_stub(workdir, src_root))

        def hooked():
            return target.__dict__['addVehicleInfo'] is not ORIGINAL_ADD_VEHICLE_INFO

        def delegates():
            # Account id 0 is a player the server will not name, and the mod
            # now puts its own badge on that row, so what this proves is that
            # the original ran and its value survived underneath -- not that
            # nothing was added.
            component = target()
            component.addVehicleInfo(FakeVInfo(0), None)
            return component.get()['region'].startswith(SENTINEL_REGION)

        stub.init()
        check('load installed the hook', hooked())
        check('hook delegates to the original', delegates())
        check('watcher armed', bool(bigworld.pending))

        check_one_product(bigworld)

        check_contacts_redraw(bigworld)
        check_skirmish_room(bigworld)
        check_profile_title()
        check_battle_panels()
        check_icon_markers()
        check_team_order()
        check_badges(workdir)
        check_room_sort(workdir)
        check_skirmish_settings(workdir)
        check_account_store(workdir)
        check_account_settings(workdir)
        check_accounts_without_crypt(workdir)
        check_logsafe_scrubs_every_credential()
        check_the_filter_rewrites_a_record()
        check_the_filter_is_wired_and_removed()
        check_account_capture(workdir, bigworld)
        check_account_login(workdir)
        check_account_default(workdir)
        check_account_screen(bigworld)
        check_account_secrecy(workdir)
        check_account_wgc(workdir)
        check_account_game_center(workdir)
        check_account_selector()
        check_no_sign_in_token_is_ever_opened()
        check_no_wargaming_credential_in_our_addresses(workdir)
        check_a_repeat_continue_while_signing_in_is_ignored(workdir)
        check_link_window_fits()
        check_link_window_way_out()
        check_link_window_door()
        check_a_finished_link_leaves_no_browser_behind()
        check_a_link_out_cannot_be_opened_twice_over(bigworld)
        check_link_opens_itself()
        check_the_link_is_off_on_an_unsupported_realm()
        check_one_place_decides_what_a_row_says()
        check_the_absent_words_answer_every_state()
        check_a_surface_cannot_quietly_stop_saying_them(workdir)
        check_the_tab_publishes_every_row(workdir)
        check_a_marker_says_a_word_without_losing_the_flags(workdir)
        check_settings(workdir)
        check_section_registration_keeps_saved_values(workdir)
        check_a_rejected_upload_entry_stays_rejected(workdir)
        check_settings_window()
        check_api_page_follows_products()
        check_settings_registration(workdir)
        check_settings_preview(workdir)
        check_battle_modes(workdir)
        check_reload_settings(workdir)
        check_reload_announcer()
        check_overheated_gun()
        check_alt_only()
        check_minimap_settings(workdir)
        check_discord_pipe_closes_once_and_refuses_use_after()
        check_discord_clock_stays_put_when_fields_are_hidden()
        check_discord_login_screen_says_signing_in()
        check_discord_master_switch_also_silences_the_card()
        check_battle_results()
        check_request_pacing()
        check_twitch()
        check_linked_channel()
        check_twitch_badges()
        check_twitch_send()
        check_regions()
        check_twitch_receiver()
        check_echo_guard()
        check_own_message()
        check_twitch_panel()
        check_borrowed_decor()
        check_twitch_window()
        check_error_reporting()
        check_panel_position()
        check_panel_size()
        check_channel_label()
        check_unlinked_client_has_no_credential(workdir)
        check_links_per_account(workdir)
        check_account_in_battle()
        check_res_mods_version()
        check_live_settings(bigworld)
        check_tank_menu()
        check_menu_click_reaches_the_link()
        check_a_stale_menu_hook_still_reaches_the_game()
        check_account_card_link()
        check_account_card_is_the_core_s()
        check_state_reaches_a_later_model()
        check_loadouts()
        check_demounting()
        check_a_stripped_vehicle_keeps_the_build_it_was_played_with()
        check_a_vehicle_going_to_battle_stripped()
        check_crew_away()
        check_crew_from_last_battle()
        check_loadout_store()
        check_garage_statement()
        check_loadout_setting()
        check_battles()
        check_battle_lives()
        check_battle_squads()
        check_battle_tanks()
        check_battle_answer()
        check_battle_queue()
        check_battle_reporter()
        check_battle_setting()
        check_battles_go_to_the_account_that_played_them()
        check_battle_claims()
        check_battle_blame()
        check_announced_battles()
        check_file_sizes()
        check_probes()
        check_imports()
        check_products()
        check_package_assets()
        check_product_entry()
        check_a_stale_archive_is_named_not_dropped_in_silence()
        check_shipped_mods_have_a_russian_listing()
        check_core_alone()
        check_replays_follow_the_battles()
        check_replay_stops_mid_upload()
        check_nothing_is_sent_during_a_battle()
        check_a_switch_stops_the_transfer()
        check_replays_go_to_the_account_that_played_them()
        check_a_box_off_drops_only_the_account_that_set_it()
        check_a_box_off_is_caught_after_an_account_switch()
        check_a_closed_archive_drops_only_that_account()
        check_a_paused_account_does_not_send_on_the_drain()
        check_replay_answers()
        check_replay_confirmation()
        check_replay_deadlines()
        check_replay_retries()
        check_replay_disowning()
        check_replay_large_results()
        check_replay_wrong_copy()
        check_perf_meter()
        check_perf_naming()
        check_perf_setting()
        check_no_upload_carries_a_wargaming_token()
        check_announcing_starts_on_only_when_the_mod_is_alone()
        check_a_version_cannot_reach_the_hub_without_notes()
        check_the_page_changelog_is_written_and_read_back()
        check_every_page_gets_its_own_download()
        check_the_publisher_and_the_release_agree_on_where_zips_live()
        check_the_release_attaches_the_page_zips()
        check_a_client_release_goes_out_on_its_own()
        check_battle_count()
        check_winrate_label()
        check_badge_glyphs()
        check_entry_stat()
        check_extras_badges()
        check_columns_hold_their_place()
        check_extras_fallbacks()
        check_extras_setting()
        check_vehicle_badges()
        check_plain_rating()
        check_page_figures()
        check_marker_width_ignores_tags()
        check_alt_swaps_to_the_tank()
        check_a_side_average_keeps_its_columns(workdir)
        check_the_columns_hold_the_average_too()
        check_a_tank_is_asked_for_before_alt()
        check_withdrawal()
        check_loadouts_stop_mid_sweep()
        check_withdrawal_is_per_account()
        check_withdrawal_survives_a_switch_mid_delay()
        check_withdrawal_is_cancelled_by_ticking_back()
        check_legacy_withdrawal_is_never_guessed_at()

        first_hook = target.__dict__['addVehicleInfo']
        generation_before = stub._generation

        # Touch a source file the way an editor would. This one because it
        # holds the hook the checks below look at; any source file triggers
        # the same reload.
        edited = os.path.join(src_root, 'unicum', 'statistics', 'battle', 'drawing.py')
        os.utime(edited, (os.path.getatime(edited), os.path.getmtime(edited) + 10))

        bigworld.run_pending()
        check('reload happened', stub._generation == generation_before + 1)
        check('hook was reinstalled, not stacked',
              target.__dict__['addVehicleInfo'] is not first_hook)
        check('still delegates to the game original', delegates())

        bigworld.run_pending()
        check('watcher still running after reload', bool(bigworld.pending))

        # A reload with a broken file must not take the watcher down.
        with open(edited) as handle:
            intact = handle.read()
        with open(edited, 'a') as handle:
            handle.write('\nthis is not python\n')
        bigworld.run_pending()
        check('broken source leaves the original restored', not hooked())
        bigworld.run_pending()
        check('watcher survived the failed load', bool(bigworld.pending))

        # And the fix lands without a restart, which is the whole point.
        with open(edited, 'w') as handle:
            handle.write(intact)
        bigworld.run_pending()
        check('saving a fix recovers in place', hooked())

        stub.fini()
        check('fini leaves the game function untouched', not hooked())
        # Not `pending`: a response the fake client is still about to deliver
        # is its own, and the session's alive gate already makes it a no-op.
        check('fini cancelled every callback', not bigworld.scheduled)

        # Undoing a patch has to put back what was *stored*, which is not
        # always what getattr returned.
        check('classmethod restored as a descriptor, not a bound method',
              isinstance(FakeContactConverter.__dict__['makeBaseUserProps'],
                         classmethod))
        check('classmethod still callable off the class',
              FakeContactConverter.makeBaseUserProps(
                  FakeContact(1))['region'] is None)
        check('inherited method left inherited, not shadowed',
              'as_setInitDataS' not in FakeProfileWindow.__dict__)
        check('plain method restored to the original function',
              FakeContactsDataProvider.__dict__['buildList'] is ORIGINAL_BUILD_LIST)
        check('skirmish room patches undone',
              'as_setMembersS' not in FakeStrongholdBattleRoom.__dict__
              and 'as_updateRallyS' not in FakeStrongholdBattleRoom.__dict__
              and '_makePlayerVO' not in FakeSortieCandidatesLegionariesDP.__dict__)

        check_browser_scope(src_root)
        check_entries(src_root)

        from unicum.core import config
        check_user_agent(bigworld)
        check_lookup(bigworld, src_root, config.API_BASE, 'resolve')
        check_scales(bigworld, src_root, config.API_BASE)

        print('\nall checks passed')
    finally:
        # Windows will not remove the directory a process is standing in.
        os.chdir(original_cwd)
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == '__main__':
    main()
