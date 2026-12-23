"""Every word the settings page shows, and the choices behind them.

Data, with one exception. Kept apart because this is the file somebody opens
to change what a setting is called, and nothing here decides anything: no
client, no state, no behaviour, so a wording change cannot break a page.

The exception is `linked_notice`, which three modules call to say an account
was linked. It was private and reached into from outside, which is what #3
calls the sign that this was more than a size problem, so it has a public
name and a home now.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.core.settings_window.labels')

LINKAGE = 'gg.unicum'

_WINDOW_LABELS = {'recent': 'Last 30 days', 'total': 'Overall'}

# The plain figures beside a rating, in the order of EXTRAS. Overall rather
# than the rating's own period by default: "how many battles has this player"
# is a question about a career, not about this month.
_EXTRA_LABELS = {'off': 'Off', 'total': 'Overall', 'recent': 'Last 30 days'}
_MODE_LABELS = {
    'random': 'Random battles',
    'ranked': 'Ranked battles',
    'onslaught': 'Onslaught',
    'stronghold': 'Stronghold',
    'frontline': 'Frontline',
    'training': 'Training rooms',
    'other': 'Other modes',
}
# The API has two columns and no sections, one control a line. So the page is
# the game's two places: the garage in the first column, the battle in the
# second, each holding everything that happens there. Every line reads the
# same way: where, then a dropdown among the same options as its neighbours,
# all of one width. Not a radio button group: CHAMPi's window draws one as a
# row of buttons, but Aslain's Mod Menu as a column of radio buttons, four
# lines a choice.
_SPACER = 12

# Wide enough for the longest option, "Ratings and flags".
_CHOICE_WIDTH = 200

# (label, rating, flags): what a screen shows. A team or detachment average
# goes with the ratings, being one.
SHOW_CHOICES = (
    ('Ratings and flags', True, True),
    ('Ratings only', True, False),
    ('Flags only', False, True),
    ('Nothing', False, False),
)

# (label, allies, enemies): whose stats a battle mode shows.
TEAM_CHOICES = (
    ('Both teams', True, True),
    ('Allies only', True, False),
    ('Enemies only', False, True),
    ('Nobody', False, False),
)

# When a screen shows them: at once, or while the extended info key is held.
WHEN_CHOICES = ('Always', 'While Alt is held')

RELOAD_LABELS = ('Never', 'Every gun', 'Autoloaders only')
RELOAD_FLOOR_LABELS = ('5 seconds and longer', '3 seconds and longer', 'Any reload')

# What the minimap writes beside a vehicle. "Vehicle" is the client untouched.
MINIMAP_NAME_LABELS = ('Vehicle', 'Player', 'Vehicle and player')

# Its two lines, worded as a pair because they sit together on a page of their
# own: what is written, and whether it waits for Alt. "Minimap labels: when"
# rather than the bare "Minimap" the Alt list gave it, which only read as a
# screen while it stood among four other screens.
# The orders the detachment member list can open in, in ROOM_SORT_CHOICES
# order. A FALLBACK, and nothing a player should normally read: the window
# is handed the room's own names (`core/room_orders.py`), built from the
# client's strings in the player's language and after the rating they chose,
# so that one list is not called two different things in two places. This is
# what is drawn when a caller passes none, which is the checks and nothing
# else: every live caller has the settings to build them from.
ROOM_SORT_LABELS = ('Last one I picked', "The game's own order", 'By vehicle',
                    'By status', 'By name', 'By unicum.gg rating', 'By personal rating')

ROOM_SORT_LABEL = 'Order the member list opens in'

MINIMAP_NAME_LABEL = 'Minimap labels'
MINIMAP_WHEN_LABEL = 'Minimap labels: when'

# Where the chat panel shows, in the order of PANEL_CHOICES, which says more.
PANEL_LABELS = ('Off', 'In the garage', 'In battle', 'In both')

# The chat's text size, in the order of TEXT_SIZE_CHOICES. The same four
# steps for both renderers, so a player sets one list the way they set the
# other.
TEXT_SIZE_LABELS = ('Small', 'Normal', 'Large', 'Larger')

# What a row is about, in the order of FIGURE_CHOICES. "On the tank" rather
# than "Per vehicle": the row is about a player, and what changes is which of
# their battles are counted.
FIGURE_LABELS = ('Career', 'On the tank', 'Both')

FIGURES_LABEL = 'Figures shown'

# The same choice in the Garage column, which holds five surfaces at once, so
# it says which one it is about. Worded like the Alt lines beside it.
RESULTS_FIGURES_LABEL = 'Battle results: figures'

_RESULTS_FIGURES_TOOLTIP = (
    '{HEADER}Battle results: figures{/HEADER}{BODY}Which battles the numbers on a row count, '
    'on the post-battle results screen. Career is every tank that player owns. On the tank is '
    'the record of the one they brought to this battle, in the mode it was played, with the '
    'number of battles they have in it beside the figure. Both draws them side by side, which '
    'this screen has room for.\n\n'
    'The mode is read from the battle itself, so an old result opened from the notifications '
    'is counted as the mode it was, not the mode you are playing now. Outside random battles '
    'there is no WN rating per vehicle, so a skirmish or a stronghold shows a win rate '
    'instead.{/BODY}')

_FIGURES_TOOLTIP = (
    '{HEADER}Figures shown{/HEADER}{BODY}Which battles the numbers on a row count. '
    'Career is every tank that player owns, which is what the rest of the mod shows. '
    'On the tank is the record of the one they brought, in the mode being played, with '
    'the number of battles they have in it beside the figure, since four battles and four '
    'hundred do not read the same. Both shows the career and puts the tank under Alt. '
    'Outside random battles there is no WN rating per vehicle to show: Wargaming computes '
    'the expected values those scales need on random battles alone, so a skirmish or a '
    'stronghold shows a win rate instead. A tank the site holds nothing about falls back '
    'to the career figure, drawn in grey to say so.{/BODY}')

_SURFACE_LABELS = {
    'contacts': 'Contacts list',
    'profile': 'Profile',
    'skirmishRoom': 'Skirmish room',
    'stronghold': 'Stronghold',
    'battleResults': 'Battle results',
    'battle': 'Show in battle',
}
_GARAGE_SURFACES = ('contacts', 'profile', 'skirmishRoom', 'stronghold', 'battleResults')

# The battle's screens that can wait for Alt, and the altOnly key of each.
#
# The minimap is NOT among them, though `altOnly` holds its key like the rest:
# the labels it draws are their own mod (tools/mods.py), and the only reader of
# that key is unicum/minimap/names.py. A screen listed here is drawn wherever
# the ratings are, so its line belongs to the ratings; the minimap's two lines
# belong to the minimap's own page, which is where MINIMAP_WHEN_LABEL is used.
_ALT_SCREENS = (('markers', 'Above tanks'), ('panel', 'Players list'), ('tab', 'Tab screen'),
                ('loading', 'Loading screen'))
_ALT_KEYS = ('markers', 'panel', 'tab', 'loading', 'results', 'skirmishRoom', 'stronghold',
             'minimap')

# The two right-click switches, kept apart because they are wanted apart: the
# tank menus reach the tech tree and the shop, where a player menu never goes.
_MENU_KEYS = ('players', 'vehicles')

# Nor any rule, so a heading draws its own with em dashes: box-drawing
# characters are missing from the window's font and drew nothing.
_RULE = u'\u2014' * 16

# The line carrying a button: the Twitch section's Connect. Linking the account
# alone is the garage's account card (account_card.js).
CONNECT_VAR = 'twitchConnect'

_CONNECT_TOOLTIP = ('{HEADER}Twitch{/HEADER}{BODY}The channel is the one linked to your unicum.gg account. '
                    'Connect links this game to that account and your Twitch channel, in your browser: nothing '
                    'to type, you only confirm. Then the battle chat has a TO TWITCH receiver, and the garage '
                    'panel a field to write in your chat.{/BODY}')

# The button opening the site's support page in the player's browser. Not a
# setting: nothing is stored, the click only opens the page.
SUPPORT_VAR = 'support'

DISCORD_VAR = 'discord'

SOURCE_VAR = 'source'

DISCORD_URL = 'https://discord.gg/Hqbfb8YPbU'

SOURCE_URL = 'https://github.com/unicum-gg/unicum.gg-mod'

# Each line of the unicum.gg section: the variable, what it says, and the
# button's own word. Order matters, it is the order they are drawn in.
LINKS = (
    (SUPPORT_VAR, 'unicum.gg is free and has no ads', 'Support'),
    (DISCORD_VAR, 'Questions, ideas and bug reports', 'Discord'),
    (SOURCE_VAR, "The mod's source and its issues", 'GitHub'),
)

_LINK_TOOLTIPS = {
    SUPPORT_VAR: ('{HEADER}Support unicum.gg{/HEADER}{BODY}The site and this mod are free, with no ads and '
                  'nothing held back for payers. Opens the support page in your browser, where you choose '
                  'what you give, if anything.{/BODY}'),
    DISCORD_VAR: ('{HEADER}Discord{/HEADER}{BODY}The unicum.gg server, where the mod is talked about: ask a '
                  'question, say what is missing, or report what went wrong. Opens in your browser.{/BODY}'),
    SOURCE_VAR: ('{HEADER}GitHub{/HEADER}{BODY}Everything this mod does is written down and open to read. '
                 'Opens the repository in your browser, where issues are filed too.{/BODY}'),
}

# The button putting every setting back to what it was before anything was
# changed. Not a setting either: the click acts, nothing is stored.
RESET_VAR = 'resetDefaults'

RESET_LABEL = 'Every setting back to its default'

RESET_BUTTON = 'Reset'

_RESET_TOOLTIP = ('{HEADER}Reset{/HEADER}{BODY}Puts every setting of this mod back to what it was when it '
                  'was installed, at once, in this window and in the mods list alike. Nothing else is '
                  'touched: the account this game is linked to stays linked.{/BODY}')

# The account card's checkbox. Not a settings.json value: the card's own cross
# hides it for the Wargaming account logged in, in account.json, and this box
# is the way back, which the cross alone never offered.
CARD_VAR = 'accountCard'

# Labels the garage's notices send the player looking for, so a notice and the
# window cannot name the same box differently. The Twitch panel's notice once
# pointed at "Twitch chat in the garage", a box that never existed.
CARD_LABEL = 'unicum.gg account card'
# One line for the panel wherever it shows, one for the game's own chat. It was
# one line per place, and PANEL_CHOICES in the defaults says what that cost.
PANEL_LABEL = 'Chat panel'
BATTLE_CHAT_LABEL = 'Twitch chat in the battle chat'
# Named after what draws the chat rather than where the player is: the
# panel is the same panel in the garage and in the window over a battle.
PANEL_TEXT_LABEL = 'Chat text size in the panel'
BATTLE_TEXT_LABEL = 'Chat text size in the battle chat'

# Not a settings.json value either: the site owns this row, and the box is
# only drawn for the accounts allowed to move it.
HIDE_VAR = 'hideLoadouts'
HIDE_LABEL = 'Hide my loadouts from my page'

# Not a settings.json value either, for the same reason as the loadouts box:
# the site owns this row. Drawn for every linked account, supporter or not,
# since a player whose team practice would be readable by whoever they face
# next should not have to pay to keep it quiet.
#
# This is NOT the switch that stops the upload. That one is the row below,
# one entry per Wargaming account, since 2026-12-09 (see the defaults); this
# one hides the list on the player's own page and nothing more, so the words
# must not suggest that ticking it stops anything being sent.
#
# They used to suggest the opposite: "as they are whenever this mod is
# installed, turned off included" told the player there was no box at all, a
# fortnight after there was one, and a stale sentence about what this mod
# sends is what Wargaming's review refused a release over on 2026-12-08. The
# tooltip is built below, where it names the sending box out of `SEND_LABELS`.
HIDE_BATTLES_VAR = 'hideBattles'
HIDE_BATTLES_LABEL = 'Hide my battles from my page'

#: What the replay upload carries. Written when the box was removed, and the
#: box is back: `SEND_TOOLTIPS` hands it to the replay row below, and the
#: mod's description says the same thing in the same words.
REPLAYS_DESCRIPTION = (
    'The .wotreplay your client already writes for each battle is sent on top of the result. It '
    'carries everything your client saw, the battle chat included, which the result does not: so '
    'it shares what the other twenty-nine typed as well as what you typed. It is kept for a 3D '
    'view of a battle, which needs shell paths and hit geometry that cannot be collected after '
    'the fact. Your client keeps only the last battle unless you changed that, so the mod takes a '
    'copy before the next one overwrites it.')

# The three boxes that stop an upload, PER WARGAMING ACCOUNT (the map
# `uploads` in settings.json, see core/settings/defaults.py). Drawn for a
# linked account only, because an unlinked client sends none of the three
# anyway, and drawn at the bottom of the page: they answer a question a
# player may well never ask, and the site is built on the three being on.
#
# Each says WHAT leaves the client and WHEN, which is the half a box alone
# never tells, and which Wargaming's review of 2026-12-09 asked for in the
# window as well as in the listing.
SEND_VARS = {'battles': 'sendBattles', 'replays': 'sendReplays',
             'loadouts': 'sendLoadouts'}
SEND_LABELS = {'battles': 'Send my battle results',
               'replays': 'Send my replay files',
               'loadouts': 'Send my vehicle loadouts'}
SEND_TOOLTIPS = {
    'battles': ('{HEADER}' + SEND_LABELS['battles'] + '{/HEADER}{BODY}At the end of a battle, the '
                'result the game hands your client: the map, the mode, who was there, what each of '
                'them did, and your own positions sampled while you played. Nothing is sent during '
                'the battle; it waits for the garage. Untick it and nothing of your play reaches '
                'unicum.gg, including the battles you have already fought and not yet sent. This is '
                'for the account you are signed in with, not for this computer.{/BODY}'),
    'replays': ('{HEADER}' + SEND_LABELS['replays'] + '{/HEADER}{BODY}' + REPLAYS_DESCRIPTION
                + ' Untick it and the file stays on your disk; the result of the battle is still '
                'sent if its own box is ticked. The two travel together the other way: a replay '
                'is sent as part of a battle, so unticking the battle results unticks this one, '
                'and ticking this one ticks the battle results back on. This is for the account '
                'you are signed in with, not for this computer.{/BODY}'),
    'loadouts': ('{HEADER}' + SEND_LABELS['loadouts'] + '{/HEADER}{BODY}From the garage, how your '
                 'vehicles are set up: equipment, directives, crew skills, field modifications, '
                 'shells and consumables, which tanks your garage holds, and your marks of excellence. It is read in the garage and never in a battle. Untick it '
                 'and the setups already on your page are withdrawn as well as stopped. This is for '
                 'the account you are signed in with, not for this computer.{/BODY}'),
}

#: The two hiding boxes name the sending box, because the difference between
#: them is the thing players get wrong: one takes a list off the page, the
#: other stops the sending. The name comes out of `SEND_LABELS` so the
#: sentence cannot end up pointing at a box that has been renamed.
HIDE_BATTLES_TOOLTIP = (
    '{HEADER}' + HIDE_BATTLES_LABEL + '{/HEADER}{BODY}Only you see the Battles tab of your unicum.gg '
    'page. Your battles are still sent and still count in the site\'s statistics; the players you '
    'met still see you among their encounters. The box that stops them being sent at all is '
    + SEND_LABELS['battles'] + ', at the bottom of this page.{/BODY}')

REMEMBER_LABEL = 'Remember the accounts I sign in with'

#: The one box in this window that turns on the keeping of a credential, so
#: the tooltip says what is kept, where, and what turning it off does. OFF by
#: default for that reason (core/settings/defaults.py).
_REMEMBER_TOOLTIP = (
    '{HEADER}' + REMEMBER_LABEL + '{/HEADER}{BODY}Puts a second dropdown under the server on the '
    'login screen, listing the accounts this computer has signed in with, so switching between '
    'them is a choice instead of a password. What is kept per account is the relogin ticket the '
    'game itself issues to "remember me" -- never your password -- in a file only your Windows '
    'account can read. Turning this off again deletes that file rather than merely stopping new '
    'entries.{/BODY}')

MEASURE_LABEL = 'Measure what this mod costs'

_MODES_TOOLTIP = ('{HEADER}Whose stats, per mode{/HEADER}{BODY}Enemies only or Nobody keep the other team\'s '
                  'ratings and flags out of a mode, ranked battles for instance. It applies everywhere in battle: '
                  'players list, Tab, loading screen and above tanks.{/BODY}')

_TAB_TOOLTIP = ('{HEADER}Tab screen{/HEADER}{BODY}Press Tab first, then Alt: Alt then Tab switches windows. The '
                'random battles\' Tab screen shows no ratings either way.{/BODY}')

SUPPORTER_TITLE = 'Hide my loadouts'

SUPPORTER_MESSAGE = (
    'Taking your loadouts off your page is part of supporting unicum.gg. '
    'Everything the mod does stays free either way: the ratings, the flags, '
    'the markers, and sending your own battles and loadouts to your page. '
    'This switch only decides whether the page that names you shows the '
    'builds.')


def supporter_dialog():
    """Say why the loadouts box did not take, in front of the player.

    A dialog rather than a garage notification, and the difference is the
    whole point: the box is ticked INSIDE the settings window, where a
    message pushed behind it is read minutes later, by which time nobody
    knows what it is answering.

    Falls back to the notification if the client will not give us a dialog:
    this is an explanation, and an explanation that raises is worse than a
    plainer one.
    """
    try:
        from gui import DialogsInterface
        from gui.Scaleform.daapi.view.dialogs import (ConfirmDialogButtons,
                                                      SimpleDialogMeta)
    except ImportError:
        return _supporter_message()

    def answered(confirmed):
        if not confirmed:
            return
        try:
            from unicum.core import tank_button
            tank_button.open_url(tank_button.support_url('settings-loadouts'))
        except Exception:
            _logger.exception('the support page would not open')

    try:
        DialogsInterface.showDialog(
            SimpleDialogMeta(SUPPORTER_TITLE, SUPPORTER_MESSAGE,
                             ConfirmDialogButtons('Support unicum.gg', 'Close')),
            answered)
    except Exception:
        _logger.exception('the supporter dialog would not open')
        _supporter_message()


def _supporter_message():
    """The same thing said in the garage, when there is no dialog to be had."""
    try:
        from gui import SystemMessages
        SystemMessages.pushMessage(
            'unicum.gg: taking your loadouts off your page is part of '
            'supporting the project. Everything the mod does stays free '
            'either way.', type=SystemMessages.SM_TYPE.Warning)
    except Exception:
        _logger.exception('the supporter notice would not show')


def linked_notice(name, twitch):
    """Tell the player, in the garage notifications, how linking ended."""
    from gui import SystemMessages
    if name is None:
        SystemMessages.pushMessage('unicum.gg: the game could not be linked. Try Connect again.',
                                   type=SystemMessages.SM_TYPE.Warning)
    else:
        SystemMessages.pushMessage('unicum.gg: linked to %s. Start a battle chat message with !t to write '
                                   'in your Twitch chat.' % name, type=SystemMessages.SM_TYPE.Information)
