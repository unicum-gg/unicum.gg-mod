# unicum.gg Account Selector: Pick Your Account On The Login Screen

The login screen lets you choose a server and nothing else. If you play more than one account, every switch is the same chore: quit, retype an address, retype a password. This adds a second dropdown right under the server one, listing the accounts you have signed in with on this PC. Choose one and the form is filled in for you; **Connect!** takes it from there, without a password.

It uses the game's own relogin ticket to do it. Every time you sign in, the login server hands the client a token so that "remember me" can sign you back in later without asking for your password. The game keeps one of those. This keeps one per account, encrypted the same way, and offers you the list.

**What it does**

- Adds a dropdown to the login form, under the server one, holding the accounts you have signed in with on this PC, most recent first.
- Fills the form in when you choose one, and leaves the sign-in to the client's own **Connect!** button, which is the button you were going to press anyway.
- Signs in without a password, with the game's own token login — the same mechanism as the game's own "remember me" checkbox.
- Keeps the first row for the client's own form, which is what the Wargaming Game Center signed you in as, or **Other account...** once it has not. Choosing it back puts the login screen exactly as it is without this mod.
- Remembers an account only once it has reached the garage. A sign-in that never got that far is not worth keeping.
- Replaces the stored token every time an account signs in, because the server issues a fresh one each time.
- Marks an account whose token has expired as **password needed**, and keeps it in the list: choosing it fills the address in and you type the one password.
- Falls back by itself when a token is refused: the account stays, its dead token does not, and the form is there with the address already filled.
- Keeps up to ten accounts, the same ceiling the Wargaming Game Center has.
- Shows only accounts of this client's own server region. A token from one region means nothing to another.

**What it needs**

- The unicum.gg core, which ships inside this archive.

**Settings**

One switch, in the unicum.gg tab of the game's own settings window, under **Login screen**: **Remember the accounts I sign in with**.

It is **off** when you install it, and nothing at all is written until you turn it on. Turning it back off does not merely stop adding to the list — it erases the file.

**How your logins are kept**

- In one file, `mods/configs/unicum/accounts.dat`, encrypted through the client's own `wg_cpdata`, which is Windows DPAPI. That ties it to this Windows user on this PC: copied to another machine, or read from another Windows account, the file is noise.
- That is the same protection the game gives its own saved login, which it writes to `preferences.xml` the same way.
- Nothing is ever sent anywhere. No token, no address, no nickname. This mod makes no request of its own, to unicum.gg or to anyone else.
- Nothing is ever written to the log. Not the tokens, not the addresses.
- On a client that cannot encrypt, the mod stores nothing and leaves the login screen alone, rather than quietly falling back to plain text.

**Honest limits**

- **It is not a Game Center account picker, and cannot be.** The Game Center hands the game exactly one account — whichever was active when it launched it — and offers the game no way to list the others or ask for a different one. That is not an oversight in this mod; the interface has no such call. Choosing an account here signs in beside the Game Center, not through it.
- So choosing anything but the first row hands the login back from the Game Center, and the client says so in its own words before showing you the ordinary form with the address filled in. Choosing the first row again gives the Game Center its screen back.
- Every account has to sign in by hand once, with this mod installed and the switch on, before it can appear in the list.
- A token does not last forever. The login server decides when, and when it does you type that one password again and the account goes back to one choice.
- If the Game Center signs you straight into the game, you never really see the login screen. Use the client's own **Change account** to get to it, and the dropdown is there.
- One server region per installation, because one installation is one region.

**What it sends**

- Nothing. This mod reads what the client already holds and writes it back into the client's own form.
- The unicum.gg core ships inside this archive and is not optional. The core does send the battles this client plays, your vehicle setups (which tanks your garage holds, how each is equipped, and your marks of excellence) and the replay file the client already wrote, which is what puts them on your unicum.gg page. When: a battle's result and its replay file once the battle is over and you are back in the garage, your tank setups while you are in the garage, and nothing at all while you are in a battle.
- None of that happens until you link an account and turn it on yourself: linking alone sends nothing. The mod offers the link when you are in the garage without one, and you can close it; everything this archive installs works without it. Each of the three is off until you enable it, from the single box on the link screen (which turns all three on at once) or its own box in the mod's settings, under What this mod sends, kept per account and not per computer. The replays ride with the battles: turning the replays on turns the battles on too, and turning the battles off takes the replays with them. Nothing of a kind leaves your client until you turn it on; unticking it stops everything of that kind not yet gone, the rest of a replay already going out included, but cannot recall what the site already has.

**Fair play**

It touches nothing in a battle and reveals nothing about anybody. It fills in a login form, with a ticket the game issued to this PC, through the game's own sign-in call.

**More from unicum.gg**

- [The full pack](https://wgmods.net/7928/)
- [Statistics](https://wgmods.net/8265/)
- [Twitch](https://wgmods.net/8266/)
- [Reload Announcer](https://wgmods.net/8264/)
- [Detachment Sort](https://wgmods.net/8267/)
- [Player names on Minimap](https://wgmods.net/8311/)

Links
[Website](https://unicum.gg)
[Discord](https://discord.gg/Hqbfb8YPbU)
[Source code](https://github.com/unicum-gg/unicum.gg-mod)
[Support the project](https://unicum.gg/support)

## Installation

1. Unzip the archive into your World of Tanks folder. Everything it holds goes into mods/{client}/.
2. Start the game.
3. Open the unicum.gg settings and turn on **Remember the accounts I sign in with**, then sign in as usual. From the next visit to the login screen, that account is in the dropdown.

Settings: the unicum.gg tab in the game's own settings window.
