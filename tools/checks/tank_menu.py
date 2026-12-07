"""Checks for the hangar tank menu: its links and the setup token."""

import base64
import urlparse

import os

from checks.common import check, REPO


class _Item(object):
    def __init__(self, **fields):
        self.__dict__.update(fields)


def _decode(token):
    return dict(urlparse.parse_qsl(base64.urlsafe_b64decode(token + '=' * (-len(token) % 4))))


def _vehicle():
    """A vehicle with something in every part of the setup."""
    shot = lambda cd: _Item(shell=_Item(compactDescr=cd))
    step = lambda level, action=None: _Item(
        isReceived=lambda: True, getLevel=lambda: level, stepID=level * 10,
        action=action or _Item(isMultiAction=lambda: False, isPurchased=lambda: False))
    pair = _Item(isMultiAction=lambda: True, isPurchased=lambda: True,
                 getPurchasedIdx=lambda: 1, getTechName=lambda: 'role_heavyTank_pair_1')
    progression = _Item(isExists=lambda: True, isVehSkillTree=lambda: False,
                        iterUnorderedSteps=lambda: iter([step(1), step(3, pair), step(2)]))
    skill = lambda name: _Item(name=name)
    tankman = lambda *names: _Item(skills=[skill(n) for n in names], bonusSkills={'radioman': [None]})
    return _Item(
        intCD=5137, userName=u'Tiger II', getOutfit=lambda season: None,
        descriptor=_Item(gun=_Item(shots=[shot(100), shot(101), shot(102)]),
                         type=_Item(crewRoles=(('commander',), ('radioman',), ('gunner',), ('radioman',)))),
        shells=_Item(installed=[_Item(intCD=101), _Item(intCD=100)]),
        hasTurrets=True, gun=_Item(intCD=1), turret=_Item(intCD=2), engine=_Item(intCD=3),
        chassis=_Item(intCD=4), radio=_Item(intCD=5),
        optDevices=_Item(installed=[_Item(name='improvedVentilation_tier1'), None, None],
                         dynSlotType=_Item(categories={'firepower'}), dynSlotTypeIdx=2),
        isRoleSlotActive=True,
        consumables=_Item(installed=[_Item(name='largeRepairkit'), None, _Item(name='autoExtinguishers')]),
        battleBoosters=_Item(installed=[None, _Item(name='turbochargerBattleBooster')]),
        postProgression=progression,
        crew=[(0, tankman('commander_tutor')), (1, tankman('repair')), (2, None), (3, tankman('camouflage'))])


def _dress(vehicle):
    """The vehicle wearing a winter 2D style, with two marks shown."""
    import unicum.core.build as build
    summer = object()
    style = _Item(is3D=False, tags={'c11n2D'}, isHiddenInUI=lambda: False, modelsSet='',
                  outfits={2: summer, 1: object(), 4: summer})
    vehicle.getOutfit = lambda season: _Item(id=1257, style=style)
    build.active_season = lambda v: 1
    build.marks_on_gun = lambda v: 2
    return style


def check_tank_menu():
    # The garage's season and the player's marks come from client services
    # the fake client does not have; each check sets what it needs.
    import unicum.core.build as build_module
    real = build_module.active_season, build_module.marks_on_gun
    build_module.active_season = lambda vehicle: 2
    build_module.marks_on_gun = lambda vehicle: 0
    try:
        _check_tank_menu(build_module)
    finally:
        build_module.active_season, build_module.marks_on_gun = real


