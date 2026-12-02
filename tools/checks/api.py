"""Checks for the page script protocol and the unicum.gg client."""

import os
import sys

from checks.common import SAMPLE_CLAN, SAMPLE_CLAN_TAG, SAMPLE_PLAYERS, check


def check_browser_scope(src_root):
    """Script goes into Stronghold pages and nowhere else."""
    if src_root not in sys.path:
        sys.path.insert(0, src_root)
    from unicum.statistics.browser import (answers_script, content_script, is_stronghold_page,
                                parse_need, parse_players, players_script)

    check('the page asking for tags is understood',
          parse_need('[unicum] need RASZ,TENTS') == ['RASZ', 'TENTS'])
    check('any other console output is ignored',
          parse_need('Uncaught TypeError: x is undefined') is None)
    check('a malformed tag from the page is dropped',
          parse_need('[unicum] need RASZ,<img onerror=x>') == ['RASZ'])

    # The preview panel's half. Its own prefix, because a nickname is wider
    # than a tag and the two must not be read by the same rule: a 24-character
    # name would be dropped as a tag, and a tag's reader would accept it.
    check('the page asking for players is understood',
          parse_players('[unicum] player _Winnie,ROK_ZIRKF') == ['_Winnie', 'ROK_ZIRKF'])
    check('a tag request is not read as a player request, nor the reverse',
          parse_players('[unicum] need RASZ') is None
          and parse_need('[unicum] player _Winnie') is None)
    check('a nickname the page mangled is dropped, the rest kept',
          parse_players('[unicum] player _Winnie,<img onerror=x>,a b') == ['_Winnie'])
    check('and one longer than Wargaming allows is dropped',
          parse_players('[unicum] player ' + 'a' * 25) == [])

    # javascript: URLs are percent-decoded, and '#' would start a fragment.
    import base64
    from unicum.statistics.browser import NEED_PREFIX
    script = content_script(7, '30d WN8', False)
    check('the content script survives being a URL',
          '%' not in script and '#' not in script)
    decoded = base64.b64decode(script.split("atob('", 1)[1].split("')", 1)[0])
    check('the content script carries its generation and settings',
          decoded.startswith('(function(GENERATION, RATING_TITLE, SHOW_RATING){')
          and decoded.endswith('})(7, "30d WN8", false);'))
    check('the page and python agree on how tags are asked for',
          ("'%s'" % NEED_PREFIX) in decoded)
    pushed = answers_script({
        'RASZ': {'flags': ['data:image/png;base64,iVBOR+/w=='],
                 'score': {'value': 1792.2, 'color': '#6D9521'}},
        'TENTS': {'flags': [], 'score': None}})
    check('the answers script survives being a URL, colours included',
          '%' not in pushed and '#' not in pushed)
    sent = players_script({'_Winnie': {'score': {'value': 3249.4, 'color': '#8500BC'}},
                           'Nobody': {'score': None}})
    check('the players script survives being a URL too',
          '%' not in sent and '#' not in sent and 'setPlayers' in sent)

    from unicum.statistics.browser import PLAYER_PREFIX, UNIT_PREFIX, parse_unit, units_script
    check('the page and python agree on how players are asked for',
          ("'%s'" % PLAYER_PREFIX) in decoded)

    # A detachment's line-up, which is the one thing the page does not hold
    # about a detachment it has not selected: the script fetches it from the
    # site's own endpoint and sends it here to be averaged.
    check('the page and python agree on how a line-up is sent',
          ("'%s'" % UNIT_PREFIX) in decoded)
    check('a line-up is read as its detachment and its members',
          parse_unit('[unicum] unit 9170406,_Winnie,ROK_ZIRKF')
          == ('9170406', ['_Winnie', 'ROK_ZIRKF']))
    check('a detachment with nobody in it is still a detachment',
          parse_unit('[unicum] unit 9170406') == ('9170406', []))
    check('a line-up without a detachment is dropped',
          parse_unit('[unicum] unit nine,_Winnie') is None)
    check('a mangled member is dropped, the line-up kept',
          parse_unit('[unicum] unit 9170406,_Winnie,<img onerror=x>')
          == ('9170406', ['_Winnie']))
    check('a player request is not read as a line-up, nor the reverse',
          parse_unit('[unicum] player _Winnie') is None
          and parse_players('[unicum] unit 9170406,_Winnie') is None)
    averaged = units_script({'9170406': {'score': {'value': 3249.4, 'color': '#8500BC'}},
                             '9170407': {'score': None}})
    check('the line-up averages script survives being a URL',
          '%' not in averaged and '#' not in averaged and 'setUnits' in averaged)
    check('the script asks the site for a line-up the way the site does',
          '/game_api/units/' in decoded and '/participants' in decoded)
    check('and the preview panel is part of the script that runs',
          'Squad_rating' in decoded and 'Squad_ratingIcon' in decoded)

    # Nothing the site's React made may leave the page. Assigning to
    # `node.textContent` replaces the text node rather than editing it, which
    # leaves React holding one whose parent is null; its next removeChild on
    # that node throws a DOMException from inside React's own commit, the
    # site swallows it with its request, and the whole root unmounts -- the
    # Stronghold window goes black. The only element this script may write
    # that way is the stylesheet it made itself.
    import re
    code = re.sub(r'(?m)^\s*//.*$', '', decoded)   # the rule is written out above itself
    writes = re.findall(r'(\w+)\.textContent\s*=[^=]', code)
    check('the page script never replaces a node the site rendered',
          writes == ['style'])
    check('text goes into the node the site already had',
          'nodeValue' in decoded)

    # The whole content script is ONE function, joined from seven files, so a
    # syntax error anywhere in it stops all of it: no flags, no column, no
    # preview panel, and nothing in the log to say why -- the page simply
    # never answers. Parsed here when there is a parser to hand.
    import subprocess
    import tempfile
    handle = tempfile.NamedTemporaryFile(suffix='.js', delete=False)
    try:
        handle.write(decoded)
        handle.close()
        try:
            parsed = subprocess.call(['node', '--check', handle.name])
        except OSError:
            print('skip node is not on PATH, the page script was not parsed')
        else:
            check('the page script parses', parsed == 0)
    finally:
        os.unlink(handle.name)

    check('stronghold page is scripted', is_stronghold_page(
        'https://wgsh-woteu-static.wgcdn.co/auth/entry?spa_id=1&next=/%23/battlerooms'))
    check('shop page is left alone', not is_stronghold_page(
        'https://eu.wargaming.net/shop/wot/'))
    check('clan portal is left alone', not is_stronghold_page(
        'https://eu.wargaming.net/clans/wot/500198413/'))
    check('a page without a url is left alone', not is_stronghold_page(None))


