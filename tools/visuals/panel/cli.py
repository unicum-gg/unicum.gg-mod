# -*- coding: utf-8 -*-
"""The command line: draw both teams of every screen and write the page."""
from __future__ import absolute_import

import optparse
import os
import shutil
import tempfile

import board
import board_env

from panel.layout import SURFACES, surface
from panel.roster import roster


def main(argv=None):
    import panel_page
    parser = optparse.OptionParser(usage='%prog --game DIR [--out FILE]')
    parser.add_option('--game', default='C:/Games/World_of_Tanks_EU')
    parser.add_option('--out', default=os.path.join(board_env.ROOT, 'build',
                                                    'visuals', 'panel.html'))
    options, _ = parser.parse_args(argv)
    scratch = tempfile.mkdtemp(prefix='unicum-panel-')
    try:
        model = board.model(options.game, scratch)
        players = roster(11)
        screens = [(title, where, what, header,
                    surface(model, players, sides[0], sides[1], header))
                   for title, where, sides, header, what in SURFACES]
        html = panel_page.page(model, screens)
        directory = os.path.dirname(options.out)
        if directory and not os.path.isdir(directory):
            os.makedirs(directory)
        with open(options.out, 'wb') as handle:
            handle.write(html.encode('utf-8'))
        for title, _, _, _, sides in screens:
            print('%-22s allies %s, enemies %s, columns %d and %d px'
                  % (title,
                     'right of the icon' if sides[0]['ally'] else 'left of it',
                     'right of the icon' if sides[1]['ally'] else 'left of it',
                     sides[0]['column'], sides[1]['column']))
        print(options.out)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return 0
