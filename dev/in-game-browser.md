# The game's own browser, and how the mod reaches our site in it

Everything here was measured on a live client, with the date. It is the
background to `src/unicum/core/game_link/in_game.py` and
`src/unicum/core/game_link/blank_first.py`, which keep only the mechanics; the
reasons live here so those modules stay readable.

## Why the window exists at all

Linking used to open the player's SYSTEM browser (`BigWorld.wg_openWebBrowser`).
It works, and it throws the player out of the game into another window, which
is the single thing that stops people doing it -- and the mod's whole exchange
rests on them doing it. So the window is where linking happens, and the player
arrives already signed in.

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

Two hops, both Wargaming's, then us.

    1. https://<region>.wargaming.net/id/signin/token/?account_id=..&token=..
       &continue_on_failure=1&next=<hop 2>
    2. https://api.worldoftanks.<tld>/wot/auth/login/?application_id=..
       &redirect_uri=<our callback>

Hop 1 signs the browser in with the game's own web token, so the player is not
asked for anything. It is the client's own pattern, not something invented
here: `gui_settings.xml` opens the premium shop exactly this way (`paymentURL`,
with its `$DB_ID` and `$WGNI_TOKEN` macros). `continue_on_failure=1` makes a
stale token harmless -- the player simply gets the ordinary sign-in page.

Hop 1's `next` has to be WARGAMING's, measured 2026-12-08: handed our own URL,
that endpoint ignores it and drops the player on wargaming.net's home page,
signed in and going nowhere.

Hop 2 is the documented Public API endpoint whose purpose is telling an
application which account a player is (rule 1.2 of their developer rules says
collection goes through the Public API). So the sign-in is theirs and the
redirect to us is theirs.

Measured end to end in the client on 2026-12-09, 06:50: Wargaming redirects to
our callback, it answers, and the window shows the ending the mod draws. It
appeared to fail for half an hour first, and that was something else entirely
-- the hosted browser was not taking the focus, so it ignored every click --
which is worth writing down because the failure looked exactly like a rejected
address: nothing happened, and nothing was logged anywhere.

## What the client journals, and what it does not

This is the measurement the whole design turns on. Read off one player's
`game.log` on 2026-12-12.

**`BrowserController.load()` writes its address six times, all at INFO:**

| line | written by |
| --- | --- |
| `INIT <url>, id: N` | `WebBrowser` |
| `CTRL: Creating a browser: N - <url>` | `BrowserController` |
| `CREATE <url> id: N` | `WebBrowser` |
| `READY success: True <url> id: N` | `WebBrowser` |
| `CTRL: Showing a browser: N - <url>` | `BrowserController` |
| `DESTROYED <url> id: N` | `WebBrowser` |

**`WebBrowser.navigate()` writes nothing.** It logs at DEBUG, and DEBUG from
that logger is not in the file: 424 INFO lines, 122 WARNING, 2 ERROR, **0
DEBUG**, and not one `navigate` line, in a session with dozens of navigations.

**Nothing records where the browser GOES.** Across a complete linking trip,
neither hop 2 nor our own callback appears anywhere in the journal, and both
were visited. `CTRL: Ready to show` carries an empty URL. `Destroy Web View`,
which would also print the address, appears 0 times.

So: the address handed to `load()` is public, and everything after it is not.

## The rule that follows: open blank, then navigate

`blank_first` is that rule. The window is opened on `about:blank` -- which is
what the client journals -- and hop 1 is reached with `navigate()`.

`about:blank` rather than a harmless Wargaming page for two reasons: it cannot
redirect, so it cannot start a chain of its own and race the navigation; and
it is not an http address, so the whitelist has nothing to refuse. A real page
would also flash in front of the player for the ~66 ms the client takes between
CREATE and READY (measured).

One catch, and it is the reason `blank_first` is not two lines: `navigate`
assigns its argument over the attribute behind `initializationUrl`, and that
attribute is what the DESTROYED line reads. Left alone, the address would
reach the journal when the window closes, having stayed out of it all the way
through. So the blank page is written back, and the write is read back: a
client that renamed the attribute makes this fail, and failing has to mean
falling back to the player's own browser rather than carrying on, because the
alternative is a credential in the journal that nothing would tell us about.

A window stranded on a blank page would be a dead end in the player's garage,
so every refusal from `blank_first` closes the window and opens the player's
own browser instead (`attempt.outside_instead`).

## Where the token goes, and where it does not

Wargaming's review refused the release on 2026-12-11:

> the in-game account link puts a Wargaming sign-in token into a URL that the
> game logs in full. Please use the existing external browser sign-in flow that
> does not include the Wargaming token in the URL.

Measured the next day: **308** lines in one player's log carrying that token in
clear. Players send that file to support and to error reporters, so the refusal
was right.

What the fix changes is the logging, which was the defect. What it does not
change, because it was never the defect:

- the token goes from the client to `wargaming.net` and to nowhere else;
- no address of ours carries it, in no part of itself, fragment included
  (`proof.connect_url`, and `game_link_url` cannot be handed one by signature);
- no server of ours ever sees it.

`accounts.check_no_sign_in_token_is_ever_opened` walks the rule with a browser
that behaves as the client's does, including the overwrite.
`battles.check_no_upload_carries_a_wargaming_token` reads the signatures: exactly one
address builder can take a token, and it is Wargaming's own.

## Still to verify in a live client

The measurements above are from a running client, but the new shape is not yet
tested in one. Two things to confirm on the next run, from `game.log`:

1. the client makes a browser on `about:blank` at all (if it refuses, the
   player falls back to their own browser and nothing breaks, but the window
   is lost);
2. `grep -c "signin/token" game.log` is **0** after a complete link.
