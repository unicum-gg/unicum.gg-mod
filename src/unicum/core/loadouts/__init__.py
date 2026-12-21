"""How the player has set their vehicles up, sent to unicum.gg.

Wargaming publishes none of this about anyone: their API answers battles and
damage, never the equipment on a gun or the perks a commander trained. So a
loadout on a player's page exists only because that player runs this mod, and
this module is the whole of that path.

What it sends, and what proves it
---------------------------------
Only ever this account's own vehicles, and the account is PROVEN rather than
claimed. The proof is the secret of the account link, minted by unicum.gg for
this client alone and held in `mods/configs/unicum/account.json`: a client
nobody linked publishes nothing. A nickname in the body would be a claim, and
the value of a published loadout rests entirely on nobody being able to invent
builds under a good player's name.

Until 2026-12-08 this paragraph described something else, and so did the code:
the client minted a Wargaming web token and unicum.gg spent it at Wargaming to
learn whose upload it was. Wargaming's developer rules forbid exactly that --
"It is strictly prohibited to pass access token or any private user data to
third parties" -- and a release was rejected over it. Nothing in this mod
passes a Wargaming credential to unicum.gg any more, in a body, a header or an
address; `sending.py` says the same thing where the request is actually made,
and `game_link/proof.py` says it for the one place a token is still minted at
all.

Why it sends so little
----------------------
A full carousel is a few hundred vehicles and about a quarter of a megabyte,
of which almost nothing moves between two garage visits. So the mod keeps a
fingerprint per vehicle and sends only what changed, reconciled against what
the server says it already holds, which makes the steady state nearly free and
leaves the whole payload for the first upload alone.

Measured on a 209-vehicle garage: 0.15 seconds of client time to read the lot,
1231 bytes a vehicle. The reading is not the cost here, the sending is.

What "the last loadout" means
-----------------------------
What is published is the last build a vehicle was SET UP with, not what is
bolted to it this minute. A player moves a stabiliser onto the tank they are
about to play and the one it came off sits with an empty slot for a week; the
server stores what it is told and keeps no history of its own, so publishing
that empty slot destroys the build worth reading about by the very act of
reusing it. So a reduction is put back: every device still there was there
before and there are fewer of them, which is taking away rather than deciding,
and swapping a rammer for optics is a decision and stands. `rules.restored`
puts it back where the store says what was on the vehicle and in which battle
setup; `rules.demounted` refuses the record where it does not, which is a
store written before this and the first sweep after it. The crew half of the
same problem is `_returning`, which fills the empty seats of a vehicle from
the crew that last fought it.

Every slot a page shows: the devices and directives of the equipment setup,
the consumables of the ammunition one. Directives and consumables are spent
rather than moved, and they come back anyway, because the question this
answers is what the vehicle was last USED with and not what is in the
player's depot this minute. A reader of a good player's page wants to know
what they brought; showing nothing is the one answer that is certainly
useless. Shells are not slots -- the site keeps a premium share and a count,
which move with every resupply -- so they are left as they are.

One consequence, which is the honest reading of "last used" and is already
true of the crew: one device can show on two vehicles at once.

When it runs
------------
At the garage and nowhere else: never in battle, never while the client is
starting. A moment after the garage appears, and again whenever the player
changes something, which is the half that was missing at first. Hanging it on
the garage alone meant somebody who spent an hour rebuilding tanks sent
nothing until they next came back from a battle, so their own page kept
showing a build they had already replaced.
"""

from __future__ import absolute_import

from unicum.core.loadouts.uploader import Uploader


def install(session, settings, link):
    uploader = Uploader(session, settings, link)
    uploader.install()
    return uploader
