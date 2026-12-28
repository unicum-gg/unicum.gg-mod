# -*- coding: utf-8 -*-
"""The settings store: the file created, validated and saved, a section
registering over it, a rejected upload entry, the res_mods version, and a live
edit reaching the surfaces."""
from __future__ import absolute_import

import json
import os

from checks.common import SAMPLE_PLAYERS, check
from checks.fakes import FakeContact, FakeContactConverter


def check_settings(workdir):
    """settings.json is created, validated and saved; changes are announced."""
    from unicum.core.runtime.session import Session
    from unicum.core.settings import DEFAULTS, Settings, validate
    # The ratings keys, their validation and the legacy migration are the
    # Statistics section's now; it is registered here, and passed to validate,
    # as a client that has the archive has it. The Reader wraps the store with
    # the ratings readers the surfaces ask.
    from unicum.statistics.settings import SECTION as statistics_section
    from unicum.statistics.reading import Reader
    S = (statistics_section,)

    all_defaults = validate({}, S)
    check('anything missing or wrong falls back to its default',
          validate({'maxFlags': 7, 'metric': 'wn9', 'window': 'total',
                    'battle': {'rating': 'yes', 'flags': 'no'}}, S) ==
          dict(all_defaults, window='total'))
    migrated = validate({'metric': 'wn8', 'ratings': True, 'averages': False, 'flags': True,
                         'contacts': True, 'battle': False}, S)
    check('the first settings.json is read surface by surface',
          migrated['metric'] == 'wn8'
          and migrated['stronghold'] == {'flags': True, 'rating': True}
          and migrated['skirmishRoom'] == {'flags': True, 'rating': True, 'average': False}
          # `figures` rides along because the battle surface carries it now;
          # the first settings.json predates it, so it arrives at its default.
          and migrated['battle'] == {'flags': False, 'rating': False, 'average': False,
                                     'figures': 'both'}
          and migrated['contacts']['rating'] is False)
    migrated = validate({'contacts': {'flags': True, 'rating': 'none'},
                         'battle': {'flags': True, 'rating': 'wn7', 'average': True}}, S)
    check('a rating per surface becomes the one rating, shown where one was',
          migrated['metric'] == 'wn7' and migrated['battle']['rating'] is True
          and migrated['contacts']['rating'] is False)

    # An older install's answer about the uploads, read off a REAL file and
    # across the rewrite that normalises it, which is where it used to be
    # lost: the constructor writes the validated values back the first time
    # they differ from the raw ones, and that is what took the flat keys off
    # the disk in 0.12.0 while nothing had carried them anywhere.
    older = os.path.join(workdir, 'settings-older', 'settings.json')
    os.makedirs(os.path.dirname(older))
    with open(older, 'w') as handle:
        handle.write('{"sendReplays": false, "sendLoadouts": true, "metric": "wn8"}')
    before = Settings(Session(generation=0), store=older)
    # The opt-in (2026-12-26) reads an old file into "nothing until you turn
    # it on": its no to the replays survives, its yes to the loadouts does not,
    # and an account that answered battles nowhere sends none.
    check('an old file sends nothing now, its yes no more preserved than its no',
          not before.sends_replays() and not before.sends_loadouts()
          and not before.sends_battles())
    with open(older) as handle:
        written = json.load(handle)
    check('and the answer is on disk once the flat key has gone',
          'sendReplays' not in written
          and written['uploadsBefore'] == {'replays': False})
    check('so the next start reads it back rather than starting afresh',
          not Settings(Session(generation=0), store=older).sends_replays())

    store = os.path.join(workdir, 'settings-check', 'settings.json')
    store_obj = Settings(Session(generation=0), store=store)
    store_obj.add_section(statistics_section)
    settings = Reader(store_obj)
    check('a first start writes the defaults', os.path.isfile(store))
    check('the recent window is labelled as such', settings.label('battle') == '30d WNX')
    check('a surface without a rating has no label', settings.label('contacts') is None)

    # Wargaming's two are career figures: the 30-day choice stands, since it
    # is still what a WN rating uses, and it does not reach these.
    from unicum.core.api.entry import Entry
    settings.update({'metric': 'wtr'})
    check('a career rating is not labelled as 30 days', settings.label('battle') == 'WTR')
    check('and is read over the career, whatever the period says',
          settings.rating(Entry(known=True, ratings={'total': {'wtr': 8740},
                                                     'recent': {'wtr': None}}),
                          'battle') == 8740)
    check('while a WN rating still follows the period',
          settings.window_of('wnx') == 'recent' and settings.window_of('pr') == 'total')
    check('a per-vehicle figure falls back to WNX for a career rating',
          settings.vehicle_metric('battle') == 'wnx')
    settings.update({'metric': 'wn7'})
    check('and keeps a WN rating as it is',
          settings.vehicle_metric('battle') == 'wn7'
          and settings.vehicle_metric('contacts') is None)
    settings.update({'metric': 'wnx'})

    changes = []
    forget = settings.on_change(lambda: changes.append(settings.metric('contacts')))
    settings.update({'metric': 'wn8', 'contacts': {'rating': True}, 'battle': {'rating': False},
                     'window': 'total'})
    check('a change is announced once', changes == ['wn8'])
    # The settings belong to the core and outlive a mod stopped on its own,
    # so a subscriber has to be able to stand down: without this its bound
    # method was held here for the rest of the client's run and called on
    # every setting the reader touched, with the object behind it gone.
    check('and a listener can be taken back', callable(forget))
    check('every surface shows the one rating, or none',
          settings.label('contacts') == 'WN8' and settings.metric('battle') is None)
    check('a surface change leaves the rest of the surface alone', settings['contacts']['flags'])
    check('no rating means no average either', not settings.shows_average('battle'))
    settings.update({'contacts': {'rating': True}})
    check('a change to the same values is not announced', changes == ['wn8'])
    with open(store, 'rb') as handle:
        check('and saved', json.load(handle)['contacts']['rating'] is True)
    # Last, and that is not tidiness: with the listener already taken back,
    # nothing can reach `changes` at all, so the assertion above would hold
    # just as well for a setting that announced itself when it should not.
    forget()
    settings.update({'metric': 'pr'})
    check('and once it is taken back, nothing reaches it', changes == ['wn8'])
    settings.update({'metric': 'wn8'})

    with open(store, 'wb') as handle:
        handle.write('{"metric": "wn8",')
    typo_store = Settings(Session(generation=0), store=store)
    # The section's ratings keys, registered WITHOUT the write `add_section`
    # does: this file does not parse, and the whole point here is that it is
    # left on disk exactly as it is. The store fell back to the defaults on
    # the unreadable file, and the Reader answers the metric off them.
    typo_store._sections = [statistics_section]
    typo_store._values = validate(typo_store._raw if isinstance(typo_store._raw, dict) else {},
                                  typo_store._sections)
    typo = Reader(typo_store)
    with open(store, 'rb') as handle:
        check('a settings.json that does not parse is left as it is', handle.read() == '{"metric": "wn8",')
    check('and the defaults are used meanwhile', typo.metric('battle') == 'wnx')
    settings._check()
    check('a hand edit that does not parse keeps the settings on screen', settings.metric('contacts') == 'wn8')

    settings.update({'enabled': False})
    check('the master switch turns every surface off',
          not settings.shows('contacts') and not settings.shows_flags('battle'))


