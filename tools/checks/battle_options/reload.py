# -*- coding: utf-8 -*-
"""The reload announcer: the settings it reads, owned by the mod, and the
deciding that pairs a shot with the reload it starts."""
from __future__ import absolute_import

from checks.common import check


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
