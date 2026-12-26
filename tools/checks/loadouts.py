"""Checks for the loadouts the mod sends: what changes, and what is never sent twice."""

from checks.common import check

#: The account every store in here belongs to, and a second one beside it.
#:
#: Named rather than implied: the file is keyed by account, and a check that
#: did not say whose rows it was writing would be the shape the bug had. The
#: two ids are the ones `_Link` already holds secrets for, so a store and a
#: sign-in in the same check are the same account.
ACCOUNT = '7'
OTHER_ACCOUNT = '9'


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


def check_loadout_store():
    """The file survives a mod that did not write it in this shape."""
    import json
    import os
    import tempfile
    from unicum.core.loadouts import rules
    from unicum.core.loadouts import store as loadouts

    folder = tempfile.mkdtemp()
    path = os.path.join(folder, 'loadouts.json')
    store, loadouts.STORE = loadouts.STORE, path
    try:
        check('no file means nothing was ever sent', loadouts.load_sent(ACCOUNT) == {})
        # A store from before this was keyed by account. Its rows name
        # nobody, so they are not attributed to whoever is signed in: the
        # price is one full upload per account, once, and the alternative is
        # reading another account's build as this one's.
        with open(path, 'wb') as handle:
            json.dump({'sent': {'7169': 'oldfingerprint'}}, handle)
        check("a store written for the install is not read as an account's",
              loadouts.load_sent(ACCOUNT) == {})
        # Per account, which a flat file could not say. Two linked accounts
        # on one client can own the same tank, and `restored` would have put
        # one account's devices into the other's upload.
        slots = {'devices': {'at': 0, 'optDevices': ['rammer', None, None],
                             'boosters': []},
                 'ammo': {'at': 0, 'consumables': []}}
        loadouts.save_sent(OTHER_ACCOUNT,
                           {7169: {'f': 'theirs', 'd': set(['rammer']), 'c': 5,
                                   'a': slots}})
        check("one account does not read another account's fleet",
              loadouts.load_sent(ACCOUNT) == {})
        check('and the other account reads its own',
              loadouts.load_sent(OTHER_ACCOUNT).get(7169, {}).get('f') == 'theirs')
        loadouts.save_sent(ACCOUNT, {7169: {'f': 'abc', 'd': set(['rammer']),
                                            'c': 5, 'a': slots}})
        check('what a sweep saves comes back as it went in',
              loadouts.load_sent(ACCOUNT) == {7169: {'f': 'abc', 'd': set(['rammer']),
                                              'c': 5, 'a': slots}})
        check('without touching the account beside it',
              loadouts.load_sent(OTHER_ACCOUNT).get(7169, {}).get('f') == 'theirs')
        # One fact, one answer. Written as [] a missing set came back as an
        # empty one, which reads as "we know it carried nothing" and stops
        # `demounted` protecting that vehicle, while `restored` still reads
        # the same entry as unknown.
        loadouts.save_sent(ACCOUNT, {7169: {'f': 'abc', 'd': None, 'c': None,
                                            'a': None}})
        check('and what is not known stays unknown across a save',
              loadouts.load_sent(ACCOUNT) == {7169: {'f': 'abc', 'd': None,
                                                     'c': None, 'a': None}})
        # A hand edit, a half-written file, a build from the future. The
        # slots are asked for a group and a setup index, and a string
        # answers neither; the raise would come out of a sweep running
        # inside a callback, where it leaves the uploader busy and silent
        # for the rest of the session. Checked where the file is read,
        # which is the only place the shape is not ours.
        with open(path, 'wb') as handle:
            json.dump({'sent': {ACCOUNT: {'7169': {'f': 'abc', 'a': 'rammer'}}}},
                      handle)
        check('a store entry of the wrong shape is read as unknown',
              loadouts.load_sent(ACCOUNT) == {7169: {'f': 'abc', 'd': None,
                                                     'c': None, 'a': None}})
        # A network answer outlives the generation that sent it, so a reload
        # can hand the serialiser the shape the PREVIOUS build kept in memory.
        # Raising there runs inside a fetch callback: it loses the whole store
        # and reports an error the player can do nothing about. Seen live.
        loadouts.save_sent(ACCOUNT, {7169: 'a bare fingerprint from before the reload'})
        back = loadouts.load_sent(ACCOUNT)
        check('a store handed the shape an older generation held is still written',
              back[7169]['f'] == 'a bare fingerprint from before the reload')
        # What matters is not which empty it round-trips to but what that
        # empty means: nothing is known about the devices, so nothing is
        # protected, and the vehicle is recorded again on its next change.
        check('and the vehicle it names is simply unprotected until it changes',
              not rules.demounted(_with_devices(7169, ['rammer']), back[7169]))
        check('unprotected against a crew that left, too',
              not rules.uncrewed({'tankId': 7169, 'crew': []}, back[7169]))

        # A withdrawal has to survive both a failed request and a closed game,
        # so it lives in the same file and must not be written over by the
        # fingerprints, nor they by it.
        check('nothing is owed to a player who never asked',
              loadouts.load_withdrawals() == set())
        loadouts.save_withdrawal('7', True)
        check('an unticked box is remembered, under the account that unticked it',
              loadouts.load_withdrawals() == set(['7']))
        loadouts.save_sent(ACCOUNT, {7169: {'f': 'abc', 'd': set(), 'c': 5}})
        check('and survives a sweep saving over the same file',
              loadouts.load_withdrawals() == set(['7']))
        loadouts.save_withdrawal('9', True)
        check('a second account asking is a second request, not the same one',
              loadouts.load_withdrawals() == set(['7', '9']))
        loadouts.save_withdrawal('7', False)
        check('and a server that confirmed one clears only that one',
              loadouts.load_withdrawals() == set(['9']))
        loadouts.save_withdrawal('9', False)
        check('until the server confirms it', loadouts.load_withdrawals() == set())
        loadouts.save_withdrawal(None, True)
        check('a withdrawal with no account on it is not written at all',
              loadouts.load_withdrawals() == set())
        check('which leaves the fingerprints alone',
              loadouts.load_sent(ACCOUNT) == {7169: {'f': 'abc', 'd': set(), 'c': 5,
                                              'a': None}})
    finally:
        loadouts.STORE = store


