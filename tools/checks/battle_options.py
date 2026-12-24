"""Checks for the battle options: whose ratings each mode shows, and reload announcements."""

from checks.common import check


def check_battle_modes(workdir):
    """Per mode, allies and enemies are switched apart, and survive a partial change."""
    import os
    from unicum.core.modes import mode_of, wg_mode_of
    from unicum.core.runtime.session import Session
    from unicum.core.settings import MODES, Settings, validate
    from unicum.core.settings_window.codec import from_window, to_window
    from unicum.core.settings_window.labels import TEAM_CHOICES
    # `modes` is a Statistics key now (whose ratings a battle of each kind
    # shows), so the section is registered and threaded as a client with the
    # archive has it, and the store is read through the Reader the surfaces get.
    from unicum.statistics.settings import SECTION as statistics_section
    from unicum.statistics.reading import Reader
    S = (statistics_section,)

    class Bonus(object):
        REGULAR = 1
        RANKED = 22
        COMP7 = 43
        COMP7_LIGHT = 49
        SORTIE_2 = 20
        EPIC_BATTLE = 27
        TRAINING = 2
        EPIC_RANDOM = 24
        FORT_BATTLE_2 = 21

    check('a bonus type tells its mode apart',
          [mode_of(t, Bonus) for t in (1, 22, 43, 49, 20, 27, 2, 999)] ==
          ['random', 'ranked', 'onslaught', 'onslaught', 'stronghold', 'frontline', 'training', 'other'])

    # Which Wargaming block a per-vehicle figure is read from. Grand
    # Battles is the case worth a check of its own: this mod counts it as
    # random, because it is the random queue's own 30v30, while Wargaming
    # keeps a separate `epic` block for it -- and Frontline, which the game
    # also calls epic something, has no block at all.
    check('a bonus type names the block its figures come from',
          [wg_mode_of(t, Bonus) for t in (1, 24, 20, 21, 27, 22, 43, 2, 999)] ==
          ['random', 'epic', 'stronghold_skirmish', 'stronghold_defense',
           None, None, None, None, None])

    values = validate({}, S)
    check('every mode shows both teams by default',
          all(values['modes'][mode] == {'allies': True, 'enemies': True} for mode in MODES))

    store = os.path.join(workdir, 'modes-check', 'settings.json')
    store_obj = Settings(Session(generation=0), store=store)
    store_obj.add_section(statistics_section)
    settings = Reader(store_obj)
    settings.update({'modes': {'ranked': {'enemies': False}}})
    check('hiding the enemies of one mode keeps its allies and the other modes',
          not settings.shows_team('ranked', False) and settings.shows_team('ranked', True)
          and settings.shows_team('random', False))
    check('a mode it does not know follows "other"', settings.shows_team('seasonal', False))

    window = to_window(settings.values(), sections=S)
    check('a mode is one choice of teams in the window',
          TEAM_CHOICES[window['modeRanked']][0] == 'Allies only'
          and TEAM_CHOICES[window['modeOnslaught']][0] == 'Both teams')
    check('every choice of teams reads back to its two switches',
          [from_window({'modeRandom': index}, sections=S)['modes']['random'] for index in range(len(TEAM_CHOICES))]
          == [{'allies': a, 'enemies': e} for _, a, e in TEAM_CHOICES]
          and 'modes' not in from_window({'modeRandom': 7}, sections=S)
          and 'modes' not in from_window({'modeRandom': True}, sections=S))
    check('and read back to the same settings',
          validate(dict(settings.values(), **from_window(window, sections=S)), S) == settings.values())


