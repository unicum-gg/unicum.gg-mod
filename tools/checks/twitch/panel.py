# -*- coding: utf-8 -*-
"""The garage panel: its state, its dragged place and size, the channel label,
and the decor it borrows from the hangar card rather than painting itself."""
from __future__ import absolute_import

from checks.common import check


def check_twitch_panel():
    from unicum.twitch.protocol import Message
    from unicum.twitch.garage import state

    class Settings(object):
        """The twitch settings as validate() makes them, with a few set here.

        Built from the defaults rather than written out, because state() reads
        them by name: a dict written by hand went stale the first time a key
        was added to the settings, and took the suite down with a KeyError
        instead of failing a check.
        """

        def __getitem__(self, key):
            from unicum.twitch.settings import SECTION as twitch_section
            if key == 'enabled':
                return True
            return dict(twitch_section.validate({})['twitch'], garageCollapsed=True,
                        garagePosition=None, garageSize=[400, 300], panelText='large')

    class Chat(object):
        channel = 'license__'
        joined = True
        history = [Message('Viewer', '#FF0000', u'gg', ('moderator/1',), 'viewer'),
                   Message('license__', None, u'thanks', (), 'license__')]

        def badge_sources(self, badges):
            return ['gui/maps/icons/unicum/twitch/badges/global.%s.png' % key.replace('/', '.') for key in badges]

    class Link(object):
        secret = None

    data = state(Settings(), Chat(), Link(), 'img://gui/maps/icons/unicum/twitch.png')
    check('the garage panel gets the chat with its badges as images, and the player own lines marked',
          data['messages'][0]['badges'] == ['img://gui/maps/icons/unicum/twitch/badges/global.moderator.1.png']
          and not data['messages'][0]['own'] and data['messages'][1]['own']
          and data['collapsed'] and not data['linked'] and data['channel'] == 'license__')
    check('the panel is told whether the chat is joined', data['joined'])
    check('and how big to draw the chat, which the panel turns into a class',
          data['textSize'] == 'large')
    check('the panel is told how large the player made it', data['size'] == [400, 300])


def check_panel_position():
    from unicum.core.settings import validate
    from unicum.twitch.garage import parse_position
    from unicum.twitch.settings import SECTION as twitch_section
    sections = (twitch_section,)

    check('a dragged panel position is read in rem, and anything else puts it back in its place',
          parse_position('1200.4,310') == [1200, 310] and parse_position('') is None
          and parse_position('a,b') is None and parse_position(None) is None)
    check('the panel position survives the settings file, and a bad one is dropped',
          validate({'twitch': {'garagePosition': [40, 50]}}, sections)['twitch']['garagePosition'] == [40, 50]
          and validate({'twitch': {'garagePosition': 'left'}}, sections)['twitch']['garagePosition'] is None)


def check_panel_size():
    from unicum.core.settings import validate
    from unicum.twitch.garage import parse_size
    from unicum.twitch.settings import MAX_PANEL, MIN_PANEL, SECTION as twitch_section
    sections = (twitch_section,)

    check('a panel dragged by its corner is read in rem, and anything else puts its size back',
          parse_size('400.6,301') == [401, 301] and parse_size('') is None
          and parse_size('wide,tall') is None and parse_size(None) is None)
    check('a size is held between what a chat needs and what a screen holds',
          parse_size('10,10') == list(MIN_PANEL) and parse_size('9000,9000') == list(MAX_PANEL))
    check('the panel size survives the settings file, and a bad one is dropped',
          validate({'twitch': {'garageSize': [400, 300]}}, sections)['twitch']['garageSize'] == [400, 300]
          and validate({'twitch': {'garageSize': 'large'}}, sections)['twitch']['garageSize'] is None)


def check_channel_label():
    from unicum.twitch.settings import channel_label

    check('the Twitch section names the channel followed, and says when writing needs Connect',
          channel_label(u'license__', True) == u'Channel: license__'
          and channel_label(u'license__', False) == u'Channel: license__ (Connect to write in it)'
          and channel_label(u'', False) == u'Channel: not linked')


