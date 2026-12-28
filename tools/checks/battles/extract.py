# -*- coding: utf-8 -*-
"""What one battle's results turn into: the battle and its vehicles, a vehicle
that respawned over many lives, and a vehicle that fought in many tanks."""
from __future__ import absolute_import

from checks.common import check
from checks.battles._helpers import RESULTS, ARENA


def check_battles():
    from unicum.core.battles.extract import SURVIVED, payload
    from unicum.core.battles.naming import client_version, cluster

    check('the cluster comes out of the results\' own replayURL',
          cluster(RESULTS['personal']['avatar']['replayURL']) == 'EU-202')
    check('a battle with no recording on the server has no cluster',
          cluster(None) is None and cluster('') is None and cluster('nonsense') is None)

    # The exe reports 2.4.0.0 for every 2.4.0.x, and the difference between
    # 2.4.0.1 and 2.4.0.2 is what decides whether a replay still plays.
    check('the client version is read to its last part, non-breaking spaces and all',
          client_version(u'World\xa0of\xa0Tanks v.2.4.0.1 #952') == '2.4.0.1')
    check('a byte string with a UTF-8 non-breaking space reads the same',
          client_version(u'World\xa0of\xa0Tanks v.2.4.0.1 #952'.encode('utf-8')) == '2.4.0.1')
    check('an unreadable version is left out',
          client_version(None) is None and client_version('World of Tanks') is None)

    battle = payload(RESULTS, ARENA, '2.4.0.1')
    check('the battle id crosses as text, every digit of it',
          battle['arenaUniqueId'] == '19011738950705142')
    check('the start is the battle\'s own, from the server',
          battle['startedAt'] == 1790451702)
    check('the map and the gameplay are the ones the client named',
          battle['mapName'] == '59_asia_great_wall' and battle['gameplayId'] == 'ctf')
    check('the mode, length, winner and ending come from the results',
          (battle['battleType'], battle['duration'], battle['winnerTeam'],
           battle['finishReason']) == (1, 245, 1, 1))
    check('the cluster and the client version ride along',
          battle['server'] == 'EU-202' and battle['clientVersion'] == '2.4.0.1')

    survivor, casualty = battle['vehicles']
    check('the vehicles come out in a stable order, by their battle id',
          [vehicle['id'] for vehicle in battle['vehicles']] == [13089208, 13089212])
    check('a vehicle keeps its account, team and tank',
          (survivor['account'], survivor['team'], survivor['tank']) == (531280131, 1, 6209))
    check('the game\'s own words are renamed to ours, not passed through',
          (survivor['damage'], survivor['track'], survivor['hits'],
           survivor['blocked']) == (4374, 59, 14, 0))
    # The two the schema was wrong about until real battles were read.
    check('a survivor is -1, not 0',
          survivor['deathReason'] == SURVIVED and survivor['health'] == 2200)
    check('a casualty\'s reason can be 0, and their health can be negative',
          casualty['deathReason'] == 0 and casualty['health'] == -3)
    # Empty on about 99 of every 100 vehicles, so the key is absent rather
    # than an empty list repeated thirty times.
    check('a vehicle that won no medal carries no medals key',
          'medals' not in survivor and 'medals' not in casualty)

    with_medals = dict(RESULTS['vehicles']['13089208'][0])
    with_medals['achievements'] = [1614, 521, 1616]
    decorated = payload(
        dict(RESULTS, vehicles={'13089208': [with_medals]}), ARENA, 'v')
    check("the medals a battle awarded ride along, by the game's own ids",
          decorated['vehicles'][0]['medals'] == [1614, 521, 1616])

    rich = dict(RESULTS['vehicles']['13089212'][0])
    rich.update({'sniperDamageDealt': 640, 'noDamageDirectHitsReceived': 7,
                 'mileage': 1830, 'killerID': 13089208, 'healthRepair': 0,
                 'tkills': 1, 'explosionHitsReceived': 2})
    line = payload(dict(RESULTS, vehicles={'13089212': [rich]}),
                   ARENA, 'v')['vehicles'][0]
    check('the rest of what the game shows about a player rides along',
          (line['sniper'], line['bounced'], line['mileage']) == (640, 7, 1830))
    check('allies destroyed and splash hits taken ride along',
          (line['teamKills'], line['splashReceived']) == (1, 2))
    check('who destroyed them is named, by their battle vehicle id',
          line['killer'] == 13089208)
    # Thirty vehicles carrying ten zeroes each would be a third of the
    # payload spent saying nothing.
    check('a figure that is zero is not sent at all',
          'repaired' not in line and 'splash' not in line
          and 'teamDamage' not in line)

    check('results that describe no battle are not sent',
          payload(None, ARENA, 'v') is None
          and payload({}, ARENA, 'v') is None
          and payload(RESULTS, None, 'v') is None)
    # The arena cache answers nothing for an arena this client does not know,
    # and a battle whose map we cannot name is one nobody could read back.
    check('a battle whose arena the client cannot name is not sent',
          payload(RESULTS, (None, None), 'v') is None)


