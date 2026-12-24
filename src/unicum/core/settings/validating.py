"""Turning whatever is on disk into settings this mod can trust.

`validate` is the only way in. It takes anything -- a file written by an older
build, a hand-edited dict, a value of the wrong type -- and answers a complete
set of settings, because every reader in the mod assumes every key is present
and of the right shape. A bad value keeps the default rather than raising: a
player who typed a word where a number goes should lose that one setting, not
the mod.
"""
from __future__ import absolute_import

import logging

from unicum.core.settings.defaults import (_RATED_BY_DEFAULT, _TWITCH_CHANNEL,
                                      AVERAGED, BATTLE_CHAT_CHOICES,
                                      DEFAULTS,
                                      EXTRAS, FIGURE_CHOICES, FIGURED,
                                      MAX_FLAGS, MAX_PANEL, METRICS,
                                      MIN_PANEL, MINIMAP_NAME_CHOICES, MODES,
                                      PANEL_CHOICES, ROOM_SORT_CHOICES,
                                      RELOAD_CHOICES, RELOAD_FLOOR_CHOICES, SURFACES,
                                      TEXT_SIZE_CHOICES, UPLOAD_KINDS, WINDOWS)

_logger = logging.getLogger('unicum.core.settings.validating')

def _reload_choice(raw):
    """The announcing choice; True and False are what it was before it was one."""
    if raw is True:
        return 'all'
    if raw is False or raw is None:
        return 'off'
    return raw if raw in RELOAD_CHOICES else DEFAULTS['autoReload']

def _reload_floor(raw):
    """The shortest reload announced; anything unknown is the default."""
    return raw if raw in RELOAD_FLOOR_CHOICES else DEFAULTS['reloadFloor']

def _minimap_names(raw):
    """The minimap label choice, falling back to the client's own."""
    return raw if raw in MINIMAP_NAME_CHOICES else DEFAULTS['minimapNames']

def _room_sort(raw):
    """The order the detachment list opens in, falling back to the player's own."""
    return raw if raw in ROOM_SORT_CHOICES else DEFAULTS['roomSort']

def _panel(twitch):
    """Where the chat panel shows.

    Two settings answered for it before this one: a tick box for the garage,
    and the window half of the battle chat's choice. A file written by either
    gives the same panel back, since every pair of the old two is one of the
    four here.
    """
    raw = twitch.get('panel')
    if raw in PANEL_CHOICES:
        return raw
    garage = _bool(twitch.get('garage'), DEFAULTS['twitch']['panel'] in ('garage', 'both'))
    battle = twitch.get('battle') in ('window', 'both')
    if garage and battle:
        return 'both'
    return 'garage' if garage else ('battle' if battle else 'off')


def _battle_chat(twitch):
    """Whether the game's own battle chat carries the Twitch messages.

    A tick box again, as it was before the panel's places were folded into
    the same choice. `battleChat` is read first and means now what it meant
    then, so the oldest files and the newest agree without a rule of their
    own; `battle` in between held both this and the panel.
    """
    raw = twitch.get('battleChat')
    if isinstance(raw, bool):
        return raw
    legacy = twitch.get('battle')
    if legacy in BATTLE_CHAT_CHOICES:
        return legacy in ('chat', 'both')
    return DEFAULTS['twitch']['battleChat']

def _text_size(twitch, key):
    """One chat text size step, falling back to the one that changes nothing."""
    raw = twitch.get(key)
    return raw if raw in TEXT_SIZE_CHOICES else DEFAULTS['twitch'][key]

#: Each upload and the flat key that governed it before the answers were per
#: account: `sendLoadouts` and `sendReplays` up to 0.11.1, `sendBattles` up to
#: 0.7.1. One switch per install, so a file carrying any of them was written
#: by a build older than the map in `uploads`.
_BEFORE_KEYS = (('battles', 'sendBattles'),
                ('replays', 'sendReplays'),
                ('loadouts', 'sendLoadouts'))

