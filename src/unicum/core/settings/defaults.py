"""Every setting this mod has, with the value it starts at.

One dict, and the tables the window and the checks both read to know what a
setting may be. This is the file to open to add a setting or change what one
starts as, and nothing here does anything: no client, no disk, no behaviour.
"""
from __future__ import absolute_import

import logging
import os
import re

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

# Where each starts. The value that leaves every screen as it is today, which
# for the battle is the career at rest with Alt showing the tank, and which
# everywhere else is the career alone: nothing new is asked of the site until
# somebody asks for it.
_FIGURES_DEFAULT = {'battle': 'both'}

# A Twitch login: what a channel name may be.
_TWITCH_CHANNEL = re.compile(r'^[a-z0-9_]{3,25}$')

# Kinds of battle, as modes.py tells them apart from the arena's bonus type.
MODES = ('random', 'ranked', 'onslaught', 'stronghold', 'frontline', 'training', 'other')

# Where a rating shows unless the player says otherwise: contact rows and the
# profile title are names first.
_RATED_BY_DEFAULT = ('skirmishRoom', 'battle', 'stronghold', 'battleResults')

def _surface(surface):
    values = {'flags': True, 'rating': surface in _RATED_BY_DEFAULT}
    if surface in AVERAGED:
        values['average'] = True
    if surface in FIGURED:
        values['figures'] = _FIGURES_DEFAULT.get(surface, 'career')
    return values

DEFAULTS = dict({
    'enabled': True,
    'metric': 'wnx',
    'window': 'recent',
    # Shown wherever a rating is shown, in the order rating, win rate,
    # battles. Deliberately not a per-surface switch: every surface already
    # chooses among four combinations of rating and flags, and folding two
    # more things in would make sixteen.
    'battles': 'total',
    'winrate': 'total',
    # A tenth of a point on a win rate is noise at a glance, and the badge is
    # two characters wider for it. Off, and there for whoever disagrees.
    'winrateDecimal': False,
    'maxFlags': MAX_FLAGS,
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
    # wrote, and how the player has set their vehicles up. On, so an install
    # that is never touched keeps feeding the site; off, and nothing of that
    # kind leaves this client, including the buffering that would send it
    # later ("stops" has to mean nothing is kept, or the box is a lie).
    #
    # They were not keys until 2026-12-09, and the reason they are now is not
    # a change of mind about what the site needs: Wargaming's review of the
    # mods asked, in writing, for controls that stop these three uploads, and
    # a mod without them is not published. What it costs is real and was the
    # old comment's whole argument -- a battle exists on unicum.gg only
    # because somebody who was in it sent it, and a tank's loadouts are only
    # as complete as the clients that shared them -- so the boxes are on by
    # default, sit at the bottom of the page rather than in front of the
    # player, and the description says what each upload is for.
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
    # give. An account with no entry sends all three, so an install that
    # nobody has touched behaves as it always did, and a new account on a
    # client where somebody else said no is not silently muted either.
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
    # Off until the player turns it on: it writes in the team chat for them.
    # Never, after every shot, or only when an autoloader's magazine runs out.
    'autoReload': 'off',
    # Ratings shown only while the extended info key (Alt) is held: the battle
    # ones, and the skirmish room, which is the one outside a battle.
    #
    # `minimap` is the one that starts True, because it is the one whose
    # surface is already full: the minimap is small, it is read in a glance
    # mid-fight, and a name beside every tank all the time covers the thing
    # the player is actually looking at. Alt is where a WoT player already
    # goes for "tell me more about what I am seeing", so the labels live
    # there and the minimap stays readable the rest of the time.
    'altOnly': {'markers': False, 'panel': False, 'tab': False, 'loading': False, 'results': False,
                'skirmishRoom': False, 'stronghold': False, 'minimap': True},
    # `battle` is where the Twitch chat shows in battle, a checkbox before it
    # was a choice: 'chat' is the True it used to be. `battlePosition` is
    # where the player dragged the chat window in battle, which is its own
    # place: the garage's is under the mission column, and in battle that
    # corner is the minimap's.
    # `panelText` and `battleText` are how big the chat is drawn where it is
    # read. Two settings rather than one because they are two renderers, not
    # two places: the panel is the same panel in the garage and in the window
    # over a battle, and the battle chat is the game's own.
    'twitch': {'channel': '', 'panel': 'garage', 'battleChat': True, 'garageCollapsed': False,
               'garagePosition': None, 'garageSize': None, 'battlePosition': None,
               'panelText': 'normal', 'battleText': 'normal'},
    'modes': dict((mode, {'allies': True, 'enemies': True}) for mode in MODES),
    # What the minimap writes beside a vehicle: the client's own choice (the
    # vehicle), the player, or both.
    #
    # 'player', and not the 'vehicle' this started at, because 'vehicle' IS
    # the client left alone: a player who installed a mod called "Player
    # names on Minimap" and saw the vehicle names it already had would have
    # every reason to think it was broken. A mod's default has to be the
    # thing the mod is for. Paired with `altOnly['minimap']` above, which
    # keeps it behind the key rather than on the screen at all times.
    'minimapNames': 'player',
    # Whether the accounts signed in on this PC are kept, so the login screen
    # can offer them back (accounts/).
    #
    # OFF, and the only setting in this file whose default is not simply "the
    # pleasant thing". What it keeps is a relogin token per account, which is
    # a credential: a player has to have asked for that, once, where they can
    # see what they are asking for -- which is the settings window, since the
    # login form is the client's and no place to put an offer. Turning it off
    # again erases the file rather than only stopping new entries; see
    # accounts/store.py.
    'accounts': {'remember': False},
    # The order a freshly opened detachment member list starts in.
    #
    # 'last' is the mod as it shipped: whatever the player picked, kept
    # across sessions in mods/configs/unicum/room_sort.json. Any other value
    # pins an order, and pinning one IS the "do not remember mine" switch,
    # which is why there is no second box for it.
    'roomSort': 'last',
    # The shortest reload worth announcing, in seconds, as one of
    # RELOAD_FLOOR_CHOICES. '5' is the chat's own limit and the value this
    # behaved as before it was a setting: the server refuses the same battle
    # command twice inside five seconds, so a gun reloading faster than that
    # would have had its next announcement dropped.
    #
    # It defaulted to that and said so only in a tooltip, which is how a
    # player with a 4.9s gun could turn announcing on, see nothing ever, and
    # have no way to find out why. The rule is a line in the settings now.
    'reloadFloor': '5',
}, **dict((surface, _surface(surface)) for surface in SURFACES))