def _settle(bigworld, rounds=6):
    """Let chained requests land: tag lookups, then the ids behind them."""
    for _ in range(rounds):
        bigworld.run_pending()


def check_lookup(bigworld, src_root, api_base, label):
    """Drive the resolve client against a real server."""
    if src_root not in sys.path:
        sys.path.insert(0, src_root)
    from unicum.core import config
    from unicum.core.api.entry import CLANS, PLAYERS
    from unicum.core.api.resolve import Lookup
    from unicum.core.runtime.session import Session

    print('\n-- %s against %s' % (label, api_base))
    session = Session(generation=0)
    # Its own store, so a previous run's answers cannot make this one pass.
    store = os.path.join(src_root, 'resolve-%s.json' % label.replace(' ', '-'))
    lookup = Lookup(session, region='eu', store=store, api_base=api_base)

    check('nothing is cached before a fetch',
          lookup.get(PLAYERS, SAMPLE_PLAYERS[0]) is None)

    ready = []
    fetched_before = len(bigworld.fetched)
    lookup.prefetch(players=SAMPLE_PLAYERS, clans=[SAMPLE_CLAN], tags=[SAMPLE_CLAN_TAG.lower()],
                    on_ready=lambda: ready.append(True))
    check('one request for the whole roster, tags included',
          len(bigworld.fetched) == fetched_before + 1)
    check('nothing resolved before the response lands', not ready)
    _settle(bigworld)
    if not ready:
        print('skip the API is unreachable, lookup checks not run')
        session.close()
        return None
    check('on_ready fired once everything landed', ready == [True])

    entry = lookup.get(CLANS, SAMPLE_CLAN)
    check('clan resolved', entry is not None and entry.known and bool(entry.flags))
    check('a tag, in any case, resolves to its clan id',
          lookup.clan_id(SAMPLE_CLAN_TAG) == SAMPLE_CLAN)
    for account in SAMPLE_PLAYERS:
        check('player %s resolved' % account, lookup.get(PLAYERS, account) is not None)

    # The nickname round trip, asked for with the name the account came back
    # wearing rather than a constant: a sample id cannot go stale, a sample
    # nickname can, and the one thing worth proving here is that the two
    # directions agree. This is what lets the Stronghold detachment preview
    # be decorated at all, since that table prints a name and no id.
    known = lookup.get(PLAYERS, SAMPLE_PLAYERS[0])
    if known is not None and known.name:
        named = []
        lookup.prefetch(names=[known.name.upper()],
                        on_ready=lambda: named.append(True))
        _settle(bigworld)
        check('a nickname, in any case, resolves to its account id',
              named == [True]
              and lookup.account_id(known.name) == SAMPLE_PLAYERS[0]
              and lookup.knows_name(known.name.lower()))
        check('and the account itself came back with it, under its id',
              lookup.get(PLAYERS, SAMPLE_PLAYERS[0]) is not None)
        asked = len(bigworld.fetched)
        lookup.prefetch(names=[known.name], on_ready=lambda: named.append(True))
        check('a name already resolved is not asked for by name again',
              len(bigworld.fetched) == asked)
    if entry is not None:
        print('       clan %s -> %s (%s)' % (SAMPLE_CLAN, entry.countries, entry.source))

    before = len(bigworld.fetched)
    lookup.prefetch(players=SAMPLE_PLAYERS, clans=[SAMPLE_CLAN], tags=[SAMPLE_CLAN_TAG],
                    on_ready=lambda: ready.append(True))
    check('a cached roster asks for nothing', len(bigworld.fetched) == before)
    check('on_ready still fires on a full cache hit', len(ready) == 2)

    # What a player does on the vehicle they brought, which rides in the
    # roster's own request. The figures themselves are the server's business;
    # what is checked here is the client's side of the contract, which holds
    # whether or not it happens to hold a record for this pair.
    pair = (SAMPLE_PLAYERS[0], 54609)
    check('a pair is not cached before a fetch',
          lookup.vehicle(pair[0], pair[1], 'random') is None
          and lookup.needs_vehicle(pair[0], pair[1], 'random'))
    before = len(bigworld.fetched)
    landed = []
    lookup.prefetch(vehicles=[pair], mode='random',
                    on_ready=lambda: landed.append(True))
    check('one request carries the pairs', len(bigworld.fetched) == before + 1)
    asked = bigworld.fetched[-1]
    check('the pair and its mode ride together',
          'vehicles=%d:%d' % pair in asked and 'mode=random' in asked)
    _settle(bigworld)
    if landed:
        check('an answered pair is cached, record or no record',
              lookup.vehicle(pair[0], pair[1], 'random') is not None)
        check('and is not asked about again',
              not lookup.needs_vehicle(pair[0], pair[1], 'random'))
        # The same vehicle in another mode is another record: one
        # overwriting the other is how a reader gets shown the wrong one.
        check('the same pair in another mode is its own record',
              lookup.vehicle(pair[0], pair[1], 'epic') is None)
    else:
        print('skip the pair request did not land, vehicle checks not run')

    # The contacts list was opened again long after the last lookup. The old
    # answer has to keep being drawn while the fresh one is fetched: deleting
    # it here is what blanked every flag at once.
    stale = lookup.get(CLANS, SAMPLE_CLAN)
    stale.fetched_at -= config.REFRESH_SECONDS + 1
    check('a stale entry is still served', lookup.get(CLANS, SAMPLE_CLAN) is stale)
    check('a stale entry is asked for again', lookup.needs_fetch(CLANS, SAMPLE_CLAN))
    lookup.prefetch(clans=[SAMPLE_CLAN])
    check('it is not asked for twice while in flight',
          not lookup.needs_fetch(CLANS, SAMPLE_CLAN))
    check('the stale answer is drawn during the refresh',
          lookup.get(CLANS, SAMPLE_CLAN) is stale)

    # A second caller asking about the same thing while the first one's
    # request is in the air waits for it. It has nothing to fetch, which is
    # not the same as having nothing to wait for: firing here drew a
    # detachment of fifteen rated players as "nobody here can be rated" for
    # a minute, 150ms before its answer landed. See api/waiting.py.
    second = []
    lookup.prefetch(clans=[SAMPLE_CLAN], on_ready=lambda: second.append(True))
    check('a caller waits for an answer already on its way', not second)
    _settle(bigworld)
    check('and is told once it lands', second == [True])
    check('the fresh answer replaces it', not lookup.needs_fetch(CLANS, SAMPLE_CLAN)
          and lookup.get(CLANS, SAMPLE_CLAN) is not stale)

    session.close()
    check('answers are written down on close', os.path.isfile(store))
    reborn = Lookup(Session(generation=1), region='eu', store=store, api_base=api_base)
    check('the next session draws from disk before any request',
          bool(reborn.get(CLANS, SAMPLE_CLAN).flags)
          and reborn.clan_id(SAMPLE_CLAN_TAG) == SAMPLE_CLAN)

    lookup.prefetch(players=[1], on_ready=lambda: ready.append(True))
    _settle(bigworld)
    check('a closed session swallows its own response', len(ready) == 2)
    return lookup


