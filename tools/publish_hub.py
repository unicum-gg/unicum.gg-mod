"""Add a built version to the mod hub, without filling its form by hand.

    python tools/publish_hub.py --version 0.4.1              what it would send
    python tools/publish_hub.py --version 0.4.1 --send       send it

The hub has no documented API, but its own pages drive two Django REST views,
and those are what this uses:

    POST /api/mods/mod_file_upload      the archive, multipart, field `source`
    PUT  /api/mods/7928/                the mod, with a version added

Both need `X-Requested-With: XMLHttpRequest` -- without it they answer 404,
which is how the API gets mistaken for absent -- a `sessionid` cookie, and a
`csrftoken` cookie echoed back in `X-CSRFToken`.

A mod still IN DEVELOPMENT is refused here, before the archive is looked for
and before a session is asked for: it reaches no player on purpose, and
`mods.py` keeps a hub page off it, so there is nowhere to send it and nothing a
login would unlock. The refusal says "in development" rather than "no hub page
yet", because only the first of those tells you whether waiting will fix it.
Everything else about such a mod is unchanged -- it is built one archive at a
time and tested exactly as a player would receive it; it is only publication
that stops.

**It is not a robot that can run while you are away.** A wgmods session lasts
hours, so there is nothing durable to put in a CI secret; this is meant to be
run from a machine where you are logged in, which turns twenty minutes of form
filling into one command. Wargaming reviews every submission either way, so
nothing reaches players the moment this returns.

Credentials come from the environment and are never written anywhere:

    WGMODS_SESSIONID    the `sessionid` cookie
    WGMODS_CSRFTOKEN    the `csrftoken` cookie

In Chrome or Brave: devtools, Application, Cookies, https://wgmods.net.

THE OTHER WAY, WHICH NEEDS NO COOKIE AT ALL

Copying the cookies out is the part that keeps breaking, and it does not have
to be done: both calls can be made from inside a page already open on
wgmods.net, where the browser attaches `sessionid` itself. The session never
has to be read, so a browser that is running is no longer in the way.

With a browser under CDP (the chrome-devtools tooling), on a wgmods.net page:

  1. `csrftoken` is readable from `document.cookie`; `sessionid` is HttpOnly
     and is never needed. Both calls carry
     `X-Requested-With: XMLHttpRequest`, `X-CSRFToken`, `credentials:
     "include"`.
  2. The archive reaches the page through a file input and the tooling's own
     upload, then `new FormData()` with the File under `source`.
  3. POST /api/mods/mod_file_upload, then POST /api/mods/versions/ with the
     same body `main()` builds below.

Four dead ends, each of which cost a round trip, so they are written down:

  * The cookie file is LOCKED while its browser runs, and sqlite's
    `immutable=1` and `mode=ro&nolock=1` do not get past it. This is true of
    the automation profile as much as of the everyday one.
  * A page on https may not fetch `http://127.0.0.1`, Private Network Access
    headers or not. The request never leaves the browser, and the promise
    hangs rather than rejecting, which reads like a slow server.
  * A local server handing the file over must be THREADED. A browser opens
    connections it then sends nothing on, and a single-threaded one blocks on
    the first of those forever.
  * The whole chain is slower than a CDP call's timeout, so the work has to
    be started on `window` and read back by a second call.

And the thing to check before any of it: `GET /api/mods/<id>/owner/` answers
403 with "Authentication credentials were not provided" when the profile is
not logged in, while `/<id>/edit/` still answers 200 with the game versions
because that part of it is public. The 200 is not a sign of a session.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import mods

REPO = Path(__file__).resolve().parent.parent
DIST = REPO / 'dist'

BASE = 'https://wgmods.net'

#: Which page a mod is published on lives in the manifest, so this script
#: does not hold a second copy of a number that would drift from it. 7928 is
#: the pack, which is the core's page.
def owner_url(mod_id):
    """The owner's own view: the same fields the edit page draws from."""
    return f'{BASE}/api/mods/{mod_id}/owner/'


def mod_url(mod_id):
    return f'{BASE}/api/mods/{mod_id}/'
UPLOAD = f'{BASE}/api/mods/mod_file_upload'
# Where a version is created. Not a nested route under the mod and not a
# write on the mod itself: a PATCH carrying `versions` answers 200 and adds
# nothing, which is how this was got wrong the first time.
VERSIONS = f'{BASE}/api/mods/versions/'
# The edit page carries the game versions it offers, with the ids the API wants.
# They sit in a JS string literal, so every quote arrives as the six
# characters \u0022:
#
#     \u0022gameVersions\u0022: [{\u0022version\u0022: \u00222.4.0.2\u0022, ...
#
# Both spellings are accepted here, in case the page is ever served plainly.
def edit_url(mod_id):
    return f'{BASE}/{mod_id}/edit/'
