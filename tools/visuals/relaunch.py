# -*- coding: utf-8 -*-
"""Hand a page back to the client's Python 2.7, and only ever from Python 3.

AGENTS.md: Python 2.7 in `src/` and `tools/checks/`, Python 3 in the other
tools. These two are the other tools and they are Python 2.7 anyway, because
they draw their badges by calling the mod's own drawing code -- which is the
whole of their value, and which imports `src/unicum`, where `long` exists and
`time.clock` is expected. A page drawn by a second, Python 3 imitation of
that code would agree with the mod right up until the day it mattered.

So the rule is kept where it can be seen: `python tools/visuals/board.py`
works, like every other command in the table. It finds the interpreter the
release build already has to find and runs the page under it.

Imported from Python 3 only -- `pathlib` and the annotations in
install_dev.py do not parse under 2.7 -- which is why the import sits inside
the branch that needs it rather than at the top of the file.
"""
import os
import subprocess
import sys


def under_python27(script):
    """Re-run `script` under Python 2.7 with this call's arguments, then exit.

    Never returns: it raises SystemExit carrying the child's exit code, so a
    page that fails to draw fails the command that asked for it.
    """
    script = os.path.abspath(script)
    tools = os.path.dirname(os.path.dirname(script))
    if tools not in sys.path:
        sys.path.insert(0, tools)
    from install_dev import PYTHON27_CANDIDATES

    found = next((path for path in PYTHON27_CANDIDATES if path.is_file()), None)
    if found is None:
        raise SystemExit(
            'no Python 2.7 found, and %s draws its badges with the mod\'s own\n'
            'code, which is the client\'s Python. Looked in:\n  %s'
            % (os.path.basename(script),
               '\n  '.join(str(path) for path in PYTHON27_CANDIDATES)))
    raise SystemExit(subprocess.call([str(found), script] + sys.argv[1:]))
