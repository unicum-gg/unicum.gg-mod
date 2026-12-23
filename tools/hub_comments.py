"""Read the comments of a wgmods page, and answer one.

    python tools/hub_comments.py --mod 8266
    python tools/hub_comments.py --mod 8266 --reply-to 12345 --body-file reply.md

Runs on Python 3. Needs a logged-in session, the same two cookies
`publish_hub.py` wants and for the same reason: the hub has no API key.

WHY THIS EXISTS

Moderation talks here and nowhere else. A submission held back leaves no
trace in any status the API serves -- MOD STATUS on the edit page keeps
saying what it said before, the version list keeps showing the version as
pending -- and the only thing that says WHY is a comment on the page, often
asking for a change before the version can be approved. Measured on the pack
page: a release sat unapproved for days with every status reading normally.

So this reads them. It does not write one by itself: a reply on a public page
is text the owner publishes under their own name, and `--reply-to` takes a
file they wrote rather than a string this tool composed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from publish_hub import BASE, call, credentials  # noqa: E402


def comments(mod_id: int, session: str, csrf: str) -> list[dict]:
    """Every comment on one page, oldest first."""
    status, payload = call(f'{BASE}/api/comments/?mod={mod_id}', session, csrf,
                           referer=f'{BASE}/{mod_id}/')
    if status != 200:
        raise SystemExit(f'the hub answered {status}: {payload[:200].decode("utf-8", "replace")}')
    try:
        body = json.loads(payload)
    except ValueError:
        raise SystemExit('the hub answered something that is not JSON; the session has probably expired')
    found = body.get('results') if isinstance(body, dict) else body
    return sorted(found or [], key=lambda one: one.get('created_at') or '')


def show(found: list[dict]) -> None:
    for one in found:
        who = (one.get('author_name') or (one.get('user') or {}).get('name')
               or one.get('user_name') or '?')
        staff = one.get('is_staff') or (one.get('user') or {}).get('is_staff')
        print('#%s  %s%s  %s' % (one.get('id'), who, '  [staff]' if staff else '',
                                one.get('created_at', '')))
        text = (one.get('content') or one.get('text') or one.get('body') or '').strip()
        for line in text.splitlines():
            print('    %s' % line)
        if one.get('parent'):
            print('    (in reply to #%s)' % one['parent'])
        print()


def reply(mod_id: int, parent: int | None, text: str, session: str, csrf: str) -> None:
    body = {'mod': mod_id, 'content': text}
    if parent:
        body['parent'] = parent
    status, payload = call(f'{BASE}/api/comments/', session, csrf,
                           referer=f'{BASE}/{mod_id}/', method='POST',
                           body=json.dumps(body).encode('utf-8'),
                           content_type='application/json')
    if status not in (200, 201):
        raise SystemExit(f'the hub refused the reply ({status}): '
                         f'{payload[:300].decode("utf-8", "replace")}')
    print('posted comment #%s' % json.loads(payload).get('id'))


def main() -> int:
    parser = argparse.ArgumentParser(usage='%(prog)s --mod ID [--reply-to N --body-file FILE]')
    parser.add_argument('--mod', type=int, required=True, help='the hub page id')
    parser.add_argument('--reply-to', type=int, help='the comment id to answer')
    parser.add_argument('--body-file', type=Path,
                        help='the reply, as the owner wrote it')
    args = parser.parse_args()
    session, csrf = credentials()
    if args.body_file:
        text = args.body_file.read_text(encoding='utf-8').strip()
        if not text:
            raise SystemExit('the reply file is empty')
        reply(args.mod, args.reply_to, text, session, csrf)
        return 0
    if args.reply_to:
        raise SystemExit('--reply-to needs --body-file: this tool does not write the text')
    show(comments(args.mod, session, csrf))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
