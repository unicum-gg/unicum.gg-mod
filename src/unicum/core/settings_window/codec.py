"""Settings to window values and back, with nothing in between.

Text and dicts in, values out. The round trip is what the checks hold this
to: anything the page can show has to read back to the setting it came from,
because a value that does not survive the trip is a setting that silently
resets itself the next time the window opens.
"""
from __future__ import absolute_import

import logging

from unicum.core.settings import (AVERAGED, EXTRAS, PANEL_CHOICES,
                             METRICS, MODES,
                             SURFACES,
                             TEXT_SIZE_CHOICES, WINDOWS)
from unicum.core.settings_window.labels import (_ALT_KEYS, _ALT_SCREENS,
                                           _MENU_KEYS, _SURFACE_LABELS,
                                           CARD_VAR, HIDE_BATTLES_VAR,
                                           HIDE_VAR,
                                           SEND_VARS, SHOW_CHOICES,
                                           TEAM_CHOICES, WHEN_CHOICES)
from unicum.core.settings import FIGURE_CHOICES, FIGURED
from unicum.core.settings.validating import _merge

_logger = logging.getLogger('unicum.core.settings_window.codec')

def read_native(text):
    """What the settings tab sends back ("var\tkind\tvalue" a line), as the window's raw values.

    Kinds: d a dropdown's index (offset added), c a checkbox, b a button.
    Returns (raw values, buttons clicked).
    """
    raw, buttons = {}, []
    for line in (text or u'').split(u'\n'):
        parts = line.split(u'\t')
        if len(parts) != 3:
            continue
        var, kind, value = parts
        if kind == u'd':
            try:
                raw[str(var)] = int(value)
            except ValueError:
                continue
        elif kind == u'c':
            raw[str(var)] = value == u'1'
        elif kind == u'b':
            buttons.append(str(var))
    return raw, buttons

def read_peek(text):
    """The tab's peeked values: a choice made but not yet applied.

    Sent on every change, so the preview can show what the choice would
    look like before it is saved. An empty dict means nothing is pending,
    which is also what the tab sends when Apply, OK or Cancel settles it.

    Its lines carry a field more than a change does ("peek\tvar\tkind\t
    value"), which is what keeps `read_native` from reading them as changes
    and saving them: that one counts fields and skips anything that is not
    three.
    """
    peek = {}
    for line in (text or u'').split(u'\n'):
        parts = line.split(u'\t')
        if len(parts) != 4 or parts[0] != u'peek':
            continue
        _, var, kind, value = parts
        if not var:
            # The settling line: everything pending is gone.
            return {}
        if kind == u'd':
            try:
                peek[str(var)] = int(value)
            except ValueError:
                continue
        elif kind == u'c':
            peek[str(var)] = value == u'1'
    return peek


def render_data(settings):
    """Each section's per-render data, keyed by mod, from the settings store.

    The one dynamic section (skirmish) builds its room-order names and keys
    here, through its own `data` method; every other section defines none and
    is left out, so the window and codec default it to None. Computed from the
    store, which the checks do not have: they call the codec with no data, and
    the sections fall back to their own static lists.
    """
    out = {}
    for section in settings.sections():
        getter = getattr(section, 'data', None)
        if getter is not None:
            out[section.KEY] = getter(settings)
    return out


def apply_window(raw, settings, link, section_data=None):
    """A page's values into settings.json, and the site-owned boxes into the link.

    The card's box and the two hiding boxes are not settings: one lives in
    account.json and the others are a row on the site, so none can go through
    `settings.update`. They are read off the same page all the same, because
    to the player they are boxes in the same list.

    `section_data` is the per-section data the page was drawn from: the native
    tab caches it (settings_tab) so a reply reads an index back against the
    list the player actually saw. None recomputes it from the store, which the
    API window does, re-registering its page on every change.
    """
    wanted = raw.get(CARD_VAR)
    if isinstance(wanted, bool) and link is not None and wanted != (not link.card_hidden):
        if wanted:
            link.show_card()
        else:
            link.hide_card()
    hidden = raw.get(HIDE_VAR)
    # On the page for everybody now, so the answer for an account that may
    # not use it is given here rather than by hiding the question. The site
    # would refuse it anyway (403), and `hide_loadouts` only moves the local
    # flag once the site has agreed -- so without this the box would simply
    # tick itself back with no word to the player about why.
    if isinstance(hidden, bool) and link is not None and hidden != link.loadouts_hidden:
        if hidden and not link.supporter:
            from unicum.core.settings_window.labels import supporter_dialog
            supporter_dialog()
            # And put the box back where the site has it: nothing changed,
            # so the tab would not redraw itself and the tick would leave it
            # ticked on a setting that was refused.
            from unicum.core import settings_tab
            settings_tab.repaint()
        else:
            link.hide_loadouts(hidden)
    battles_hidden = raw.get(HIDE_BATTLES_VAR)
    # Absent from the page for a game not linked to an account.
    if (isinstance(battles_hidden, bool) and link is not None
            and battles_hidden != link.battles_hidden):
        link.hide_battles(battles_hidden)
    _apply_uploads(raw, settings)
    if section_data is None:
        section_data = render_data(settings)
    settings.update(from_window(raw, sections=settings.sections(), section_data=section_data))


