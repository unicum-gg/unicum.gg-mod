# -*- coding: utf-8 -*-
"""The ratings rows of the settings page, owned by the mod, both renderers.

The settings window draws the same page twice: once for izeberg's
modsSettingsApi (`core/settings_window/page.py`) and once for the client's own
tab (`core/settings_window/native.py`). The ratings block was written out in
both, inline, when the core still owned ratings. It is this mod's now, so it is
here, written once per renderer against the same primitives the core hands
every section through `ctx`.

`page(ctx, data)` RETURNS the rows, split into the garage column and the battle
column, because the API page lays sections across two columns. `native(ctx,
data)` CALLS the primitives for their side effect, a line at a time, because the
native tab is one stream of text. The split is the only difference; the rows are
the same rows in the same order.

The preview rows ride in through `data`, computed by the section's `data()` from
the badges and flag files the mod handed over at install. A renderer that cannot
draw a preview (the core before the mod is up) simply passes none, and the row
is left out rather than the window failing to open.
"""
from __future__ import absolute_import

from unicum.core.settings import EXTRAS, MAX_FLAGS, METRICS, MODES, WINDOWS
from unicum.core.settings_window.labels import (_ALT_SCREENS, _EXTRA_LABELS,
                                                _FIGURES_TOOLTIP, _GARAGE_SURFACES,
                                                _MODE_LABELS, _MODES_TOOLTIP,
                                                _RESULTS_FIGURES_TOOLTIP, _SURFACE_LABELS,
                                                _TAB_TOOLTIP, _WINDOW_LABELS,
                                                FIGURE_LABELS, FIGURES_LABEL,
                                                RESULTS_FIGURES_LABEL, SHOW_CHOICES,
                                                TEAM_CHOICES, WHEN_CHOICES)
from unicum.statistics import preview as preview_lib
from unicum.statistics.settings import _alt_key, _figures_key, _mode_key, _show_key

#: Every surface the preview draws a sample row for: the five garage screens and
#: the battle. `data()` asks for one per surface, and each renderer draws
#: whichever ones its column carries.
PREVIEW_SURFACES = _GARAGE_SURFACES + ('battle',)

# The ratings tooltips that sat inline in the API page. The results, figures,
# modes and tab tooltips are shared data in the core's labels (a battle screen
# heads its columns with the same words), imported above; these five are the
# window's alone and moved here with the rows they belong to.
_RATING_TOOLTIP = ('{HEADER}Rating{/HEADER}{BODY}WN7, WN8 and WNX are unicum.gg\'s own, computed '
                   'from a player\'s per-vehicle records. PR and WTR are Wargaming\'s own: one '
                   'figure for a whole career, the second being the rating the client itself '
                   'shows.{/BODY}')
_PERIOD_TOOLTIP = ('{HEADER}Rating period{/HEADER}{BODY}Last 30 days falls back to overall while the '
                   '30-day value is not computed yet. PR and WTR have no 30-day value at all, so '
                   'they stay career figures whatever is chosen here.{/BODY}')
_WINRATE_TOOLTIP = ('{HEADER}Win rate{/HEADER}{BODY}Drawn beside the rating, wherever the rating is '
                    'drawn, in grey so the badge stays what you read first. Its period is its own: a '
                    'rating reads as form, a win rate is usually wanted over a whole career.{/BODY}')
_WINRATE_DECIMAL_TOOLTIP = ('{HEADER}Win rate to a tenth{/HEADER}{BODY}Draws 58.7% instead of 59%. Off by '
                            'default: the rating badge beside it is a whole number too, and a tenth of a '
                            'point is not something you read at a glance.{/BODY}')
_BATTLES_TOOLTIP = ('{HEADER}Battles{/HEADER}{BODY}How many battles the player has, beside the rating. '
                    'Shortened past ten thousand everywhere it is drawn: 23k rather than 23 184. The '
                    'badge is an image and each distinct number is a file, so counting to the unit '
                    'past ten thousand would write thousands of them into your game folder.{/BODY}')
_SKIRMISH_TOOLTIP = ('{HEADER}Skirmish room{/HEADER}{BODY}While Alt is held, the members ratings and '
                     'flags show, and the average of the detachment with them. The order they are '
                     'sorted in stays whatever you chose.{/BODY}')


def _joined(rows):
    """(drawn row, ...): each row as one field, its caption in front of it.

    A tab character would be read as the end of a field in the native page, so
    it never appears in one. Captions are this module's own words and a
    surface's own label, so there is nothing to escape, and the badges that
    follow are the mod's own markup.
    """
    out = []
    for caption, markup in rows:
        if not markup:
            continue
        out.append(u'%s   %s' % (caption, markup) if caption else markup)
    return tuple(out)


def preview_rows(drawing, surface):
    """The sample rows for one screen, drawn as that screen will draw it.

    `drawing` is (badges, textures, reader) or None; None until the mod has
    built the badges, which is every moment before it is up. The rows are the
    same calls on the same objects a battle draws with, given one made-up
    player (`statistics/preview.py`), so a row that changes in battle changes
    here the same day.
    """
    if not drawing:
        return ()
    badges, textures, settings = drawing
    return _joined(preview_lib.lines(badges, textures, settings, surface))


