# -*- coding: utf-8 -*-
"""The header the battle view is handed, and how far each chip has drifted."""
from __future__ import absolute_import

from unicum.statistics.battle.markup import markup_width

from panel.constants import BADGE_GAP


def column_names(model):
    """The header the battle view is handed, parsed the way the view parses it.

    Asked of the mod rather than rebuilt here: `_column_header` is what
    Python sends on `columnsText`, and reading the real string back is the
    only way this page can be wrong in the same direction as the client.
    """
    from unicum.statistics.battle.teams import TeamNames

    class _Named(TeamNames):
        def __init__(self, drawer, found, widths):
            self._badges, self._settings, self._widths = drawer, found, widths

        def _on_tank(self):
            return False

    header = _Named(model['drawer'], model['found'], model['widths'])._column_header()
    placed, at = [], 0
    for piece in header.split(u'\t') if header else ():
        markup, width = piece.rsplit(u'|', 1)
        width, chip = int(width), markup_width(markup)
        placed.append({'chip': markup, 'chip_width': chip, 'width': width,
                       'x': at, 'chip_x': at + (width - chip) / 2.0})
        at += width + BADGE_GAP
    return placed


def names_drift(model, names):
    """How far each chip sits from the middle of the column it names.

    Zero is the answer now, and it is worth still counting: the header is
    built from the widths the rows were drawn to, so the only way it can
    drift again is if the two stop being the same measurement.
    """
    widths = model['widths']
    order = [widths.get(name, 0) for name in ('rating', 'winrate', 'battles')]
    at, row_mid = 0, []
    for width in order:
        at += 4                           # markup._SPACE_WIDTH
        row_mid.append(at + width / 2.0)
        at += width
    first = row_mid[0] - (names[0]['x'] + names[0]['width'] / 2.0) if names else 0
    return [round((part['x'] + part['width'] / 2.0) + first - mid, 1)
            for part, mid in zip(names, row_mid)]


def header_drift(model, parts, ally):
    """How far each chip sits from the middle of the column it names.

    The chips are centred on the AVERAGE badges, which `teams.py` draws at
    their own width, while the rows underneath are padded to the columns
    `_column_widths` measured over the roster. Two different widths, one
    header, so the names drift off the columns they are meant to name.

    Counted from the markup's own geometry rather than off a screen: a row
    is `markup.row_width`, one space then one slot per column, and the
    average is its badges with BADGE_GAP between them.

    The sign of the drift follows the side, because the two groups are
    anchored at opposite ends: left of the icon for one team, right for the
    other, so the same mismatch pushes the names the other way.
    """
    widths = model['widths']
    order = [widths.get(name, 0) for name in ('rating', 'winrate', 'battles')]
    row_at, row_mid = 0, []
    for width in order:
        row_at += 4                       # markup._SPACE_WIDTH
        row_mid.append(row_at + width / 2.0)
        row_at += width
    avg_mid = [part['x'] + part['width'] / 2.0 for part in parts]
    if not ally:
        # Both groups hang off the same right edge, so measure from it.
        avg_total = (sum(part['width'] for part in parts)
                     + BADGE_GAP * (len(parts) - 1))
        row_mid = [row_at - mid for mid in row_mid]
        avg_mid = [avg_total - mid for mid in avg_mid]
    return [round(avg - row, 1)
            for avg, row in zip(avg_mid, row_mid[:len(avg_mid)])]
