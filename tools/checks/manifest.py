# -*- coding: utf-8 -*-
"""A mod's settings identity comes from its manifest, not re-hardcoded.

A mod used to spell its linkage out twice -- `mod_id` in `mod.json` and
`LINKAGE = 'gg.unicum.<key>'` in `settings.py` -- so the two could drift. Now
`settings.py` reads `mod.json` (`manifest.beside(__file__)`): the manifest is
the one source. This keeps it that way, by refusing a settings module that
re-hardcodes an id the manifest already carries, and a manifest missing the
fields the settings section needs.

Read off the source, like `boundaries.py`: what it guards is that two files
agree, which running one of them cannot show.
"""
from __future__ import absolute_import

import io
import json
import os

import mods

from checks.common import check, REPO


def check_settings_identity_comes_from_the_manifest():
    for key in mods.MODS:
        folder = os.path.join(REPO, 'src', 'unicum', key)
        settings = os.path.join(folder, 'settings.py')
        if not os.path.isfile(settings):
            continue  # not every mod has a settings section (the core, restyle)

        manifest = json.load(io.open(os.path.join(folder, 'mod.json'), encoding='utf-8'))
        check('%s manifest carries the mod_id its settings link by' % key,
              bool(manifest.get('mod_id')))
        check('%s manifest carries the label its settings title wears' % key,
              bool(manifest.get('label')))

        source = io.open(settings, encoding='utf-8').read()
        check('%s settings reads its identity from the manifest' % key,
              'manifest.beside(__file__)' in source)
        # Positive, not "no hardcode": the manifest-reading line IS the absence
        # of a hardcode, and a negative "no 'unicum.gg ['" would snag the very
        # line that builds the title from the label.
        check('%s settings links by the manifest mod_id' % key,
              "LINKAGE = _MANIFEST['mod_id']" in source)
        check('%s settings builds its title from the manifest label' % key,
              "TITLE = u'unicum.gg [%s]' % _MANIFEST['label']" in source)
