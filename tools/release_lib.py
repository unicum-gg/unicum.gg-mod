# -*- coding: utf-8 -*-
from __future__ import absolute_import
#
# The release engine, split out of tools/release.py so the same logic can be
# imported by both tools/release.py (the command-line entry) and
# tools/release_pr.py. release.py re-exports these names, so nothing that did
# `from release import ...` has to change.
import os
import re
import subprocess

import mods

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(REPO, 'dist')
CHANGELOG = os.path.join(REPO, 'CHANGELOG.md')

# `<gitmoji> <type> <description>`: the type is what decides both halves of a
# release, so it is read rather than guessed from the emoji, which repeats
# across types (💄 is worn by `fix` and by `improve` alike).
SUBJECT = re.compile(r'^\S+\s+(add|fix|improve|update|remove|refactor|rename|move|upgrade|downgrade|release)\s+(.+)$')

# A new capability is a minor; everything else is a patch. A major is never
# inferred: it says the mod stopped doing something it did, which is a decision
# rather than a count, so it takes `--major`.
MINOR = {'add'}

# What a player is told about, and under which heading. A type absent here
# still counts towards the version -- it was work, and the build changed -- but
# says nothing to somebody reading the changelog: `refactor`, `move` and
# `rename` move code around without moving anything they can see.
SECTIONS = (
    ('Added', ('add',)),
    ('Improved', ('improve', 'update', 'upgrade')),
    ('Fixed', ('fix',)),
    ('Removed', ('remove', 'downgrade')),
)
TOLD = {kind for _, kinds in SECTIONS for kind in kinds}

# The one place the emoji does decide: these only ever touch the repository
# (CI, tests, the checks behind them), so whatever their type says, nothing a
# player runs changed. They are listed with the quiet commits and earn a patch.
TOOLING = {'\U0001f477', '✅', '\U0001f49a', '\U0001f6a8', '\U0001f528'}

# The type given to a commit that only touched a mod `mods.ships()` says no to.
# Nobody writes it: it is read off the paths, because a subject says what was
# done and never who it was done for. It sits outside TOLD on purpose, so the
# commit lands in the comment `changelog()` writes rather than in a player's
# notes, and outside MINOR for the same reason: the version on the hub is what
# a player downloaded, and theirs gained no capability it can use.
#
# A constant because it is written in `commits_since` and read in `changelog`,
# and a typo in either would quietly announce the commits again.
DEVELOPMENT = 'development'


def run(command, capture=False, cwd=REPO):
    """A command, failing loudly: a release that half happened is worse than none."""
    if capture:
        done = subprocess.run(command, cwd=cwd, capture_output=True, text=True, encoding='utf-8')
        if done.returncode:
            raise SystemExit('failed: %s\n%s' % (' '.join(command), done.stderr or done.stdout))
        return done.stdout
    if subprocess.run(command, cwd=cwd).returncode:
        raise SystemExit('failed: %s' % ' '.join(command))
    return None


def last_tag():
    """The newest `vX.Y.Z`, or None on a repository that has never released."""
    tags = run(['git', 'tag', '-l', 'v*', '--sort=-v:refname'], capture=True).split()
    return tags[0] if tags else None


def reaches_no_player(paths):
    """Whether nothing a commit touched can arrive on anybody's machine.

    Strict on purpose: one path this cannot place makes the answer no, so a
    commit that touched the restyle and the core at once is still announced.
    Erring the other way would hide a change a player did receive, and nobody
    reading the notes can notice a line that is not there.

    Four ways a path reaches nobody, every one of them read from the manifest
    rather than guessed here:

      `mods.owner()`     under `src/`, places what runs, and the mod it places
                         it on may be one still IN DEVELOPMENT
      `mods.workshop()`  a mod's developer-side half, which the restyle has
                         and most mods do not: its libraries are drawn and
                         audited in `dev/redesign/` instead of written as code
      `mods.unshipped()` under `src/` and deliberately in no archive, such as
                         a developer's own gitignored overrides
      `mods.bench()`     the workbench itself, belonging to no mod: the
                         screenshot list and the covers built from it

    Measured on the span that becomes 0.13.0. Reading `src/` alone recognised
    13 of the restyle's commits and the workshop took that to 46. The last two
    were added after reading what the notes still offered players: a screenshot
    list, a cover template, and a developer's own override file, three lines
    under Added for things nobody receives. The rest touched something else as
    well and stay visible, which is the strictness above doing its job.

    No paths at all reaches somebody, as far as this is concerned.
    `--name-only` describes a merge as nothing, and emptiness here has to mean
    "it did not say", never "all of them": the alternative is a merge commit
    silently dropped from the notes.
    """
    if not paths:
        return False
    inside = mods.SRC + '/'
    for path in paths:
        if path.startswith(inside):
            rest = path[len(inside):]
            if mods.unshipped(rest):
                continue
            key = mods.owner(rest)
        else:
            if mods.bench(path):
                continue
            key = mods.workshop(path)
        if key is None or mods.ships(key):
            return False
    return True


