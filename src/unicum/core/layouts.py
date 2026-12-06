"""The resource id a Gameface view needs, read off the client that publishes it.

A view the mod draws in the game's modern UI -- the tank page button, the
Twitch window, the ratings on the results and Tab screens -- has to name a
*layout id*, a number the client assigns to the HTML it will load. The client
assigns it itself: it reads `gui/gen_resources/*.json` in C++ as it starts,
before any mod's Python runs, and publishes each entry under `R.mods.<...>`.

There was a second road, and this module used to try both. net.openwg.gameface
merged `mods/configs/res_map/` entries into the client's map and answered
`res_id_by_key`. That road is not deprecated, it is gone: from 1.2.2 openwg
gates its whole res_map half behind `CURRENT_REALM != 'RU'` and leaves a stub
that warns once and returns INVALID_RES_ID, which is -1, always. The released
zip carries 1.2.2, so on EU, NA and ASIA the fallback could not have answered
even in principle. Measured in the client over seventeen sessions: the views
registered forty-nine times, and this module never once said a word.

Two traps the deleted road left behind, written down rather than rediscovered:

  the warning  "res_map modification is handled natively, please refrain from
               using it and migrate to native R.* accessors" is openwg's own
               message, not the client's. `res_map` appears nowhere in
               WorldOfTanks.exe, nor in any of the 12948 entries of
               scripts.pkg.
  the realm    What chose between the two roads was never the client version,
               which is what the comment here used to say. It was the realm,
               in openwg's own module-level `if`.

openwg is still required and still bundled, for the Gameface injector and the
three `gui/gameface/mods/libs/*.js` our own modules import by relative path
(src/unicum/core/tank_button/__init__.py). A layout id is the one thing it no
longer gives us.
"""
import logging

_logger = logging.getLogger('unicum.core.layouts')

# What `INVALID_RES_ID` means, without importing it. It lived in
# gui.impl.gen_utils, which 2.4.1.0 keeps but which a later client may not, and
# a module-level import of a name that disappears takes the whole package down.
# It has been -1 for as long as the resource system has existed.
_INVALID = -1


def layout_id(key):
    """The id published under `R`, or None when this client has no such entry.

    `key` is the dotted path the declaration gives, `R.mods...` included, so
    the JSON and the code name the same thing and a typo shows up as a log line
    rather than as a view that silently never opens.

    None is the honest answer and the caller says what is lost by it. It
    happens for real: the client reads the declarations of the archives it
    found as it started, so one installed while the client was running has no
    entry until the next start.
    """
    try:
        from gui.impl.gen import R
    except ImportError:
        return None
    node = R
    for step in key.split('.')[1:]:  # past the leading R
        node = getattr(node, step, None)
        if node is None:
            return None
    try:
        found = node()
    except TypeError:
        # A branch rather than a leaf: the declaration and the client disagree
        # about the shape of this path, which is worth saying out loud.
        _logger.warning('%s is not a layout id in this client', key)
        return None
    return found if found != _INVALID else None
