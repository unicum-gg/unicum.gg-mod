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

The commit-reading, version and changelog logic now lives in release_lib.py so
tools/release_pr.py can import the same code; the names below are re-exported
so `from release import ...` keeps working.
"""
import argparse
import glob
import os
import re
import subprocess
import sys
import tempfile
import webbrowser

from release_lib import (CHANGELOG, DIST, REPO, changelog, commits_since,
                         last_tag, next_version, run)
from release_lib import DEVELOPMENT, TOLD  # noqa: F401  re-exported for tools/release_pr.py

# The mod's page, and the section a new build is uploaded from. The upload is
# scripted now -- see tools/publish_hub.py, which drives the two Django views
# the hub's own pages use -- but it needs a browser session, which lasts hours
# and cannot be stored anywhere, so it stays a separate command run by hand.
WGMODS_MOD = 'https://wgmods.net/7928'
WGMODS_UPLOAD = 'https://wgmods.net/modder-section/'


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
    for kind, _text, _keys in commits:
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
