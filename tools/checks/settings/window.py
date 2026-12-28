# -*- coding: utf-8 -*-
"""The settings window: its values and settings.json translating both ways, and
the per-account reads behind the uploads boxes."""
from __future__ import absolute_import

from checks.common import check


def check_settings_window():
    """The window's values and settings.json's translate both ways."""
    from unicum.core.settings import DEFAULTS, validate
    from unicum.core.settings_window.codec import from_window, to_window
    from unicum.core.settings_window.labels import CARD_VAR, SHOW_CHOICES
    # The ratings window vars -- metric, the surface shows, the figures -- are
    # the Statistics section's now, so the window functions are driven with it
    # registered, as a client that has the archive drives them.
    from unicum.statistics.settings import SECTION as statistics_section
    S = (statistics_section,)

    values = validate(dict(DEFAULTS, metric='wn7', window='total', maxFlags=2,
                           battle={'flags': False, 'rating': True, 'average': True}), S)
    window = to_window(values, sections=S)
    check('dropdowns are stored by index', window['metric'] == 0 and window['window'] == 1)
    check('a screen is one choice of what it shows',
          SHOW_CHOICES[window['battleShow']][0] == 'Ratings only' and 'contactsAverage' not in window)
    check('an average goes with the ratings',
          from_window({'battleResultsShow': 2}, sections=S)['battleResults'] == {'rating': False, 'flags': True, 'average': False}
          and 'average' not in from_window({'contactsShow': 0}, sections=S)['contacts'])
    check('and read back to the same settings', validate(dict(values, **from_window(window, sections=S)), S) == values)
    check('an index out of range is ignored', 'metric' not in from_window({'metric': 9}, sections=S))

    # The two twin traps of a surface key that is not a switch. The window
    # rewrites a surface's dict whole, so a choice written beside the show
    # dropdown has to be merged into it rather than assigned over it; and
    # validate() reads every surface key with the same reader, which used to
    # be the boolean one and would have turned 'tank' back into its default
    # without a word. Either one alone makes a setting that resets itself.
    from unicum.core.settings import FIGURE_CHOICES, FIGURED
    from unicum.core.settings_window.labels import FIGURE_LABELS
    check('the figures dropdown has a label for each of its values',
          len(FIGURE_LABELS) == len(FIGURE_CHOICES))
    for index, name in enumerate(FIGURE_CHOICES):
        sent = from_window({'battleFigures': index}, sections=S)
        check('the window sends back %s, and it survives validation' % name,
              sent['battle']['figures'] == name
              and validate(dict(DEFAULTS, **sent), S)['battle']['figures'] == name)
    check('a figures choice rides beside what the show dropdown writes',
          from_window({'battleShow': 1, 'battleFigures': 1}, sections=S)['battle']
          == {'rating': True, 'flags': False, 'average': True, 'figures': 'tank'})
    check('and a surface that has no such choice is never sent one',
          [s for s in ('contacts', 'profile') if s not in FIGURED]
          and 'contactsFigures' not in to_window(values, sections=S))
    check('an index out of range leaves the choice alone',
          'figures' not in from_window({'battleFigures': 9}, sections=S).get('battle', {}))

    # The hidden switch this grew out of. It shipped for a day, settable only
    # by hand, so the file of whoever did is owed its meaning.
    check('a settings.json written when this was onTank is read as the tank',
          validate({'battle': {'onTank': True}}, S)['battle']['figures'] == 'tank')
    check('and one that says otherwise lands on the default',
          validate({'battle': {'onTank': False}}, S)['battle']['figures'] == 'both'
          and validate({'battle': {'figures': 'nonsense'}}, S)['battle']['figures'] == 'both')
    check('a choice already written wins over the switch it replaced',
          validate({'battle': {'onTank': True, 'figures': 'career'}}, S)['battle']['figures'] == 'career')
    check('the account card box shows the card by default and follows its state',
          to_window(values, sections=S)[CARD_VAR] is True and to_window(values, False, sections=S)[CARD_VAR] is False)
    check('the account card box is not a settings.json value', CARD_VAR not in from_window({CARD_VAR: False}, sections=S))

    from unicum.core.settings_window.labels import HIDE_LABEL, HIDE_VAR
    check('the hiding box follows the site rather than settings.json',
          to_window(values, sections=S)[HIDE_VAR] is False
          and to_window(values, True, True, sections=S)[HIDE_VAR] is True
          and HIDE_VAR not in from_window({HIDE_VAR: True}, sections=S))

    from unicum.core.settings_window.codec import read_native
    from unicum.core.settings_window.labels import SEND_VARS
    from unicum.core.settings_window.native import native_page
    lines = [line.split(u'\t') for line in native_page(values, sections=S).split(u'\n')]
    # Both hiding boxes are rows the site owns on the page that names the
    # player, so a game linked to no account is shown neither: there is no
    # page to take anything off, and a box that commands nothing is worse
    # than no box. The loadouts one was drawn there until 2026-12-09.
    check('the hiding boxes are left out when no account is linked',
          not [line for line in lines
               if line[0] == u'checkbox' and line[2] == HIDE_LABEL])
    # Offered to every LINKED account since 2026-12-09, supporter or not,
    # and unticked for one that cannot use it. Hidden, it was a setting
    # nobody knew existed; the refusal is said in the garage notifications
    # when it is ticked (`codec.to_settings`), which is the half this one
    # cannot see.
    not_yet = [line.split(u'\t') for line
               in native_page(values, True, False, False, False, sections=S).split(u'\n')]
    offered = [line for line in not_yet
               if line[0] == u'checkbox' and line[2] == HIDE_LABEL]
    check('and offered, unticked, to a linked account that cannot use it',
          len(offered) == 1 and offered[0][3] == u'0')
    supporter = [line.split(u'\t') for line
                 in native_page(values, True, True, True, False, sections=S).split(u'\n')]
    boxes = [line[2] for line in supporter if line[0] == u'checkbox']
    hiding = [line for line in supporter if line[0] == u'checkbox' and line[2] == HIDE_LABEL]
    check('and is offered, ticked, to a supporter who has hidden theirs',
          len(hiding) == 1 and hiding[0][3] == u'1')
    check('as the first box of the account group, which no longer shares anything',
          boxes.index(HIDE_LABEL) == 0)
    from unicum.core.settings_window.labels import HIDE_BATTLES_LABEL
    check('the battle-hiding box is left out when no account is linked',
          HIDE_BATTLES_LABEL not in [line[2] for line in lines if line[0] == u'checkbox'])
    linked = [line.split(u'\t') for line
              in native_page(values, True, False, False, True, sections=S).split(u'\n')]
    battles = [line for line in linked if line[0] == u'checkbox' and line[2] == HIDE_BATTLES_LABEL]
    check('and offered, ticked, to any linked account that has hidden its battles',
          len(battles) == 1 and battles[0][3] == u'1')
    # The three uploads, each with a box since 2026-12-09, and drawn only for
    # an account that is signed in: a client with no account sends none of
    # them, so a box there would answer a question nobody could act on.
    boxed = [line[1] for line in linked if line[0] == u'checkbox']
    check('the send boxes are left out when nothing is signed in',
          not [var for var in boxed if var in SEND_VARS.values()])
    signed_in = [line.split(u'\t') for line in native_page(
        values, True, False, False, True,
        uploads={'battles': True, 'replays': False, 'loadouts': True}, sections=S).split(u'\n')]
    sending = dict((line[1], line[3]) for line in signed_in if line[0] == u'checkbox'
                   and line[1] in SEND_VARS.values())
    check('and drawn for one, each at that account\'s own answer',
          sending == {SEND_VARS['battles']: u'1', SEND_VARS['replays']: u'0',
                      SEND_VARS['loadouts']: u'1'})
    # The replay box commands nothing with the battles off, so it is drawn
    # off: a ticked box that does not do its one job is worse than a box
    # that moved. `codec._apply_uploads` writes it off for the same reason,
    # so the screen and the file never disagree.
    from unicum.core.settings_window.codec import _apply_uploads, to_window
    drawn = to_window(values, uploads={'battles': False, 'replays': True,
                                       'loadouts': True})
    check('the replay box is drawn off whenever the battles are',
          drawn[SEND_VARS['replays']] is False
          and drawn[SEND_VARS['loadouts']] is True)

    class _Written(object):
        """A store that answers what it holds and remembers what it is told."""

        def __init__(self, held):
            self.held = held
            self.changes = None

        def account(self):
            return '7'

        def uploads(self, account=None):
            return dict(self.held)

        def update(self, changes):
            self.changes = changes

    def applying(before, sent):
        store = _Written(before)
        _apply_uploads(dict((SEND_VARS[kind], value) for kind, value in sent.items()),
                       store)
        return (store.changes or {}).get('uploads', {}).get('7')

    both = {'battles': True, 'replays': True, 'loadouts': True}
    check('unticking the battles takes the replays with them',
          applying(both, {'battles': False, 'replays': True, 'loadouts': True})
          == {'battles': False, 'replays': False, 'loadouts': True})
    # The other way round, which is the same rule read from the other end:
    # asking for the file is asking for the battle it rides in.
    off = {'battles': False, 'replays': False, 'loadouts': True}
    check('and ticking the replays brings the battles back on',
          applying(off, {'battles': False, 'replays': True, 'loadouts': True})
          == {'battles': True, 'replays': True, 'loadouts': True})
    check('the battles alone are still a choice',
          applying(off, {'battles': True, 'replays': False, 'loadouts': True})
          == {'battles': True, 'replays': False, 'loadouts': True})
    check('and nothing is written when nothing moved',
          applying(both, {'battles': True, 'replays': True, 'loadouts': True}) is None)
    from unicum.core.settings import Settings
    forced = Settings.__new__(Settings)
    forced._values = validate({'enabled': False,
                               'uploads': {'7': {'battles': True, 'replays': True,
                                                 'loadouts': True}}})
    forced.account = lambda: '7'
    check('an opted-in account sends all three with the mod turned off, because '
          'that switch is about what it draws',
          forced.sends_loadouts() and forced.sends_replays() and forced.sends_battles())
    # It was not always about that. Up to 0.11.1 the same switch stopped the
    # loadout and the replay upload as well, so a file from those builds that
    # says the mod was off is a file that says those two were stopped, and
    # Wargaming's review asked on 2026-12-10 for such an answer to be carried
    # forward. What tells the two apart is a flat key only those builds wrote:
    # without one, `enabled` means today what it says today, which is the
    # assertion just above.
    older = Settings.__new__(Settings)
    older._values = validate({'enabled': False, 'sendReplays': True})
    check('a file from a build where it also stopped them records that no',
          older._values['uploadsBefore'] == {'replays': False, 'loadouts': False})
    check('and the opt-in holds all three off until the player turns them on',
          not older.sends_battles() and not older.sends_replays()
          and not older.sends_loadouts())
    said_no = Settings.__new__(Settings)
    said_no._values = validate({'uploads': {'7': {'battles': False, 'replays': False,
                                                  'loadouts': False}}})
    check('an account that said no to all three sends none of them',
          not any([said_no.sends_battles.__func__(_AccountIs(said_no, '7')),
                   said_no.sends_replays.__func__(_AccountIs(said_no, '7')),
                   said_no.sends_loadouts.__func__(_AccountIs(said_no, '7'))]))
    check('and another account that has not opted in sends none either',
          not any([said_no.sends_battles.__func__(_AccountIs(said_no, '8')),
                   said_no.sends_replays.__func__(_AccountIs(said_no, '8')),
                   said_no.sends_loadouts.__func__(_AccountIs(said_no, '8'))]))
    tabs = lambda page: [line.split(u'\t')[1] for line in page.split(u'\n')
                        if line.startswith(u'tab\t')]
    check('the settings tab draws one sub-tab per mod it knows',
          [line[1] for line in lines if line[0] == u'tab']
          == [u'Main', u'Statistics'])
    # The point of the split, and what a player with one archive sees: the
    # core's own sub-tab and that mod's, and not the others' options. Every mod
    # but Statistics owns its settings as a section now (discord, reload,
    # accounts, minimap, skirmish, twitch), not drawn here unless registered:
    # its own check does that, this is the core's legacy page, so Statistics
    # stands in for "the one archive a player has".
    alone = native_page(values, installed={'core', 'statistics'}, sections=S)
    check('and only the ones installed, when it is told which',
          tabs(alone) == [u'Main', u'Statistics'])
    check('so no Twitch setting is offered without its archive',
          not any(line.split(u'\t')[1] in (u'twitchPanel', u'minimapNames', u'roomSort')
                  for line in alone.split(u'\n')
                  if line.startswith((u'dropdown\t', u'checkbox\t'))))
    check('while the rating setting it does have is',
          any(line.startswith(u'dropdown\tmetric\t') for line in alone.split(u'\n')))
    check('and the core keeps what belongs to it, whatever else is installed',
          any(line.startswith(u'checkbox\ttankButton\t') for line in alone.split(u'\n'))
          and any(line.startswith(u'checkbox\taccountCard\t') for line in alone.split(u'\n')))
    flags = [line for line in lines if line[0] == u'dropdown' and line[1] == u'maxFlags'][0]
    check('a dropdown carries its index, its offset and its options',
          flags[3:] == [u'1', u'1', u'1|2|3'] and len([l for l in lines if l[0] == u'dropdown']) == 27)
    from unicum.core.settings_window.labels import (DISCORD_VAR, LINKS, SOURCE_VAR,
                                               SUPPORT_VAR)
    from unicum.core.settings_window.window import link_url
    unlinked = [line.split(u'\t') for line in native_page(values, sections=S).split(u'\n')]
    check('the settings tab has the link buttons, whatever the Twitch state',
          all([u'button', var, text, word] in lines and [u'button', var, text, word] in unlinked
              for var, text, word in LINKS))
    check('each one opens its own page, the support one tagged with what opened it',
          link_url(SUPPORT_VAR, 'settings-tab').startswith('https://unicum.gg/support?')
          and 'utm_content=settings-tab' in link_url(SUPPORT_VAR, 'settings-tab')
          and link_url(DISCORD_VAR, 'x').startswith('https://discord.gg/')
          and link_url(SOURCE_VAR, 'x') == 'https://github.com/unicum-gg/unicum.gg-mod'
          and link_url('maxFlags', 'x') is None)
    from unicum.twitch.settings import CONNECT_VAR
    raw, buttons = read_native(u'maxFlags\td\t3\nmetric\td\t1\ntankButton\tc\t0\n%s\tb\t1\nbad line' % CONNECT_VAR)
    check('what the tab sends back reads as the window\'s values',
          raw == {'maxFlags': 3, 'metric': 1, 'tankButton': False} and buttons == [CONNECT_VAR]
          and from_window(raw, sections=S) == {'maxFlags': 3, 'metric': 'wn8', 'tankButton': False})


