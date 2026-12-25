"""The detachment member list's own sort, kept across its refreshes.

One mod of unicum.gg (tools/mods.py). The client's list rebuilds
itself as members come and go and loses the order it was in; this adds the
two rating orders and remembers the choice in
mods/configs/unicum/room_sort.json, whose name stays as it is so a player
does not lose the order they picked. `setup` is the mod's entry point,
discovered by the seam beside this package's `mod.json`.
"""
from __future__ import absolute_import


def setup(session, shared):
    """The detachment member list's own sort, kept across its refreshes."""
    from unicum.skirmish import sorting
    from unicum.skirmish.settings import SECTION
    shared.settings.add_section(SECTION)
    session.on_close(lambda: shared.settings.drop_section(SECTION.KEY))
    sorting.install(session, shared.settings)
