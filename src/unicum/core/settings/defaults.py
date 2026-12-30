"""Every setting this mod has, with the value it starts at.

One dict, and the tables the window and the checks both read to know what a
setting may be. This is the file to open to add a setting or change what one
starts as, and nothing here does anything: no client, no disk, no behaviour.
"""
from __future__ import absolute_import

import logging
import os

_logger = logging.getLogger('unicum.core.settings.defaults')

STORE = os.path.join('mods', 'configs', 'unicum', 'settings.json')

# The ratings a player can read, in the order the dropdowns show them.
#
# The first three are unicum.gg's own, computed from a player's per-vehicle
# records against expected values, so they exist over any window two
# snapshots bound. The last two are Wargaming's, handed over finished as one
# figure per account: PR is `global_rating` on account/info, WTR is
# account/wtr, the rating the client itself has shown since 1.21.
#
# A new entry goes at the END. The settings window sends a choice as its
# index into this tuple (settings_window/codec.py), so inserting one in the
# middle would quietly move every player's saved choice along by one.
METRICS = ('wn7', 'wn8', 'wnx', 'pr', 'wtr')

# The ratings that exist over a whole career and nothing else.
#
# Wargaming serves them as one career number per account, and the difference
# between two readings of a career number is not a rating of the battles in
# between: there is no 30-day PR to be had. So /resolve carries them under
# `total` alone and leaves `recent` null, the window a player chose is not
# applied to them, and -- the part that would otherwise lie -- not claimed
# either: their label stays "PR" where a WN rating's reads "30d WN8".
CAREER_ONLY = ('pr', 'wtr')

WINDOWS = ('recent', 'total')

# The two plain numbers that can sit beside a rating: how many battles a
# player has, and what share of them they won. Each is off, over their whole
# career, or over the last 30 days, independently of the `window` the rating
# itself uses: a rating reads as form, where "how many battles" almost always
# means the career total. That is why they are their own settings rather than
# followers of `window`.
EXTRAS = ('off', 'total', 'recent')
MAX_FLAGS = 3

SURFACES = ('contacts', 'profile', 'skirmishRoom', 'battle', 'stronghold', 'battleResults')

# Surfaces with a team or detachment to average.
AVERAGED = ('skirmishRoom', 'battle', 'battleResults')

# What a surface's rows are about, in the order the window lists them. The
# order is a contract once published: the window sends an index back, so a
# later value goes on the end and no existing one moves.
#
#   career  the player, every tank together -- what every other surface shows
#   tank    the tank they brought, in the mode being played
#   both    one of the two at rest and the other while Alt is held, where the
#           column is a column; side by side where there is room for two
FIGURE_CHOICES = ('career', 'tank', 'both')

# Surfaces that can answer "on this tank": the ones whose rows know which
# vehicle they are about. A contact row and a profile title are a whole
# account, and a stronghold page is clans. Grown one surface at a time, as
# each learns to draw it -- a dropdown over a surface that ignores it would
# be worse than no dropdown.
FIGURED = ('battle', 'battleResults')

# Kinds of battle, as modes.py tells them apart from the arena's bonus type.
MODES = ('random', 'ranked', 'onslaught', 'stronghold', 'frontline', 'training', 'other')