def check_battle_lives():
    """A vehicle that respawned did all of it, and the battle ended on one life."""
    from unicum.core.battles.extract import SURVIVED, payload

    base = RESULTS['vehicles']['13089212'][0]
    # Two deaths, the longer of them carrying a killer.
    longer = dict(base, killerID=13089208)
    shorter = dict(base, damageDealt=500, lifeTime=80, deathReason=2,
                   health=0, maxHealth=1800, xp=40)
    results = dict(RESULTS, vehicles={'13089212': [longer, shorter]})

    vehicle = payload(results, ARENA, 'v')['vehicles'][0]
    check('the deeds of every life are added up',
          vehicle['damage'] == 1372 and vehicle['lifeTime'] == 190 and vehicle['xp'] == 76)
    # The client hands the records over in no order of its own, so what the
    # battle left them cannot be read off the last of them.
    check('with no life surviving, the longest one answers for how it left them',
          vehicle['deathReason'] == 0 and vehicle['health'] == -3
          and vehicle['killer'] == 13089208)
    check('and the whole vehicle is the same whichever order they arrived in',
          payload(dict(RESULTS, vehicles={'13089212': [shorter, longer]}),
                  ARENA, 'v')['vehicles'][0] == vehicle)
    # Measured on one Frontline battle: 8 of the 44 vehicles that had a
    # surviving life were handed it over FIRST. Read as the last record, they
    # were reported destroyed, by the killer of a life they had already
    # respawned out of.
    alive = dict(base, deathReason=SURVIVED, health=900, lifeTime=20)
    survived = payload(dict(RESULTS, vehicles={'13089212': [alive, shorter]}),
                       ARENA, 'v')['vehicles'][0]
    check('a vehicle alive at the end reads as alive, wherever that life sits',
          survived['deathReason'] == SURVIVED and survived['health'] == 900
          and 'killer' not in survived)
    check('the biggest tank they fielded is the one reported',
          vehicle['maxHealth'] == 2500)
    # The economy exists for the reporting client alone: the results carry
    # it under `personal.<vehicle>` and the other twenty-nine players have
    # none of it at any price.
    earned = dict(RESULTS, personal={
        'avatar': {'replayURL': ''},
        '16897': {'originalCredits': 37524, 'subtotalCredits': 56286,
                  # Tuples, because that is what the client hands over: its
                  # own results schema declares both as `tuple` and DictPacker
                  # keeps the type. This fixture held lists, having been lifted
                  # out of a .wotreplay whose second block is JSON, and that
                  # one difference let a release ship with no ammunition or
                  # supplies cost on any battle.
                  'autoRepairCost': 2120, 'autoLoadCost': (32875, 0),
                  'autoEquipCost': (6000, 0, 0), 'credits': 64729,
                  'originalXP': 1077, 'premiumVehicleXP': 485, 'xp': 3959,
                  'freeXP': 174, 'tmenXP': 2455, 'crystal': 0,
                  'originalFreeXP': 68, 'wotPlusCredits': 10356,
                  'wotPlusXP': 203, 'piggyBank': 17087,
                  'dailyXPFactor10': 20, 'isPremium': True},
    })
    own = payload(earned, ARENA, 'v')['personal']
    check('what the battle earned the reporting player rides along',
          (own['creditsBase'], own['credits'], own['xp'], own['crewXp'])
          == (37524, 64729, 3959, 2455))
    check('a cost reported as [credits, gold] is read as its credits half',
          (own.get('ammoCost'), own.get('suppliesCost')) == (32875, 6000))
    check("the game's report lines beyond the totals ride along",
          (own['freeXpBase'], own['creditsWotPlus'], own['xpWotPlus'],
           own['piggyBank']) == (68, 10356, 203, 17087))
    check('the first victory of the day is sent as its factor',
          own['xpDailyFactor'] == 20)
    plain = dict(earned, personal={'avatar': {}, '16897': dict(
        earned['personal']['16897'], dailyXPFactor10=10)})
    check('a battle that was not the first victory carries no factor',
          'xpDailyFactor' not in payload(plain, ARENA, 'v')['personal'])
    check('a figure that is zero is left out of the economy too',
          'bonds' not in own and 'creditsBooster' not in own)
    check('the premium account is said once, not as a factor',
          own['premium'] is True)
    # Every other player in the battle has no economy at all.
    check('a battle with no personal block carries no economy',
          'personal' not in payload(RESULTS, ARENA, 'v'))

    check('a bot has no account to name',
          'account' not in payload(
              {'arenaUniqueID': 1, 'common': {'arenaCreateTime': 1, 'bonusType': 1},
               'vehicles': {'7': [{'team': 1, 'typeCompDescr': 1, 'maxHealth': 1}]}},
              ARENA, 'v')['vehicles'][0])


