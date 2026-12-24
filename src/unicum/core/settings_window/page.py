"""The settings page, written out twice for two UI backends.

`template` builds the page izeberg's modsSettingsApi draws, and `native_page`
the same page for the client's own settings tab. Two renderings of one page,
which is why they sit together: a row added to one and forgotten in the other
is the mistake this arrangement is meant to make obvious.
"""
from __future__ import absolute_import

import logging

from unicum.core import config
from unicum.core.settings import EXTRAS, MAX_FLAGS, METRICS, MODES, UPLOAD_KINDS, WINDOWS
from unicum.core.settings_window.labels import (_ALT_SCREENS, _CHOICE_WIDTH,
                                           _CONNECT_TOOLTIP, _EXTRA_LABELS,
                                           _LINK_TOOLTIPS, _MENU_KEYS,
                                           _MODES_TOOLTIP, _RESET_TOOLTIP,
                                           _RULE, _SURFACE_LABELS,
                                           _TAB_TOOLTIP, _WINDOW_LABELS,
                                           HIDE_BATTLES_LABEL, BATTLE_CHAT_LABEL,
                                           PANEL_LABEL, PANEL_LABELS, CARD_LABEL,
                                           CARD_VAR, CONNECT_VAR,
                                           DISCORD_VAR, HIDE_BATTLES_VAR,
                                           HIDE_VAR, LINKS,
                                           SEND_LABELS, SEND_TOOLTIPS, SEND_VARS,
                                           MEASURE_LABEL, MINIMAP_NAME_LABEL,
                                           MINIMAP_NAME_LABELS, MINIMAP_WHEN_LABEL,
                                           ROOM_SORT_LABEL, ROOM_SORT_LABELS,
                                           REMEMBER_LABEL, _REMEMBER_TOOLTIP,
                                           RELOAD_FLOOR_LABELS, RELOAD_LABELS, RESET_BUTTON, RESET_LABEL,
                                           FIGURE_LABELS, FIGURES_LABEL,
                                           RESULTS_FIGURES_LABEL,
                                           _FIGURES_TOOLTIP,
                                           _RESULTS_FIGURES_TOOLTIP,
                                           RESET_VAR, SHOW_CHOICES,
                                           SOURCE_VAR, SUPPORT_VAR,
                                           TEAM_CHOICES, WHEN_CHOICES,
                                           _GARAGE_SURFACES, _MODE_LABELS,
                                           _SPACER, HIDE_BATTLES_TOOLTIP,
                                           HIDE_LABEL,
                                           PANEL_TEXT_LABEL, BATTLE_TEXT_LABEL,
                                           TEXT_SIZE_LABELS)
from unicum.core.settings_window.codec import (_alt_key, _figures_key, _menu_key,
                                          _mode_key, _show_key, to_window)
from unicum.core.settings_window import preview

# Whether the modsSettingsApi page carries the preview too. Its label is
# izeberg's component, not ours, and whether it draws markup or prints the
# tags is not written down anywhere: this says so out loud instead of
# pretending it was checked. The client's own settings tab draws it either
# way, because that one is ours.
_API_PREVIEW = True

_logger = logging.getLogger('unicum.core.settings_window.page')

def _joined(rows, prefix=u''):
    """(drawn row, ...): each row as one field, its caption in front of it.

    A tab character would be read as the end of a field in the native page,
    so it never appears in one. Captions are this module's own words and a
    surface's own label, so there is nothing to escape, and the badges that
    follow are the mod's own markup.
    """
    out = []
    for caption, markup in rows:
        if not markup:
            continue
        said = u', '.join(part for part in (prefix, caption) if part)
        out.append(u'%s   %s' % (said, markup) if said else markup)
    return tuple(out)


def surface_preview_lines(drawing, surface):
    """The sample row for one screen, drawn as that screen will draw it.

    One per screen, each under its own dropdown. A single row for the
    group said what the figures look like but not where: five screens that
    can each be set to ratings, to flags alone or to nothing are five
    different rows, and a reader setting one of them wants to see that one.

    No name on it, unlike the single row it replaces: the dropdown directly
    above says which screen this is. Nothing at all when the screen draws
    nothing, which the dropdown above also says.
    """
    if not drawing:
        return ()
    badges, textures, settings = drawing
    return _joined(preview.lines(badges, textures, settings, surface))


