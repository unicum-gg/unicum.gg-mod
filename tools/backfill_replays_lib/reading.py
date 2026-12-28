# -*- coding: utf-8 -*-
from __future__ import absolute_import, annotations

# Reading side of the backfill: loading the mod's own code without the game,
# parsing a replay's header blocks, the account links, the name test, and the
# self-check. Moved verbatim from tools/backfill_replays.py.

import importlib.util
import json
import sys
import types
from pathlib import Path

# One `.parent` deeper than the entry point used to be: this file now lives in
# tools/backfill_replays_lib/, so three parents (file -> lib -> tools -> repo)
# land on the repository root, exactly where the old two parents landed from
# tools/backfill_replays.py.
ROOT = Path(__file__).resolve().parent.parent.parent
SRC = ROOT / "src" / "unicum"


def mod_module(name: str):
    """`unicum.<dotted name>` on its own, without the package pulling in the game.

    `src/unicum/__init__.py` imports the whole mod, which imports `gui` and
    `BigWorld`, so the ordinary import fails outside the client. Loading the
    files by path gives the real `payload` and the real answer readers, which
    is the point: the body this sends is built by the code that builds it in
    the game, so the two cannot drift apart.

    Every package along the way is created first, and given a `__path__`, so
    that a module's own `from unicum.core.battles.naming import cluster` resolves
    the same way it does in the client.
    """
    parts = name.split(".")
    here = SRC
    dotted = "unicum"
    if dotted not in sys.modules:
        package = types.ModuleType(dotted)
        package.__path__ = [str(here)]
        sys.modules[dotted] = package
    for depth, part in enumerate(parts):
        dotted += "." + part
        last = depth == len(parts) - 1
        if dotted in sys.modules:
            here = here / part
            continue
        folder = here / part
        if folder.is_dir() and not last:
            package = types.ModuleType(dotted)
            package.__path__ = [str(folder)]
            sys.modules[dotted] = package
            here = folder
            continue
        spec = importlib.util.spec_from_file_location(dotted, here / (part + ".py"))
        module = importlib.util.module_from_spec(spec)
        sys.modules[dotted] = module
        spec.loader.exec_module(module)
        here = folder
    return sys.modules[dotted]


def blocks(path: Path) -> list:
    """The JSON blocks at the front of a replay, parsed; [] if it has none.

    Read by the mod's own `header_blocks`, so the tool and the client cannot
    disagree on what a replay holds. It used to keep a copy reading a fixed
    256 KB window, which cut a Frontline battle's results off and made every
    one of them look like a battle left before it ended.
    """
    try:
        return [json.loads(raw.decode("utf-8"))
                for raw in mod_module("replays.files").header_blocks(str(path))]
    except (ValueError, UnicodeDecodeError):
        return []


def battle_of(path: Path, extract) -> tuple:
    """(body, owning account id) for this replay; body None if it says too little."""
    parts = blocks(path)
    meta = parts[0] if parts and isinstance(parts[0], dict) else {}
    owner = str(meta.get("playerID") or "")
    results = None
    for part in parts[1:]:
        candidate = part[0] if isinstance(part, list) and part else part
        if isinstance(candidate, dict) and candidate.get("arenaUniqueID"):
            results = candidate
            break
    if results is None:
        return None, owner
    arena = (meta.get("mapName"), meta.get("gameplayID"))
    version = meta.get("clientVersionFromXml") or meta.get("clientVersionFromExe")
    return extract.payload(results, arena, version), owner


def links(game: Path) -> dict:
    """{account id: secret} from the client's own account.json.

    The mod's own bearer token, drawn by the mod and hashed to the site;
    nothing here belongs to Wargaming. Which one is used matters: the server
    checks that the account speaking was in the battle it describes.
    """
    try:
        with open(game / "mods" / "configs" / "unicum" / "account.json") as handle:
            saved = json.load(handle)
        return {str(k): v for k, v in (saved.get("links") or {}).items()}
    except (OSError, ValueError):
        return {}


def stamped(name: str) -> bool:
    """Whether a name carries its battle's start, as `20261027_1800_...`.

    The client's format under the "all" recording setting. The two names it
    uses otherwise, `replay_last_battle` and `temp`, say nothing about when
    they were written and are reused for every battle, so they are left to
    the mod, which is watching the battle they belong to.
    """
    return (len(name) > 13 and name[:8].isdigit() and name[8] == "_"
            and name[9:13].isdigit() and name[13] == "_")


def selfcheck() -> int:
    """What this file decides on its own, which is what can be wrong quietly.

    Not in `tools/selftest.py`: that suite runs under the client's Python 2.7,
    by design and by its own docstring, and this file is Python 3. The build
    tools beside it are untested there for the same reason, so this keeps its
    own cases rather than pretending to be covered.

    The date arithmetic that used to be checked here is gone with the floor it
    mirrored. What is left is which files the folder offers at all, because a
    name misread one way sends the recording in progress and the other way
    skips a real battle, and neither says so.
    """
    failed = []

    def want(got, expected, what):
        print("  %-46s %s" % (what, "ok" if got == expected else
                              "FAILED: %r, wanted %r" % (got, expected)))
        if got != expected:
            failed.append(what)

    want(stamped("20260901_0227_usa-A189_Ares_90_127_japort.wotreplay"), True,
         "a dated name is recognised")
    want(stamped("replay_last_battle.wotreplay"), False,
         "the name reused for every battle is not")
    want(stamped("temp.wotreplay"), False, "nor the recording in progress")

    # The mod's own code has to load, or everything above is beside the point.
    try:
        extract = mod_module("battles.extract")
        store = mod_module("battles.store")
        answers = mod_module("replays.store")
        want(callable(extract.payload) and callable(store.read_answer)
             and callable(answers.read_answer), True,
             "the mod's payload builder and answer readers load")
    except Exception as err:
        want("could not load: %s" % err, True, "the mod's own modules load")

    print("\n%s" % ("all checks passed" if not failed else
                    "%d check(s) failed" % len(failed)))
    return 1 if failed else 0
