# -*- coding: utf-8 -*-
"""Posting to Twitch and what stands behind it: the chat receiver, the region,
the per-account game link, the account a battle is played under, and the error
reporter the mod hands its logged exceptions to."""
from __future__ import absolute_import

from checks.common import check


def check_twitch_send():
    import hashlib
    from unicum.core.game_link import connect_url, new_secret, read_me, secret_hash
    from unicum.twitch.sending import command_text, failure_html, failure_of

    check('only a message starting with !t goes to Twitch, without the prefix',
          command_text('!t salut le chat ') == 'salut le chat' and command_text('!T gg') == 'gg'
          and command_text('gg wp') is None and command_text('!t   ') is None and command_text('!tank') is None)
    check('a message longer than Twitch takes is cut', len(command_text('!t ' + 'x' * 900)) == 500)

    class Response(object):
        def __init__(self, code, body):
            self.responseCode, self.body = code, body

    check('a posted message is no failure', failure_of(Response(200, '{"status": "sent"}')) is None)
    check('the reasons a message was not posted are told apart',
          failure_of(Response(401, '{"error": "not_linked"}')) == ('unlinked_client', None)
          and failure_of(Response(403, '{"status": "missing_scope"}')) == ('missing_scope', None)
          and failure_of(Response(200, '{"status": "dropped", "reason": "AutoMod"}')) == ('dropped', 'AutoMod')
          and failure_of(Response(502, 'not json')) == ('failed', None))
    check('a drop reason cannot inject markup', '&lt;b&gt;' in failure_html('dropped', '<b>'))

    secret = new_secret()
    check('the secret is 64 hex characters and only its SHA-256 travels',
          len(secret) == 64 and connect_url('https://unicum.gg/', 'eu', secret)
          == 'https://unicum.gg/api/connect/game/%s?region=eu' % hashlib.sha256(secret).hexdigest()
          and secret not in connect_url('https://unicum.gg', 'eu', secret) and len(secret_hash(secret)) == 64)
    # No Wargaming credential in an address of ours, in any part of it. This
    # one is a barrier rather than a description: the fragment it forbids was
    # shipped, was read by a moderator as the mod handing a token to its own
    # site, and is not to come back. `proof.connect_url` argues it.
    url = connect_url('https://unicum.gg', 'na', secret, '1001')
    check('the linking address carries no Wargaming credential and no fragment',
          url == 'https://unicum.gg/api/connect/game/%s?region=na&account=1001'
          % hashlib.sha256(secret).hexdigest()
          and '#' not in url and 'token' not in url)
    check('the account answer gives its name, Twitch access and channel, a refusal nothing',
          read_me(Response(200, '{"name": "Winnie", "twitch": "ready", "twitchLogin": "License__"}'))
          == ('Winnie', 'ready', 'license__')
          and read_me(Response(200, '{"name": "Winnie", "twitch": "not_linked", "twitchLogin": null}'))
          == ('Winnie', 'not_linked', None)
          and read_me(Response(401, '{"error": "not_linked"}')) is None)


def check_regions():
    from unicum.core.config import region_of
    check('the region follows the client realm, EU for any other',
          [region_of(r) for r in ('EU', 'NA', 'ASIA', 'CT', None)] == ['eu', 'na', 'asia', 'eu', 'eu'])


def check_twitch_receiver():
    from unicum.twitch.sending import RECEIVER_ID, RECEIVER_ORDER, is_twitch_receiver, receiver_vo

    vo = receiver_vo()
    check('the Twitch receiver sorts after the client receivers on both sides',
          vo['orderIndex'] == RECEIVER_ORDER > 3 and vo['clientId'] == RECEIVER_ID and vo['isEnabled'])
    receivers = [(1, None, True), (2, None, True), (RECEIVER_ID, None, True)]
    check('only the Twitch receiver index sends to Twitch',
          is_twitch_receiver(receivers, 2) and not is_twitch_receiver(receivers, 0)
          and not is_twitch_receiver(receivers, 5) and not is_twitch_receiver(None, 0))


