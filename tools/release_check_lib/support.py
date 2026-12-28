# -*- coding: utf-8 -*-
from __future__ import absolute_import
import logging
import os


class Section(object):

    def __init__(self, path):
        self._path = path

    @property
    def asBinary(self):
        with open(self._path, 'rb') as handle:
            return handle.read()

    def keys(self):
        return os.listdir(self._path)


class FakeEventBus(object):
    """The selftest never needs one: its client has no SWFs, so views.py never installs."""

    def addListener(self, *args, **kwargs):
        pass

    def removeListener(self, *args, **kwargs):
        pass


class PackageResMgr(object):
    """ResMgr answering from the archives' res/ tree, as the client merges it."""

    root = None
    # Paths answered as absent: the SWFs, as in the selftest, whose fake client
    # cannot host views.py; they are checked for in the archives on their own.
    hidden = ('gui/flash/',)

    @classmethod
    def _path(cls, path):
        return os.path.join(cls.root, *path.split('/'))

    @classmethod
    def isFile(cls, path):
        return not path.startswith(cls.hidden) and os.path.isfile(cls._path(path))

    @classmethod
    def openSection(cls, path):
        full = cls._path(path)
        return Section(full) if os.path.exists(full) else None


class Said(logging.Handler):
    """Keeps the records a check wants to read, as well as printing them.

    A refusal is a log line and nothing else -- the entry point returns
    normally, deliberately, so the client is not handed an exception every
    tick -- so listening is the only way to assert one happened.
    """

    def __init__(self):
        logging.Handler.__init__(self)
        self.records = []

    def emit(self, record):
        self.records.append(record)


def _listing(items, limit=6):
    """`': a, b, c'` to hang off a check's label, or '' when there is nothing to say."""
    items = list(items)
    if not items:
        return ''
    shown = items[:limit]
    rest = len(items) - len(shown)
    return ': ' + ', '.join(shown) + (' and %d more' % rest if rest else '')
