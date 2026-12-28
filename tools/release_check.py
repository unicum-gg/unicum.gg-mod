# -*- coding: utf-8 -*-
"""Thin entry point for the release check; the logic lives in
release_check_lib so that each file stays under 400 lines.

Invoked by CI exactly as before:

    python2.7 tools/release_check.py dist/mods/gg.unicum_1.0.0.wotmod
    python2.7 tools/release_check.py 'dist/mods/*.wotmod'

The usage text and every check now live in release_check_lib (see
release_check_lib/cli.py for the full description).

Python 2.7, same as the client.
"""
from __future__ import absolute_import
import os
import sys

# Running `python tools/release_check.py` already puts tools/ on sys.path, but
# make the package importable whatever the invocation.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from release_check_lib import main


if __name__ == '__main__':
    main()