def check_links_per_account(workdir):
    import json
    import os
    from unicum.core.game_link import GameLink, connect_url, read_store

    class Session(object):
        def repeat(self, interval, callback):
            pass

        def fetch(self, *args, **kwargs):
            pass

    secret_a, secret_b = 'a' * 64, 'b' * 64
    store = os.path.join(workdir, 'account-links.json')
    with open(store, 'w') as handle:
        json.dump({'secret': secret_a}, handle)
    logged_in = ['1001']
    link = GameLink(Session(), store=store, account_id=lambda: logged_in[0])
    link._follow_account()
    # It used to be handed to whoever signed in first, which is a guess about
    # whose it was, and a wrong guess signed that account's uploads and the
    # deletion of its loadouts with somebody else's link. The account links
    # itself instead, in one click, and then the link is theirs by
    # construction. Wargaming's review refused three releases over links and
    # requests acting for an account that did not own them.
    check('a link saved before links were per account is given to nobody',
          link.secret is None
          and read_store(json.load(open(store)))[0].get('1001') is None)
    # So the account links itself, which is the one click the garage offers,
    # and from here the two accounts are told apart by their own links.
    link._linked('1001', secret_a, 'First', 'ready')
    check('an account that links itself holds its own secret',
          link.secret == secret_a
          and read_store(json.load(open(store)))[0] == {'1001': secret_a})
    logged_in[0] = '2002'
    link._follow_account()
    check('another account logged in reads as not linked', link.secret is None)
    link._linked('2002', secret_b, 'Other', 'ready')
    link.hide_card()
    logged_in[0] = '1001'
    link._follow_account()
    check('switching back finds the first account link, and its card still shown',
          link.secret == secret_a and not link.card_hidden)
    logged_in[0] = '2002'
    link._follow_account()
    check('the card closed on one account stays closed for it', link.card_hidden and link.secret == secret_b)
    link.show_card()
    check('the settings window brings a closed card back', not link.card_hidden)
    logged_in[0] = '1001'
    link._follow_account()
    link.show_card()
    check('bringing back a card that is shown changes nothing', not link.card_hidden)
    logged_in[0] = '2002'
    link._follow_account()
    check('the site is told which account the game is logged in with',
          '&account=2002' in connect_url('https://unicum.gg', 'eu', secret_b, '2002'))


def check_unlinked_client_has_no_credential(workdir):
    """A client nobody signed in for signs nothing, and old proofs are not used.

    It used to sign with a secret the site minted in exchange for a Wargaming
    token, so that uploads worked for every player and not only the ones who
    linked. Wargaming's developer rules forbid that exchange outright -- "It
    is strictly prohibited to pass access token or any private user data to
    third parties" -- and a release was rejected over it on 2026-12-08.

    Two things are asserted here. An unlinked client has nothing to sign with,
    which is the whole behaviour change. And an account.json written by an
    older version, which still carries the `proofs` it was given, is read
    without them and saved without them: those secrets were bought with a
    token that should never have left the device, and keeping them would be
    keeping the proceeds.
    """
    import json
    import os

    from checks.common import REPO
    from unicum.core.game_link import GameLink

    class Session(object):
        def repeat(self, interval, callback):
            pass

        def callback(self, delay, func):
            pass

        def fetch(self, *args, **kwargs):
            pass

    minted = 'u1.eyJyIjoiZXUiLCJhIjoxMDAxfQ.c2lnbmF0dXJlLWhlcmU'
    link_secret = 'a' * 64

    store = os.path.join(workdir, 'unlinked.json')
    with open(store, 'w') as handle:
        json.dump({'links': {'1001': link_secret}, 'proofs': {'2002': minted}}, handle)
    logged_in = ['1001']
    link = GameLink(Session(), store=store, account_id=lambda: logged_in[0])
    link._follow_account()
    check('a linked account still signs its uploads with its link',
          link.secret == link_secret)
    logged_in[0] = '2002'
    link._follow_account()
    check('an account with no link has nothing to sign with',
          link.secret is None)
    check('and the mod can no longer ask the client for a token at all',
          not os.path.exists(os.path.join(REPO, 'src/unicum/core/game_link/minted.py')))
    link._save()
    kept = json.load(open(store))
    check('a proof an older version stored is dropped rather than carried on',
          'proofs' not in kept and kept['links'] == {'1001': link_secret})