def check_reload_settings(workdir):
    """The announcer's settings, owned by the mod and not the core.

    The core carries no reload key now: the section validates them, the two
    windows draw them only when it is registered, and the announcer reads them
    through the mod's own reader. What `validate` and `reading.py` used to do
    for the core is asserted here against the section instead, where it moved.
    """
    import os
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings, validate
    from unicum.core.settings_window.codec import from_window, to_window
    from unicum.core.settings_window.native import native_page
    from unicum.reload.settings import Reader, SECTION

    check('the core on its own knows nothing of the reload keys',
          'autoReload' not in validate({}) and 'reloadFloor' not in validate({}))
    check('the section starts off, at a five-second floor',
          SECTION.defaults() == {'autoReload': 'off', 'reloadFloor': '5'})
    check('a settings.json that said true or false still says what it meant',
          SECTION.validate({'autoReload': True})['autoReload'] == 'all'
          and SECTION.validate({'autoReload': False})['autoReload'] == 'off'
          and SECTION.validate({'autoReload': 'nonsense'})['autoReload'] == 'off'
          and SECTION.validate({})['autoReload'] == 'off')
    check('a reload floor it does not know keeps the default',
          SECTION.validate({'reloadFloor': '3'})['reloadFloor'] == '3'
          and SECTION.validate({'reloadFloor': 'nonsense'})['reloadFloor'] == '5')

    store = os.path.join(workdir, 'reload-settings', 'settings.json')
    settings = Settings(Session(generation=0), store=store)
    settings.add_section(SECTION)
    check('registering the section brings its keys into the store at their default',
          settings['autoReload'] == 'off' and settings['reloadFloor'] == '5')
    sections = settings.sections()

    window = to_window(settings.values(), sections=sections)
    check('the choices go to the window as indexes and read back',
          window['autoReload'] == 0 and window['reloadFloor'] == 0
          and from_window({'autoReload': 1}, sections=sections) == {'autoReload': 'all'}
          and from_window({'reloadFloor': 2}, sections=sections) == {'reloadFloor': '0'})
    check('and a full round trip changes nothing',
          validate(dict(settings.values(), **from_window(window, sections=sections)), sections)
          == settings.values())

    def tabs(page):
        return [line.split(u'\t')[1] for line in page.split(u'\n') if line.startswith(u'tab\t')]

    mine = native_page(settings.values(), installed={'core', 'reload'}, sections=sections)
    check('the native tab draws a Reload sub-tab with the two dropdowns, with that archive',
          u'Reload' in tabs(mine)
          and any(line.startswith(u'dropdown\tautoReload\t') for line in mine.split(u'\n'))
          and any(line.startswith(u'dropdown\treloadFloor\t') for line in mine.split(u'\n')))
    without = native_page(settings.values(), installed={'core', 'statistics'}, sections=sections)
    check('and nothing of the reload for a player without its archive',
          u'Reload' not in tabs(without)
          and not any(line.startswith(u'dropdown\tautoReload\t') for line in without.split(u'\n')))

    # The reader the announcer holds, now the core's settings object answers
    # none of this.
    reader = Reader(settings)
    check('the reader says announcing is off at the default', not reader.shows_auto_reload())
    settings.update({'autoReload': 'all'})
    check('and on once it is turned on, at the floor the store holds',
          reader.shows_auto_reload() and reader.reload_floor() == 5.0
          and reader.announces_reload(False) and reader.announces_reload(True))
    settings.update({'autoReload': 'magazine'})
    check('autoloaders only announces a magazine and not a single shot',
          reader.announces_reload(True) and not reader.announces_reload(False))
    empty = Reader({'enabled': True})
    check('a store with the keys missing reads as off, never raising',
          not empty.shows_auto_reload() and empty.reload_floor() == 5.0
          and not empty.announces_reload(True))


