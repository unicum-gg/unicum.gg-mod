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

from unicum.core.settings.defaults import DEFAULTS, UPLOAD_KINDS

_logger = logging.getLogger('unicum.core.settings.validating')

#: Each upload and the flat key that governed it before the answers were per
#: account: `sendLoadouts` and `sendReplays` up to 0.11.1, `sendBattles` up to
#: 0.7.1. One switch per install, so a file carrying any of them was written
#: by a build older than the map in `uploads`.
_BEFORE_KEYS = (('battles', 'sendBattles'),
                ('replays', 'sendReplays'),
                ('loadouts', 'sendLoadouts'))

#: The legacy flat keys `_uploads_before` reads and the migration then drops:
#: their answer lives in `uploadsBefore` now, so they must NOT be carried over
#: by the preserve-unknowns pass, which would otherwise keep them on disk for
#: good and undo the one thing the migration is there to do.
_CONSUMED_KEYS = frozenset(key for _, key in _BEFORE_KEYS)

#: Top-level dicts whose sub-keys a not-yet-registered section may own, so the
#: preserve-unknowns pass carries the unclaimed ones across the first write.
#: Only `altOnly` qualifies: the minimap section owns `altOnly['minimap']`
#: beside the ratings' own alt keys, and it registers after the core's first
#: write. A dict the core owns and validates in full (`uploads`, `contextMenu`)
#: is NOT here: its sub-keys are already final, and reviving one the validator
#: dropped -- a hand-edited `uploads` scalar it refused -- would undo that
#: validation and make `Settings.uploads()` raise `TypeError` on `kind in
#: answered`, taking the native page and the uploads down with it.
_SHARED_DICTS = frozenset(('altOnly',))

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
    values = {
        'enabled': _bool(raw.get('enabled'), DEFAULTS['enabled']),
        'tankButton': _bool(raw.get('tankButton'), DEFAULTS['tankButton']),
    }
    context_menu = raw.get('contextMenu') if isinstance(raw.get('contextMenu'), dict) else {}
    values['contextMenu'] = dict((key, _bool(context_menu.get(key), default))
                                 for key, default in DEFAULTS['contextMenu'].items())
    values['measurePerformance'] = _bool(raw.get('measurePerformance'),
                                         DEFAULTS['measurePerformance'])
    reviews = raw.get('reviews') if isinstance(raw.get('reviews'), dict) else {}
    values['reviews'] = dict((key, _bool(reviews.get(key), default))
                             for key, default in DEFAULTS['reviews'].items())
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
    for section in sections:
        # Deep-merged, not replaced: two sections can own different keys of one
        # top-level dict (minimap and statistics both have a key under altOnly),
        # and a plain update would let the second wipe the first's. The ratings
        # keys that used to be validated here -- metric, window, maxFlags, the
        # surfaces, the modes, altOnly -- are the Statistics section's, and the
        # legacy migration of a file written before they were choices went with
        # them (`statistics/settings.py`).
        _merge(values, section.validate(raw))
    # Preserve what a mod owns but has not registered yet, so its saved values
    # survive the first normalising write and reach the section when it
    # registers. The core builds `Settings` with no section (store.py), writes
    # the normalised file, and only then do the mods register (products.py): a
    # value dropped here is gone from disk before its owner can validate it.
    #
    # Scalars as well as dicts: a section's setting is often a scalar
    # (`roomSort`, `autoReload`, `reloadFloor`, `minimapNames`), and the
    # dict-only rule this replaced silently reset every one of them at the next
    # start. And one level down, but ONLY for the shared dicts (`_SHARED_DICTS`),
    # the extra keys of a dict a REGISTERED section only partly fills -- the
    # minimap's `altOnly['minimap']` beside the ratings' own alt keys -- which a
    # top-level check alone would drop once Statistics has claimed `altOnly`. A
    # key a section did set wins (its validation stands); only the ones no
    # section touched are carried over. A dict the core owns in full is left as
    # the validator left it: reviving a sub-key it dropped would undo its work.
    for key, value in raw.items():
        if key in _CONSUMED_KEYS:
            # A legacy flat upload key, already read into `uploadsBefore`: the
            # migration drops it, so it is not carried over here.
            continue
        if key not in values:
            values[key] = value
        elif key in _SHARED_DICTS and isinstance(value, dict) and isinstance(values.get(key), dict):
            for sub, sub_value in value.items():
                values[key].setdefault(sub, sub_value)
    return values

def _merge(target, changes):
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            _merge(target[key], value)
        else:
            target[key] = value

def _bool(value, default):
    return value if isinstance(value, bool) else default
