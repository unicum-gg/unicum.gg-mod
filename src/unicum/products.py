# -*- coding: utf-8 -*-
"""Discovering the mods installed beside the core, and installing one.

There is no hand-written list of mods any more. A mod is a subpackage of
`unicum` that carries a `mod.json` (its metadata, read without importing it)
and a `setup(session, shared)` entry point (its wiring, run on top of a core
that is already up). To add a mod, drop its package with those two; this file
does not change.

Two ways a mod is found, for the two ways the pack is installed:

  * A RELEASED archive is found by the client's own mod loader, which runs its
    entry and calls `unicum.start(mod=<its key>)`. No enumeration here: the
    loader already knows which archives are installed.

  * The DEVELOPER single-tree install (`unicum.start()` with no mod) reads
    `src/` whole, so it enumerates by scanning this package for the `mod.json`
    marker and ordering by what it holds. Only this path scans, and only in a
    developer checkout, where the package is on the real filesystem.

`setup` is imported lazily, inside `install`, so a key whose archive is not
installed raises ImportError there and is skipped by the seam, not at import of
this module -- the core still names no mod and imports none at load.
"""
from __future__ import absolute_import

import json
import os


#: Subpackages of `unicum` that are the core or shared, never a mod to install.
_NOT_MODS = frozenset(['core'])


def install(key, session, shared):
    """Install one mod by key: import its package and run its `setup`.

    Raises ImportError if the mod's archive is not installed beside the core,
    which is the seam's cue to skip it (a player who unzipped one mod and not
    another).
    """
    package = __import__('unicum.' + key, fromlist=['setup'])
    package.setup(session, shared)


def _order(root, key):
    """A mod's install order, read from its `mod.json` without importing it."""
    try:
        with open(os.path.join(root, key, 'mod.json')) as handle:
            return json.load(handle).get('order', 0)
    except (IOError, ValueError):
        return 0


def discovered():
    """Every installed mod's key, in install order.

    Scans this package for subpackages carrying a `mod.json`, and orders by its
    `order`. Used only by the developer single-tree install; a released archive
    is started by the client loader, by name, and never reaches here.
    """
    import unicum
    root = os.path.dirname(os.path.abspath(unicum.__file__))
    keys = [name for name in os.listdir(root)
            if name not in _NOT_MODS and not name.startswith(('_', '.'))
            and os.path.isfile(os.path.join(root, name, 'mod.json'))]
    return sorted(keys, key=lambda key: (_order(root, key), key))
