"""The product boundaries, enforced.

`tools/products.py` says which product owns each file. This reads every import
in the tree and fails when one crosses a boundary it may not: a product
reaching into another product, or the core reaching into any of them.

Direction is the whole rule. A product may take anything from the core, which
is why the core is the condition of installing a product at all. The core may
take nothing from a product, because a core that needs one is not a core: it
would ship an archive that does not work on its own and every product's zip
would carry a dependency nobody declared.

Products may not see each other either, and that is the rule the split is
really about. A player installs Ratings without Twitch, so a deferred import
of `twitch_panel` from a ratings module is not a style question: it is an
ImportError on a machine that does not have that archive, caught and retried
forever by exactly the kind of silent loop `checks/imports.py` was written
for.

The crossings that exist today are declared in `DEBTS`, and this asserts that
list exactly: a new crossing fails the build, and so does a debt that has
been paid and not deleted.
"""
from __future__ import absolute_import

import ast
import os

from checks.common import check, REPO
from checks.imports import _module_file, _modules

import products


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
    # rel is like 'unicum/battle/flags.py'; its package is 'unicum.battle'.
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
                # `from unicum.api import entry` names the submodule, not a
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
    return os.path.relpath(path, os.path.join(REPO, products.SRC)).replace(os.sep, '/')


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
                if products.not_shipped(rel) or products.shipper(rel):
                    continue
                unclaimed.append(rel)
    return unclaimed, absent


def check_products():
    """Every file belongs to one product, and no import crosses a boundary."""
    homeless, crossings = [], {}

    for rel, tree in _modules():
        mine = products.owner(rel)
        if mine is None and not products.unshipped(rel):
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
            theirs = products.owner(target)
            if theirs is None or theirs == mine or theirs == 'core':
                continue
            crossings.setdefault(rel, []).append('%s:%d -> %s (%s)'
                                                 % (rel, line, dotted, theirs))

    check('every file of the package belongs to a product%s'
          % ('' if not homeless else ': ' + ', '.join(sorted(homeless))),
          not homeless)

    # The assets are not imported, so they are checked by ownership alone.
    assets = []
    src = os.path.join(REPO, products.SRC)
    for folder, _, files in os.walk(src):
        for name in sorted(files):
            if name.endswith('.py') or name.endswith('.pyc'):
                continue
            rel = os.path.relpath(os.path.join(folder, name), src).replace(os.sep, '/')
            if products.owner(rel) is None and not products.unshipped(rel):
                assets.append(rel)
    check('every asset of the package belongs to a product%s'
          % ('' if not assets else ': ' + ', '.join(sorted(assets))), not assets)

    declared = set(products.SEAMS) | set(products.DEBTS)
    found = set(crossings)
    surprises = sorted(crossings[rel][0] for rel in found - declared)
    paid = sorted(declared - found)
    check('no import crosses a product boundary undeclared%s'
          % ('' if not surprises else ': ' + '; '.join(surprises)), not surprises)
    check('every declared seam and debt still exists%s'
          % ('' if not paid else ', but these are gone and can be deleted from '
             'products.SEAMS or products.DEBTS: ' + ', '.join(paid)), not paid)

    unclaimed, absent = _unclaimed_outside_src()
    check('every file the build ships from outside src belongs to a product%s'
          % ('' if not unclaimed else ': ' + ', '.join(sorted(unclaimed))), not unclaimed)
    if absent:
        print('       not built, so not checked: %s' % ', '.join(absent))

    counts = {}
    for rel, _ in _modules():
        key = products.owner(rel)
        if key:
            counts[key] = counts.get(key, 0) + 1
    print('       ' + ', '.join('%s %d' % (key, counts.get(key, 0))
                                for key in products.PRODUCTS))


def check_one_product(bigworld):
    """A product installs on its own, and comes back off without the others.

    The capability the whole split rests on, exercised rather than reasoned
    about: a player who unzipped one product has the core and that product
    and nothing else, and the client calls `fini` on each archive in an order
    nobody controls.
    """
    import unicum

    # What stays queued with the mod down belongs to the bootstrap, not to it:
    # the source watcher outlives every load, which is the point of it. So the
    # question is never "is anything scheduled" but "is anything of the mod's
    # still scheduled", and this is the baseline that answers it.
    unicum.stop()
    outside = len(bigworld.scheduled)

    unicum.start(product='twitch')
    check('one product brings the core up with it', unicum._core is not None)
    check('and installs itself and nothing else', list(unicum._products) == ['twitch'])

    unicum.stop('twitch')
    check('stopping a product leaves the core standing',
          unicum._core is not None and not unicum._products)
    unicum.stop()
    check('and stop() then closes the core, leaving nothing of its own queued',
          unicum._core is None and len(bigworld.scheduled) == outside)

    # Back to the whole mod: every check after this one expects it installed.
    unicum.start()
    check('every product is installed again', len(unicum._products) == len(unicum._PRODUCTS))