def _with_devices(tank, names, extra=None, boosters=(), consumables=()):
    """A record carrying these slots in its active setups.

    Two setup groups, as the client has them and as the site reads them: the
    devices and directives of one, the consumables of the other.
    """
    record = {
        'tankId': tank,
        'setups': {'devices': {'active': 0, 'layouts': [{'optDevices': list(names),
                                                         'boosters': list(boosters)}]},
                   'ammo': {'active': 0, 'layouts': [{'shells': [],
                                                      'consumables': list(consumables)}]}},
    }
    if extra:
        record.update(extra)
    return record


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


def _with_crew(tank, count, skill='repair'):
    """A record whose crew has this many members."""
    return {'tankId': tank,
            'crew': [{'role': 'commander', 'skills': [skill]} for _ in range(count)]}


class _Tankman(object):
    """Just enough of a tankman for the reader: a role, perks, and whether he is gone."""

    def __init__(self, role, skills, dismissed=False):
        self.role = role
        self.skills = [type('S', (object,), {'name': name})() for name in skills]
        self.bonusSkills = {}
        self.isDismissed = dismissed


class _CrewVehicle(object):
    """A vehicle with some seats filled and a crew that last fought it."""

    def __init__(self, roles, seated, last=None):
        self.crew = list(enumerate(seated))
        self.lastCrew = list(range(len(last or ())))
        self.descriptor = type('D', (object,), {
            'type': type('T', (object,), {'crewRoles': roles})()})()
        self._last = list(last or ())

    def cache(self):
        """The inventory `_returning` looks the last crew up in."""
        holder = self._last
        return type('I', (object,), {
            'getTankman': staticmethod(
                lambda invID: holder[invID] if invID < len(holder) else None)})()