def check_reload_announcer():
    """A shot and the reload it starts are announced once, within the chat's limits."""
    from unicum.reload.deciding import COOLDOWN, ReloadAnnouncer

    now = [100.0]
    sent = []
    announcer = ReloadAnnouncer(lambda: now[0], lambda: sent.append(now[0]))

    def settle():
        now[0] += 0.6
        announcer.tick()

    announcer.shells(1, 30, 1)
    announcer.reload(12.0, False)
    settle()
    check('a battle starting, with no shot, is not announced', sent == [])

    now[0] += 20.0
    announcer.shells(1, 29, 1)
    announcer.tick()
    check('a shot alone, with no reload reported, decides nothing', sent == [])
    announcer.reload(12.0, False)
    check('a shot then its reload is announced, the moment the reload lands',
          len(sent) == 1)
    settle()
    check('and the tick that follows does not announce it again', len(sent) == 1)

    now[0] += 12.0
    announcer.reload(12.0, False)
    announcer.shells(1, 28, 1)
    settle()
    check('the reload may come before the shot', len(sent) == 2)

    now[0] += 12.0
    announcer.reload(0.7, False)
    announcer.shells(1, 27, 1)
    now[0] += 0.2
    announcer.reload(11.5, False)
    settle()
    check('the end of the last reload at the shot does not hide the new one', len(sent) == 3)

    now[0] += 12.0
    announcer.shells(1, 26, 1)
    announcer.reload(2.5, False)
    settle()
    check('a reload shorter than the floor is not announced', len(sent) == 3)

    # The floor is a setting now, not the chat cooldown it used to be. A
    # player whose gun reloads in 2.5s saw nothing ever and had no way to
    # find out why, so they can lower it; what still spaces the sends is the
    # cooldown below, which is a separate guard.
    low = []
    loose = ReloadAnnouncer(lambda: now[0], lambda: low.append(1), floor=lambda: 0.0)
    loose.shells(1, 26, 1)
    loose.shells(1, 25, 0)
    loose.reload(2.5, False)
    now[0] += 0.6
    loose.tick()
    check('and is announced once the floor is lowered to nothing', len(low) == 1)

    now[0] += COOLDOWN + 1
    announcer.shells(1, 25, 2)
    announcer.reload(2.0, True)
    settle()
    check('a shell out of a magazine that is not empty is not announced', len(sent) == 3)
    now[0] += 2.0
    announcer.shells(1, 24, 0)
    announcer.reload(20.0, True)
    settle()
    check('the last shell of a magazine is', len(sent) == 4)

    now[0] += 1.0
    announcer.shells(1, 23, 0)
    announcer.reload(20.0, True)
    settle()
    check('nothing within the cooldown of the last announcement', len(sent) == 4)

    now[0] += 30.0
    announcer.shells(1, 22, 1)
    now[0] += 5.0
    announcer.reload(12.0, False)
    announcer.tick()
    check('a shot and a reload far apart are not paired', len(sent) == 4)

    # Autoloaders only: a gun that reloads after every shot says nothing.
    picked = []
    only = ReloadAnnouncer(lambda: now[0], lambda: picked.append(now[0]),
                           allows=lambda magazine: bool(magazine))
    def settle_only():
        now[0] += 0.6
        only.tick()

    now[0] += 60.0
    only.shells(1, 10, 1)
    only.reload(20.0, False)
    settle_only()
    check('a single-shot gun is left out when only autoloaders are announced', picked == [])
    now[0] += 60.0
    only.shells(1, 9, 0)
    only.reload(20.0, True)
    settle_only()
    check('an autoloader with its magazine empty is still announced', len(picked) == 1)

    # A change of shell reloads the gun with the new one, and used to be
    # heard by nothing: the decision only ever armed on a shot.
    now[0] += 60.0
    only.swapped()
    only.reload(20.0, False)
    settle_only()
    check('a change of shell is announced on a single-shot gun, '
          'though its shots are not', len(picked) == 2)

    now[0] += 60.0
    only.swapped()
    only.reload(20.0, True)
    settle_only()
    check('and with shells still in the magazine, which is the point of it',
          len(picked) == 3)

    now[0] += 60.0
    only.swapped()
    settle_only()
    check('a press the client refused, bringing no reload, is not announced',
          len(picked) == 3)

    now[0] += 60.0
    only.swapped()
    only.reload(2.0, False)
    settle_only()
    check('nor a swap whose reload is under the chat cooldown', len(picked) == 3)

    # The shot came first and its reload is the one on the way.
    now[0] += 60.0
    only.shells(1, 8, 2)
    now[0] += 0.1
    only.swapped()
    only.reload(20.0, True)
    settle_only()
    check('a swap does not steal the reload of a shot already waiting',
          len(picked) == 3)

    # Not half a second later. The wait is there to tell the tail of the
    # previous reload from the one the shot started, and a report already
    # over the cooldown cannot lose that comparison, so it is acted on as it
    # arrives. Half a second of silence was heard as lag.
    now[0] += 60.0
    only.shells(1, 7, 0)
    only.reload(20.0, True)
    check('a reload past the cooldown is announced as it arrives, with no tick',
          len(picked) == 4)
    settle_only()
    check('and the settled tick does not announce it twice', len(picked) == 4)

    # The ambiguous case still waits: the first report is the tail of the
    # reload before, and the real one lands a moment later.
    now[0] += 60.0
    only.reload(0.4, True)
    only.shells(1, 6, 0)
    check('a report under the cooldown decides nothing by itself', len(picked) == 4)
    now[0] += 0.2
    only.reload(20.0, True)
    check('the report that settles it is acted on at once', len(picked) == 5)

    # The C key: a clip reloaded on purpose, with shells still in it. Heard by
    # nothing before, for the same reason a swap was not: the decision only
    # ever armed on a shot, and the press fires none.
    now[0] += 60.0
    only.reloaded()
    only.reload(20.0, True)
    settle_only()
    check('a clip reloaded by hand is announced', len(picked) == 6)

    now[0] += 60.0
    only.reloaded()
    settle_only()
    check('a press the client dropped, bringing no reload, is not announced',
          len(picked) == 6)

    # The press answers nothing, so a full clip or an autoloader reaches here
    # as an ordinary press. What keeps it quiet is that no reload follows,
    # which is the case above, not a guess made about the gun.
    now[0] += 60.0
    only.shells(1, 5, 2)
    now[0] += 0.1
    only.reloaded()
    only.reload(20.0, True)
    settle_only()
    check('a manual reload does not steal the reload of a shot already waiting',
          len(picked) == 6)

    # Off means off, for either press as much as for a shot.
    silent = []
    quiet = ReloadAnnouncer(lambda: now[0], lambda: silent.append(now[0]),
                            allows_press=lambda: False)
    now[0] += 60.0
    quiet.swapped()
    quiet.reload(20.0, False)
    now[0] += 0.6
    quiet.tick()
    check('a change of shell says nothing with announcements off', silent == [])
    now[0] += 60.0
    quiet.reloaded()
    quiet.reload(20.0, True)
    now[0] += 0.6
    quiet.tick()
    check('nor does a manual reload', silent == [])


