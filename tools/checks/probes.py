"""A developer's probe must never ship, and must never take the core down.

Both properties are things the code now relies on, so they are asserted here
rather than remembered.

SHIPPING ONE HAS ALREADY HAPPENED: `tools/mods.py` records `maneuvers_probe`
being swept into a commit about badge columns. A probe reads the client's own
state and writes it wherever its author found convenient, and a player's
archive is the last place that belongs, so the manifest is what keeps it out
and this is what keeps the manifest honest.

TAKING THE CORE DOWN IS THE OPPOSITE OF THE RULE every feature follows:
`start()` rolls back on failure so a half-installed load never orphans its
patches. A probe is exempt on purpose -- a throwaway module answering one
question is not worth a player's client coming up without its flags -- and an
exemption nobody checks is one somebody tidies away.
"""

import ast
import os

from checks.common import check, REPO

import mods

#: Python 2.7 names the node TryExcept; `ast.Try` arrived with Python 3.
_TRY = getattr(ast, 'Try', None) or ast.TryExcept


def _core():
    path = os.path.join(REPO, 'src', 'unicum', '__init__.py')
    with open(path) as handle:
        return ast.parse(handle.read(), path)


def _declared(tree):
    """The names in `_PROBES`, as the core's own source gives them."""
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        names = [t.id for t in node.targets if isinstance(t, ast.Name)]
        if '_PROBES' not in names:
            continue
        if not isinstance(node.value, (ast.Tuple, ast.List)):
            return None
        return [item.s for item in node.value.elts if isinstance(item, ast.Str)]
    return None


def _in_tree():
    """Every `*_probe.py` module sitting in the package."""
    root = os.path.join(REPO, 'src', 'unicum')
    found = []
    for folder, _, names in os.walk(root):
        for name in names:
            if name.endswith('_probe.py'):
                full = os.path.join(folder, name)
                found.append(os.path.relpath(full, root).replace(os.sep, '/'))
    return sorted(found)


def _installer(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == '_install_probe':
            return node
    return None


def _catches_everything(handler):
    if handler.type is None:
        return True
    return isinstance(handler.type, ast.Name) and handler.type.id == 'Exception'


def _calls_install(body):
    for node in body:
        for inner in ast.walk(node):
            if (isinstance(inner, ast.Call)
                    and isinstance(inner.func, ast.Attribute)
                    and inner.func.attr == 'install'):
                return True
    return False


def check_probes():
    """Declared, unshipped, and unable to roll the core back."""
    tree = _core()
    declared = _declared(tree)
    check('the core declares its probes in a readable _PROBES', declared is not None)

    # A probe named by the core but owned by a mod would be built into that
    # mod's archive, which is exactly the accident this guards.
    shipped = [name for name in declared
               if not mods.unshipped('unicum/%s.py' % name)]
    check('every probe the core names is in mods.UNSHIPPED%s'
          % ('' if not shipped else ': ' + ', '.join(sorted(shipped))), not shipped)

    present = _in_tree()
    # One in the tree that nothing names installs on no machine at all: either
    # it is dead and goes, or the core was meant to name it.
    orphans = [path for path in present
               if path[:-3] not in declared]
    check('every probe in the tree is named in _PROBES%s'
          % ('' if not orphans else ': ' + ', '.join(orphans)), not orphans)

    loose = [path for path in present if not mods.unshipped('unicum/' + path)]
    check('every probe in the tree is in mods.UNSHIPPED%s'
          % ('' if not loose else ': ' + ', '.join(loose)), not loose)

    func = _installer(tree)
    check('the core has an _install_probe', func is not None)
    guarded = any(_calls_install(node.body)
                  and any(_catches_everything(h) for h in node.handlers)
                  for node in ast.walk(func) if isinstance(node, _TRY))
    check('a probe that raises is caught instead of rolling the core back', guarded)
    print('       %d declared, %d in this checkout: %s'
          % (len(declared), len(present), ', '.join(present) or 'none'))