def check_battle_tanks():
    """A Frontline vehicle names every tank it fought in, and earns for all of them."""
    from unicum.core.battles.extract import SURVIVED, payload

    # The shape the client hands over for a player who respawned in two other
    # tanks: one record per tank under the same vehicle id.
    base = RESULTS['vehicles']['13089208'][0]
    progetto = dict(base, typeCompDescr=56097, damageDealt=6817, kills=2,
                    lifeTime=600, deathReason=0, xp=900)
    second = dict(base, typeCompDescr=7169, damageDealt=4000, kills=1,
                  lifeTime=400, deathReason=1, xp=500)
    third = dict(base, typeCompDescr=4929, damageDealt=2158, kills=0,
                 lifeTime=164, deathReason=SURVIVED, xp=300)
    # Handed over with the surviving life first, as the client really does.
    results = dict(RESULTS, vehicles={'13089208': [third, progetto, second]})
    vehicle = payload(results, ARENA, 'v')['vehicles'][0]
    # Biggest share first, and deliberately not a guess at the order they were
    # played: a list read top to bottom reads as a sequence, and the data holds
    # no sequence. The one chronology in it, that the surviving tank was the
    # last, is on each entry as its own deathReason.
    check('every tank of a respawning vehicle is named, biggest share first',
          [one['tank'] for one in vehicle['tanks']] == [56097, 7169, 4929])
    check('in that order whatever order the client handed them over in',
          payload(dict(RESULTS, vehicles={'13089208': [second, third, progetto]}),
                  ARENA, 'v')['vehicles'][0]['tanks'] == vehicle['tanks'])
    check('and the vehicle reads as the surviving life left it',
          vehicle['deathReason'] == SURVIVED)
    check('each tank carries its own share of the battle',
          [one['damage'] for one in vehicle['tanks']] == [6817, 4000, 2158]
          and [one['deathReason'] for one in vehicle['tanks']] == [0, 1, SURVIVED])
    check('the totals are still the whole battle',
          vehicle['damage'] == 12975 and vehicle['kills'] == 3)
    check('a vehicle that fought in one tank carries no breakdown',
          all('tanks' not in one for one in payload(RESULTS, ARENA, 'v')['vehicles']))

    one = {'originalCredits': 10000, 'credits': 20000, 'xp': 900,
           'autoLoadCost': (3000, 0), 'damageRating': 64, 'dailyXPFactor10': 20}
    two = {'originalCredits': 5000, 'credits': 8000, 'xp': 500,
           'autoLoadCost': (1000, 0), 'damageRating': 80, 'dailyXPFactor10': 10}
    earned = payload(dict(results, personal={
        'avatar': {}, 56097: one, 7169: two}), ARENA, 'v')['personal']
    check('the economy of every tank played is added up, as the game does',
          (earned['creditsBase'], earned['credits'], earned['xp'],
           earned['ammoCost']) == (15000, 28000, 1400, 4000))
    check('a factor is not added up',
          earned['xpDailyFactor'] == 20)
    check('a mark of excellence is not sent when there is no saying whose gun it is',
          'markPercent' not in earned)
    single = payload(dict(results, personal={'avatar': {}, 56097: one}),
                     ARENA, 'v')['personal']
    check('a battle in one tank still sends its mark',
          single['markPercent'] == 64)
