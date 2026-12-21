"""Putting a rating and a flag on each name, on every battle surface.

The measuring is here as much as the drawing. Scaleform gives no way to ask
what a string will be once its inline images have loaded, so a width is
computed from the markup by `markup.markup_width`, and one guessed wrong is
a column that overlaps the next. A mixin, for the reason the battles package
gives: the entries, the session and the settings are read by both halves.
"""
from __future__ import absolute_import

import logging

from unicum.core import badges, modes, views
from unicum.statistics.battle.markup import absent_word, icon_markers, padded, row_width
from unicum.statistics.battle import averages
from unicum.statistics.battle.teams import TeamNames, default_order, tank_of
from unicum.core.api.entry import PLAYERS


def _widen(widest, column, value):
    """Keep the widest a column has had to hold."""
    from unicum.core import badge_png
    widest[column] = max(widest.get(column, 0), badge_png.width_of(value))

_logger = logging.getLogger('unicum.statistics.battle.drawing')

# The battle view's surfaces that can wait for Alt, in the order of its
# panelHidden, tabHidden and loadingHidden properties.
_ALT_SURFACES = ('panel', 'tab', 'loading')

# The client's own method for "resend the arena's description", which is where
# a team name lives. Private, so it carries the mangled name of its class,
# `BattleStatisticsDataController`.
_ARENA_DESCRIPTION = '_BattleStatisticsDataController__setArenaDescription'

# The statistics controller's methods whose data can carry each team's order:
# every exchange it adds sort ids to (stats_ctrl.py). Frags re-sort the teams
# too, in the Tab of a mode that orders by them.
_ORDERED = ('as_setVehiclesDataS', 'as_addVehiclesInfoS', 'as_updateVehiclesInfoS',
            'as_updateVehicleStatusS', 'as_setFragsS', 'as_updateVehiclesStatsS')

# "Not looked up yet", which None cannot say: None is the answer for a mode
# with no per-vehicle record at all, and asking the client again every pass
# because the honest answer was None would be a read per row per second.
_UNASKED = object()


def _arena():
    """The battle's arena data provider, or None outside a battle."""
    from helpers import dependency
    from skeletons.gui.battle_session import IBattleSessionProvider
    return dependency.instance(IBattleSessionProvider).getArenaDP()

