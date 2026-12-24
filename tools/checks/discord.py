"""Checks for the Discord rich presence mod.

The mod imports no BigWorld and no unicum.core (its own docstring says so), so
the pipe and the activity builder both run and are checked here, outside the
game. The clock check drives `Activity` with its game-state readers stubbed to
a fixed battle; the pipe check uses a real `os.pipe()` for a true fd.
"""
from checks.common import check


def _raises(error, call):
    try:
        call()
    except error:
        return True
    except Exception:
        return False
    return False


def check_discord_pipe_closes_once_and_refuses_use_after():
    """A closed pipe refuses every later read, write and close rather than
    touching its fd -- the race a worker's teardown would otherwise lose to a
    descriptor `stop()` has released and the OS has handed to the next pipe."""
    import os
    from unicum.discord.rpc import _Pipe

    read_fd, write_fd = os.pipe()
    opened = [read_fd, write_fd]
    try:
        pipe = _Pipe(write_fd)
        pipe.write(b'hi')
        check('a live pipe carries what is written to it', os.read(read_fd, 2) == b'hi')

        pipe.close()
        check('a write after close raises rather than reaching the fd',
              _raises(IOError, lambda: pipe.write(b'x')))
        check('and a read after close raises the same way',
              _raises(IOError, lambda: pipe.read(1)))
        # The fd was released once, by that close. Closing it by hand now must
        # fail: if it did not, _Pipe had left it open, and a worker closing it
        # again could close whatever the OS reused the number for.
        check('the descriptor was released exactly once',
              _raises(OSError, lambda: os.close(write_fd)))
        # A second _Pipe.close() is a no-op: no raise, and no os.close of a
        # number that is free and may already belong to another pipe.
        pipe.close()
        check('a second close does nothing at all', pipe._fd is None)
    finally:
        for fd in opened:
            try:
                os.close(fd)
            except OSError:
                pass


def check_discord_clock_stays_put_when_fields_are_hidden():
    """Hiding the tank, the map or the mode mid-battle must not restart the
    elapsed clock: the key is the battle's own context, and the switches only
    filter what is drawn on the card."""
    from unicum.discord import activity as act

    show = {'enabled': True, 'tank': True, 'map': True, 'mode': True, 'platoon': True}

    class _Settings(object):
        def __getitem__(self, key):
            if key == 'discord':
                return show
            raise KeyError(key)

    # A fixed battle: the readers answer the same context however the switches
    # are set, so only the switches move between the reads below. A fake clock
    # that is advanced between them makes a wrongly-restarted timer show up as a
    # jumped start time, not pass by landing in the same whole second.
    clock = [1000]
    patches = {
        'in_the_lobby': lambda: False,
        '_battle_map': lambda: 'Prokhorovka',
        '_arena_period': lambda: (False, None),
        '_battle_tank': lambda: 'IS-7',
        '_mode_label': lambda: 'Random Battle',
        '_battle_numbers': lambda: {},
        '_battle_state': lambda numbers, show: 'HP 1200',
    }
    saved = dict((name, getattr(act, name)) for name in patches)
    saved_time = act.time
    for name, fn in patches.items():
        setattr(act, name, fn)
    act.time = type('_Clock', (object,), {'time': staticmethod(lambda: clock[0])})()
    try:
        activity = act.Activity(_Settings())
        full = activity.current()
        check('the full battle card names the tank, the map and the mode',
              'IS-7' in full['details'] and 'Prokhorovka' in full['details']
              and 'Random Battle' in full['details'])
        check('and its clock started at the fixed time',
              full['timestamps']['start'] == 1000)

        clock[0] = 2000
        show['map'] = False
        hidden = activity.current()
        check('hiding the map drops it from the card',
              'Prokhorovka' not in hidden['details'] and 'IS-7' in hidden['details'])
        check('but the elapsed clock does not restart on a battle that has not changed',
              hidden['timestamps']['start'] == 1000)

        clock[0] = 3000
        show['tank'] = False
        show['mode'] = False
        bare = activity.current()
        check('hiding the tank and the mode leaves the clock where it was',
              bare['timestamps']['start'] == 1000)
    finally:
        for name, fn in saved.items():
            setattr(act, name, fn)
        act.time = saved_time