# THE RATINGS DEFAULTS ARE NOT HERE ANY MORE.
#
# The metric, the window, the win rate and battle counts, how many flags, what
# each surface shows, whose stats per mode, which screens wait for Alt: all of
# it was in this dict, built for every player whether or not they had the
# Statistics archive. It is that mod's own now, in `statistics/settings.py`,
# declared by the section it registers with the store and deep-merged in when
# it comes up. A player without the archive has a store that carries none of
# it, and the core, which draws no rating, asks for none. The bare vocabulary
# above (`METRICS`, `SURFACES`, `MODES`, ...) stays shared data the window and
# the checks read; what left is the DEFAULTS, the choices made against it.
DEFAULTS = {
    'enabled': True,
    'tankButton': True,
    # The entries added to the game's own right-click menus, one switch for the
    # menus about a player and one for those about a tank. Separate because
    # they are wanted separately: a player who reads ratings in battle has no
    # use for the tank ones, and the tank menus reach into the tech tree and
    # the shop where a player menu never goes.
    'contextMenu': {'players': True, 'vehicles': True},
    # EACH OF THE THREE UPLOADS IS A KEY HERE, AND IT STOPS THE SENDING.
    #
    # The battles this client played, the `.wotreplay` the client already
    # wrote, and how the player has set their vehicles up. Off until the player
    # turns it on, so an install that is never touched sends nothing; on, that
    # one kind leaves this client, and off again nothing of it does, the
    # buffering that would send it later included ("stops" has to mean nothing
    # is kept, or the box is a lie).
    #
    # They were not keys until 2026-12-09, and the reason they are now is not
    # a change of mind about what the site needs: Wargaming's review of the
    # mods asked, in writing, for controls that stop these three uploads, and
    # a mod without them is not published. What it costs is real and was the
    # old comment's whole argument -- a battle exists on unicum.gg only
    # because somebody who was in it sent it, and a tank's loadouts are only
    # as complete as the clients that shared them -- and each of the three is
    # off for an account until it links: linking turns all three on at once,
    # and the three boxes in the settings turn each back off. The description
    # says what each upload is for.
    #
    # They are NOT the same thing as the site's two boxes, Hide my battles
    # from my page and Hide my loadouts from my page: those keep both
    # counting towards what the site can say while taking them off the page
    # that names the player. These three mean the site never receives it at
    # all. `settings/store.py` is where each is read, and neither is gated on
    # `enabled`, which turns off what the mod DRAWS.
    #
    # PER WARGAMING ACCOUNT, not per install, which is why this is a map and
    # not three booleans. One client is used by more than one account -- a
    # second account on the same machine, a shared computer -- and what
    # leaves this client about a player's battles is that player's answer to
    # give. An account with no entry sends nothing, so linking alone starts no
    # upload and an install nobody has opted in stays silent; each account opts
    # its own client in, and one that never does is never sending.
    'uploads': {},
    # THE SAME ANSWER, GIVEN BEFORE IT COULD NAME AN ACCOUNT.
    #
    # One entry per kind, and only ever `False`: the kinds an earlier build of
    # this mod was told to stop. Those builds held one flat switch per install
    # -- `sendLoadouts` and `sendReplays` until 0.11.1, `sendBattles` until
    # 0.7.1 -- so the answer exists but belongs to no account, and `uploads`
    # above cannot hold it: its keys are account ids and nothing else.
    #
    # A kind named here is OFF for every account that has not answered for
    # itself, which is the only reading that cannot wrong the player. Dropping
    # the answer because it is not addressed to an account turns a no into a
    # yes on the strength of a file format changing, and that is what
    # Wargaming's review refused on 2026-12-10, in these words: "If an old
    # choice cannot be safely assigned to an account, keep that upload off
    # until the player chooses to enable it."
    #
    # It is not cleared when an account answers. An account's own entry in
    # `uploads` already wins for that account (`settings/store.py`), and the
    # next account to sign in on this client never gave the answer that would
    # lift it. So it stays, and it keeps meaning the one thing it says: on
    # this install, somebody once said no.
    'uploadsBefore': {},
    # Off, and meant to be turned on only to answer a question. It times what
    # the mod does on the thread that draws the game and writes a table to the
    # log every few seconds, so "the mod costs me frames" can be measured
    # instead of argued about. Costs a clock read per call while it runs.
    'measurePerformance': False,
    # `altOnly`, `modes` and the per-surface dicts were here, built into every
    # player's store. They wait for Alt and name whose stats show, which is
    # ratings: the Statistics section declares them now, and the minimap owns
    # its own `altOnly['minimap']`. Both deep-merge into this dict at register
    # time, so a client that has neither archive carries neither key, and the
    # core's one reader of it (`settings.alt_only`) answers "does not wait"
    # when none is there.
    # Whether the garage OFFERS to collect an opinion on the tank selected:
    # the card that says "you have 168 battles in this and have never rated
    # it". The editor itself is not a setting, because it is only ever opened
    # on purpose, from the tank menu; this is the one half that speaks first,
    # and anything that speaks first needs a way to be told not to.
    #
    # A CORE setting, like the account card and the uploads, because the form
    # rests on the account link and draws on the hangar canvas: both are the
    # core's, and a player with no archive installed is still asked.
    'reviews': {'prompt': True},
}


# The order the detachment member list opens in: 'last' for the one the
# player chose, then the six the room's own dropdown offers, in its order
# (skirmish/sorting.py MODES). 'score' is the rating chosen in the settings
# and leaves the room's dropdown when the room shows no rating, so a pin on
# it falls back rather than selecting an entry that is not there.
ROOM_SORT_CHOICES = ('last', 'default', 'vehicle', 'status', 'name', 'score', 'rating')

# The three uploads a player can stop, by the key each holds under `uploads`
# per account. Order is the one the settings window lists them in, which is
# the order they happen in: the battle's results, then its replay file, then
# the garage sweep that reads the loadouts.
UPLOAD_KINDS = ('battles', 'replays', 'loadouts')
