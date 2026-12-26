"""The hub pages' text, kept in the repo and compared against what is live.

Each mod in `mods.py` names the wgmods page it is published on, and
carries that page's text beside its code as `README.md` and `README.<lang>.md`.
This renders those files to the hub's HTML (`hub_text.py`) and either compares
them with the live page or writes them to it.

    python tools/hub_pages.py --check     # read-only, no credentials, CI runs this
    python tools/hub_pages.py --pull      # seed the READMEs from the live pages
    python tools/hub_pages.py --send      # write them to the hub (needs a session)

WHY THE WORK IS SPLIT THAT WAY. Reading the hub needs nothing but a header, so
the drift check runs in CI on every push with no secret at all. Writing needs a
Wargaming session, which lasts hours and so can never live in a CI secret
([[wgmods-session-is-short]] in the notes, and the same split as
`publish_hub.py`). So CI can always TELL you the page has drifted, and only a
person at a logged-in machine can fix it. That is the most this hub allows, and
it is enough: the failure this prevents is not "the text is briefly stale", it
is "nobody noticed for three client versions".

A mod still IN DEVELOPMENT has no page here at all, and asking for one by name
is answered with that reason rather than "no page yet": `mods.py` refuses to
let an unfinished mod carry a hub id, so no amount of waiting makes a page
appear -- shipping it is what does. Without `--mod` they are simply left out of
the list, which is deliberate too: this check already prints four lines about
pages the hub does not serve publicly, and a fifth about a mod no player can
install would push a genuine drift further down the screen.

`{client}` in a README is replaced by the client version of the newest
PUBLISHED version on that page, so the install guide describes the file the
page actually serves rather than a number somebody typed once. That is the
exact drift this was written for: 7928's guide still told players the mod lands
in `mods/2.4.0.1/` long after the client had moved twice.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import hub_text  # noqa: E402
import mods  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
BASE = 'https://wgmods.net'

#: The three fields a page holds per language, in the order a README writes them.
FIELDS = ('title', 'description', 'installation_guide')


def call(url, method='GET', body=None, session=None, csrf=None, referer=None):
    """One hub call. Reads need only the header; writes need the cookies."""
    request = urllib.request.Request(url, data=body, method=method)
    # Without this the hub answers 404 to every /api/ path, which is how its
    # API gets mistaken for absent. Measured twice, a week apart.
    request.add_header('X-Requested-With', 'XMLHttpRequest')
    if body is not None:
        request.add_header('Content-Type', 'application/json')
    if session:
        request.add_header('Cookie', 'sessionid=%s; csrftoken=%s' % (session, csrf))
        request.add_header('X-CSRFToken', csrf)
    # A write without it is refused "CSRF Failed: Referer checking failed", the
    # same check `publish_hub.py` already feeds: the hub reads the Referer to
    # confirm the write came from one of its own pages, so it names the mod's
    # own edit page. A read does not carry it and does not need it.
    if referer:
        request.add_header('Referer', referer)
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            return answer.status, answer.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def readmes(mod):
    """Every README of one mod, by language code: {'en': Path, 'ru': Path}."""
    folder = REPO / mods.SRC / 'unicum' / ('core' if mod.key == 'core' else mod.key)
    found = {}
    if (folder / 'README.md').is_file():
        found['en'] = folder / 'README.md'
    for path in sorted(folder.glob('README.*.md')):
        found[path.name.split('.')[1]] = path
    return folder, found


def live(mod_id):
    """(page, status). The page as it stands, or None with the status why not.

    The status matters, and conflating the two is how this check becomes
    useless. A 404 means the page is GONE, which is the single worst thing that
    can happen to it and exactly what happened to 7928 for weeks: that must
    fail loudly. Anything else -- a timeout, a 502, the hub being down for
    maintenance -- is the network, not our repo, and must not redden a build
    that has nothing to do with it.
    """
    try:
        status, raw = call('%s/api/mods/%s/' % (BASE, mod_id))
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        return None, 'unreachable (%s)' % error
    if status != 200:
        return None, status
    return json.loads(raw), status


def client_of(page):
    """The client version the page's newest PUBLISHED version installs into.

    Not the newest version outright: a version in review is not what the page
    serves, and a guide that describes an unapproved file tells players to
    expect a folder they will not get.
    """
    versions = page.get('versions') or []
    published = [v for v in versions if v.get('status') == 1]
    # A page that has nothing approved yet still has to render: a draft being
    # written, or a new mod whose first version is in review. Then the
    # newest version of any status is the file it will serve, and saying so is
    # better than refusing to render the page at all. A page with no version
    # whatsoever has nothing to install and `rendered` says so.
    newest = max(published or versions, key=lambda v: v.get('created_at') or '', default=None)
    if newest is None:
        return None
    game = newest.get('game_version')
    return game.get('version') if isinstance(game, dict) else game


def rendered(path, client):
    """One README as the three HTML fields the hub stores."""
    text = path.read_text(encoding='utf-8')
    if client:
        text = text.replace('{client}', client)
    elif '{client}' in text:
        raise hub_text.Refused(
            '%s uses {client} but the page has no published version to take it from' % path.name)
    title, description, guide = hub_text.split(text)
    return {'title': title,
            'description': hub_text.render(description),
            'installation_guide': hub_text.render(guide) if guide.strip() else ''}


def pull(mod, page):
    """Write the live page into READMEs. The text is the author's; this only
    moves it somewhere it can be reviewed, diffed and restored."""
    folder, _ = readmes(mod)
    folder.mkdir(parents=True, exist_ok=True)
    client = client_of(page)
    written = []
    for entry in page.get('localizations', []):
        code = entry['lang']['code'] if isinstance(entry.get('lang'), dict) else entry.get('lang')
        markdown = hub_text.compose(entry.get('title') or '',
                                    hub_text.parse(entry.get('description') or ''),
                                    hub_text.parse(entry.get('installation_guide') or ''))
        # The guide names a client version; keep it a placeholder so it cannot
        # go stale again the moment the client moves.
        if client:
            markdown = markdown.replace('mods/%s/' % client, 'mods/{client}/')
        path = folder / ('README.md' if code == 'en' else 'README.%s.md' % code)
        path.write_text(markdown, encoding='utf-8', newline='\n')
        written.append((code, path, len(markdown)))
    return written


def compare(mod, page):
    """Every difference between the READMEs and the live page."""
    _folder, files = readmes(mod)
    client = client_of(page)
    by_lang = {}
    for entry in page.get('localizations', []):
        code = entry['lang']['code'] if isinstance(entry.get('lang'), dict) else entry.get('lang')
        by_lang[code] = entry
    drift = []
    for code, path in sorted(files.items()):
        if code not in by_lang:
            drift.append((code, 'page', 'the hub has no %s localisation for this page' % code))
            continue
        ours = rendered(path, client)
        theirs = by_lang[code]
        for field in FIELDS:
            if ours[field] != (theirs.get(field) or ''):
                drift.append((code, field, _first_difference(theirs.get(field) or '', ours[field])))
    for code in sorted(set(by_lang) - set(files)):
        drift.append((code, 'readme', 'the hub has %s but no README.%s.md holds it' % (code, code)))
    return drift


def _first_difference(live_text, ours):
    """Where two renderings part company, with enough either side to read."""
    for i, (a, b) in enumerate(zip(live_text, ours)):
        if a != b:
            return ('at %d\n       live: ...%s...\n       ours: ...%s...'
                    % (i, live_text[max(0, i - 50):i + 50], ours[max(0, i - 50):i + 50]))
    if len(live_text) == len(ours):
        return 'identical (should not be reported)'
    longer, which = (ours, 'ours') if len(ours) > len(live_text) else (live_text, 'live')
    return ('%s is longer by %d\n       extra: ...%s'
            % (which, abs(len(ours) - len(live_text)), longer[min(len(ours), len(live_text)):][:100]))


def send(mod, page, session, csrf):
    """Write the READMEs to the page, then read it back and prove it took.

    Read-modify-write on the whole `localizations` array, and PATCH rather than
    PUT: PUT also requires `status`, which is the mod's publication state, and
    a release script has no business sending that. Every key the hub returned
    is echoed back untouched, so a field this does not model cannot be dropped.
    """
    _folder, files = readmes(mod)
    client = client_of(page)
    referer = '%s/%s/edit/' % (BASE, mod.hub)
    status, raw = call('%s/api/mods/%s/owner/' % (BASE, mod.hub), session=session, csrf=csrf,
                       referer=referer)
    if status != 200:
        raise SystemExit('owner view: HTTP %d. Log in again on wgmods.net.' % status)
    owner = json.loads(raw)
    touched, payload = [], []
    for entry in owner.get('localizations') or []:
        lang = entry.get('lang')
        code = lang['code'] if isinstance(lang, dict) else lang
        # READ gives `lang` as {id, code, title}; WRITE wants the id alone.
        # Echoing back what the read returned is refused outright:
        #   400 {"localizations": [{"lang": ["Incorrect type. Expected pk
        #   value, received dict."]}]}
        # Measured on 2026-12-02. Every language is sent, not only the changed
        # ones, because this is a PATCH of the whole array: a localisation left
        # out of it is a localisation deleted.
        kept = {'lang': lang['id'] if isinstance(lang, dict) else lang,
                'title': entry.get('title') or '',
                'description': entry.get('description') or '',
                'installation_guide': entry.get('installation_guide') or ''}
        if code in files:
            ours = rendered(files[code], client)
            if any(kept[f] != ours[f] for f in FIELDS):
                touched.append(code)
            kept.update(ours)
        payload.append(kept)
    if not touched:
        return []
    body = json.dumps({'localizations': payload}).encode('utf-8')
    status, raw = call('%s/api/mods/%s/' % (BASE, mod.hub), 'PATCH', body, session, csrf,
                       referer=referer)
    if status not in (200, 202):
        raise SystemExit('PATCH: HTTP %d\n%s' % (status, raw[:500].decode('utf-8', 'replace')))
    # Checked rather than trusted: this hub has form for accepting a write and
    # keeping none of it (the change log does exactly that, see publish_hub.py).
    after, _status = live(mod.hub)
    if after is None or compare(mod, after):
        raise SystemExit('the hub answered %d but the page did not change. '
                         'Run --check to see what it kept.' % status)
    return touched


def main():
    # Half of this text is Russian, and a Windows console is cp1252: without
    # this, reporting a drift in the ru page dies in the print rather than in
    # anything to do with the hub. CI's Linux runner never sees it, which is
    # exactly how it would have reached him and nobody else.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')

    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument('--check', action='store_true', help='compare, change nothing, fail on drift')
    what.add_argument('--pull', action='store_true', help='write the live pages into the READMEs')
    what.add_argument('--send', action='store_true', help='write the READMEs to the hub')
    parser.add_argument('--mod', help='one mod key, default every published one')
    args = parser.parse_args()

    # Asked for by name, a mod in development gets the true reason instead of
    # the generic line below. The two are not the same answer: "no page yet"
    # invites someone to go and make one, and `mods.py` refuses to let an
    # unfinished mod have one at all. Answered first, before the list is built,
    # because once it is built this mod is simply absent from it.
    if args.mod in mods.MODS and not mods.ships(args.mod):
        print('%-11s in development, so it has no page: nothing to compare, '
              'nothing to pull, nothing to send until it ships' % args.mod)
        return 0

    # Two different facts, and this means both of them: `ships` is "a player
    # can install it", `hub` is "there is a page to compare it against".
    # `mods.py` keeps the two in step -- it asserts that a mod in development
    # carries no page -- so the first test changes nothing measurable today. It
    # is written anyway, because the day they can differ this already reads the
    # fact it meant rather than the one that happened to imply it.
    wanted = [p for p in mods.MODS.values()
              if mods.ships(p.key) and p.hub and (args.mod is None or p.key == args.mod)]
    if not wanted:
        print('no mod has a hub page yet' if args.mod is None
              else 'no mod %r with a hub page' % args.mod)
        return 0

    session = csrf = None
    if args.send:
        session = os.environ.get('WGMODS_SESSIONID', '').strip()
        csrf = os.environ.get('WGMODS_CSRFTOKEN', '').strip()
        if not session or not csrf:
            raise SystemExit(
                'WGMODS_SESSIONID and WGMODS_CSRFTOKEN are needed to write.\n'
                'They are the cookies of a logged-in wgmods.net, and they last hours:\n'
                'read csrftoken from document.cookie, sessionid from the browser\'s\n'
                'storage panel. Nothing else here needs them.')

    drifted = 0
    for mod in wanted:
        page, status = live(mod.hub)
        if page is None:
            # 404 is ambiguous without a session and must be reported as such.
            # The hub serves a DRAFT to nobody, so a page being written answers
            # 404 to this check exactly as a page taken down does. Measured on
            # 8264 the minute it was created. Guessing either way is worse than
            # saying which two things it could be: calling a draft "gone" would
            # make the check cry wolf until the page is approved, and crying
            # wolf is how a check gets switched off.
            print('%-11s hub %s is not served publicly: it is a draft being '
                  'written, or it has been taken down. Nothing to compare.'
                  % (mod.key, mod.hub)
                  if status == 404 else
                  '%-11s hub %s unreachable (%s); not a drift, skipped'
                  % (mod.key, mod.hub, status))
            continue
        client = client_of(page)
        print('%-11s hub %s, client %s' % (mod.key, mod.hub, client or 'none published'))

        if args.pull:
            for code, path, size in pull(mod, page):
                print('   wrote %-24s %s (%d characters)' % (path.name, code, size))
            continue

        if args.send:
            touched = send(mod, page, session, csrf)
            print('   %s' % ('sent and verified: %s' % ', '.join(touched) if touched
                             else 'already identical, nothing sent'))
            continue

        drift = compare(mod, page)
        if not drift:
            print('   ok   the page matches its READMEs')
            continue
        drifted += 1
        for code, field, detail in drift:
            print('   DRIFT %s %s: %s' % (code, field, detail))

    if args.check and drifted:
        print('\nThe hub pages no longer match the repo. Either the READMEs changed and the\n'
              'pages were never updated, or someone edited a page in the web form.\n'
              'Look at the differences above, then: python tools/hub_pages.py --send')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
