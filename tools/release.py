"""Cut a release: one command from the last tag to a package ready to publish.

    python tools/release.py                 read the commits, show what it would
                                            do, then do it once confirmed
    python tools/release.py --dry-run       show and stop, writing nothing
    python tools/release.py --minor         force the level the commits did not ask for

The version and the changelog both come from the commits since the last tag,
which is the whole point: the subjects are already typed (`<gitmoji> <type>
<description>`), so a release needs no second place to write down what changed
and no file to remember to add. What the commits cannot decide is left to a
person: the level can be forced, and the changelog is opened in an editor
before anything is built.

What a subject cannot say is who the work was for, so the paths are read as
well: a commit that touched nothing but a mod `mods.IN_DEVELOPMENT` names is
held out of the notes, and out of the version it would otherwise have earned,
because nobody's install changed. It is not forgotten -- the notes count it in
a comment and say why -- since a release that drops a commit in silence is a
release nobody can check.

Runs on Python 3. The checks it calls run on the client's Python 2.7, which it
finds the way `build_release.py` does.

**This is the fallback, not the way a release is made any more.** Merging the
pull request .github/workflows/release-pr.yml keeps open releases, on the live
client's files read off the update CDN (release.yml). This stays for the day
that path is down; a release cut here carries no client.json, so release-pr.yml
reads it as built against an unknown client and proposes a rebuild.
"""
import argparse
import glob
import os
import re
import subprocess
import sys
import tempfile
import webbrowser

import mods

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(REPO, 'dist')
CHANGELOG = os.path.join(REPO, 'CHANGELOG.md')

# The mod's page, and the section a new build is uploaded from. The upload is
# scripted now -- see tools/publish_hub.py, which drives the two Django views
# the hub's own pages use -- but it needs a browser session, which lasts hours
# and cannot be stored anywhere, so it stays a separate command run by hand.
WGMODS_MOD = 'https://wgmods.net/7928'
WGMODS_UPLOAD = 'https://wgmods.net/modder-section/'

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
TOOLING = {'\U0001f477', '\u2705', '\U0001f49a', '\U0001f6a8', '\U0001f528'}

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


