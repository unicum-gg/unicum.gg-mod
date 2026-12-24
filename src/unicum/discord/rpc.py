# -*- coding: utf-8 -*-
"""The Discord end of the presence: one IPC connection, on its own thread.

Discord Rich Presence is not HTTP, so it does not go through `BigWorld.fetchURL`
like everything else the pack sends. It is a local named pipe,
``\\\\.\\pipe\\discord-ipc-N`` for N in 0..9, framed as a little-endian
``(opcode, length)`` header and a JSON body. The handshake announces the
application and waits for READY; after that, SET_ACTIVITY carries whatever the
game wants shown, and clearing it is the same command with a null activity.

WHY A THREAD, WHEN NOTHING ELSE HERE HAS ONE

Every other request in the pack is non-blocking because the client's own HTTP
layer makes it so. A pipe has no such layer: a read blocks until Discord
answers and a write blocks until Discord drains, and neither may happen on the
frame that draws the garage. So one daemon thread owns the pipe end to end --
it connects, handshakes, sends, drains replies and reconnects -- and the game
thread only ever hands it a dict and moves on. `threading` is in the client's
Python 2.7 (measured), and the thread does nothing but wait, so it costs the
frame nothing.

THE PID IS NOT COSMETIC

SET_ACTIVITY carries a pid, and Discord drops the activity, silently, if that
pid names no running process. Inside the client `os.getpid()` is the client's
own pid, which is exactly right; this file never invents one.

NOTHING HERE IMPORTS BigWorld OR unicum.core, so it runs and is tested outside
the game. The mod wires it to the game's state; this only speaks to Discord.
"""
from __future__ import absolute_import

import json
import logging
import os
import struct
import threading
import time

_logger = logging.getLogger('unicum.discord.rpc')

#: The opcodes this uses. HANDSHAKE opens the connection, FRAME carries every
#: command and every reply, CLOSE is Discord saying it is going away.
_OP_HANDSHAKE = 0
_OP_FRAME = 1
_OP_CLOSE = 2
_OP_PING = 3
_OP_PONG = 4

#: How long to wait before trying the pipe again after it was not there. Discord
#: may simply not be running; this is not an error, so the wait is unhurried and
#: the log stays quiet about it.
_RETRY_SECONDS = 15.0
#: The loop's own tick when connected and idle: long enough to cost nothing,
#: short enough that a cleared activity or a stop is acted on without a wait.
_IDLE_TICK = 1.0
#: How often the activity is re-sent even when nothing changed. It keeps the
#: activity fresh, and -- the reason it matters -- is how a pipe that died
#: while the player sat still (same tank, same screen, so nothing was written)
#: is ever noticed: the write fails, and the loop reconnects. Without it a
#: Discord restart leaves the presence dark until the next time anything moves.
_HEARTBEAT = 15.0


def _open_pipe():
    """The first Discord pipe that opens, or None.

    The client's Python carries the ctypes SOURCE but not the native `_ctypes`
    it needs (measured: `import ctypes` raises `No module named _ctypes` in the
    client), so a HANDLE from CreateFile is out, and so is `socket` for the
    same reason -- which is why the pack does its HTTP through `fetchURL` and
    this does its pipe through `os`. A named pipe opens as a plain file: a raw
    fd from `os.open`, read and written with `os.read`/`os.write`, which carry
    no stdio buffer and so are free of the C rule against reading straight
    after writing -- a rule a request-and-reply protocol would trip on at once.
    O_BINARY keeps the frame's bytes exactly as they are. The path exists only
    while Discord runs, and on any platform without one this finds nothing and
    the mod draws nothing, which is right where the client does not ship.
    """
    flags = os.O_RDWR | getattr(os, 'O_BINARY', 0)
    for n in range(10):
        try:
            fd = os.open('\\\\.\\pipe\\discord-ipc-%d' % n, flags)
        except (OSError, IOError):
            continue
        _logger.info('opened discord-ipc-%d', n)
        return _Pipe(fd)
    _logger.info('no discord pipe opened; is Discord running?')
    return None


