"""Announcing your own reload in the team chat, after your shot.

One mod of unicum.gg (tools/mods.py), and one of the three surfaces
in the whole mod that asks the site for nothing: it needs no account, no
lookup and no network. Installed by `unicum.start(mod='reload')`; `setup` is
its entry point, discovered by the seam beside this package's `mod.json`.
"""
from __future__ import absolute_import


def setup(session, shared):
    """Announcing your own reload in the team chat."""
    from unicum.reload import announcer
    from unicum.reload.settings import SECTION
    shared.settings.add_section(SECTION)
    session.on_close(lambda: shared.settings.drop_section(SECTION.KEY))
    announcer.install(session, shared.settings)
