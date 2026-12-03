"""Pull the modern interface's own textures out of the installed client.

Every drawing here is composited from the client's own bitmaps rather than
invented, so `reference/ui_kit/` is the input the whole build rests on. It was
filled by hand, and `kit.load` told anyone who tried to rebuild it to "extract
the ui_kit first" without saying how. This is the how.

    python dev/redesign/extract_kit.py          report what is missing
    python dev/redesign/extract_kit.py --write  and write it

IT TAKES WHAT IS ASKED FOR, NOT THE TREE. The client ships 154 textures under
`gui/maps/icons/ui_kit/` and the drawings here use about half of them; the rest
are vehicle class icons, discount badges and date glyphs that no window frame
is made of. So the list comes from the source: every `kit.load('...')` in the
generators is read out of them, and exactly those files are extracted. Add a
`kit.load` and the texture follows on the next run; stop using one and it stops
being pulled in.

THE NAMES ARE FLATTENED, and that is `kit.load`'s convention rather than a
shortcut: `gui/maps/icons/ui_kit/common/secondary_background.png` is read as
`common__secondary_background.png`. One directory, one glance, and a name that
still says where the client keeps it. Unflattening is the inverse, every `__`
back to a slash.

WHY THERE IS AN OUTSIDE LIST. The kit is not all of it. A popover's surface
and its frame live under `gui/maps/icons/ui/popover/`, outside `ui_kit`,
because they predate it, and a context menu is a popover. Those are named here
one by one rather than found by searching, so a file arriving in `reference/`
always has a reason someone wrote down.
"""
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(HERE, 'reference', 'ui_kit')
GAME = os.environ.get('WOT_DIR') or r'C:\Games\World_of_Tanks_EU'
PACKAGES = os.path.join(GAME, 'res', 'packages')

TREE = 'gui/maps/icons/ui_kit/'

#: Textures a drawing asks for that are not under `ui_kit`, by the flattened
#: name `kit.load` uses.
OUTSIDE = {
    # .Popover_decoration's background and .Popover_border's border-image.
    'popover__background.png': 'gui/maps/icons/ui/popover/background.png',
    'popover__border.png': 'gui/maps/icons/ui/popover/border.png',
}

#: `kit.load('name')` and the bare `load('name')` draw_window.py uses.
_ASKED = re.compile(r"\b(?:kit\.)?load\(\s*'([^']+\.png)'")


def asked():
    """Every texture the generators load, and which file asks for it."""
    wanted = {}
    for name in sorted(os.listdir(HERE)):
        if not name.endswith('.py') or name == os.path.basename(__file__):
            continue
        with open(os.path.join(HERE, name), 'rb') as handle:
            text = handle.read().decode('utf-8', 'replace')
        for found in _ASKED.findall(text):
            wanted.setdefault(found, []).append(name)
    return wanted


def source(flat):
    """Where in the client a flattened name comes from."""
    if flat in OUTSIDE:
        return OUTSIDE[flat]
    return TREE + flat.replace('__', '/')


def main():
    write = '--write' in sys.argv
    if not os.path.isdir(PACKAGES):
        raise SystemExit('no %s: set WOT_DIR to the client' % PACKAGES)

    wanted = asked()
    if not wanted:
        raise SystemExit('no kit.load() call found beside this file, which '
                         'cannot be right: the pattern has drifted')

    #: Where each wanted path actually is. First package wins, and a path in
    #: two packages is reported rather than silently resolved, because two
    #: copies with different bytes is worth knowing before a drawing is built
    #: on one of them.
    inside = dict((source(flat), flat) for flat in wanted)
    where = {}
    for name in sorted(os.listdir(PACKAGES)):
        if not name.startswith('gui-part') or not name.endswith('.pkg'):
            continue
        path = os.path.join(PACKAGES, name)
        with zipfile.ZipFile(path) as z:
            for member in z.namelist():
                if member not in inside:
                    continue
                flat = inside[member]
                if flat in where:
                    print('  %-50s also in %s' % (flat, name))
                    continue
                where[flat] = (path, member)

    missing = sorted(set(wanted) - set(where))
    if missing:
        for flat in missing:
            print('  NOT IN THE CLIENT  %-44s asked for by %s'
                  % (flat, ', '.join(wanted[flat])))
        raise SystemExit('%d texture(s) the generators load are not at the path '
                         'they are expected at; the client has moved them'
                         % len(missing))

    absent = [flat for flat in sorted(where)
              if not os.path.isfile(os.path.join(KIT, flat))]
    print('  %d textures loaded by the generators, %d not in reference/ui_kit'
          % (len(where), len(absent)))
    if not write:
        for flat in absent:
            print('    %-50s %s' % (flat, ', '.join(wanted[flat])))
        if absent:
            print('  pass --write to extract them')
        return

    if not os.path.isdir(KIT):
        os.makedirs(KIT)
    written = 0
    for flat in sorted(where):
        path, member = where[flat]
        with zipfile.ZipFile(path) as z:
            data = z.read(member)
        target = os.path.join(KIT, flat)
        if os.path.isfile(target) and open(target, 'rb').read() == data:
            continue
        with open(target, 'wb') as handle:
            handle.write(data)
        print('    %-50s %d bytes' % (flat, len(data)))
        written += 1
    print('  %d written, reference/ui_kit is %d files'
          % (written, len(os.listdir(KIT))))


if __name__ == '__main__':
    main()
