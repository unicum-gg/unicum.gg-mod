"""Collecting an opinion on a tank, in the garage, where the tank is.

The site has a form for this on every vehicle's Community tab, and almost
nobody fills it in: judging a tank happens in the game, minutes after the
battle that formed the judgement, and the website is somewhere a player goes
later, if at all. So the form comes to them.

Two halves, deliberately:

- **the editor**, opened on purpose from the unicum.gg tank menu ("Rate this
  tank"). It draws the stars, the seven optional axes, the written opinion and
  the anonymous box, and sends them to `POST /api/game/tanks/{tankId}/rating`.
  Its own half is `editor.py`, which is where every rule about an answer
  arriving after the click that asked for it lives.
- **the offer**, a card under the account card that says "168 battles in this,
  and you have never said what you think". This is the half that speaks first,
  so it has a setting (`reviews.prompt`), it can be waved away per tank, and it
  only ever appears for a tank the CLIENT can see has been played enough
  (`tanks.py`, `played.py`) and that the site says has not been judged yet.

Drawn by `web/hangar/review_card.js` and `web/hangar/review_editor.js`
through the loader the tank button already injects, so they need no layout of
their own and no client restart, and they reload with the rest of the package.
Their state rides in the hangar's one state channel under `review`
(`tank_button.set_state`), and their messages come back through
`tank_button.follow_items`. The same offer is made one screen earlier, on the
battle results, by `results.py`, which asks this half what to offer -- and
names the tank, because the screen it draws on is about one battle and not
about whatever the carousel has selected behind it.

What is NOT here is the gate. Whether an opinion counts is the site's to
decide, on its own snapshot of the account, and it refuses with the reason
(`wording.blocked`). The client's own battle count decides only whether asking
is worth it.
"""
from __future__ import absolute_import

import logging

from unicum.core import tank_button
from unicum.core.reviews import wording
from unicum.core.reviews.api import AXES
from unicum.core.reviews.editor import Editor
from unicum.core.reviews.mine import Judged
from unicum.core.reviews.tanks import Vehicles

_logger = logging.getLogger('unicum.core.reviews.garage')

#: What the two panels' messages start with, as they send them.
PREFIX = 'review'

#: How often the panel is offered its state. Twice a second, like the Twitch
#: panel: `set_state` drops a part that has not changed, so a tick that finds
#: nothing new costs one dict and one comparison.
_PUBLISH_SECONDS = 0.5


