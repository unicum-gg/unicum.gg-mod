"""The average this mod writes into each team's name.

A team name is the client's own field and the only place in a battle where
something can be said about a side rather than about a player. What goes in
it is a mean of the same figures the rows carry, so the line reads as its
rows do: the chosen rating, and the win rate beside it when the rows show
one.

Kept apart from the markers because it travels differently: the markers are
republished on a timer into a view the mod owns, while this rides in the
client's own arena description and is only resent when that description is
(see `_redraw` in drawing.py).
"""
from __future__ import absolute_import

import logging

from unicum.core import badges, modes, views
from unicum.core.api.entry import PLAYERS

_logger = logging.getLogger('unicum.statistics.battle.teams')

# The battle screens that show a team average: the players panel does not.
# Read by `_mark_teams`, which puts nothing in a team name while all of them
# are waiting for Alt.
_AVERAGE_SURFACES = ('tab', 'loading')


def tank_of(vInfo):
    """The vehicle id Wargaming keys its own per-vehicle statistics on, or None.

    `compactDescr` is that id: the same number the site stores a tank
    snapshot under, so a pair asked for here and a row stored there are the
    same tank without a translation table in between.

    Here rather than in drawing.py because both halves want it and this is
    the half the other one imports.
    """
    return getattr(getattr(vInfo, 'vehicleType', None), 'compactDescr', None)


def default_order(arena):
    """Each team's vehicle ids as the client sorts them for its screens.

    What TeamsSortedIDsComposer sends: sorted by VehicleInfoSortKey, without
    observers. Stands in until the client sends its own, which a mode may
    sort its own way.
    """
    from gui.battle_control.arena_info import vos_collections

    def ids(collection):
        return [vehicle_id for vehicle_id in collection(sortKey=vos_collections.VehicleInfoSortKey).ids(arena)
                if not arena.getVehicleInfo(vehicle_id).vehicleType.isObserver]

    return {'leftItemsIDs': ids(vos_collections.AllyItemsCollection),
            'rightItemsIDs': ids(vos_collections.EnemyItemsCollection)}


def _mean(values):
    return sum(values) / float(len(values)) if values else None


