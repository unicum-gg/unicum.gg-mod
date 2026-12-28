# -*- coding: utf-8 -*-
"""Shared by the account-selector checks: the sample tokens, the log catcher,
the player stand-in, the service handles, and the settings stand-in.

Nothing here is imported from outside the package; these are the constants and
fakes that more than one of the selector checks lean on.
"""
from __future__ import absolute_import

import logging

from checks.client import service

#: A token shaped like the real thing: the LoginApp returns
#: `<dbid>:<number>:<number>`, observed in game.log. Only its shape matters,
#: and that it is a long distinctive string the log can be searched for.
TOKEN = '554095149:5285782835120793702:33197676258142274051188995070758496781'
OTHER = '518080300:1111111111111111111:22222222222222222222222222222222222222'


class _Catcher(logging.Handler):
    """Everything the mod logs, as text, so a secret can be searched for."""

    def __init__(self):
        logging.Handler.__init__(self)
        self.lines = []

    def emit(self, record):
        # getMessage() is the formatted line, arguments and all, which is the
        # only form worth searching: a token passed as an argument would not
        # appear in record.msg.
        try:
            self.lines.append(record.getMessage())
        except Exception:
            self.lines.append(str(record.msg))


class _Player(object):
    def __init__(self, dbid):
        self.databaseID = dbid


def _login_manager():
    return service('skeletons.gui.login_manager', 'ILoginManager')


def _connection():
    return service('skeletons.connection_mgr', 'IConnectionManager')


def _settings(remember):
    """A settings stand-in: the one key this mod reads, and `update`."""

    class _Settings(object):
        def __init__(self):
            self.values = {'accounts': {'remember': remember}, 'enabled': True}
            self.listeners = []

        def __getitem__(self, key):
            return self.values[key]

        def update(self, changes):
            for key, value in changes.items():
                self.values[key].update(value)
            for listener in self.listeners:
                listener()

        def on_change(self, listener):
            self.listeners.append(listener)

    return _Settings()