def check_crew_from_last_battle():
    """A crew off driving another vehicle still describes the one it left."""
    from unicum.core.loadouts.reading import _crew

    roles = (('commander',), ('gunner',), ('driver',))
    away = [_Tankman('commander', ['brotherhood']),
            _Tankman('gunner', ['deadeye']),
            _Tankman('driver', ['smooth_driving'])]

    seated = _CrewVehicle(roles, [_Tankman('commander', ['repair']), None, None], away)
    read = _crew(seated, seated.cache())
    check('whoever is actually sitting there wins over the last crew',
          read[0] == {'role': 'commander', 'skills': ['repair']})
    check('and the empty seats are filled from the crew that last fought it',
          [member['skills'] for member in read[1:]] == [['deadeye'], ['smooth_driving']])

    # The case the player described: the whole crew is in another vehicle.
    empty = _CrewVehicle(roles, [None, None, None], away)
    check('a vehicle whose whole crew left is read as it is played',
          [member['role'] for member in _crew(empty, empty.cache())]
          == ['commander', 'gunner', 'driver'])

    # A crew the player disbanded is genuinely absent, and saying so is the point.
    dismissed = _CrewVehicle(roles, [None, None, None],
                             [_Tankman('commander', ['brotherhood'], dismissed=True)])
    check('a dismissed crew is not brought back', _crew(dismissed, dismissed.cache()) == [])

    # Nothing to return from: the vehicle has never been to battle.
    fresh = _CrewVehicle(roles, [None, None, None])
    check('and a vehicle that never fought has no last crew to read',
          _crew(fresh, fresh.cache()) == [])


def check_crew_away():
    """One crew driving several vehicles must not empty the ones it left."""
    from unicum.core.loadouts.rules import crewed, fingerprint
    from unicum.core.loadouts.rules import changed, uncrewed

    full = _with_crew(7169, 5)
    gone = _with_crew(7169, 0)
    partial = _with_crew(7169, 2)
    retrained = _with_crew(7169, 5, skill='brotherhood')

    check('a record knows how many seats it has somebody in', crewed(full) == 5)
    check('and an absent crew is none of them', crewed(gone) == 0)

    sent = {7169: {'f': fingerprint(full), 'd': None, 'c': crewed(full)}}
    check('a vehicle whose crew went to drive another keeps the one it is played with',
          changed([gone], sent, set([7169])) == [])
    check('so does one the crew only partly left',
          changed([partial], sent, set([7169])) == [])
    # The point of the count: losing members is refused, changing them is not.
    check('a crew taught different perks is a decision, and is recorded',
          [r['tankId'] for r in changed([retrained], sent, set([7169]))] == [7169])
    check('so is a seat that was empty and is now filled',
          [r['tankId'] for r in changed([_with_crew(7169, 6)], sent, set([7169]))] == [7169])
    check('and the rule says nothing about a vehicle we never recorded a crew for',
          not uncrewed(gone, {'f': 'whatever', 'd': None, 'c': None}))


class _Recorder(object):
    """A session that writes down what was asked of it and answers on command.

    Deliberately not the fake client's own session: that one performs real
    HTTP, and the request under test here deletes a player's rows.
    """

    def __init__(self):
        self.calls = []
        self.answer = None

    def callback(self, delay, func):
        func()

    def subscribe(self, *args):
        pass

    def fetch(self, url, callback, headers=None, timeout=10.0, method='GET', post_data=''):
        self.calls.append((url, method))
        if self.answer is not None:
            callback(self.answer)


class _Link(object):
    """The account signed in and the secret that belongs to it, together.

    `GameLink` hands both back in one call so they cannot name two different
    accounts, which is the defect Wargaming's review refused three times. A
    double that let them disagree would let a check pass on a mod that still
    does.
    """

    def __init__(self, account='7'):
        self.signed_in = account
        self._secrets = {'7': 'a-linked-client', '9': 'another-linked-client'}

    @property
    def secret(self):
        return self._secrets.get(self.signed_in)

    def credential(self):
        return self.signed_in, self._secrets.get(self.signed_in)

    def sign_in(self, account):
        self.signed_in = account


class _Switch(object):
    """Settings reduced to the one box this is about, and who is signed in.

    The account matters as much as the box since 2026-12-10: a withdrawal is
    owed by one account, and `sign_in` is how a check switches account the way
    a player does.
    """

    def __init__(self, on=True, account='7', uploads=None):
        self.on = on
        self.listeners = []
        self.signed_in = account
        self.uploads = uploads if uploads is not None else {}

    def sends_loadouts(self):
        return self.on

    def account(self):
        return self.signed_in

    def sign_in(self, account):
        self.signed_in = account

    def __getitem__(self, key):
        if key == 'uploads':
            return self.uploads
        raise KeyError(key)

    def on_change(self, listener):
        self.listeners.append(listener)

    def set(self, on):
        self.on = on
        for listener in self.listeners:
            listener()