def _still_sent(kind, uploads):
    """Whether a kind survives the OTHER answers, which only the replay does not.

    A replay is sent as part of a battle (`settings/store.sends_replays`), so
    with the battle results off the replay box commands nothing. Drawing it
    ticked would be a box that says a thing the mod does not do, which is
    worse than a box that moved on its own: so it is drawn off, and
    `_apply_uploads` writes it off, and the two never disagree.
    """
    return bool(uploads['battles']) if kind == 'replays' else True


def _apply_uploads(raw, settings):
    """The three send boxes, written under the account that is signed in.

    Not part of `from_window`, which answers with settings as they are
    spelled on disk: these three are one entry per Wargaming account
    (`core/settings/defaults.py` says why), so the account has to be resolved
    before they can be written at all. A page that drew them always had one;
    a window that sends them without one is answered with a log line rather
    than a guess, because the one guess available -- this install -- is
    exactly what they are not.
    """
    answered = dict((kind, raw[var]) for kind, var in SEND_VARS.items()
                    if isinstance(raw.get(var), bool))
    if not answered:
        return
    account = settings.account()
    if not account:
        _logger.info('the send boxes came back with no account signed in; '
                     'they belong to one, so nothing is written')
        return
    before = settings.uploads(account)
    _pair_the_replays(answered, before)
    if answered != before:
        settings.update({'uploads': {str(account): answered}})


def _pair_the_replays(answered, before):
    """Keep the two boxes a pair: a replay is sent as part of a battle.

    One rule, both ways, and which way it runs is decided by the box the
    player just moved -- `before` is what they were looking at:

      they unticked the battles -> the replays go off with them, because the
          mod is about to send neither and a ticked box that commands
          nothing is a worse thing to show than a box that moved;
      they ticked the replays   -> the battles come on, because asking for
          the file is asking for the battle it rides in. Nobody means "send
          me nothing, but send the replay of it".

    Both at once is a contradiction, and the half that keeps something from
    being sent wins it: that is the half a player cannot undo afterwards.
    """
    if 'battles' not in answered or 'replays' not in answered:
        return
    if answered['battles'] or not answered['replays']:
        return
    if before.get('battles') and not answered['battles']:
        answered['replays'] = False
    else:
        answered['battles'] = True

def to_window(values, card_shown=True, loadouts_hidden=False, battles_hidden=False,
              uploads=None, sections=(), section_data=None):
    """What the window stores for these settings: flat, choices by index.

    `section_data` is each registered section's per-render data, keyed by mod
    (`render_data`): the one dynamic section, skirmish, reads its room-order
    keys out of it. None, or a mod left out, falls that section back to its own
    static list.

    `uploads` is the three answers of the account signed in, as
    `Settings.uploads` gives them, or None for a page that draws no such row
    (nobody signed in, or a client with no link). The keys are left OUT
    rather than defaulted in that case: the window writes back every key it
    was handed, so a default here would be an answer nobody gave.
    """
    window = {CARD_VAR: card_shown, HIDE_VAR: loadouts_hidden,
              HIDE_BATTLES_VAR: bool(battles_hidden),
              'enabled': values['enabled'], 'maxFlags': values['maxFlags'], 'tankButton': values['tankButton'],
              'measurePerformance': values['measurePerformance'],
              'twitchChannel': values['twitch']['channel'],
              'twitchPanel': PANEL_CHOICES.index(values['twitch']['panel']),
              'twitchPanelText': TEXT_SIZE_CHOICES.index(values['twitch']['panelText']),
              'twitchBattleText': TEXT_SIZE_CHOICES.index(values['twitch']['battleText']),
              'twitchBattleChat': values['twitch']['battleChat'],
              'metric': METRICS.index(values['metric']), 'window': WINDOWS.index(values['window']),
              'winrate': EXTRAS.index(values['winrate']), 'battles': EXTRAS.index(values['battles']),
              'winrateDecimal': values['winrateDecimal']}
    if uploads is not None:
        for kind, var in SEND_VARS.items():
            window[var] = bool(uploads[kind]) and _still_sent(kind, uploads)
    for key in _ALT_KEYS:
        window[_alt_key(key)] = 1 if values['altOnly'][key] else 0
    for key in _MENU_KEYS:
        window[_menu_key(key)] = values['contextMenu'][key]
    for mode in MODES:
        teams = values['modes'][mode]
        window[_mode_key(mode)] = _choice_of(TEAM_CHOICES, teams['allies'], teams['enemies'])
    for surface in SURFACES:
        window[_show_key(surface)] = _choice_of(SHOW_CHOICES, values[surface]['rating'], values[surface]['flags'])
    for surface in FIGURED:
        window[_figures_key(surface)] = FIGURE_CHOICES.index(values[surface]['figures'])
    for section in sections:
        section.to_window(values, window, (section_data or {}).get(section.KEY))
    return window

