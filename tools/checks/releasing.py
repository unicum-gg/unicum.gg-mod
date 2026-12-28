# -*- coding: utf-8 -*-
"""What a release may not leave behind on the way to the hub.

These read the publishing tools as text rather than importing them: they are
Python 3 (f-strings, annotations) and the selftest runs on the client's 2.7,
which cannot parse them. Reading is enough, because what has to be true here
is structural -- a refusal exists, a call is made -- and because the thing
being guarded against is a tool quietly doing less than it says.

WHY THESE EXIST

Twice now a release reached wgmods with the pack updated and everything else
behind: the per-page downloads were composed by hand at publication time, and
the page's own changelog was written by nobody at all. The hub keeps TWO
changelogs per mod and adding a version fills only one of them, so the pack's
page sat at 0.14.5 while 0.14.6 and 0.14.7 had shipped.

Neither was a slip to be more careful about next time. Both were steps that
only existed in somebody's memory, so the fix is that the tools do them and
these checks say so.
"""
from __future__ import absolute_import

import os
import re

from checks.common import check, REPO

PUBLISH = os.path.join(REPO, 'tools', 'publish_hub.py')
# The publisher's self-contained builders were lifted here to keep each file
# under 400 lines; a definition the checks look for may live in either.
PUBLISH_LIB = os.path.join(REPO, 'tools', 'publish_hub_lib.py')
BUILD = os.path.join(REPO, 'tools', 'build_release.py')
RELEASE = os.path.join(REPO, '.github', 'workflows', 'release.yml')
PROPOSE = os.path.join(REPO, '.github', 'workflows', 'release-pr.yml')
DECIDE = os.path.join(REPO, 'tools', 'release_pr.py')
# The release engine, where the changelog is composed (release.py re-exports it).
RELEASE_LIB = os.path.join(REPO, 'tools', 'release_lib.py')


def _read(path):
    with open(path) as handle:
        return handle.read()


def check_a_version_cannot_reach_the_hub_without_notes():
    """`publish_hub.py` refuses a version with no section in CHANGELOG.md.

    It used to print "(none: the version has no section)" and carry on, which
    is how a version reached review with nothing a player or a moderator
    could read. A missing section is a mistake upstream; the publisher's job
    is to stop, not to paper over it.
    """
    source = _read(PUBLISH)

    notes = re.search(r'notes = changelog_of\(args\.version\)(.{0,1500})', source, re.S)
    check('the publisher reads the notes out of CHANGELOG.md', notes is not None)
    after = notes.group(1) if notes else ''
    check('and raises rather than continuing when there are none',
          'raise SystemExit' in after and 'not notes.strip()' in after)
    check('the old "carry on without them" wording is gone',
          'the version has no section' not in source)
    check('and an empty prose body stops it too, since that is what the page shows',
          'not prose.strip()' in after)


def check_the_page_changelog_is_written_and_read_back():
    """The hub keeps two changelogs per mod, and both get filled.

    `change_log` on the VERSION is what a moderator reads and what creating a
    version carries. `change_log` on the MOD is a list of {version, body,
    date} that players read on the page, and nothing about adding a version
    touches it. That second one is the one that kept being forgotten.
    """
    source = _read(PUBLISH)
    # A DEFINITION may sit in either half of the publisher; the CALLS that
    # matter stay in the main flow, so those are still read off publish_hub.py.
    whole = source + _read(PUBLISH_LIB)

    check('the publisher knows the page has a changelog of its own',
          'def page_changelog(' in whole)
    check('it puts this version at the top, replacing any entry for it',
          'def with_entry(' in whole and "e.get('version')" in whole)
    check('it writes it back with a PATCH on the mod itself',
          'def put_page_changelog(' in whole and "'PATCH'" in whole)
    check('and the publisher calls that, rather than only defining it',
          'put_page_changelog(mod_id' in source)

    tail = source.split('put_page_changelog(mod_id')[-1]
    check('then reads the page back and fails if the version is not listed',
          'raise SystemExit' in tail and 'page changelog still does not list' in tail)

    check('the body sent is prose, not the markdown of CHANGELOG.md',
          'def as_prose(' in whole and 'prose = as_prose(notes)' in source)


def check_the_changelog_names_the_mod_each_line_is_about():
    """Every changelog line says which mod it is about, and a mod's page shows
    only its own lines (plus the pack's).

    A pack's notes used to name no mod, so a reader could not tell a Reload fix
    from a Discord one; worse, publish_hub pasted the whole release onto every
    mod's page, so Reload's page listed a Discord fix. Now release_lib tags each
    line with the mod(s) the commit touched, and publish_hub keeps only this
    mod's lines (plus the pack's, tagged Core) on its page. Read off the source,
    like the rest of this file: the tools are Python 3.
    """
    engine = _read(RELEASE_LIB)
    check('the changelog reads which mods each commit touched',
          'mods_touched(' in engine)
    check('and tags each line with their names, the pack (Core) when none',
          'mods.label(key) for key in keys' in engine
          and '- [%s]' in engine and "or 'Core'" in engine)

    check('the publisher can filter a section down to one mod',
          'def for_mod(' in _read(PUBLISH_LIB))

    publish = _read(PUBLISH)
    check("a mod's page keeps only its own notes; the core's page is the pack",
          "mod.key != 'core'" in publish
          and 'for_mod(notes, mods.label(mod.key))' in publish)