GAME_VERSIONS = re.compile(r'(?:\\u0022|")gameVersions(?:\\u0022|")\s*:\s*(\[.*?\])', re.S)

# How the edit page spells a quote inside its JS string literal. Built from
# its code point so no amount of escaping on the way in can resolve it.
ESCAPED_QUOTE = chr(92) + 'u0022'

VERSION = re.compile(r'^\d+\.\d+\.\d+$')


def credentials() -> tuple[str, str]:
    session = os.environ.get('WGMODS_SESSIONID', '').strip()
    csrf = os.environ.get('WGMODS_CSRFTOKEN', '').strip()
    if not session or not csrf:
        raise SystemExit(
            'set WGMODS_SESSIONID and WGMODS_CSRFTOKEN from the cookies of a '
            'logged-in wgmods.net (devtools, Application, Cookies)')
    return session, csrf


def call(url: str, session: str, csrf: str, referer: str, method: str = 'GET',
         body: bytes | None = None, content_type: str | None = None) -> tuple[int, bytes]:
    """One request, with the four headers the hub's own pages send.

    `referer` is not optional and has no default, because the caller is the
    only one that knows which page it is pretending to be on: Django checks it
    against the host on an HTTPS write, and a write refused for a missing
    Referer looks exactly like a session that has expired. It used to read a
    module-level `EDIT` that a later edit replaced with `edit_url(mod_id)`, so
    every request raised NameError before it was sent, in --send and in the
    dry run alike.
    """
    request = urllib.request.Request(url, data=body, method=method)
    request.add_header('Accept', 'application/json')
    # Without this the view answers 404 rather than saying what it wants.
    request.add_header('X-Requested-With', 'XMLHttpRequest')
    request.add_header('X-CSRFToken', csrf)
    request.add_header('Referer', referer)
    request.add_header('Cookie', f'sessionid={session}; csrftoken={csrf}')
    if content_type:
        request.add_header('Content-Type', content_type)
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except urllib.error.URLError as error:
        raise SystemExit(f'{url}: {error.reason}')


def multipart(path: Path) -> tuple[bytes, str]:
    """The archive as one `source` field, the way the edit page sends it."""
    boundary = f'----unicum{uuid.uuid4().hex}'
    kind = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
    head = (f'--{boundary}\r\n'
            f'Content-Disposition: form-data; name="source"; filename="{path.name}"\r\n'
            f'Content-Type: {kind}\r\n\r\n').encode('utf-8')
    tail = f'\r\n--{boundary}--\r\n'.encode('utf-8')
    return head + path.read_bytes() + tail, f'multipart/form-data; boundary={boundary}'


def game_version_id(session: str, csrf: str, wanted: str, mod_id: int) -> int:
    """The hub's own id for a client version, read off the edit page."""
    page = edit_url(mod_id)
    status, body = call(page, session, csrf, page)
    if status != 200:
        raise SystemExit(f'{page}: HTTP {status}; is the session still good?')
    found = GAME_VERSIONS.search(body.decode('utf-8', 'replace'))
    if not found:
        raise SystemExit(f'no gameVersions on {page}')
    versions = json.loads(found.group(1).replace(ESCAPED_QUOTE, '"'))
    for entry in versions:
        if entry.get('version') == wanted:
            return int(entry['id'])
    offered = ', '.join(str(entry.get('version')) for entry in versions[:6])
    raise SystemExit(f'the hub does not offer client {wanted}; it offers {offered}')


def client_of(zip_path: Path) -> str:
    """The client version the zip targets, from the folder it unpacks into."""
    import zipfile
    with zipfile.ZipFile(zip_path) as archive:
        for name in archive.namelist():
            found = re.match(r'^mods/([0-9][0-9.]*)/', name)
            if found:
                return found.group(1)
    raise SystemExit(f'no mods/<version>/ inside {zip_path}')


def changelog_of(version: str) -> str:
    """This version's section of CHANGELOG.md, as the release notes use it.

    Without the HTML comment `tools/release.py` leaves in it, which lists the
    commits a player never sees and is NOT for them: release.yml strips it the
    same way before it writes the GitHub notes. It stayed in here, so every
    version this sent carried an internal commit subject to a public page,
    0.15.0 very nearly included.
    """
    text = (REPO / 'CHANGELOG.md').read_text(encoding='utf-8')
    found = re.search(r'^##\s*\[?%s\]?\s*$(.*?)(?=^##\s|\Z)' % re.escape(version),
                      text, re.S | re.M)
    if not found:
        return ''
    return re.sub(r'<!--.*?-->', '', found.group(1), flags=re.S).strip()


