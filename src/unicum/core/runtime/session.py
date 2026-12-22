"""Ownership registry for one load of the mod.

Hot reload is only safe if a load can be undone completely. A hook left in
place, a callback still pending or an event still subscribed survives the
reload and then runs the previous load's code against the new load's state,
which fails in ways that look like the reload itself is broken.

So nothing takes ownership of anything directly: it goes through a Session,
and close() gives all of it back.
"""
import logging
import types

import BigWorld

from unicum.core.runtime import agent, logsafe, perf

_logger = logging.getLogger('unicum.core.runtime')

# Distinguishes "the attribute was inherited" from "it was None".
_ABSENT = object()


class Session(object):
    """Everything a single start() owns, and how to release it."""

    def __init__(self, generation):
        self.generation = generation
        self.alive = True
        self._patches = []
        self._callbacks = set()
        self._subscriptions = []
        self._closers = []

    def on_close(self, func):
        """Register arbitrary teardown, for resources this class cannot model.

        Textures registered with the engine are the motivating case: they
        live outside Python, so nothing collects them when the session goes
        and they would accumulate across reloads.
        """
        self._closers.append(func)
        return func

    def patch(self, holder, name, build):
        """Replace holder.name with build(original), remembering both.

        build() receives the callable being replaced so a hook can delegate
        to it. Keeping the original here rather than in the caller is what
        makes the patch reversible without the caller's cooperation.

        Note that patching a module attribute only reaches callers that look
        the name up at call time. A module doing `from x import f` holds its
        own binding and needs its own patch.
        """
        original = getattr(holder, name)
        replacement = build(original)
        # Every hook this mod puts into the client passes through here, so
        # this one line is what makes the whole of it measurable. The name is
        # the client's own: a report saying `VehicleInfoComponent.addVehicleInfo`
        # points at the method, not at our wrapper around it.
        #
        # Which is also how to misread the table. A hook that delegates calls
        # `original` from INSIDE the timed call, so its row is the client's
        # work plus ours, not ours. Measured on a battle's first ten seconds:
        # `MarkersManager.createExternalComponent` at 123 ms and
        # `createMarker` at 64 ms over 35 calls are the client building its
        # own markers -- out of our symbol and our SWF, so the cost is ours
        # to answer for, but there is no Python of ours in those numbers to
        # make faster. Rows named after one of our own classes have no such
        # ambiguity; rows named after the client's do.
        # Only a plain callable. A `build` that hands back a staticmethod,
        # a classmethod or any other descriptor needs to stay one: wrapping
        # it in a function would change how the client binds it, which is a
        # much worse bug than an unmeasured hook.
        if isinstance(replacement, types.FunctionType):
            replacement = perf.track('%s.%s' % (getattr(holder, '__name__', None)
                                                or holder.__class__.__name__, name),
                                     replacement)

        # What gets restored is the attribute as it was *stored*, not what
        # getattr handed back. Two cases differ:
        #
        #   classmethod/staticmethod -- getattr returns something already
        #     bound, and putting that back would change how later calls are
        #     made.
        #   inherited -- the name lives on a base class. setattr would leave
        #     an override behind that was never there, permanently shadowing
        #     the real one, so the undo is a delete.
        # Reading the owner's own __dict__ covers modules, classes and
        # instances alike, and _ABSENT then means precisely "inherited".
        own = getattr(holder, '__dict__', None)
        stored = own.get(name, _ABSENT) if own is not None else original

        setattr(holder, name, replacement)
        self._patches.append((holder, name, stored, replacement))
        return replacement

    def callback(self, delay, func):
        """BigWorld.callback that cannot outlive the session.

        A pending callback keeps the code that scheduled it alive, so without
        the `alive` gate a reload during the delay would run the previous
        load's handler after its state was already torn down.
        """
        box = {}
        timed = perf.track(_where(func), func)

        def guarded():
            self._callbacks.discard(box.get('id'))
            # `perf` is a module global, and a reload purges this module out
            # from under a callback the engine has already queued: Python 2
            # sets a dead module's globals to None, so everything below would
            # fail, the logging of the failure included. A callback whose
            # module is gone has nothing left to run.
            if not self.alive or perf is None:
                return
            # Logged here with what failed, rather than left to the engine's
            # callback runner, which reports a bare traceback.
            try:
                timed()
            except Exception:
                if _logger is not None:
                    _logger.exception('scheduled %s failed', getattr(func, '__name__', func))

        box['id'] = BigWorld.callback(delay, guarded)
        self._callbacks.add(box['id'])
        return box['id']

    def repeat(self, interval, func):
        """Run func every `interval` seconds until the session closes.

        Rescheduled after each run rather than on a fixed clock, so a slow
        callback cannot stack up behind itself.
        """

        def tick():
            try:
                func()
            finally:
                if self.alive:
                    self.callback(interval, tick)

        # Borrow the identity of what is being repeated. Without this every
        # periodic job in the mod reports as `runtime.session.tick`, and a
        # table that adds a dozen unrelated timers into one line says only
        # that something repeats, which is the thing nobody needed telling.
        tick.__name__ = getattr(func, '__name__', 'tick')
        owner = getattr(func, '__self__', None) or getattr(func, 'im_self', None)
        tick.__module__ = getattr(owner.__class__ if owner is not None else func,
                                  '__module__', None) or __name__
        if owner is not None:
            tick.__name__ = '%s.%s' % (owner.__class__.__name__, tick.__name__)
        self.callback(interval, tick)

    def fetch(self, url, callback, headers=None, timeout=10.0, method='GET', post_data=''):
        """BigWorld.fetchURL whose response cannot reach a dead session.

        There is no way to cancel a request in flight, so the gate is the
        only protection: a reload while a roster lookup is on the wire would
        otherwise deliver the answer to the load that asked for it, long
        after its hooks came off.

        The callback runs on the game thread and receives the client's
        response object (`.responseCode`, `.body`, `.headers()`).

        It is also where every request gets its name (`runtime/agent.py`).
        Here rather than in each caller because this is the one place the
        whole mod's traffic passes through, and the request that would forget
        it is the one the API cannot tell from a scraper.
        """

        # setdefault on a copy: a caller with a reason to name itself
        # differently keeps its name, and no caller's own dict is written to
        # behind its back.
        headers = dict(headers) if headers else {}
        headers.setdefault('User-Agent', agent.user_agent())

        timed = perf.track(_where(callback), callback)

        def guarded(response):
            if not self.alive:
                return
            try:
                timed(response)
            except Exception:
                # Scrubbed: our sign-in request carries the link secret's
                # hash in the URL, and a failed callback must not write it.
                _logger.exception('fetch callback failed for %s', logsafe.scrub_url(url))

        BigWorld.fetchURL(url, guarded, headers, timeout, method, post_data if method != 'GET' else None)

    def subscribe(self, event, handler):
        """Attach to a WG Event, remembering the exact handler object.

        Detaching needs the same object that was attached, so the handler is
        stored rather than rebuilt at teardown: a fresh bound method or
        lambda would compare unequal and silently fail to detach.
        """
        # The wrapper is what goes on the event AND what is remembered, so
        # the teardown still detaches the same object it attached.
        attached = perf.track(_where(handler), handler)
        event += attached
        self._subscriptions.append((event, attached))
        return handler

    def close(self):
        """Release everything, in the reverse order it was taken.

        Marking the session dead comes first so that anything already in
        flight turns into a no-op while the rest is being unwound.
        """
        if not self.alive:
            return
        self.alive = False
        self._cancel_callbacks()
        self._unsubscribe()
        self._run_closers()
        self._restore_patches()

    def _run_closers(self):
        for func in reversed(self._closers):
            try:
                func()
            except Exception:
                _logger.exception('teardown hook failed: %r', func)
        del self._closers[:]

    def _cancel_callbacks(self):
        for handle in self._callbacks:
            try:
                BigWorld.cancelCallback(handle)
            except Exception:
                _logger.exception('failed to cancel callback %r', handle)
        self._callbacks.clear()

    def _unsubscribe(self):
        for event, handler in reversed(self._subscriptions):
            try:
                event -= handler
            except Exception:
                _logger.exception('failed to unsubscribe %r', handler)
        del self._subscriptions[:]

    def _restore_patches(self):
        for holder, name, original, replacement in reversed(self._patches):
            # Compared against the stored attribute, not getattr's result.
            # getattr builds a fresh bound object every call for a
            # classmethod, so an identity test against it never matches --
            # which read as "someone patched over us" and quietly skipped the
            # restore, leaving the hook in place across every reload.
            own = getattr(holder, '__dict__', None)
            current = own.get(name, _ABSENT) if own is not None else getattr(
                holder, name, _ABSENT)
            if current is not replacement:
                # Something replaced our hook and is still live. Restoring
                # the original would delete it without its owner knowing, so
                # the chain is left alone.
                #
                # This is not a cosmetic warning. Every skipped restore
                # leaves a layer behind, and layers accumulate one per
                # reload until calling through them fails -- the modules
                # they close over are long purged, so their globals read as
                # None. Once it appears, only a client restart clears it.
                _logger.error(
                    'LEAK: %s.%s was not restored, something replaced it. '
                    'Hooks will stack until the client is restarted.',
                    getattr(holder, '__name__', holder), name)
                continue
            if original is _ABSENT:
                delattr(holder, name)
            else:
                setattr(holder, name, original)
        del self._patches[:]


def _where(func):
    """`module.Class.method` for a bound method, `module.function` otherwise.

    The report is only useful if a line names somewhere a person can go and
    look. A bare `tick` or `answered` appearing eight times from eight
    different files would be a table nobody can act on.
    """
    name = getattr(func, '__name__', None) or repr(func)
    owner = getattr(func, '__self__', None) or getattr(func, 'im_self', None)
    if owner is not None:
        return '%s.%s.%s' % (getattr(owner.__class__, '__module__', '?')
                             .replace('unicum.', ''),
                             owner.__class__.__name__, name)
    module = getattr(func, '__module__', None) or '?'
    return '%s.%s' % (module.replace('unicum.', ''), name)