def check_section_registration_keeps_saved_values(workdir):
    """A mod's saved settings survive the start before its section registers.

    The core builds `Settings` with no section and writes the normalised file,
    and only then do the mods register (products.py). A section's saved keys --
    a scalar such as `roomSort`, or the minimap's one `altOnly` key beside the
    ratings' -- have to survive that write and reach the section, or every such
    setting silently resets at the next start. And an `update` whose write fails
    leaves its value only in memory; registering a section must not then restore
    the stale on-disk value over it. These are the regressions the decouple
    risked, none of which the other checks exercise (they register on a fresh
    store), so they are pinned here.
    """
    import os
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings
    from unicum.skirmish.settings import SECTION as skirmish
    from unicum.statistics.settings import SECTION as statistics
    from unicum.minimap.settings import SECTION as minimap

    store = os.path.join(workdir, 'section-save', 'settings.json')
    os.makedirs(os.path.dirname(store))
    with open(store, 'w') as handle:
        # A player's file, as a build that had these keys wrote it: a scalar the
        # skirmish section owns, the minimap's one nested alt key, and a core
        # switch, read now by a core that knows none of the section keys until
        # the mods register.
        handle.write('{"roomSort": "vehicle", "tankButton": false, '
                     '"altOnly": {"minimap": false}}')
    first = Settings(Session(generation=0), store=store)
    with open(store) as handle:
        on_disk = json.load(handle)
    check('a section scalar survives the first normalising write',
          on_disk.get('roomSort') == 'vehicle')
    check('and a section\'s own nested key survives beside the core dict',
          on_disk.get('altOnly', {}).get('minimap') is False)
    check('while the core still applies its own switch', first['tankButton'] is False)

    first.add_section(statistics)   # claims altOnly's battle keys
    first.add_section(minimap)      # claims altOnly.minimap
    first.add_section(skirmish)     # claims roomSort
    check('the skirmish section reads the saved room order, not its default',
          first['roomSort'] == 'vehicle')
    check('the minimap reads its saved alt key beside the ratings\' own',
          first['altOnly']['minimap'] is False and first['altOnly']['markers'] is False)

    # A file that does not parse is kept, never replaced with defaults, and no
    # listener is told of a reset -- a stale one from an earlier session would
    # act on it (the accounts capture deletes its file).
    broken = os.path.join(workdir, 'section-broken', 'settings.json')
    os.makedirs(os.path.dirname(broken))
    with open(broken, 'wb') as handle:
        handle.write(b'{"roomSort": "vehicle",')
    over_broken = Settings(Session(generation=0), store=broken)
    heard = []
    over_broken.on_change(lambda: heard.append(True))
    over_broken.add_section(skirmish)
    with open(broken, 'rb') as handle:
        check('registering a section over an unparseable file leaves it as it is',
              handle.read() == b'{"roomSort": "vehicle",')
    check('and tells no listener of a reset to defaults', heard == [])
    check('while the section answers from its own default in memory',
          over_broken['roomSort'] == skirmish.defaults()['roomSort'])

    # A setting applied through an update whose write then failed lives only in
    # the effective values; registration must keep it, not restore the file's.
    applied = Settings(Session(generation=0), store=os.path.join(workdir, 'applied.json'))
    applied._write = lambda: None   # every write from here on is a no-op
    applied.update({'enabled': False})
    applied.add_section(skirmish)
    check('a setting applied before a failed write survives registration',
          applied['enabled'] is False)


