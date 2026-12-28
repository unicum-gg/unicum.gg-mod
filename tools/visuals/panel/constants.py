# -*- coding: utf-8 -*-
"""The named numbers the layout is built on, read off VehicleMarkers.as."""
from __future__ import absolute_import

#: VehicleMarkers.as, named there and named here. Between the icon's edge and
#: the badge column; between the badge column and the flags column; a
#: TextField's gutter before its first image; and a row.
GAP = 6
SPACE = 4
GUTTER = 2
HEIGHT = 20

#: Between two badges of the average, and between a chip and the badge it
#: names. VehicleMarkers.as again.
BADGE_GAP = 4
CAPTION_GAP = 1

#: What the client puts on the team name's line in front of its average.
AVERAGE_SIGN = u'Ø'

#: A stand-in for the vehicle icon, which the real view measures at runtime.
ICON_WIDTH = 78

#: Fifteen a side, which is what makes a column a column.
TEAM = 15