def check_borrowed_decor():
    """The account card and the Twitch panel are drawn by the hangar.

    Painted by us they were both wrong, and in the same way: a fill and a
    border read off `background-color`, which is not where a hangar card keeps
    either. A card's fill is a border-image of the ui_kit's noise, and its
    hover moves three layers at once. So both wear the hangar's own classes and
    the values stay the client's. Those class names carry a per-build hash,
    which is why none of them may be written down in our own files.
    """
    import os
    import re
    from checks.common import REPO

    # One file from each mod: the card is the core's and the panel is
    # Twitch's, and they wear the same borrowed hangar classes.
    def read(mod, name):
        with open(os.path.join(REPO, 'src', 'unicum', mod, 'web', 'hangar', name)) as handle:
            return handle.read()

    card_js, card_css = read('core', 'account_card.js'), read('core', 'account_card.css')
    panel_js = read('twitch', 'twitch_panel.js')
    # The panel sheet is two files now (twitch_panel.css + its .list half,
    # split for the 400-line limit); read them as the one sheet they compose
    # into, so the client-class guard sees every rule.
    panel_css = read('twitch', 'twitch_panel.css') + read('twitch', 'twitch_panel.list.css')

    # A hashed class name, as opposed to the documenting comments, which spell
    # the hash `<h>`, and to the stable halves the code looks the classes up by.
    hashed = re.compile(r'(?:Card|QuestCard)_[A-Za-z_]*[0-9a-f]{6,}\b')

    def written_down(text, css):
        bare = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
        if not css:
            bare = re.sub(r'//[^\n]*', '', bare)
        return hashed.findall(bare)

    for name, text, css in (('account_card.css', card_css, True),
                            ('account_card.js', card_js, False),
                            ('twitch_panel.css', panel_css, True),
                            ('twitch_panel.js', panel_js, False)):
        check('%s names no class of the client\'s, which would last one build' % name,
              not written_down(text, css))

    # What they look up instead, each the half of a class name that survives a
    # build: the card takes all three layers and the two classes the hover
    # hangs off, the panel takes the one layer that draws a card at rest.
    for needle in ('hoverBg', 'Card_border_', 'Card_borderHelper_', 'Card_card__enabled_'):
        check('the card finds the decor by "%s"' % needle, needle in card_js)
    check('the panel takes the layer that draws a card at rest',
          'Card_borderHelper_' in panel_js and 'Card_borderHelper_' in panel_css)
    # A chat panel is not a button, and the hangar lights a card up because a
    # card opens something.
    check('and not the hover a card has', 'Card_card__enabled_' not in panel_js)

    # A mission card's edge at rest is this one layer: the Card_border_ beside
    # it is transparent until the pointer arrives and the veil is at 0. So the
    # panel wears the same border as the card only by writing no strength of
    # its own and taking the client's, whatever a build changes it to. Every
    # value tried here instead -- a widget's full strength, the .45 the client
    # gives a card under the pointer -- read as a lighter edge than the card's,
    # because that is exactly what it was.
    layer_rule = panel_css.split('[class*="Card_borderHelper_"]')[-1].split('}')[0]
    # Without the comments: the one above says the word out loud.
    layer_decls = re.sub(r'/\*.*?\*/', '', layer_rule, flags=re.S)
    check("the panel writes no strength of its own, so its border is the card's",
          'opacity' not in layer_decls)
    check('and pins it over its border rather than inside it', '-1rem' in layer_rule)

    # The panel's border holds its box: the list's height is the panel's less
    # the header, the footer and those two rems, so the border stays declared
    # and the fallback only colours it in.
    check('the panel keeps its border declared and transparent',
          'border: 1rem solid rgba(255, 255, 255, 0)' in panel_css)
    check('and the fallback colours it rather than adding one',
          'border-color:' in panel_css.split('__plain')[-1])

    # render rewrites className outright, so a class merely added to the node
    # is dropped by the next render, and the next chat message to arrive is a
    # render. That is what left the chat window with no edge at all: its
    # fallback class was wiped on the first draw, and the border underneath is
    # declared transparent, so nothing was left to see.
    composed = panel_js.split('root.className = "UnicumTwitchPanel"')[-1].split(';')[0]
    check('the panel composes its edge class into every render',
          'state.decor.base' in composed and 'UnicumTwitchPanel__plain' in composed)
    # The window has an edge of its own and needs no fallback fill behind it.
    check('and leaves the fallback to the garage, which is the only place it fits',
          'windowed ? ""' in composed)

    # The window can borrow nothing: no card to read a class off, and
    # TwitchWindow.html links no stylesheet to hold the rule. So it grafts the
    # layer and carries the texture, and these are the only values in the mod
    # copied from the hangar's sheet rather than taken from it.
    noise_rule = panel_css.split('.UnicumTwitchPanel_noise {')[-1].split('}')[0]
    check('the window grafts its own noise layer, at the client values',
          'UnicumTwitchPanel_noise' in panel_js and 'PANEL_ICONS.card_noise' in panel_js
          and '1/1rem repeat' in panel_js
          and 'opacity: 0.25' in noise_rule and 'z-index: 1' in noise_rule
          and '-1rem' in noise_rule)
    check('and only in the window, the garage having the hangar to borrow from',
          'windowed && PANEL_ICONS.card_noise' in panel_js)
    # Only the ring a slice of 1 samples: the whole texture is 66 KB.
    # The panel's own image, so it lives with the panel.
    ring = os.path.join(REPO, 'src', 'unicum', 'twitch', 'web', 'hangar',
                        'panel_icons', 'card_noise.png')
    check('the texture it carries is the ring alone',
          os.path.exists(ring) and os.path.getsize(ring) < 8000)

    # Nothing to borrow from: a hangar showing no mission, and the Twitch
    # window of the battle queue, which is a window of the client's own.
    check('the card falls back to a plain look of its own',
          'UnicumAccountCard__plain' in card_js and '.UnicumAccountCard__plain' in card_css)
    check('so does the panel',
          'UnicumTwitchPanel__plain' in panel_js and '.UnicumTwitchPanel__plain' in panel_css)

    # The borrowed layer covers the whole of either, so the content has to
    # claim its place over it: the hangar's own cards carry the same line.
    check('the card\'s content sits above the borrowed layers', 'z-index: 2' in card_css)
    check('the panel\'s does too', 'z-index: 2' in panel_css)

    # The hangar gives its mission column 241rem or 319rem depending on the
    # screen, so neither may hold a width of its own as the answer.
    check('both measure the hangar\'s mission column',
          'function column(' in card_js and 'function column(' in panel_js)
