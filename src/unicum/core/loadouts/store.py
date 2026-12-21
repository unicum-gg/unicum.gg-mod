"""What was sent last time, and what has moved since.

The fingerprints of every vehicle already accepted, the hash of the marks, the
vehicles the player asked to withdraw, and the pure functions that say which
of them the server has not been told about yet. Values in, values out, so the
checks drive the reconciliation with no client in sight.
"""
from __future__ import absolute_import

import copy
import hashlib
import json
import logging
import os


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

def load_sent():
    """{tank id: {'f', 'd': set(devices), 'c': crew size, 'a': slots}} the server took.

    The devices and the crew size ride along with the fingerprint because a
    fingerprint only says THAT a vehicle changed, and the rules below have to
    know HOW. `a` is the whole of the active setup's slots, in their order,
    which is what `restored` puts back: the set says a device went away, the
    slots say which slot it went away from.
    """
    sent = _read_store().get('sent')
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

def save_sent(sent):
    on_disk = {}
    for key, value in sent.items():
        entry = entry_of(value)
        on_disk[key] = {'f': entry['f'], 'd': sorted(entry['d'] or ()),
                        'c': entry['c'], 'a': entry['a']}
    document = _read_store()
    document['sent'] = on_disk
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

def fingerprint(record):
    """What identifies this loadout, so an unchanged one is never sent twice."""
    return hashlib.md5(json.dumps(record, sort_keys=True)).hexdigest()

#: The slot groups a vehicle is stripped of and re-equipped with.
#:
#: Consumables are left out: they are bought and spent rather than moved, so
#: an empty medkit slot is a player who has not restocked, not a player who
#: took the medkit off to put it on something else.
_CARRIED = ('optDevices', 'boosters')


def active_layout(record):
    """The setup this vehicle is drawn from, which is the one the site reads.

    One answer for the three readers below, because `saveTankLoadouts` reads
    exactly this one on the way in: a build on a page is the ACTIVE layout,
    whatever the other battle setups hold.
    """
    devices = (record.get('setups') or {}).get('devices') or {}
    layouts = devices.get('layouts') or []
    if not layouts:
        return None
    index = devices.get('active', 0)
    return layouts[index] if 0 <= index < len(layouts) else layouts[0]


def mounted(record):
    """The optional devices bolted to this vehicle, as a set of names.

    The active setup only, and devices only: this is the signature the
    demount rule reads, and `carried` is the whole of what it restores.
    """
    layout = active_layout(record)
    if layout is None:
        return set()
    return set(name for name in (layout.get('optDevices') or []) if name)


def carried(record):
    """{group: [names, with None for an empty slot]} of the active setup.

    Kept in the store beside the fingerprint so that what was taken OFF a
    vehicle can be put back on the next upload. The slots are kept in their
    order, not as a set: a build is read back in to be sent again, and a
    device is bolted to a particular slot.
    """
    layout = active_layout(record)
    if layout is None:
        return None
    return dict((group, list(layout.get(group) or ())) for group in _CARRIED)


def restored(record, previous):
    """`record` with the equipment that was taken off put back, or as it is.

    The last build this vehicle was published with is the last one its owner
    MEANT it to have, and that is what a page is for. A player moves a
    stabiliser onto the tank they are about to play and the one it came off
    sits there with an empty slot for a week; the site held that empty slot,
    because the server stores what it is told and keeps no history of its
    own, so the build worth reading about was destroyed by the act of
    reusing it.

    A strict subset is the signature, the same one `demounted` reads: every
    device still there was there before, and there are fewer of them. Taking
    away is put back; swapping a rammer for optics is a decision and stands.

    This replaces a refusal. The rule used to drop the whole record, which
    protected the build and lost everything else in it: a crew retrained in
    the same minute, a field modification just picked, waited for the
    vehicle to change again in some way that was not a reduction. Repairing
    one group of slots and sending the rest is what the crew half already
    does, where `_returning` fills empty seats from the crew that last
    fought and the record goes out whole.

    Both groups it covers can be moved between vehicles for free. The result
    is that one device can show on two vehicles at once, which is true of
    the crew already and is the honest reading of "last used".
    """
    last = (previous or {}).get('a')
    layout = active_layout(record)
    if not last or layout is None:
        # An older store says what was sent but not what was on it. Nothing
        # to put back, so `demounted` still refuses the record instead, and
        # `_learn` fills this in on the first sweep that agrees.
        return record
    changes = {}
    for group in _CARRIED:
        before = set(name for name in (last.get(group) or ()) if name)
        now = set(name for name in (layout.get(group) or ()) if name)
        if before and now < before:
            changes[group] = list(last.get(group) or ())
    if not changes:
        return record
    out = copy.deepcopy(record)
    devices = out['setups']['devices']
    index = devices.get('active', 0)
    if not 0 <= index < len(devices['layouts']):
        index = 0
    devices['layouts'][index].update(changes)
    return out

