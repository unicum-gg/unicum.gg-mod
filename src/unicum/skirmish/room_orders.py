"""The names the detachment member list's orders go by, in one place.

That list is sorted through a dropdown the AS3 draws
(as3/src/unicum/MembersSection.as), and its orders are named in two places: in
the room itself, and in the settings window where a player pins the order a
room opens in.

They used to be named twice over and differently. The room built its names
from the client's own strings and the rating the player had chosen, so it read
"By 30d WNX" in their language; the settings window carried a fixed English
list of its own, so the same order read "By unicum.gg rating" there. One list,
two vocabularies, and only one of them followed the player's language.

So the naming lives here and both callers ask for it. In `skirmish/` now that
both are the mod's own: the room sort (sorting.py) and the sort dropdown's
options (settings.py, through the section's data channel). It lived in the core
while the core's settings window drew that dropdown itself; the section draws it
now, so the one reader outside the mod is gone and this came with it. It still
needs only the client's own strings and the rating the room shows, reading the
latter through the settings object the core hands in.
"""
from __future__ import absolute_import

from gui.impl import backport
from gui.impl.gen import R

#: The room's six orders, in the dropdown's order. The same tuple the AS3
#: holds as MODES and `settings/defaults.py` holds inside ROOM_SORT_CHOICES,
#: which carries 'last' in front of them for the settings window.
ORDERS = ('default', 'vehicle', 'status', 'name', 'score', 'rating')

#: What the settings window calls "the order I last picked", which is not an
#: order of the room's and so has no name there.
LAST_PICKED = 'Last one I picked'

#: The orders a settings window may offer, as ROOM_SORT_CHOICES does, but
#: without the one the room is not offering. The window sends a choice back
#: as an INDEX, so whatever names the labels must name the keys too: a list
#: one shorter than the tuple it is read against puts a player's pin on
#: somebody else's order.


def rating_label(settings, installed=None):
    """The rating the room shows, as "30d WNX", or None when nothing fetches one.

    The ratings in that room come from the Statistics archive, and the figure a
    member is sorted by is the one it draws. Without it installed no member ever
    gets a rating and the order that sorts by one can never do anything, so it
    is left out rather than named -- in the room and in the settings window
    alike -- and the settings say what a player ASKED for, not what they have.

    Built here from the metric and period the settings carry, not asked of a
    ratings reader: those readers are the Statistics archive's now (its store is
    the half of the old core store that drew), and a mod may not import another.
    The settings carry the keys once Statistics has registered them, which the
    `installed` gate is what promises. The same format the badges go by: a
    30-day WN rating reads "30d WNX", a career-only one (PR, WTR) its bare name.

    `installed` is `unicum.installed()` unless a caller names it, which is
    the checks: they drive this without starting the mods.
    """
    if installed is None:
        from unicum import installed as what_is_up
        installed = what_is_up()
    if 'statistics' not in installed:
        return None
    try:
        # Nothing when the room shows no rating: flags only, or the mod is off.
        if not (settings['enabled'] and settings['skirmishRoom']['rating']):
            return None
        metric, window = settings['metric'], settings['window']
    except KeyError:
        return None
    from unicum.core.settings import CAREER_ONLY
    prefix = u'30d ' if (metric not in CAREER_ONLY and window == 'recent') else u''
    return prefix + metric.upper()


def room_labels(rating_label):
    """The six orders as the room names them, as a list.

    An empty entry is an order the room leaves out: 'score' without a rating
    to sort by. `rating_label` is `Settings.label('skirmishRoom')`, which is
    None exactly then.
    """
    sort = R.strings.prebattle.labels.sort
    client = [backport.text(resource())
              for resource in (sort.byOrder, sort.byVehicles, sort.byStatus, sort.byName)]
    score = u'By %s' % rating_label if rating_label else u''
    return client + [score, u'By rating']


def room_text(rating_label):
    """The same six, newline separated, which is how the AS3 reads them."""
    return u'\n'.join(room_labels(rating_label))


def opening_labels(rating_label):
    """What the settings window offers, in `opening_choices` order.

    Seven with a rating to sort by, six without: an order the room is not
    offering is not offered here either, rather than named after a rating
    nobody fetches. `opening_choices` drops the same one, so the index the
    window sends back still lands on the order whose name was clicked.
    """
    return [LAST_PICKED] + [name for name in room_labels(rating_label) if name]


def opening_choices(rating_label):
    """The keys behind `opening_labels`, in the same order."""
    from unicum.core.settings.defaults import ROOM_SORT_CHOICES
    if rating_label:
        return ROOM_SORT_CHOICES
    return tuple(key for key in ROOM_SORT_CHOICES if key != 'score')
