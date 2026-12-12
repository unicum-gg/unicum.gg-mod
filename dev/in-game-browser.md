# The game's own browser, and how the mod reaches our site in it

Everything here was measured on a live client, with the date. It is the
background to `src/unicum/core/game_link/in_game.py`, which keeps only the
mechanics; the reasons live here so the module stays readable.

## Why the window exists at all

Linking used to open the player's SYSTEM browser (`BigWorld.wg_openWebBrowser`).
It works, and it throws the player out of the game into another window, which
is the single thing that stops people doing it -- and the mod's whole exchange
rests on them doing it. So the mod draws the flow in the client instead, and
only the Wargaming sign-in itself can land outside.

## The whitelist, as the client logs it

The client's browser will not open unicum.gg. It enforces a domain whitelist
in its native CEF layer, set once per process before any view exists, so there
is nothing to copy around and nothing in Python to extend.

Measured 2026-12-08, from `[WL] Set CEF whitelist:` in `game.log`: nine
entries, every one Wargaming's own.

    *.wargaming.net   *.worldoftanks.eu   *.worldoftanks.com
    *.worldoftanks.asia   *.wgcdn.co   *.wotgame.cn
    *.worldoftank.cn   *.wggames.cn   *.360.cn

The list Wargaming serves at `wgcg-<region>.wargaming.net/whitelist`, which the
client re-reads every five minutes, is served EMPTY, so those nine are the
`defaultWhitelist` out of server settings.

Two measurements make the rest of this work:

- The whitelist is applied to the URL handed to `load()`, and **not** to where
  that page then redirects (2026-12-08).
- A navigation of ours is refused whatever the window is already showing: the
  browser answers **418** to our domain even in a window it has already opened
  (2026-12-09).

Together: our page can be reached only as the destination of a redirect from a
Wargaming address, and the first address always has to be theirs.

## The chain

    load()  https://api.worldoftanks.<tld>/wot/auth/login/?application_id=..
            &redirect_uri=<our callback, which Wargaming redirects to>

`api.worldoftanks.*` is one of the nine entries, and `wot/auth/login/` is the
documented Public API endpoint whose purpose is telling an application which
account a player is: rule 1.2 of Wargaming's developer rules says collection
goes through the Public API, and this is that API's own front door. So the
first hop is theirs, the sign-in is theirs, and the redirect to us is theirs.

Measured end to end in the client on 2026-12-09, 06:50: Wargaming redirects to
our callback, it answers, and the window shows the ending the mod draws. It
appeared to fail for half an hour first, and that was something else entirely
-- the hosted browser was not taking the focus, so it ignored every click --
which is worth writing down because the failure looked exactly like a rejected
address: nothing happened, and nothing was logged anywhere.

## The hop that was removed, and why

There was a hop before that one: Wargaming's sign-in-by-token endpoint, whose
only job was making the window arrive already signed in. It is the client's own
pattern, not something found here -- `gui_settings.xml` opens the premium shop
that way (`paymentURL`, with its `$DB_ID` and `$WGNI_TOKEN` macros) -- and the
token went from the game to wargaming.net and to nobody else. No server of
ours ever saw it, in no part of any address.

It leaked through the client regardless. `WebBrowser` writes the address it is
handed into `game.log` in full, four lines an attempt (CREATE, READY, "Showing
a browser", DESTROYED). Measured 2026-12-12: **308** such lines, token in
clear, in one player's log. Players send that file to support and to error
reporters.

Wargaming's review refused the release for it on 2026-12-11:

> the in-game account link puts a Wargaming sign-in token into a URL that the
> game logs in full. Please use the existing external browser sign-in flow that
> does not include the Wargaming token in the URL.

The hop is gone. The mod now asks the client for no web token anywhere, which
is the property `check_no_sign_in_token_is_ever_opened` asserts first: a token
that is never requested cannot be put in an address, logged, or leaked.

## What removing it costs

The window arrives already signed in only while the game browser's own
Wargaming session is live. Measured in its cookie store on 2026-12-12
(`%APPDATA%/Wargaming.net/WorldOfTanks/profile/cef_cache/Network/Cookies`): it
keeps wargaming.net cookies across launches, which the client establishes
whenever it opens the shop, the portal or an event hub -- but the central
portal session (`wgnp_sessionid`) was stamped to expire in days, not months,
and had already lapsed.

So both cases are real:

- session live -> the player confirms and never leaves the client;
- session lapsed -> Wargaming's own sign-in page appears inside the window, on
  their domain, and the player can instead take the way out to their own
  browser, which the window offers throughout.
