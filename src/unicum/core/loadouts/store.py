"""The file this install remembers its uploads in.

`mods/configs/unicum/loadouts.json`: what each linked account has had
accepted for each vehicle, the hash of its marks and of its garage, and the
withdrawals it has asked for and not yet had confirmed. Reading and writing,
and nothing else -- which of those records is worth sending is `rules.py`,
split out of here on 2026-12-21 when this file reached the line the repo
holds a module to.

Everything about a vehicle is keyed by the account that owns it, for the
reason `load_withdrawals` gives: one client can hold several linked accounts
and a row with no name on it gets attributed to whoever is signed in.
"""
from __future__ import absolute_import

import hashlib
import json
import logging
import os

from unicum.core.loadouts.rules import entry_of


_logger = logging.getLogger('unicum.core.loadouts.store')

# Which fingerprints were last accepted, so a second sweep sends nothing.
STORE = os.path.join('mods', 'configs', 'unicum', 'loadouts.json')

def _read_store():
    """The whole file, or an empty document.

    Read whole and written whole because it now carries two things that must
    not overwrite one another: the fingerprints, and the withdrawal a player
    has asked for and the server has not yet confirmed.
    """
    if not os.path.isfile(STORE):
        return {}
    try:
        with open(STORE, 'rb') as handle:
            stored = json.load(handle)
    except (IOError, ValueError):
        _logger.warning('could not read %s, sending everything', STORE)
        return {}
    return stored if isinstance(stored, dict) else {}

def _write_store(document):
    try:
        directory = os.path.dirname(STORE)
        if directory and not os.path.isdir(directory):
            os.makedirs(directory)
        with open(STORE, 'wb') as handle:
            json.dump(document, handle)
        return True
    except (IOError, OSError):
        _logger.warning('could not write %s; the next sweep sends again', STORE, exc_info=True)
        return False

def load_sent(account):
    """{tank id: {'f', 'd': set(devices), 'c': crew size, 'a': slots}} for one account.

    The devices and the crew size ride along with the fingerprint because a
    fingerprint only says THAT a vehicle changed, and the rules have to know
    HOW. `a` is the active setup's slots in their order, and which setup they
    are, which is what `restored` puts back.

    PER ACCOUNT, and for the reason `load_withdrawals` is: a client can hold
    several linked accounts and two of them can own the same tank. Flat, this
    said "tank 7169 was sent carrying a rammer" with nobody's name on it, so
    the second account's sweep read the first account's build as its own.
    That cost one refused sweep while the rule only refused; with `restored`
    it would PUBLISH one account's equipment under the other's name, which
    is the thing Wargaming's review refused a release over.

    The flat shape left by an earlier build is deliberately not read, exactly
    as the legacy withdrawal flag is not: it names no account, so it cannot
    be attributed to the one signed in. The price is one full upload per
    account, once, which is a handful of requests and a quota of twenty.
    """
    held = _read_store().get('sent')
    sent = held.get(str(account)) if isinstance(held, dict) else None
    if not isinstance(sent, dict):
        return {}
    out = {}
    for key, value in sent.items():
        entry = entry_of(value)
        # An entry with no devices recorded is unprotected against a demount
        # until its next real change, which is the right price for reading an
        # older file rather than discarding the whole carousel. Same for a
        # crew size the file does not carry.
        out[int(key)] = {'f': entry['f'],
                         'd': set(entry['d']) if entry['d'] is not None else None,
                         'c': entry['c'],
                         'a': entry['a']}
    return out

def save_sent(account, sent):
    on_disk = {}
    for key, value in sent.items():
        entry = entry_of(value)
        on_disk[key] = {'f': entry['f'],
                        # `None` stays None. Written as [] it came back as an
                        # empty set, which reads as "we know it carried
                        # nothing" and silently stops `demounted` protecting
                        # that vehicle, while `restored` still reads the same
                        # entry as unknown. One fact, two answers.
                        'd': sorted(entry['d']) if entry['d'] is not None else None,
                        'c': entry['c'], 'a': entry['a']}
    document = _read_store()
    held = document.get('sent')
    if not isinstance(held, dict) or any(not isinstance(value, dict)
                                         or 'f' in value
                                         for value in held.values()):
        # The flat shape, or nothing. Replaced rather than merged into: its
        # entries name no account (see `load_sent`).
        held = {}
    held[str(account)] = on_disk
    document['sent'] = held
    _write_store(document)

