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
import re
import shutil
import subprocess
import sys
import tempfile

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


#: What the core-alone child prints when it has done each thing asked of it.
_ALONE = ('core alone started', 'absent product skipped', 'core alone stopped clean')

_CHILD = '''"""Run by check_core_alone in a tree stripped to the core archive."""
import os, sys
sys.path.insert(0, sys.argv[1])
from checks.client import install_fake_client
from checks.common import FLAG_CODES
from checks.engine import FakeBigWorld
work, src = sys.argv[2], sys.argv[3]
os.chdir(work)
flags = os.path.join(work, 'res_mods', '2.4.0.0', 'gui', 'maps', 'icons', 'unicum', 'flags')
os.makedirs(flags)
for code in FLAG_CODES:
    open(os.path.join(flags, code + '.png'), 'wb').close()
bigworld = FakeBigWorld()
install_fake_client(bigworld)
sys.path.insert(0, src)
import unicum
unicum.start(product='core')
assert unicum._core is not None and not unicum._products, unicum._products
print('core alone started')
unicum.start(product='statistics')
assert not unicum._products, unicum._products
print('absent product skipped')
unicum.stop()
assert unicum._core is None and not bigworld.scheduled, bigworld.scheduled
print('core alone stopped clean')
'''


def check_core_alone():
    """The core starts with no product module on disk, which is the whole point.

    The property every other piece of the split rests on, and the one a test
    inside this process cannot ask: `unicum` is already imported here, from
    the whole tree. So the tree is copied, everything a product owns is
    deleted, and the question is put to a child interpreter.

    What it must survive is a player who unzipped the core and nothing else:
    the core comes up, asking for a product that is not installed leaves it
    uninstalled rather than raising, and stopping leaves nothing queued.
    """
    work = tempfile.mkdtemp(prefix='unicum-core-alone-')
    try:
        src = os.path.join(work, 'src')
        shutil.copytree(os.path.join(REPO, 'src'), src)
        kept, dropped = 0, 0
        for folder, _, files in os.walk(os.path.join(src, 'unicum'), topdown=False):
            for name in files:
                path = os.path.join(folder, name)
                rel = os.path.relpath(path, src).replace(os.sep, '/')
                if rel.endswith('.pyc'):
                    os.remove(path)
                    continue
                if products.owner(rel) in (None, 'core'):
                    kept += 1
                else:
                    os.remove(path)
                    dropped += 1
            if not os.listdir(folder):
                os.rmdir(folder)
        child = os.path.join(work, 'core_alone.py')
        with open(child, 'w') as handle:
            handle.write(_CHILD)
        done = subprocess.Popen(
            [sys.executable, child, os.path.join(REPO, 'tools'), work, src],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = done.communicate()[0]
        said = [line.strip() for line in out.splitlines()]
        missing = [want for want in _ALONE if want not in said]
        check('the core starts with no product module on disk (%d core files, %d removed)%s'
              % (kept, dropped,
                 '' if not missing else ': ' + out[-600:].decode('utf-8', 'replace')),
              done.returncode == 0 and not missing)
    finally:
        shutil.rmtree(work, ignore_errors=True)


#: A package-relative resource path, as `resources.py` takes them: forward
#: slashes, under a product's own `web/` or the core's.
_ASSET = re.compile(r'^(?:\w+/)?web(?:/[\w.-]+)*$')


def check_package_assets():
    """Every asset path written in the code points at a file that is there.

    The one class of reference no other check can see. `resources.read` takes
    a string relative to the package and answers None when the file is
    nowhere, and its callers log what they lost and carry on, so a path that
    moved shows up as a surface that quietly stopped drawing. Moving the
    products' `web/` trees in with their code is exactly the move that breaks
    them, and there is no import to catch it.
    """
    src = os.path.join(REPO, products.SRC, 'unicum')
    missing, seen = [], 0
    for folder, _, files in os.walk(os.path.join(REPO, products.SRC)):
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
                    rel = os.path.relpath(path, os.path.join(REPO, products.SRC))
                    missing.append('%s names %s' % (rel.replace(os.sep, '/'), value))
    check('every asset path the code names exists (%d checked)%s'
          % (seen, '' if not missing else ': ' + '; '.join(sorted(missing))), not missing)


def check_product_entry():
    """The entry a product ships asks for ITS product, by keyword.

    `start` takes the generation first, because the dev bootstrap already
    installed in a client passes it positionally. So a product entry that
    sends its name positionally puts it in the generation and leaves `product`
    None, which makes start() do the FULL start: every archive's entry then
    tears the others down and rebuilds them, and the log says
    `generation=reload`. That shipped, and the only sign of it was that one
    line.
    """
    path = os.path.join(REPO, 'dev', 'mod_unicum_product.py.in')
    with open(path) as handle:
        text = handle.read()
    check('the product entry starts its own product by keyword',
          'unicum.start(product=PRODUCT)' in text
          and 'unicum.start(PRODUCT)' not in text)
    check('and stops it by name, which stop() takes first',
          'unicum.stop(PRODUCT)' in text)
