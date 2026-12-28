# -*- coding: utf-8 -*-
from __future__ import absolute_import, annotations

# Sending side of the backfill: the sliding-hour quotas, the run's on-disk
# memory, the one POST, and the declare/upload calls the server answers.
# Moved verbatim from tools/backfill_replays.py.

import base64
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

#: The quotas, read off the routes that enforce them rather than guessed.
REPLAYS_PER_HOUR = 30
BATTLES_PER_HOUR = 300
HOUR = 3600.0

#: The least time between two writes of the run's record.
_SAVE_EVERY = 5.0

#: What this calls itself on the wire.
#:
#: Required, not a courtesy. The site sits behind Cloudflare, which bans
#: `Python-urllib/3.x` on sight: every request comes back 403 with `error code:
#: 1010`, the browser-signature ban, before it reaches the app at all. Saying
#: plainly what this is gets through, and the alternative -- borrowing a real
#: browser's string -- would be lying to a WAF about who is calling.
USER_AGENT = "unicum.gg-mod backfill (+https://github.com/unicum-gg/unicum.gg-mod)"

#: What `upload` answers when the request never reached the API.
_UNREACHED = "\x00unreached"


def _plain(seconds: float) -> str:
    """A duration read without converting it."""
    seconds = int(max(0, seconds))
    if seconds < 90:
        return "%ds" % seconds
    if seconds < 5400:
        return "%dmin" % round(seconds / 60.0)
    return "%.1fh" % (seconds / 3600.0)


class Quota:
    """A sliding hour, so a run starts at full speed and then settles.

    Not one sleep of `3600 / limit` between calls: the first thirty cost
    nothing, and pacing them would hold back a window the server is willing
    to spend at once. The stamps persist, so stopping and starting cannot
    spend the same window twice.
    """

    def __init__(self, limit: int, stamps: list, label: str):
        self._limit = limit
        self._label = label
        self._stamps = [float(s) for s in stamps]

    def _current(self, now: float) -> list:
        self._stamps = [s for s in self._stamps if now - s < HOUR]
        return self._stamps

    def room(self, announce=print) -> None:
        """Returns once there is room, sleeping while the hour is full."""
        while True:
            now = time.time()
            if len(self._current(now)) < self._limit:
                return
            rest = HOUR - (now - min(self._stamps)) + 1.0
            announce("  %s quota spent (%d/h); waiting %s"
                     % (self._label, self._limit, _plain(rest)))
            time.sleep(max(1.0, rest))

    def spend(self) -> None:
        self._stamps.append(time.time())

    def hold(self, seconds: float, announce=print) -> None:
        """Stay quiet for as long as the server asked, after a 429."""
        announce("  the server is rate limiting %s; waiting %s"
                 % (self._label, _plain(seconds)))
        time.sleep(max(1.0, seconds))

    def stamps(self) -> list:
        return self._current(time.time())

    def left(self) -> int:
        return max(0, self._limit - len(self._current(time.time())))


class State:
    """What became of each file, and the quotas' own clock.

    On disk because the run is long and interruptible, and because sending a
    replay twice spends an upload that the next file wanted. Keyed by file
    name, which is unique within the folder.
    """

    def __init__(self, path: Path):
        self._path = path
        self._saved = 0.0
        self.files: dict = {}
        self.replay_stamps: list = []
        self.battle_stamps: list = []
        try:
            with open(path) as handle:
                saved = json.load(handle)
            self.files = saved.get("files") or {}
            self.replay_stamps = saved.get("replayStamps") or []
            self.battle_stamps = saved.get("battleStamps") or []
        except (OSError, ValueError):
            pass

    def outcome(self, name: str) -> str:
        return (self.files.get(name) or {}).get("state", "")

    def put(self, name: str, state: str, **extra) -> None:
        row = {"state": state, "at": int(time.time())}
        row.update({key: value for key, value in extra.items() if value})
        self.files[name] = row

    def save(self, replays: Quota, battles: Quota, force: bool = False) -> None:
        """Write the record down, at most every `_SAVE_EVERY` seconds.

        Rate limited because a pass over twelve thousand files would otherwise
        rewrite the whole thing a few thousand times, and what is at stake is
        small: the most a crash between two saves can cost is a handful of
        files looked at twice. `force` is for the end of a run and for the
        moments the caller knows are worth a write of their own.
        """
        now = time.time()
        if not force and now - self._saved < _SAVE_EVERY:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        blob = json.dumps({
            "files": self.files,
            "replayStamps": replays.stamps(),
            "battleStamps": battles.stamps(),
        })
        # Written whole and moved over the old one: a run killed mid-write
        # would otherwise lose the record of all it had already sent.
        temporary = self._path.with_suffix(".tmp")
        with open(temporary, "w") as handle:
            handle.write(blob)
        # Windows hands out a brief handle on a file the moment it appears, to
        # whatever indexes or scans it, and a rename over an existing file
        # fails outright while that handle is open. Measured here: a run
        # saving a few thousand times hit it. Retried rather than fatal,
        # because the alternative is losing a whole pass to a virus scanner.
        for attempt in range(6):
            try:
                os.replace(temporary, self._path)
                self._saved = now
                return
            except PermissionError:
                if attempt == 5:
                    raise
                time.sleep(0.2 * (attempt + 1))