def load_marks_hash():
    """The fleet's marks as they were when the server last accepted them."""
    return _read_store().get('marksHash')

def save_marks_hash(value):
    document = _read_store()
    document['marksHash'] = value
    _write_store(document)

def marks_hash(marks):
    """One value for the whole fleet's marks, so an unchanged fleet is free.

    Without this the marks would ride only on sweeps that had a loadout to
    send, which is the rare case: a player who changes nothing in the garage
    changes nothing to send, and their marks would then never leave -- yet the
    marks move with every battle, which is precisely when the garage is
    untouched.
    """
    return hashlib.md5(json.dumps(sorted(marks.items()), sort_keys=True)).hexdigest()

def load_garage_hash():
    """The garage as it was when the server last accepted it."""
    return _read_store().get('garageHash')

def save_garage_hash(value):
    document = _read_store()
    document['garageHash'] = value
    _write_store(document)

def garage_hash(garage):
    """One value for the whole garage, so an unchanged one is free.

    The same reasoning as `marks_hash`, with the opposite rhythm: marks move
    with every battle, while a garage changes only when the player buys or
    sells. Without this the list would ride on sweeps that had a loadout to
    send and nothing else, and a player who has not touched their garage in a
    month has nothing to send -- which is exactly when the list is worth
    having, because it is then the only statement that their collection is
    still what it was.
    """
    return hashlib.md5(json.dumps(sorted(garage))).hexdigest()

def load_withdrawals():
    """The accounts that asked us to be forgotten: a set of ids, as strings.

    PER ACCOUNT, and that is the whole point of the shape. It was one flag
    for the install until 2026-12-10, and a flag cannot say whose rows are to
    go: every garage retried it with whatever link was signed in, so an
    account that had asked for nothing could have its own loadouts deleted by
    somebody else's request, and the request that was really owed was marked
    done. Wargaming's review refused the release over it: "a pending request
    to remove one account's shared loadouts can be retried under another
    account after switching. Please save each pending withdrawal against the
    account that requested it, retry it only with that account's link, and
    clear only that account's request when it succeeds."

    The legacy flag is deliberately NOT read here: it names no account, and
    `loadouts/uploader.py` is where the one piece of evidence that could
    attribute it lives.
    """
    asked = _read_store().get('withdrawals')
    if not isinstance(asked, dict):
        return set()
    return set(str(account) for account, pending in asked.items() if pending)

def save_withdrawal(account, pending):
    """Remember, across restarts, that one account is owed a withdrawal.

    A player unticks the box and closes the game, or the request fails
    because the network is down. Either way the rows are still published and
    the player believes they are not, so the ask has to outlive the session
    that made it and be repeated until the server confirms -- but only for
    the account that made it.
    """
    if not account:
        _logger.warning('a withdrawal was asked for with no account signed in; '
                        'it belongs to one, so nothing is written')
        return
    document = _read_store()
    asked = document.get('withdrawals')
    asked = dict(asked) if isinstance(asked, dict) else {}
    if pending:
        asked[str(account)] = True
    else:
        asked.pop(str(account), None)
    document['withdrawals'] = asked
    _write_store(document)

def load_legacy_withdraw():
    """The one install-wide flag older builds wrote, if it is still there."""
    return bool(_read_store().get('withdraw'))

def drop_legacy_withdraw():
    """Take the install-wide flag off the disk, once it has been dealt with."""
    document = _read_store()
    if 'withdraw' in document:
        document.pop('withdraw', None)
        _write_store(document)

def _keep_rejected(code, batch):
    """Leave a refused batch on disk, beside the fingerprints.

    Kept rather than removed once it had done its job. The shape of a loadout
    is a contract between this mod, a game client nobody here controls and a
    server in another repository, and the two bugs it has already found were
    both a vehicle the schema had not imagined: one with nothing to say about
    its post progression, and one whose main armament is a machine gun
    carrying 2700 rounds. Neither was visible from the log, and neither could
    be reproduced without the batch that carried it.

    Only what the server refused outright, never a network failure, and always
    the same file: this is a diagnosis, not a history.
    """
    if not (400 <= (code or 0) < 500):
        return
    try:
        with open(os.path.join('mods', 'configs', 'unicum', 'loadouts-rejected.json'), 'wb') as handle:
            json.dump(batch, handle)
    except (IOError, OSError):
        _logger.debug('could not write the refused batch down', exc_info=True)