def as_prose(notes: str) -> str:
    """CHANGELOG.md's markdown as the hub writes it: one line per heading.

    The page's changelog is prose, not markdown: every entry already there
    reads "Fixed: this. That. The other." A markdown block posted into it
    renders as literal hashes and dashes, which is why this exists rather
    than sending `notes` through unchanged.
    """
    out, heading, items = [], None, []

    def flush():
        if heading and items:
            out.append('%s: %s' % (heading, ' '.join(
                item if item.endswith('.') else item + '.' for item in items)))

    for line in notes.splitlines():
        line = line.strip()
        if line.startswith('#'):
            flush()
            heading, items = line.lstrip('#').strip(), []
        elif line.startswith('- '):
            items.append(line[2:].strip())
    flush()
    return '\n\n'.join(out)


def page_changelog(mod: dict) -> list:
    """The entries on the mod's PAGE, which are not the versions' own notes.

    Two different changelogs live on a hub mod and only one of them is filled
    in by adding a version: `change_log` on the version, which the moderator
    reads, and `change_log` on the MOD, a list of {version, body, date} that
    players read on the page. Nothing links them. The pack's page sat at
    0.14.5 while 0.14.6 and 0.14.7 had shipped, because every route to the
    hub -- the form and this tool alike -- wrote only the first.
    """
    return list(mod.get('change_log') or [])


def with_entry(entries: list, version: str, body: str) -> list:
    """`entries` with this version at the top, replacing any entry for it."""
    kept = [e for e in entries if str(e.get('version') or '') != version]
    return [{'version': version, 'body': body, 'date': ''}] + kept


