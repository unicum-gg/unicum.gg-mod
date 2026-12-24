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
from unicum.core.settings_window.labels import (BATTLE_CHAT_LABEL, PANEL_LABEL, PANEL_LABELS,
                                                BATTLE_TEXT_LABEL, CARD_LABEL, CARD_VAR,
                                                CONNECT_VAR, FIGURES_LABEL,
                                                HIDE_BATTLES_LABEL, HIDE_BATTLES_VAR, HIDE_LABEL,
                                                HIDE_VAR, LINKS, MEASURE_LABEL, PANEL_TEXT_LABEL,
                                                REMEMBER_LABEL, RESET_BUTTON, RESET_LABEL,
                                                RESET_VAR, RESULTS_FIGURES_LABEL, SEND_LABELS,
                                                SEND_VARS, TEXT_SIZE_LABELS)
from unicum.core.settings_window.page import (EXTRAS, FIGURE_LABELS, MAX_FLAGS, METRICS,
                                              MINIMAP_NAME_LABEL, MINIMAP_NAME_LABELS,
                                              ROOM_SORT_LABEL, ROOM_SORT_LABELS,
                                              MINIMAP_WHEN_LABEL, MODES, RELOAD_FLOOR_LABELS, RELOAD_LABELS,
                                              SHOW_CHOICES, TEAM_CHOICES, UPLOAD_KINDS,
                                              WHEN_CHOICES, WINDOWS,
                                              _ALT_SCREENS, _EXTRA_LABELS, _GARAGE_SURFACES,
                                              _MODE_LABELS, _SURFACE_LABELS, _WINDOW_LABELS,
                                              _alt_key, _figures_key, _menu_key, _mode_key,
                                              _show_key, channel_label, preview_lines,
                                              surface_preview_lines, to_window)


def native_page(values, channel=u'', linked=False, card_shown=True,
                supporter=False, loadouts_hidden=False, battles_hidden=None,
                drawing=None, installed=None, room_orders=None, room_choices=None,
                uploads=None, sections=()):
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
    window = to_window(values, card_shown, loadouts_hidden, battles_hidden, room_choices,
                       uploads=uploads, sections=sections)
    lines = []

    def tab(label):
        lines.append(u'tab\t' + label)

    def group(column, title):
        lines.append(u'group\t%d\t%s' % (column, title))

    def dropdown(label, var, options, offset=0):
        lines.append(u'dropdown\t%s\t%s\t%d\t%d\t%s' % (var, label, window[var] - offset, offset,
                                                         u'|'.join(options)))

    def show(surface):
        dropdown(_SURFACE_LABELS[surface], _show_key(surface), [c[0] for c in SHOW_CHOICES])

    def checkbox(label, var):
        lines.append(u'checkbox\t%s\t%s\t%d' % (var, label, 1 if window[var] else 0))

    def preview_rows(rows):
        for row in rows:
            lines.append(u'preview\t' + row)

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
    # General, not Garage: the right-click entries on a PLAYER are drawn in
    # battle and in the battle results as well as in the contacts list and a
    # skirmish room, so a heading that says garage is wrong about them.
    group(0, u'General')
    checkbox(u'Tank menu button', 'tankButton')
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

    if has('statistics'):
        tab(u'Statistics')
        group(0, u'What is shown')
        dropdown(u'Rating', 'metric', [metric.upper() for metric in METRICS])
        dropdown(u'Period', 'window', [_WINDOW_LABELS[w] for w in WINDOWS])
        dropdown(u'Win rate', 'winrate', [_EXTRA_LABELS[e] for e in EXTRAS])
        checkbox(u'Win rate to a tenth', 'winrateDecimal')
        dropdown(u'Battles', 'battles', [_EXTRA_LABELS[e] for e in EXTRAS])
        dropdown(u'Flags per player or clan', 'maxFlags',
                 [str(n) for n in range(1, MAX_FLAGS + 1)], offset=1)
        group(0, u'In battle')
        show('battle')
        dropdown(FIGURES_LABEL, _figures_key('battle'), list(FIGURE_LABELS))
        preview_rows(preview_lines(drawing))
        for key, label in _ALT_SCREENS:
            dropdown(label, _alt_key(key), WHEN_CHOICES)
        group(1, u'In the garage')
        for surface in _GARAGE_SURFACES:
            show(surface)
            preview_rows(surface_preview_lines(drawing, surface))
        dropdown(u'Skirmish room: when', _alt_key('skirmishRoom'), WHEN_CHOICES)
        dropdown(u'Stronghold: when', _alt_key('stronghold'), WHEN_CHOICES)
        dropdown(u'Battle results: when', _alt_key('results'), WHEN_CHOICES)
        dropdown(RESULTS_FIGURES_LABEL, _figures_key('battleResults'), list(FIGURE_LABELS))
        group(1, u'Whose stats, per mode')
        for mode in MODES:
            dropdown(_MODE_LABELS[mode], _mode_key(mode), [c[0] for c in TEAM_CHOICES])

    if has('twitch'):
        tab(u'Twitch')
        group(0, u'Twitch')
        if linked or not config.LINKABLE:
            lines.append(u'text	' + channel_label(channel, linked))
        else:
            lines.append(u'button	%s	%s	Connect' % (CONNECT_VAR, channel_label(channel, linked)))
        dropdown(PANEL_LABEL, 'twitchPanel', PANEL_LABELS)
        dropdown(PANEL_TEXT_LABEL, 'twitchPanelText', TEXT_SIZE_LABELS)
        checkbox(BATTLE_CHAT_LABEL, 'twitchBattleChat')
        dropdown(BATTLE_TEXT_LABEL, 'twitchBattleText', TEXT_SIZE_LABELS)

    if has('reload'):
        tab(u'Reload')
        group(0, u'Announce your reload')
        dropdown(u'Announce reloading', 'autoReload', RELOAD_LABELS)
        dropdown(u'Shortest reload announced', 'reloadFloor', RELOAD_FLOOR_LABELS)

    # Its own sub-tab, and the mod's first setting: until now it had none at
    # all, so a player who installed it alone had a unicum.gg tab with nothing
    # of theirs in it.
    if has('skirmish'):
        tab(u'Detachment')
        group(0, u'The detachment member list')
        dropdown(ROOM_SORT_LABEL, 'roomSort', room_orders or ROOM_SORT_LABELS)

    # Its own sub-tab, where both of its lines used to sit in the Statistics
    # one: that tab is not drawn without the ratings archive, so a player who
    # installed the minimap labels alone had a mod whose only setting could not
    # be reached, while its own page told them to go and set it.
    if has('minimap'):
        tab(u'Minimap')
        group(0, u'The labels on the minimap')
        dropdown(MINIMAP_NAME_LABEL, 'minimapNames', MINIMAP_NAME_LABELS)
        dropdown(MINIMAP_WHEN_LABEL, _alt_key('minimap'), WHEN_CHOICES)

    # Its own sub-tab, matching the modsSettingsApi page's own 'Login screen'
    # section (page.py): what it turns on is the keeping of a sign-in credential,
    # which deserves to be read, not skimmed past under another mod's heading.
    if has('accounts'):
        tab(u'Accounts')
        group(0, u'Login screen')
        checkbox(REMEMBER_LABEL, 'rememberAccounts')

    ctx = {'tab': tab, 'group': group, 'checkbox': checkbox, 'dropdown': dropdown}
    for section in sections:
        if has(section.KEY):
            section.native(ctx)

    return u'\n'.join(line.replace(u'\n', u' ') for line in lines)