def page(ctx, data):
    """The ratings rows for the API page, as {'garage': [...], 'battle': [...]}.

    The core lays the garage rows into the first column and the battle rows
    into the second, at the place the ratings block always held.
    """
    choice, checkbox = ctx['choice'], ctx['checkbox']
    stepper, preview, spacer = ctx['stepper'], ctx['preview'], ctx.get('spacer')
    previews = data.get('preview', {})

    def show(surface):
        return choice(_SURFACE_LABELS[surface], _show_key(surface), [c[0] for c in SHOW_CHOICES])

    garage = [
        choice('Rating', 'metric', [metric.upper() for metric in METRICS], _RATING_TOOLTIP),
        choice('Period', 'window', [_WINDOW_LABELS[w] for w in WINDOWS], _PERIOD_TOOLTIP),
        choice('Win rate', 'winrate', [_EXTRA_LABELS[e] for e in EXTRAS], _WINRATE_TOOLTIP),
        checkbox('Win rate to a tenth', 'winrateDecimal', _WINRATE_DECIMAL_TOOLTIP),
        choice('Battles', 'battles', [_EXTRA_LABELS[e] for e in EXTRAS], _BATTLES_TOOLTIP),
        stepper('Flags per player or clan', 'maxFlags', 1, MAX_FLAGS),
    ]
    if spacer:
        garage.append(spacer())
    for surface in _GARAGE_SURFACES:
        garage.append(show(surface))
        garage.extend(preview(row) for row in previews.get(surface, ()))
    garage.append(choice(RESULTS_FIGURES_LABEL, _figures_key('battleResults'),
                         list(FIGURE_LABELS), _RESULTS_FIGURES_TOOLTIP))
    garage.extend([
        choice('Skirmish room: when', _alt_key('skirmishRoom'), WHEN_CHOICES, _SKIRMISH_TOOLTIP),
        choice('Stronghold: when', _alt_key('stronghold'), WHEN_CHOICES),
        choice('Battle results: when', _alt_key('results'), WHEN_CHOICES),
    ])
    if spacer:
        garage.append(spacer())

    battle = [
        show('battle'),
        choice(FIGURES_LABEL, _figures_key('battle'), list(FIGURE_LABELS), _FIGURES_TOOLTIP),
    ]
    battle.extend(preview(row) for row in previews.get('battle', ()))
    if spacer:
        battle.append(spacer())
    battle.extend(choice(_MODE_LABELS[mode], _mode_key(mode), [c[0] for c in TEAM_CHOICES],
                         _MODES_TOOLTIP if mode == MODES[0] else None) for mode in MODES)
    if spacer:
        battle.append(spacer())
    battle.extend(choice(label, _alt_key(key), WHEN_CHOICES, _TAB_TOOLTIP if key == 'tab' else None)
                  for key, label in _ALT_SCREENS)
    return {'garage': garage, 'battle': battle}


def native(ctx, data):
    """The same rows for the native tab, emitted a line at a time.

    One sub-tab, the same groups in two columns as the API page's two columns,
    a line a setting. The battle rows come first (In battle), then the garage
    rows (In the garage), then the per-mode choices, which is the native tab's
    own order and the one it always drew the ratings in.
    """
    tab, group, dropdown, checkbox = ctx['tab'], ctx['group'], ctx['dropdown'], ctx['checkbox']
    preview, stepper = ctx['preview'], ctx['stepper']
    previews = data.get('preview', {})

    def show(surface):
        dropdown(_SURFACE_LABELS[surface], _show_key(surface), [c[0] for c in SHOW_CHOICES])

    def previews_of(surface):
        for row in previews.get(surface, ()):
            preview(row)

    tab(u'Statistics')
    group(0, u'What is shown')
    dropdown(u'Rating', 'metric', [metric.upper() for metric in METRICS])
    dropdown(u'Period', 'window', [_WINDOW_LABELS[w] for w in WINDOWS])
    dropdown(u'Win rate', 'winrate', [_EXTRA_LABELS[e] for e in EXTRAS])
    checkbox(u'Win rate to a tenth', 'winrateDecimal')
    dropdown(u'Battles', 'battles', [_EXTRA_LABELS[e] for e in EXTRAS])
    stepper(u'Flags per player or clan', 'maxFlags', 1, MAX_FLAGS)
    group(0, u'In battle')
    show('battle')
    dropdown(FIGURES_LABEL, _figures_key('battle'), list(FIGURE_LABELS))
    previews_of('battle')
    for key, label in _ALT_SCREENS:
        dropdown(label, _alt_key(key), WHEN_CHOICES)
    group(1, u'In the garage')
    for surface in _GARAGE_SURFACES:
        show(surface)
        previews_of(surface)
    dropdown(u'Skirmish room: when', _alt_key('skirmishRoom'), WHEN_CHOICES)
    dropdown(u'Stronghold: when', _alt_key('stronghold'), WHEN_CHOICES)
    dropdown(u'Battle results: when', _alt_key('results'), WHEN_CHOICES)
    dropdown(RESULTS_FIGURES_LABEL, _figures_key('battleResults'), list(FIGURE_LABELS))
    group(1, u'Whose stats, per mode')
    for mode in MODES:
        dropdown(_MODE_LABELS[mode], _mode_key(mode), [c[0] for c in TEAM_CHOICES])