def check_the_dev_unlink_button_is_stripped_from_a_release():
    """The developer-only Unlink button draws in a checkout and never ships.

    It runs the sign-in flow again without leaving the garage, so it acts on
    the account link -- which is exactly why it must not reach a player. The
    build rewrites VERSION (tools/build_mods_lib.py), so the gate is
    `config.is_dev()`; this stands a release VERSION in to drive both states,
    and checks the live settings tab draws the button in a dev checkout, not in
    a release, and only when an account is linked (there is otherwise nothing
    to unlink). The click is routed by `handle_button`, which acts on the link
    and tolerates a client that has none.
    """
    import unicum
    from unicum.core import config
    from unicum.core.settings import DEFAULTS, validate
    from unicum.core.settings_window.labels import UNLINK_VAR
    from unicum.core.settings_window.native import native_page
    from unicum.core.settings_window.window import handle_button
    from unicum.statistics.settings import SECTION as statistics_section
    S = (statistics_section,)
    values = validate(dict(DEFAULTS), S)

    def has_unlink(page):
        return any(line.split(u'\t')[:2] == [u'button', UNLINK_VAR]
                   for line in page.split(u'\n'))

    # battles_hidden carries whether an account is linked: a bool when it is,
    # None when it is not (settings_tab passes it that way). The fourth
    # positional is battles_hidden.
    linked = lambda: native_page(values, True, False, False, False, sections=S)
    unlinked = lambda: native_page(values, sections=S)

    held = unicum.VERSION
    try:
        unicum.VERSION = '0.1.0-dev'
        check('the dev checkout draws the Unlink button when an account is linked',
              config.is_dev() and has_unlink(linked()))
        check('and not when no account is linked, since there is nothing to unlink',
              not has_unlink(unlinked()))
        unicum.VERSION = '0.21.4'
        check('a released build strips the Unlink button even with an account linked',
              not config.is_dev() and not has_unlink(linked()))
    finally:
        unicum.VERSION = held

    class _Store(object):
        """handle_button reaches the link before it reads sections, so a store
        that answers none is all this needs."""

        def sections(self):
            return ()

    class _Link(object):
        def __init__(self):
            self.unlinked = False

        def unlink(self):
            self.unlinked = True

    link = _Link()
    check('clicking Unlink unlinks the account',
          handle_button(UNLINK_VAR, _Store(), 'settings-tab', link) is True and link.unlinked)
    check('and with no account linked it is a handled no-op, not a crash',
          handle_button(UNLINK_VAR, _Store(), 'settings-tab', None) is True)


class _AccountIs(object):
    """A Settings whose signed-in account is fixed, for the per-account reads.

    `Settings.account` asks the client, which no check has. Everything else
    is the real store: the values, the defaults and the reading of the map.
    """

    def __init__(self, settings, account):
        self._values = settings._values
        self._account = account

    def account(self):
        return self._account

    def uploads(self, account=None):
        from unicum.core.settings import Settings
        return Settings.uploads.__func__(self, account)
