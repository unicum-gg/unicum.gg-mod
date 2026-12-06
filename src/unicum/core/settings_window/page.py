"""The settings page, written out twice for two UI backends.

`template` builds the page izeberg's modsSettingsApi draws, and `native_page`
the same page for the client's own settings tab. Two renderings of one page,
which is why they sit together: a row added to one and forgotten in the other
is the mistake this arrangement is meant to make obvious.
"""
from __future__ import absolute_import

import logging

from unicum.core import config
from unicum.core.settings import UPLOAD_KINDS
from unicum.core.settings_window.labels import (_CHOICE_WIDTH, _LINK_TOOLTIPS,
                                           _RESET_TOOLTIP, _RULE, _SPACER,
                                           CARD_LABEL, CARD_VAR,
                                           HIDE_BATTLES_LABEL, HIDE_BATTLES_TOOLTIP,
                                           HIDE_BATTLES_VAR, HIDE_LABEL, HIDE_VAR,
                                           LINKS, MEASURE_LABEL,
                                           RESET_BUTTON, RESET_LABEL, RESET_VAR,
                                           REVIEW_PROMPT_LABEL,
                                           SEND_LABELS, SEND_TOOLTIPS, SEND_VARS,
                                           UNLINK_BUTTON, UNLINK_LABEL, UNLINK_VAR)
from unicum.core.settings_window.codec import _menu_key, to_window

_logger = logging.getLogger('unicum.core.settings_window.page')

def _heading(templates, text):
    return templates.createLabel(u'%s  %s' % (text.upper(), _RULE))

def _button_line(templates, text, var, button, tooltip=None):
    # A label with a button: the API draws one on any component that names a
    # varName, which is what the button's callback reports.
    return dict(templates.createLabel(text, tooltip=tooltip), varName=var,
                button=templates.createButton(width=90, height=24, text=button))

def template(values, card_shown=True,
             supporter=False, loadouts_hidden=False, battles_hidden=None,
             installed=None, title=u'unicum.gg',
             uploads=None, sections=(), section_data=None):
    """The API's page for these settings, showing `values`.

    `card_shown` is whether the account card shows for the account logged in.
    `supporter` decides whether the hiding box is drawn at all, and
    `loadouts_hidden` where it sits.
    `battles_hidden` is None when the game is linked to no account, which is
    the one case the battle-hiding box is left out: the site keys it there.
    `uploads` is that account's three send answers, or None for a page that
    draws no such row: a client with no account signed in sends none of the
    three anyway, so a box there would answer a question nobody could act on.
    `section_data` is each registered section's per-render data, keyed by mod
    (`codec.render_data`), for the one dynamic section's dropdown.
    """
    from gui.modsSettingsApi import templates
    window = to_window(values, card_shown, loadouts_hidden, battles_hidden,
                       uploads=uploads, sections=sections, section_data=section_data)

    def checkbox(label, var, tooltip=None):
        return templates.createCheckbox(label, var, window[var], tooltip=tooltip)

    def choice(label, var, options, tooltip=None):
        return templates.createDropdown(label, var, list(options), window[var], tooltip=tooltip, width=_CHOICE_WIDTH)

    def stepper(label, var, low, high):
        return templates.createNumericStepper(label, var, window[var], low, high, 1)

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
    # place they already held, whether or not this page is the core's. The
    # ratings block that used to open this column is the Statistics section's
    # now, laid in through the section loop below like every other mod's.
    core_garage = []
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
        checkbox(REVIEW_PROMPT_LABEL, 'reviewPrompt',
                 tooltip='{HEADER}' + REVIEW_PROMPT_LABEL + '{/HEADER}{BODY}A card in the garage when the '
                         'tank you have selected is one you have played enough to judge and have never '
                         'rated on unicum.gg. Rating one takes two clicks, and a few words make it worth '
                         'reading. Turning this off never asks; the tank menu still has "Rate this '
                         'tank".{/BODY}'),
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
    # Development only: unlink this account to run the sign-in flow again.
    # Stripped from every built archive with the dev VERSION (config.is_dev()),
    # and drawn only when an account is linked. Kept in step with native.py.
    if config.is_dev() and battles_hidden is not None:
        core_account.append(_button_line(templates, UNLINK_LABEL, UNLINK_VAR, UNLINK_BUTTON))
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
    if has('core'):
        garage.extend(_button_line(templates, text, var, word, _LINK_TOOLTIPS[var])
                      for var, text, word in LINKS)
        garage.append(_button_line(templates, RESET_LABEL, RESET_VAR, RESET_BUTTON, _RESET_TOOLTIP))


    # No heading for the column itself: every chunk names its own section, as
    # the sub-tabs do in the game's own window, and one GARAGE rule over the
    # account boxes and the links alike was wrong the moment the tab grew
    # sections and this page did not.
    battle = []
    # `preview` draws a sample row as the mod's own badge markup; `stepper` a
    # number with a floor and a ceiling; `spacer` the gap between groups. The
    # three were used inline by the ratings block and are primitives now, so a
    # section draws them without reaching into this module.
    ctx = {'heading': lambda t: _heading(templates, t), 'checkbox': checkbox, 'choice': choice,
           'label': lambda text, tooltip=None: templates.createLabel(text, tooltip=tooltip),
           'button': lambda text, var, word, tooltip=None: _button_line(templates, text, var, word, tooltip),
           'preview': lambda row: templates.createLabel(row),
           'stepper': stepper, 'spacer': lambda: templates.createEmpty(_SPACER)}
    # A section lays its rows into the two columns: a dict says which column
    # each goes to (the ratings page fills both, garage and battle); a plain
    # list is the garage, the one column a single-column section ever needed.
    for section in sections:
        if has(section.KEY):
            rows = section.page(ctx, (section_data or {}).get(section.KEY))
            if isinstance(rows, dict):
                garage.extend(rows.get('garage', ()))
                battle.extend(rows.get('battle', ()))
            else:
                garage.extend(rows)
    return {'modDisplayName': title, 'enabled': values['enabled'],
            'column1': garage, 'column2': battle}
