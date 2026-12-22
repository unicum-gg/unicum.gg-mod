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

#: A token as `key=value`, the value quoted or bare. The optional quote is
#: captured so the value can be redacted and the quotes put back: `token=x`,
#: `token="x"` and `token='x'` all become `<redacted>` between whatever
#: framed them. Covers `access_token` too, since `token` is its tail.
_KV = re.compile(r'((?:access_)?token=)(["\']?)[^&\s"\']*\2', re.IGNORECASE)

#: A token serialised as `"token": "value"` (JSON, or any quoted key/value),
#: which the `key=value` form above never sees: a secret that rode in a
#: request body rather than a query would land this way.
_JSON = re.compile(r'(["\'](?:access_)?token["\']\s*:\s*["\'])[^"\']*(["\'])',
                   re.IGNORECASE)

#: The `hash` of the link secret as a URL parameter. Only in `scrub_url`: in
#: free text `hash=` is as often a file digest as anything of ours.
_HASH = re.compile(r'(hash=)(["\']?)[^&\s"\']*\2', re.IGNORECASE)


def scrub_text(message):
    """A log message with any sign-in token in it redacted, else unchanged.

    The cheap substring guard first, so the patterns run on the few lines
    that name a token, not on every line the client ever logs. Both the
    `token=value` form (a logged URL) and the `"token": "value"` form (a
    logged body) are covered, quoted or bare.
    """
    if not isinstance(message, basestring) or 'token' not in message.lower():
        return message
    message = _KV.sub(r'\1\2<redacted>\2', message)
    message = _JSON.sub(r'\1<redacted>\2', message)
    return message


def scrub_url(url):
    """A URL with every credential parameter redacted, for a log line.

    `token`, `access_token` and the secret's `hash`. Not for the request
    itself -- only for what is written about it.
    """
    if not isinstance(url, basestring):
        return url
    url = _KV.sub(r'\1\2<redacted>\2', url)
    url = _HASH.sub(r'\1\2<redacted>\2', url)
    return url
