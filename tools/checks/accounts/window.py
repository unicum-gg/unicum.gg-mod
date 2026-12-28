# -*- coding: utf-8 -*-
"""The in-game link window: it fits the screen, it has a way out of its first
screen, and the page's own "Back to the garage" closes it."""
from __future__ import absolute_import

from checks.common import check


def check_link_window_fits():
    """The window is as tall as the screen can hold, and never taller.

    Wargaming's confirmation page puts its button just below the fold of the
    650 this used to ask for, and the window is not resizable, so the player
    had to guess that there was more page. It is taller now, but a ceiling
    matters as much as the gain: the client does not shrink a window to fit,
    so a height a 768-tall screen cannot hold would put the same button under
    the bottom of the screen, where scrolling cannot reach it at all.
    """
    import sys
    from unicum.core.game_link import in_game

    held = sys.modules.get('GUI')

    class Screen(object):
        height = 1440

        def screenResolution(self):
            return (2560, self.height)

    screen = Screen()
    sys.modules['GUI'] = screen
    try:
        check('a tall screen gets the button in the window',
              in_game.size() == (in_game.WIDTH, in_game.TALL))
        screen.height = 768
        width, height = in_game.size()
        check('and the smallest screen the game supports still holds the window',
              height <= 768 and height >= in_game.SHORT)
        screen.height = 600
        check('a screen smaller than the game allows is not made worse',
              in_game.size() == (in_game.WIDTH, in_game.SHORT))
        del sys.modules['GUI']
        check('a client that will not say falls back to the size that always fitted',
              in_game.size() == (in_game.WIDTH, in_game.SHORT))
    finally:
        if held is None:
            sys.modules.pop('GUI', None)
        else:
            sys.modules['GUI'] = held