def check_every_page_gets_its_own_download():
    """Each mod with a hub page has a zip built for it, in the release itself.

    A page is its own product: its download carries that mod, the core, and
    openwg. These were composed by hand, which is why a release could update
    the pack and leave the other pages on the version before.
    """
    source = _read(BUILD)

    check('the release builds a zip per page', 'def page_zips(' in source)
    check('and calls it, not just defines it',
          re.search(r'^\s+page_zips\(built, args\.version', source, re.M) is not None)

    body = source.split('def page_zips(')[-1].split('\ndef ')[0]
    check('a page zip carries the mod it is for', 'built[key]' in body)
    check('with the core beside it', 'core.name' in body)
    check('and openwg, where the client looks for it', 'net.openwg' in body)
    check('mods without a page are skipped rather than silently dropped',
          'not mod.hub' in body and 'pageless' in body)


def check_the_publisher_and_the_release_agree_on_where_zips_live():
    """The release writes the page zips where the publisher looks for them.

    They are two files and one convention: `<mod_id>_<version>_wot_<client>.zip`
    beside the archives. If either side drifts, publishing a page stops
    finding its download and falls back to filling the form by hand, which is
    the failure these checks exist to end.
    """
    publish, build = _read(PUBLISH), _read(BUILD)
    check('the publisher globs <mod_id>_<version>_wot_*.zip',
          "f'{stem}_{args.version}_wot_*.zip'" in publish)
    check('and the release writes exactly that name',
          "f'{mod.mod_id}_{version}_wot_{client}.zip'" in build)
    check('a rebuild for another client clears the stale one first',
          "glob(f'{mod.mod_id}_{version}_wot_*.zip')" in build
          and 'stale.unlink()' in build)


def check_the_release_attaches_the_page_zips():
    """The page zips reach the release, not just the runner's disk.

    They were built and thrown away: `gh release create` took the pack and
    `client.json` and nothing else, so the only download a publisher could
    find was 7928's. Every other page was then filled in by hand, from a
    build made on somebody's own machine -- which is the one thing the
    client-files step exists to prevent, because `statistics` ships
    `battleVehicleMarkersApp.swf` and that file REPLACES the client's own.

    Reading the workflow as text, like the rest of this module: what has to
    hold is structural, that the upload names the page zips at all.
    """
    release = _read(RELEASE)

    create = release.split('gh release create')[-1].split('\n\n')[0]
    check('the release attaches the page zips beside the pack',
          'dist/mods/gg.unicum.' in create or 'pages[@]' in create)
    check('the pack is still there', 'dist/unicum.gg_${VERSION}_wot_' in create)
    check('and the client manifest, which release-pr.yml reads back',
          'dist/client.json' in create)
    check('a version with no page zip stops before the tag',
          'no per-page zip' in release)
    check('the old "and nothing else" rule is gone',
          'and nothing else' not in release)


def check_a_client_release_goes_out_on_its_own():
    """A release due to the client alone needs no pull request and no person.

    A client patch leaves every player's mods unloaded: the game only reads
    `mods/<its own version>/`, so a package built for the previous folder
    reaches nobody until a new one is approved. Waiting for somebody to press
    Merge put six hours in front of a review that already takes about a day.

    What makes it safe is that such a release contains nothing anybody wrote:
    the version is a patch bump, the changelog is one generated line, and the
    only real change is the folder the package targets and the client files it
    was built on. So the test here is that the shortcut is narrow -- it is
    taken ONLY when the client moved and no commit is announced.

    And that the two traps it had to get past stay shut: a workflow cannot be
    reached by an event its own token produced, and the tag has to sit on the
    commit that was built rather than on the one the run started from.
    """
    decide = _read(DECIDE)
    propose = _read(PROPOSE)
    release = _read(RELEASE)

    check('the decision says when a release needs nobody',
          "out.write('auto=" in decide)
    check('and only when the client moved with nothing announced',
          re.search(r"auto=.*?\(\s*'yes'\s*if\s*due\s*and\s*moved\s*and\s*not\s*told", decide,
                    re.S) is not None)

    check('the release is handed over without a pull request',
          "needs.propose.outputs.auto == 'yes'" in propose
          and 'uses: ./.github/workflows/release.yml' in propose)
    check('the pull request still opens for anything else',
          "steps.decide.outputs.due == 'yes' && steps.decide.outputs.auto != 'yes'" in propose)
    check('a proposal run is never cancelled mid-release',
          'cancel-in-progress: true' not in propose)

    check('release.yml can be called as a workflow', 'workflow_call:' in release)
    check('and builds what it was handed, not what the run started on',
          'ref: ${{ inputs.ref || github.ref }}' in release)
    check('the tag sits on the commit that was built',
          '--target "$GITHUB_SHA"' not in release
          and '--target "$(git rev-parse HEAD)"' in release)
