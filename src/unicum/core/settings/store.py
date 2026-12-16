"""The settings as the mod reads them, and the file they live in.

Reads the file when it changes and tells whoever asked. The mtime check is
how a change made outside the client -- a hand edit, or another of this mod's
own windows -- reaches the surfaces without a restart.
"""
from __future__ import absolute_import

import json
import logging
import os

from unicum.core.settings.defaults import (CAREER_ONLY, DEFAULTS, STORE, UPLOAD_KINDS,
                                           WINDOWS)
from unicum.core.settings.validating import (_merge, panel_size,
                                        twitch_channel, validate)

_logger = logging.getLogger('unicum.core.settings.store')

_CHECK_SECONDS = 1.0

class Settings(object):

    def __init__(self, session, store=STORE):
        self._session = session
        self._store = store
        self._listeners = []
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

        Every kind is present. A kind the account never answered is on, which
        is what every install did before the boxes existed and what a new
        account on a client where somebody else said no gets -- UNLESS an
        earlier build of this mod was told to stop that kind on this install,
        which `uploadsBefore` carries and `defaults.py` explains. That answer
        names no account, so it cannot be honoured for one account and
        ignored for the rest: it holds the kind off for everybody who has not
        answered for themselves.
        """
        answered = self._values['uploads'].get(str(account or self.account() or '')) or {}
        before = self._values['uploadsBefore']
        return dict((kind, bool(answered[kind]) if kind in answered
                     else before.get(kind, True) is not False)
                    for kind in UPLOAD_KINDS)

    def sends_loadouts(self):
        """Whether this client sends how the player has set its vehicles up.

        A box again since 2026-12-09, on by default, for the reason the
        defaults give: Wargaming's review asked for a control that stops this
        upload. Not gated on `enabled`, which turns off what the mod draws,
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

        On by default, and the box that turns it off is the player's answer
        to "nothing of my play leaves this client". Not gated on `enabled`:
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

        On by default. What the file carries is said in the mod's description
        and on the link screen rather than only here: everything this client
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

    def alt_only(self, surface):
        """Whether a surface waits for Alt: 'markers' above tanks, the 'panel' of players,
        the 'tab' screen or the 'loading' screen, team averages included, the battle
        'results', or the 'skirmishRoom'. A surface that never waits says so."""
        return self._values['altOnly'].get(surface, False)

    def minimap_names(self):
        """What the minimap writes beside a vehicle: one of MINIMAP_NAME_CHOICES."""
        return self._values['minimapNames']

    def room_sort(self):
        """The order a detachment list opens in: 'last', or one of ROOM_SORT_CHOICES."""
        return self._values['roomSort']

    def shows_auto_reload(self):
        """Whether reloads are announced at all."""
        return self._values['enabled'] and self._values['autoReload'] != 'off'

    def reload_floor(self):
        """The shortest reload announced in seconds; 0 is every one.

        Spacing them is a separate guard: the chat cooldown."""
        try:
            return float(self._values['reloadFloor'])
        except (TypeError, ValueError):
            return float(DEFAULTS['reloadFloor'])

    def announces_reload(self, magazine):
        """Whether this reload is announced: `magazine` for a clip or autoloader.

        A gun that fires one shell at a time reloads after every shot, which
        is a great deal of announcing; an autoloader only when its magazine
        runs out. So the two can be chosen apart.
        """
        if not self.shows_auto_reload():
            return False
        return self._values['autoReload'] == 'all' or bool(magazine)

    def twitch_channel(self, linked=''):
        """The Twitch channel to follow, or '' when there is none or the mod is off.

        The one typed in the settings wins; without one, `linked`, the channel
        the player linked to their account on unicum.gg.
        """
        if not self._values['enabled']:
            return ''
        return self._values['twitch']['channel'] or twitch_channel(linked)

    def shows_twitch_in_battle(self):
        """Whether the game's own battle chat carries the Twitch messages."""
        return self._values['enabled'] and self._values['twitch']['battleChat']

    def shows_twitch_window_in_battle(self):
        """Whether the chat panel stays up over the battle itself.

        Not the battle's loading screen: there the panel stands in for the one
        the queue screen took away, so the garage's half asks for it.
        """
        return self._values['enabled'] and self._values['twitch']['panel'] in ('battle', 'both')

    def shows_twitch_in_garage(self):
        """Whether the chat panel shows in the garage, and so in the queue."""
        return self._values['enabled'] and self._values['twitch']['panel'] in ('garage', 'both')

    def shows_team(self, mode, ally):
        """Whether a battle of this kind shows the allies' (or enemies') ratings and flags."""
        teams = self._values['modes'].get(mode, self._values['modes']['other'])
        return teams['allies' if ally else 'enemies']

    def shows_flags(self, surface):
        return self._values['enabled'] and self._values[surface]['flags']

    def metric(self, surface):
        """The mod's rating when this surface shows it, or None."""
        if self._values['enabled'] and self._values[surface]['rating']:
            return self._values['metric']
        return None

    def extra(self, name, surface):
        """Which window `name` ('battles' or 'winrate') is shown in here, or None.

        Tied to the surface drawing ANYTHING, not to it drawing a rating.
        They were tied to the rating at first, on the reasoning that they are
        read beside it. That was wrong in the one place it mattered: the
        contacts list and the profile show names and flags by default and no
        rating, so a player who asked for battle counts in the garage got
        them everywhere except the two garage screens they actually open.

        A surface turned off entirely still shows nothing, which is what
        "Nothing" in its dropdown means.
        """
        if not self.shows(surface):
            return None
        window = self._values.get(name)
        return window if window in WINDOWS else None

    def winrate_decimal(self):
        """Whether a win rate is drawn to a tenth of a point."""
        return self._values['winrateDecimal']

    def shows_average(self, surface):
        return self.metric(surface) is not None and self._values[surface].get('average', False)

    def shows(self, surface):
        """Whether the mod draws anything on this surface."""
        return self.shows_flags(surface) or self.metric(surface) is not None

    def window_of(self, metric):
        """The window this rating is read over: the career, or what was chosen.

        Wargaming's two are career figures and nothing else (CAREER_ONLY in
        defaults.py), so the 30-day choice does not reach them. Decided here
        rather than left to `Entry.rating`'s own fallback: that one is for a
        30-day value not computed YET, and reads as "this will fill in",
        while these two are never going to have one.
        """
        return 'total' if metric in CAREER_ONLY else self._values['window']

    def figures(self, surface):
        """What this surface's rows are about: 'career', 'tank' or 'both'.

        'career' for a surface that was never given the choice, so a caller
        can ask any of them without knowing which ones carry it.
        """
        return self._values[surface].get('figures', 'career')

    def rests_on_tank(self, surface):
        """Whether a row shows the tank when no key is held."""
        return self.figures(surface) == 'tank'

    def swaps_figures(self, surface):
        """Whether the extended info key (Alt) shows the other of the two.

        Only where both are wanted. Under 'career' the key has nothing to
        swap to and must not pretend otherwise -- that choice is also the one
        that asks the site for nothing.
        """
        return self.figures(surface) != 'career'

    def wants_vehicle(self, surface):
        """Whether this surface needs a per-vehicle record fetched at all.

        The read behind it is the heaviest this mod asks for, so a player who
        chose the career must never pay for it.
        """
        return self.figures(surface) != 'career'

    def vehicle_metric(self, surface):
        """The rating a per-vehicle figure on this surface uses, or None.

        The chosen one, unless it is one of Wargaming's two: those are career
        account figures and have no per-vehicle value at all (CAREER_ONLY in
        defaults.py), so a reader who chose PR would get a blank where the
        question is loudest. WNX stands in, which is the same fallback the
        site makes on its own per-vehicle surfaces.
        """
        metric = self.metric(surface)
        if metric is None:
            return None
        return 'wnx' if metric in CAREER_ONLY else metric

    def label(self, surface):
        """The surface's rating as named on screen: "30d WN8", or "WN8" for lifetime."""
        metric = self.metric(surface)
        if metric is None:
            return None
        prefix = '30d ' if self.window_of(metric) == 'recent' else ''
        return prefix + metric.upper()

    def rating(self, entry, surface):
        """A player's or clan's rating as chosen for this surface, or None."""
        metric = self.metric(surface)
        if entry is None or metric is None:
            return None
        return entry.rating(metric, self.window_of(metric))

    def on_change(self, listener):
        """Call listener() after every change. Listeners live as long as the session."""
        self._listeners.append(listener)

    def update(self, changes):
        """Apply and save changes; listeners run only when something changed.

        Changes are merged in at every level: {'battle': {'rating': False}}
        leaves the battle's flags as they were, and {'modes': {'ranked':
        {'enemies': False}}} leaves the ranked allies.
        """
        merged = self.values()
        _merge(merged, changes)
        values = validate(merged)
        if values == self._values:
            return
        self._values = values
        self._write()
        self._notify()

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
            return validate({}), None
        try:
            with open(self._store, 'rb') as handle:
                self._raw = json.load(handle)
        except (IOError, ValueError):
            _logger.exception('could not read %s, using the defaults and leaving the file as it is',
                              self._store)
            return validate({}), stamp
        return validate(self._raw), stamp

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
