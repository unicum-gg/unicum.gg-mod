# -*- coding: utf-8 -*-
"""The one settings reader the core keeps: whether a surface waits for Alt.

store.py holds the file, the sections and the listeners; this is the reader half
mixed into it. It was every question a surface asked while it drew -- which
rating, over which window, what a row's figure is -- but the ratings left the
core (which draws none now), and those readers went with them to
`statistics/reading.py`. What stays is `alt_only`: the battle ratings AND the
minimap both ask it, so it is the one that is not any single mod's, and it reads
a dict the sections fill, defaulting to "does not wait" when none has.
"""
from __future__ import absolute_import


class Reading(object):
    """Mixed into `Settings`; reads `self._values` and nothing else."""

    def alt_only(self, surface):
        """Whether a surface waits for the extended info key (Alt): the battle
        ratings per screen, the skirmish room, the minimap. A surface that
        never waits, or a client whose mods set none, says so."""
        return self._values.get('altOnly', {}).get(surface, False)
