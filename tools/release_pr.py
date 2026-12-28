"""Decide whether a release is due, and write it into the working tree if so.

    python tools/release_pr.py --client DIR [--published FILE]

Run by .github/workflows/release-pr.yml, which turns what this writes into the
release pull request; merging that pull request is what releases. Two things
make a release due, and either is enough:

  * commits on main since the last tag that a player would be told about, read
    exactly as tools/release.py reads them (the version and the notes come from
    their typed subjects). The others wait for one that is: alone, they would
    send the hub's moderators a version with empty notes. A commit that touched
    nothing but a mod `mods.IN_DEVELOPMENT` names is one of those others, so a
    week spent only on an unfinished mod releases nothing -- which is the point
    of the status: the package a player downloads did not change;
  * the live client moving away from the files the last release was built
    against, which a release records as its `client.json` asset. Not only the
    mods folder: Wargaming republished battleVehicleMarkersApp.swf around
    2026-10-29 under the same mods/2.4.1.1, and the package ships that file in
    place of the client's own, so a release built on the 26 October copy was
    out of date with nothing in the folder name to say so.

DIR is what wot.build's `npm run client-files` wrote: the client's files at the
live build and a manifest.json hashing each of them. FILE is the last release's
client.json; a release published before those existed has none, which reads as
"built against something else", since there is no way to say it was not.

It writes CHANGELOG.md, replacing an unreleased section at the top rather than
stacking a second one (a regenerated pull request, or a merge whose release
failed), and appends `version=`, `due=`, `moved=`, `told=` and `auto=` to
$GITHUB_OUTPUT when it is set. `auto=yes` means the second reason above is the
ONLY one: the client moved and no commit is announced, so there is nothing for
anybody to read and the workflow releases it without a pull request.
Python 3, never shipped inside the mod.
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from release import (CHANGELOG, DEVELOPMENT, TOLD, changelog, commits_since,  # noqa: E402
                     last_tag, next_version)

SECTION = re.compile(r'^## (\d+\.\d+\.\d+)\s*$', re.M)


def read_json(path):
    if not path or not os.path.isfile(path):
        return None
    with open(path, encoding='utf-8') as source:
        return json.load(source)


def client_moved(live, published):
    """True when the live client's files are not the ones the last release used."""
    if published is None:
        return True
    return live['mods'] != published.get('mods') or live['files'] != published.get('files')


def tagged(version):
    found = subprocess.run(['git', 'tag', '-l', 'v%s' % version], capture_output=True, text=True)
    return bool(found.stdout.strip())


def write_changelog(notes):
    """The new section on top, in place of a section no tag has released yet."""
    whole = ''
    if os.path.exists(CHANGELOG):
        with open(CHANGELOG, encoding='utf-8') as current:
            whole = current.read()
    body = (whole.split('\n', 1)[1] if whole.startswith('# ') else whole).strip()
    top = SECTION.search(body)
    if top and top.start() == 0 and not tagged(top.group(1)):
        following = SECTION.search(body, top.end())
        body = body[following.start():] if following else ''
    with open(CHANGELOG, 'w', encoding='utf-8') as out:
        out.write('# Changelog\n\n%s\n' % notes.strip())
        if body:
            out.write('\n%s\n' % body)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--client', required=True, help="wot.build's client-files output")
    parser.add_argument('--published', help="the last release's client.json, if it has one")
    args = parser.parse_args()

    live = read_json(os.path.join(args.client, 'manifest.json'))
    if live is None:
        raise SystemExit('no manifest.json in %s' % args.client)
    tag = last_tag()
    commits = commits_since(tag)
    moved = client_moved(live, read_json(args.published))
    # Counted here to be said out loud below, because it is the one number that
    # explains a short changelog after a long week: 0.13.0's 78 commits came to
    # 38 note lines, which is alarming until the log says that 13 of them were
    # an unfinished mod. The notes carry the same count, in a comment nobody
    # reads before the run that wrote it.
    held = sum(1 for kind, _text, _keys in commits if kind == DEVELOPMENT)
    told = sum(1 for kind, _text, _keys in commits if kind in TOLD)

    due = told > 0 or moved
    version = None
    if due:
        # A client that moved with nothing committed is still a release: the
        # package has to be rebuilt on the new files, which is a patch.
        version, level = next_version(tag, commits, None)
        if moved:
            # No mod keys: a client bump rebuilds the whole pack, so this line
            # is the pack's -- `changelog()` tags an empty key list as Core.
            commits = commits + [('improve', 'build for the game client %s' % live['mods'], [])]
        write_changelog(changelog(version, commits))
        print('release %s (%s): %d commits since %s%s%s' % (
            version, level, len(commits) - (1 if moved else 0), tag or 'the beginning',
            ', %d of them held back as a mod in development' % held if held else '',
            ', client moved to %s (%s)' % (live['mods'], live['versionName']) if moved else ''))
    else:
        print('nothing to release since %s%s' % (
            tag, ', %d commit(s) having touched only a mod in development' % held
            if held else ''))

    output = os.environ.get('GITHUB_OUTPUT')
    if output:
        with open(output, 'a', encoding='utf-8') as out:
            out.write('due=%s\n' % ('yes' if due else 'no'))
            out.write('version=%s\n' % (version or ''))
            out.write('mods=%s\n' % live['mods'])
            out.write('build=%s\n' % live['versionName'])
            out.write('moved=%s\n' % ('yes' if moved else 'no'))
            out.write('told=%d\n' % told)
            # A release nobody has to read before it goes out: the client moved
            # and not one commit is announced, so the only thing that changes
            # is the mods/<version> the package targets and the client files it
            # is built on. release-pr.yml sends that one straight to main and
            # releases it in the same run, with no pull request in between.
            out.write('auto=%s\n' % ('yes' if due and moved and not told else 'no'))


if __name__ == '__main__':
    main()
