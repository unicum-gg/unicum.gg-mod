# -*- coding: utf-8 -*-
"""The rules that decide what a sweep sends: fingerprints, and the build a
vehicle keeps when its owner strips it or demounts a device."""
from __future__ import absolute_import

from checks.common import check
from checks.loadouts._helpers import _with_devices


def check_loadouts():
    from unicum.core.loadouts.rules import changed, fingerprint

    first = {'tankId': 7169, 'crew': [{'role': 'commander', 'skills': ['repair']}]}
    same = {'crew': [{'role': 'commander', 'skills': ['repair']}], 'tankId': 7169}
    other = {'tankId': 7169, 'crew': [{'role': 'commander', 'skills': ['brotherhood']}]}
    check('a loadout fingerprints the same whatever order its keys come in',
          fingerprint(first) == fingerprint(same))
    check('a changed skill changes the fingerprint', fingerprint(first) != fingerprint(other))

    # The shape `load_sent` hands out: a fingerprint and what was mounted.
    sent = {7169: {'f': fingerprint(first), 'd': set()}}
    check('an unchanged vehicle is not sent again',
          changed([first], sent, set([7169])) == [])
    check('a vehicle whose setup moved is sent',
          [r['tankId'] for r in changed([other], sent, set([7169]))] == [7169])
    check('a vehicle we have never sent is sent',
          [r['tankId'] for r in changed([first], {}, set())] == [7169])
    # The fingerprints outlive the server's own rows: this file sits in the
    # player's game folder and knows nothing of a database that was restored
    # from a backup, so a vehicle the server does not list is sent again even
    # though we believe we sent it.
    check('a vehicle the server no longer holds is sent again',
          [r['tankId'] for r in changed([first], sent, set())] == [7169])
    check('with no answer from the server, the fingerprints alone decide',
          changed([first], sent, None) == [])