def check_withdrawal_survives_a_switch_mid_delay():
    """The gap between asking for the retry and making it, which was the refusal.

    Wargaming refused 0.14.4 over this: "a delayed loadout withdrawal can run
    under a different account after a switch. Please keep each retry tied to
    the account that requested it, and send it only if that same account is
    still linked and its withdrawal is still pending."

    The retry IS delayed: `_owe_withdrawal` runs at the garage and hands the
    request to a callback seconds later. The check drives that gap by hand.
    """
    import os
    import shutil
    import tempfile
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.uploader import Uploader

    folder = tempfile.mkdtemp()
    store, loadouts.STORE = loadouts.STORE, os.path.join(folder, 'loadouts.json')
    try:
        session, switch, link = _Recorder(), _Switch(on=True, account='7'), _Link('7')
        session.answer = type('R', (object,), {'responseCode': 200, 'body': '{}'})()
        uploader = Uploader(session, switch, link)
        loadouts.save_withdrawal('7', True)

        # The switch happens between the two, which is the whole point.
        switch.sign_in('9')
        link.sign_in('9')
        before = len(session.calls)
        uploader._withdraw()
        check('the retry made after a switch asks nothing of the server',
              len([c for c in session.calls[before:] if c[1] == 'DELETE']) == 0)
        check('and the account that asked is still owed it',
              loadouts.load_withdrawals() == set(['7']))

        # And a link that is not that account's cannot carry it either.
        switch.sign_in('7')
        link.sign_in(None)
        before = len(session.calls)
        uploader._withdraw()
        check('with no link signed in, nothing is sent',
              len([c for c in session.calls[before:] if c[1] == 'DELETE']) == 0)

        switch.sign_in('7')
        link.sign_in('7')
        uploader._withdraw()
        check('the account that asked, back with its own link, is served',
              loadouts.load_withdrawals() == set())
    finally:
        loadouts.STORE = store
        shutil.rmtree(folder, ignore_errors=True)


def check_withdrawal_is_cancelled_by_ticking_back():
    """Changing their mind before it goes out takes the request back.

    Unticking writes a request that outlives the session; ticking the box back
    on said nothing, so the next garage deleted the page the player had just
    asked to keep.
    """
    import os
    import shutil
    import tempfile
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.uploader import Uploader

    folder = tempfile.mkdtemp()
    store, loadouts.STORE = loadouts.STORE, os.path.join(folder, 'loadouts.json')
    try:
        session, switch, link = _Recorder(), _Switch(on=True, account='7'), _Link('7')
        session.answer = type('R', (object,), {'responseCode': 502, 'body': ''})()
        uploader = Uploader(session, switch, link)
        switch.set(False)
        check('unticking owes the request', loadouts.load_withdrawals() == set(['7']))
        switch.set(True)
        check('ticking it back on before it goes out takes it back',
              loadouts.load_withdrawals() == set())
        before = len(session.calls)
        uploader._owe_withdrawal()
        check('so the next garage asks the server for nothing',
              len([c for c in session.calls[before:] if c[1] == 'DELETE']) == 0)
    finally:
        loadouts.STORE = store
        shutil.rmtree(folder, ignore_errors=True)


