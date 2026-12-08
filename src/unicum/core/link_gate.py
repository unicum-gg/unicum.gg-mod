"""The screen that stands in front of the garage until the account is linked.

A CORE surface, and a blunt one. The mod does nothing at all for a client
with no account behind it: no ratings on the panel, no uploads, no page to
send anything to. Left to itself that is an installed mod that is switched
off and has not said so, and the support question that follows is always the
same one. So the garage is covered until the link is made.

It is drawn by the hangar injector like the account card
(`tank_button`), reads the same state channel, and answers one button. What
it draws is in `web/hangar/link_gate.js`; this half decides when it is up
and what happens when the button is pressed.
"""
import logging

from unicum.core import tank_button

_logger = logging.getLogger('unicum.core.link_gate')

#: How often the gate's state is offered to the hangar. A second, like the
#: card's: the only thing that moves it is a link landing.
_PUBLISH_SECONDS = 1.0

#: What the gate's button is called, as link_gate.js sends it.
PREFIX = 'gate'

#: The Wargaming portal each region's password is actually typed on, which is
#: the one fact a player can check before clicking. Named here rather than
#: derived from the region: `eu` signs in on wargaming.net with no prefix at
#: all, which no rule would have guessed.
PORTALS = {
    'eu': 'eu.wargaming.net',
    'na': 'na.wargaming.net',
    'asia': 'asia.wargaming.net',
}


class LinkGate(object):
    """Keeps the gate's state on the hangar, and opens the link from it."""

    def __init__(self, session, link):
        self._session = session
        self._link = link
        self._opening = False

    def install(self):
        tank_button.follow_assets('link gate', 'core/web/hangar/link_gate.js',
                                  'core/web/hangar/link_gate.css',
                                  'core/web/hangar/panel_icons')
        tank_button.follow_items(PREFIX, self.on_item)
        self._session.repeat(_PUBLISH_SECONDS, self._publish)
        self._publish()
        _logger.info('installed')

    def _publish(self):
        from unicum.core import config
        tank_button.set_state(PREFIX, {'gate': {
            'shown': self._shown(),
            # The Wargaming nickname of the account the GAME is logged in
            # with, which the gate puts in its title so the player can see
            # which account they are about to link. Not the site's name: the
            # site does not know them yet, that is the whole point.
            'name': self._account_name(),
            'portal': PORTALS.get(config.REGION, PORTALS['eu']),
        }})

    def _shown(self):
        """Up while this client has no account behind it.

        Deliberately not shown while an attempt is in flight: the player is
        looking at Wargaming's page in a window over this one, and taking the
        garage back from under it would read as the link having failed.
        """
        return not self._link.secret and not self._opening

    def _account_name(self):
        try:
            from gui.shared import g_eventBus  # noqa: F401  (import guard only)
            from BigWorld import player
            account = player()
            return getattr(account, 'name', u'') or u''
        except Exception:
            return u''

    def on_item(self, args):
        if args.get('item') != 'gateConnect':
            return
        if self._opening:
            return
        self._opening = True
        self._publish()
        _logger.info('the player pressed the gate')
        self._link.connect(self._done, twitch=False)

    def _done(self, name, twitch):
        self._opening = False
        self._publish()
        _logger.info('the gate is answered: %s', name or 'nothing linked')


def install(session, link):
    gate = LinkGate(session, link)
    gate.install()
    return gate