def put_page_changelog(mod_id: int, session, csrf, entries: list) -> None:
    """Write the page's changelog back, and read it to confirm it took."""
    where = f'https://wgmods.net/api/mods/{mod_id}/'
    status, raw = call(where, session, csrf, edit_url(mod_id), 'PATCH',
                       json.dumps({'change_log': entries}).encode('utf-8'),
                       'application/json')
    if status not in (200, 202):
        raise SystemExit(f'{where}: HTTP {status}' + chr(10)
                         + raw[:400].decode('utf-8', 'replace'))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--version', required=True, help='the mod version, x.y.z')
    parser.add_argument('--mod', default='core',
                        help='which mod to publish; default core, which is the pack')
    parser.add_argument('--zip', type=Path, help='the archive; dist/unicum.gg_<version>_wot_<client>.zip by default')
    parser.add_argument('--send', action='store_true',
                        help='actually add the version; without it nothing is written')
    args = parser.parse_args()
    if not VERSION.match(args.version):
        raise SystemExit('--version must be x.y.z')

    mod = mods.MODS.get(args.mod)
    if mod is None:
        raise SystemExit(f'no mod {args.mod!r}; one of '
                         + ', '.join(mods.MODS))
    # First, so that nothing is read, globbed or asked for on behalf of a mod
    # that reaches nobody -- a session in particular, which is a trip to the
    # browser for cookies that would be spent for nothing. Asked of `mods.py`
    # rather than of `mod.hub` below because the two say different things: this
    # one is "not for players yet", and its message is the one a reader can act
    # on.
    if not mods.ships(mod.key):
        raise SystemExit(f'{mod.key} is in development, so it does not go to the hub: '
                         'it is built and tested like any mod, but a page is a promise '
                         'a player can act on. Publish it once it ships '
                         '(mods.IN_DEVELOPMENT in tools/mods.py).')
    if not mod.hub:
        raise SystemExit(f'{mod.key} has no hub page yet '
                         '(mods.py carries the id once it has one)')
    mod_id = mod.hub

    # The pack's zip sits in dist/, a mod's in dist/mods/, and each is
    # named for the archive it installs rather than for the mod key.
    if mod.key == 'core':
        folder, stem = DIST, 'unicum.gg'
    else:
        folder, stem = DIST / 'mods', mod.mod_id
    pattern = f'{stem}_{args.version}_wot_*.zip'
    archive = args.zip or next(folder.glob(pattern), folder / pattern)
    if not archive.is_file():
        raise SystemExit(f'{archive} is not there; build it first')
    print(f'mod  {mod.key}, hub page {mod_id}')
    session, csrf = credentials()

    client = client_of(archive)
    print(f'archive  {archive.name} ({archive.stat().st_size / 1024:.0f} KB), for client {client}')

    owner = owner_url(mod_id)
    status, body = call(owner, session, csrf, edit_url(mod_id))
    if status != 200:
        raise SystemExit(f'{owner}: HTTP {status}; is the session still good?')
    mod = json.loads(body)
    have = [str(v.get('version')) for v in mod.get('versions') or []]
    print(f'hub      status={mod.get("status")}, versions {", ".join(have) or "none"}')
    if args.version in have:
        raise SystemExit(f'{args.version} is already on the hub')

    client_id = game_version_id(session, csrf, client, mod_id)
    notes = changelog_of(args.version)
    # NO NOTES, NO PUBLICATION. It used to print "(none)" and carry on, and
    # that is how versions reached the hub with nothing a player or a
    # moderator could read. A release whose section is missing from
    # CHANGELOG.md is a mistake upstream, not something to paper over here.
    if not notes.strip():
        raise SystemExit(
            f'{args.version} has no section in CHANGELOG.md, so there are no '
            f'notes to publish. Add "## {args.version}" with what changed, or '
            f'cut the release with tools/release.py, which writes it.')
    prose = as_prose(notes)
    if not prose.strip():
        raise SystemExit(
            f'the section for {args.version} in CHANGELOG.md has no "- " items, '
            f'so nothing can be written to the page changelog.')
    print(f'client   {client} is id {client_id} on the hub')
    print(f'notes    {len(notes)} characters from CHANGELOG.md')

    if not args.send:
        print('\nnothing sent. The version it would add:\n')
        print(json.dumps({'version': args.version,
                          'game_version': {'id': client_id, 'version': client},
                          'change_log': notes[:300] + ('...' if len(notes) > 300 else ''),
                          'is_visible': True}, indent=2, ensure_ascii=False))
        print('\nand the entry it would add to the PAGE changelog:\n')
        print(json.dumps(with_entry(page_changelog(mod), args.version, prose)[0],
                         indent=2, ensure_ascii=False))
        print('\nrun again with --send to add it.')
        return

    body, content_type = multipart(archive)
    status, raw = call(UPLOAD, session, csrf, edit_url(mod_id), 'POST', body, content_type)
    if status not in (200, 201):
        raise SystemExit(f'{UPLOAD}: HTTP {status}\n{raw[:400].decode("utf-8", "replace")}')
    uploaded = json.loads(raw)
    print(f'uploaded id={uploaded["id"]} as {uploaded.get("source_original_name")}')

    # One POST creates the version. The fields are the ones the edit page
    # sends, and `mod` is in the body rather than the path.
    created = {
        'mod': mod_id,
        'game_version': client_id,
        'version': args.version,
        'is_visible': True,
        'change_log': notes,
        'temporary_version_file': uploaded['id'],
        'temporary_version_file_access_token': uploaded['access_token'],
    }
    status, raw = call(VERSIONS, session, csrf, edit_url(mod_id), 'POST',
                       json.dumps(created).encode('utf-8'), 'application/json')
    if status not in (200, 201):
        raise SystemExit(f'{VERSIONS}: HTTP {status}' + chr(10) + raw[:600].decode("utf-8", "replace"))
    version = json.loads(raw)
    print(f'created  version id={version["id"]}, status={version.get("status")}')

    # The hub's own form posts the notes nowhere: it creates the version and
    # leaves `change_log` empty, so 0.4.1 went to review without any. The
    # create here does send them, and this checks rather than trusts: if they
    # did not stick, the instance takes them.
    if notes and not (version.get('change_log') or '').strip():
        instance = f'{VERSIONS}{version["id"]}/'
        status, raw = call(instance, session, csrf, edit_url(mod_id), 'PATCH',
                           json.dumps({'change_log': notes}).encode('utf-8'),
                           'application/json')
        if status not in (200, 202):
            raise SystemExit(f'{instance}: HTTP {status}' + chr(10) + raw[:400].decode("utf-8", "replace"))
        print('notes    attached separately')

    # THE PAGE'S OWN CHANGELOG, which adding a version does not touch. See
    # `page_changelog`: this is the list players read, and it is the half that
    # kept being forgotten.
    put_page_changelog(mod_id, session, csrf,
                       with_entry(page_changelog(mod), args.version, prose))
    status, raw = call(owner, session, csrf, edit_url(mod_id))
    if status != 200:
        raise SystemExit(f'{owner}: HTTP {status} while checking the page changelog')
    listed = page_changelog(json.loads(raw))
    if not any(str(e.get('version') or '') == args.version for e in listed):
        raise SystemExit(
            f'the page changelog still does not list {args.version} after writing '
            f'it. Nothing else was undone; run again once the hub answers.')
    print(f'page     changelog now lists {args.version} '
          f'({len(listed)} entr{"y" if len(listed) == 1 else "ies"})')

    print(f'sent     {args.version} for client {client}; Wargaming reviews it before it appears')


if __name__ == '__main__':
    sys.exit(main())