def check_overheated_gun():
    """The gun overheating, which reaches no reload report at all.

    An auto-shoot gun fires 200 shells a minute out of a clip of 400: it never
    reloads in a way the announcer could hear, and the only time it stops is
    the half minute it spends cooling. The client already says the right thing
    when asked then, since `sendReloadingCommand` picks the overheat command up
    by itself, so all of this is about noticing.
    """
    import os
    import re

    from checks.common import REPO
    from unicum.reload.announcer import AutoReload
    from unicum.reload.deciding import ReloadAnnouncer
    from unicum.reload.overheat import OVERHEATED, SECONDS, Watch, cooldown

    class Gun(object):
        # A clip of 400 shells, which on these guns is the whole load.
        isCassetteClip = True

        def hasAutoReload(self):
            return False

    class Ammo(object):
        """The ammo controller as the overheat mechanic leaves it."""

        def __init__(self):
            self.special = None

        def overheat(self, seconds):
            # What OverheatGunAmmoState.getSpecialReloadMessage answers: its
            # own chat command, and messageArgs(floatArg1=ceil(the cooldown)).
            self.special = (OVERHEATED, {SECONDS: seconds, 'strArg1': ''})

        def getSpecialReloadMessage(self):
            return self.special

        def getGunSettings(self):
            return Gun()

    ammo = Ammo()
    check('a gun that is not overheated reports nothing', cooldown(ammo) is None)
    ammo.special = ('RELOADING_UNAVAILABLE', {SECONDS: 12.0})
    check('and another mechanic\'s special reload is not an overheat', cooldown(ammo) is None)
    ammo.overheat(27.0)
    check('an overheated gun reports the seconds it is locked for', cooldown(ammo) == 27.0)
    # getCoolingTime answers -1 until the gun is actually cooling: better to
    # wait an update than to announce a figure the client does not have.
    ammo.overheat(-1.0)
    check('a cooldown the client cannot state yet is not one', cooldown(ammo) is None)

    watch = Watch()
    ammo.overheat(27.0)
    check('the watch answers the moment the gun overheats', watch.look(ammo) == 27.0)
    check('and not again while it cools, however often the mechanics update',
          [watch.look(ammo) for _ in range(5)] == [None] * 5)
    ammo.special = None
    check('a gun coming back says nothing by itself', watch.look(ammo) is None)
    ammo.overheat(27.0)
    check('and the next overheat is answered again', watch.look(ammo) == 27.0)

    now = [100.0]
    sent = []
    announcer = ReloadAnnouncer(lambda: now[0], lambda: sent.append(now[0]))
    announcer.overheated(27.0, True)
    check('an overheat is announced', sent == [100.0])

    # The shot that overheated the gun and the overheat are one thing to the
    # team. The shot would have been dropped anyway, with 399 shells still in
    # the clip, but it is dropped here rather than left to the pairing.
    now[0] += 60.0
    announcer.shells(1, 400, 400)
    now[0] += 0.1
    announcer.shells(1, 399, 399)
    announcer.overheated(27.0, True)
    now[0] += 0.6
    announcer.tick()
    check('the overheat is announced once, with the shot that caused it dropped',
          len(sent) == 2)

    now[0] += 1.0
    announcer.overheated(27.0, True)
    check('a second overheat inside the chat cooldown is not announced', len(sent) == 2)

    off = []
    never = ReloadAnnouncer(lambda: now[0], lambda: off.append(1),
                            allows=lambda magazine: False)
    never.overheated(27.0, True)
    check('and none at all with announcements off', off == [])

    short = []
    picky = ReloadAnnouncer(lambda: now[0], lambda: short.append(1), floor=lambda: 5.0)
    picky.overheated(2.0, True)
    check('a lock shorter than the floor is left alone, like any reload', short == [])

    class Recorder(object):
        def __init__(self):
            self.overheats = []

        def overheated(self, seconds, magazine):
            self.overheats.append((seconds, magazine))

    follower = AutoReload(None, None)
    follower._ammo = ammo
    follower._announcer = Recorder()
    ammo.special = None
    follower._on_states()
    ammo.overheat(27.0)
    follower._on_states()
    follower._on_states()
    check('the follower hands the overheat over once, with the gun it is on',
          follower._announcer.overheats == [(27.0, True)])

    # Nothing stays attached to a battle that is over. The overheat is the
    # third event this follows, and letting go of a controller built fresh for
    # every battle is the one thing _detach is there for.
    source = open(os.path.join(REPO, 'src', 'unicum', 'reload', 'announcer.py')).read()
    followed = set(re.findall(r'\.(on\w+) \+=', source))
    released = set(re.findall(r'\.(on\w+) -=', source))
    check('every battle event the follower takes, it gives back: %s'
          % ', '.join(sorted(followed)),
          followed == released and 'onAmmoStatesUpdated' in followed)