def _check_tank_menu(build_module):
    from unicum.core.build import crew_member_indexes, setup_token
    from unicum.core.tank_button import item_url, tank_url

    check('crew members are numbered with same-role members grouped',
          crew_member_indexes((('commander',), ('radioman',), ('gunner',), ('radioman',)))
          == {0: 0, 1: 1, 3: 2, 2: 3})

    token = setup_token(_Item(shells=_Item(installed=[None]), descriptor=_Item(gun=_Item(shots=[])),
                              hasTurrets=False, gun=_Item(intCD=1), engine=_Item(intCD=3),
                              chassis=_Item(intCD=4), radio=_Item(intCD=5), getOutfit=lambda season: None))
    check('a vehicle the client cannot fully describe still gives what it can',
          base64.urlsafe_b64decode(token + '=' * (-len(token) % 4)) == 'm=1,,3,4,5')

    token = setup_token(_vehicle())
    check('the token is unpadded base64url', '=' not in token and '+' not in token and '/' not in token)
    fields = dict(urlparse.parse_qsl(base64.urlsafe_b64decode(token + '=' * (-len(token) % 4))))
    check('the first shell of the ammo layout, as its index in the gun', fields['s'] == '1')
    check('modules in the site order', fields['m'] == '1,2,3,4,5')
    check('equipment and consumables keep their empty slots',
          fields['e'] == 'improvedVentilation_tier1,,' and fields['c'] == 'largeRepairkit,,autoExtinguishers')
    check('the active role slot and its category', fields['r'] == '2:firepower')
    check('directives, field modifications and the pair chosen',
          fields['d'] == 'turbochargerBattleBooster' and fields['f'] == '3'
          and fields['p'] == 'role_heavyTank_pair_1:second')
    check('crew skills by the site member index', fields['k'] == '0:commander_tutor,1:repair,2:camouflage')

    try:
        dressed = _vehicle()
        style = _dress(dressed)
        worn = _decode(setup_token(dressed))
        check('the 2D style worn, its season and the marks on the gun',
              worn['n'] == '1257' and worn['w'] == 'winter' and worn['x'] == '2' and 't' not in worn)
        style.outfits = {1: style.outfits[2], 2: style.outfits[2]}
        check('no season for a style that looks the same in every one', 'w' not in _decode(setup_token(dressed)))
        style.is3D, style.modelsSet = True, 'A120_M48A5_3DSt_TLXXL'
        worn = _decode(setup_token(dressed))
        check('a 3D style by its models set, instead of a style id',
              worn['t'] == 'A120_M48A5_3DSt_TLXXL' and 'n' not in worn)
        build_module.marks_on_gun = lambda v: 0
        check('hidden or no marks write nothing', 'x' not in _decode(setup_token(dressed)))
    finally:
        build_module.active_season = lambda vehicle: 2
        build_module.marks_on_gun = lambda vehicle: 0

    check('a tab opens by tank id, with its UTM content',
          tank_url(5137, 'marks', region='eu') ==
          'https://unicum.gg/eu/tanks/5137/marks?utm_source=wot-mod&utm_medium=hangar'
          '&utm_campaign=tank-menu&utm_content=marks')
    build = item_url('build', _vehicle())
    check('open build opens the tank page with the setup', build.startswith(
        'https://unicum.gg/eu/tanks/5137?setup=%s&' % token))
    check('an AI entry hands the model the Markdown twin of the page, as the site does',
          item_url('scira', _vehicle()) == 'https://scira.ai/?q=Read+this+World+of+Tanks+stats+page'
          '+and+help+me+analyze+it%3A+https%3A%2F%2Funicum.gg%2Feu%2Ftanks%2F5137.md%3Fsetup%3D' + token
          and item_url('chatgpt', _vehicle()).startswith('https://chatgpt.com/?hints=search&prompt=Read+this'))
    # A reader with no URL limit of its own opens the page already carrying the
    # build, which is the whole setup and not the parts that have a name.
    carries = item_url('chatgpt', _vehicle())
    check('a reader that opens a long address gets the setup on the page itself',
          'tanks%2F5137.md%3Fsetup%3D' + token in carries
          and 'improvedVentilation_tier1' not in carries)
    # A reader that refuses a long address is given the bare page, with the
    # build written out beside it rather than encoded onto it.
    short = item_url('claude', _vehicle())
    check('an assistant with a short URL limit gets the page without the setup on it',
          'tanks%2F5137.md' in short and 'tanks%2F5137.md%3Fsetup' not in short
          and token not in short)
    check('and the build in the game\'s own names, which needs no decoding',
          'improvedVentilation_tier1' in short and 'largeRepairkit' in short
          and 'turbochargerBattleBooster' in short)
    # %0A is a newline once the query is decoded: one line a part, so the
    # build reads as a list rather than as a paragraph, and an empty slot
    # (a hole in the token) is left out of it.
    check('the build is written a line a part, with its empty slots left out',
          '%0A-+equipment' in short and '%0A-+consumables' in short
          and 'largeRepairkit%2C+autoExtinguishers' in short)
    check('share build links the same setup, tagged as shared',
          item_url('share', _vehicle()) == build.replace('utm_content=build', 'utm_content=share-build'))
    check('an unknown entry opens nothing', item_url('nope', _vehicle()) is None)


def check_account_card_link():
    """The account card opens the player's own page, and only when it can.

    The hangar's own cards are clickable, and this one sat among them doing
    nothing: a card that says "Connected as X" and ignores a click reads as
    broken rather than as decoration.

    Checked here rather than with the Twitch panel, where it used to live
    along with the card itself: the card is the CORE's, and a player with no
    Twitch archive had no card at all until 2026-12-02.
    """
    import unicum.core.tank_button as tank_button
    from unicum.core.account_card import AccountCard

    opened = []

    class Link(object):
        secret = 'a-secret'
        name = '_Winnie'

    link = Link()
    card = AccountCard.__new__(AccountCard)
    card._link = link
    card._publish = lambda: None

    original, tank_button.open_url = tank_button.open_url, opened.append
    try:
        card.on_item({'item': 'accountProfile', 'text': ''})
        check('the card opens the page of the account it names',
              len(opened) == 1 and '/eu/players/_Winnie' in opened[0])
        # Told apart from the garage menu's own link, which the site reads to
        # know where a visit came from.
        check('and says it came from the card',
              'utm_content=account-card' in opened[0])

        # A nickname is not always a URL: the site is addressed by the client's
        # own word for a player, so it has to survive the round trip.
        link.name = u'Sgt. Pepper'
        card.on_item({'item': 'accountProfile', 'text': ''})
        check('a nickname that needs escaping still addresses the right page',
              'Sgt.%20Pepper' in opened[1] or 'Sgt.+Pepper' in opened[1])

        # Before the site has answered there is no name, and a page built on
        # nothing is a 404 served to someone who clicked a card that worked a
        # moment ago.
        link.name = None
        card.on_item({'item': 'accountProfile', 'text': ''})
        check('with no name yet, nothing is opened', len(opened) == 2)
    finally:
        tank_button.open_url = original


