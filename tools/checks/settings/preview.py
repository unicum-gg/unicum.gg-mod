# -*- coding: utf-8 -*-
"""The sample battle row the settings window draws, so a choice can be seen."""
from __future__ import absolute_import

import os

from checks.common import check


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
