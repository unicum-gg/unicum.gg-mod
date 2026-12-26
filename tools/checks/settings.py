"""Checks for the settings: the file, the window's translation, and a live change."""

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


def check_settings_preview(workdir):
    """The sample battle row the window draws, so a choice can be seen at all.

    The point of the preview is that it is not a second drawing: it runs the
    same badges the battle runs. So the checks are about what it asks for,
    not about what comes out -- the shape of a badge is checked where badges
    are checked.
    """
    import tempfile

    from unicum.core.runtime.session import Session
    from unicum.core.settings import METRICS, Settings, validate
    from unicum.core.settings.validating import _merge
    from unicum.core.settings_window.codec import from_window
    # The preview, its rows and the ratings readers are the Statistics mod's
    # now: `preview.lines` draws from a Reader over the store, and the two row
    # helpers moved from the core page to the section's `settings_rows`.
    from unicum.statistics import preview
    from unicum.statistics.settings import SECTION as statistics_section
    from unicum.statistics.settings_rows import preview_rows
    from unicum.statistics.reading import Reader

    from checks.extras import _VehicleScales, _badges

    S = (statistics_section,)

    def preview_lines(drawing):
        return preview_rows(drawing, 'battle')

    def surface_preview_lines(drawing, surface):
        return preview_rows(drawing, surface)

    badges = _badges(tempfile.mkdtemp(), _VehicleScales())

    class Textures(object):
        """Stands in for the flag cache: one tag per country, up to the limit."""

        def markup(self, entry, limit=None):
            codes = entry.flags[:limit] if limit else []
            return u''.join(u'<IMG src="%s.png"/>' % code for code in codes)

    store_obj = Settings(Session(generation=0), store=os.path.join(workdir, 'preview.json'))
    store_obj.add_section(statistics_section)
    settings = Reader(store_obj)
    textures = Textures()

    settings.update({'battle': {'figures': 'career', 'rating': True, 'flags': True}})
    lines = preview.lines(badges, textures, settings)
    check('the career choice previews one row, with no caption to disambiguate',
          len(lines) == 1 and lines[0][0] == u'' and u'<IMG' in lines[0][1])

    settings.update({'battle': {'figures': 'both'}})
    both = preview.lines(badges, textures, settings)
    check('asking for both previews the resting row and the one Alt swaps to',
          len(both) == 2 and [row[0] for row in both] == [u'at rest', u'with Alt']
          and both[0][1] != both[1][1])

    settings.update({'battle': {'figures': 'tank'}})
    tank = preview.lines(badges, textures, settings)
    check('and the tank choice previews the tank row alone',
          len(tank) == 1 and tank[0][1] == both[1][1])

    # The flags are the one part a reader can turn off on its own, so it is
    # the one that proves the preview reads the live settings rather than a
    # snapshot taken when the window opened.
    settings.update({'battle': {'flags': False}})
    check('turning the flags off takes them out of the preview too',
          u'<IMG src="PL.png"/>' not in preview.lines(badges, textures, settings)[0][1])

    # ----------------------------------------- each pill carries its name
    settings.update({'battle': {'flags': True, 'rating': True, 'figures': 'both'},
                     'metric': 'wnx', 'window': 'recent',
                     # The 30-day win rate, because the scale this check
                     # stands up gives no band under 56 and the career one
                     # is 54.6: a badge with no band is not drawn at all.
                     'winrate': 'recent', 'battles': 'total'})
    from unicum.core import badge_png

    named = preview.lines(badges, textures, settings)[0][1]
    check('each badge carries what it is, in the badge and not beside it',
          u'.wnx' in named and u'.wr' in named and u'.btl' in named)
    # One piece of text on the row and one only: the name the badges hang
    # off. A caption anywhere else would mean a chip drawn beside its badge
    # instead of into it, which is what this whole shape replaced.
    check('and the only text on the row is the name it decorates',
          named.count(u'<font') == 1 and u'>Player<' in named
          and named.index(u'<font') == 0)
    # The chip has been redesigned three times and kept its file name the
    # first two, which left every badge already on disk being served at the
    # new one's width. The drawing is in the name now: its size, and the
    # corner it is rounded with, the third redesign being the day it
    # stopped being square.
    chip_w, chip_h = badge_png._chip_size(u'WNX 30D')
    check('and its file name says what chip drew it, size and corner',
          u'.wnx-30d%dx%dc%d.' % (chip_w, chip_h, badge_png.corner_width()) in named)
    check('the chip names the period too, each figure carrying its own',
          u'.wnx-30d' in named and u'.wr-30d' in named and u'.btl-all' in named)

    # The chip hangs off the corner rather than sitting inside it, which is
    # what keeps the figure's last digit readable. To the right only: these
    # images sit inline among plain badges and flags, and Scaleform lines an
    # inline image up by its bottom edge, so one pixel of extra height would
    # lift its badge off the line the row shares. This is the check that
    # caught that, and it is here to catch it again.
    chip, rows = badge_png._chip_size(u'WNX')
    width, height = badge_png.tag_size(2291, u'WNX')
    check('a tagged badge is the badge, with the chip hanging off to its right',
          width == badge_png.width_of(2291) + chip - badge_png.TAG_OVERLAP)
    check('and it is exactly as tall as a badge with no chip, so a row stays level',
          height == badge_png.HEIGHT
          and len(badge_png.tagged_pixels(2291, '#7E3BC9', u'WNX')[2]) == badge_png.HEIGHT)
    check('and the badge under it is pixel for pixel the badge drawn anywhere else',
          badge_png.tagged_pixels(2291, '#7E3BC9', u'WNX')[2][0][:badge_png.width_of(2291) * 4]
          == badge_png.pixels(2291, '#7E3BC9')[1][0])
    check('the chip is tall enough to read and still inside the badge it marks',
          4 < rows < badge_png.HEIGHT)

    tank = preview.lines(badges, textures, settings)[1][1]
    check('the tank row names the tank where the career row names a period',
          u'.wnx-tank' in tank and u'.btl-tank' in tank and u'.wnx-30d' not in tank)

    settings.update({'battles': 'off', 'winrate': 'off', 'battle': {'flags': False}})
    bare = preview.lines(badges, textures, settings)[0][1]
    check('a badge that is not drawn carries no chip either',
          u'.wnx' in bare and u'.wr' not in bare and u'.btl' not in bare
          and u'PL.png' not in bare)
    settings.update({'battles': 'total', 'winrate': 'total', 'battle': {'flags': True}})

    settings.update({'battle': {'rating': False, 'average': False, 'flags': False}})
    check('a surface showing nothing previews nothing, rather than an empty row',
          preview.lines(badges, textures, settings) == [])

    # A preview is a convenience; the settings window is not. Anything that
    # goes wrong drawing it must cost the line, never the window.
    class Broken(object):
        def markup(self, entry, limit=None):
            raise RuntimeError('no flags today')

    settings.update({'battle': {'rating': True, 'flags': True, 'figures': 'both'}})
    check('a drawing that throws costs the preview and not the window',
          preview.lines(badges, Broken(), settings) == [])
    check('and no badges at all means no rows asked for',
          preview_lines(None) == ())

    rows = preview_lines((badges, textures, settings))
    check('a caption is joined to its row with spaces, never a tab',
          len(rows) == 2 and rows[0].startswith(u'at rest   ')
          and not [row for row in rows if u'	' in row])

    # -------------------------------------------- each screen's own row
    settings.update({'contacts': {'rating': True, 'flags': True},
                     'profile': {'rating': False, 'flags': True},
                     'battles': 'total', 'winrate': 'total'})
    garage = surface_preview_lines((badges, textures, settings), 'contacts')
    check('a screen previews its own row, unlabelled by the screen it is from',
          len(garage) == 1 and u'.wnx' in garage[0]
          and not garage[0].startswith(u'Contacts'))
    # The whole reason there is one per screen rather than one for the
    # group: two screens set differently do not look alike, and a single
    # row could only ever show one of them.
    flags_only = surface_preview_lines((badges, textures, settings), 'profile')
    check('and two screens set differently preview differently',
          flags_only and u'.wnx' not in flags_only[0] and u'PL.png' in flags_only[0])

    # A battle count is shortened past ten thousand wherever it is drawn:
    # the badge is an image and each distinct number is a file, so the limit
    # is the count of files, not the width of a column. The window's tooltip
    # said otherwise for a while, and this is here so it cannot say it again
    # without something going red.
    from unicum.statistics.badges import count
    check('a battle count reads the same in the garage as in the battle',
          count(23184) == '23k' and count(9999) == '9 999')
    settings.update({'battle': {'rating': True, 'flags': False, 'figures': 'career'}})
    battle_row = preview_lines((badges, textures, settings))[0]
    check('so the two previews carry the same count badge',
          u'23k' in garage[0] and u'23k' in battle_row)

    settings.update({'contacts': {'rating': False, 'flags': False}})
    check('a screen switched off previews nothing, as its own dropdown says',
          surface_preview_lines((badges, textures, settings), 'contacts') == ())
    check('and that is this screen only: the one beside it is untouched',
          surface_preview_lines((badges, textures, settings), 'profile'))

    # ------------------------------------ a choice seen before it is saved
    #
    # The tab holds a change until Apply, like the client's own settings do.
    # So the preview was showing what was already saved, which is the one
    # thing nobody opens a preview to find out.
    from unicum.core.settings_window.codec import read_native, read_peek

    sent = u'peek\tmetric\td\t1\nbattleShow\td\t2\npeek\twinrateDecimal\tc\t1'
    peeked = read_peek(sent)
    check('a peeked choice is read, and only the peeked ones',
          peeked == {'metric': 1, 'winrateDecimal': True})
    raw, _ = read_native(sent)
    check('and a peek is never read as a change, so it is never saved',
          raw == {'battleShow': 2})
    check('the settling line says nothing is pending any more',
          read_peek(u'peek\t\t\t') == {})

    # The preview drawn off a peeked metric is the one the player is about
    # to choose, not the one on disk.
    settings.update({'metric': 'wnx', 'window': 'recent',
                     'battle': {'rating': True, 'flags': False, 'figures': 'career'},
                     'winrate': 'off', 'battles': 'off'})
    saved = preview_lines((badges, textures, settings))

    merged = settings.values()
    _merge(merged, from_window({'metric': METRICS.index('wn8')}, sections=S))
    shadow = Settings.__new__(Settings)
    shadow._values = validate(merged, S)
    peeking = preview_lines((badges, textures, Reader(shadow)))
    check('a peeked rating previews the badge the player is about to choose',
          u'.wn8' in peeking[0] and u'.wnx' in saved[0])
    check('and what is on disk has not moved',
          settings['metric'] == 'wnx')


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


