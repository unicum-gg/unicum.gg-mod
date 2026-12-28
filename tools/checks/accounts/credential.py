# -*- coding: utf-8 -*-
"""Clicking Connect, both ways, and what each browser is handed: a Wargaming
credential may ride in their address and must ride in none of ours."""
from __future__ import absolute_import

from checks.common import check


def check_no_wargaming_credential_in_our_addresses(workdir):
    """Clicking Connect, both ways, and what each browser is handed.

    The rule this stands guard over is Wargaming's, quoted in their developer
    rules: "It is strictly prohibited to pass access token or any private user
    data to third parties". We are the third party. A release was rejected on
    2026-12-08 for sending the token with uploads, which is gone
    (`checks/battles.check_no_upload_carries_a_wargaming_token`); this is the
    other half, the one that survived that fix.

    It survived because it looked safe and was argued in a comment: the token
    rode in the FRAGMENT of our own linking address, and a fragment is never
    put in a request, so no server of ours could receive it. All true, and all
    beside the point. What a reviewer reads is a Wargaming credential in a
    string pointing at unicum.gg, and the page on the other end is ours, so
    its script holds the token whatever the network did. The fragment is gone.

    Two paths, because the mod has two browsers:
      - the player's own, the only one that can go on to Twitch: OUR address
        is first, and it carries no credential at all, in no part of itself.
        Nothing is even asked of the client, so there is no token to leak.
      - the game's own window: Wargaming's address is first, since that
        browser refuses ours, and the game's web token is their query
        parameter. That is allowed -- it goes to them and to nobody else --
        and what makes it safe from the client's journal is that the address
        is navigated to rather than opened, which
        `check_no_sign_in_token_is_ever_opened` walks end to end.

    So the thing to assert here is the DIVISION: the token may appear in
    their address and must appear in none of ours.
    """
    import sys
    import types as modules
    import urllib

    from unicum.core import config
    from unicum.core.game_link import link as link_module, proof
    from unicum.core.game_link.link import GameLink

    #: What the site answers when the mod asks where Wargaming's sign-in is.
    #: Their own address, as `wot/auth/login/` really resolves it.
    OPENID = ('https://eu.wargaming.net/id/openid/?openid.mode=checkid_setup'
              '&openid.return_to=https%3A%2F%2Funicum.gg%2Fapi%2Fid%2Fcomplete')

    asked = {}
    answer = {'code': 200, 'body': '{"url": "%s"}' % OPENID}

    class Answered(object):
        """The client's response object, as `session.fetch` hands it over."""

        def __init__(self):
            self.responseCode = answer['code']
            self.body = answer['body']

    class Session(object):
        def repeat(self, interval, callback):
            pass

        def callback(self, delay, fn):
            pass

        def fetch(self, url, callback=None, **kwargs):
            asked['url'] = url
            if callback is not None:
                callback(Answered())

    class Requester(object):
        """The client's token requester, counting what was asked of it."""

        def __init__(self):
            self.asked = 0

        def isInProcess(self):
            return False

        def request(self, timeout=None):
            self.asked += 1

            def answer(callback):
                callback(Answer())
            return answer

    class Answer(object):
        def isValid(self):
            return True

        def getDatabaseID(self):
            return 554095149

        def getToken(self):
            return TOKEN

    opened = {}

    class FakeAttempt(object):
        """Stands in for `Attempt`, which would open a browser."""

        def __init__(self, link, secret, done, twitch, account, share=True):
            opened['secret'] = secret

        def start(self, inside, outside):
            opened['inside'], opened['outside'] = inside, outside

        def cancel(self):
            pass

    TOKEN = 'WGTOKEN'
    requester = Requester()
    held = dict((name, sys.modules.get(name)) for name in
                ('helpers', 'constants', 'gui', 'gui.shared',
                 'gui.shared.utils', 'gui.shared.utils.requesters'))
    held_attempt = link_module.Attempt
    try:
        helpers = modules.ModuleType('helpers')
        helpers.isPlayerAccount = lambda: True
        sys.modules['helpers'] = helpers
        constants = modules.ModuleType('constants')

        class TokenType(object):
            WGNI = 'WGNI'
        constants.TOKEN_TYPE = TokenType
        sys.modules['constants'] = constants
        for name in ('gui', 'gui.shared', 'gui.shared.utils'):
            sys.modules[name] = modules.ModuleType(name)
        requesters = modules.ModuleType('gui.shared.utils.requesters')
        requesters.getTokenRequester = lambda kind: requester
        sys.modules['gui.shared.utils.requesters'] = requesters
        link_module.Attempt = FakeAttempt

        link = GameLink(Session(), store=workdir + '/credential-links.json',
                        account_id=lambda: '554095149')
        link._follow_account()

        link.connect(twitch=True)
        check("the player's browser is sent to our page, and nowhere else first",
              opened['outside'].startswith(config.API_BASE.rstrip('/')
                                           + '/api/connect/game/'))
        check('which carries no Wargaming credential, in no part of the address',
              '#' not in opened['outside'] and 'token' not in opened['outside']
              and TOKEN not in opened['outside'])
        check('and the game window gets no address while a chain goes on to Twitch',
              opened['inside'] is None)
        check('nothing was asked of the client, so there is no token to leak',
              requester.asked == 0)

        # And the other way of asking, which used to open the game's own
        # window on wargaming.net's sign-in-by-token, is the same chain now.
        # The token never reached our server there either; the CLIENT wrote
        # the address it opened into game.log in full, four lines per attempt,
        # token in clear. Wargaming's review refused the release for it on
        # 2026-12-11 and asked for this flow instead.
        # Linking the account alone is the path the garage card takes, and the
        # one that opens the game's own window. Its first address has to be
        # Wargaming's, because that browser refuses ours.
        opened.clear()
        link.connect(twitch=False)
        check("the game's own window is sent to Wargaming's own sign-in",
              opened['inside'].startswith('https://' + config.REGION
                                          + '.wargaming.net/id/'))
        check('which is where the token goes, and the only address holding it',
              TOKEN in opened['inside'])
        check('it forwards to the sign-in the site resolved, and to nothing else',
              urllib.quote_plus(OPENID) in opened['inside'])
        # The callback that comes back to us is composed by the SITE now, out
        # of what was asked here: a redirect_uri taken from a caller would be
        # a way to have Wargaming deliver an access token anywhere.
        check('which the site was asked for, with the hash of our secret',
              asked['url'].startswith(config.API_BASE.rstrip('/')
                                      + '/api/game/sign-in?')
              and proof.secret_hash(opened['secret']) in asked['url']
              and 'region=' + config.REGION in asked['url']
              and 'account=554095149' in asked['url'])
        check('and that question carried no credential of the game\'s either',
              TOKEN not in asked['url'] and 'token' not in asked['url'])
        check('the client was asked for that token once, and once only',
              requester.asked == 1)
        check("the player's own browser is still offered our page as the way out",
              opened['outside'].startswith(config.API_BASE.rstrip('/')
                                           + '/api/connect/game/'))
        check('and OUR address carries no credential, in no part of it',
              TOKEN not in opened['outside'] and '#' not in opened['outside']
              and 'token' not in opened['outside'])

        # An answer that does not name a Wargaming address opens no window at
        # all. The player goes to their own browser, which is a chain that
        # works, rather than to a window on somebody else's page holding the
        # game's own token.
        for refused in ('{"url": "https://unicum.gg/api/connect/game/x"}',
                        '{"url": "https://eu.wargaming.net.example.com/id/"}',
                        '{"url": "javascript:alert(1)"}',
                        '{"nothing": true}',
                        'not json at all'):
            answer['body'] = refused
            opened.clear()
            link.connect(twitch=False)
            check('no window on an answer that is not theirs: %s' % refused[:44],
                  opened.get('inside') is None
                  and opened['outside'].startswith(config.API_BASE.rstrip('/')))
        answer['body'] = '{"url": "%s"}' % OPENID
        answer['code'] = 503
        opened.clear()
        link.connect(twitch=False)
        check('nor on a site that did not answer at all',
              opened.get('inside') is None)
        answer['code'] = 200
    finally:
        link_module.Attempt = held_attempt
        for name, module in held.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module
