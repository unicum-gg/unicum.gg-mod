# -*- coding: utf-8 -*-
from __future__ import absolute_import
import os

from .constants import _INSIDE, _PACKAGE, _PAGES, _RENAMED
from .paths import REPO, mods


def _place(rel):
    """Where a repo-relative shipped path lands inside an archive, or None."""
    if rel in _RENAMED:
        return _RENAMED[rel]
    for prefix, inside in _INSIDE:
        if rel.startswith(prefix):
            return inside + rel[len(prefix):]
    return None


def _walk(prefix):
    """The repo-relative files a SHIPS prefix covers, or None when it is not built."""
    full = os.path.join(REPO, *prefix.split('/'))
    if os.path.isfile(full):
        return [prefix]
    if not os.path.isdir(full):
        return None
    found = []
    for folder, _, names in os.walk(full):
        for name in sorted(names):
            found.append(os.path.relpath(os.path.join(folder, name), REPO).replace(os.sep, '/'))
    return found


def _assets():
    """What the archives ship from outside src/, by where it lands inside one.

    Two answers: {path inside an archive: (repo path, the mod shipping it)},
    and the SHIPS prefixes that are not built. A prefix nowhere on disk is a
    build step that has not run -- the npm ones, tools/build_as3.py -- which
    checks/boundaries.py reports as "not checked" rather than failing, so this
    does the same.

    Everything a mod is given, it ships. There is no third answer for files
    that are claimed and then left out: the one that used to need it is now in
    `mods.NOT_SHIPPED`, where a build input belongs.

    Over the whole of `mods.MODS`, deliberately, and not `mods.shipped()`: this
    answers "which mod ships this file", which a mod in development has an
    answer to like any other. Restricting it would cost two things at once --
    an unfinished archive's own files (build/restyle, 5 SWFs today) would go
    unchecked, and the same files turning up in a SHIPPING archive would be
    reported as belonging to no mod rather than to the one they belong to.
    Whether a release may carry that mod is `_check_development`'s question.
    """
    placed, absent = {}, []
    for key in mods.MODS:
        for prefix in mods.SHIPS[key]:
            found = _walk(prefix)
            if found is None:
                absent.append(prefix)
                continue
            for rel in found:
                inside = _place(rel)
                if inside is None:
                    # Loud, because the alternative is a check that silently
                    # stops covering whatever was just added to SHIPS.
                    raise SystemExit('%s ships %s and this does not know where it lands inside '
                                     'an archive: add its prefix to _INSIDE' % (key, rel))
                if inside in placed and placed[inside][1] != key:
                    raise SystemExit('%s would ship from two archives, %s and %s, and a file may '
                                     'only come from one (tools/mods.py)'
                                     % (inside, placed[inside][1], key))
                placed[inside] = (rel, key)
    return placed, sorted(set(absent))


def _owned():
    """{path inside an archive: the mod that owns it} for every file of src/ that ships.

    `mods.owner()`'s answer, not a second opinion. The suffix is turned back to
    .pyc because the manifest names sources and an archive carries bytecode.
    """
    out = {}
    src = os.path.join(REPO, mods.SRC)
    for folder, _, names in os.walk(src):
        for name in sorted(names):
            rel = os.path.relpath(os.path.join(folder, name), src).replace(os.sep, '/')
            if name.endswith('.pyc') or name.endswith(_PAGES):
                continue
            # mods.unshipped(), and a developer's own overrides: owned by no
            # mod is exactly how they stay out of every archive.
            key = mods.owner(rel)
            if key is None:
                continue
            inside = _PACKAGE + rel[len('unicum/'):]
            if inside.endswith('.py'):
                inside = inside[:-len('.py')] + '.pyc'
            out[inside] = key
    return out
