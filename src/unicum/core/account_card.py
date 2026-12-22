"""The unicum.gg card under the mission widgets: who this game is linked to.

A CORE surface, and it had to be made one. It is drawn by the hangar injector
(tank_button/button.py), which is the core's, but its state and its buttons
lived in the Twitch garage panel, and its script and stylesheet shipped in the
Twitch archive. So a player who installed any mod WITHOUT Twitch had no
card at all, which is to say no way to link their account from the garage --
on the very mod whose whole job is the account. Measured on 2026-12-02
with a core-and-reload install: the card appeared only once the Twitch archive
was added.

It shares the hangar's one state channel with the Twitch panel, each handing
over its own part (`tank_button.set_state`), and answers the four buttons the
card draws. Nothing here knows about Twitch, and the panel no longer knows
about the account.
"""
import logging

from unicum.core import tank_button

_logger = logging.getLogger('unicum.core.account_card')

#: How often the card's state is offered to the hangar.
#:
#: A second, which is what the Twitch panel used when it carried this: the
#: card changes when a link lands or its cross is clicked, and neither is
#: worth a faster clock. `set_state` drops a part that has not changed, so a
#: tick that finds nothing new costs one dict and one comparison.
_PUBLISH_SECONDS = 1.0

#: What the card's buttons are called, as account_card.js sends them.
PREFIX = 'account'


class AccountCard(object):
    """Keeps the card's state on the hangar, and acts on what it sends back."""

    def __init__(self, session, link):
        self._session = session
        self._link = link

    def install(self):
        tank_button.follow_assets('account card', 'core/web/hangar/account_card.js',
                                  'core/web/hangar/account_card.css',
                                  'core/web/hangar/panel_icons')
        tank_button.follow_items(PREFIX, self.on_item)
        self._session.repeat(_PUBLISH_SECONDS, self._publish)
        self._publish()
        _logger.info('installed')

    def _publish(self):
        link = self._link
        tank_button.set_state(PREFIX, {'account': {
            'linked': bool(link.secret),
            'name': getattr(link, 'name', None),
            'hidden': bool(getattr(link, 'card_hidden', False)),
        }})

    def _connect(self):
        from unicum.core.game_link import entry_window
        from unicum.core.settings_window.labels import linked_notice
        entry_window.ask(self._link, linked_notice, twitch=False)

    def on_item(self, args):
        item = args.get('item')
        if item == 'accountProfile':
            # The name the site answered with, which is the Wargaming nickname:
            # the account was created by the Wargaming sign-in, so the page is
            # addressed by the same word the card shows. No name means the site
            # has not answered yet, and a URL built on that would be a 404.
            name = getattr(self._link, 'name', None)
            if name:
                from unicum.core.tank_button import open_url, player_url
                open_url(player_url(name, content='account-card'))
        elif item == 'accountSettings':
            from unicum.core import mods_list
            mods_list.open_settings()
        elif item == 'accountHide':
            self._link.hide_card()
            _hidden_notice()
        elif item == 'accountConnect':
            self._connect()
        else:
            return
        self._publish()


def _hidden_notice():
    """Where the card went: closing something without saying how to get it
    back is how a setting becomes a support question."""
    from unicum.core.settings_window.labels import CARD_LABEL
    _notice(u'unicum.gg: the account card is hidden. Bring it back with "%s" in the unicum.gg '
            u'settings.' % CARD_LABEL)


def _notice(text):
    try:
        from gui.SystemMessages import pushMessage, SM_TYPE
        pushMessage(text, type=SM_TYPE.Information)
    except Exception:
        _logger.info('%s', text)


def install(session, link):
    from unicum.core import config
    if not config.LINKABLE:
        # Not a realm the site can sign a player in on (EU/NA/ASIA): the card
        # only ever offers Connect here, so it is not drawn at all.
        _logger.info('the account card is off on this realm: nothing to link')
        return None
    card = AccountCard(session, link)
    card.install()
    return card