def check_account_in_battle():
    """Which account the client is logged in with, in a battle it started in.

    databaseID lives on the lobby's player entity and the avatar carries
    none, so a client that reconnects straight into a battle, after a crash
    or a restart, has had no lobby to ask: the account read as unknown for
    the whole battle, which left no name, no card, and a Twitch chat it
    could read but not write in. The arena knows, the server having named
    the account on the player's own vehicle.
    """
    import sys
    import types
    from checks.fakes import FakeVInfo
    from unicum.core.game_link import proof

    class FakeArenaDP(object):
        def getVehicleInfo(self, vID=None):
            """The player's own vehicle, which is what no vID means (arena_dp.py)."""
            return FakeVInfo(4242)

    class FakeProvider(object):
        def getArenaDP(self):
            return FakeArenaDP()

    class FakeAccount(object):
        """The lobby's player entity, which carries the id itself."""
        databaseID = 1001

    bigworld, dependency = sys.modules['BigWorld'], sys.modules['helpers.dependency']
    held, instance = sys.modules.get('skeletons.gui.battle_session'), dependency.instance
    try:
        session = types.ModuleType('skeletons.gui.battle_session')
        session.IBattleSessionProvider = type('IBattleSessionProvider', (object,), {})
        sys.modules['skeletons.gui.battle_session'] = session
        sys.modules['skeletons.gui'].battle_session = session
        replay = types.ModuleType('BattleReplay')
        replay.g_replayCtrl = type('ReplayCtrl', (object,), {'isPlaying': False})()
        sys.modules['BattleReplay'] = replay
        provider = FakeProvider()
        # Still keyed by interface: asking for the wrong service has to fail
        # here as loudly as it does in the rest of the suite.
        dependency.instance = lambda interface: (provider
                                                 if interface is session.IBattleSessionProvider
                                                 else instance(interface))

        check('in a battle the arena says which account the player is',
              proof.current_account_id() == '4242')
        bigworld.player = lambda: FakeAccount()
        check('and a lobby still answers for itself', proof.current_account_id() == '1001')
        del bigworld.player
        replay.g_replayCtrl.isPlaying = True
        check('a replay is never read as an account, being whoever recorded it',
              proof.current_account_id() is None)
    finally:
        dependency.instance = instance
        sys.modules.pop('BattleReplay', None)
        if held is None:
            sys.modules.pop('skeletons.gui.battle_session', None)
            delattr(sys.modules['skeletons.gui'], 'battle_session')
        else:
            sys.modules['skeletons.gui.battle_session'] = held
        if 'player' in bigworld.__dict__:
            del bigworld.player


def check_error_reporting():
    """The mod hands its logged exceptions to an error reporter, when one is installed."""
    import logging
    import sys
    from unicum.core import reporting
    from unicum.core.runtime.session import Session

    class FakeReporter(object):
        def __init__(self):
            self.calls = []

        def report_exception(self, mod_name, mod_version, exc_info, context, source):
            self.calls.append((mod_name, mod_version, exc_info[0], context, source))

        def ours(self):
            # The session this check installs, told apart from the mod's own,
            # which the harness started earlier and reports under its version.
            return [call for call in self.calls if call[1] == VERSION]

    VERSION = '9.9.9'
    session = Session(generation=0)
    logger = logging.getLogger('unicum.checks.reporting')
    reporter = FakeReporter()
    sys.modules['gui.mods.mod_error_reporter'] = reporter
    entry = type(sys)('gui.mods.mod_unicum')
    sys.modules['gui.mods.mod_unicum'] = entry
    try:
        reporting.install(session, VERSION)
        logger.info('nothing to report')
        check('a message without an exception is not reported', not reporter.ours())
        try:
            raise ValueError('boom')
        except ValueError:
            logger.exception('something failed')
        check('the released entry point is what an error is reported under',
              len(reporter.ours()) == 1 and reporter.ours()[0][0] == 'gui.mods.mod_unicum'
              and reporter.ours()[0][2] is ValueError)
        check('the report carries which logger failed and what it said',
              reporter.ours()[0][3]['logger'] == 'unicum.checks.reporting'
              and reporter.ours()[0][3]['message'] == 'something failed')

        del sys.modules['gui.mods.mod_unicum']
        sys.modules['gui.mods.mod_unicum_dev'] = type(sys)('gui.mods.mod_unicum_dev')
        try:
            raise ValueError('again')
        except ValueError:
            logger.exception('failed again')
        check('the development bootstrap is reported under its own name',
              reporter.ours()[-1][0] == 'gui.mods.mod_unicum_dev')

        del sys.modules['gui.mods.mod_error_reporter']
        before = len(reporter.ours())
        try:
            raise ValueError('nobody listening')
        except ValueError:
            logger.exception('failed with no reporter installed')
        check('without a reporter installed, nothing is sent', len(reporter.ours()) == before)

        session.close()
        sys.modules['gui.mods.mod_error_reporter'] = reporter
        try:
            raise ValueError('after the session')
        except ValueError:
            logger.exception('failed after the session closed')
        check('a closed session reports nothing more', len(reporter.ours()) == before)
    finally:
        session.close()
        for name in ('gui.mods.mod_error_reporter', 'gui.mods.mod_unicum', 'gui.mods.mod_unicum_dev'):
            sys.modules.pop(name, None)