def check_a_stripped_vehicle_keeps_the_build_it_was_played_with():
    """What a vehicle publishes once its owner takes the equipment off it.

    The owner moves a stabiliser onto the tank they are about to play and the
    one it came off sits with an empty slot for a week. The server stores
    what it is told and keeps no history of its own -- `saveTankLoadouts`
    writes `excluded.opt_devices` over whatever was there -- so the build
    worth reading about is destroyed by the act of reusing it, and the mod is
    the only thing that can decide otherwise.

    It used to decide by refusing: the whole record was held back, which kept
    the build and lost everything else in the same record. Now the record is
    REPAIRED, which is what the crew half already does. So what this asks is
    both halves of that: the equipment comes back, and the rest of the record
    still goes out with it.
    """
    from unicum.core.loadouts.rules import (carried, changed, crewed,
                                            fingerprint, mounted, restored)

    # Every fixture carries the same crew, so that the one rule under test
    # is the one that answers: a record with no crew in it would be refused
    # by `uncrewed` before it ever reached the equipment, and every check
    # below would pass for the wrong reason.
    def built(devices, boosters=('tungsten',), skills=('repair',),
              consumables=('medkit', 'repairkit')):
        return _with_devices(7169, devices, boosters=boosters,
                             consumables=consumables,
                             extra={'crew': [{'role': 'commander',
                                              'skills': list(skills)}]})

    full = built(['rammer', 'vents', 'stabilizer'])
    sent = {7169: {'f': fingerprint(full), 'd': mounted(full), 'c': crewed(full),
                   'a': carried(full)}}

    # One device off, and nothing else touched. The repaired record IS the
    # record we last sent, so there is nothing to send at all.
    stripped = built(['rammer', 'vents', None])
    check('a device taken off comes back',
          mounted(restored(stripped, sent[7169])) == mounted(full))
    check('and the slot it came off is the slot it goes back into',
          carried(restored(stripped, sent[7169])) == carried(full))
    check('so a vehicle stripped of one device costs no upload',
          changed([stripped], sent, set([7169])) == [])
    check('a vehicle stripped bare keeps its build too',
          changed([built([None, None, None])], sent, set([7169])) == [])

    # A directive and a consumable are SPENT rather than moved, and they come
    # back anyway, which is the whole point of the feature rather than an
    # oversight in it: a page says what a vehicle was last used with, and a
    # reader wants to know what a good player brought. Showing nothing is the
    # one answer that is certainly useless, so a directive nobody has
    # restocked still shows as the directive that was used.
    without = built(['rammer', 'vents', 'stabilizer'], boosters=[])
    check('a directive nobody restocked is still the directive that was used',
          carried(restored(without, sent[7169]))['devices']['boosters']
          == ['tungsten'])
    drunk = built(['rammer', 'vents', 'stabilizer'], consumables=[None, None])
    check('and so is a consumable, out of the ammunition setup it belongs to',
          carried(restored(drunk, sent[7169]))['ammo']['consumables']
          == ['medkit', 'repairkit'])
    check('so a vehicle that only spent its supplies costs no upload',
          changed([drunk], sent, set([7169])) == [])

    # A second battle setup is not a stripped first one. The slots the repair
    # compares belong to one setup, so the one in the store has to be the one
    # on screen: without the index, choosing a lighter setup looked exactly
    # like a demount and the first setup's devices were written into the
    # second -- a build that vehicle has never carried, under a fingerprint
    # that had changed, so it really was uploaded.
    two = built(['rammer', 'vents', 'stabilizer'])
    two['setups']['devices']['layouts'].append({'optDevices': ['rammer', None, None],
                                                'boosters': []})
    two['setups']['devices']['active'] = 1
    check('the slots are remembered against the setup they belong to',
          carried(full)['devices']['at'] == 0
          and carried(two)['devices']['at'] == 1)
    check('and choosing another setup is not a demount',
          mounted(restored(two, sent[7169])) == set(['rammer']))
    check('so the setup the player chose is what goes out',
          [mounted(r) for r in changed([two], sent, set([7169]))]
          == [set(['rammer'])])

    # A vehicle with no setups at all answers "asked, and there is nothing",
    # which is not the same as never asked: None there had `_learn` re-learn
    # the same vehicle every sweep and rewrite the whole file each time.
    check('a vehicle with no setups answers with no slots rather than with nothing',
          carried({'tankId': 7169, 'setups': {'devices': {'active': 0,
                                                          'layouts': []}}}) == {})

    # The half that the refusal lost. A player who strips a vehicle and
    # retrains its crew in the same minute made one real change and one
    # reduction, and the real one waited for the next unrelated edit.
    both = built(['rammer', 'vents', None], skills=('repair', 'sixthSense'))
    out = changed([both], sent, set([7169]))
    check('a crew change made in the same minute is still sent',
          [r['tankId'] for r in out] == [7169]
          and out[0].get('crew') == both['crew'])
    check('and it carries the equipment that was taken off',
          mounted(out[0]) == mounted(full))
    check('without the record it was read from being touched',
          mounted(both) == set(['rammer', 'vents']))

    # Swapping is a decision and stands, which is the line the subset test
    # draws and the reason it is a subset test.
    swapped = built(['rammer', 'vents', 'optics'])
    check('swapping one device for another is published as it is',
          [mounted(r) for r in changed([swapped], sent, set([7169]))]
          == [set(['rammer', 'vents', 'optics'])])

    # And a store from before this existed holds no slots to put back, so the
    # older refusal is what protects those until `_learn` fills them in.
    older = {7169: {'f': 'whatever', 'd': mounted(full), 'c': crewed(full),
                    'a': None}}
    check('a store that does not say what was on a vehicle still refuses',
          changed([stripped], older, set([7169])) == []
          and restored(stripped, older[7169]) is stripped)


def check_demounting():
    """A vehicle stripped to equip another must not lose its build on the page."""
    from unicum.core.loadouts.rules import changed, fingerprint, mounted

    full = _with_devices(7169, ['rammer', 'vents', 'stabilizer'])
    stripped = _with_devices(7169, ['rammer', 'vents', None])
    swapped = _with_devices(7169, ['rammer', 'vents', 'optics'])
    emptied = _with_devices(7169, [None, None, None])

    check('the devices of a setup are read off the active layout',
          mounted(full) == set(['rammer', 'vents', 'stabilizer']))
    check('an empty slot is not a device', mounted(stripped) == set(['rammer', 'vents']))

    sent = {7169: {'f': fingerprint(full), 'd': mounted(full)}}
    check('a vehicle stripped of one device keeps the build it was played with',
          changed([stripped], sent, set([7169])) == [])
    check('a vehicle stripped bare keeps it too',
          changed([emptied], sent, set([7169])) == [])
    # The point of the subset test: taking away is refused, replacing is not.
    check('swapping one device for another is a decision, and is recorded',
          [r['tankId'] for r in changed([swapped], sent, set([7169]))] == [7169])
    check('adding a device is recorded',
          [r['tankId'] for r in changed(
              [_with_devices(7169, ['rammer', 'vents', 'stabilizer', 'turbo'])],
              sent, set([7169]))] == [7169])

    # A store written before the devices were kept: nothing to compare against,
    # so nothing is protected and the change goes through rather than sticking.
    old = {7169: {'f': 'whatever', 'd': None}}
    check('a vehicle we know nothing about the devices of is still sent',
          [r['tankId'] for r in changed([stripped], old, set([7169]))] == [7169])