class _Pipe(object):
    """A named pipe as a raw fd: read/write/close, raising IOError on loss.

    The fd is closed from more than one thread: the worker reads and writes it,
    and `Presence.stop()` closes it under the worker's blocked read to break
    that read. So close() takes the fd and nulls it under a lock, and every read
    and write takes the fd under that same lock and raises IOError once it is
    gone. That is what keeps the worker's teardown -- a last clear write, then
    its own close -- from writing to or closing a descriptor `stop()` has
    already released and the OS may have handed to the next pipe (a reconnect,
    or a reload's fresh connection). The one gap left is the instant between
    taking the fd and the `os.read`/`os.write` on it; a close from the far side
    then surfaces as the IOError the loop unwinds on, never a wrong-fd access.
    """

    def __init__(self, fd):
        self._fd = fd
        self._lock = threading.Lock()

    def _take(self):
        """The live fd, or IOError once it has been closed."""
        with self._lock:
            if self._fd is None:
                raise IOError('the discord pipe is closed')
            return self._fd

    def write(self, data):
        # os.write raises OSError on a broken pipe, and under Python 2.7 that
        # is NOT an IOError -- the two are distinct classes there -- so it is
        # turned into one here, which is the signal the loop reconnects on. A
        # pipe that broke while Discord restarted reaches the loop as a reason
        # to reconnect, not as the unexpected error that would stop the thread.
        sent = 0
        while sent < len(data):
            fd = self._take()
            try:
                wrote = os.write(fd, data[sent:])
            except OSError as exc:
                raise IOError('write to the discord pipe failed: %s' % exc)
            if wrote <= 0:
                raise IOError('the discord pipe accepted nothing')
            sent += wrote

    def read(self, n):
        out = b''
        while len(out) < n:
            fd = self._take()
            try:
                chunk = os.read(fd, n - len(out))
            except OSError as exc:
                raise IOError('read from the discord pipe failed: %s' % exc)
            if not chunk:
                raise IOError('the discord pipe was closed')
            out += chunk
        return out

    def close(self):
        with self._lock:
            fd, self._fd = self._fd, None
        if fd is not None:
            try:
                os.close(fd)
            except Exception:
                pass


