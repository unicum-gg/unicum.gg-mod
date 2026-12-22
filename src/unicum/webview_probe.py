# -*- coding: utf-8 -*-
"""One question: does the client's browser paint and take input in our window?

Throwaway, like every `_PROBES` entry (unicum/__init__.py). It opens a web
view on a page the client's whitelist ALLOWS -- worldoftanks.eu -- a few
seconds after the core starts, because the proof this milestone needs is that
the viewport paints a real, interactive Chromium inside our own Gameface
window and routes the mouse into it. A whitelisted page is used on purpose:
unicum.gg answers 418 to the client's browser, and the whitelist is a
separate question from whether the view works at all.

The player closes it by clicking away from the viewport (WebView.js). The
probe keeps a reference so the session can take it down if the mod stops
first.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.webview_probe')

#: A page the client's own whitelist admits, so the only thing under test is
#: the view, not the whitelist. A subdomain on purpose: the list is
#: `*.wargaming.net` and the wildcard wants one, so bare `worldoftanks.eu`
#: is refused 418 where `eu.wargaming.net` is let through (measured
#: 2026-12-22).
_URL = 'https://eu.wargaming.net/'

#: Long enough for the garage to be up, so the main window the view needs is
#: there when it opens.
_DELAY = 10.0

_HELD = []


def install(session):
    session.callback(_DELAY, lambda: _open(session))


def _open(session):
    try:
        from unicum.core import webview
        view = webview.open(session, _URL)
        if view is not None:
            _HELD.append(view)
            _logger.info('web view probe opened on %s', _URL)
    except Exception:
        _logger.exception('the web view probe failed')