def check_settings_window():
    """The window's values and settings.json's translate both ways."""
    from unicum.core.settings import DEFAULTS, validate
    from unicum.core.settings_window.codec import from_window, to_window
    from unicum.core.settings_window.labels import CARD_VAR, SHOW_CHOICES
    # The ratings window vars -- metric, the surface shows, the figures -- are
    # the Statistics section's now, so the window functions are driven with it
    # registered, as a client that has the archive drives them.
    from unicum.statistics.settings import SECTION as statistics_section
    S = (statistics_section,)

    values = validate(dict(DEFAULTS, metric='wn7', window='total', maxFlags=2,
                           battle={'flags': False, 'rating': True, 'average': True}), S)
    window = to_window(values, sections=S)
    check('dropdowns are stored by index', window['metric'] == 0 and window['window'] == 1)
    check('a screen is one choice of what it shows',
          SHOW_CHOICES[window['battleShow']][0] == 'Ratings only' and 'contactsAverage' not in window)
    check('an average goes with the ratings',
          from_window({'battleResultsShow': 2}, sections=S)['battleResults'] == {'rating': False, 'flags': True, 'average': False}
          and 'average' not in from_window({'contactsShow': 0}, sections=S)['contacts'])
    check('and read back to the same settings', validate(dict(values, **from_window(window, sections=S)), S) == values)
    check('an index out of range is ignored', 'metric' not in from_window({'metric': 9}, sections=S))

    # The two twin traps of a surface key that is not a switch. The window
    # rewrites a surface's dict whole, so a choice written beside the show
    # dropdown has to be merged into it rather than assigned over it; and
    # validate() reads every surface key with the same reader, which used to
    # be the boolean one and would have turned 'tank' back into its default
    # without a word. Either one alone makes a setting that resets itself.
    from unicum.core.settings import FIGURE_CHOICES, FIGURED
    from unicum.core.settings_window.labels import FIGURE_LABELS
    check('the figures dropdown has a label for each of its values',
          len(FIGURE_LABELS) == len(FIGURE_CHOICES))
    for index, name in enumerate(FIGURE_CHOICES):
        sent = from_window({'battleFigures': index}, sections=S)
        check('the window sends back %s, and it survives validation' % name,
              sent['battle']['figures'] == name
              and validate(dict(DEFAULTS, **sent), S)['battle']['figures'] == name)
    check('a figures choice rides beside what the show dropdown writes',
          from_window({'battleShow': 1, 'battleFigures': 1}, sections=S)['battle']
          == {'rating': True, 'flags': False, 'average': True, 'figures': 'tank'})
    check('and a surface that has no such choice is never sent one',
          [s for s in ('contacts', 'profile') if s not in FIGURED]
          and 'contactsFigures' not in to_window(values, sections=S))
    check('an index out of range leaves the choice alone',
          'figures' not in from_window({'battleFigures': 9}, sections=S).get('battle', {}))

    # The hidden switch this grew out of. It shipped for a day, settable only
    # by hand, so the file of whoever did is owed its meaning.
    check('a settings.json written when this was onTank is read as the tank',
          validate({'battle': {'onTank': True}}, S)['battle']['figures'] == 'tank')
    check('and one that says otherwise lands on the default',
          validate({'battle': {'onTank': False}}, S)['battle']['figures'] == 'both'
          and validate({'battle': {'figures': 'nonsense'}}, S)['battle']['figures'] == 'both')
    check('a choice already written wins over the switch it replaced',
          validate({'battle': {'onTank': True, 'figures': 'career'}}, S)['battle']['figures'] == 'career')
    check('the account card box shows the card by default and follows its state',
          to_window(values, sections=S)[CARD_VAR] is True and to_window(values, False, sections=S)[CARD_VAR] is False)
    check('the account card box is not a settings.json value', CARD_VAR not in from_window({CARD_VAR: False}, sections=S))

    from unicum.core.settings_window.labels import HIDE_LABEL, HIDE_VAR
    check('the hiding box follows the site rather than settings.json',
          to_window(values, sections=S)[HIDE_VAR] is False
          and to_window(values, True, True, sections=S)[HIDE_VAR] is True
          and HIDE_VAR not in from_window({HIDE_VAR: True}, sections=S))

    from unicum.core.settings_window.codec import read_native
    from unicum.core.settings_window.labels import SEND_VARS
    from unicum.core.settings_window.native import native_page
    lines = [line.split(u'\t') for line in native_page(values, sections=S).split(u'\n')]
    # Both hiding boxes are rows the site owns on the page that names the
    # player, so a game linked to no account is shown neither: there is no
    # page to take anything off, and a box that commands nothing is worse
    # than no box. The loadouts one was drawn there until 2026-12-09.
    check('the hiding boxes are left out when no account is linked',
          not [line for line in lines
               if line[0] == u'checkbox' and line[2] == HIDE_LABEL])
    # Offered to every LINKED account since 2026-12-09, supporter or not,
    # and unticked for one that cannot use it. Hidden, it was a setting
    # nobody knew existed; the refusal is said in the garage notifications
    # when it is ticked (`codec.to_settings`), which is the half this one
    # cannot see.
    not_yet = [line.split(u'\t') for line
               in native_page(values, True, False, False, False, sections=S).split(u'\n')]
    offered = [line for line in not_yet
               if line[0] == u'checkbox' and line[2] == HIDE_LABEL]
    check('and offered, unticked, to a linked account that cannot use it',
          len(offered) == 1 and offered[0][3] == u'0')
    supporter = [line.split(u'\t') for line
                 in native_page(values, True, True, True, False, sections=S).split(u'\n')]
    boxes = [line[2] for line in supporter if line[0] == u'checkbox']
    hiding = [line for line in supporter if line[0] == u'checkbox' and line[2] == HIDE_LABEL]
    check('and is offered, ticked, to a supporter who has hidden theirs',
          len(hiding) == 1 and hiding[0][3] == u'1')
    check('as the first box of the account group, which no longer shares anything',
          boxes.index(HIDE_LABEL) == 0)
    from unicum.core.settings_window.labels import HIDE_BATTLES_LABEL
    check('the battle-hiding box is left out when no account is linked',
          HIDE_BATTLES_LABEL not in [line[2] for line in lines if line[0] == u'checkbox'])
    linked = [line.split(u'\t') for line
              in native_page(values, True, False, False, True, sections=S).split(u'\n')]
    battles = [line for line in linked if line[0] == u'checkbox' and line[2] == HIDE_BATTLES_LABEL]
    check('and offered, ticked, to any linked account that has hidden its battles',
          len(battles) == 1 and battles[0][3] == u'1')
    # The three uploads, each with a box since 2026-12-09, and drawn only for
    # an account that is signed in: a client with no account sends none of
    # them, so a box there would answer a question nobody could act on.
    boxed = [line[1] for line in linked if line[0] == u'checkbox']
    check('the send boxes are left out when nothing is signed in',
          not [var for var in boxed if var in SEND_VARS.values()])
    signed_in = [line.split(u'\t') for line in native_page(
        values, True, False, False, True,
        uploads={'battles': True, 'replays': False, 'loadouts': True}, sections=S).split(u'\n')]
    sending = dict((line[1], line[3]) for line in signed_in if line[0] == u'checkbox'
                   and line[1] in SEND_VARS.values())
    check('and drawn for one, each at that account\'s own answer',
          sending == {SEND_VARS['battles']: u'1', SEND_VARS['replays']: u'0',
                      SEND_VARS['loadouts']: u'1'})
    # The replay box commands nothing with the battles off, so it is drawn
    # off: a ticked box that does not do its one job is worse than a box
    # that moved. `codec._apply_uploads` writes it off for the same reason,
    # so the screen and the file never disagree.
    from unicum.core.settings_window.codec import _apply_uploads, to_window
    drawn = to_window(values, uploads={'battles': False, 'replays': True,
                                       'loadouts': True})
    check('the replay box is drawn off whenever the battles are',
          drawn[SEND_VARS['replays']] is False
          and drawn[SEND_VARS['loadouts']] is True)

    class _Written(object):
        """A store that answers what it holds and remembers what it is told."""

        def __init__(self, held):
            self.held = held
            self.changes = None

        def account(self):
            return '7'

        def uploads(self, account=None):
            return dict(self.held)

        def update(self, changes):
            self.changes = changes

    def applying(before, sent):
        store = _Written(before)
        _apply_uploads(dict((SEND_VARS[kind], value) for kind, value in sent.items()),
                       store)
        return (store.changes or {}).get('uploads', {}).get('7')

    both = {'battles': True, 'replays': True, 'loadouts': True}
    check('unticking the battles takes the replays with them',
          applying(both, {'battles': False, 'replays': True, 'loadouts': True})
          == {'battles': False, 'replays': False, 'loadouts': True})
    # The other way round, which is the same rule read from the other end:
    # asking for the file is asking for the battle it rides in.
    off = {'battles': False, 'replays': False, 'loadouts': True}
    check('and ticking the replays brings the battles back on',
          applying(off, {'battles': False, 'replays': True, 'loadouts': True})
          == {'battles': True, 'replays': True, 'loadouts': True})
    check('the battles alone are still a choice',
          applying(off, {'battles': True, 'replays': False, 'loadouts': True})
          == {'battles': True, 'replays': False, 'loadouts': True})
    check('and nothing is written when nothing moved',
          applying(both, {'battles': True, 'replays': True, 'loadouts': True}) is None)
    from unicum.core.settings import Settings
    forced = Settings.__new__(Settings)
    forced._values = validate({'enabled': False,
                               'uploads': {'7': {'battles': True, 'replays': True,
                                                 'loadouts': True}}})
    forced.account = lambda: '7'
    check('an opted-in account sends all three with the mod turned off, because '
          'that switch is about what it draws',
          forced.sends_loadouts() and forced.sends_replays() and forced.sends_battles())
    # It was not always about that. Up to 0.11.1 the same switch stopped the
    # loadout and the replay upload as well, so a file from those builds that
    # says the mod was off is a file that says those two were stopped, and
    # Wargaming's review asked on 2026-12-10 for such an answer to be carried
    # forward. What tells the two apart is a flat key only those builds wrote:
    # without one, `enabled` means today what it says today, which is the
    # assertion just above.
    older = Settings.__new__(Settings)
    older._values = validate({'enabled': False, 'sendReplays': True})
    check('a file from a build where it also stopped them records that no',
          older._values['uploadsBefore'] == {'replays': False, 'loadouts': False})
    check('and the opt-in holds all three off until the player turns them on',
          not older.sends_battles() and not older.sends_replays()
          and not older.sends_loadouts())
    said_no = Settings.__new__(Settings)
    said_no._values = validate({'uploads': {'7': {'battles': False, 'replays': False,
                                                  'loadouts': False}}})
    check('an account that said no to all three sends none of them',
          not any([said_no.sends_battles.__func__(_AccountIs(said_no, '7')),
                   said_no.sends_replays.__func__(_AccountIs(said_no, '7')),
                   said_no.sends_loadouts.__func__(_AccountIs(said_no, '7'))]))
    check('and another account that has not opted in sends none either',
          not any([said_no.sends_battles.__func__(_AccountIs(said_no, '8')),
                   said_no.sends_replays.__func__(_AccountIs(said_no, '8')),
                   said_no.sends_loadouts.__func__(_AccountIs(said_no, '8'))]))
    tabs = lambda page: [line.split(u'\t')[1] for line in page.split(u'\n')
                        if line.startswith(u'tab\t')]
    check('the settings tab draws one sub-tab per mod it knows',
          [line[1] for line in lines if line[0] == u'tab']
          == [u'Main', u'Statistics'])
    # The point of the split, and what a player with one archive sees: the
    # core's own sub-tab and that mod's, and not the others' options. Every mod
    # but Statistics owns its settings as a section now (discord, reload,
    # accounts, minimap, skirmish, twitch), not drawn here unless registered:
    # its own check does that, this is the core's legacy page, so Statistics
    # stands in for "the one archive a player has".
    alone = native_page(values, installed={'core', 'statistics'}, sections=S)
    check('and only the ones installed, when it is told which',
          tabs(alone) == [u'Main', u'Statistics'])
    check('so no Twitch setting is offered without its archive',
          not any(line.split(u'\t')[1] in (u'twitchPanel', u'minimapNames', u'roomSort')
                  for line in alone.split(u'\n')
                  if line.startswith((u'dropdown\t', u'checkbox\t'))))
    check('while the rating setting it does have is',
          any(line.startswith(u'dropdown\tmetric\t') for line in alone.split(u'\n')))
    check('and the core keeps what belongs to it, whatever else is installed',
          any(line.startswith(u'checkbox\ttankButton\t') for line in alone.split(u'\n'))
          and any(line.startswith(u'checkbox\taccountCard\t') for line in alone.split(u'\n')))
    flags = [line for line in lines if line[0] == u'dropdown' and line[1] == u'maxFlags'][0]
    check('a dropdown carries its index, its offset and its options',
          flags[3:] == [u'1', u'1', u'1|2|3'] and len([l for l in lines if l[0] == u'dropdown']) == 27)
    from unicum.core.settings_window.labels import (DISCORD_VAR, LINKS, SOURCE_VAR,
                                               SUPPORT_VAR)
    from unicum.core.settings_window.window import link_url
    unlinked = [line.split(u'\t') for line in native_page(values, sections=S).split(u'\n')]
    check('the settings tab has the link buttons, whatever the Twitch state',
          all([u'button', var, text, word] in lines and [u'button', var, text, word] in unlinked
              for var, text, word in LINKS))
    check('each one opens its own page, the support one tagged with what opened it',
          link_url(SUPPORT_VAR, 'settings-tab').startswith('https://unicum.gg/support?')
          and 'utm_content=settings-tab' in link_url(SUPPORT_VAR, 'settings-tab')
          and link_url(DISCORD_VAR, 'x').startswith('https://discord.gg/')
          and link_url(SOURCE_VAR, 'x') == 'https://github.com/unicum-gg/unicum.gg-mod'
          and link_url('maxFlags', 'x') is None)
    from unicum.twitch.settings import CONNECT_VAR
    raw, buttons = read_native(u'maxFlags\td\t3\nmetric\td\t1\ntankButton\tc\t0\n%s\tb\t1\nbad line' % CONNECT_VAR)
    check('what the tab sends back reads as the window\'s values',
          raw == {'maxFlags': 3, 'metric': 1, 'tankButton': False} and buttons == [CONNECT_VAR]
          and from_window(raw, sections=S) == {'maxFlags': 3, 'metric': 'wn8', 'tankButton': False})