# What is announced: nothing, every reload, or only an autoloader's.
RELOAD_CHOICES = ('off', 'all', 'magazine')

# The shortest reload that is announced, in seconds. '0' announces whatever
# the gun does; the announcements themselves are still spaced by the chat's
# five seconds, so a fast gun announces every other reload rather than every
# one, and never faster than the server would carry.
RELOAD_FLOOR_CHOICES = ('5', '3', '0')

# What the minimap labels a vehicle with.
#
# `vehicle` is the client untouched: it writes the vehicle name, or nothing,
# according to the game's own minimap setting. The other two replace that label
# or add to it, and only where the client was already going to write something,
# so turning the game's labels off still turns ours off.
MINIMAP_NAME_CHOICES = ('vehicle', 'player', 'both')

# The order the detachment member list opens in: 'last' for the one the
# player chose, then the six the room's own dropdown offers, in its order
# (skirmish/sorting.py MODES). 'score' is the rating chosen in the settings
# and leaves the room's dropdown when the room shows no rating, so a pin on
# it falls back rather than selecting an entry that is not there.
ROOM_SORT_CHOICES = ('last', 'default', 'vehicle', 'status', 'name', 'score', 'rating')

# Where the chat panel shows. 'garage' is the garage, and with it the queue
# screen and the battle's loading screen, which are the same panel standing in
# for itself where the hangar is gone; 'battle' is the window kept up over the
# battle itself. The panel is one thing in one setting, which it was not:
# 'garage' was a tick box of its own and 'battle' lived inside the battle
# chat's choice, so two settings answered for the same window.
PANEL_CHOICES = ('off', 'garage', 'battle', 'both')

# LEGACY, read when an older settings.json is opened and written by nothing:
# where the Twitch chat showed in battle when the panel and the battle chat
# shared one choice. 'chat' is the battle chat carrying the messages,
# 'window' the panel over the battle, 'both' both of them.
BATTLE_CHAT_CHOICES = ('off', 'chat', 'window', 'both')

# The steps the chat's text size offers. 'normal' is what both renderers have
# always drawn, and both are written so that it changes nothing at all: the
# panel adds no class and the battle lines carry no size of their own.
TEXT_SIZE_CHOICES = ('small', 'normal', 'large', 'larger')

# What the panel can be dragged to, in rem: wide enough for a name and a line
# of chat, and never larger than a big screen, whatever a hand-edited file says.
MIN_PANEL = (220, 120)
MAX_PANEL = (1600, 1200)

# The three uploads a player can stop, by the key each holds under `uploads`
# per account. Order is the one the settings window lists them in, which is
# the order they happen in: the battle's results, then its replay file, then
# the garage sweep that reads the loadouts.
UPLOAD_KINDS = ('battles', 'replays', 'loadouts')
