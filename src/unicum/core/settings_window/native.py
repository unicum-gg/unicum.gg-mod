"""The unicum.gg tab of the game's own settings window, as text.

The same settings as the page izeberg's modsSettingsApi draws (page.py), the
same variables with the same choices, laid out instead for a window this mod
draws itself: one sub-tab per installed mod, framed groups in two columns,
a line a setting. Split from page.py when the two renderers together grew past
the four hundred lines a module is kept under.

The AS3 side reads this without a JSON parser, a line an item, its fields
apart by tabs. `page.py` holds everything both renderers share: the encoding
of the values, the keys, the previews and the labels.
"""
from unicum.core import config
from unicum.core.settings import UPLOAD_KINDS
from unicum.core.settings_window.labels import (CARD_LABEL, CARD_VAR,
                                                HIDE_BATTLES_LABEL, HIDE_BATTLES_VAR, HIDE_LABEL,
                                                HIDE_VAR, LINKS, MEASURE_LABEL,
                                                RESET_BUTTON, RESET_LABEL,
                                                RESET_VAR, SEND_LABELS, SEND_VARS,
                                                REVIEW_PROMPT_LABEL,
                                                UNLINK_BUTTON, UNLINK_LABEL, UNLINK_VAR)
from unicum.core.settings_window.codec import _menu_key, to_window


def native_page(values, card_shown=True,
                supporter=False, loadouts_hidden=False, battles_hidden=None,
                installed=None,
                uploads=None, sections=(), section_data=None):
    """The same settings for the unicum.gg tab of the game's settings window (settings_tab.py).

    The same variables and the same choices as template(), laid out for a
    window this mod draws itself: sub-tabs, framed groups in two columns, a
    line a setting. As text the AS3 side reads without a JSON parser, a line
    an item, its fields apart by tabs:

      tab       label
      group     column (0 or 1), title
      dropdown  var, label, selected index, offset, options apart by "|"
      checkbox  var, label, 1 or 0
      text      label, drawn as plain text with its markup escaped
      preview   markup, drawn as markup: the mod's own badges, nothing else
      button    var, label, button text

    A dropdown sends back its index plus its offset: maxFlags counts from 1.
    """
    window = to_window(values, card_shown, loadouts_hidden, battles_hidden,
                       uploads=uploads, sections=sections, section_data=section_data)
    lines = []

    def tab(label):
        lines.append(u'tab\t' + label)

    def group(column, title):
        lines.append(u'group\t%d\t%s' % (column, title))

    def dropdown(label, var, options, offset=0):
        lines.append(u'dropdown\t%s\t%s\t%d\t%d\t%s' % (var, label, window[var] - offset, offset,
                                                         u'|'.join(options)))

    def checkbox(label, var):
        lines.append(u'checkbox\t%s\t%s\t%d' % (var, label, 1 if window[var] else 0))

    def preview(row):
        lines.append(u'preview\t' + row)

    def stepper(label, var, low, high):
        # A number with a floor and a ceiling, as a dropdown of the values it
        # may take: the AS3 side has no stepper, and the dropdown sends its
        # index plus the offset back, so `low` is the offset.
        dropdown(label, var, [str(n) for n in range(low, high + 1)], offset=low)

    # One sub-tab per mod the player has, where there were three that mixed
    # a place in the game with a mod: Garage, Battle, Twitch. A player who
    # installed the reload announcer and nothing else was shown every rating
    # option in the mod and a Twitch tab with no chat behind it.
    #
    # `installed` is None only for a caller that wants the whole page, which is
    # what the checks ask for.
    has = (lambda key: True) if installed is None else (lambda key: key in installed)

    tab(u'Main')
    group(0, u'Your account')
    # Both hiding boxes belong to the site's own page, so neither is drawn
    # for a game linked to no account: `page.py` says the rest beside the
    # same rows. Shown to every linked account, supporter or not; ticking it
    # without the subscription is answered by `codec.to_settings`, which is
    # shared, so this tab needs nothing else to be honest about it.
    if battles_hidden is not None:
        checkbox(HIDE_LABEL, HIDE_VAR)
        checkbox(HIDE_BATTLES_LABEL, HIDE_BATTLES_VAR)
    checkbox(CARD_LABEL, CARD_VAR)
    # Development only: a button to unlink this account, so the sign-in flow
    # can be tested from scratch. `config.is_dev()` is false in every built
    # archive, so this reaches no player; drawn only when an account is linked
    # (`battles_hidden is not None`, the file's own gate for that), since there
    # is otherwise nothing to unlink. Kept in step with page.py's own line.
    if config.is_dev() and battles_hidden is not None:
        lines.append(u'button\t%s\t%s\t%s' % (UNLINK_VAR, UNLINK_LABEL, UNLINK_BUTTON))
    # General, not Garage: the right-click entries on a PLAYER are drawn in
    # battle and in the battle results as well as in the contacts list and a
    # skirmish room, so a heading that says garage is wrong about them.
    group(0, u'General')
    checkbox(u'Tank menu button', 'tankButton')
    checkbox(REVIEW_PROMPT_LABEL, 'reviewPrompt')
    checkbox(u'Right-click a player', _menu_key('players'))
    checkbox(u'Right-click a tank', _menu_key('vehicles'))
    checkbox(MEASURE_LABEL, 'measurePerformance')
    # Last of the Main tab, under the links, and only for an account that is
    # signed in: these three stop an upload, the site is built on all three
    # being on, and `page.py` says the rest beside the same block.
    if uploads is not None:
        group(1, u'What this mod sends')
        for kind in UPLOAD_KINDS:
            checkbox(SEND_LABELS[kind], SEND_VARS[kind])
    group(1, u'unicum.gg')
    for var, text, word in LINKS:
        lines.append(u'button	%s	%s	%s' % (var, text, word))
    lines.append(u'button	%s	%s	%s' % (RESET_VAR, RESET_LABEL, RESET_BUTTON))

    # The Statistics sub-tab that stood here is the Statistics section's now,
    # drawn through the section loop below like every other mod's, right after
    # Main because the statistics section registers first (ordered by its mod.json).
    def text(label):
        lines.append(u'text\t' + label)

    def button(label, var, word):
        lines.append(u'button\t%s\t%s\t%s' % (var, label, word))

    ctx = {'tab': tab, 'group': group, 'checkbox': checkbox, 'dropdown': dropdown,
           'text': text, 'button': button, 'preview': preview, 'stepper': stepper}
    for section in sections:
        if has(section.KEY):
            section.native(ctx, (section_data or {}).get(section.KEY))

    return u'\n'.join(line.replace(u'\n', u' ') for line in lines)