def check_alt_only():
    """The battle ratings that wait for the extended info key, per surface."""
    from unicum.core.settings import validate
    from unicum.core.settings_window.codec import from_window, to_window
    # The `altOnly` keys the battle ratings wait behind are the Statistics
    # section's now (the minimap owns its own `minimap` key); the core carries
    # none of them, so the section is registered to drive this.
    from unicum.statistics.settings import SECTION as statistics_section
    S = (statistics_section,)

    check('the core alone carries no alt key at all',
          'altOnly' not in validate({}))
    values = validate({}, S)
    check('the ratings show without Alt by default',
          values['altOnly'] == {'markers': False, 'panel': False, 'tab': False, 'loading': False,
                                'results': False, 'skirmishRoom': False, 'stronghold': False})
    # The minimap labels wait for Alt by default too, but their key is the
    # minimap mod's now (checked in check_minimap_settings), deep-merged into
    # this dict when it registers; Statistics alone does not carry it.
    check('Statistics alone does not carry the minimap key', 'minimap' not in values['altOnly'])
    check('the skirmish room waits for Alt like a battle screen, the contacts never do',
          'skirmishRoom' in values['altOnly'] and 'stronghold' in values['altOnly']
          and 'contacts' not in values['altOnly'])
    values = validate({'altOnly': {'markers': True, 'panel': 'yes', 'loading': True}}, S)
    check('waiting for Alt is set per surface, a bad value keeps the default',
          values['altOnly'] == {'markers': True, 'panel': False, 'tab': False, 'loading': True,
                                'results': False, 'skirmishRoom': False, 'stronghold': False})
    window = to_window(values, sections=S)
    check('the Alt choices go to the window and back',
          window['altOnlyMarkers'] == 1 and window['altOnlyPanel'] == 0 and window['altOnlyLoading'] == 1
          and validate(dict(values, **from_window(window, sections=S)), S) == values)