class _AccountIs(object):
    """A Settings whose signed-in account is fixed, for the per-account reads.

    `Settings.account` asks the client, which no check has. Everything else
    is the real store: the values, the defaults and the reading of the map.
    """

    def __init__(self, settings, account):
        self._values = settings._values
        self._account = account

    def account(self):
        return self._account

    def uploads(self, account=None):
        from unicum.core.settings import Settings
        return Settings.uploads.__func__(self, account)


def check_settings_registration(workdir):
    """Registering the page with the API, and what it tells it about the site's own boxes.

    Nothing reached `install` before this one: modsSettingsApi is not among
    the fake client modules, so the window returned early and the whole
    registration path went untested. A field added to the state tuple's two
    readers and not to its seed took the mod down at every start with the
    suite green, and two of the three values handed to the API were left at
    their defaults, which the API hands back as the player's choice.
    """
    import sys
    import types
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings
    from unicum.core.settings_window import window as window_module
    from unicum.core.settings_window.labels import HIDE_BATTLES_VAR, HIDE_VAR, LINKAGE

    class FakeApi(object):
        """The surface the window uses, and what it was handed."""

        def __init__(self):
            self.templates = []
            self.pushed = []

        def setModTemplate(self, linkage, template, on_window, on_button):
            self.templates.append(template)

        def updateModSettings(self, linkage, values):
            self.pushed.append(values)

    class FakeLink(object):
        """An account that has hidden both, which is what the bugs needed to show."""

        secret = 's' * 64
        name = 'Someone'
        twitch = 'ready'
        supporter = True
        card_hidden = False

        def __init__(self):
            self.loadouts_hidden = True
            self.battles_hidden = True
            self.asked = []

        def hide_loadouts(self, hidden, done=None):
            self.asked.append(('loadouts', hidden))

        def hide_battles(self, hidden, done=None):
            self.asked.append(('battles', hidden))

    drawn = []

    def fake_template(values, card_shown=True,
                      supporter=False, loadouts_hidden=False, battles_hidden=None,
                      installed=None, title=u'unicum.gg',
                      uploads=None, sections=(), section_data=None):
        """Stands in for `page.template`, which needs the client's own builders."""
        drawn.append((loadouts_hidden, battles_hidden, installed, title))
        # A page with nothing in it registers nothing, so the stand-in has to
        # answer with something in it or the window would skip every entry.
        return {'linkage': LINKAGE, 'column1': [{'varName': 'x'}], 'column2': []}

    api, link = FakeApi(), FakeLink()
    module = types.ModuleType('gui.modsSettingsApi')
    module.g_modsSettingsApi = api
    held, held_template = sys.modules.get('gui.modsSettingsApi'), window_module.template
    sys.modules['gui.modsSettingsApi'] = module
    sys.modules['gui'].modsSettingsApi = module
    window_module.template = fake_template
    try:
        settings = Settings(Session(generation=0), store=os.path.join(workdir, 'registration.json'))
        page = window_module.SettingsWindow(Session(generation=0), settings, link)
        page.install()
        check('the window registers one entry per installed mod',
              len(api.templates) == len(api.pushed) and len(api.templates) >= 1)
        from unicum.core.settings_window.window import PRODUCT_ENTRIES
        check('and the sidebar names the one legacy entry, the sections joining it',
              [title for _key, _linkage, title in PRODUCT_ENTRIES]
              == [u'unicum.gg [Main]'])
        check('and draws it before the link has answered, as its seed says',
              drawn[-1][:2] == (False, None))

        page._check_state()
        check('a link that hides both draws both boxes ticked', drawn[-1][:2] == (True, True))
        # The page is told which mods are installed, so it leaves out the
        # settings of archives the player does not have, as the native tab does.
        check('and the page is told which mods are installed',
              drawn[-1][2] is None or isinstance(drawn[-1][2], set))
        # The API keeps its own copy of every value it is given and hands that
        # back as the player's choice, so what is pushed has to say the same as
        # what was drawn. Left at their defaults, the two hiding boxes went out
        # unticked, and the answer read as a player asking for what they had
        # hidden to be put back on their page.
        check('and tells the API about them what it drew',
              api.pushed[-1][HIDE_VAR] is True and api.pushed[-1][HIDE_BATTLES_VAR] is True)
        page._on_settings()
        check('a settings change keeps telling it the truth about them',
              api.pushed[-1][HIDE_VAR] is True and api.pushed[-1][HIDE_BATTLES_VAR] is True)
        # The harm itself, end to end.
        page._on_window(LINKAGE, api.pushed[-1])
        check('so what the API sends back unhides nothing', link.asked == [])
    finally:
        window_module.template = held_template
        if held is None:
            sys.modules.pop('gui.modsSettingsApi', None)
            delattr(sys.modules['gui'], 'modsSettingsApi')
        else:
            sys.modules['gui.modsSettingsApi'] = held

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


