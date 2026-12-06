"""The battle results screen as a canvas a core surface can draw on.

THE PROBLEM THIS SOLVES. The results view takes ONE child view -- an app's
service layer holds one, and a second destroys the first -- and the archive
that installs it is Statistics (`statistics/battle_results.py`), because what
it was built for is the ratings beside the names. The core may not import a
mod, and the core now has something of its own to draw on that screen: the
offer to rate the tank just played, at the moment the player is looking at what
it did.

So the core does not install a second view. It leaves its script and its state
here, and whoever owns that canvas picks them up: one registry, read by the
mod, written by the core. The direction is the one `tools/checks/boundaries.py`
enforces, and nothing here knows who reads it.

WHAT THAT COSTS, AND WHY IT IS THE RIGHT COST. A player with the core and no
Statistics archive sees no prompt on the results screen -- there is no canvas
to draw on, and making one would take the slot that archive needs. They still
get the card in the garage, which is the same offer thirty seconds later. The
alternative was for the core to own the results view and have the mod
contribute to it, which is the shape the canvas rule points at and a refactor
of a working surface that nothing here needs.
"""
from __future__ import absolute_import

import json
import logging

from unicum.core import resources

_logger = logging.getLogger('unicum.core.results_canvas')

#: (name, script, style) per contributor, in the order they registered.
_assets = []

#: Each contributor's share of the state, merged at the top level: a
#: contributor owns the keys it names and nothing else.
_parts = {}


def follow_assets(name, script, style=None):
    """Put one surface's script, and its stylesheet, on the results screen.

    Paths are package-relative, as `resources.py` takes them. Registering the
    same name again replaces it, which is what a reload does.
    """
    entry = (name, script, style)
    for index, (known, _script, _style) in enumerate(_assets):
        if known == name:
            _assets[index] = entry
            return
    _assets.append(entry)


def asset_sources():
    """Every file the registered code is made of, to tell when one changed."""
    paths = []
    for _name, script, style in _assets:
        paths.append(script)
        if style:
            paths.append(style)
    return paths


def assets():
    """[(name, script path, style path or None)], for whoever composes them."""
    return list(_assets)


def parts():
    """[(name, script text)] for every surface whose file reads.

    Read here rather than by the owner of the canvas, for two reasons. A
    contributor whose file is missing costs itself and not the screen, which
    keeps drawing the rest; and the owner composes one list, so adding a
    surface here changes nothing there.
    """
    out = []
    for name, script, _style in _assets:
        text = resources.read(script)
        if text is None:
            _logger.warning('%s: %s is not in the package', name, script)
            continue
        out.append((name, text.decode('utf-8')))
    return out


def styles():
    """The stylesheet of every surface that registered one, as text."""
    sheets = []
    for _name, _script, style in _assets:
        text = resources.read(style) if style else None
        if text is not None:
            sheets.append(text.decode('utf-8'))
    return sheets


def set_state(name, part):
    """Put one surface's share of the results screen's state.

    Nothing is pushed from here: the owner of the canvas publishes on its own
    clock, and reads `state_text(screen)` when it does.

    `part` is either that share, or a function of the screen being published
    for that returns it. A surface whose card is about the tank just played
    needs the second one: this screen is per battle, it is drawn for a battle
    reopened from the notification centre days later just the same, and
    nothing in the core can work out which one a given screen is about.
    """
    _parts[name] = part


def state_text(screen=None):
    """Every share merged, as the one JSON string that screen reads.

    `screen` is what the canvas' owner knows about the one it is publishing
    for -- `{'vehicle': <compact descriptor>}`, the tank the battle was fought
    in -- handed to every share that is a function of it.

    One contributor raising costs itself and not the screen, which is the same
    bargain `parts()` makes for the scripts: the state of the others still
    goes out.
    """
    merged = {}
    for name, share in _parts.items():
        try:
            merged.update(share(screen) if callable(share) else share)
        except Exception:
            _logger.exception('%s could not say what to draw on this screen', name)
    return json.dumps(merged, sort_keys=True)
