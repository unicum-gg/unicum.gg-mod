"""A fake BigWorld: callbacks that run when told to, and real HTTP."""


class FakeBigWorld(object):
    """Scheduler that runs when told to, instead of on a frame clock."""

    def __init__(self):
        self.pending = {}
        # Handles of the responses this class queues itself (fetchURL), which
        # are the client's delivery rather than anything the mod scheduled.
        self.deliveries = set()
        self.fetched = []
        # (url, headers) of every request, so a check can read what the mod
        # put on the wire and not only where it went.
        self.sent = []
        self._next = 1
        # Every address handed to the player's own browser, in order. One
        # entry is one tab in front of somebody who was in their garage.
        self.opened = []
        # What `player()` answers. None is the lobby before any battle, which
        # is what every check but the account capture's wants; that one needs
        # an account with a databaseID, the way the garage has one.
        self.entity = None

    def callback(self, delay, func):
        handle = self._next
        self._next += 1
        self.pending[handle] = func
        return handle

    def cancelCallback(self, handle):
        self.pending.pop(handle, None)

    def wg_openWebBrowser(self, url):
        """Open the player's own browser, outside the game."""
        self.opened.append(url)

    def player(self):
        """No player entity: the lobby, before any battle."""
        return self.entity

    def wg_cpdata(self, text):
        """Stand in for the client's DPAPI wrapper: reversible, and ASCII.

        ASCII matters and is not decoration. The real one returns base64 --
        measured, from the `<loginInfo><data>` the client writes into
        preferences.xml, which decodes to a buffer beginning
        `01 00 00 00 D0 8C 9D DF`, the CryptProtectData header. So anything
        reading it back may decode it as ASCII, which `accounts/store.py`
        does, and a fake returning raw bytes would hide that.
        """
        return text.encode('base64').replace('\n', '')

    def wg_ucpdata(self, text):
        return text.decode('base64')

    def fetchURL(self, url, callback, headers, timeout, method, postData):
        """Real HTTP, delivered the way the client delivers it: deferred.

        Keeping it out-of-band matters, because code that accidentally
        depends on the response having already arrived would pass against a
        synchronous fake and deadlock against the game.
        """
        import urllib2
        self.fetched.append(url)
        self.sent.append((url, headers))
        try:
            # The mod's own headers go out as the mod wrote them, its
            # User-Agent included, so what the suite measures is what the
            # game sends. The fallback is for a request that carries none: a
            # plain urlopen announces itself as Python-urllib, which the
            # API's bot protection has answered with a 403, and that would
            # measure the WAF rather than the mod.
            sent = dict(headers or {})
            sent.setdefault('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)')
            request = urllib2.Request(url, headers=sent)
            raw = urllib2.urlopen(request, timeout=timeout)
            response = FakeResponse(raw.getcode(), raw.read())
        except Exception as error:
            response = FakeResponse(getattr(error, 'code', 0), '')
        self.deliveries.add(self.callback(0.0, lambda: callback(response)))

    def run_pending(self):
        """Fire everything queued right now, once."""
        due, self.pending = self.pending, {}
        for handle, func in sorted(due.items()):
            self.deliveries.discard(handle)
            func()

    @property
    def scheduled(self):
        """What the mod has queued: a response still on its way is the client's."""
        return dict((handle, func) for handle, func in self.pending.items()
                    if handle not in self.deliveries)


class FakeResponse(object):
    """The shape BigWorld hands back: a code, a body, and headers()."""

    def __init__(self, code, body):
        self.responseCode = code
        self.body = body

    def headers(self):
        return {}


class FakeEvent(object):
    """Stands in for a WG Event, and remembers who is attached."""

    def __init__(self):
        self.handlers = []

    def __iadd__(self, handler):
        self.handlers.append(handler)
        return self

    def __isub__(self, handler):
        if handler in self.handlers:
            self.handlers.remove(handler)
        return self

    def __call__(self, *args, **kwargs):
        """Fire it, as the client's own `Event.__call__` does.

        Over a copy of the list, because a handler is allowed to detach
        itself or another while the event is being fired.
        """
        for handler in list(self.handlers):
            handler(*args, **kwargs)


class FakeEventBus(object):
    """Stands in for g_eventBus: listeners per (event, scope), and a way to fire one."""

    def __init__(self):
        self.listeners = {}

    def addListener(self, event, handler, scope=None):
        self.listeners.setdefault((event, scope), []).append(handler)

    def removeListener(self, event, handler, scope=None):
        handlers = self.listeners.get((event, scope), [])
        if handler in handlers:
            handlers.remove(handler)

    def handleEvent(self, event, ctx=None, scope=None):
        fired = type('FiredEvent', (object,), {'ctx': ctx or {}})()
        for handler in list(self.listeners.get((event, scope), [])):
            handler(fired)