def check_minimap_settings(workdir):
    """The minimap labels' two settings, owned by the mod.

    The core carries no minimap key now. The flat `minimapNames` and the one
    `altOnly['minimap']` key belong to the section, which deep-merges the
    latter into the shared alt dict so the ratings' own alt choices survive it
    and the other way round. The mod reads `minimapNames` straight from the
    store (names.py), which this proves the section fills.
    """
    import os
    from unicum.core.runtime.session import Session
    from unicum.core.settings import Settings, validate
    from unicum.core.settings_window.codec import from_window, to_window
    from unicum.core.settings_window.native import native_page
    from unicum.minimap.settings import NAME_CHOICES, NAMES_VAR, SECTION, WHEN_VAR
    # The ratings' own alt keys share the `altOnly` dict with the minimap's one
    # key, so the Statistics section is registered beside the minimap's to prove
    # the deep-merge keeps both. The core on its own carries no alt key at all.
    from unicum.statistics.settings import SECTION as statistics_section

    core = validate({})
    check('the core on its own knows neither minimap key',
          'minimapNames' not in core and 'minimap' not in core.get('altOnly', {}))
    check('the section starts on the player name, behind Alt',
          SECTION.defaults() == {'minimapNames': 'player', 'altOnly': {'minimap': True}})
    check('a bad label keeps the player default, a bad wait keeps True',
          SECTION.validate({'minimapNames': 'nonsense'})['minimapNames'] == 'player'
          and SECTION.validate({'minimapNames': 'both'})['minimapNames'] == 'both'
          and SECTION.validate({'altOnly': {'minimap': False}})['altOnly'] == {'minimap': False}
          and SECTION.validate({})['altOnly'] == {'minimap': True})

    store = os.path.join(workdir, 'minimap-settings', 'settings.json')
    settings = Settings(Session(generation=0), store=store)
    settings.add_section(statistics_section)
    settings.add_section(SECTION)
    check('registering the section brings its keys in at their defaults',
          settings['minimapNames'] == 'player' and settings['altOnly']['minimap'] is True)
    check('and it is deep-merged, so the ratings\' own alt keys survive beside it',
          settings['altOnly']['markers'] is False and settings['altOnly']['skirmishRoom'] is False
          and 'minimap' in settings['altOnly'])
    sections = settings.sections()

    settings.update({'minimapNames': 'both', 'altOnly': {'minimap': False}})
    window = to_window(settings.values(), sections=sections)
    check('the two choices go to the window as indexes and read back',
          window[NAMES_VAR] == NAME_CHOICES.index('both') and window[WHEN_VAR] == 0
          and from_window({NAMES_VAR: 1}, sections=sections) == {'minimapNames': 'player'}
          and from_window({WHEN_VAR: 1}, sections=sections) == {'altOnly': {'minimap': True}})
    check('and a full round trip changes nothing, the ratings\' alt keys kept',
          validate(dict(settings.values(), **from_window(window, sections=sections)), sections)
          == settings.values())

    def tabs(page):
        return [line.split(u'\t')[1] for line in page.split(u'\n') if line.startswith(u'tab\t')]

    mine = native_page(settings.values(), installed={'core', 'minimap'}, sections=sections)
    check('the native tab draws a Minimap sub-tab with the two dropdowns, with that archive',
          u'Minimap' in tabs(mine)
          and any(line.startswith(u'dropdown\t%s\t' % NAMES_VAR) for line in mine.split(u'\n'))
          and any(line.startswith(u'dropdown\t%s\t' % WHEN_VAR) for line in mine.split(u'\n')))
    without = native_page(settings.values(), installed={'core', 'statistics'}, sections=sections)
    check('and nothing of it for a player without the archive',
          u'Minimap' not in tabs(without)
          and not any(line.startswith(u'dropdown\t%s\t' % NAMES_VAR) for line in without.split(u'\n')))