def check_withdrawal_is_per_account():
    """A withdrawal one account asked for is never delivered for another.

    The defect this stands guard over, refused by Wargaming's review on
    2026-12-10: "a pending request to remove one account's shared loadouts can
    be retried under another account after switching. Please save each pending
    withdrawal against the account that requested it, retry it only with that
    account's link, and clear only that account's request when it succeeds."

    It was true, and it had two halves, both of them this file's fault: the
    request was one flag for the whole install, and every garage retried it
    with whatever link was signed in. So signing in as somebody else deleted
    THEIR published loadouts, and marked the request that was really owed as
    done. Driven here account by account, the way a player switches.
    """
    import os
    import shutil
    import tempfile
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.uploader import Uploader

    folder = tempfile.mkdtemp()
    store, loadouts.STORE = loadouts.STORE, os.path.join(folder, 'loadouts.json')
    try:
        session = _Recorder()
        switch = _Switch(on=True, account='7', uploads={'7': {'loadouts': True}})
        link = _Link('7')
        uploader = Uploader(session, switch, link)
        uploader._sent = {7169: {'f': 'abc', 'd': set(), 'c': 5}}
        loadouts.save_sent(ACCOUNT, uploader._sent)

        # Account 7 unticks, and the network refuses: the request is owed.
        session.answer = type('R', (object,), {'responseCode': 502, 'body': ''})()
        switch.set(False)
        check('the account that unticked the box is the one that owes it',
              loadouts.load_withdrawals() == set(['7']))

        # The player signs out and in as somebody else. This is the moment
        # the reviewer described.
        switch.sign_in('9')
        link.sign_in('9')
        session.answer = type('R', (object,), {'responseCode': 200, 'body': '{}'})()
        before = len(session.calls)
        uploader._on_garage()
        check('another account signing in sends no DELETE at all',
              len([c for c in session.calls[before:] if c[1] == 'DELETE']) == 0)
        check('and the request stays owed by the account that made it',
              loadouts.load_withdrawals() == set(['7']))
        check('whose published loadouts are therefore still there to delete',
              loadouts.load_sent(ACCOUNT) != {})

        # Account 9 unticking is its own request, not the same one. Refused
        # again, so both are owed at once and neither can stand in for the
        # other.
        session.answer = type('R', (object,), {'responseCode': 502, 'body': ''})()
        switch.on = True
        # Account 9 arrives with its box on, which is what the mod notes the
        # first time it sees an account; the untick after that is a change.
        uploader._sharing['9'] = True
        switch.set(False)
        check('a second account unticking owes a second request',
              loadouts.load_withdrawals() == set(['7', '9']))
        session.answer = type('R', (object,), {'responseCode': 200, 'body': '{}'})()

        # Back as 7, and this time it lands: only 7 is cleared.
        switch.sign_in('7')
        link.sign_in('7')
        uploader._withdraw()
        check('the account that comes back has its request delivered',
              '7' not in loadouts.load_withdrawals())
        check('and the other account is still owed its own',
              loadouts.load_withdrawals() == set(['9']))
    finally:
        loadouts.STORE = store
        shutil.rmtree(folder, ignore_errors=True)


def check_legacy_withdrawal_is_never_guessed_at():
    """The install-wide flag older builds wrote is acted on for nobody.

    It names no account. Attributing it to the one account whose loadout box
    is off was refused by Wargaming on 2026-12-10: "For old requests without
    an account, ask the player to confirm again instead of inferring the owner
    from a sharing setting." The box says this account shares no more; it does
    not say this account asked for what it already shared to be deleted.

    So the flag is left exactly where it is, and nothing is owed because of
    it. Asking the player is what can settle it, and this build does not ask.
    """
    import os
    import shutil
    import tempfile
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.uploader import Uploader

    store = loadouts.STORE
    folders = []
    try:
        for uploads in ({'9': {'loadouts': False}},
                        {'7': {'loadouts': False}, '9': {'loadouts': False}},
                        {}):
            folder = tempfile.mkdtemp()
            folders.append(folder)
            loadouts.STORE = os.path.join(folder, 'loadouts.json')
            loadouts._write_store({'withdraw': True})
            Uploader(_Recorder(), _Switch(on=True, uploads=uploads), _Link('7'))
            check('an old withdrawal is owed by nobody, whoever has the box off',
                  loadouts.load_withdrawals() == set())
            check('and it is left on disk rather than quietly thrown away',
                  loadouts.load_legacy_withdraw())
    finally:
        loadouts.STORE = store
        for folder in folders:
            shutil.rmtree(folder, ignore_errors=True)


