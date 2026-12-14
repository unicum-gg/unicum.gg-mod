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
BUILD = os.path.join(REPO, 'tools', 'build_release.py')
RELEASE = os.path.join(REPO, '.github', 'workflows', 'release.yml')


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

    notes = re.search(r'notes = changelog_of\(args\.version\)(.{0,900})', source, re.S)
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

    check('the publisher knows the page has a changelog of its own',
          'def page_changelog(' in source)
    check('it puts this version at the top, replacing any entry for it',
          'def with_entry(' in source and "e.get('version')" in source)
    check('it writes it back with a PATCH on the mod itself',
          'def put_page_changelog(' in source and "'PATCH'" in source)
    check('and the publisher calls that, rather than only defining it',
          'put_page_changelog(mod_id' in source)

    tail = source.split('put_page_changelog(mod_id')[-1]
    check('then reads the page back and fails if the version is not listed',
          'raise SystemExit' in tail and 'page changelog still does not list' in tail)

    check('the body sent is prose, not the markdown of CHANGELOG.md',
          'def as_prose(' in source and 'prose = as_prose(notes)' in source)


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