def check_entries(src_root):
    from unicum.core.api.entry import Entry

    many = Entry(known=True, languages=['en', 'en-us', 'eo', 'pl', 'uk', 'de'],
                 countries=['GB-UKM', 'GB-UKM', None, 'PL', 'UA', 'DE'])
    check('flags keep the API order, skip missing and repeated ones, stop at three',
          many.flags == ['GB-UKM', 'PL', 'UA'])
    rated = Entry(known=True, ratings={'total': {'wn8': 1800, 'winrate': 52.4},
                                       'recent': {'wn8': 2200, 'winrate': None}})
    check('a recent rating is preferred', rated.rating('wn8') == 2200)
    check('a recent win rate not computed yet falls back to lifetime',
          rated.rating('winrate') == 52.4)
    check('a missing metric is None, not zero', rated.rating('wnx') is None)


def check_scales(bigworld, src_root, api_base):
    from unicum.core.api.scales import RatingScales
    from unicum.core.runtime.session import Session

    session = Session(generation=0)
    scales = RatingScales(session, store=os.path.join(src_root, 'scales.json'),
                          api_base=api_base)
    _settle(bigworld, 2)
    if scales.color('wn8', 2000) is None:
        print('skip no rating scales served by %s' % api_base)
        session.close()
        return
    check('a wn8 is painted from the served scale',
          scales.color('wn8', 2000).startswith('#'))
    check('a win rate paints the same whichever unit the caller holds it in',
          scales.color('winrate', 52.4, unit='percent') is not None
          and scales.color('winrate', 52.4, unit='percent')
          == scales.color('winrate', 0.524, unit='ratio'))
    session.close()