def _uploads_before(raw):
    """The uploads an earlier build was told to stop, which no account owns.

    `defaults.py` says why this is kept apart from `uploads` and why a kind
    named here stays off until the player says otherwise. This is the reading
    of the file, and it has three sources.

    The flat keys, each a plain refusal: `sendBattles`, `sendReplays`,
    `sendLoadouts`.

    `enabled: False`, but ONLY in a file that still carries one of those keys.
    In those builds that switch stopped the loadout and replay uploads as well
    as the drawing (0.11.1, `settings/store.py`: both reads were `enabled and
    ...`), so a player who left the mod off had stopped them, whatever the
    other keys said. Today `enabled` is about what the mod DRAWS and nothing
    else, which is why the flat key has to be there before it is read this
    way: without that guard, somebody who turns the mod off in 0.14 would come
    back to find the uploads held, on the strength of a meaning the switch has
    not had for three weeks.

    And what a previous pass already wrote here, so the answer survives the
    rewrite that normalises the file (`settings/store.py` writes the validated
    values the first time they differ from the raw ones, which is how the flat
    keys left the disk in the first place).
    """
    held = raw.get('uploadsBefore') if isinstance(raw.get('uploadsBefore'), dict) else {}
    before = dict((kind, False) for kind in UPLOAD_KINDS if held.get(kind) is False)
    for kind, key in _BEFORE_KEYS:
        if raw.get(key) is False:
            before[kind] = False
    if raw.get('enabled') is False and any(isinstance(raw.get(key), bool)
                                           for _, key in _BEFORE_KEYS):
        before['replays'] = False
        before['loadouts'] = False
    return before

def validate(raw, sections=()):
    """A complete, valid settings dict: defaults for anything missing or wrong.

    `sections` are the registered mod settings sections; each validates the
    keys it owns. A top-level dict a mod owns but has not registered yet is
    preserved untouched, so its saved values are not erased on the first write.
    """
    if not isinstance(raw, dict):
        raw = {}
    raw = _migrate(raw)
    values = {
        'enabled': _bool(raw.get('enabled'), DEFAULTS['enabled']),
        'metric': raw.get('metric') if raw.get('metric') in METRICS else DEFAULTS['metric'],
        'window': raw.get('window') if raw.get('window') in WINDOWS else DEFAULTS['window'],
        'battles': raw.get('battles') if raw.get('battles') in EXTRAS else DEFAULTS['battles'],
        'winrate': raw.get('winrate') if raw.get('winrate') in EXTRAS else DEFAULTS['winrate'],
        'winrateDecimal': _bool(raw.get('winrateDecimal'), DEFAULTS['winrateDecimal']),
        'maxFlags': DEFAULTS['maxFlags'],
        'tankButton': _bool(raw.get('tankButton'), DEFAULTS['tankButton']),
        'autoReload': _reload_choice(raw.get('autoReload')),
        'reloadFloor': _reload_floor(raw.get('reloadFloor')),
        'minimapNames': _minimap_names(raw.get('minimapNames')),
        'roomSort': _room_sort(raw.get('roomSort')),
    }
    alt_only = raw.get('altOnly') if isinstance(raw.get('altOnly'), dict) else {}
    values['altOnly'] = dict((key, _bool(alt_only.get(key), default))
                             for key, default in DEFAULTS['altOnly'].items())
    context_menu = raw.get('contextMenu') if isinstance(raw.get('contextMenu'), dict) else {}
    values['contextMenu'] = dict((key, _bool(context_menu.get(key), default))
                                 for key, default in DEFAULTS['contextMenu'].items())
    values['measurePerformance'] = _bool(raw.get('measurePerformance'),
                                         DEFAULTS['measurePerformance'])
    # The three uploads, per Wargaming account. Only accounts that have
    # answered are kept, and only the kinds they answered: an account absent
    # from the map sends all three, which is what every install did before
    # the boxes existed and what a new account gets.
    #
    # An account id is whatever the client gave us as a string of digits, so
    # a key that is not one is dropped rather than stored: the only thing
    # that could put one there is a hand edit, and a typo must not become an
    # entry that never matches an account and never gets cleaned up.
    uploads = raw.get('uploads') if isinstance(raw.get('uploads'), dict) else {}
    values['uploads'] = {}
    for account, chosen in uploads.items():
        account = str(account)
        if not account.isdigit() or not isinstance(chosen, dict):
            continue
        answered = dict((kind, bool(chosen[kind])) for kind in UPLOAD_KINDS
                        if isinstance(chosen.get(kind), bool))
        if answered:
            values['uploads'][account] = answered
    values['uploadsBefore'] = _uploads_before(raw)
    accounts = raw.get('accounts') if isinstance(raw.get('accounts'), dict) else {}
    values['accounts'] = dict((key, _bool(accounts.get(key), default))
                              for key, default in DEFAULTS['accounts'].items())
    twitch = raw.get('twitch') if isinstance(raw.get('twitch'), dict) else {}
    values['twitch'] = {'channel': twitch_channel(twitch.get('channel')),
                        'panel': _panel(twitch),
                        'battleChat': _battle_chat(twitch),
                        'garageCollapsed': _bool(twitch.get('garageCollapsed'),
                                                 DEFAULTS['twitch']['garageCollapsed']),
                        'garagePosition': _position(twitch.get('garagePosition')),
                        'garageSize': panel_size(twitch.get('garageSize')),
                        'battlePosition': _position(twitch.get('battlePosition')),
                        'panelText': _text_size(twitch, 'panelText'),
                        'battleText': _text_size(twitch, 'battleText')}
    modes = raw.get('modes') if isinstance(raw.get('modes'), dict) else {}
    values['modes'] = {}
    for mode in MODES:
        given = modes.get(mode) if isinstance(modes.get(mode), dict) else {}
        values['modes'][mode] = dict((team, _bool(given.get(team), default))
                                     for team, default in DEFAULTS['modes'][mode].items())
    max_flags = raw.get('maxFlags')
    if isinstance(max_flags, int) and not isinstance(max_flags, bool):
        values['maxFlags'] = min(max(max_flags, 1), MAX_FLAGS)
    for surface in SURFACES:
        given = raw.get(surface) if isinstance(raw.get(surface), dict) else {}
        # Not every key on a surface is a switch any more. One table rather
        # than a branch per key: a new choice declares its reader here and
        # the loop stays one line, and a key with no reader keeps the switch
        # behaviour that every other one has.
        values[surface] = dict((key, _SURFACE_READERS.get(key, _bool)(given.get(key), default))
                               for key, default in DEFAULTS[surface].items())
    for section in sections:
        values.update(section.validate(raw))
    # Preserve a top-level dict a migrated mod owns but has not registered yet,
    # so its saved values are not erased on the first normalising write.
    for key, value in raw.items():
        if key not in values and isinstance(value, dict):
            values[key] = value
    return values

