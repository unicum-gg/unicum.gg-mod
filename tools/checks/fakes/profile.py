# -*- coding: utf-8 -*-
"""Stand-ins for the player profile windows."""
from __future__ import absolute_import


class FakeProfileWindowMeta(object):
    """as_setInitDataS lives on the base, so the patch is an override.

    That is the shape that has to be undone by deleting the attribute rather
    than assigning to it: assigning would leave a permanent shadow over the
    inherited method.
    """

    def as_setInitDataS(self, data):
        return data


class FakeProfileWindow(FakeProfileWindowMeta):
    pass


class FakeOpenProfile(FakeProfileWindow):
    """Another player's profile window, as the client builds it."""

    def __init__(self, account_id):
        self._ProfileWindow__databaseID = account_id

    def title(self):
        return self.as_setInitDataS({'fullName': 'Player [TAG]'})['fullName']
