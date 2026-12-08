# -*- coding: utf-8 -*-
"""What the player reads before anything opens.

There is no page of ours in front of Wargaming's, and there cannot be. The
client's browser opens the domains Wargaming lists and refuses every other,
ours included, so the FIRST address that window is ever handed has to be
theirs: measured on 2026-12-08, a refused one comes back as
`onWhitelistMiss` with a 418 and nothing drawn at all.

So the explanation lives here, in the garage, where the player already is.
That is the better place for it anyway. A page inside the window would
already BE the window: it would have opened before saying what it was for.
This way nothing opens until they have said yes, and what opens is the one
screen they were told to expect.

The screen it prepares them for is Wargaming's consent page, which lists
gold, credits, the friend list and the rest in their own words. A player who
meets that list with no warning closes the window, and they are right to.
"""
from __future__ import absolute_import

import logging

_logger = logging.getLogger('unicum.core.game_link.ask_first')

#: The question in flight, held so it is not collected with its dialog. One at
#: a time: asking again means the last one is gone, and the dialog with it.
_ASKING = []

TITLE = u'Link your unicum.gg account'

MESSAGE = (
    u"Wargaming's own page opens next, inside the game. It asks you to confirm "
    u'that this account is yours, and it lists what an application may read '
    u'through them. That page and that list are theirs, not ours.\n\n'
    u'You type nothing, and your password never reaches us.\n\n'
    u'Confirm there and your battles start counting towards your unicum.gg page.'
)

GO = u'Continue'

NOT_NOW = u'Not now'


def ask(say_yes):
    """Put the question, and run `say_yes` if the answer is yes.

    A client that cannot show the dialog links anyway. The question is worth
    asking; it is not worth standing between a player and their account, and
    the dialog API is the client's, which means it is theirs to change.
    """
    try:
        from wg_async import wg_async, wg_await
        from gui.impl.gen.view_models.constants.dialog_presets import DialogPresets
        from gui.impl.pub.dialog_window import DialogButtons
        from gui.shared.event_dispatcher import showPreformattedDialog
    except ImportError:
        _logger.info('linking: this client has no dialog to ask with, opening straight away')
        say_yes()
        return

    @wg_async
    def asked():
        try:
            answer = yield wg_await(showPreformattedDialog(
                DialogPresets.DEFAULT, TITLE, MESSAGE,
                [{DialogButtons.SUBMIT: GO}, {DialogButtons.CANCEL: NOT_NOW}],
                DialogButtons.SUBMIT, None))
            agreed = getattr(answer, 'result', None) == DialogButtons.SUBMIT
        except Exception:
            _logger.exception('linking: the question broke, opening straight away')
            agreed = True
        if agreed:
            say_yes()
        else:
            _logger.info('linking: not now, said the player')

    del _ASKING[:]
    try:
        running = asked()
    except Exception:
        _logger.exception('linking: the question would not open, opening straight away')
        say_yes()
        return
    if running is not None:
        _ASKING.append(running)