class Reviews(object):
    """The garage's half of the ratings: the offer, the editor, and the sending."""

    def __init__(self, session, settings, link, ratings, vehicles=None, judged=None):
        self._session = session
        self._settings = settings
        self._link = link
        self._ratings = ratings
        self._vehicles = vehicles if vehicles is not None else Vehicles(session)
        self._judged = judged if judged is not None else Judged(ratings)
        self._editor = Editor(ratings, self._judged, self._publish)
        self._dismissed = set()
        # Who everything held belongs to, so a change of account can be told
        # from a change of nickname.
        self._whose = None

    def install(self):
        # Two scripts rather than one, because they are the two halves above:
        # the card that speaks first and the form it opens. Each is stopped on
        # its own by the loader, so one failing leaves the other standing.
        tank_button.follow_assets('review card', 'core/web/hangar/review_card.js',
                                  'core/web/hangar/review_card.css',
                                  'core/web/hangar/panel_icons')
        tank_button.follow_assets('review editor', 'core/web/hangar/review_editor.js',
                                  'core/web/hangar/review_editor.css',
                                  'core/web/hangar/panel_icons')
        tank_button.follow_items(PREFIX, self.on_item)
        self._vehicles.install()
        self._whose = self._identity()
        self._link.on_change(self._on_link)
        self._session.repeat(_PUBLISH_SECONDS, self._publish)
        self._publish()
        _logger.info('installed')

    def offer(self, int_cd=None):
        """{id, name, battles} of a tank worth asking about now, or None.

        Public because the battle results screen asks the same question
        (`results.py`), and the answer there must be the one the garage would
        give: the same setting, the same threshold the site declared, the same
        tank already judged or waved away.

        With no tank named it is the one in the hangar, which is the garage
        card's question. With one, that tank and no other -- the results
        screen is about the battle it is showing, and a result reopened from
        the notification centre is very often not what the carousel has
        selected behind it.
        """
        vehicle = self._tank(int_cd)
        return vehicle if vehicle and self._offer(vehicle) else None

    def dismiss(self, int_cd=None):
        """Not this tank: it is not offered again until the client restarts.

        Per tank and not per screen, which is why the results prompt and the
        garage card share it: a player who said no after the battle has said
        no, and being asked again by the other half thirty seconds later is
        exactly the nagging this feature must not do.
        """
        vehicle = self._tank(int_cd)
        if vehicle:
            self._dismissed.add(vehicle['id'])

    def start(self, int_cd=None):
        """Open the form on a tank and ask what may be said about it."""
        vehicle = self._tank(int_cd)
        if not vehicle:
            _logger.info('no tank to rate')
            return
        self._editor.open(vehicle)

    def editing(self):
        """The tank the form is open on right now, or None (`results.py`)."""
        return self._editor.editing()

    def on_item(self, args):
        item = args.get('item')
        if item == 'reviewOpen':
            # The card names the tank it drew; the tank menu is open over the
            # tank it was opened on and names nothing, which means the
            # selection. The carousel moves under both, and a card that opens
            # the form on another tank reads as the game having picked for the
            # player.
            self.start(_named(args))
        elif item == 'reviewClose':
            self._editor.close()
        elif item == 'reviewSave':
            self._editor.save(args.get('text'))
        elif item == 'reviewConnect':
            # The same screen the account card opens, not `link.connect`
            # straight off: that screen is where the player reads what linking
            # does and chooses whether this client shares what it plays, and
            # `connect` takes that choice as an argument. Calling it from here
            # would have answered the sharing question for them -- with yes,
            # its default -- on a click that was about writing a review.
            from unicum.core.game_link import entry_window
            from unicum.core.settings_window.labels import linked_notice
            entry_window.ask(self._link, linked_notice, twitch=False)
        elif item == 'reviewDismiss':
            self.dismiss(_named(args))
        elif item == 'reviewPromptOff':
            self._settings.update({'reviews': {'prompt': False}})
            _prompt_off_notice()
        elif item == 'reviewSite':
            self._editor.open_site(self._selected())
        else:
            return
        self._publish()

    def _identity(self):
        """Whose everything held is: the account, and the link it carries."""
        return (getattr(self._link, 'account', None), self._ratings.secret)

    def _on_link(self):
        """A link made, revoked or an account switched: everything held is theirs.

        `on_change` fires for far more than that -- a nickname, a privacy
        switch, the card hidden -- and those must not cost the player the
        tanks they have waved away this session. So the identity is compared
        rather than trusted.
        """
        identity = self._identity()
        if identity == self._whose:
            return
        self._whose = identity
        self._judged.forget()
        self._dismissed = set()
        self._editor.close()

    def _publish(self):
        try:
            self._tick()
        except Exception:
            _logger.exception('could not offer the hangar its rating state')

    def _tick(self):
        if not tank_button.live_models():
            return
        vehicle = self._vehicles.selected()
        self._judged.ask()
        tank_button.set_state(PREFIX, {'review': self._state_of(vehicle)})

    def _state_of(self, vehicle):
        """What both panels read: the offer's half, and the form's own."""
        state = {
            # The site's word and not the secret's existence: a link revoked
            # on the website answers a read with `linked: false` while the
            # client still holds the secret it was given, and the panel owes
            # the player the button that mends it rather than a form whose
            # Send can only come back refused.
            'linked': bool(self._ratings.secret) and not self._editor.disowned(),
            'tank': vehicle,
            'offered': bool(vehicle) and self._offer(vehicle),
            'required': self._judged.required,
            'axes': list(AXES),
        }
        state.update(self._editor.share())
        return state

    def _offer(self, vehicle):
        """Whether to speak first about this tank.

        Every condition is a reason not to nag: the player turned the offer
        off, the game is not linked so there is nothing to send, the site has
        not said what it asks for yet, the client cannot see enough battles,
        the tank has already been judged, or the player waved this one away.
        """
        if not self._settings.shows_review_prompt() or not self._ratings.secret:
            return False
        if not self._judged.known:
            return False
        played = vehicle.get('battles')
        if played is None or played < self._judged.required:
            return False
        tank = vehicle['id']
        return not self._judged.holds(tank) and tank not in self._dismissed

    def _tank(self, int_cd=None):
        """The tank a question is about: the one named, else the one selected."""
        if int_cd is None:
            return self._vehicles.selected()
        return self._vehicles.of(int_cd)

    def _selected(self):
        return self._vehicles.selected()

    def _asked_id(self):
        return self._editor.asked_id()


def _named(args):
    """The tank a panel's message names, or None when it names none."""
    try:
        return int((args or {}).get('text'))
    except (TypeError, ValueError):
        return None


def _prompt_off_notice():
    """Where the card went: closing something without saying how to bring it
    back is how a setting becomes a support question."""
    from unicum.core.settings_window.labels import REVIEW_PROMPT_LABEL
    _notice(u'unicum.gg: you will not be asked about a tank again. Turn "%s" back on in the '
            u'unicum.gg settings to be.' % REVIEW_PROMPT_LABEL)


def _notice(text):
    try:
        from gui.SystemMessages import pushMessage, SM_TYPE
        pushMessage(text, type=SM_TYPE.Information)
    except Exception:
        _logger.info('%s', text)


def install(session, settings, link, ratings):
    reviews = Reviews(session, settings, link, ratings)
    reviews.install()
    return reviews