class Drawing(TeamNames):
    """Putting ratings and flags on the battle surfaces."""

    def _publish(self):
        """Give the battle view the markers and the teams' order, when changed.

        Both are read from the arena each time rather than kept from the
        vehicles drawn, so a hot reload mid-battle draws them at once. The
        order the client last sent is kept, since a mode may sort its own
        way; until one arrives, the client's default order stands in.
        """
        # The view may have started drawing with no vehicle announced since,
        # in which case `_mark` has had no chance to notice. This runs on a
        # timer, so the rows marked before it was ready are taken back even
        # when nothing else happens in the battle. Before the early return,
        # and free unless a row is actually waiting.
        if views.html_team_names():
            self._take_back()
        view = views.battle_view()
        arena = _arena() if view is not None else None
        if arena is None:
            # Between battles: the next one sends its own order.
            self._order = {'leftItemsIDs': [], 'rightItemsIDs': []}
            self._received = set()
            self._published = None
            self._wg_mode = _UNASKED
            self._said_tanks = False
            self._signed = None
            return
        held = self.alt is not None and self.alt.down
        signature = self._signature(view, arena, held)
        if signature == self._signed:
            return
        self._signed = signature
        self._markers = {}
        self._drew_tank = 0
        shows = modes.team_filter(self._settings)
        self._widths = self._column_widths(arena, shows)
        for vInfo in arena.getVehiclesInfoIterator():
            if vInfo.isObserver() or not shows(vInfo.team):
                continue
            flags, badge = self._marker(getattr(vInfo.player, 'accountDBID', None),
                                        tank_of(vInfo))
            if flags or badge:
                self._markers[vInfo.vehicleID] = icon_markers(flags, badge)
        if len(self._received) < len(self._order):
            for key, ids in default_order(arena).items():
                if key not in self._received:
                    self._order[key] = ids
        # The client's Scaleform has no JSON to parse with.
        state = ('\n'.join('%s\t%s\t%d\t%s\t%d' % ((k,) + tuple(v))
                           for k, v in sorted(self._markers.items())),
                 ','.join(str(i) for i in self._order['leftItemsIDs']),
                 ','.join(str(i) for i in self._order['rightItemsIDs']))
        # The players panel, the Tab screen and the loading screen, each hidden
        # (averages included) while it waits for Alt and Alt is up.
        hidden = tuple(self._settings.alt_only(surface) and not held for surface in _ALT_SURFACES)
        state = state + hidden
        # By identity: a reloaded view's proxy can reuse the old one's address.
        if self._published is not None and self._published[0] is view and self._published[1] == state:
            return
        first = self._published is None
        # Also when the marker count changes, not only on the first publish:
        # the first one happens before the account ids come back, so it always
        # shows almost none and says nothing about what the screens are given
        # once the answers land.
        count = len(self._markers)
        if count != getattr(self, '_probed', None):
            self._probed = count
            first = True
        if self._drew_tank and not self._said_tanks:
            self._said_tanks = True
            _logger.info('Alt: %d row(s) on the tank they brought', self._drew_tank)
        if first:
            # One line per battle, saying what actually left Python: a screen
            # that draws nothing and a screen that was sent nothing are the
            # same silence in a log. `ready` is the one that matters, since a
            # view whose window never reaches LOADED never runs configUI, so
            # it searches no display tree and draws nothing, quietly.
            _logger.info('battle view: %d marker(s), %d left, %d right, '
                         'hidden panel/tab/loading=%s, ready=%s, status=%s',
                         len(self._markers),
                         len(self._order['leftItemsIDs']),
                         len(self._order['rightItemsIDs']),
                         '/'.join('1' if h else '0' for h in hidden),
                         views.BATTLE.ready(),
                         [getattr(w, 'windowStatus', '?') for w in views.BATTLE.windows()])
        # What Alt was showing a moment ago, to notice it changed.
        before = self._published[1][3:] if not first else None
        self._published = (view, state)
        try:
            view.markersText, view.leftIds, view.rightIds = state[:3]
        except Exception:
            _logger.exception('could not give the battle view its markers')
            # Not drawn, so not signed: the next pass must try again.
            self._signed = None
            return
        try:
            view.panelHidden, view.tabHidden, view.loadingHidden = hidden
            view.columnsText = self._column_header()
            view.leftAverage, view.rightAverage = averages.sides(self, arena, shows)
        except Exception:
            # A view whose class predates the properties, until the next battle.
            _logger.debug('the battle view has no hidden surfaces yet', exc_info=True)
        if first or hidden != before:
            # Names drawn before the view loaded carry the markers after them,
            # and a team average only exists in the name, so Alt changing what
            # a screen shows is what asks for one to be put there or dropped
            # (see _mark_teams).
            self._redraw()

    def _mark(self, component, vInfoVO):
        data = component.get()
        player = getattr(vInfoVO, 'player', None)
        if not modes.team_filter(self._settings)(getattr(vInfoVO, 'team', None)):
            return
        flags, badge = self._marker(getattr(player, 'accountDBID', None),
                                    tank_of(vInfoVO))
        if not getattr(self, '_probed_mark', False):
            self._probed_mark = True
            _logger.info('vehicle data: drawing=%s, flags=%d chars, badge=%d chars, '
                         'data is dict=%s, region before=%r',
                         views.html_team_names(), len(flags or ''), len(badge or ''),
                         isinstance(data, dict),
                         (data.get('region') if isinstance(data, dict) else None))
        vehicle_id = getattr(vInfoVO, 'vehicleID', None)
        # Beside the vehicle icon instead, drawn by the battle view.
        if views.html_team_names():
            self._inline.discard(vehicle_id)
            self._take_back()
            return
        # Left untouched without a marker, so a None stays None.
        if (flags or badge) and isinstance(data, dict):
            data['region'] = (data.get('region') or '') + flags + badge
            if vehicle_id:
                self._inline.add(vehicle_id)

    def _tank_mode(self):
        """The mode a tank's record is read over in this battle, or None.

        None where Wargaming publishes nothing per vehicle -- Frontline,
        Onslaught, Steel Hunter -- in which case no pair is ever asked for and
        no row ever changes.

        Held for the battle rather than read per row: it cannot change inside
        one, and this is asked once per player per pass. `_publish` clears it
        with the rest of the between-battles state.
        """
        if self._wg_mode is _UNASKED:
            self._wg_mode = modes.current_wg_mode()
        return self._wg_mode

    def _on_tank(self):
        """Whether the battle rows are showing the tank rather than the career.

        The surface's `figures` choice says which of the two a row rests on
        and Alt shows the other, so the key is a glance at the figure not
        currently drawn rather than the only road to one of them. Holding a
        key to read a number is fine for a second opinion and no way to read
        the number you came for. Under 'career' the key swaps nothing, which
        is the choice that also asks the site for nothing.

        One answer for the three surfaces, because they are drawn from one
        string of markers: the panel, the Tab screen and the loading screen
        are shown and hidden apart but read the same figures. Alt can swap
        only where at least one of them shows without it; where all three
        wait, the key is spent on revealing and the rows arrive as they rest.
        """
        at_rest = self._settings.rests_on_tank('battle')
        if self.alt is None or not self.alt.down:
            return at_rest
        if not self._settings.swaps_figures('battle'):
            return at_rest
        if not any(not self._settings.alt_only(surface) for surface in _ALT_SURFACES):
            return at_rest
        return not at_rest

    def _marker(self, account_id, tank_id=None):
        """(flags markup, rating badge markup), each '' when not shown.

        Holding Alt puts the row on the tank this player brought, in this
        mode, instead of their career. A swap rather than a second group of
        pills: the players panel column is the narrowest place these numbers
        have to fit, and two ratings side by side in it read as one number
        measured twice rather than two tanks' worth of truth.
        """
        if not self._settings.shows('battle'):
            return '', ''
        if not account_id:
            # Nothing is ever coming for them; say so, with the empty slots
            # every other row carries: a lone slot anchors by its own edge,
            # which put ANO under the battle count.
            rated = self._settings.metric('battle') is not None
            return '', (self._badges.absent_markup(absent_word(True, None, None, rated),
                                                   self._widths.get('rating', 0))
                        + self._badges.extras(None, self._settings, 'battle',
                                              compact=True, widths=self._widths))
        # An old answer is still drawn while a fresh one is fetched.
        if self._lookup.needs_fetch(PLAYERS, account_id):
            self._request(account_id)
        entry = self._lookup.get(PLAYERS, account_id)
        flags = ''
        if self._settings.shows_flags('battle'):
            flags = self._textures.markup(entry, self._settings['maxFlags'])
        mode = (self._tank_mode()
                if tank_id and self._settings.wants_vehicle('battle') else None)
        if mode is not None:
            # Asked for as the battle loads and not on the first press.
            # Waiting for the press was cheaper and put the whole wait where
            # it hurts: twenty or thirty seconds measured, timing out at the
            # client's thirty more often than not, which turns a key held for
            # a moment into a key held for nothing.
            if self._lookup.needs_vehicle(account_id, tank_id, mode):
                self._request_vehicle(account_id, tank_id, mode)
            if self._on_tank():
                record = self._lookup.vehicle(account_id, tank_id, mode)
                drawn = self._badges.vehicle(record, self._settings, 'battle',
                                             widths=self._widths)
                if drawn:
                    self._drew_tank += 1
                # Nothing in hand, or nothing stored about this tank: the
                # career rating in plain grey instead of an empty column. A
                # blank row answers with silence, and silence reads exactly
                # like the mod being broken, which is how its first evening read.
                return flags, self._row(
                    drawn or self._badges.plain(entry, self._settings, 'battle'))
        # Compact: the narrowest place any of these numbers has to fit.
        width = self._widths.get('rating', 0)
        word = absent_word(False, entry, self._settings.rating(entry, 'battle'),
                           self._settings.metric('battle') is not None)
        rating = (self._badges.absent_markup(word, width) if word
                  else self._badges.rating(entry, self._settings, 'battle', width))
        return flags, self._row(
            rating
            + self._badges.extras(entry, self._settings, 'battle',
                                  compact=True, widths=self._widths))

    def _row(self, markup):
        """A row's figures, a short one made up to the width of the columns.

        A row of badges needs nothing done to it: every slot it is built
        from is drawn to its column, an empty slot included, so it already
        measures the whole set. This is for the rows that are text instead
        -- see `padded`.
        """
        return padded(markup, row_width(self._widths), self._badges.spacer)

    def _column_widths(self, arena, shows):
        """The width each figure's column needs: its widest value on screen.

        A column is one width for every badge in it, and that width is not
        knowable from one row -- 2 442 and 896 are eight pixels apart, and a
        list of badges each drawn to its own figure lines up nowhere.

        The widest ON SCREEN, not the widest a figure can ever be. "9 999"
        is twenty pixels wider than "8", so padding every count to the
        largest a count can be would carry that on every row of a battle
        whose counts are all two digits -- in the narrowest column this mod
        draws.

        This walks the roster the same way `_marker` does, and has to keep
        doing so: a figure measured here and a figure drawn there that
        disagree give a column sized for something it does not hold. The
        check in tools/checks compares the two over a roster.
        """
        widest, rates = {}, self._settings.metric('battle') is not None
        on_tank = self._on_tank()
        metric = self._settings.vehicle_metric('battle')
        decimal = self._settings.winrate_decimal()
        winrate_window = self._settings.extra('winrate', 'battle')
        battles_window = self._settings.extra('battles', 'battle')
        for vInfo in arena.getVehiclesInfoIterator():
            if vInfo.isObserver() or not shows(vInfo.team):
                continue
            account_id = getattr(vInfo.player, 'accountDBID', None)
            if not account_id:
                _widen(widest, 'rating', absent_word(True, None, None, rates))
                continue
            entry = self._lookup.get(PLAYERS, account_id)
            tank_id = tank_of(vInfo)
            mode = (self._tank_mode()
                    if tank_id and self._settings.wants_vehicle('battle') else None)
            record = (self._lookup.vehicle(account_id, tank_id, mode)
                      if on_tank and mode is not None else None)
            if record is not None and record.known:
                value = record.rating(metric) if metric else None
                if value is not None:
                    _widen(widest, 'rating', int(round(value)))
                elif record.winrate is not None:
                    _widen(widest, 'rating', badges.winrate(record.winrate, decimal))
                if record.battles:
                    _widen(widest, 'battles', badges.count(record.battles))
                continue
            value = self._settings.rating(entry, 'battle')
            if value is not None:
                _widen(widest, 'rating', int(round(value)))
            else:
                _widen(widest, 'rating', absent_word(False, entry, None, rates))
            if entry is None or not entry.known:
                continue
            if winrate_window is not None:
                found = entry.stat('winrate', winrate_window)
                if found is not None:
                    _widen(widest, 'winrate', badges.winrate(found, decimal))
            if battles_window is not None:
                found = entry.stat('battles', battles_window)
                if found is not None:
                    _widen(widest, 'battles', badges.count(found))
        return widest

    def _redraw(self):
        """Resend the arena description, which is what carries a team average.

        **Deliberately NOT `invalidateArenaInfo`.** That one resends the arena
        description AND the whole vehicles collection, and the second half is
        destructive to other mods: `invalidateVehiclesInfo` / `-Stats` push a
        new data provider into the players panel's lists, which re-binds every
        item renderer. Mods that graft their own Flash fields onto those
        renderers -- a spotted indicator, a hit-point label -- lose them, and
        since they build those once and never listen for an invalidation, they
        never come back. Holding Alt once showed everything, letting go took
        their labels away for the rest of the battle.

        Nothing we draw needs the vehicles resent. The players' notes are
        hidden by the view itself through `panelHidden` and friends; only a
        team average has to be written into the client's own team name field,
        and `__setArenaDescription` is exactly the half that resends it. It
        calls `as_setArenaInfoS`, which this mod already wraps, so the average
        is put back by the same path as always.

        Falls back to the whole invalidation on a client that has renamed the
        method: a team average that costs another mod its labels is still
        better than one that never appears, and the fallback is visible in the
        log rather than silent.
        """
        for controller in list(self._controllers):
            try:
                describe = getattr(controller, _ARENA_DESCRIPTION, None)
                if describe is not None:
                    describe()
                else:
                    _logger.info('no %s on this client, falling back to the '
                                 'full invalidation', _ARENA_DESCRIPTION)
                    controller.invalidateArenaInfo()
            except Exception:
                _logger.exception('could not redraw the battle statistics')