def _figures_legacy(raw, migrated):
    """`onTank`, the switch this choice grew out of, read as a choice.

    It shipped for a day with no window of its own and no way to set it but
    a hand edit, which is exactly who is owed the migration: the file says
    `onTank: true` and means "the tank", and nothing else can mean that.
    """
    for surface in FIGURED:
        given = raw.get(surface)
        if not isinstance(given, dict) or 'figures' in given:
            continue
        if given.get('onTank') is True:
            section = dict(migrated.get(surface) or given)
            section['figures'] = 'tank'
            migrated[surface] = section
    return migrated


def _migrate(raw):
    """Read settings.json as earlier versions wrote it.

    First one switch per surface with global flags and ratings switches, then
    a rating per surface ("none", "wn8", ...). The one rating kept is the
    first a surface showed.
    """
    migrated = dict(raw)
    if any(isinstance(raw.get(s), bool) for s in SURFACES):
        for surface in SURFACES:
            shown = raw.get(surface) is not False
            rated = shown and raw.get('ratings') is not False and surface in _RATED_BY_DEFAULT
            migrated[surface] = {'flags': shown and raw.get('flags') is not False, 'rating': rated,
                                 'average': rated and raw.get('averages') is not False}
    chosen = [raw[s].get('rating') for s in SURFACES
              if isinstance(raw.get(s), dict) and raw[s].get('rating') in METRICS + ('none',)]
    if chosen:
        rated = [rating for rating in chosen if rating != 'none']
        if 'metric' not in raw and rated:
            migrated['metric'] = rated[0]
        for surface in SURFACES:
            section = dict(migrated[surface]) if isinstance(migrated.get(surface), dict) else {}
            if isinstance(section.get('rating'), basestring):
                section['rating'] = section['rating'] != 'none'
                migrated[surface] = section
    return _figures_legacy(raw, migrated)

def twitch_channel(value):
    """A Twitch channel name as typed, "#Name" or a channel URL, as its login; else ''."""
    if not isinstance(value, basestring):
        return ''
    login = value.strip().rstrip('/').split('/')[-1].lstrip('#').lower()
    return login if _TWITCH_CHANNEL.match(login) else ''

def _merge(target, changes):
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            _merge(target[key], value)
        else:
            target[key] = value

def _position(value):
    """[left, top] in rem where the player dragged the garage panel, or None for its own place."""
    if (isinstance(value, list) and len(value) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)):
        return [max(0, min(10000, int(v))) for v in value]
    return None

def panel_size(value):
    """[width, height] in rem the player resized the garage panel to, or None for its own."""
    if (isinstance(value, list) and len(value) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)):
        return [max(low, min(high, int(v)))
                for v, low, high in zip(value, MIN_PANEL, MAX_PANEL)]
    return None

def _bool(value, default):
    return value if isinstance(value, bool) else default


def _figures(value, default):
    return value if value in FIGURE_CHOICES else default


# Keys of a surface dict that are not switches, and how each is read.
_SURFACE_READERS = {'figures': _figures}
