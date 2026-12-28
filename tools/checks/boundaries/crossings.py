# -*- coding: utf-8 -*-
"""Every file of the package belongs to a mod, and no import crosses a
boundary it may not: a mod reaching into another mod, or the core reaching
into any of them.

Paths are taken off `checks.common.REPO` rather than this file's `__file__`,
so they stay right wherever in the package a reader of them lives.
"""
from __future__ import absolute_import

import ast
import os

from checks.common import check, REPO
from checks.imports import _module_file, _modules

import mods


def _resolve(rel, node):
    """The dotted mod module an ImportFrom names, or None if it is not ours.

    Handles `from unicum.x import y` and the relative `from . import y` /
    `from ..x import y` forms, which resolve against the importing module's
    own package.
    """
    if not node.level:
        if node.module and node.module.split('.')[0] == 'unicum':
            return node.module
        return None
    # rel is like 'unicum/battle/flags.py'; its package is 'unicum.statistics.battle'.
    parts = rel[:-len('.py')].split('/')
    if parts[-1] == '__init__':
        parts.pop()
    package = parts[:-1] if parts[-1] != '__init__' else parts
    # One dot means this package, two means the one above it.
    up = node.level - 1
    package = package[:len(package) - up] if up else package
    if not package:
        return None
    return '.'.join(package + ([node.module] if node.module else []))


def _targets(rel, tree):
    """(line, dotted module) for every import of ours this module makes."""
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            dotted = _resolve(rel, node)
            if not dotted:
                continue
            for alias in node.names:
                if alias.name == '*':
                    yield node.lineno, dotted
                    continue
                # `from unicum.core.api import entry` names the submodule, not a
                # name inside the package.
                deeper = dotted + '.' + alias.name
                yield node.lineno, deeper if _module_file(deeper) else dotted
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split('.')[0] == 'unicum':
                    yield node.lineno, alias.name


def _rel_of(dotted):
    """The path under src that a dotted module resolves to, or None."""
    path = _module_file(dotted)
    if not path:
        return None
    return os.path.relpath(path, os.path.join(REPO, mods.SRC)).replace(os.sep, '/')


#: The trees the build ships from, beside the package. `build/` is generated,
#: so an absent one is a build that has not run rather than a failure.
_SHIPPED_FROM = ('res', 'build/as3', 'build/flags', 'build/icon')


def _unclaimed_outside_src():
    """(files nobody ships, roots that are not built yet)."""
    unclaimed, absent = [], []
    for root in _SHIPPED_FROM:
        base = os.path.join(REPO, *root.split('/'))
        if not os.path.isdir(base):
            absent.append(root)
            continue
        for folder, _, files in os.walk(base):
            for name in sorted(files):
                rel = os.path.relpath(os.path.join(folder, name), REPO).replace(os.sep, '/')
                if mods.not_shipped(rel) or mods.shipper(rel):
                    continue
                unclaimed.append(rel)
    return unclaimed, absent


def check_products():
    """Every file belongs to one mod, and no import crosses a boundary."""
    homeless, crossings = [], {}

    for rel, tree in _modules():
        mine = mods.owner(rel)
        if mine is None and not mods.unshipped(rel):
            homeless.append(rel)
            continue
        if mine is None:
            continue

        for line, dotted in _targets(rel, tree):
            target = _rel_of(dotted)
            if target is None:
                # `checks/imports.py` is the one that judges whether a name
                # exists; a module that does not resolve is its finding.
                continue
            theirs = mods.owner(target)
            if theirs is None or theirs == mine or theirs == 'core':
                continue
            crossings.setdefault(rel, []).append('%s:%d -> %s (%s)'
                                                 % (rel, line, dotted, theirs))

    check('every file of the package belongs to a mod%s'
          % ('' if not homeless else ': ' + ', '.join(sorted(homeless))),
          not homeless)

    # The assets are not imported, so they are checked by ownership alone.
    assets = []
    src = os.path.join(REPO, mods.SRC)
    for folder, _, files in os.walk(src):
        for name in sorted(files):
            if name.endswith('.py') or name.endswith('.pyc'):
                continue
            rel = os.path.relpath(os.path.join(folder, name), src).replace(os.sep, '/')
            if mods.owner(rel) is None and not mods.unshipped(rel):
                assets.append(rel)
    check('every asset of the package belongs to a mod%s'
          % ('' if not assets else ': ' + ', '.join(sorted(assets))), not assets)

    declared = set(mods.SEAMS) | set(mods.DEBTS)
    found = set(crossings)
    surprises = sorted(crossings[rel][0] for rel in found - declared)
    paid = sorted(declared - found)
    check('no import crosses a mod boundary undeclared%s'
          % ('' if not surprises else ': ' + '; '.join(surprises)), not surprises)
    check('every declared seam and debt still exists%s'
          % ('' if not paid else ', but these are gone and can be deleted from '
             'mods.SEAMS or mods.DEBTS: ' + ', '.join(paid)), not paid)

    unclaimed, absent = _unclaimed_outside_src()
    check('every file the build ships from outside src belongs to a mod%s'
          % ('' if not unclaimed else ': ' + ', '.join(sorted(unclaimed))), not unclaimed)
    if absent:
        print('       not built, so not checked: %s' % ', '.join(absent))

    counts = {}
    for rel, _ in _modules():
        key = mods.owner(rel)
        if key:
            counts[key] = counts.get(key, 0) + 1
    print('       ' + ', '.join('%s %d' % (key, counts.get(key, 0))
                                for key in mods.MODS))