def check_loadouts_stop_mid_sweep():
    """Unticking the box stops the batches that had not gone yet.

    The same defect the replay upload was refused for on 2026-12-10, on the
    other upload and over a longer window: a fleet goes out in batches of
    fifty, each started by the answer to the one before, and the box was read
    once when the sweep began. `uploader.py` has always treated unticking as a
    withdrawal and asked the server to forget the account, which made it
    worse rather than better -- the batches still in hand carried on arriving
    AFTER that request, refilling what it had just emptied.

    The batch size is cut to one for the length of the check, so three
    vehicles are three batches instead of a hundred and fifty.
    """
    # The client is in the garage here: `helpers.isPlayerAccount` is shared
    # between checks through sys.modules, and an upload refuses to continue
    # into a battle (`runtime/lobby.in_the_lobby`).
    import sys, types as _modules
    _helpers = sys.modules.get('helpers') or _modules.ModuleType('helpers')
    sys.modules['helpers'] = _helpers
    _helpers.isPlayerAccount = lambda: True
    import os
    import shutil
    import tempfile
    from unicum.core.loadouts import sending
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.uploader import Uploader

    folder = tempfile.mkdtemp()
    store, loadouts.STORE = loadouts.STORE, os.path.join(folder, 'loadouts.json')
    held_batch = sending._BATCH
    try:
        sending._BATCH = 1
        session, switch = _Recorder(), _Switch(on=True)
        session.answer = type('R', (object,), {'responseCode': 200, 'body': '{}'})()
        link = _Link()
        uploader = Uploader(session, switch, link)
        uploader._sent = {}
        fleet = [_with_crew(tank, 3) for tank in (7169, 7170, 7171)]
        uploader._post(fleet, [])
        check('a fleet bigger than one batch goes out in several',
              len([call for call in session.calls if call[1] == 'POST']) == 3)

        # And now the moment: the box goes off between two batches. The
        # recorder answers each request as it is made, so unticking has to be
        # done from inside the answer to the first.
        session, switch = _Recorder(), _Switch(on=True)
        link = _Link()
        uploader = Uploader(session, switch, link)
        uploader._sent = {}
        answer = type('R', (object,), {'responseCode': 200, 'body': '{}'})()

        posts = []

        def answering(url, callback, headers=None, timeout=10.0, method='GET', post_data=''):
            session.calls.append((url, method))
            if method == 'POST':
                posts.append(url)
                if len(posts) == 1:
                    switch.set(False)
            callback(answer)

        session.fetch = answering
        uploader._post([_with_crew(tank, 3) for tank in (7169, 7170, 7171)], [])
        check('unticking it stops the batches that had not gone yet',
              len(posts) == 1)
        check('and the withdrawal it asks for is the last word, not the first',
              [call[1] for call in session.calls] == ['POST', 'DELETE'])
        check('the sweep ends rather than holding the next one out',
              uploader._busy is False)
    finally:
        sending._BATCH = held_batch
        loadouts.STORE = store
        shutil.rmtree(folder, ignore_errors=True)


def check_withdrawal():
    """Unticking the box has to take the player off the site, not freeze them there."""
    import os
    import tempfile
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.uploader import Uploader

    folder = tempfile.mkdtemp()
    store, loadouts.STORE = loadouts.STORE, os.path.join(folder, 'loadouts.json')
    try:
        session, switch = _Recorder(), _Switch(on=True)
        link = _Link()
        uploader = Uploader(session, switch, link)
        uploader._sent = {7169: {'f': 'abc', 'd': set(), 'c': 5}}
        loadouts.save_sent(ACCOUNT, uploader._sent)

        switch.set(True)
        check('a setting that did not change asks for nothing', session.calls == [])

        # Refused: the rows are still published, so the ask must survive.
        session.answer = type('R', (object,), {'responseCode': 502, 'body': ''})()
        switch.set(False)
        check('unticking the box asks the server to forget the account',
              len(session.calls) == 1 and session.calls[0][1] == 'DELETE')
        check('and it is the loadouts endpoint it asks',
              session.calls[0][0].endswith('/api/game/loadouts'))
        check('a refusal leaves the withdrawal owed',
              loadouts.load_withdrawals() == set(['7']))
        check('and leaves the fingerprints alone, so nothing is silently re-sent',
              loadouts.load_sent(ACCOUNT) != {})

        # The retry, as a new garage would make it, and this time it lands.
        session.answer = type('R', (object,), {'responseCode': 200, 'body': '{}'})()
        uploader._withdraw()
        check('a confirmed withdrawal is no longer owed',
              loadouts.load_withdrawals() == set())
        check('and the fingerprints go with it', loadouts.load_sent(ACCOUNT) == {})
        check('so that re-ticking the box uploads the carousel afresh',
              uploader._sent == {} and uploader._held is None)

        # Ticking it back on is not a second withdrawal.
        before = len(session.calls)
        switch.set(True)
        check('ticking the box back on asks the server for nothing',
              len(session.calls) == before)
    finally:
        loadouts.STORE = store