class _FakeTemplates(object):
    """The six builders `page.template` calls, answering dicts it can read back.

    The real ones come from izeberg's modsSettingsApi and are not here, which
    is why the registration check stubs `template` out entirely. That leaves
    the page itself unexercised, and the page is the thing a player opens: so
    this stands in for the builders instead, and lets the real page run.
    """

    @staticmethod
    def createLabel(text, tooltip=None):
        return {'type': 'Label', 'text': text}

    @staticmethod
    def createEmpty(height=0):
        return {'type': 'Empty'}

    @staticmethod
    def createButton(width=0, height=0, text=u''):
        return {'type': 'Button', 'text': text}

    @staticmethod
    def createCheckbox(label, var, value, tooltip=None):
        return {'type': 'CheckBox', 'text': label, 'varName': var, 'value': value}

    @staticmethod
    def createDropdown(label, var, options, value, tooltip=None, width=0):
        return {'type': 'Dropdown', 'text': label, 'varName': var, 'options': options}

    @staticmethod
    def createNumericStepper(label, var, value, low, high, step):
        return {'type': 'NumericStepper', 'text': label, 'varName': var}


def check_api_page_follows_products():
    """The page another author's window draws leaves out the archives absent.

    The same promise as the native tab, on the other of the two settings
    surfaces. It is checked by running the real page against stand-in builders
    rather than by stubbing the page away, because the bug this catches is
    inside it: a player with the core and the reload announcer was shown every
    rating option in the mod and a Twitch section with no chat behind it.
    """
    import sys
    import types
    from unicum.core.settings_window.page import template
    from unicum.core.settings import validate

    module = types.ModuleType('gui.modsSettingsApi')
    module.templates = _FakeTemplates
    held = sys.modules.get('gui.modsSettingsApi')
    sys.modules['gui.modsSettingsApi'] = module
    try:
        from unicum.core.settings_window.native import native_page
        from unicum.statistics.settings import SECTION as statistics_section
        from unicum.twitch.settings import SECTION as twitch_section
        # Every mod owns its settings as a section now, Statistics included:
        # register the two that stand for the rest here, so both windows draw
        # them and the gating that leaves an absent archive out is exercised.
        sections = (statistics_section, twitch_section)
        values = validate({}, sections)
        whole = template(values, sections=sections)
        bare = template(values, installed={'core'}, sections=sections)

        def vars_of(page):
            # Headings and spacers carry no varName; only settings do.
            return set(item['varName'] for column in ('column1', 'column2')
                       for item in page[column]
                       if isinstance(item, dict) and item.get('varName'))

        every, few = vars_of(whole), vars_of(bare)
        check('the third-party page draws every installed mod when told nothing',
              {'metric', 'twitchPanel', 'tankButton'} <= every)
        check('and only the core when it is told only the core',
              'tankButton' in few and 'accountCard' in few
              and not ({'metric', 'window', 'maxFlags', 'twitchPanel'} & few))
        check('and the page is smaller for it, not merely reordered',
              len(few) < len(every))

        def tab_vars(page):
            found = set()
            for line in page.split(u'\n'):
                parts = line.split(u'\t')
                if parts[0] in (u'checkbox', u'dropdown', u'button'):
                    found.add(parts[1])
            return found

        # Each mod's own settings have to be reachable with THAT archive and
        # the core, which is what a player who bought one mod has, and no mod's
        # page may carry another's. Ownership is written down here because
        # nothing else knows it: a variable name does not say which code reads
        # it, and both renderers would happily draw a line for a mod that is
        # not there. Both are sections now; the gating has to hold for each.
        owned = {
            'statistics': {'metric', 'window', 'maxFlags', 'altOnlyPanel'},
            'twitch': {'twitchPanel', 'twitchBattleChat', 'twitchPanelText', 'twitchBattleText'},
        }
        for key in sorted(owned):
            page = template(values, installed={'core', key}, sections=sections)
            tab = native_page(values, installed={'core', key}, sections=sections)
            check('the %s settings are reachable with that archive and the core alone' % key,
                  owned[key] <= vars_of(page) and owned[key] <= tab_vars(tab))
            others = set().union(*[owned[other] for other in owned if other != key])
            check('while the %s page carries nothing another mod owns' % key,
                  not (others & vars_of(page)) and not (others & tab_vars(tab)))
        # The two windows are written separately and drift. What must hold is
        # that a player reaches the SAME settings either way, so the whole page
        # and the whole tab name the same variables.
        check('both windows reach the same settings, taken together',
              vars_of(whole) == tab_vars(native_page(values, sections=sections)))
    finally:
        if held is None:
            sys.modules.pop('gui.modsSettingsApi', None)
        else:
            sys.modules['gui.modsSettingsApi'] = held