class Presence(object):
    """A live Discord Rich Presence for one application id.

    The game calls `set(...)` with what it wants shown and `clear()` to show
    nothing; `stop()` takes the whole thing down. Everything else -- the pipe,
    the handshake, the retries -- happens on the thread this starts, so a call
    here never blocks the frame it is made on.
    """

    def __init__(self, client_id, pid):
        self._client_id = str(client_id)
        self._pid = int(pid)
        self._lock = threading.Lock()
        self._wanted = None          #: the activity dict the game last asked for
        self._sent = None            #: what the pipe currently carries, to skip resends
        self._last_send = 0.0        #: when it last went out, for the heartbeat
        self._named = False          #: logged the app name Discord resolved yet
        self._pipe = None            #: the live pipe, so stop() can break a blocked read
        self._running = True
        self._thread = threading.Thread(name='unicum-discord-presence', target=self._loop)
        self._thread.daemon = True

    def start(self):
        self._thread.start()

    def set(self, activity):
        """Ask Discord to show `activity` (a dict), as soon as the thread can."""
        with self._lock:
            self._wanted = activity

    def clear(self):
        """Ask Discord to show nothing."""
        with self._lock:
            self._wanted = None

    def stop(self):
        """Clear the activity and take the connection down. Safe to call twice.

        It closes the pipe as well as clearing the flag. A read waiting on a
        Discord gone quiet sits blocked in `os.read`, where the flag alone
        never reaches it; closing the fd under the read breaks it, surfacing as
        the IOError the loop already unwinds on. Closing from this thread while
        the worker may also close it is safe -- `_Pipe.close` nulls the fd, so
        the worker's own close and its last clear write find it gone rather than
        acting on a descriptor this already released -- so the worker reaches
        its cleanup rather than outliving the session.
        """
        self._running = False
        pipe = self._pipe
        if pipe is not None:
            pipe.close()

    # -- the thread ------------------------------------------------------

    def _loop(self):
        _logger.info('presence thread started (pid=%s)', self._pid)
        pipe = None
        try:
            while self._running:
                if pipe is None:
                    pipe = self._connect()
                    if pipe is None:
                        self._sleep(_RETRY_SECONDS)
                        continue
                try:
                    self._pump(pipe)
                except IOError:
                    # The pipe went away (Discord closed, quit, or restarted).
                    # Drop it and let the next turn of the loop reconnect.
                    _logger.info('discord pipe lost, will reconnect')
                    pipe.close()
                    pipe, self._sent, self._pipe = None, None, None
                    self._sleep(_RETRY_SECONDS)
                self._sleep(_IDLE_TICK)
        except Exception:
            # Guarded because this also runs as the interpreter shuts down (the
            # game closing), when `_logger` may already be None; logging the
            # error must not itself raise and bury a thread that is ending.
            try:
                _logger.exception('presence thread stopped on an unexpected error')
            except Exception:
                pass
        finally:
            # Teardown must never raise. On a hot reload the old generation's
            # thread ends here while its module is being torn down, so the
            # globals this path touches (time, json, struct) may already be
            # None; and the new generation reconnects and re-sends at once, so
            # clearing is only a courtesy. A raise would log a bogus traceback
            # for a thread that is ending anyway -- swallow it.
            try:
                if pipe is not None:
                    self._send_activity(pipe, None)   # best effort: clear on the way out
            except Exception:
                pass
            try:
                if pipe is not None:
                    pipe.close()
            except Exception:
                pass
            self._pipe = None

    def _connect(self):
        pipe = _open_pipe()
        if pipe is None:
            return None
        # Exposed before the handshake read, so a stop() during it -- Discord
        # accepted the pipe but has not sent READY -- can close the fd and break
        # the read rather than leave this thread blocked on it.
        self._pipe = pipe
        if not self._running:
            # stop() sets _running before it reads _pipe, so either it already
            # saw the pipe and will close it, or it has not and this sees the
            # cleared flag. Without this a stop() landing in the gap before the
            # publish leaves the handshake read below to block a thread the
            # session is waiting to end, until Discord happens to answer.
            self._pipe = None
            pipe.close()
            return None
        try:
            self._frame(pipe, _OP_HANDSHAKE, {'v': 1, 'client_id': self._client_id})
            self._read_frame(pipe)   # READY (or an error we will see as a bad frame)
            _logger.info('discord presence connected (client_id=%s)', self._client_id)
            self._sent = None
            self._last_send = 0.0
            self._named = False
            return pipe
        except IOError:
            self._pipe = None
            pipe.close()
            return None

    def _pump(self, pipe):
        """Send the wanted activity when it changes, and again on the heartbeat
        so a pipe that died while nothing changed is written to and noticed."""
        with self._lock:
            wanted = self._wanted
        now = time.time()
        changed = wanted != self._sent
        if changed or (now - self._last_send) >= _HEARTBEAT:
            if changed:
                # Only on a real content change, not the heartbeat's resend:
                # one line that says exactly what the player's card now shows,
                # so the garage and the live battle can both be checked from
                # the log without watching Discord.
                shown = wanted or {}
                _logger.info('presence showing: %s / %s',
                             shown.get('details'), shown.get('state'))
            self._send_activity(pipe, wanted)
            self._sent = wanted
            self._last_send = now

    def _send_activity(self, pipe, activity):
        payload = {'cmd': 'SET_ACTIVITY',
                   'args': {'pid': self._pid, 'activity': activity},
                   'nonce': '%d' % int(time.time() * 1000)}
        self._frame(pipe, _OP_FRAME, payload)
        try:
            ack = self._read_frame(pipe)   # read so the pipe buffer stays empty
            if ack:
                data = ack.get('data') or {}
                if ack.get('evt') == 'ERROR' or 'code' in data:
                    # Discord refused the activity. The usual cause is
                    # RATE_LIMITED (code 5011), when activities are pushed too
                    # fast: logged so a card that looks "stuck" can be told
                    # apart from one Discord simply does not redraw live for the
                    # owner's own eyes (it does, for anyone else looking).
                    _logger.warning('discord refused the activity: %s', data)
                elif not self._named:
                    name = data.get('name')
                    if name:
                        _logger.info('discord shows this app as %r', name)
                        self._named = True
        except IOError:
            raise
        except Exception:
            pass

    def _frame(self, pipe, opcode, payload):
        body = json.dumps(payload).encode('utf-8')
        pipe.write(struct.pack('<II', opcode, len(body)) + body)

    def _read_frame(self, pipe):
        # Reads until a command FRAME, answering Discord's keepalive along the
        # way: a PING must be echoed back as a PONG or Discord drops the
        # connection, and either control frame, handed to a caller waiting for
        # READY or for an ack, would be mistaken for it and desync every later
        # frame by one.
        while True:
            header = pipe.read(8)
            opcode, length = struct.unpack('<II', header)
            body = pipe.read(length) if length else b''
            if opcode == _OP_CLOSE:
                raise IOError('discord asked to close')
            if opcode == _OP_PING:
                pipe.write(struct.pack('<II', _OP_PONG, len(body)) + body)
                continue
            if opcode == _OP_PONG:
                continue
            try:
                return json.loads(body.decode('utf-8'))
            except Exception:
                return None

    def _sleep(self, seconds):
        """Sleep, but wake early and often enough to notice stop()."""
        end = time.time() + seconds
        while self._running and time.time() < end:
            time.sleep(max(0.0, min(0.25, end - time.time())))