def mods_touched(paths):
    """The shipped mods a commit's paths reach, as keys in manifest order.

    The same reading as `reaches_no_player` just above, kept beside it: a path
    under src/ is placed by `mods.owner`, one outside it by `mods.shipper`, and
    the development-only and workbench paths add nothing. A path nobody claims
    adds no mod, so a player-reaching commit that names no one mod comes back
    empty -- the pack's, by the convention `changelog()` applies (Core).
    """
    inside = mods.SRC + '/'
    keys = set()
    for path in paths:
        path = path.replace(os.sep, '/')
        if path.startswith(inside):
            rest = path[len(inside):]
            if mods.unshipped(rest):
                continue
            key = mods.owner(rest)
        else:
            if mods.bench(path):
                continue
            key = mods.shipper(path)
        if key is not None and mods.ships(key):
            keys.add(key)
    return [key for key in mods.MODS if key in keys]


def commits_since(tag):
    """(type, description, mod_keys) for each commit since `tag`, newest last.

    `mod_keys` is the shipped mods the commit's paths reach (`mods.touched`),
    so `changelog()` can say which mod each line is about -- the one thing a
    reader of a pack's notes could never tell before.

    A subject that does not parse is kept as an unknown type rather than
    dropped: it still counts as work done, and a release that silently ignores
    a commit is a release nobody can check.

    The paths come back with the subject, so a commit can be judged by what it
    changed and not only by what it says. One that touched nothing but a mod in
    development is typed DEVELOPMENT whatever its own type was, which puts it in
    the quiet half of the notes. Measured on the span that becomes 0.13.0: 13
    of its 78 commits are the restyle and only the restyle, so without this the
    notes announce thirteen changes to a mod no player can install.
    """
    span = '%s..HEAD' % tag if tag else 'HEAD'
    # One `git log` for both halves rather than two: separate calls would pair
    # subjects with paths by position, and anything that listed one commit and
    # not the other -- a merge, a path filter -- would shift every pair after
    # it, which is a wrong changelog with nothing to show it is wrong.
    #
    # \x1e opens each record because git never writes one itself, so neither a
    # subject nor a path can be read as the separator. The blank line
    # `--name-only` leaves between commits cannot do that job: a commit with an
    # empty subject prints a blank line of its own, and a merge prints no paths
    # at all, so the blanks alone cannot say where one commit stops.
    # core.quotePath=false keeps a non-ASCII path spelt as itself instead of as
    # `"src/\303\251..."`, which `mods.owner()` would place nowhere.
    records = run(['git', '-c', 'core.quotePath=false', 'log', '--reverse',
                   '--pretty=format:%x1e%s', '--name-only', span], capture=True)
    read = []
    for record in records.split('\x1e'):
        lines = record.splitlines()
        if not lines:
            continue
        subject = lines[0].strip()
        paths = [line.strip() for line in lines[1:] if line.strip()]
        found = SUBJECT.match(subject)
        keys = mods_touched(paths)
        if reaches_no_player(paths):
            read.append((DEVELOPMENT, found.group(2) if found else subject, keys))
        elif found and subject.split()[0] in TOOLING:
            read.append(('tooling', found.group(2), keys))
        else:
            kind, text = found.groups() if found else (None, subject)
            read.append((kind, text, keys))
    return read


def next_version(tag, commits, forced):
    """The version these commits earn, or the one that was asked for."""
    major, minor, patch = (int(part) for part in (tag or 'v0.0.0')[1:].split('.'))
    level = forced or ('minor' if any(kind in MINOR for kind, _text, _keys in commits) else 'patch')
    if level == 'major':
        return '%d.0.0' % (major + 1), level
    if level == 'minor':
        return '%d.%d.0' % (major, minor + 1), level
    return '%d.%d.%d' % (major, minor, patch + 1), level


def _tag(keys):
    """The bracket a changelog line carries: the mods it is about, named as the
    hub names them. Every shipped mod at once collapses to `All`, and a line
    that reaches a player but names no one mod is the pack's, so it reads
    `Core`.
    """
    if keys and set(keys) >= set(mods.shipped()):
        return 'All'
    return ', '.join(mods.label(key) for key in keys) or 'Core'


def changelog(version, commits):
    """The release notes, grouped, in the mod's own language.

    English, like every string the mod shows and like the wgmods page this is
    pasted into: the audience is whoever plays the game, not whoever wrote it.
    """
    lines = ['## %s' % version, '']
    for heading, kinds in SECTIONS:
        said = [(text, keys) for kind, text, keys in commits if kind in kinds]
        if not said:
            continue
        lines.append('### %s' % heading)
        lines.append('')
        for text, keys in said:
            lines.append('- [%s] %s%s' % (_tag(keys), text[0].upper(), text[1:]))
        lines.append('')
    # Two reasons to say nothing, kept apart because they are not the same news
    # and the comment is the only place either is written down. The first is
    # repository churn: work a player's install did receive and cannot see. The
    # second is work that never left the building, which the day the mod ships
    # will be announced in full by the release that ships it. A reader asking
    # why 0.13.0's 78 commits came to 38 lines has to be able to tell which.
    quiet = [text for kind, text, _keys in commits if kind not in TOLD and kind != DEVELOPMENT]
    held = [text for kind, text, _keys in commits if kind == DEVELOPMENT]
    if quiet:
        lines.append('<!-- %d commit(s) not shown, being invisible to a player:' % len(quiet))
        lines.extend('     %s' % text for text in quiet)
        lines.append('-->')
        lines.append('')
    if held:
        lines.append('<!-- %d commit(s) held back, touching only a mod this release does not'
                     % len(held))
        lines.append('     ship (in development: %s):' % ', '.join(sorted(mods.IN_DEVELOPMENT)))
        lines.extend('     %s' % text for text in held)
        lines.append('-->')
        lines.append('')
    return '\n'.join(lines)