def check_request_pacing():
    """A roster is asked for a few requests at a time, not all at once."""
    from unicum.core.api.resolve import Lookup, _MAX_IN_FLIGHT

    class FakeSession(object):
        alive = True

        def __init__(self):
            self.calls = []

        def on_close(self, func):
            pass

        def callback(self, delay, func):
            return 1

        def fetch(self, url, callback, **kwargs):
            self.calls.append(callback)

    class Failed(object):
        """What a server that is down gives back: no answer at all."""
        responseCode = 0
        body = ''

    session = FakeSession()
    # No store: this reads and writes nothing on disk.
    lookup = Lookup(session, region='eu', store='', api_base='https://example.invalid')
    # A contacts list's worth, in batches of 100.
    lookup.prefetch(players=list(range(1, 1001)))
    check('a big roster goes out a few requests at a time, not in one burst',
          len(session.calls) == _MAX_IN_FLIGHT)
    session.calls[0](Failed())
    check('the next request leaves as one comes back',
          len(session.calls) == _MAX_IN_FLIGHT + 1)
    # The ids of a batch still waiting are spoken for, so a redraw meanwhile
    # asks for nothing more.
    before = len(session.calls)
    lookup.prefetch(players=list(range(1, 1001)))
    check('ids already queued are not asked for again', len(session.calls) == before)
    answered = 1
    while answered < len(session.calls):
        session.calls[answered](Failed())
        answered += 1
    check('every batch is sent in the end', len(session.calls) == 10)


if __name__ == '__main__':
    main()
