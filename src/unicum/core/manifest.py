# -*- coding: utf-8 -*-
"""A mod's own manifest (mod.json), read beside its code.

The manifest is the one place a mod's identity lives -- its title, its hub id,
the short label its settings section wears. `products.py` reads it to discover
and order the mods; this lets a mod's own modules read it too, so nothing has
to spell out again an id the manifest already carries. A settings section's
`linkage` used to be written in `settings.py` as `'gg.unicum.<key>'` AND in
`mod.json` as `mod_id`: two places, free to drift. Now there is one.

Read, not imported -- the same as `products.py` -- so it works before the mod
is wired up, and carries no dependency of its own.
"""
from __future__ import absolute_import

import json
import os


def beside(path):
    """The mod.json next to `path` (pass a module's `__file__`), as a dict.

    `key` is added from the folder name: the manifest does not spell the key
    out because the folder IS the key, by construction (`products.py`
    enumerates the mods by it).
    """
    folder = os.path.dirname(os.path.abspath(path))
    with open(os.path.join(folder, 'mod.json')) as handle:
        data = json.load(handle)
    data['key'] = os.path.basename(folder)
    return data
