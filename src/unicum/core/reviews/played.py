"""How much of a vehicle this account has played, read from the client itself.

Its only job is to decide whether an opinion is worth ASKING for. The site
decides whether it counts, on its own snapshot of the account, and that is the
number a vote is signed with -- this cannot and must not replace it. But asking
the server about every tank a carousel holds, to find out that the player has
never taken most of them out, would be a request per vehicle for an answer the
client already has on disk.

The dossier cache is that answer: the client syncs it once at login and the
garage draws its own Service Record from it, so reading it costs no request and
no wait on the thread that draws the hangar.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.core.reviews.played')


def battles(int_cd, items=None):
    """Random battles fought in a vehicle, or None when the client will not say.

    Random battles, because that is the set the site's own per-vehicle record
    is built from: Wargaming publishes `statistics.all` per tank and the
    eligibility gate counts those. A number from another block would disagree
    with the server about the same tank.

    None rather than zero for anything unreadable, and the two are different
    facts: zero is a tank never taken out, and None is a client that did not
    answer -- a patch that moved the accessor, a dossier not synced yet. The
    caller offers nothing on None, which is the quiet failure, where a zero
    would have claimed the player has never played a tank they may have
    mastered.
    """
    if items is None:
        try:
            from helpers import dependency
            from skeletons.gui.shared import IItemsCache
            items = dependency.instance(IItemsCache).items
        except Exception:
            _logger.debug('no items cache to read a dossier from', exc_info=True)
            return None
    try:
        dossier = items.getVehicleDossier(int_cd)
    except Exception:
        _logger.debug('could not read the dossier of %s', int_cd, exc_info=True)
        return None
    if not dossier:
        return None
    # Both blocks are asked, in the order `build.mark_record` asks them and for
    # the same reason: `getRandomStats` is what the garage reads, and a client
    # that answers from `getTotalStats` alone would otherwise look like a tank
    # never played.
    for block in ('getRandomStats', 'getTotalStats'):
        reader = getattr(dossier, block, None)
        if reader is None:
            continue
        try:
            count = reader().getBattlesCount()
        except Exception:
            continue
        if isinstance(count, (int, float)) and not isinstance(count, bool):
            return int(count)
    return None
