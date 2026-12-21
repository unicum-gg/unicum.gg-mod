# -*- coding: utf-8 -*-
"""Make the mod importable outside the client. Imported first, by every half
of the board.

`unicum/__init__.py` pulls in the whole package and half of it imports the
client at module level, so nothing of the mod can be imported until the
stand-ins are registered. They are the ones tools/checks runs against, not a
second arrangement of them: a page drawn by differently-loaded code would be a
page about a mod nobody ships.

A module of its own, and imported for its side effect, because both halves
need it to have happened and neither may import the other to get it.
"""
from __future__ import absolute_import

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
ROOT = os.path.dirname(TOOLS)

for _path in (os.path.join(ROOT, 'src'), TOOLS):
    if _path not in sys.path:
        sys.path.insert(0, _path)

if 'BigWorld' not in sys.modules:
    from checks.client import install_fake_client
    from checks.engine import FakeBigWorld

    install_fake_client(FakeBigWorld())

    # The battle view is present, as far as these pages are concerned. The
    # mod asks `html_team_names` whether its own view will draw the badges
    # and writes plain digits into the client's fields when it will not, so
    # a page drawn without this would be a picture of a client where our
    # SWF never loaded -- which is a real state, and not the one anybody
    # opens these pages to look at.
    from unicum.core import views

    views.html_team_names = lambda: True