def check_link_window_way_out():
    """The first screen can be left, which is the whole of the offer.

    The window has no cross of its own: it is drawn WINDOW_FULLSCREEN so the
    client's olive caption and close button make way for the browser inside
    it. That left every exit to the page, and the page drew its only one over
    Wargaming's pages (`.back` is `display: none` until a browser is
    showing). So the opening screen -- the one every player meets, every
    sign-in -- had no way out at all, and the only move on it was Continue.

    Measured in the running client on 2026-12-09, by the only person who
    could ask: "quelle croix ?". Wargaming's review had already said it in
    other words.

    What it is now is a few words of the sentence under the button, which is
    the sentence that says why leaving costs nothing. So this asserts the
    three things that make it an exit rather than a decoration: it is in that
    note, it answers the click, and the only thing that moves under the
    pointer is its colour.
    """
    import io
    import os

    from checks.common import check, REPO

    where = os.path.join(REPO, 'res', 'gui', 'gameface', 'mods', 'unicum', 'LinkWindow')
    style = io.open(os.path.join(where, 'LinkWindow.css'), encoding='utf-8').read()
    page = io.open(os.path.join(where, 'LinkWindow.js'), encoding='utf-8').read()
    content = io.open(os.path.join(where, 'content.js'), encoding='utf-8').read()

    check('the way out is under the note, and only its first words the click',
          'const leave = div("leave", column);' in page
          and 'leaveLink.textContent = "Leave this for now";' in page
          and 'and it comes back next time you are in the garage.' in page)
    check('and it is "Leave this for now" that closes the window',
          'leaveLink.addEventListener("click", () => { panel.classList.remove("opening"); send("cancel"); });' in page)
    # The prompt is one general line and names no single feature of the pack:
    # whoever installed one archive and nothing else is not sold something
    # another archive draws, and a list of things they do not have reads as a
    # warning.
    check('the prompt is one general line, and the button shares as it links',
          "unicum.gg's mods are used with a unicum.gg account." in page
          and 'cta.textContent = "Continue with Wargaming";' in page)
    said = page[page.index('const lead = document.createElement("p");'):
                page.index('column.appendChild(lead);')]
    for other in ('minimap', 'flag', 'rating', 'battles', 'replays', 'loadouts'):
        check('and does not name the %s, which most readers do not have' % other,
              other not in said)
    rule = style[style.index('.leave-link {'):]
    rule = rule[:rule.index('}')]
    check('only "Leave this for now" is the click, revealed by the pointer',
          'cursor: pointer' in rule and 'text-decoration' not in rule)
    check('and it brightens on hover',
          '.leave-link:hover { color: #f5f5f5; }' in style)
    # The link screen (2026-12-27): no consent box. It details what is shared
    # right above the button; the primary links AND shares, and a quiet line
    # below it links without sharing. Each upload has its own box in the
    # settings afterwards.
    check('there is no consent box and the primary is not gated',
          'div("consent"' not in page
          and 'let sharing' not in page
          and 'cta.classList.add("off")' not in page)
    check('the primary links and shares the moment it is pressed',
          'cta.addEventListener("click", () => { panel.classList.add("opening"); send("continue"); });' in page)
    check('and a quiet line links without sharing',
          'const decline = div("decline", column);' in page
          and 'declineLink.textContent = "Continue without sharing";' in page
          and 'declineLink.addEventListener("click", () => { panel.classList.add("opening"); send("continue_noshare"); });'
          in page)
    drule = style[style.index('.decline-link {'):]
    drule = drule[:drule.index('}')]
    check('the quiet line is the muted grey of the rest, the pointer apart',
          'color: #5f5f5f' in drule and 'cursor: pointer' in drule)
    # The disclosure Wargaming's review asked for lives on the card (content.js):
    # what sharing sends, including that a replay carries the battle's chat.
    check('the card says what sharing sends, chat included',
          'battle' in content and 'replay' in content
          and 'chat' in content and 'vehicles are set up' in content)
    # The last screen leads to the site: the player's own page and the site,
    # beside the Discord, each opened in the player's own browser.
    check('the last screen offers the unicum.gg links and the Discord',
          '"Open your unicum.gg page"' in page
          and '"Explore unicum.gg"' in page
          and '"Join the Discord"' in page)
    consent = io.open(os.path.join(REPO, 'src', 'unicum', 'core', 'game_link',
                                   'consent.py'), encoding='utf-8').read()
    check('a non-Twitch link writes the sharing choice for the given account',
          'dict((kind, bool(share)) for kind in UPLOAD_KINDS)' in consent
          and 'def record(account, share' in consent)
    # The ending belongs to the window, not to whoever opened it. The
    # automatic offer drew it and the account card's Connect did not, so
    # linking from the card left the site's own /connect/done page showing
    # inside our window, with its header under ours and its own Back to the
    # garage button (screenshot from the client, 2026-12-09).
    source = io.open(os.path.join(REPO, 'src', 'unicum', 'core', 'game_link',
                                  'entry_window.py'), encoding='utf-8').read()
    check("the window hands the link ITS OWN ending, not the caller's",
          'link.connect(ended, twitch=twitch, share=share)' in source
          and 'link.connect(done' not in source)
    check('and the site links are built as our own addresses',
          'addresses.profile_url(' in source and 'addresses.home_url(' in source)
    check('and draws the last screen before the caller hears about it',
          'window.finished(name)' in source
          and source.index('window.finished(name)') < source.index('done(name, twitch_state)'))
    # The sharing choice is recorded by the link attempt, with ITS OWN account,
    # only on a non-Twitch link that actually landed and chose to share -- never
    # the account merely signed in now, which a switch mid-sign-in could change
    # (CodeRabbit, PR #66), and never in the entry window before the sign-in.
    attempt = io.open(os.path.join(REPO, 'src', 'unicum', 'core', 'game_link',
                                   'attempt.py'), encoding='utf-8').read()
    check('the attempt writes the sharing choice for its own account on a non-Twitch link',
          'if not self._twitch:' in attempt
          and 'consent.record(self._account, self._share)' in attempt)
    check('and the entry window never records it from the signed-in account',
          'consent.record' not in source)

    check('and the bar keeps its one job, the page it is drawn over',
          '.panel.reading .back { display: block; }' in style
          and 'back.textContent = "Cancel";' in page)


