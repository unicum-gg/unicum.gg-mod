# -*- coding: utf-8 -*-
"""What a shipped package names and carries: the asset paths its code points
at, the entry a mod ships to install itself, and the Russian hub listing a
shipped mod should carry.

Paths are taken off `checks.common.REPO` rather than this file's `__file__`,
so they stay right wherever in the package a reader of them lives.
"""
from __future__ import absolute_import

import ast
import os
import re

from checks.common import check, REPO

import mods


#: A package-relative resource path, as `resources.py` takes them: forward
#: slashes, under a mod's own `web/` or the core's.
_ASSET = re.compile(r'^(?:\w+/)?web(?:/[\w.-]+)*$')


def check_package_assets():
    """Every asset path written in the code points at a file that is there.

    The one class of reference no other check can see. `resources.read` takes
    a string relative to the package and answers None when the file is
    nowhere, and its callers log what they lost and carry on, so a path that
    moved shows up as a surface that quietly stopped drawing. Moving the
    mods' `web/` trees in with their code is exactly the move that breaks
    them, and there is no import to catch it.
    """
    src = os.path.join(REPO, mods.SRC, 'unicum')
    missing, seen = [], 0
    for folder, _, files in os.walk(os.path.join(REPO, mods.SRC)):
        for name in sorted(files):
            if not name.endswith('.py'):
                continue
            path = os.path.join(folder, name)
            with open(path) as handle:
                tree = ast.parse(handle.read(), path)
            for node in ast.walk(tree):
                value = getattr(node, 's', None)
                if not isinstance(value, str) or not _ASSET.match(value):
                    continue
                seen += 1
                if not os.path.exists(os.path.join(src, *value.split('/'))):
                    rel = os.path.relpath(path, os.path.join(REPO, mods.SRC))
                    missing.append('%s names %s' % (rel.replace(os.sep, '/'), value))
    check('every asset path the code names exists (%d checked)%s'
          % (seen, '' if not missing else ': ' + '; '.join(sorted(missing))), not missing)


def check_product_entry():
    """The entry a mod ships asks for ITS mod, by keyword.

    `start` takes the generation first, because the dev bootstrap already
    installed in a client passes it positionally. So a mod entry that
    sends its name positionally puts it in the generation and leaves `mod`
    None, which makes start() do the FULL start: every archive's entry then
    tears the others down and rebuilds them, and the log says
    `generation=reload`. That shipped, and the only sign of it was that one
    line.
    """
    path = os.path.join(REPO, 'dev', 'mod_unicum_entry.py.in')
    with open(path) as handle:
        text = handle.read()
    check('the mod entry starts its own mod by keyword',
          'unicum.start(mod=MOD)' in text
          and 'unicum.start(MOD)' not in text)
    check('and stops it by name, which stop() takes first',
          'unicum.stop(MOD)' in text)


def check_shipped_mods_have_a_russian_listing():
    """A reminder, not a gate: a shipped mod carries its Russian hub listing.

    The build already requires a mod's English `README.md` -- it is the hub page
    and the meta.xml text. The Russian hub listing is `README.ru.md` beside it,
    and nothing enforces it yet because the Russian listings are still being
    backfilled (not every shipped mod has one). So this does not fail: it names
    the shipped mods still missing one, so a release stops forgetting the Russian
    page the way this once was. See `RELEASING.md`.
    """
    missing = sorted(
        key for key in mods.MODS
        if mods.ships(key)
        and not os.path.exists(os.path.join(REPO, mods.SRC, 'unicum', key, 'README.ru.md'))
    )
    if missing:
        print('note shipped mods still without a README.ru.md (Russian hub '
              'listing): %s' % ', '.join(missing))
    else:
        check('every shipped mod carries its Russian hub listing', True)