def check_loadout_setting():
    import os
    import tempfile
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings, validate

    # The box is back since 2026-12-09, one entry per Wargaming account under
    # `uploads`, and it stops the sending rather than hiding the page. The
    # site's own Hide my loadouts from my page is the other question and
    # keeps them counting; these assertions hold the two apart.
    check('the switch is kept per account, not per install',
          validate({})['uploads'] == {}
          and validate({'uploads': {'7': {'loadouts': False}}})['uploads']
          == {'7': {'loadouts': False}})
    # The flat key the builds up to 0.11.1 wrote names no account, and that
    # was taken as reason to drop it until 2026-12-10, so a player who had
    # turned sharing off found it on again after updating. Wargaming's review
    # refused the release over it. The answer is kept apart from `uploads`,
    # whose keys are account ids, and holds the kind off for every account
    # that has not answered for itself.
    check('and the flat key an older build wrote is still read as a refusal',
          'sendLoadouts' not in validate({'sendLoadouts': False})
          and validate({'sendLoadouts': False})['uploads'] == {}
          and validate({'sendLoadouts': False})['uploadsBefore'] == {'loadouts': False})
    settings = Settings(Session(generation=0),
                        store=os.path.join(tempfile.mkdtemp(), 'settings.json'))
    check('a fresh install sends nothing until the player turns it on',
          not settings.sends_loadouts())
    settings.account = lambda: '7'
    settings.update({'uploads': {'7': {'loadouts': True}}})
    check('an account that turned the loadouts on sends them',
          settings.sends_loadouts())
    settings.update({'enabled': False})
    check('and the mod turned off still sends them, because that switch is '
          'about what it draws', settings.sends_loadouts())
    settings.update({'uploads': {'7': {'loadouts': False}}})
    check('turning the loadouts back off stops them',
          not settings.uploads('7')['loadouts'])
    check('and the battles and replays it never turned on stay off',
          not settings.uploads('7')['battles'] and not settings.uploads('7')['replays'])
    check('and another account that has not opted in sends none',
          not settings.uploads('8')['loadouts'])


class _Vehicle(object):
    """A garage vehicle, as `fleet_garage` reads one."""

    def __init__(self, intCD, **flags):
        self.intCD = intCD
        for name, value in flags.items():
            setattr(self, name, value)


class _Items(object):
    """The client's item cache, holding one inventory."""

    def __init__(self, vehicles):
        self._vehicles = vehicles

    def getVehicles(self, criteria=None):
        return dict((vehicle.intCD, vehicle) for vehicle in self._vehicles)


def check_garage_statement():
    """The inventory as a statement: what counts as owned, and when it is sent.

    This exists because Wargaming cannot answer the question at all. A vehicle
    bought and never taken into a battle has no stats record, so it has no row
    in `wot/tanks/stats` and no token makes one appear. Measured on one
    account: 80 vehicles out of about 206, and they are the collection pieces.
    The client knows them and nothing else does.
    """
    import os
    import tempfile
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.reading import fleet_garage

    held = _Vehicle(7169)
    rented = _Vehicle(7170, isRented=True)
    event = _Vehicle(1311569, isOnlyForEventBattles=True)
    hunter = _Vehicle(1331969, isOnlyForBattleRoyaleBattles=True)
    training = _Vehicle(1343521, isOnlyForMapsTrainingBattles=True)
    globalmap = _Vehicle(1344081, isOnlyForClanWarsBattles=True)
    observer = _Vehicle(1345089, isObserver=True)

    garage = fleet_garage(_Items([held, rented, event, hunter, training,
                                  globalmap, observer]))
    check('only what the player really owns is stated', garage == [7169])

    # Frontline is played in the player's own tier 8 vehicles, so the flag
    # marks a mode a vehicle may enter, not a vehicle the mode lent out. A
    # rented one is caught by `isRented` instead.
    epic = _Vehicle(7171, isOnlyForEpicBattles=True)
    check('a vehicle merely allowed into a mode is still owned',
          fleet_garage(_Items([epic])) == [7171])

    # A property that raises is a client change, not an answer: the vehicle is
    # kept, because this list decides what to leave OUT and a failure here
    # must never silently empty a garage.
    class _Broken(object):
        intCD = 7172

        @property
        def isRented(self):
            raise RuntimeError('a client patch moved this')

    check('a flag that cannot be read keeps the vehicle',
          fleet_garage(_Items([_Broken()])) == [7172])
    check('sorted, so the same garage hashes the same',
          fleet_garage(_Items([_Vehicle(99), _Vehicle(7), _Vehicle(50)]))
          == [7, 50, 99])

    folder = tempfile.mkdtemp()
    store, loadouts.STORE = loadouts.STORE, os.path.join(folder, 'loadouts.json')
    try:
        check('nothing has been accepted yet', loadouts.load_garage_hash() is None)
        loadouts.save_garage_hash(loadouts.garage_hash([7169, 7170]))
        check('an unchanged garage costs no request',
              loadouts.garage_hash([7169, 7170]) == loadouts.load_garage_hash())
        check('and the order it is read in does not make it changed',
              loadouts.garage_hash([7170, 7169]) == loadouts.load_garage_hash())
        check('a purchase makes it worth sending',
              loadouts.garage_hash([7169, 7170, 7171]) != loadouts.load_garage_hash())
        check('a sale too',
              loadouts.garage_hash([7169]) != loadouts.load_garage_hash())
    finally:
        loadouts.STORE = store


