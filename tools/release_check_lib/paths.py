# -*- coding: utf-8 -*-
from __future__ import absolute_import
import os
import sys

# One dirname more than the old tools/release_check.py had: this file now lives
# in tools/release_check_lib/, a directory deeper, so TOOLS must still resolve
# to tools/ and REPO to the repository root exactly as before.
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

from checks.client import install_fake_client
from checks.common import check
from checks.engine import FakeBigWorld

import mods