def preview_lines(drawing):
    """The sample battle rows as markup, captions included; () without the badges.

    `drawing` is (badges, textures, settings) or None. None until the mod has
    built them, which is the first moment of a session and any session where
    the badge files could not be drawn: the window opens with one line fewer
    rather than not at all.

    The settings come through here rather than from the `values` the rest of
    the page is built from because the preview asks them questions -- what is
    shown, which figures, which metric -- that only the store answers. They
    are the same values either way: the page is built from `store.values()`.

    A tab character would be read as the end of the field, so the caption is
    joined to its row with spaces. Captions are this module's own words, so
    there is nothing to escape.
    """
    return surface_preview_lines(drawing, 'battle')


def _heading(templates, text):
    return templates.createLabel(u'%s  %s' % (text.upper(), _RULE))

def channel_label(channel, linked):
    """The Twitch section's channel line."""
    if not channel:
        return u'Channel: not linked'
    return u'Channel: %s' % channel if linked else u'Channel: %s (Connect to write in it)' % channel

def _button_line(templates, text, var, button, tooltip=None):
    # A label with a button: the API draws one on any component that names a
    # varName, which is what the button's callback reports.
    return dict(templates.createLabel(text, tooltip=tooltip), varName=var,
                button=templates.createButton(width=90, height=24, text=button))