def post(url: str, secret: str, body: str, timeout: float = 180.0) -> tuple:
    """(status, text, retry after) for one request; status 0 when none came back."""
    request = urllib.request.Request(
        url, data=body.encode("utf-8"), method="POST",
        headers={"Authorization": "Bearer %s" % secret,
                 "Content-Type": "application/json",
                 "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            return answer.status, answer.read().decode("utf-8", "replace"), 0.0
    except urllib.error.HTTPError as err:
        rest = err.headers.get("Retry-After") if err.headers else None
        try:
            rest = float(rest)
        except (TypeError, ValueError):
            rest = 0.0
        return err.code, err.read().decode("utf-8", "replace"), rest
    except (urllib.error.URLError, OSError, TimeoutError, ValueError) as err:
        return 0, str(err), 0.0


def _reached_app(status: int, text: str) -> bool:
    """Whether the API itself answered, rather than something in front of it.

    A quota is only spent by a request the API saw. Cloudflare's own refusals
    never get that far: a browser-signature ban comes back 403 with the body
    `error code: 1010`, and a request that times out comes back with nothing
    at all. Counting either against the hour meant a run sat out a window the
    server had not touched -- 296 blocked requests once cost an hour of
    waiting for quota that was never spent.

    Told apart by the body being JSON, which everything this API answers is,
    and the edge's errors are not. A 429 is handled before this is asked,
    since that one proves the API counted the request.
    """
    if status == 200:
        return True
    try:
        return isinstance(json.loads(text), dict)
    except (TypeError, ValueError):
        return False


def declare(store, bodies: dict, secret: str, api: str, quota: Quota) -> dict:
    """{arena id: 'stored'|'known'|reason} for one batch of battles.

    Read with the mod's own `read_answer`, which answers None for a body that
    names none of its three lists. That matters as much here as in the game:
    a login page or a CDN error served with a 200 must not read as "nothing
    was stored, carry on", or a run would march through the whole folder
    marking everything refused.
    """
    quota.room()
    status, text, rest = post("%s/api/game/battles" % api, secret,
                              json.dumps({"battles": list(bodies.values())}))
    if status == 429:
        quota.hold(rest or 900.0)
        return {}
    if not _reached_app(status, text):
        print("  the request did not reach the API (%s: %s); nothing spent"
              % (status, text.strip()[:90] or "no answer"))
        return {}
    quota.spend()
    if status != 200:
        print("  the server answered %s to a declaration: %s"
              % (status, text.strip()[:160] or "no body"))
        return {}
    answer = store.read_answer(text)
    if answer is None:
        print("  a declaration answer could not be read; batch kept")
        return {}
    stored, known, refused = answer
    out = {arena: "stored" for arena in stored}
    out.update({arena: "known" for arena in known})
    out.update({arena: reason for arena, reason in refused})
    return out


def upload(answers, path: Path, arena: str, started: int, secret: str,
           api: str, quota: Quota) -> str:
    """The outcome of sending one file, as the server named it.

    base64 inside JSON because that is what the route accepts, and the hash
    rides along so a body cut short in transit is caught rather than archived.
    """
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except OSError as err:
        return "unreadable: %s" % err
    body = json.dumps({"replay": base64.b64encode(raw).decode("ascii"),
                       "sha256": hashlib.sha256(raw).hexdigest()})
    quota.room()
    url = "%s/api/game/battles/%s/replay?startedAt=%d" % (api.rstrip("/"), arena, started)
    status, text, rest = post(url, secret, body)
    if status == 429:
        quota.hold(rest or 900.0)
        return ""
    if not _reached_app(status, text):
        # Apart from "" on purpose: "" means the hour was full and this file
        # is owed another go, while this means nothing is getting through and
        # the caller should stop rather than try it on all 1,473 of them.
        print("  the upload did not reach the API (%s: %s); nothing spent"
              % (status, text.strip()[:90] or "no answer"))
        return _UNREACHED
    quota.spend()
    if status != 200:
        # A refusal the mod can act on comes back 200 with `refused`; a 4xx
        # carries `error` and is about the request, not about the battle.
        try:
            named = (json.loads(text) or {}).get("error")
        except (TypeError, ValueError):
            named = None
        return "%s (http %s)" % (named, status) if named else "http %s" % status
    answer = answers.read_answer(text)
    if answer is None:
        return "unreadable answer"
    return "stored" if answer[0] == "stored" else answer[1]