def check_a_vehicle_going_to_battle_stripped():
    """The one sender that could still publish a vehicle with nothing on it.

    `_on_battle` exists because a vehicle entering a battle is the moment a
    loadout is worth sending on its own. It used to send the selected vehicle
    whatever the rules said, which was the whole of the bypass this change
    removes -- and removing it is not the same as the repair covering it: the
    repair is a no-op where the store does not say what was on the vehicle,
    and that is exactly where the bypass did its damage, because what goes
    out becomes the new baseline. A player who strips a tank and takes it out
    anyway lost the build for good, on the one path `_learn` cannot reach.
    """
    import os
    import tempfile
    from unicum.core.loadouts import rules, uploader as uploading
    from unicum.core.loadouts import store as loadouts
    from unicum.core.loadouts.uploader import Uploader

    folder = tempfile.mkdtemp()
    store, loadouts.STORE = loadouts.STORE, os.path.join(folder, 'loadouts.json')
    held_loadout = uploading.loadout
    try:
        full = _with_devices(7169, ['rammer', 'vents', 'stabilizer'],
                             extra={'crew': [{'role': 'commander',
                                              'skills': ['repair']}]})
        stripped = _with_devices(7169, ['rammer', None, None],
                                 extra={'crew': [{'role': 'commander',
                                                  'skills': ['repair']}]})
        session, switch, link = _Recorder(), _Switch(on=True, account=ACCOUNT), _Link(ACCOUNT)
        session.answer = type('R', (object,), {'responseCode': 200, 'body': '{}'})()
        uploader = Uploader(session, switch, link)
        # The garage and the selected vehicle, which this check is not about:
        # `_wanted` asks the client whether a player is signed in and the
        # stand-ins have no answer, so without this the method returns at its
        # first line and every assertion below passes for that reason.
        uploader._wanted = lambda: True
        uploader._selected = lambda: object()
        uploading.loadout = lambda vehicle, items=None: stripped

        # A store that knows the vehicle but not what was on it, which is
        # every store written before the slots were kept and the first sweep
        # after it.
        uploader._sent = {7169: {'f': 'a fingerprint from an older build',
                                 'd': rules.mounted(full),
                                 'c': rules.crewed(full), 'a': None}}
        uploader._on_battle()
        check('a stripped vehicle with no build in the store sends nothing',
              session.calls == [])
        check('and the build it was played with is still in the store',
              uploader._sent[7169]['d'] == rules.mounted(full))

        # And with the slots in hand, the same departure sends the build back.
        uploader._sent[7169]['a'] = rules.carried(full)
        uploader._on_battle()
        check('once the store says what was on it, the build goes out instead',
              [method for _, method in session.calls] == ['POST'])
        check('and what the store holds is the build, not the bare vehicle',
              uploader._sent[7169]['d'] == rules.mounted(full))
    finally:
        uploading.loadout = held_loadout
        loadouts.STORE = store