def check_announcing_starts_on_only_when_the_mod_is_alone():
    """The announcer starts on when downloaded alone, off inside the pack.

    Downloaded from its own hub page it is what the player came for; inside
    the pack it is one surface among several, and nobody asked for their team
    chat to be written in. One archive serves both, so the value cannot live
    in `defaults.py` and is chosen on the first run that has no choice on
    disk.

    What makes it safe to choose is `never_set`: a player who turns
    announcing off writes "off", which reads exactly like the pack's default,
    so a mod that looked at the VALUE would undo them at every start.
    """
    from unicum.reload import first_default

    class Settings(object):
        def __init__(self, raw):
            self._raw = raw
            self.written = []

        def never_set(self, name):
            return name not in self._raw

        def update(self, changes):
            self.written.append(changes)
            self._raw.update(changes)

    def run(raw, installed):
        settings = Settings(dict(raw))
        first_default.choose(settings, lambda seconds, call: call(),
                             installed=lambda: set(installed))
        return settings

    alone = run({}, ['core', 'reload'])
    check('installed on its own, announcing starts at every gun',
          alone.written == [{'autoReload': 'all'}])

    pack = run({}, ['core', 'reload', 'statistics', 'minimap'])
    check('installed in the pack, it starts off',
          pack.written == [{'autoReload': 'off'}])

    # The one that matters: a player who turned it off has written the pack's
    # own value, and must not be overruled on the next start.
    chosen = run({'autoReload': 'off'}, ['core', 'reload'])
    check('a player who turned it off is left alone, even installed on its own',
          chosen.written == [])

    kept = run({'autoReload': 'all'}, ['core', 'reload', 'statistics'])
    check('and so is a player who turned it on inside the pack',
          kept.written == [])

    # A later start must not choose again: writing the value is what stops it.
    twice = Settings({})
    for _ in range(2):
        first_default.choose(twice, lambda seconds, call: call(),
                             installed=lambda: {'core', 'reload'})
    check('it chooses once, and the second start finds the key there',
          twice.written == [{'autoReload': 'all'}])

    check('the two values it chooses between are the real setting\'s',
          (first_default.ALONE, first_default.WITH_OTHERS) == ('all', 'off')
          and first_default.SETTING == 'autoReload')