def commits_since(tag):
    """(type, description) for each commit since `tag`, newest last.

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
        if reaches_no_player(paths):
            read.append((DEVELOPMENT, found.group(2) if found else subject))
        elif found and subject.split()[0] in TOOLING:
            read.append(('tooling', found.group(2)))
        else:
            read.append(found.groups() if found else (None, subject))
    return read


def next_version(tag, commits, forced):
    """The version these commits earn, or the one that was asked for."""
    major, minor, patch = (int(part) for part in (tag or 'v0.0.0')[1:].split('.'))
    level = forced or ('minor' if any(kind in MINOR for kind, _ in commits) else 'patch')
    if level == 'major':
        return '%d.0.0' % (major + 1), level
    if level == 'minor':
        return '%d.%d.0' % (major, minor + 1), level
    return '%d.%d.%d' % (major, minor, patch + 1), level


def changelog(version, commits):
    """The release notes, grouped, in the mod's own language.

    English, like every string the mod shows and like the wgmods page this is
    pasted into: the audience is whoever plays the game, not whoever wrote it.
    """
    lines = ['## %s' % version, '']
    for heading, kinds in SECTIONS:
        said = [text for kind, text in commits if kind in kinds]
        if not said:
            continue
        lines.append('### %s' % heading)
        lines.append('')
        lines.extend('- %s%s' % (text[0].upper(), text[1:]) for text in said)
        lines.append('')
    # Two reasons to say nothing, kept apart because they are not the same news
    # and the comment is the only place either is written down. The first is
    # repository churn: work a player's install did receive and cannot see. The
    # second is work that never left the building, which the day the mod ships
    # will be announced in full by the release that ships it. A reader asking
    # why 0.13.0's 78 commits came to 38 lines has to be able to tell which.
    quiet = [text for kind, text in commits if kind not in TOLD and kind != DEVELOPMENT]
    held = [text for kind, text in commits if kind == DEVELOPMENT]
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


def edited(text):
    """The notes after a read-through, or None if they were emptied to cancel.

    Opened rather than written straight out, because the subjects were written
    for whoever reads the log and the changelog is read by whoever plays: the
    two are close enough to start from and never the same words.
    """
    handle, path = tempfile.mkstemp(suffix='.md', text=True)
    os.close(handle)
    with open(path, 'w', encoding='utf-8') as out:
        out.write(text)
        out.write('\n\n<!-- Read it over, then save and close. Empty the file to cancel. -->\n')
    editor = os.environ.get('EDITOR') or ('notepad' if os.name == 'nt' else 'nano')
    subprocess.run([editor, path])
    with open(path, encoding='utf-8') as back:
        kept = re.sub(r'<!--.*?-->', '', back.read(), flags=re.S).strip()
    os.unlink(path)
    return kept or None


def prepend(notes):
    """The new notes on top of the file, which reads newest first."""
    whole = ''
    if os.path.exists(CHANGELOG):
        with open(CHANGELOG, encoding='utf-8') as current:
            whole = current.read()
    # Drop the title so it is written once, and keep what released before it.
    body = (whole.split('\n', 1)[1] if whole.startswith('# ') else whole).strip()
    with open(CHANGELOG, 'w', encoding='utf-8') as out:
        out.write('# Changelog\n\n%s\n' % notes.strip())
        if body:
            out.write('\n%s\n' % body)


def to_clipboard(text):
    """The notes in the clipboard, for the form that cannot be posted to."""
    try:
        if os.name == 'nt':
            subprocess.run(['clip'], input=text, text=True, encoding='utf-8', check=True)
            return True
    except Exception:
        pass
    return False


def client_python(given):
    """The client's Python 2.7, found where `build_release.py` looks for it.

    Its own list rather than a second one here, and never a bare `python2.7`:
    that name is on no Windows PATH, so the fallback only ever produced a
    FileNotFoundError after the package had already been built.
    """
    sys.path.insert(0, os.path.join(REPO, 'tools'))
    from install_dev import PYTHON27_CANDIDATES
    for candidate in ([given] if given else PYTHON27_CANDIDATES):
        if os.path.isfile(str(candidate)):
            return str(candidate)
    raise SystemExit('Python 2.7 not found; pass --python27')


def build(version, py27, game):
    """The package, then the two checks that read it the way the client does."""
    py27 = client_python(py27)
    run([sys.executable, os.path.join('tools', 'build_as3.py'), '--game', game])
    run([sys.executable, os.path.join('tools', 'build_release.py'),
         '--version', version, '--python27', py27, '--game', game])
    run([py27, os.path.join('tools', 'selftest.py')])
    # Every archive of the release, and the wildcard is passed through: the
    # check expands it itself, so this one line works from cmd.exe as well as
    # from a shell that would have expanded it first.
    run([py27, os.path.join('tools', 'release_check.py')] + _archives(version))


def _the_zip(version):
    """The one asset the release carries, found whatever the working directory.

    It used to be a relative glob with `[0]` on the end. Run from `tools/`,
    that matches nothing and raises IndexError -- after the tag has been made
    and pushed, so the release is half done and the traceback says only "list
    index out of range". Measured on 0.14.7, which had to be finished by hand.
    """
    found = glob.glob(os.path.join(REPO, 'dist', 'unicum.gg_%s_wot_*.zip' % version))
    if not found:
        raise SystemExit(
            'no dist/unicum.gg_%s_wot_<client>.zip to attach: the pack did not '
            'build, so there is nothing to publish.' % version)
    return found[0]


def _archives(version):
    """This version's archives, by name rather than by wildcard.

    `dist/mods/*.wotmod` keeps every build ever made there, so the wildcard
    swept up an old `restyle` -- a mod still in development -- and the check
    refused the release for carrying it, which was right. Naming the version
    asks about what is being released and nothing else.
    """
    found = sorted(glob.glob(os.path.join(REPO, 'dist', 'mods',
                                          '*_%s.wotmod' % version)))
    if not found:
        raise SystemExit('no dist/mods/*_%s.wotmod built: nothing to check.' % version)
    return found


def publish(version, notes):
    """The tag, and the GitHub release carrying what a player downloads."""
    run(['git', 'add', '--', 'CHANGELOG.md'])
    run(['git', 'commit', '-m', '🔖 release %s' % version])
    run(['git', 'tag', '-a', 'v%s' % version, '-m', version])
    run(['git', 'push', 'origin', 'HEAD', '--follow-tags'])
    handle, path = tempfile.mkstemp(suffix='.md', text=True)
    os.close(handle)
    with open(path, 'w', encoding='utf-8') as out:
        out.write(notes)
    # The zip and nothing else: it carries all seven archives, so attaching
    # them beside it would publish the same bytes twice. It is also the asset
    # the hub publisher looks for, by name (apps/wgmods in unicum-gg/unicum.gg).
    run(['gh', 'release', 'create', 'v%s' % version,
         _the_zip(version),
         '--title', version, '--notes-file', path])
    os.unlink(path)


def hand_over(version, notes):
    """Everything the upload form needs, put in front of whoever fills it in."""
    copied = to_clipboard(notes)
    if os.name == 'nt':
        subprocess.run(['explorer', DIST])
    webbrowser.open(WGMODS_UPLOAD)
    print('\n  wgmods is the one step that stays manual: it publishes no upload API.')
    print('  dist/unicum.gg_%s_wot_<client>.zip is built, carrying the seven archives' % version)
    print('  that dist/mods/ holds one by one.')
    print('  The notes are %s.' % ('in your clipboard' if copied else 'in CHANGELOG.md'))
    print('  The GitHub release is live now; wgmods follows once it has reviewed it')
    print('  (0.1.1 took six days), which is why nothing announces a version on its own.\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--dry-run', action='store_true', help='show what would happen, write nothing')
    parser.add_argument('--major', dest='level', action='store_const', const='major')
    parser.add_argument('--minor', dest='level', action='store_const', const='minor')
    parser.add_argument('--patch', dest='level', action='store_const', const='patch')
    parser.add_argument('--python27', help="path to the client's Python 2.7")
    parser.add_argument('--game', default=r'C:/Games/World_of_Tanks_EU',
                        help='the client the AS3 build compiles against')
    args = parser.parse_args()

    tag = last_tag()
    commits = commits_since(tag)
    if not commits:
        raise SystemExit('nothing since %s' % (tag or 'the first commit'))
    version, level = next_version(tag, commits, args.level)
    counted = {}
    for kind, _ in commits:
        counted[kind or 'unreadable'] = counted.get(kind or 'unreadable', 0) + 1

    print('\n  since %s: %d commits' % (tag or 'the beginning', len(commits)))
    print('  %s' % ', '.join('%d %s' % (n, k) for k, n in sorted(counted.items(), key=lambda p: -p[1])))
    print('  -> %s (%s)%s\n' % (version, level, ', forced' if args.level else ''))
    notes = changelog(version, commits)
    print('\n'.join('  ' + line for line in notes.splitlines()))

    if args.dry_run:
        print('\n  --dry-run: nothing written.\n')
        return

    notes = edited(notes)
    if not notes:
        raise SystemExit('cancelled')
    prepend(notes)
    build(version, args.python27, args.game)
    publish(version, notes)
    hand_over(version, notes)


if __name__ == '__main__':
    main()