def from_window(raw, sections=(), section_data=None):
    """settings.json changes from what the window sends back.

    `section_data` as in `to_window`: the same per-section data the window drew
    the page from, so the one dynamic section (skirmish) reads an index back
    against the list it was shown, not today's.
    """
    changes = {}
    for key in ('enabled', 'tankButton',
                'measurePerformance', 'winrateDecimal'):
        if isinstance(raw.get(key), bool):
            changes[key] = raw[key]
    context_menu = dict((key, bool(raw[_menu_key(key)])) for key in _MENU_KEYS
                        if isinstance(raw.get(_menu_key(key)), bool))
    if context_menu:
        changes['contextMenu'] = context_menu
    alt_only = dict((key, bool(raw[_alt_key(key)])) for key in _ALT_KEYS
                    if _index(raw.get(_alt_key(key)), WHEN_CHOICES) is not None)
    if alt_only:
        changes['altOnly'] = alt_only
    twitch = {}
    if isinstance(raw.get('twitchChannel'), basestring):
        twitch['channel'] = raw['twitchChannel']
    panel = _index(raw.get('twitchPanel'), PANEL_CHOICES)
    if panel is not None:
        twitch['panel'] = PANEL_CHOICES[panel]
    if isinstance(raw.get('twitchBattleChat'), bool):
        twitch['battleChat'] = raw['twitchBattleChat']
    for var, key in (('twitchPanelText', 'panelText'), ('twitchBattleText', 'battleText')):
        step = _index(raw.get(var), TEXT_SIZE_CHOICES)
        if step is not None:
            twitch[key] = TEXT_SIZE_CHOICES[step]
    if twitch:
        changes['twitch'] = twitch
    if _index(raw.get('metric'), METRICS) is not None:
        changes['metric'] = METRICS[raw['metric']]
    if _index(raw.get('window'), WINDOWS) is not None:
        changes['window'] = WINDOWS[raw['window']]
    for key in ('winrate', 'battles'):
        if _index(raw.get(key), EXTRAS) is not None:
            changes[key] = EXTRAS[raw[key]]
    if isinstance(raw.get('maxFlags'), (int, float)) and not isinstance(raw.get('maxFlags'), bool):
        changes['maxFlags'] = int(raw['maxFlags'])
    for surface in SURFACES:
        index = _index(raw.get(_show_key(surface)), SHOW_CHOICES)
        if index is not None:
            _, rating, flags = SHOW_CHOICES[index]
            changes[surface] = {'rating': rating, 'flags': flags}
            if surface in AVERAGED:
                changes[surface]['average'] = rating
    for surface in FIGURED:
        index = _index(raw.get(_figures_key(surface)), FIGURE_CHOICES)
        if index is not None:
            # Into whatever this surface already has in `changes`, not over
            # it: the show dropdown above writes its own dict for the same
            # surface, and the last one to assign would win.
            changes.setdefault(surface, {})['figures'] = FIGURE_CHOICES[index]
    modes = {}
    for mode in MODES:
        index = _index(raw.get(_mode_key(mode)), TEAM_CHOICES)
        if index is not None:
            _, allies, enemies = TEAM_CHOICES[index]
            modes[mode] = {'allies': allies, 'enemies': enemies}
    if modes:
        changes['modes'] = modes
    for section in sections:
        # Deep-merged, not replaced: a section can own one key of a dict the
        # core also writes (minimap's `altOnly['minimap']` beside the ratings'
        # own alt keys), and a plain update would drop the core's half.
        _merge(changes, section.from_window(raw, (section_data or {}).get(section.KEY)))
    return changes

def _show_key(surface):
    return surface + 'Show'


def _figures_key(surface):
    return surface + 'Figures'

def _mode_key(mode):
    return 'mode%s' % (mode[0].upper() + mode[1:])

def _alt_key(key):
    return 'altOnly' + key.capitalize()

def _menu_key(key):
    return 'contextMenu' + key.capitalize()

def _choice_of(choices, first, second):
    """The index of the (label, first, second) option in `choices` matching two switches."""
    for index, (_, a, b) in enumerate(choices):
        if a == first and b == second:
            return index
    return 0

def _index(value, options):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < len(options):
        return int(value)
    return None
