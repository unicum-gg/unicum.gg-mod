# -*- coding: utf-8 -*-
"""The account store: the list survives a round trip, rotates, is capped, is
unreadable -- and a client that cannot encrypt stores nothing at all."""
from __future__ import absolute_import

import json
import os

from checks.accounts._helpers import OTHER, TOKEN
from checks.common import check


def check_account_store(workdir):
    """The list survives a round trip, rotates, is capped, and is unreadable."""
    from unicum.accounts import store

    os.chdir(workdir)
    store.forget_all()

    check('this client can encrypt, so the mod can work', store.available())
    check('an account is remembered',
          store.remember('554095149', '_Winnie', 'who@example.com', 'EU', 'eu1', TOKEN))
    kept = store.load()
    check('and comes back whole',
          len(kept) == 1 and kept[0]['name'] == '_Winnie'
          and kept[0]['token2'] == TOKEN and kept[0]['realm'] == 'EU')

    with open(store.PATH, 'rb') as handle:
        raw = handle.read()
    check('the file is not the list it holds',
          TOKEN not in raw and 'who@example.com' not in raw and '_Winnie' not in raw)
    try:
        json.loads(raw)
        plain = True
    except ValueError:
        plain = False
    check('and is not JSON at all', not plain)

    # The LoginApp issues a new token with every login, so the row has to be
    # replaced rather than added to. A second row for one account would mean
    # the list offering a token the server had already rotated away.
    store.remember('554095149', '_Winnie', 'who@example.com', 'EU', 'eu2', OTHER)
    kept = store.load()
    check('signing in again replaces the token rather than adding a row',
          len(kept) == 1 and kept[0]['token2'] == OTHER and kept[0]['server'] == 'eu2')

    store.remember('518080300', 'Someone', 'two@example.com', 'ASIA', 'asia1', OTHER)
    check('another realm is stored but never offered to this client',
          len(store.load()) == 2 and [row['dbid'] for row in store.for_realm('EU')]
          == ['554095149'])

    for index in range(store.MAX_ACCOUNTS + 3):
        store.remember('900%d' % index, 'N%d' % index, 'n%d@example.com' % index,
                       'EU', 'eu1', OTHER)
    check('the list is capped at %d, the Game Center ceiling' % store.MAX_ACCOUNTS,
          len(store.load()) == store.MAX_ACCOUNTS)

    # A token that the server refused: the account is still worth offering as
    # a name to fill the form with, so only the token goes.
    store.forget_all()
    store.remember('554095149', '_Winnie', 'who@example.com', 'EU', 'eu1', TOKEN)
    store.expired('554095149')
    kept = store.load()
    check('an expired token leaves the account and takes only the token',
          len(kept) == 1 and kept[0]['token2'] == '' and kept[0]['login'] == 'who@example.com')

    store.forget('554095149')
    check('forgetting one drops it', not store.load())

    store.remember('554095149', '_Winnie', 'who@example.com', 'EU', 'eu1', TOKEN)
    store.forget_all()
    check('and forgetting them all takes the file with them',
          not store.load() and not os.path.isfile(store.PATH))


def check_accounts_without_crypt(workdir):
    """A client that cannot encrypt stores nothing, rather than storing plainly."""
    import BigWorld
    from unicum.accounts import store

    os.chdir(workdir)
    store.forget_all()
    # Taken off the CLASS and put back as the plain function it is there:
    # restoring the bound method read off the instance would leave a class
    # attribute that binds a second time.
    engine = BigWorld.__class__
    held = engine.__dict__['wg_cpdata']
    del engine.wg_cpdata
    try:
        check('a client with no crypt call cannot store', not store.available())
        check('and writes nothing at all',
              not store.remember('1', 'n', 'l@example.com', 'EU', 'eu1', TOKEN)
              and not os.path.isfile(store.PATH))
        check('and offers nothing', not store.load() and not store.for_realm('EU'))
    finally:
        engine.wg_cpdata = held
    check('with the call back, it works again', store.available())
