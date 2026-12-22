# -*- coding: utf-8 -*-
"""Take credentials out of anything on its way to the log.

The lowest-level piece of the promise Wargaming's review asked for: no
credential of a player's in game.log, which players post in support threads.
Pure -- no logger, no file, no client -- so both the thing that files it
(`game_link/redact.py`, which filters the client's browser logger and ours)
and the one place of ours that logs a URL (`runtime/session.fetch`) can
lean on the same scrubbing without reaching across the mod for it.

Two params are redacted everywhere, because they are never anything but a
secret: `token` and `access_token` (Wargaming's sign-in token, and the tail
of it). A third, `hash`, only in a URL: our sign-in request carries the
sha256 of the link secret as `hash=`, which is one-way and not the secret,
but it is credential-derived and has no business in a file either. `hash` is
left alone in free log text, where it is as often a file digest as anything
of ours.
"""
from __future__ import absolute_import

import re

#: A secret parameter's value, up to the next separator. Covers `access_token`
#: as well, since `token=` is its tail.
_SECRET = re.compile(r'((?:access_)?token=)[^&\s"\']+', re.IGNORECASE)

#: The same, plus the `hash` of the link secret, for a URL we log.
_URL_SECRET = re.compile(r'((?:access_token|token|hash)=)[^&\s"\']+', re.IGNORECASE)

_REDACTED = r'\1<redacted>'


def scrub_text(message):
    """A log message with any sign-in token in it redacted, else unchanged.

    The cheap substring guard first: the redaction runs on the few lines that
    carry a token, not on every line the client ever logs.
    """
    if not isinstance(message, basestring) or 'token=' not in message.lower():
        return message
    return _SECRET.sub(_REDACTED, message)


def scrub_url(url):
    """A URL with every credential parameter redacted, for a log line.

    `token`, `access_token` and the secret's `hash`. Not for the request
    itself -- only for what is written about it.
    """
    if not isinstance(url, basestring):
        return url
    return _URL_SECRET.sub(_REDACTED, url)
