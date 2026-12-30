"""The settings as the mod reads them, and the file they live in.

Reads the file when it changes and tells whoever asked. The mtime check is
how a change made outside the client -- a hand edit, or another of this mod's
own windows -- reaches the surfaces without a restart.
"""
from __future__ import absolute_import

import json
import logging
import os

from unicum.core.settings.defaults import DEFAULTS, STORE, UPLOAD_KINDS
from unicum.core.settings.reading import Reading
from unicum.core.settings.validating import _merge, validate

_logger = logging.getLogger('unicum.core.settings.store')

_CHECK_SECONDS = 1.0

class Settings(Reading):

    def __init__(self, session, store=STORE):
        self._session = session
        self._store = store
        self._listeners = []
        self._sections = []
        self._values, self._stamp = self._read()
        # Written when missing, or to normalise what was read; never over a
        # file that did not parse, which holds the player's edits.
        if self._stamp is None or (self._raw is not None and self._values != self._raw):
            self._write()

    def install(self):
        self._session.repeat(_CHECK_SECONDS, self._check)
        _logger.info('loaded %s', self._values)

    def __getitem__(self, key):
        return self._values[key]

    def values(self):
        return json.loads(json.dumps(self._values))

    def shows_tank_button(self):
        return self._values['enabled'] and self._values['tankButton']

    def shows_review_prompt(self):
        """Whether the garage may offer to collect an opinion on the selected tank.

        Only the offer. The editor opens from the tank menu whatever this says,
        because that is a player asking rather than the mod asking.
        """
        return self._values['enabled'] and self._values['reviews']['prompt']

    def shows_context_menu(self, kind):
        """Whether the right-click entries are drawn on 'players' or on 'vehicles' menus."""
        return self._values['enabled'] and self._values['contextMenu'].get(kind, True)

    def account(self):
        """The Wargaming account this client is logged in with, or None.

        Asked of the client every time rather than followed: this object has
        no session to hear a login on, and the three upload answers below are
        read often enough that a stale one would mean sending an account's
        battles under another account's choice.
        """
        try:
            from unicum.core.game_link.proof import current_account_id
            return current_account_id()
        except Exception:
            _logger.exception('could not read which account is logged in')
            return None

    def uploads(self, account=None):
        """What one account has answered about the three uploads: {kind: bool}.

        Every kind is present, and every kind is OFF for an account that has
        not linked: an account that has answered nothing sends nothing, so a
        client linked only for Twitch, or not linked at all, uploads none of
        its play. Linking the account turns all three on at once; the three
        boxes in the settings turn each one back off. The site receives a kind
        only while the player has it on.

        `uploadsBefore` is left in the defaults for the files that still carry
        it, from a build that held one flat per-install switch; it says nothing
        a plain off does not say now.
        """
        answered = self._values['uploads'].get(str(account or self.account() or '')) or {}
        return dict((kind, bool(answered.get(kind, False))) for kind in UPLOAD_KINDS)

    def sends_loadouts(self):
        """Whether this client sends how the player has set its vehicles up.

        A box again since 2026-12-09, off until the player turns it on, for the
        reason the defaults give: Wargaming's review asked that the uploads stay
        off until players enable them. Not gated on `enabled`, which turns off
        what the mod draws,
        and not the same thing as the site's Hide my loadouts from my page,
        which keeps them counting towards what the site can say about a tank
        while taking them off the page that names the player. This one means
        the site never receives them.

        A withdrawal already owed is still honoured either way:
        `loadouts/uploader.py` reads it from its own store, not from here.
        """
        return self.uploads()['loadouts']

    def sends_battles(self):
        """Whether this client sends the battles it played.

        Off until the player turns it on, the box being their answer to "send
        my play to the site". Not gated on `enabled`:
        that switch turns off what the mod draws, and an upload is not
        something it draws. The site's `hideBattles` is a different question
        and stays where it is: it takes them off the page, this stops them
        being sent at all.
        """
        return self.uploads()['battles']

    def sends_replays(self):
        """Whether this client also sends the replay file of those battles.

        AND the battles, because a replay is sent as part of one: the battle
        is written down first, that is what makes its file wanted
        (`battles/reporter.offer`), and the site asks for the file against
        the battle it already holds. With the battles off nothing was ever
        collected anyway; saying so here means the answer is the same
        wherever it is read, and a reader of this file does not have to
        follow two modules to find out that one box turns off two things.

        The window keeps the two boxes a pair both ways
        (`settings_window/codec._pair_the_replays`): unticking the battles
        unticks this one, and ticking this one ticks the battles back on.
        This guard is what is left for a settings.json edited by hand.

        Off until the player turns it on. What the file carries is said in the
        mod's description rather than only here: everything this client
        saw, the battle chat included, which is what the other twenty-nine
        typed as well as what this player typed. Turning it off costs the 3D
        view of the battle, which needs shell paths and hit geometry that
        cannot be collected after the fact, so a battle whose replay nobody
        sent can never gain one.
        """
        answered = self.uploads()
        return answered['replays'] and answered['battles']

    def measures_performance(self):
        """Whether the mod is timing itself. Not gated on `enabled`: a mod
        being turned off is exactly when somebody wants to compare."""
        return self._values['measurePerformance']

    def on_change(self, listener):
        """Call listener() after every change; returns what forgets it again.

        The settings belong to the core, which keeps running when a mod is
        stopped on its own -- `unicum.stop('statistics')` closes that
        session and leaves the core's alone. A listener left behind is that
        stopped mod's bound method, held here for the rest of the client's
        run and called on every setting the reader touches, with the object
        behind it already torn down.

        Hand the returned callable to the subscriber's own
        `session.on_close`, per AGENTS.md: every subscription goes through
        the Session given to install(). `RatingScales.on_change` says the
        same thing for the same reason, and the two subscriptions sit one
        line apart in the surfaces that take both.
        """
        self._listeners.append(listener)

        def forget():
            try:
                self._listeners.remove(listener)
            except ValueError:
                pass

        return forget

    def update(self, changes):
        """Apply and save changes; listeners run only when something changed.

        Changes are merged in at every level: {'battle': {'rating': False}}
        leaves the battle's flags as they were, and {'modes': {'ranked':
        {'enemies': False}}} leaves the ranked allies.
        """
        merged = self.values()
        _merge(merged, changes)
        values = validate(merged, self._sections)
        if values == self._values:
            return
        self._values = values
        self._write()
        self._notify()

    def add_section(self, section):
        """Take a mod's settings section when it installs: register it, validate
        its keys from what the file already held, and tell every listener.

        The core imports no mod, so a mod reaches in here instead -- the one
        direction the boundaries allow. Re-registering the same key (a hot
        reload) replaces rather than stacks. The player's saved values for the
        section survive because `validate` preserved its key until now.
        """
        self._sections = [s for s in self._sections if s.KEY != section.KEY]
        self._sections.append(section)
        # Validate the CURRENT effective values, not the raw file. The section's
        # own saved keys were preserved into them unvalidated (validating.py)
        # for it to read now, and a setting applied through an earlier `update`
        # whose write failed (IOError, caught) lives only in them -- validating
        # `_raw` would restore the stale on-disk value over it.
        self._values = validate(self._values, self._sections)
        # A file that exists but did not parse is kept, never overwritten with
        # defaults, and no listener is told: the constructor makes the same
        # promise (it skips its own write then), and a stale listener from an
        # earlier session -- the accounts capture among them -- would act on the
        # notify and delete its file. A missing file (no stamp) is a first run,
        # which is written.
        if self._raw is None and self._stamp is not None:
            return
        self._write()
        self._notify()

    def drop_section(self, key):
        """Forget a section when its mod stops; its saved values stay on disk."""
        self._sections = [s for s in self._sections if s.KEY != key]

    def sections(self):
        """Every registered settings section, for the window and the codec."""
        return tuple(self._sections)

    def _check(self):
        """Pick up a hand edit of the file."""
        stamp = _mtime(self._store)
        if stamp is None or stamp == self._stamp:
            return
        values, self._stamp = self._read()
        if self._raw is None:
            # A typo mid-edit: keep what is on screen until the file parses.
            return
        if values != self._values:
            self._values = values
            _logger.info('settings.json changed: %s', values)
            self._notify()

    def _notify(self):
        for listener in list(self._listeners):
            try:
                listener()
            except Exception:
                _logger.exception('a surface failed to apply the new settings')

    def never_set(self, name):
        """Whether the file on disk has never carried `name`.

        Not "is it at its default": a player who turned something off wrote
        the default, and the value alone cannot tell them apart."""
        return not isinstance(self._raw, dict) or name not in self._raw

    def _read(self):
        """The validated settings and the file's stamp; keeps what was on disk in _raw."""
        self._raw = None
        stamp = _mtime(self._store)
        if stamp is None:
            return validate({}, self._sections), None
        try:
            with open(self._store, 'rb') as handle:
                self._raw = json.load(handle)
        except (IOError, ValueError):
            _logger.exception('could not read %s, using the defaults and leaving the file as it is',
                              self._store)
            return validate({}, self._sections), stamp
        return validate(self._raw, self._sections), stamp

    def _write(self):
        try:
            directory = os.path.dirname(self._store)
            if directory and not os.path.isdir(directory):
                os.makedirs(directory)
            with open(self._store, 'wb') as handle:
                json.dump(self._values, handle, indent=2, sort_keys=True)
            self._stamp = _mtime(self._store)
            self._raw = self.values()
        except (IOError, OSError):
            _logger.exception('could not write %s', self._store)

def _mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return None