def _asked_badges():
    """A Badges that really draws, into a folder nobody keeps."""
    import tempfile

    from checks.extras import _VehicleScales, _badges
    return _badges(tempfile.mkdtemp(), _VehicleScales())


def _refuse(account_id, tank_id):
    """A vehicle reader that fails the check if it is ever called.

    The career choice must cost nothing: not a drawing, and not the read
    behind it. A flag would say the row came out empty; this says why.
    """
    raise AssertionError('asked for a vehicle record on the career choice')


def check_battle_results():
    """Who the post-battle results decorate, and with what."""
    from unicum.statistics.battle_results import averages, decorations

    class Entry(object):
        def __init__(self, flags, value):
            self.flags, self.value = flags, value

    class Settings(object):
        def __init__(self, rating=True, flags=True, figures='career'):
            self._rating, self._flags, self._figures = rating, flags, figures

        def metric(self, surface):
            return 'wnx' if self._rating else None

        def wants_vehicle(self, surface):
            return self._figures != 'career'

        def vehicle_metric(self, surface):
            return 'wnx'

        def shows_flags(self, surface):
            return self._flags

        def rating(self, entry, surface):
            return entry.value if self._rating else None

        def shows_average(self, surface):
            return True

        def __getitem__(self, key):
            return {'maxFlags': 2}[key]

    class Flags(object):
        def source(self, code):
            return None if code == 'XX' else 'img://flags/%s.png' % code

    class Scales(object):
        def color(self, metric, value):
            return '#4A92B7' if metric == 'wnx' else None

    entries = {1: Entry(['PL', 'XX', 'DE', 'FR'], 1933.6), 2: Entry(['FR'], 2500), 3: Entry([], None)}
    # The fourth field is the tank that player brought, None for one the
    # results do not name: a bot, or somebody who never spawned.
    players = [(1, ['Kretek_PL'], True, 2849), (2, ['Real_Name', 'Made_Up'], False, 3873),
               (3, ['Nothing'], True, 1281), (4, ['Unknown'], False, None)]
    shown = decorations(players, entries.get, Settings(), Flags(), Scales())
    check('the results show a player\'s rating and the flags that draw, up to the limit',
          shown['Kretek_PL'] == {'score': {'value': 1934, 'color': '#4A92B7'}, 'flags': ['img://flags/PL.png']})
    check('an anonymized player is listed under the real and the made-up name',
          shown['Real_Name']['score']['value'] == 2500
          and shown['Made_Up'] == shown['Real_Name'])
    # Kept since 2026-12-21 rather than dropped. A reader counting rows and
    # finding fewer than there were tanks cannot tell which went, or whether
    # the mod is working at all: the row says why instead.
    check('a player answered with no figure says UNK rather than going missing',
          (shown.get('Nothing') or {}).get('score', {}).get('value') == 'UNK')
    check('and one whose answer has not landed says the waiting dots',
          (shown.get('Unknown') or {}).get('score', {}).get('value') == '...')
    check('without a rating shown, the flags alone stay',
          decorations(players[:1], entries.get, Settings(rating=False), Flags(), Scales())
          == {'Kretek_PL': {'score': None, 'flags': ['img://flags/PL.png']}})
    # And the words do not creep in behind them. A reader who asked for
    # flags only has no rating column for one to stand in, and every one of
    # these rows has no figure by construction once the metric is gone.
    bare = decorations(players, entries.get, Settings(rating=False), Flags(), Scales())
    check('nor does a word stand in for a rating nobody asked for',
          all((row.get('score') is None) for row in bare.values()))
    check('on the career alone, no tank is drawn and none is asked for',
          'vehicle' not in shown['Kretek_PL']
          and decorations(players[:1], entries.get, Settings(), Flags(), Scales(),
                          _asked_badges(), _refuse) == {'Kretek_PL': shown['Kretek_PL']})
    entries[5] = Entry([], 1000.0)
    check('each team\'s average is that of its players with a rating',
          averages(players + [(5, ['Other'], True, None)], entries.get, Settings(), Scales())
          == {'allies': {'value': 1467, 'color': '#4A92B7'}, 'enemies': {'value': 2500, 'color': '#4A92B7'}})
    check('no average without a rating shown',
          averages(players, entries.get, Settings(rating=False), Scales()) == {'allies': None, 'enemies': None})

    # ------------------------------------------------ the tank they brought
    from checks.extras import _Record, _VehicleScales

    records = {(1, 2849): _Record(), (2, 3873): _Record(wnx=None)}
    badges = _asked_badges()
    on_tank = decorations(players, entries.get, Settings(figures='tank'), Flags(),
                          _VehicleScales(), badges, lambda a, t: records.get((a, t)))
    check('a row carries what its player has done on the tank they brought',
          on_tank['Kretek_PL']['vehicle']['scope'] == 'mode'
          and 'rating' in on_tank['Kretek_PL']['vehicle']
          and 'battles' in on_tank['Kretek_PL']['vehicle'])
    check('with no rating for that mode, the win rate on the tank stands in',
          'rating' not in on_tank['Real_Name']['vehicle']
          and 'winrate' in on_tank['Real_Name']['vehicle'])
    check('a tank the site holds nothing about adds nothing',
          'vehicle' not in (on_tank.get('Nothing') or {})
          and 'vehicle' not in (on_tank.get('Unknown') or {}))
    check('and the row stays all the same, saying why it has no figure',
          (on_tank.get('Nothing') or {}).get('score', {}).get('value') == 'UNK'
          and (on_tank.get('Unknown') or {}).get('score', {}).get('value') == '...')
    check('and the rating beside it is still the career one, unchanged',
          on_tank['Kretek_PL']['score'] == shown['Kretek_PL']['score'])

    # A row whose player has neither a rating nor a flag to show used to be
    # dropped. With a tank figure it has something to say, so it stays.
    bare = decorations(players[:1], entries.get, Settings(rating=False, flags=False, figures='tank'),
                       Flags(), _VehicleScales(), badges, lambda a, t: records.get((a, t)))
    check('a row whose only figure is the tank is still drawn',
          'vehicle' in bare['Kretek_PL'] and bare['Kretek_PL']['score'] is None
          and not bare['Kretek_PL']['flags'])
