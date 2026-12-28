# -*- coding: utf-8 -*-
"""No upload sends a Wargaming credential to unicum.gg. Ever."""
from __future__ import absolute_import

import re

from checks.common import check


def check_no_upload_carries_a_wargaming_token():
    """No upload sends a Wargaming credential to unicum.gg. Ever.

    Wargaming's developer rules say it in as many words, at
    developers.wargaming.net/documentation/guide/principles: "It is strictly
    prohibited to pass access token or any private user data to third
    parties." Rule 1.2 of documentation/rules says the same from the other
    side: data collection without user participation goes through the WG
    Public API only, and the clan gateway the site spent these tokens at is
    not it.

    The three senders used to fall back to asking the client for a WGNI_JWT
    and sending it with the upload whenever the player had never linked,
    which is most players. A moderator rejected a release over it on
    2026-12-08 and was quoting the rule. An unlinked client now has nothing
    to send with, and waits.

    This reads the files rather than the behaviour on purpose: the branch it
    forbids is reachable only on an unlinked client talking to a live
    gateway, which no check here can stand up, and that is exactly how it
    survived a month unnoticed the first time.
    """
    import os
    from checks.common import REPO

    check('the module whose whole job was asking for one is gone',
          not os.path.exists(os.path.join(REPO, 'src/unicum/core/account_token.py')))

    senders = {'battles': 'src/unicum/core/battles/sending.py',
               'loadouts': 'src/unicum/core/loadouts/sending.py',
               'replays': 'src/unicum/core/replays/sending.py'}
    for name, rel in sorted(senders.items()):
        text = open(os.path.join(REPO, rel)).read()
        check('the %s upload sends no Wargaming token' % name,
              'X-Wargaming-JWT' not in text)
        check('and the %s upload asks the client for none' % name,
              'account_token' not in text and 'getTokenRequester' not in text)
        check('and the %s upload signs with the link secret alone' % name,
              "getattr(self._link, 'secret', None)" in text
              and 'upload_secret' not in text)

    # The link is the one place a Wargaming token is minted, for the game's
    # own window, and that is allowed: it goes to wargaming.net and to nobody
    # else. What Wargaming's review refused on 2026-12-11 was not the minting
    # but the logging -- the CLIENT wrote the address it was asked to open
    # into game.log in full, token included, six lines an attempt. The window
    # is navigated rather than opened now, which the client does not journal:
    # `accounts.check_no_sign_in_token_is_ever_opened` walks that end to end,
    # and `check_no_wargaming_credential_in_our_addresses` drives both ways
    # of asking through a real `connect`.
    #
    # What belongs here is the division, read off the signatures: exactly one
    # address builder can be handed a token, and it is Wargaming's own.
    # `link` is a package now (split for the line limit): read every module of
    # it, so the division below is read across the whole class.
    link_dir = os.path.join(REPO, 'src', 'unicum', 'core', 'game_link', 'link')
    link = ''.join(open(os.path.join(link_dir, f)).read()
                   for f in sorted(os.listdir(link_dir)) if f.endswith('.py'))
    signing = open(os.path.join(REPO, 'src/unicum/core/game_link/sign_in.py')).read()
    check('the token the link mints goes to one builder, and it is theirs',
          re.search(r'signed_in_url\(\s*config\.REGION,\s*account_id,\s*token',
                    signing) is not None)
    check('and the link itself builds no address around it at all',
          'signed_in_url' not in link)
    check('our own addresses are built in the same breath, without it',
          'connect_url(' in link and 'sign_in.resolve(' in link)

    proof_source = open(os.path.join(REPO, 'src/unicum/core/game_link/proof.py')).read()
    for ours in ('connect_url', 'sign_in_url'):
        found = re.search(r'def %s\(([^)]*)\)' % ours, proof_source)
        check('%s is ours, and cannot be given a token by signature' % ours,
              found is not None and 'token' not in found.group(1))
    found = re.search(r'def signed_in_url\(([^)]*)\)', proof_source)
    check('signed_in_url is the one that takes a token, and it opens theirs',
          found is not None and 'token' in found.group(1)
          and "SIGN_IN = 'https://%s.wargaming.net" in proof_source)

    # And no module composes an address on Wargaming's PUBLIC API at all,
    # which is the bug a player reported on 2026-12-14. `/wot/auth/login/`
    # validates the CALLER's IP against the five addresses our application
    # declares, and the caller was the player's own machine, so the window
    # opened on a 407 for everybody but the handful of addresses on that
    # list. The site resolves that endpoint for us now, from an address that
    # is on it (`proof.sign_in_url`).
    #
    # Read off the host rather than the path: an application id and an
    # endpoint can be composed a dozen ways, but every one of them has to
    # name `api.worldoftanks.*` to reach their API, and nothing in the mod
    # has a reason to write that host down any more -- not even to explain
    # itself, which is what the explanations above manage without.
    composed = []
    for here, _, names in os.walk(os.path.join(REPO, 'src', 'unicum')):
        for name in sorted(names):
            if name.endswith('.py') and 'api.worldoftanks' in open(
                    os.path.join(here, name)).read():
                composed.append(name)
    check('the mod names no address on their Public API: %s'
          % (', '.join(composed) or 'none'), not composed)