def check_a_rejected_upload_entry_stays_rejected(workdir):
    """The preserve-unknowns pass must not revive a value the validator dropped.

    `uploads` is a dict the core owns and validates in full: an account whose
    answer is not a dict is dropped -- a hand edit, or a shape no build wrote.
    The pass that carries a not-yet-registered section's own keys across the
    first write runs over every top-level dict; it must leave a core-owned one
    as the validator left it. If it instead restored the rejected scalar,
    `Settings.uploads()` would raise `TypeError` on `kind in answered` and take
    the native page and the uploads with it. Only a dict a section may own a key
    inside (`altOnly`) keeps the nested carry-over.
    """
    from unicum.core.settings.validating import validate
    from unicum.statistics.settings import SECTION as statistics

    values = validate({'uploads': {'7': 1}, 'altOnly': {'minimap': False}})
    check('a non-dict uploads answer the validator dropped is not restored',
          values['uploads'] == {})
    # `kind in answered` is how `Settings.uploads()` reads an account's answer,
    # so what survives here must be a mapping, never the bare scalar that broke it.
    check('and nothing the uploads reader would choke on is left behind',
          all(isinstance(answer, dict) for answer in values['uploads'].values()))
    check('while a shared dict carried whole keeps a not-yet-registered key',
          values['altOnly'] == {'minimap': False})
    # And the nested carry-over this fix kept for `altOnly` is what holds when a
    # section is registered: with Statistics in, `altOnly` is already in `values`
    # with its own keys, so the minimap's key -- whose section is NOT registered
    # here -- can only survive through the `_SHARED_DICTS` branch, not the whole-
    # key one. A regression that drops that branch fails here, not above.
    beside = validate({'altOnly': {'minimap': False}}, (statistics,))
    check('a shared dict keeps a not-yet-registered key beside a registered section',
          beside['altOnly'].get('minimap') is False and 'markers' in beside['altOnly'])


def check_res_mods_version():
    """The newest res_mods folder is picked by version, not by spelling."""
    from unicum.core.config import _version_key
    check('2.10 is newer than 2.9', max(['2.9.0.0', '2.10.0.0', '2.4.0.0'], key=_version_key) == '2.10.0.0')


def check_live_settings(bigworld):
    """Editing settings.json while the mod runs reaches the surfaces.

    Uses the first sample player, whose language check_contacts_redraw
    already resolved.
    """
    from unicum.core.settings import STORE

    def contact_region():
        return FakeContactConverter.makeBaseUserProps(FakeContact(SAMPLE_PLAYERS[0]))['region']

    if not contact_region():
        print('skip no language came back, live settings not checked')
        return
    with open(STORE, 'rb') as handle:
        saved = json.load(handle)
    try:
        _write(STORE, dict(saved, contacts={'flags': False, 'rating': False}))
        bigworld.run_pending()
        check('switching contacts off in settings.json removes their flags',
              contact_region() is None)
        _write(STORE, dict(saved, maxFlags=1))
        bigworld.run_pending()
        check('and back on, with one flag at most',
              contact_region() is not None and contact_region().count('<IMG') == 1)
    finally:
        _write(STORE, saved)
        bigworld.run_pending()


def _write(path, values):
    with open(path, 'wb') as handle:
        json.dump(values, handle)
    # A later mtime than the last check saw, however fast the test runs.
    stamp = os.path.getmtime(path) + 10 + len(json.dumps(values))
    os.utime(path, (stamp, stamp))