def crewed(record):
    """How many seats this record has somebody in."""
    return len(record.get('crew') or ())

def entry_of(value):
    """One store entry, whatever shape it arrives in.

    Two shapes reach this. A file written by an older build holds a bare
    fingerprint, with nothing said about what was mounted. And a reload can
    hand it the OTHER old shape from memory: a network callback outlives the
    generation that made it, so an answer still in flight calls whatever
    `save_sent` the module holds NOW with the `_sent` the previous one built.
    That is the orphan this mod has been bitten by before, and a serialiser is
    the worst place to meet it: it runs inside a fetch callback, where raising
    loses the whole store and reports an error the player can do nothing with.
    """
    if isinstance(value, dict):
        return {'f': value.get('f'), 'd': value.get('d'), 'c': value.get('c'),
                'a': value.get('a')}
    return {'f': value if isinstance(value, basestring) else None, 'd': None,
            'c': None, 'a': None}


def demounted(record, previous):
    """Whether this is a vehicle being stripped rather than rebuilt.

    A player moves equipment between vehicles constantly: the stabiliser comes
    off the IS-7 to go on the Leopard, and for a while the IS-7 sits there with
    an empty slot. That empty slot is not how the IS-7 is played, and recording
    it puts a build on the player's page that they have never used. Worse, the
    vehicle most worth reading about is often the one just stripped to equip
    the next.

    So a strict SUBSET is the signature: every device still mounted was already
    mounted before, and there are fewer of them. Swapping a rammer for vents is
    not a subset and is recorded, because that is a real decision. Only the
    taking away is refused, and a battle undoes the refusal (see `_on_battle`),
    since a vehicle that goes to war is equipped the way its owner means to
    play it.
    """
    before = previous.get('d') if previous else None
    if not before:
        # Nothing known about what was mounted (a store written before this
        # rule existed), so there is nothing to protect.
        return False
    now = mounted(record)
    return now < before

def uncrewed(record, previous):
    """Whether this is a vehicle whose crew is away rather than disbanded.

    The crew half of `demounted`, and the residue of it: `_crew` already
    fills the empty seats of a vehicle that has fought from its last crew, so
    what still reaches here is a vehicle the client keeps no last crew for,
    one that has never been to battle since it was built.

    A count is the whole signature. A vehicle never loses a seat, so fewer
    members than we recorded can only mean the crew went to drive something
    else. Retraining or resetting a perk keeps the members, so it is recorded
    rather than refused, which is right: that one is a decision.
    """
    before = previous.get('c') if previous else None
    if not before:
        # Nothing known about the crew (a store written before this rule
        # existed), so there is nothing to protect.
        return False
    return crewed(record) < before

def changed(records, sent, held):
    """The records worth sending: new, altered, or absent from the server.

    `held` is what the server says it already has. A fingerprint alone is not
    enough to decide: this file survives a reinstall of the site's database,
    and a vehicle we believe we sent but that the server does not hold would
    otherwise never be sent again.
    """
    out = []
    for record in records:
        tank = record['tankId']
        previous = sent.get(tank)
        # First, because everything below is about the record that will be
        # SENT: a vehicle whose equipment was put back is a vehicle that has
        # not changed, so it costs no upload at all.
        record = restored(record, previous)
        known = previous.get('f') if previous else None
        if known == fingerprint(record) and (held is None or tank in held):
            continue
        if demounted(record, previous) or uncrewed(record, previous):
            continue
        out.append(record)
    return out