def check_link_window_door():
    """The page's own "Back to the garage" takes the window away.

    The window has no close button of the client's own (see
    `check_link_window_way_out`), so the page draws every exit there is: the
    quiet one at the far edge of the bar, and this one at the end.

    What this is for is the ending: the page says "Back to the garage" and a
    page cannot close a window the client owns. So it asks for an address,
    and the one address that is a door is told apart from the ones that are
    links out. Without that split, pressing it opened unicum.gg's home page
    in the player's real browser and left the window exactly where it was.
    """
    import io
    import os

    from checks.common import check, REPO

    # `in_game` is a package now (hosting + window), so read all of it; the
    # filter that answers the addresses lives in `window`, with the window it
    # closes.
    in_game_dir = os.path.join(REPO, 'src', 'unicum', 'core', 'game_link', 'in_game')
    source = ''.join(io.open(os.path.join(in_game_dir, name), encoding='utf-8').read()
                     for name in sorted(os.listdir(in_game_dir)) if name.endswith('.py'))
    # The addresses moved out of `in_game` when it outgrew the line limit;
    # the filter that answers them did not, because it closes the window.
    where = io.open(os.path.join(REPO, 'src', 'unicum', 'core', 'game_link',
                                 'addresses.py'), encoding='utf-8').read()

    check('the door is one of the addresses the page already uses',
          "CLOSE = OUT_PATH + '?to=close'" in where)
    check('and it is told apart from the links that open outside',
          'if url.startswith(door):' in source
          and 'outside.open_link(url)' in source)
    check('the window is taken away on the next tick, not inside the answer',
          'BigWorld.callback(0.0, self.close)' in source)
    # Twice, and each one is a different reason to stand in the way.
    # One covers the door and the links out, which share a return. The other
    # is the refusal: an ending the site would otherwise draw, under a second
    # header, in a window the mod is already answering in. Anything else must
    # be let through -- a filter that stops a navigation it does not
    # recognise is how CONFIRM came to do nothing for an hour on 2026-12-09.
    check('and the navigation is stopped for the door, the links and a refusal',
          source.count('BrowserFilterResult(stopNavigation=True)') == 2)

    # Neither way out of the window is a parameter of `load`, so both are
    # answered through the client's own hooks. What follows are the ways that
    # could go wrong: left answered for every window, answered for somebody
    # else's, or stranded on a dead module by a hot reload.
    sealed = io.open(os.path.join(REPO, 'src', 'unicum', 'core', 'game_link',
                                  'no_exit.py'), encoding='utf-8').read()

    check('the cross is taken off for one load, not for the alias',
          "config['canClose'] = False" in sealed
          and 'VIEW_ALIAS.BROWSER_WINDOW_MODAL' in sealed)
    check('and put back when the window arrives, when it does not, and on a clock',
          source.count('no_exit.opening(False)') == 2
          and 'BigWorld.callback(_CROSS_BACK_AFTER' in sealed)
    check('the escape key is refused through the hook the client asks with',
          'BrowserWindow.onTryClosing = onTryClosing' in sealed
          and 'return False' in sealed)
    check('and only for our own window, told apart by its browser id',
          "getattr(view, '_BrowserWindow__browserID', None) in _SEALED" in sealed
          and 'no_exit.unseal()' in source)
    # Sealed from the start, the window held the player on Wargaming's pages,
    # where we control nothing and a page that fails to load leaves no button
    # at all. It did that twice within ten minutes of being written. So the
    # refusal begins where our own page does, and that page always has a door.
    check('and only once the browser is back on a page of ours',
          'no_exit.seal(self._id)' in source
          and source.index('the browser is back on unicum.gg')
              < source.index('no_exit.seal(self._id)'))
    # Both patches and the deferred callback. A reload empties the globals of
    # the module a function was written in, so a name bound at definition
    # fires into None later: the thirty-second timer did exactly that, in the
    # log, minutes after it was added.
    check('every deferred call reads the live module, so a reload cannot strand it',
          sealed.count('from unicum.core.game_link import no_exit as live') == 3
          and 'BigWorld.callback(_CROSS_BACK_AFTER, _cross_back)' in sealed)