def template(values, channel=u'', linked=False, card_shown=True,
             supporter=False, loadouts_hidden=False, battles_hidden=None,
             drawing=None, installed=None, title=u'unicum.gg', room_orders=None,
             room_choices=None, uploads=None, sections=()):
    """The API's page for these settings, showing `values` and the Twitch channel followed.

    `linked` is whether the Twitch chat can be written to, `card_shown` whether
    the account card shows for the account logged in. `supporter` decides
    whether the hiding box is drawn at all, and `loadouts_hidden` where it sits.
    `battles_hidden` is None when the game is linked to no account, which is
    the one case the battle-hiding box is left out: the site keys it there.
    `uploads` is that account's three send answers, or None for a page that
    draws no such row: a client with no account signed in sends none of the
    three anyway, so a box there would answer a question nobody could act on.
    """
    from gui.modsSettingsApi import templates
    window = to_window(values, card_shown, loadouts_hidden, battles_hidden, room_choices,
                       uploads=uploads, sections=sections)

    def checkbox(label, var, tooltip=None):
        return templates.createCheckbox(label, var, window[var], tooltip=tooltip)

    def choice(label, var, options, tooltip=None):
        return templates.createDropdown(label, var, list(options), window[var], tooltip=tooltip, width=_CHOICE_WIDTH)

    def show(surface):
        return choice(_SURFACE_LABELS[surface], _show_key(surface), [c[0] for c in SHOW_CHOICES])

    # One page per mod, because the window's own sidebar lists a line per
    # registered mod: five archives are five lines there, not one page holding
    # everybody's settings. `installed` of a single key asks for that mod
    # alone; None asks for the lot, which is what the checks want.
    #
    # The native tab does the same thing with sub-tabs (native.py): it has one
    # window to fill, so there it is tabs, and here it is entries.
    has = (lambda key: True) if installed is None else (lambda key: key in installed)

    garage = []
    # The core's own items, collected apart so the column can take them at the
    # place they already held, whether or not this page is the core's.
    core_garage = []
    if has('statistics'):
        garage.extend([
            choice('Rating', 'metric', [metric.upper() for metric in METRICS],
                   tooltip='{HEADER}Rating{/HEADER}{BODY}WN7, WN8 and WNX are unicum.gg\'s own, computed '
                           'from a player\'s per-vehicle records. PR and WTR are Wargaming\'s own: one '
                           'figure for a whole career, the second being the rating the client itself '
                           'shows.{/BODY}'),
            choice('Period', 'window', [_WINDOW_LABELS[w] for w in WINDOWS],
                   tooltip='{HEADER}Rating period{/HEADER}{BODY}Last 30 days falls back to overall while the '
                           '30-day value is not computed yet. PR and WTR have no 30-day value at all, so '
                           'they stay career figures whatever is chosen here.{/BODY}'),
            choice('Win rate', 'winrate', [_EXTRA_LABELS[e] for e in EXTRAS],
                   tooltip='{HEADER}Win rate{/HEADER}{BODY}Drawn beside the rating, wherever the rating is '
                           'drawn, in grey so the badge stays what you read first. Its period is its own: a '
                           'rating reads as form, a win rate is usually wanted over a whole career.{/BODY}'),
            checkbox('Win rate to a tenth', 'winrateDecimal',
                     tooltip='{HEADER}Win rate to a tenth{/HEADER}{BODY}Draws 58.7% instead of 59%. Off by '
                             'default: the rating badge beside it is a whole number too, and a tenth of a '
                             'point is not something you read at a glance.{/BODY}'),
            choice('Battles', 'battles', [_EXTRA_LABELS[e] for e in EXTRAS],
                   tooltip='{HEADER}Battles{/HEADER}{BODY}How many battles the player has, beside the rating. '
                           'Shortened past ten thousand everywhere it is drawn: 23k rather than 23 184. The '
                           'badge is an image and each distinct number is a file, so counting to the unit '
                           'past ten thousand would write thousands of them into your game folder.{/BODY}'),
            templates.createNumericStepper('Flags per player or clan', 'maxFlags', window['maxFlags'], 1, MAX_FLAGS, 1),
            templates.createEmpty(_SPACER),
        ])
        for surface in _GARAGE_SURFACES:
            garage.append(show(surface))
            if _API_PREVIEW:
                garage.extend(templates.createLabel(row)
                              for row in surface_preview_lines(drawing, surface))
        garage.append(choice(RESULTS_FIGURES_LABEL, _figures_key('battleResults'),
                             list(FIGURE_LABELS), tooltip=_RESULTS_FIGURES_TOOLTIP))
        garage.extend([
            choice('Skirmish room: when', _alt_key('skirmishRoom'), WHEN_CHOICES,
                   tooltip='{HEADER}Skirmish room{/HEADER}{BODY}While Alt is held, the members ratings and '
                           'flags show, and the average of the detachment with them. The order they are '
                           'sorted in stays whatever you chose.{/BODY}'),
            choice('Stronghold: when', _alt_key('stronghold'), WHEN_CHOICES),
            choice('Battle results: when', _alt_key('results'), WHEN_CHOICES),
            templates.createEmpty(_SPACER),
        ])
    # General, not Garage: the right-click entries on a PLAYER are drawn in
    # battle and in the battle results too, so a garage heading lies about
    # them. The meter joins them because it is a setting, where what follows
    # it are links.
    core_garage.append(_heading(templates, 'General'))
    core_garage.extend([
        checkbox('Tank menu button', 'tankButton',
                 tooltip='{HEADER}Tank menu button{/HEADER}{BODY}A unicum.gg button beside the vehicle menu, '
                         'with links for the selected tank: its unicum.gg tabs, AI assistants and its '
                         'build.{/BODY}'),
        checkbox('Right-click a player', _menu_key('players'),
                 tooltip='{HEADER}Right-click a player{/HEADER}{BODY}Adds unicum.gg entries to the menu the '
                         'game opens on a player: their page, and the AI assistants. In battle, in the battle '
                         'results, in your contacts and in a skirmish room.{/BODY}'),
        checkbox('Right-click a tank', _menu_key('vehicles'),
                 tooltip='{HEADER}Right-click a tank{/HEADER}{BODY}The same on the menu the game opens on a '
                         'vehicle: the carousel, the tech tree, the shop and the comparison.{/BODY}'),
    ])
    core_account = [_heading(templates, 'Your account')]
    # Both hiding boxes are rows the SITE owns, on the page that names the
    # player, so neither is drawn for a game that is linked to no account:
    # there is no page to take anything off, and a box that commands nothing
    # is a worse thing to show than no box at all. `battles_hidden` is None
    # in exactly that case, which is what says so here.
    if battles_hidden is not None:
        # Shown to every linked account, including the ones that cannot use
        # it yet. It was drawn for supporters alone until 2026-12-09, on the
        # grounds that a box nobody can tick is an advertisement rather than
        # a setting. The cost of that turned out to be worse: a setting
        # nobody can see is a setting nobody knows exists, and the question
        # it answers -- can I keep my builds off my page -- is one a player
        # asks before they would ever find the answer. So it is here, and
        # the tooltip says what it needs.
        _needs_support = ('' if supporter else
                          ' Changing it needs an active supporter subscription; '
                          'Support, on the right of this page, is where that is.')
        core_account.append(checkbox(
            HIDE_LABEL, HIDE_VAR,
            tooltip='{HEADER}' + HIDE_LABEL + '{/HEADER}{BODY}Keeps sending your loadouts, so they still count '
                    'towards what the site can say about a tank, but takes them off your own public page. '
                    'This one only decides whether the page that names you shows them; the box that stops '
                    'them being sent at all is ' + SEND_LABELS['loadouts'] + ', at the bottom of this page.'
                    + _needs_support + '{/BODY}'))
    if battles_hidden is not None:
        core_account.append(checkbox(HIDE_BATTLES_LABEL, HIDE_BATTLES_VAR, tooltip=HIDE_BATTLES_TOOLTIP))
    core_account.extend([
        checkbox(CARD_LABEL, CARD_VAR,
                 tooltip='{HEADER}' + CARD_LABEL + '{/HEADER}{BODY}The card under the mission cards that '
                         'links this game to your unicum.gg account, or says which one it is linked to. Its '
                         'cross hides it for the account logged in; tick this to bring it back.{/BODY}'),
    ])
    core_garage.append(
        checkbox(MEASURE_LABEL, 'measurePerformance',
                 tooltip='{HEADER}' + MEASURE_LABEL + '{/HEADER}{BODY}Times everything this mod does on the '
                         'thread that draws the game and writes a table to python.log every ten seconds, '
                         'worst first. Turn it on only to answer a question about frame rate, and send the '
                         'table with the report. It measures this mod alone, not the game and not the other '
                         'mods installed.{/BODY}'))
    # Last, and after the links: these three stop an upload, and the site is
    # built on all three being on. A player looking for them finds them under
    # a heading that says what they are about; nobody else is walked into
    # them on the way to the rating they came for.
    core_sending = []
    if uploads is not None:
        core_sending.append(_heading(templates, 'What this mod sends'))
        for kind in UPLOAD_KINDS:
            core_sending.append(checkbox(SEND_LABELS[kind], SEND_VARS[kind],
                                         tooltip=SEND_TOOLTIPS[kind]))
    core_links = [_heading(templates, 'unicum.gg')]
    if has('core'):
        # Account first, then the garage, then the links: the order the game's
        # own tab draws them in (native.py), so the two windows read alike.
        garage.extend(core_account)
        garage.extend(core_garage)
        garage.extend(core_sending)
        garage.extend(core_links)
    if has('accounts'):
        # Its own section rather than a line under General, because what it
        # turns on is the keeping of a credential and that deserves to be
        # read, not skimmed past. The login form itself is the client's and
        # no place to put an offer, so this box is the offer.
        garage.append(_heading(templates, 'Login screen'))
        garage.append(checkbox(REMEMBER_LABEL, 'rememberAccounts', tooltip=_REMEMBER_TOOLTIP))
    if has('twitch'):
        garage.append(_heading(templates, 'Twitch'))
        garage.extend([
            choice(PANEL_LABEL, 'twitchPanel', PANEL_LABELS,
                   tooltip='{HEADER}' + PANEL_LABEL + '{/HEADER}{BODY}Where the chat panel shows. In the '
                           'garage keeps it on the queue screen and the battle\'s loading screen too, '
                           'which are the same panel standing in for itself once the hangar is gone. In '
                           'battle keeps it up over the battle itself, drawn the same and draggable to a '
                           'place of its own, which is remembered apart from the garage\'s. While you are '
                           'aiming the game keeps the mouse to itself, so that one is there to read, not '
                           'to type in.{/BODY}'),
            choice(PANEL_TEXT_LABEL, 'twitchPanelText', TEXT_SIZE_LABELS,
                   tooltip="{HEADER}" + PANEL_TEXT_LABEL + "{/HEADER}{BODY}How big the chat lines are "
                           "drawn in the panel, in the garage and in the window over a battle, which are "
                           "the same panel. The panel keeps the size you gave it, so a larger text shows "
                           "fewer lines at once: drag the panel's corner for more room.{/BODY}"),
            # Connect only while it has something to do: once the chat can be
            # written to, the line only says which channel it is.
            (templates.createLabel(channel_label(channel, linked), tooltip=_CONNECT_TOOLTIP) if (linked or not config.LINKABLE) else
             _button_line(templates, channel_label(channel, linked), CONNECT_VAR, 'Connect', _CONNECT_TOOLTIP)),
            templates.createEmpty(_SPACER),
        ])
    if has('core'):
        garage.extend(_button_line(templates, text, var, word, _LINK_TOOLTIPS[var])
                      for var, text, word in LINKS)
        garage.append(_button_line(templates, RESET_LABEL, RESET_VAR, RESET_BUTTON, _RESET_TOOLTIP))


    battle = []
    if has('statistics'):
        battle.extend([
            show('battle'),
            choice(FIGURES_LABEL, _figures_key('battle'), list(FIGURE_LABELS),
                   tooltip=_FIGURES_TOOLTIP),
        ])
        if _API_PREVIEW:
            battle.extend(templates.createLabel(row) for row in preview_lines(drawing))
        battle.append(templates.createEmpty(_SPACER))
        battle.extend(choice(_MODE_LABELS[mode], _mode_key(mode), [c[0] for c in TEAM_CHOICES],
                             tooltip=_MODES_TOOLTIP if mode == MODES[0] else None) for mode in MODES)
        battle.append(templates.createEmpty(_SPACER))
        battle.extend(choice(label, _alt_key(key), WHEN_CHOICES, tooltip=_TAB_TOOLTIP if key == 'tab' else None)
                      for key, label in _ALT_SCREENS)
    if has('twitch'):
        battle.extend([
            templates.createEmpty(_SPACER),
            checkbox(BATTLE_CHAT_LABEL, 'twitchBattleChat',
                     tooltip='{HEADER}' + BATTLE_CHAT_LABEL + '{/HEADER}{BODY}Puts each Twitch message in '
                             'the game\'s own chat, under the team\'s own lines, once the battle has '
                             'started. The panel is the other way to read it in battle, and it has a line '
                             'of its own, "' + PANEL_LABEL + '": the two are separate, and both at once '
                             'shows every message twice, which some players want.{/BODY}'),
            choice(BATTLE_TEXT_LABEL, 'twitchBattleText', TEXT_SIZE_LABELS,
                   tooltip="{HEADER}" + BATTLE_TEXT_LABEL + "{/HEADER}{BODY}How big the Twitch lines are "
                           "drawn in the game's own battle chat. Asked as a step up or down from the size "
                           "the game draws with, so it follows your interface scale instead of fighting "
                           "it. The Glitch and the viewer badges are images and keep their own size."
                           "{/BODY}"),
        ])
    if has('skirmish'):
        garage.append(_heading(templates, 'Detachment'))
        garage.append(
            choice(ROOM_SORT_LABEL, 'roomSort', room_orders or ROOM_SORT_LABELS,
                   tooltip='{HEADER}' + ROOM_SORT_LABEL + '{/HEADER}{BODY}Which order a detachment member '
                           'list is in when it opens. Last one I picked is the mod as it was: your choice is '
                           'remembered and put back every time the client rebuilds the list. Pin an order '
                           'instead and every room starts there. By unicum.gg rating reads after the rating '
                           'you chose, and is skipped when the room shows no rating.{/BODY}'))

    if has('reload'):
        battle.extend([
            choice('Announce reloading', 'autoReload', RELOAD_LABELS,
                   tooltip='{HEADER}Announce reloading{/HEADER}{BODY}Sends the "Reloading!" message to your team '
                           'by itself, as F8 does. Every gun announces after each shot; autoloaders only, once a '
                           'magazine is empty, which is far less talking.{/BODY}'),
            choice('Shortest reload announced', 'reloadFloor', RELOAD_FLOOR_LABELS,
                   tooltip='{HEADER}Shortest reload announced{/HEADER}{BODY}The chat carries the same message '
                           'once every five seconds, so a gun that reloads faster than this would have had its '
                           'next announcement dropped. Five seconds is what that allows for; below it, reloads '
                           'are announced as often as the chat will take them, which is every other one on a fast '
                           'gun.{/BODY}'),
        ])
    # The minimap's own two lines, on the minimap's own entry in the sidebar.
    # They were drawn under `has('statistics')`, so the mod that owns them had
    # no page at all and its setting came with somebody else's archive.
    if has('minimap'):
        battle.extend([
            choice(MINIMAP_NAME_LABEL, 'minimapNames', MINIMAP_NAME_LABELS,
                   tooltip='{HEADER}Minimap labels{/HEADER}{BODY}What is written beside a vehicle on the minimap. '
                           'The game writes the vehicle; calling out a flank usually wants the player. This only '
                           'changes a label the game was already going to write, so it stays off entirely while '
                           'the game\'s own minimap names are turned off.{/BODY}'),
            choice(MINIMAP_WHEN_LABEL, _alt_key('minimap'), WHEN_CHOICES,
                   tooltip='{HEADER}' + MINIMAP_WHEN_LABEL + '{/HEADER}{BODY}Whether the label waits for the '
                           'extended info key, as every screen of the ratings can. While Alt is held puts the '
                           'vehicle back under each blip the moment you let go.{/BODY}'),
        ])
    # No heading for the column itself: every chunk names its own section, as
    # the sub-tabs do in the game's own window, and one GARAGE rule over the
    # account boxes and the links alike was wrong the moment the tab grew
    # sections and this page did not.
    ctx = {'heading': lambda t: _heading(templates, t), 'checkbox': checkbox, 'choice': choice}
    for section in sections:
        if has(section.KEY):
            garage.extend(section.page(ctx))
    return {'modDisplayName': title, 'enabled': values['enabled'],
            'column1': garage, 'column2': battle}
