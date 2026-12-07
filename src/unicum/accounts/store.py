"""The accounts this machine has signed in with, and their relogin tokens.

One file, rewritten whole, holding a list of entries keyed by the account's
database id. An entry is what a password-less login needs and nothing more:
the nickname to draw, the login the server wants, the realm it belongs to,
and `token2`.

WHAT TOKEN2 IS, AND WHY THIS FILE IS ENCRYPTED THE WAY IT IS

`token2` is the client's own relogin ticket. The LoginApp returns a fresh one
in the response to every successful login, and `CONNECTION_METHOD.TOKEN2`
replays it in place of a password -- that is the whole of the client's
"remember me". So this file holds bearer credentials, one per account, and
the protection it gets has to be the protection the client gives its own.

It is DPAPI, and that is MEASURED rather than assumed. `gui/login/Preferences.py`
writes its login info through `BigWorld.wg_cpdata`, and the blob that lands in
`%APPDATA%/Wargaming.net/WorldOfTanks/preferences.xml` under `<loginInfo><data>`
decodes to a buffer beginning `01 00 00 00 D0 8C 9D DF 01 15 D1 11 8C 7A 00 C0
4F C2 97 EB` -- the CryptProtectData header. So `wg_cpdata` is the Windows
user's and machine's own key: this file copied to another PC, or read by
another Windows account, is noise.

WHEN THE CRYPT FUNCTIONS ARE NOT THERE, NOTHING IS WRITTEN

Not a fallback to plain JSON. A client that cannot encrypt is a client where
this mod does nothing at all, because a relogin token in cleartext beside the
game is worse than a feature that is missing: the player would have no way to
know the trade had been made for them.
"""
from __future__ import absolute_import

import json
import logging
import os
import time

import BigWorld

_logger = logging.getLogger('unicum.accounts.store')

#: Beside the mod's other data, and never inside the resource tree: nothing
#: here is ever drawn by the client, and the tree is indexed at startup.
PATH = os.path.join('mods', 'configs', 'unicum', 'accounts.dat')

#: How many accounts are kept. Game Center itself tops out at ten, so a
#: longer list would not be a list of Game Center accounts any more. Past it
#: the least recently used is dropped.
MAX_ACCOUNTS = 10

#: What an entry is. Anything else on disk is dropped on the way in, so a
#: hand-edited file cannot grow fields the code never reads.
_FIELDS = ('dbid', 'name', 'login', 'realm', 'server', 'token2', 'seen')


def available():
    """Whether this client can encrypt, which is whether this mod can work."""
    return (getattr(BigWorld, 'wg_cpdata', None) is not None
            and getattr(BigWorld, 'wg_ucpdata', None) is not None)


def _encrypt(text):
    return BigWorld.wg_cpdata(text)


def _decrypt(text):
    return BigWorld.wg_ucpdata(text)


def _entry(raw):
    """One row cleaned up, or None when it could not be a login."""
    if not isinstance(raw, dict):
        return None
    out = {}
    for field in _FIELDS:
        value = raw.get(field)
        out[field] = value if value is not None else ''
    try:
        out['seen'] = int(out['seen'] or 0)
    except (TypeError, ValueError):
        out['seen'] = 0
    out['dbid'] = str(out['dbid'] or '')
    # A row with no account and no login names nobody, and a row with no
    # token is still worth keeping: it is an account whose token expired,
    # which the panel offers as a name to fill the form with.
    if not out['dbid'] or not out['login']:
        return None
    return out


def load():
    """Every entry on disk, newest use first, or [] when there is nothing.

    A file that will not decrypt is NOT deleted and NOT treated as empty
    data to be overwritten silently: it is almost always the same accounts
    seen from another Windows user, and saying so in the log is the only way
    a player ever finds out why their list went blank.
    """
    if not available():
        return []
    try:
        with open(PATH, 'rb') as handle:
            blob = handle.read()
    except (IOError, OSError):
        return []
    if not blob:
        return []
    try:
        text = _decrypt(blob.decode('ascii', 'ignore'))
    except Exception:
        _logger.warning('%s will not decrypt on this Windows account; '
                        'leaving it alone and starting with no accounts', PATH)
        return []
    if not text:
        _logger.warning('%s decrypted to nothing; leaving it alone', PATH)
        return []
    try:
        parsed = json.loads(text)
    except ValueError:
        _logger.warning('%s is not the list this mod writes; ignoring it', PATH)
        return []
    if not isinstance(parsed, list):
        return []
    entries = [row for row in (_entry(raw) for raw in parsed) if row]
    entries.sort(key=lambda row: row['seen'], reverse=True)
    return entries


def save(entries):
    """Write the list, encrypted. True when it reached the disk."""
    if not available():
        return False
    rows = [row for row in (_entry(raw) for raw in entries) if row]
    rows.sort(key=lambda row: row['seen'], reverse=True)
    del rows[MAX_ACCOUNTS:]
    try:
        # ensure_ascii, so a nickname outside Latin-1 is escaped rather than
        # handed to a crypt function that takes bytes.
        blob = _encrypt(json.dumps(rows, ensure_ascii=True))
    except Exception:
        _logger.exception('could not encrypt %d accounts; nothing written', len(rows))
        return False
    try:
        folder = os.path.dirname(PATH)
        if folder and not os.path.isdir(folder):
            os.makedirs(folder)
        with open(PATH, 'wb') as handle:
            handle.write(blob)
    except (IOError, OSError):
        _logger.exception('could not write %s', PATH)
        return False
    return True


def remember(dbid, name, login, realm, server, token2):
    """Add or replace one account. True when the list was written.

    Replace, always: the LoginApp issues a NEW token2 with every successful
    login, so the one held here is stale the moment the account signs in
    again, by this mod or by the client's own form.
    """
    dbid = str(dbid or '')
    if not dbid or not login or not token2:
        return False
    entries = [row for row in load() if row['dbid'] != dbid]
    entries.append({'dbid': dbid, 'name': name, 'login': login, 'realm': realm,
                    'server': server, 'token2': token2, 'seen': int(time.time())})
    return save(entries)


def forget(dbid):
    """Drop one account, token and all."""
    dbid = str(dbid or '')
    entries = load()
    kept = [row for row in entries if row['dbid'] != dbid]
    if len(kept) == len(entries):
        return False
    return save(kept)


def forget_all():
    """Drop every account, and the file with them.

    The file goes rather than being written empty, because "turn this off and
    leave nothing behind" is the promise, and an encrypted empty list is
    still a file somebody has to take on trust.
    """
    try:
        if os.path.isfile(PATH):
            os.remove(PATH)
    except (IOError, OSError):
        _logger.exception('could not remove %s', PATH)
        return False
    return True


def expired(dbid):
    """Keep the account, drop its token: the password is wanted again."""
    dbid = str(dbid or '')
    entries = load()
    found = False
    for row in entries:
        if row['dbid'] == dbid and row['token2']:
            row['token2'] = ''
            found = True
    return save(entries) if found else False


def for_realm(realm):
    """The entries this client could actually log in, newest use first.

    A token2 is issued by one realm's LoginApp and means nothing to another,
    and an install is one realm. Showing an EU account on an ASIA client
    would be offering a click that cannot work.
    """
    realm = str(realm or '')
    return [row for row in load() if not row['realm'] or row['realm'] == realm]
