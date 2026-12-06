# -*- coding: utf-8 -*-
"""Whether to speak first about a tank at all, and about which one.

Every condition in `_offer` is a reason not to nag, and the battle count
behind it is the client's own: the site is never asked whether a tank is
worth mentioning. `named` is the other half of the same question -- a card
drawn for one tank and clicked after the carousel moved is about the tank it
drew, not the one selected since."""
from __future__ import absolute_import

from checks.common import check
from checks.reviews._helpers import (_Item, _Session, _answer, _caches, _reviews,
                                     _select, _tanks)


def check_review_offer():
    """The card speaks only when every reason not to is absent."""
    reviews, session, settings, _link = _reviews()
    _select(battles=168)
    vehicle = reviews._selected()

    check('nothing is offered before the site has said what it asks for',
          not reviews._offer(vehicle))
    # The one ask, which carries the threshold and what is already judged.
    reviews._judged.ask()
    url, kwargs = _answer(session, 200, '{"linked": true, "required": 25, "ratings": '
                                        '[{"tankId": 5137}]}')
    check('the list of what is judged is asked for on the game door',
          url.endswith('/api/game/tanks/ratings/mine'))
    check('and asked for with the link, which is the only thing that proves it',
          kwargs['headers']['Authorization'] == 'Bearer a-secret')
    check('a tank played enough and never judged is offered', reviews._offer(vehicle))

    _select(int_cd=5137, name=u'Tiger II', battles=300)
    check('a tank already judged is not offered again',
          not reviews._offer(reviews._selected()))
    _select(battles=24)
    check('a tank under the threshold the site named is not offered',
          not reviews._offer(reviews._selected()))
    _select(battles=None)
    check('nor one whose battles the client would not say',
          not reviews._offer(reviews._selected()))

    # Offered FIRST, or the assertion below would pass with a handler that
    # does nothing: this is the same tank the fixture just had under the
    # threshold, so it also says the count is re-read rather than remembered.
    _select(battles=168)
    check('that tank, played enough again, is offered once more',
          reviews._offer(reviews._selected()))
    reviews.on_item({'item': 'reviewDismiss'})
    check('a tank waved away stays quiet', not reviews._offer(reviews._selected()))

    settings.prompt = False
    _select(int_cd=1, name=u'Another', battles=99)
    check('with the box unticked nothing is offered at all',
          not reviews._offer(reviews._selected()))
    settings.prompt = True
    reviews.on_item({'item': 'reviewPromptOff'})
    check('and the panel turning it off is a settings change, not a flag of its own',
          settings.changes == [{'reviews': {'prompt': False}}])

    unlinked, _session, _settings, _link = _reviews(secret=None)
    _select(battles=168)
    check('an unlinked client is offered nothing, since it could send nothing',
          not unlinked._offer(unlinked._selected()))


def check_review_battles():
    """What the client is asked about a tank, and what it does when it cannot say."""
    from unicum.core.reviews.played import battles

    random_only = _Item(getVehicleDossier=lambda cd: _Item(
        getRandomStats=lambda: _Item(getBattlesCount=lambda: 168)))
    check('the random battles are the number the site counts too',
          battles(7169, random_only) == 168)

    total_only = _Item(getVehicleDossier=lambda cd: _Item(
        getTotalStats=lambda: _Item(getBattlesCount=lambda: 42)))
    check('a client that only answers from the total block is still read',
          battles(7169, total_only) == 42)

    bare = _Item(getVehicleDossier=lambda cd: None)
    check('a tank with no dossier is unknown, not zero', battles(7169, bare) is None)

    def raising(cd):
        raise AttributeError('a client build moved it')

    check('and a client that raises is unknown as well, not zero',
          battles(7169, _Item(getVehicleDossier=raising)) is None)
    check('a dossier whose count is not a number is unknown too',
          battles(7169, _Item(getVehicleDossier=lambda cd: _Item(
              getRandomStats=lambda: _Item(getBattlesCount=lambda: None)))) is None)


def check_review_tanks():
    """The client's own numbers, kept but not forever."""
    from unicum.core.reviews import tanks

    session = _Session()
    _select(int_cd=7169, name=u'IS-7', battles=24)
    vehicles = tanks.Vehicles(session)
    _caches.append(vehicles)
    check('a vehicle is named and counted from the client itself',
          vehicles.of(7169) == {'id': 7169, 'name': u'IS-7', 'battles': 24})
    _tanks[7169] = (u'IS-7', 25)
    check('and kept, because both halves ask twice a second',
          vehicles.of(7169)['battles'] == 24)
    # The bug this replaced: the count was kept for as long as the tank stayed
    # selected, so a battle in it never moved the number the offer is measured
    # against -- on the one screen that exists to ask right after that battle.
    vehicles._forget()
    check('until the client says its own numbers moved, and then read again',
          vehicles.of(7169)['battles'] == 25)
    tanks._sync_event = lambda: 'onSyncCompleted'
    vehicles.install()
    check('which is what it subscribes to, and nothing else',
          session.subscribed == [('onSyncCompleted', vehicles._forget)])
    check('a tank the client will not name is still a tank, by its id',
          tanks.Vehicles(session).of(999)['name'] == '999')


def check_review_named():
    """A panel's click is about the tank that panel drew.

    The carousel moves under both cards, and twice a second is not fast
    enough to call a click safe: a card drawn for the IS-7 and clicked after
    the player moved to another tank would open the form on -- or silence --
    a tank it never showed. So the card names what it drew, and the tank
    menu, which is open over the tank it was opened on, names nothing and
    means the selection.
    """
    from unicum.core import resources

    source = resources.read('core/web/hangar/review_card.js').decode('utf-8')
    check('the garage card sends the tank it drew with its clicks',
          'state.tank = tank.id' in source and 'String(state.tank)' in source)

    reviews, session, _settings, _link = _reviews()
    _select(battles=168)
    reviews._judged.ask()
    _answer(session, 200, '{"linked": true, "required": 25, "ratings": []}')
    _select(int_cd=5137, name=u'Tiger II', battles=300)
    reviews.on_item({'item': 'reviewOpen', 'text': '7169'})
    check('and the form opens on that tank, not on the one selected since',
          reviews.editing() == 7169)
    reviews.on_item({'item': 'reviewClose'})
    reviews.on_item({'item': 'reviewDismiss', 'text': '7169'})
    check('and its cross waves away that tank, not the one selected since',
          7169 in reviews._dismissed and 5137 not in reviews._dismissed)
    reviews.on_item({'item': 'reviewOpen'})
    check('while the tank menu names none and means the one it is open over',
          reviews.editing() == 5137)
