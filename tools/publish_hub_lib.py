# -*- coding: utf-8 -*-
from __future__ import absolute_import, annotations

import mimetypes
import re
import uuid
from pathlib import Path

# Self-contained helpers split out of publish_hub.py to keep each file under
# 400 lines. Nothing here touches a session, `call`, or any publish_hub
# constant, so publish_hub imports these back without a cycle. Pure move:
# the tool behaves and is invoked exactly as before.


def multipart(path: Path) -> tuple[bytes, str]:
    """The archive as one `source` field, the way the edit page sends it."""
    boundary = f'----unicum{uuid.uuid4().hex}'
    kind = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
    head = (f'--{boundary}\r\n'
            f'Content-Disposition: form-data; name="source"; filename="{path.name}"\r\n'
            f'Content-Type: {kind}\r\n\r\n').encode('utf-8')
    tail = f'\r\n--{boundary}--\r\n'.encode('utf-8')
    return head + path.read_bytes() + tail, f'multipart/form-data; boundary={boundary}'


def client_of(zip_path: Path) -> str:
    """The client version the zip targets, from the folder it unpacks into."""
    import zipfile
    with zipfile.ZipFile(zip_path) as archive:
        for name in archive.namelist():
            found = re.match(r'^mods/([0-9][0-9.]*)/', name)
            if found:
                return found.group(1)
    raise SystemExit(f'no mods/<version>/ inside {zip_path}')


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