class TeamNames(object):
    """Writing a side's average into the client's team name field."""

    def _mark_teams(self, controller, data):
        # Says, once per battle, whether this ran at all and what it found.
        # A team name with no average and a team name this never reached look
        # the same on screen, and that is the whole question right now.
        if not getattr(self, '_probed_teams', False):
            self._probed_teams = True
            try:
                _logger.info('team names: shows_average=%s, keys=%r',
                             self._settings.shows_average('battle'),
                             sorted(data.keys()) if hasattr(data, 'keys') else type(data).__name__)
            except Exception:
                _logger.exception('team names: could not describe the data')
        if not self._settings.shows_average('battle'):
            return
        # Not injected at all while every screen that would show it is waiting
        # for Alt.
        #
        # An average rides in the client's own team name field, which draws
        # plain text until TeamNamesHtml re-sets it as HTML. So putting one
        # there for a screen that is hidden shows a raw `<IMG ...>` tag for a
        # frame or two and then drops it, which is all the player ever sees of
        # it. `_publish` asks for a redraw whenever Alt changes what a screen
        # shows, and that is what puts the average back.
        held = self.alt is not None and self.alt.down
        if not held and all(self._settings.alt_only(surface) for surface in _AVERAGE_SURFACES):
            return
        arena = controller._battleCtx.getArenaDP()
        teams = {'allyTeamName': [], 'enemyTeamName': []}
        # A team whose players show nothing gets no average either.
        shows = modes.team_filter(self._settings)
        for vInfo in arena.getVehiclesInfoIterator():
            if vInfo.isObserver() or not shows(vInfo.team):
                continue
            key = 'allyTeamName' if arena.isAllyTeam(vInfo.team) else 'enemyTeamName'
            teams[key].append((vInfo.player.accountDBID, tank_of(vInfo)))
        for key, pairs in teams.items():
            average, winrate, count = self._team_figures(pairs)
            name = data.get(key)
            if not getattr(self, '_probed_each', False):
                _logger.info('team names: %s -> %d player(s), on_tank=%s, '
                             'average=%r, winrate=%r, battles=%r, name=%r',
                             key, len(pairs), self._on_tank(), average, winrate,
                             count, name)
            if name is None:
                continue
            if isinstance(name, str):
                # A localised team name arrives as UTF-8 bytes.
                name = name.decode('utf-8', 'replace')
            self._probed_each = True
            parts = self._team_parts(average, winrate, count)
            if not parts:
                continue
            # A literal average sign rather than an entity: the field shows
            # plain text until the battle view re-sets it as HTML.
            #
            # The column names ride after the figures, behind tabs, for the
            # battle view to take apart and stand above them (VehicleMarkers
            # in as3/). A tab because it is the one character markup never
            # holds, which is the same reason the detachment room's badges
            # travel behind one.
            data[key] = u'%s  \u00d8 %s%s' % (
                name, u' '.join(markup for markup, _ in parts),
                self._column_names(parts))

    def _signature(self, view, arena, held):
        """Everything the published state depends on, without building it.

        This runs twice a second for the whole battle, and in nearly every
        pass there is nothing new to draw: the same thirty vehicles, no
        answer back from the site, no setting moved and Alt where it was.
        It used to find that out by building the whole thing first -- every
        player's badge and flag markup, two regular expressions apiece to
        measure it, twice over because the columns are measured in their own
        pass -- and comparing the finished string. Measured in a thirty
        vehicle battle: 4 ms a pass, 8 ms of every second, single passes at
        11 ms, which is a frame dropped outright.

        So the question is asked the cheap way instead. Each term is here
        because leaving it out stops something from being drawn:

        `revision`  an answer landing is the whole reason a battle redraws at
                    all, and it changes nothing else this can see.
        `held`      Alt, which decides whether the surfaces are hidden.
        `_settings` is covered by `_settings_moved`, not by a term here:
                    reading every setting the drawing consults would cost
                    more than it saves and would go stale as settings are
                    added.
        the roster  a vehicle appearing, or its player or tank becoming
                    known, changes a row.
        the order   the client re-sorts the teams, and the view is given the
                    order alongside the markers.
        `_wg_mode`  looked up once per battle and read by `_marker`.
        `waiting`   WHICH players and per-vehicle records are still worth
                    asking the site about, not how many: one becoming
                    eligible as another goes in flight leaves a count
                    unchanged, and the second would then wait out another
                    retry interval for nothing. `_marker`
                    is what sends those requests and the early return skips
                    it, so without this term a request that failed would
                    never go out again: `needs_fetch` and `needs_vehicle` go
                    back to True once their retry deadline passes, and
                    nothing else here moves when they do. A battle whose
                    lookups failed would have kept blank figures to the end
                    of it, the site recovering changing nothing.

        What is deliberately NOT here is anything derived from the markup,
        which is exactly what this exists to avoid computing.
        """
        roster, waiting = [], []
        # None unless this battle has per-vehicle records at all, in which
        # case it is held for the battle and costs nothing to ask for.
        mode = (self._tank_mode()
                if self._settings.wants_vehicle('battle') else None)
        for vInfo in arena.getVehiclesInfoIterator():
            account = getattr(vInfo.player, 'accountDBID', None)
            tank = tank_of(vInfo)
            roster.append((vInfo.vehicleID, vInfo.team, account, tank,
                           vInfo.isObserver()))
            if not account:
                continue
            if self._lookup.needs_fetch(PLAYERS, account):
                waiting.append(account)
            if mode is not None and tank and self._lookup.needs_vehicle(account, tank, mode):
                waiting.append((account, tank))
        return (id(view), self._lookup.revision, held, tuple(roster), tuple(waiting),
                tuple(self._order.get('leftItemsIDs') or ()),
                tuple(self._order.get('rightItemsIDs') or ()),
                len(self._received), self._wg_mode)

    def _settings_moved(self):
        """A setting changed: the next pass has to build the drawing again.

        The signature cannot see the settings, so this is how they get in.
        """
        self._signed = None
        self._redraw()

    def _column_header(self):
        """`chip|width` per column of a ROW, tab separated, or ''.

        The other way a column gets its name. `_column_names` reads the
        chips off a team's average, which only the Tab has: a players panel
        has no team name to carry one and a loading screen leaves its own
        written in the name, so two of the three screens drew columns
        nobody had named.

        Named from the columns themselves here, at the widths
        `_column_widths` measured over the roster, which is what every row
        was drawn to: a chip centred on one of those is centred on the
        column it names rather than on something that sits near it.

        All of them or none, for `_column_names`' reason.
        """
        widths = getattr(self, '_widths', None) or {}
        on_tank = self._on_tank()
        when = badges.ON_TANK if on_tank else None
        metric = (self._settings.vehicle_metric('battle') if on_tank
                  else self._settings.metric('battle'))
        wanted = (('rating', metric, when or self._settings['window']),
                  ('winrate', badges.WIN_RATE,
                   when or self._settings.extra('winrate', 'battle')),
                  ('battles', badges.BATTLES,
                   when or self._settings.extra('battles', 'battle')))
        out = []
        for column, name, window in wanted:
            width = int(widths.get(column) or 0)
            if not width or not name:
                continue
            chip = self._badges.chip_markup(badges.caption(name, window, short=True))
            if not chip:
                return u''
            out.append(u'%s|%d' % (chip, width))
        return u'\t'.join(out)

    def _column_names(self, parts):
        """Tab, then a chip per column, in the figures' own order, or ''.

        The chip a badge wears in the settings window, standing on its own
        over the column it names: the two are one drawing, so a column
        headed WR and a badge wearing WR cannot drift into two conventions.

        All of them or none. The battle view pairs the Nth chip with the Nth
        figure, so a chip that cannot be drawn would shift every name one
        column along, and a column named for its neighbour is worse than a
        column with no name at all.
        """
        chips = []
        for _, name in parts:
            chip = self._badges.chip_markup(name) if name else ''
            if not chip:
                return u''
            chips.append(chip)
        return u''.join(u'\t%s' % chip for chip in chips)

    def _team_parts(self, average, winrate, count):
        """[(markup, column name)] for the side, in the order a row carries.

        The same three a row carries, drawn by the same builders, so the
        line over a team reads as the lines under it. A missing one is left
        out rather than drawn as a zero, and all three missing is no line at
        all: on the tank, in a mode the site holds nothing about, that is
        the honest answer.

        Each figure carries the name of its own column, named short: a
        header over a row names what each figure IS, and all of them share
        one scope there, so writing that scope over each of them says
        nothing further and does not fit besides. They are built
        together because they have to stay in step: the header is drawn by
        pairing them off by position, and anything that drops one without
        the other puts every name over the wrong figure.
        """
        html = views.html_team_names()
        on_tank = self._on_tank()
        # On the tank, which battles a figure counts is the mode being
        # played rather than anything chosen, so the chips say so instead of
        # naming a period the reader never picked.
        when = badges.ON_TANK if on_tank else None
        parts = []
        # Drawn to the columns the rows below were drawn to, not to their own
        # size. The battle view stands each column's name over the average,
        # centred on the badge it names, so an average at its own width puts
        # every name beside the column it is meant to be over: the group
        # measured 88 px where a row measured 101. The widths are the ones
        # `_column_widths` took over the roster, and they are not in hand on
        # the first pass, where 0 is what every badge already means by "your
        # own size".
        widths = getattr(self, '_widths', None) or {}
        if average is not None:
            metric = (self._settings.vehicle_metric('battle') if on_tank
                      else self._settings.metric('battle'))
            badge = (self._badges.markup(metric, average, widths.get('rating', 0))
                     if html else None)
            parts.append((badge or u'%d' % round(average),
                          badges.caption(metric, when or self._settings['window'], short=True)))
        if winrate is not None:
            parts.append((self._badges.winrate_markup(
                winrate, self._settings.winrate_decimal(), widths.get('winrate', 0))
                if html else badges.winrate(winrate),
                badges.caption(badges.WIN_RATE,
                               when or self._settings.extra('winrate', 'battle'),
                               short=True)))
        if count is not None:
            whole = int(round(count))
            parts.append((self._badges.count_markup(whole, widths.get('battles', 0))
                          if html else badges.count(whole),
                          badges.caption(badges.BATTLES,
                                         when or self._settings.extra('battles', 'battle'),
                                         short=True)))
        return parts

    def _team_figures(self, pairs):
        """(mean rating, mean win rate, mean battles) over the side.

        Each None when nothing of it is known. Measured on the same basis
        as the rows under it, which is the whole point: with the rows on
        the tank each player brought, an average of careers answers a
        different question from the one on screen, and two answers to two
        questions in one column read as one answer that does not add up.
        `_on_tank` decides, so the key that swaps the rows swaps this too.

        One pass for the three: they are read off the same records, and
        asking three times would mean three passes over the roster and
        three chances to queue the same fetch.

        A player the site does not know is in no mean rather than in one as
        a zero, and the three can cover different players: a 30-day win
        rate exists only for somebody who played in those 30 days, and a
        tank record only for somebody whose tank the site has seen.
        """
        if self._on_tank():
            figures = self._tank_figures(pairs)
            if any(value is not None for value in figures):
                return figures
            # Nothing came back, so there is nothing to average on the tank
            # and the careers are what the rows are showing too. A mode the
            # WN scales do not cover has no per-vehicle question to ask at
            # all -- `_marker` falls through to the career group there, and
            # an average that stayed empty while every row under it showed a
            # career figure was the same column answering two questions that
            # this was supposed to stop.
        ratings, winrates, counts = [], [], []
        winrate_window = self._settings.extra('winrate', 'battle')
        battles_window = self._settings.extra('battles', 'battle')
        for account_id, _ in pairs:
            if not account_id:
                continue
            if self._lookup.needs_fetch(PLAYERS, account_id):
                self._request(account_id)
            entry = self._lookup.get(PLAYERS, account_id)
            value = self._settings.rating(entry, 'battle')
            if value is not None:
                ratings.append(value)
            if entry is None:
                continue
            if winrate_window is not None:
                found = entry.stat('winrate', winrate_window)
                if found is not None:
                    winrates.append(found)
            if battles_window is not None:
                found = entry.stat('battles', battles_window)
                if found is not None:
                    counts.append(found)
        return _mean(ratings), _mean(winrates), _mean(counts)

    def _tank_figures(self, pairs):
        """The same three, over the tanks the side brought.

        Nothing is fetched from here. The rows ask for every one of these
        records as they draw, and asking again would double a read that is
        the heaviest the site serves; the average fills in as those answers
        land, exactly as the rows do.

        The battle count is always counted, never gated on the Battles
        dropdown, because on a tank it is not an extra: four battles and
        four hundred on the same tank are not the same claim, and that is
        true of a side's average as much as of one row.
        """
        mode = self._tank_mode()
        metric = self._settings.vehicle_metric('battle')
        ratings, winrates, counts = [], [], []
        for account_id, tank_id in pairs:
            if not account_id or not tank_id:
                continue
            record = self._lookup.vehicle(account_id, tank_id, mode)
            if record is None or not record.known or not record.battles:
                continue
            value = record.rating(metric) if metric else None
            if value is not None:
                ratings.append(value)
            elif record.winrate is not None:
                # No WN rating for this mode and there never will be: those
                # scales are built on random battles alone.
                winrates.append(record.winrate)
            counts.append(record.battles)
        return _mean(ratings), _mean(winrates), _mean(counts)
