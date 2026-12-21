# -*- coding: utf-8 -*-
"""What a loadout record says, and which records are worth sending.

Pure. Nothing here reads the client or touches a file: a record in, an answer
out, which is what lets tools/checks ask these questions directly.

Split out of store.py on 2026-12-21, which holds the file the answers are
remembered in and had reached the line this repo holds a module to. The cut
is the one the two subjects were already asking for: store.py reads and
writes `mods/configs/unicum/loadouts.json`, this decides what goes in it.
"""
from __future__ import absolute_import

import copy
import hashlib
import json


def fingerprint(record):
    """What identifies this loadout, so an unchanged one is never sent twice."""
    return hashlib.md5(json.dumps(record, sort_keys=True)).hexdigest()

#: Every slot a page shows, by the setup group it is drawn from.
#:
#: All three that `saveTankLoadouts` publishes: the devices and directives
#: of the devices setup, the consumables of the ammunition setup. Shells are
#: not slots -- the site keeps a premium share and a count of them, which
#: move with every resupply -- so they are not restored.
#:
#: Directives and consumables are SPENT rather than moved, and they are in
#: here anyway. That is the owner's call and the point of the whole feature:
#: a page says what a vehicle was last used with, and a reader of it wants
#: to know what a good player brought, not what is in their depot this
#: minute. Showing nothing is the one answer that is certainly useless, so a
#: directive nobody has restocked still shows as the directive that was
#: used. Removed on 2026-12-21 on the reasoning that spending is not moving,
#: which is true and is not the question the page answers.
_CARRIED = (('devices', ('optDevices', 'boosters')),
            ('ammo', ('consumables',)))


def active_index(record, group='devices'):
    """Which of a vehicle's setups of this group it is set up with right now.

    The index, not the layout, because two readers need it: one to read the
    slots and one to write them back. They each worked it out for
    themselves, which is two copies of the same fallback and a repair that
    could compare one setup and patch another.

    A vehicle has two setup groups and they are chosen separately: the
    ammunition it loads and the equipment it carries each have their own
    active index, and the site reads one layout from each.
    """
    setup = (record.get('setups') or {}).get(group) or {}
    layouts = setup.get('layouts') or []
    if not layouts:
        return None
    index = setup.get('active', 0)
    return index if 0 <= index < len(layouts) else 0


def active_layout(record, group='devices'):
    """The setup this vehicle is drawn from, which is the one the site reads.

    One answer for the readers below, because `saveTankLoadouts` reads
    exactly this one on the way in: a build on a page is the ACTIVE layout,
    whatever the other battle setups hold.
    """
    index = active_index(record, group)
    if index is None:
        return None
    return record['setups'][group]['layouts'][index]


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
    """{'at': setup index, group: [names, None for an empty slot]}, or {}.

    Kept in the store beside the fingerprint so that what was taken OFF a
    vehicle can be put back on the next upload. The slots are kept in their
    order, not as a set: a build is read back in to be sent again, and a
    device is bolted to a particular slot.

    `at` is which setup those slots belong to, and it is the whole reason the
    repair can be trusted. Without it, a player who switches to a lighter
    second setup looks exactly like a player who stripped the first one, and
    the repair wrote the first setup's devices into the second -- publishing
    a build that vehicle has never carried in that setup, under a
    fingerprint that had changed, so it really was uploaded.

    `{}` and not None for a vehicle with no setups at all, so that `_learn`
    can tell "asked and there is nothing" from "never asked": None there
    made it re-learn the same vehicle on every sweep and rewrite the whole
    store each time.
    """
    out = {}
    for group, slots in _CARRIED:
        index = active_index(record, group)
        if index is None:
            continue
        layout = record['setups'][group]['layouts'][index]
        out[group] = {'at': index}
        for name in slots:
            out[group][name] = list(layout.get(name) or ())
    return out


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

    One device can therefore show on two vehicles at once, which is true of
    the crew already and is the honest reading of "last used".

    What it does NOT repair is a vehicle set up differently. The slots it
    compares are one battle setup's, so the stored setup has to be the one
    on screen: a player who switches to a lighter second setup has taken
    nothing off anything, and treating that as a reduction wrote the first
    setup's devices into the second.
    """
    last = (previous or {}).get('a') or {}
    changes = {}
    for group, slots in _CARRIED:
        held = last.get(group)
        index = active_index(record, group)
        if not held or index is None or held.get('at') != index:
            # Nothing to put back in this group. An older store says what was
            # sent but not what was on it, so `demounted` refuses the record
            # instead and `_learn` fills this in on the first sweep that
            # agrees; a setup that is not the stored one is not this rule's
            # business at all.
            continue
        layout = record['setups'][group]['layouts'][index]
        for name in slots:
            before = set(one for one in (held.get(name) or ()) if one)
            now = set(one for one in (layout.get(name) or ()) if one)
            if before and now < before:
                changes.setdefault(group, (index, {}))[1][name] = list(held[name])
    if not changes:
        return record
    out = copy.deepcopy(record)
    for group, (index, slots) in changes.items():
        out['setups'][group]['layouts'][index].update(slots)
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
        slots = value.get('a')
        if not (isinstance(slots, dict) and isinstance(slots.get('devices'), dict)):
            # Including the shape this field held for an hour on 2026-12-21,
            # when it was one setup group's slots rather than each group's:
            # unrecognised is unknown, which `_learn` fills in again.
            slots = None
        return {'f': value.get('f'), 'd': value.get('d'), 'c': value.get('c'),
                # Checked, not trusted. `restored` asks it for a group and a
                # setup index, and a string answers neither: the raise would
                # come out of a sweep running inside a callback, where it
                # leaves the uploader busy and silent for the session. This
                # docstring already says a serialiser is the worst place to
                # meet an unexpected shape.
                'a': slots}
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
    not a subset and is recorded, because that is a real decision.

    Still the whole of the rule for a vehicle whose slots are not in the
    store: `restored` puts the devices back where it can, and refusing is
    what protects the rest. A battle used to undo the refusal, on the
    reasoning that a vehicle going to war is equipped the way its owner
    means to play it; `_on_battle` says why that is no longer true of a
    vehicle that was stripped to equip the next one.
    """
    before = previous.get('d') if previous else None
    if not before:
        # Nothing known about what was mounted (a store written before this
        # rule existed), so there is nothing to protect.
        return False
    last = (previous.get('a') or {}).get('devices')
    if last and last.get('at') != active_index(record):
        # The devices in the store belong to another battle setup, so the
        # one on screen was not stripped of anything: a player who chooses a
        # lighter setup holds fewer devices than the store names and has
        # taken nothing off. Refused, their own choice never reached their
        # page; repaired, the setup they did not choose was published into
        # the one they did.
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