def check_menu_click_reaches_the_link():
    """A menu entry nobody registered for opens its link.

    The bug this closes shipped in 0.12.0 and was invisible from here,
    because everything this file already checked was right: `item_url` built
    every address correctly. What was broken was one level up, the routing
    that decides who answers a click. A `return` had moved one level out, so
    any item that was a string -- which is all eleven of them -- was answered
    with "no handler claimed it" and then dropped. The menu opened, took the
    click, and did nothing at all, without a line in the log.

    So this checks the thing the player feels: a click arrives, and the entry
    that owns no prefix still reaches `open_item`.
    """
    from unicum.core.tank_button import button, sharing

    opened = []
    claimed = []
    before_handlers, before_open = dict(button._handlers), sharing.open_item
    try:
        button._handlers = {}
        button.follow_items('account', lambda args: claimed.append(args['item']))
        sharing.open_item = lambda item: opened.append(item)

        for item in ('specifications', 'performances', 'marks', 'history', 'videos',
                     'community', 'chatgpt', 'claude', 'scira', 'build', 'share'):
            sharing._on_item({'item': item})
        check('every menu entry reaches the link it opens',
              opened == ['specifications', 'performances', 'marks', 'history', 'videos',
                         'community', 'chatgpt', 'claude', 'scira', 'build', 'share'])

        opened[:] = []
        sharing._on_item({'item': 'accountProfile'})
        check('and an entry a mod registered for goes to that mod alone',
              claimed == ['accountProfile'] and opened == [])

        sharing._on_item({'item': 'log', 'text': 'hello'})
        check('a line for the log opens nothing', opened == [])
    finally:
        button._handlers = before_handlers
        sharing.open_item = before_open


def check_account_card_is_the_core_s():
    """The card draws and acts without the Twitch archive installed.

    The bug this closes, stated as the two halves it had: its script and
    stylesheet shipped in the Twitch mod, and its state and buttons lived
    in the Twitch garage panel. So the one mod whose whole job is the
    account could not show the card that links one.
    """
    import sys
    sys.path.insert(0, os.path.join(REPO, 'tools'))
    import mods
    from unicum.core.account_card import PREFIX
    from unicum.core.tank_button import button

    for asset in ('unicum/core/web/hangar/account_card.js',
                  'unicum/core/web/hangar/account_card.css'):
        check('%s ships with the core' % asset.split('/')[-1],
              mods.owner(asset) == 'core')

    button._handlers = {}
    button.follow_items(PREFIX, lambda args: None)
    check('the card claims its own messages',
          button.item_handler('accountProfile') is not None)
    check('and claims nothing of another mod',
          button.item_handler('twitchSend') is None)

    button._parts = {}
    button.set_state('account', {'account': {'linked': True}})
    button.set_state('twitch', {'shown': False})
    merged = {}
    for share in button._parts.values():
        merged.update(share)
    check('each contributor owns its own keys of the hangar state',
          merged == {'account': {'linked': True}, 'shown': False})


def check_state_reaches_a_later_model():
    """State published before the hangar exists still reaches it.

    The order is not ours to choose: the account card installs with the core,
    which is before the tank button, which is long before the garage draws a
    single menu. So the first thing it publishes is published to nobody, and
    what must not happen is for that to count as done.

    It did: the merge kept the part, found it unchanged on every tick after,
    and returned. The card drew its shell and never got its account, which is
    what a player saw as no card at all.
    """
    import weakref
    from unicum.core.tank_button import button

    class Model(object):
        def __init__(self):
            self.got = []

        def _setString(self, prop, text):
            self.got.append(text)

    held = button.live_models
    try:
        button._parts = {}
        button._pushed = weakref.WeakKeyDictionary()
        button.live_models = lambda: []
        part = {'account': {'linked': True, 'name': '_Winnie'}}
        button.set_state('account', part)
        check('publishing with nothing on screen keeps the part', button._parts['account'] == part)

        model = Model()
        button.live_models = lambda: [model]
        # The same part again: this is the tick a second later, and the only
        # thing that changed is that the hangar now has a model.
        button.set_state('account', part)
        check('and the next tick hands it to a model that has appeared since',
              len(model.got) == 1 and '_Winnie' in model.got[0])

        button.set_state('account', part)
        check('while a model that already has it is not written to again',
              len(model.got) == 1)

        button.set_state('twitch', {'shown': True})
        check('and another mod changing its part reaches it too',
              len(model.got) == 2 and '_Winnie' in model.got[1] and 'shown' in model.got[1])
    finally:
        button.live_models = held
        button._parts = {}
        button._pushed = weakref.WeakKeyDictionary()
