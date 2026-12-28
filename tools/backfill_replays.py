"""Send the replays already on disk, the ones from before the mod included.

    python tools/backfill_replays.py                      what it would send
    python tools/backfill_replays.py --send               send it
    python tools/backfill_replays.py --send --limit 50    stop after 50 files
    python tools/backfill_replays.py --selfcheck          its own date cases

The mod only ever offers the replay of a battle it watched end: it looks at
the six newest files in the folder and asks for them by the battle id it read
out of the client. A folder holding a year of play is therefore invisible to
it, and this is what reaches that.

WHY A REPLAY IS ENOUGH ON ITS OWN

A finished `.wotreplay` carries two JSON blocks in the clear, ahead of the
encrypted stream:

    block 0   mapName, gameplayID, clientVersionFromXml, playerID
    block 1   [{personal, players, vehicles, common, arenaUniqueID, avatars}]

Block 1 is the shape `postResult` hands the mod at the end of a battle, and
block 0 holds the two things `payload` needs that are not in the
results. So a battle from months ago can be declared from its file alone, and
`battles.extract.payload` builds the body here rather than a copy of it living in
this file. About one replay in twenty carries no results at all, a battle
left before it ended, and there is nothing to be done with those.

WHY NOT IN THE MOD

Not because the mod could not: because of what it would cost whoever is
playing. In the client a body is capped at 8000000 bytes by `fetchURL`, so
anything over about 5.7 MB has to go in pieces, uploads are 20 seconds apart
by design, and every read, base64 and hash happens on the thread drawing the
game. None of that applies to a process run while nobody is playing, and the
server takes 12 MiB decoded in one request, which is more than the largest
file measured here (8.5 MB).

WHAT THE SERVER WILL AND WILL NOT TAKE

    30 replay uploads an hour, per account   the real bottleneck
    300 battle declarations an hour          not a bottleneck, 5 to a request
    12 MiB per replay, decoded

And a floor on the date: `packages/core/src/battles/ingest.ts` takes a battle
only inside the months its table has a partition for, since a row outside them
lands in the DEFAULT partition, where the month it belonged to can never be
attached afterwards. A battle refused as `too_old` gets no row and never will,
and its replay is archived all the same, unattached: what such a file loses is
its stats, never itself.

WHICH MONTHS THOSE ARE IS NOT DECIDED HERE

It used to be, as a mirror of the server's rule, and the mirror drifted. The
rule read "the first of last month"; the partitions are created once, by a
migration, and do not move. By 9 November the mirror refused the whole of
September while September's own partition sat there waiting, and 972 files in
this folder were a fortnight from being archived without their stats.

So every battle is offered and the server answers. It costs one request per
five files against a budget of three hundred an hour, while the uploads it
feeds run at thirty: the asking is free, in the only currency this run is
short of.

RESUMING

Every file's outcome is written down as it happens, so an interrupted run
costs nothing and a second run sends nothing twice. The quotas' own clock is
written down with it: a run started ten minutes after the last one does not
get to spend thirty fresh uploads, and does not have to learn that from a
429.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from backfill_replays_lib.reading import (
    battle_of,
    links,
    mod_module,
    selfcheck,
    stamped,
)
from backfill_replays_lib.sending import (
    BATTLES_PER_HOUR,
    REPLAYS_PER_HOUR,
    Quota,
    State,
    _UNREACHED,
    declare,
    upload,
)

#: Battles to a declaration request, which is what the mod sends.
BATCH = 5

#: Where the run's memory lives, beside the mod's own state.
STATE = Path("mods") / "configs" / "unicum" / "backfill.json"

#: Outcomes that are done with: the file is never looked at again.
DONE = ("stored", "already_stored", "no_results", "not_a_player", "not_mine")

#: Outcomes written down by a rule this tool no longer follows.
#:
#: Nothing here writes `too_old` any more: a battle the table cannot hold has
#: its replay archived instead of being left on disk. The eleven thousand
#: files already marked with it are the reason the name survives, and a pass
#: with `--retry-old` is what offers them again.
LATER = ("too_old",)

#: Stands in for a declaration verdict on a file that gets no row.
#:
#: Not a verdict the server can send, deliberately: it means "there is no row
#: to attach this to, send the file anyway", and a name no server uses cannot
#: collide with one it does.
_ARCHIVE_ONLY = "archive only"

#: Declaration failures in a row before a run gives up.
#:
#: Without it, a wrong secret or a WAF in the way walks the whole folder at a
#: few hundred requests an hour, failing identically every time and saying so
#: three thousand times. Whatever is wrong at the fourth attempt is not going
#: to be right at the three hundredth.
_MAX_IN_A_ROW = 3


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--selfcheck", action="store_true",
                        help="check this tool's own date arithmetic and exit")
    parser.add_argument("--game", default=r"C:/Games/World_of_Tanks_EU",
                        help="the client whose replays folder is read")
    parser.add_argument("--send", action="store_true",
                        help="actually send; without it nothing leaves the machine")
    parser.add_argument("--limit", type=int, default=0,
                        help="stop after this many files have been sent")
    parser.add_argument("--api", default="https://unicum.gg", help="the API to send to")
    parser.add_argument("--retry-old", action="store_true",
                        help="look again at files once refused as too old")
    args = parser.parse_args()

    if args.selfcheck:
        return selfcheck()

    game = Path(args.game)
    folder = game / "replays"
    if not folder.is_dir():
        print("no replays folder at %s" % folder)
        return 1
    secrets = links(game)
    if not secrets:
        print("no linked account in %s" % (game / "mods/configs/unicum/account.json"))
        return 1

    extract = mod_module("battles.extract")
    store = mod_module("battles.store")
    answers = mod_module("replays.store")
    uploads = mod_module("replays.uploader")
    state = State(game / STATE)
    replay_quota = Quota(REPLAYS_PER_HOUR, state.replay_stamps, "upload")
    battle_quota = Quota(BATTLES_PER_HOUR, state.battle_stamps, "declaration")

    names = sorted(n for n in os.listdir(folder)
                   if n.lower().endswith(".wotreplay") and stamped(n))
    skip = DONE if args.retry_old else DONE + LATER
    todo = [n for n in names if state.outcome(n) not in skip]
    print("%d replay(s) on disk, %d still to look at" % (len(names), len(todo)))
    print("every battle is offered; the ones whose month the table cannot hold"
          " are archived without a row")
    print("quota left this hour: %d upload(s), %d declaration(s)"
          % (replay_quota.left(), battle_quota.left()))
    if not args.send:
        print("\nwithout --send nothing is sent. Reading headers only.\n")

    counts: dict = {}
    sent = 0
    failures = 0
    stalls = 0
    # In batches, oldest first: the oldest are the ones closest to falling out
    # of the window the server accepts, and the newest are the ones the mod has
    # most likely already sent.
    for at in range(0, len(todo), BATCH):
        chunk = todo[at:at + BATCH]
        bodies, starts, owners, paths = {}, {}, {}, {}
        for name in chunk:
            # Every file is opened now. The name used to answer first, to
            # keep a run from opening eleven thousand headers for nothing,
            # and it is no longer for nothing: a battle the table cannot
            # hold still has a replay the archive takes, and the start and
            # the arena id that upload needs are inside the file.
            body, owner = battle_of(folder / name, extract)
            if body is None:
                state.put(name, "no_results")
                counts["no_results"] = counts.get("no_results", 0) + 1
                continue
            if owner and owner not in secrets:
                state.put(name, "not_mine", owner=owner)
                counts["not_mine"] = counts.get("not_mine", 0) + 1
                continue
            arena = body["arenaUniqueId"]
            starts[arena] = body["startedAt"]
            owners[arena] = owner or next(iter(secrets))
            paths[arena] = name
            bodies[arena] = body
        if not bodies:
            state.save(replay_quota, battle_quota)
            continue
        if not args.send:
            shown = counts.get("would send", 0)
            for arena, name in paths.items():
                if shown < 8:
                    print("  would send %s (battle %s)" % (name, arena))
                    shown += 1
            counts["would send"] = counts.get("would send", 0) + len(paths)
            continue

        # One secret per request, because the server checks the speaker was in
        # the battle. A batch mixing two accounts is split by account.
        by_account: dict = {}
        for arena in bodies:
            by_account.setdefault(owners[arena], []).append(arena)
        verdicts: dict = {}
        for account, arenas in by_account.items():
            verdicts.update(declare(
                store, {a: bodies[a] for a in arenas},
                secrets[account], args.api, battle_quota))
        if not verdicts:
            failures += 1
            if failures >= _MAX_IN_A_ROW:
                print("\n%d declarations in a row told us nothing; stopping so "
                      "this does not walk the whole folder failing." % failures)
                state.save(replay_quota, battle_quota, force=True)
                _report(counts, state, game)
                return 1
            continue
        failures = 0
        # The one refusal that is not the end of the file: the battle's month
        # is outside the table, so it gets no row and never will, and the
        # archive takes a replay it cannot attach. Walking years of folder is
        # this case; everything else here is the recent weeks.
        for arena, verdict in list(verdicts.items()):
            if verdict == "too_old":
                verdicts[arena] = _ARCHIVE_ONLY
                counts["archived, no row"] = counts.get("archived, no row", 0) + 1

        for arena, name in paths.items():
            verdict = verdicts.get(arena)
            if verdict is None:
                continue  # Nothing was learned; the file stays on the list.
            if verdict not in ("stored", "known", _ARCHIVE_ONLY):
                state.put(name, verdict, battle=arena)
                counts[verdict] = counts.get(verdict, 0) + 1
                print("  %-52s %s" % (name[:52], verdict))
                continue
            outcome = upload(answers, folder / name, arena,
                             starts[arena], secrets[owners[arena]],
                             args.api, replay_quota)
            if outcome == _UNREACHED:
                stalls += 1
                if stalls >= _MAX_IN_A_ROW:
                    print("\n%d uploads in a row never reached the API; stopping."
                          % stalls)
                    state.save(replay_quota, battle_quota, force=True)
                    _report(counts, state, game)
                    return 1
                continue
            if not outcome:
                continue  # Rate limited; try this file again next pass.
            stalls = 0
            state.put(name, outcome, battle=arena)
            counts[outcome] = counts.get(outcome, 0) + 1
            sent += 1
            print("  %-52s %s  (%d/%d)" % (name[:52], outcome, sent, len(todo)))
            # Forced: an upload just spent one of thirty an hour, and that is
            # the one thing in here worth a write of its own.
            state.save(replay_quota, battle_quota, force=True)
            if outcome in uploads.Uploader.CLOSED:
                # The archive is full, or this account's replays are not kept.
                # Neither is "try the next file", so the run ends here rather
                # than asking the same question twelve thousand times.
                print("\nthe server is not taking replays (%s); stopping" % outcome)
                _report(counts, state, game)
                return 0
            if args.limit and sent >= args.limit:
                print("\nstopping at --limit %d" % args.limit)
                state.save(replay_quota, battle_quota, force=True)
                _report(counts, state, game)
                return 0
        state.save(replay_quota, battle_quota)

    state.save(replay_quota, battle_quota, force=True)
    _report(counts, state, game)
    return 0


def _report(counts: dict, state: State, game: Path) -> None:
    print("")
    for name, count in sorted(counts.items(), key=lambda pair: -pair[1]):
        print("  %-24s %d" % (name, count))
    waiting = sum(1 for row in state.files.values() if row.get("state") in LATER)
    if waiting:
        print("\n  %d file(s) were written off as too old for the table, under the"
              % waiting)
        print("  rule that refused their replay with them. The archive now takes a")
        print("  replay whose battle it cannot hold, so --retry-old offers them.")
    print("\n  state in %s" % (game / STATE))


if __name__ == "__main__":
    sys.exit(main())
