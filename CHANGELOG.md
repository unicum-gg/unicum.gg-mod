# Changelog

## 0.21.7

### Fixed

- [Core] The loadouts box staying ticked when the site refuses it
- [Core] The loadouts dialog opening the support page on Close
- [Core] An account switch mid-sign-in saving under the wrong account

### Removed

- [Core] The standalone Support button from the settings

<!-- 1 commit(s) not shown, being invisible to a player:
     close the sessions the supporter checks leak
-->

## 0.21.6

### Fixed

- [Core] A timed-out sign-in cancelling the retry when linking an account

## 0.21.5

### Improved

- [Core] The account-link flow with a cover, a spinner and instant feedback

### Fixed

- [Core] A stuck spinner, a redundant poll and a watcher leak in the link flow

<!-- 1 commit(s) not shown, being invisible to a player:
     the dev workflow with an in-settings unlink button
-->

## 0.21.4

### Fixed

- [Core] Ignore repeat continue while a sign-in token is being fetched
- [Core] Free the link when a dropped token callback leaves Continue stuck

<!-- 12 commit(s) not shown, being invisible to a player:
     make the hub-page drift check advisory, not a build gate
     split the absence checks into a package under 400 lines
     split four check modules into packages under 400 lines
     split seven large check modules into packages under 400 lines
     lift the selftest check sequence into suite.py under 400 lines
     split the release tooling and board visuals under 400 lines
     scan tools for the 400-line limit too
     split the two oversized stylesheets under 400 lines
     scan our css for the 400-line limit too
     name each changelog line's mod and filter each hub page to it
     collapse an all-mods changelog tag to All and label the history
     read each mod's settings identity from its manifest
-->

<!-- 2 commit(s) held back, touching only a mod this release does not
     ship (in development: accounts, restyle):
     drop the Python problem matcher so expected test tracebacks stop annotating green builds
     the GitHub actions off the deprecated node20 runtime
-->

## 0.21.3

### Fixed

- [Core, Discord Presence] Say signing in at the login screen, not loading into battle

## 0.21.2

### Fixed

- [Core] Hold a link's sign-in token to the request that asked for it

## 0.21.1

### Fixed

- [Core] Point the profile link at the linked account, not the live nickname

## 0.21.0

### Added

- [Core] A link-without-sharing choice and site links to the account link screen

### Fixed

- [Core] The account link title losing the space before the nickname
- [Core] The account's sharing choice not being honored on link

## 0.20.0

### Added

- [Statistics] The russian statistics listing

### Improved

- [All] The hub listings to opt-in, sharing off until the player turns it on
- [All] The listings to say the replays ride with the battles
- [Core] The account-link screen into a one-click session flow
- [Core] The opt-in comments to the session link flow
- [All] The listings to the one-click session flow

### Fixed

- [Core] The hub-page write being refused without a Referer
- [Core] The completion screen note that still said two links
- [Core] Record the opt-in for the linked account, not the one signed in now

<!-- 2 commit(s) not shown, being invisible to a player:
     split the link window's scaling into its own module
     the size check to also cover the mod's gameface js
-->

## 0.19.0

### Added

- [Core] The sharing opt-in so nothing uploads until the player turns it on

### Fixed

- [Core] The sharing-off drop so it spares another account's unsent battles

## 0.18.0

### Added

- [Core] A release runbook for shipping and publishing a mod
- [Discord Presence] The discord russian hub listing
- [Discord Presence] The discord mod's hub page id
- [Core] Discord to the hub-links blurb
- [Core] A replay-chat disclosure to the account link screen

### Fixed

- [Core] Make the russian-listing reminder not read as an exhaustive list
- [Core] Make the build mod order deterministic and read manifests as utf-8
- [Core] Read the manifest with io.open so Python 2.7 imports mods too
- [Discord Presence] Hold the account selector in development and release discord presence

<!-- 3 commit(s) not shown, being invisible to a player:
     a selftest reminder for shipped mods missing a russian listing
     let mods self-register, so adding one touches no seam
     build the mod manifest from each mod.json, not a hand-written list
-->

<!-- 2 commit(s) held back, touching only a mod this release does not
     ship (in development: accounts, restyle):
     statistics gallery with players-panel and names-above shots
     the statistics settings shot and cover proof
-->

## 0.17.0

### Added

- [Core] A discord rich presence mod
- [Core] Queue, platoon, loading and a richer battle to the presence

### Improved

- [Core] Pace the discord presence under the update rate limit

### Fixed

- [Core] Answer discord's keepalive and let stop break a blocked read
- [Core] Keep a mod's saved settings across its section registration
- [Discord Presence] Hold the discord pipe fd and clock steady under teardown and display
- [Discord Presence] Gate the discord presence on the pack-wide master switch
- [Core] Stop the preserve pass from reviving a rejected uploads answer
- [Core] Name an out-of-date mod archive instead of dropping it in silence
- [Core] Keep the failed-install log honest and its check off the live session

<!-- 10 commit(s) not shown, being invisible to a player:
     the discord mod from presence to discord
     register mod settings as sections, discord first
     move reload's settings onto its own section
     move the account selector's setting onto its own section
     move the minimap labels' settings onto their own section
     give sections a data channel and move the detachment sort onto one
     move twitch's settings onto its own section
     room_orders into the skirmish mod that owns it
     move the ratings off the core onto the statistics mod
     cover the nested altOnly carry-over with a section registered
-->

<!-- 1 commit(s) held back, touching only a mod this release does not
     ship (in development: discord, restyle):
     repoint the visual board at the moved badge and preview modules
-->

## 0.16.4

### Fixed

- [Core] Keep the context-menu hook working after a reload purges its module
- [Core] Scope the closed-archive replay cleanup and its pause to the owning account
- [Core] Keep the replay opt-out and backoff per account on every path

## 0.16.3

### Improved

- [Core] Spell out that sharing your vehicles includes the garage roster and marks of excellence

### Fixed

- [Core] Turning off replay sharing no longer drops another account's replays on a shared computer

<!-- 1 commit(s) not shown, being invisible to a player:
     the tool that reads the moderation's comments now posts on the field the hub expects
-->

## 0.16.2

### Improved

- [Core] Scrub credentials from our own logs, not only the browser's
- [Reload Announcer] The reload listing to say standalone starts on Every gun
- [Twitch] The Twitch panel says it is off on an unsupported realm, not a dead Connect
- [Detachment Sort] The skirmish listing: the sort works without linking
- [Reload Announcer] Bring the Russian reload listing in line with the English

### Fixed

- [Twitch] Stop the battle Twitch window covering the players panel's top rows
- [Core] Never offer the account link or request a token off EU/NA/ASIA
- [Core] Drop only the unreadable replay, not the queue's head

## 0.16.1

### Fixed

- [Core] Keep the sign-in token out of game.log on every path

<!-- 1 commit(s) not shown, being invisible to a player:
     a way to read the moderation's comments, and say what the panel shows now
-->

## 0.16.0

### Added

- [Core, Statistics] What every battle screen says, and the frame rate back

### Fixed

- [Core] Stop opening the Discord on every click after linking
- [Core] Keep the build a vehicle was last used with when its slots empty

## 0.15.3

### Improved

- [Core] Build for the game client 2.4.2.2

<!-- 1 commit(s) not shown, being invisible to a player:
     releasing a new game client with no pull request to merge
-->

## 0.15.2

### Improved

- [Statistics, Twitch, Reload Announcer, Detachment Sort, Player names on Minimap] Align the shared paragraphs across every mod readme
- [Core] Give the accounts readme the section the six others have
- [Core, Twitch] Give the Twitch panel one line of its own in the settings

### Fixed

- [Twitch] Keep a pasted link inside the Twitch panel
- [Twitch] Give a Twitch name its colour back in the garage panel
- [Core] Write resource files where the client reads them
- [Twitch] Reopen a Twitch chat connection that has gone silent
- [Twitch] Drop the invisible characters a Twitch bot pads its messages with

<!-- 6 commit(s) held back, touching only a mod this release does not
     ship (in development: restyle):
     the first two Twitch shots, both unrepeatable
     the garage Twitch panel with a live chat in it
     the Twitch battle chat and its receiver
     drop B9 from the Twitch page's shot list
     retake the Twitch sub-tab on the settings it has now
     the Twitch page's gallery and the crop its cover carries
-->

## 0.15.1

### Improved

- [Detachment Sort] The detachment readmes with the text the page already serves

### Fixed

- [Core] The hub notes carrying a commit a player never sees

<!-- 1 commit(s) not shown, being invisible to a player:
     the per-page zips to the release
-->

<!-- 1 commit(s) held back, touching only a mod this release does not
     ship (in development: restyle):
     the reload shots and the cover cut from them
-->

## 0.15.0

### Added

- [Core] Make the hub steps that lived in my memory part of the tools
- [Reload Announcer] Say in the journal whether a battle is announcing, once each way
- [Core, Reload Announcer] Start announcing on when the mod came alone, off when it came in the pack
- [Reload Announcer] Say why a reload was not announced, once per reason per battle
- [Core, Reload Announcer] A setting for the shortest reload announced, which was a constant
- [Reload Announcer] Announce the gun overheating, which arrives nowhere near a reload
- [Core] The realm the game's own window cannot serve

### Improved

- [Core] Build for the game client 2.4.2.1

### Fixed

- [Core] Find the release's own files, wherever the release is run from
- [Reload Announcer] Say which reload actually changes the chat line
- [Core] The in-game link refusing every player but ours

<!-- 1 commit(s) not shown, being invisible to a player:
     Revert "📝 fix say which reload actually changes the chat line"
-->

## 0.14.7

### Improved

- [Core] Link the account from inside the game, with no sign-in token written to game.log

### Fixed

- [Core] Say on the link screen that uploads start at once, and that skipping costs nothing
- [Core] Keep every spelling of a token out of the lines the mod writes to the log

## 0.14.6

### Fixed

- [Core] Stop an upload at the door of a battle, not only before it starts
- [Core] Stop a transfer when the account changes under it, rather than re-signing it

## 0.14.5

### Fixed

- [Core] Read the account and its link in one breath, so they cannot disagree
- [Core] Send a battle only to the account that played it
- [Core] Keep a replay with the account that played the battle it belongs to
- [Core] Hold a loadout withdrawal to its account at the moment it is sent
- [Core] Guess at nobody for a withdrawal that names no account

<!-- 1 commit(s) held back, touching only a mod this release does not
     ship (in development: restyle):
     the reload page's gallery, waiting on the two shots only the player can take
-->

## 0.14.4

### Fixed

- [Core] Owe a loadout withdrawal to the account that asked for it, and to no other

## 0.14.3

### Fixed

- [Core] Stop an upload the moment the player withdraws it, not after it
- [Core] Carry an older choice to stop an upload forward, instead of dropping it
- [Core] Say which box stops an upload, in the two tooltips that denied there was one

## 0.14.2

### Fixed

- [Core] Take the wargaming token out of every address of ours

### Removed

- [Core] The leftovers of the proof the moderator refused

<!-- 3 commit(s) held back, touching only a mod this release does not
     ship (in development: restyle):
     the detachment list crop the skirmish cover is built on
     the five images sent to the skirmish page
     put the composed gallery on the skirmish page, not raw frames
-->

## 0.14.1

### Improved

- [Core] Say the way out in a line of its own, naming no other mod
- [Core] Take the replays with the battles when they are turned off
- [Core] Drop the battles still waiting when the box is unticked
- [Core] Untick the replay box with the battle box, on screen and on disk
- [Core] Tick the battle results back when the replays are asked for

### Fixed

- [Core] Draw the way out on the link window's first screen
- [Core] Draw the last screen whoever opened the link window
- [Core] Leave the loadout-hiding box out when no account is linked

## 0.14.0

### Added

- [Core] A box that stops each upload, kept per account

### Improved

- [Core, Statistics, Twitch, Reload Announcer, Detachment Sort, Player names on Minimap] Say what the mod sends and when, on the link screen and in every listing
- [Core] Offer the account link once per sign-in, instead of every other minute, and
  open nothing at all without showing that screen first

## 0.13.0

### Added

- [Core] The restyle as a mod of the pack
- [Core] A real backdrop filter behind the settings window
- [Core] A local override to leave a mod uninstalled
- [Core] The login-screen account selector with Game Center sign-in
- [Core] The account settings to the settings window
- [Core] The five minimap shots and the cover cut from them
- [Statistics, Twitch, Reload Announcer, Detachment Sort, Player names on Minimap] The minimap hub page and its cross-links
- [Core, Statistics, Twitch, Reload Announcer, Detachment Sort, Player names on Minimap] The cross-links between every hub page, as names only
- [Player names on Minimap] The russian page of the minimap mod
- [Core, Detachment Sort] A setting for the order a detachment list opens in
- [Reload Announcer, Detachment Sort] The russian pages of the reload announcer and the detachment sort
- [Core] The images actually sent to the minimap page
- [Core] Linking your account from inside the game: one screen says what the account is for and what is read, Wargaming’s own page opens in that same window, and the answer is shown there too
- [Core] The link offering itself when the garage has no account behind it

### Improved

- [Core] The backdrop into glass instead of a plain blur
- [Core] The pack to install one archive per mod
- [Core] Name the mod and its version in every request it makes
- [Core, Player names on Minimap] The minimap labels to start on the player name, behind Alt
- [Core] The pack description to fit the hub's ceiling
- [Core] The pack page to say what the mod really sends, in both languages
- [Detachment Sort] The detachment page for the fixes and the hub's ceiling
- [Core] The link window drawn in the site’s own typeface and icons, centred and sized to the screen
- [Core] Show the loadouts switch to everyone and say what it needs
- [Core] Answer the loadouts switch with a dialog, not a garage notice

### Fixed

- [Statistics, Twitch, Reload Announcer, Detachment Sort] The statistics archive shipping without its flags or its markers
- [Core] The room flags never reaching the view
- [Core, Player names on Minimap] The minimap settings hiding with the ratings archive
- [Core] Every tank menu entry doing nothing when clicked
- [Core] The description leaving out the battles and the replays it sends
- [Core] The sort dropdown drawing without the mod that names its orders
- [Core, Detachment Sort] The settings window naming the detachment orders its own way
- [Core, Detachment Sort] The rating order being offered without the archive that fills it
- [Core] The settings window offering an order the room does not
- [Core] The in-game link landing on wargaming.net's home page
- [Core] The in-game link asking for a second confirmation
- [Core] The login screen losing its e-mail box when nothing is remembered

### Removed

- [Statistics] The minimap labels from the ratings page
- [Core] The wargaming token from every upload
- [Core] The full-screen screen drawn over the garage
- [Core] The Manoeuvres probe, which had outlived its question

<!-- 31 commit(s) not shown, being invisible to a player:
     the ratings product's name to statistics
     the hub pages' text to the repo, and a check that it has not drifted
     the hub page write sending the language as the object it reads back
     the four product pages, and cross-link every page to the others
     a generator for the pages' cross-links, and keep dead ones off the pack
     the hub publisher to take any product, not only the pack
     the product vocabulary to mod, and name the whole thing the pack
     the restyle of every olive control, from the client's own recipes
     the minimap labels into their own mod
     the suite testing a developer's own overrides
     the size ratchet with the module that grew unwatched
     the suite running a developer's probe in every run
     a game client per worktree, so two agents stop sharing one
     drop the layout road openwg stopped answering at 1.2.2
     another mod's name from the hangar button's note
     the install guide's reason for the first restart
     the dev bootstrap reporting a version that never existed
     the release check to read a release as its archives
     the ci and the docs for the pack's new shape
     the pack's install guide counting files the zip no longer has
     a development status, so an unfinished mod reaches no player
     the release notes to hold back a mod in development
     the hub publisher raising before it sends anything
     the account suite and its login fakes
     the minimap mod to the title it ships under
     the release notes announcing work no player receives
     the Game Center login prototype
     the release notes counting the caption mark as shipped art
     the in-game link to come back on our own page
     the link measured working end to end, in one window
     split the two link modules the night had grown past 400 lines
-->

<!-- 57 commit(s) held back, touching only a mod this release does not
     ship (in development: restyle):
     the screenshot list the five hub pages need
     the screenshot list to ask for whole screens only
     the tools that restyle the client's window chrome, and the frame
     the style guide, generated from the tokens the build draws with
     the window frame from measurements of the client's own screens
     the frame to be built from the client's textures, not from shapes
     the restyle to reach the slider patterns and the stepper
     the audit to see what it had been reporting clean
     the install path to come from version.xml, not from a sort
     the window to let the scene through, by lifting the right layer
     the shape parser, the tag headers, and two checks that could not fail
     the spacing by keeping the margins the client art leaves
     the shape parser to see the styles declared mid shape
     the settings tabs to answer the pointer again
     the readme for the three symbols a group box takes
     the tab note with what the screen actually shows
     the restyle readme to the shape the other mods use
     the extractor for the textures every drawing is built from
     the context menu to the restyle
     the context menu panel, which was 73 pixels too wide
     the hangar blur behind the restyled windows
     the restyle readme for the blur, and for the fourth library
     the window to sit on a blurred garage, not a dark one
     the ESC menu's own curtain, which was hiding the blur
     the blur to catch the ESC menu instead of the window itself
     the blur log to stop asking for a window that is not there yet
     the blur to hold one slot instead of leaking a dictionary
     the blur to frost the window instead of the whole screen
     the restyle readme to what the archive actually ships
     the two dividers that shared one name
     the olive rule the whole tab strip sits on
     the redesign readme to the five libraries it builds
     three faults in the window blur, one of them mine twice over
     the transparency arithmetic and name what the face depends on
     the window showing a sharp ESC menu through its glass
     a census that missed two script roots, and the last stale alphas
     the hangar reading through the backdrop as a stain
     the grain and the scratches from every surface
     the scene blur still compensating for grain that is gone
     the scroll pane shadow, and why it is not shipped
     the tab hover covering only part of the tab
     a check for replacements bigger than the art they replace
     the slider handle filling its whole bitmap
     the radio button to the restyle
     a check for khaki a bitmap's average hides
     what the shipped libraries still drew in khaki
     the settings window keeping the old window face
     the settings blur taking the restyle down with it
     the release workflow for the new shape, and its stale pause note
     the minimap shots to the screenshot list
     one cover template the six hub pages share
     the account selector to the shots and its cover
     the minimap settings shot, which an open dropdown cannot hold
     one gallery template the hub pages share
     the gallery caption to carry the mark instead of a dash
     the detachment settings shot to the list
     the detachment settings shots
-->

## 0.12.0

### Added

- [Core] Building one archive per product, and the contract their entries keep
- [Core] The settings showing only the products that are installed
- [Core] The product descriptions to the ignore list, except the core's
- [Core] One settings entry per product, named for the sidebar that lists them

### Improved

- [Core] The log to name the settings entries where they are registered
- [Core] The third-party settings page with the sections the game's tab has
- [Core] The core's settings sections: General rather than Garage
- [Core] Build for the game client 2.4.2.1

### Fixed

- [Core] A product's entry starting the whole mod, and its page never appearing
- [Core] Applying settings from another tab jumping to the unicum.gg one
- [Core, Twitch] The account card belonging to the Twitch product
- [Core] The account card drawing empty, its state published to nobody

### Removed

- [Core] The two boxes that could stop an upload

<!-- 10 commit(s) not shown, being invisible to a player:
     the convention with which commits stay out of the player notes
     the entry point into a core and one installer per product
     the check that a core with no product on disk still starts
     the ratings product into a package of its own
     the Twitch product into a package of its own
     the core into a package of its own, and the tree is the architecture
     each product's web assets in with its code, and the last debt with them
     the ratings product to statistics
     the icon generator writing outside any product's folder
     the release check reading the package as it was before the split
-->

## 0.11.1

<!-- 4 commit(s) not shown, being invisible to a player:
     the release to stop handing versions to a page nobody can publish
     the product boundaries with what the live client answered
     the product boundaries, and a check that refuses to let them blur
     which product ships each file the build takes from outside src
-->

## 0.11.0

### Added

- [Core] A client keeping the secret the site mints for it
- [Core] The proof of an account saying what it did

### Fixed

- [Core] The uploads proving the account with half a browser sign-in
- [Core] An upload burning its token request inside the mint cooldown
- [Core] An upload giving up on a token the other two had just taken

## 0.10.1

### Improved

- [Core] Build for the game client 2.4.2.0

## 0.10.0

### Added

- [Core] The body of a refusal to the loadout sweep's log
- [Core] What a player does on this tank, in this mode, to the battle Tab
- [Core] Holding Alt to put a battle row on the tank that player brought
- [Core] Choosing whether a battle row rests on the tank or on the career
- [Core] Drawing the tank's whole record where the mode has none
- [Core] A dropdown choosing which figures a battle row shows
- [Core] The Tab screen honouring the figures choice, and a win rate where there is no rating
- [Core] The average win rate beside a team's average rating
- [Core] The results screen honouring the figures choice
- [Core] A preview of the battle row in the settings
- [Core] The same preview to the Garage tab, and correct what it said about counts
- [Core] The preview naming each figure it draws
- [Core] The preview drawing captioned badges
- [Core] The preview following a choice before it is applied
- [Core] The period to the corner chip
- [Core] Every screen previewing its own row
- [Core] The sample row carrying the name its badges hang off
- [Core] The mod's rating taking over the stronghold table's Rating column
- [Core] A one-shot probe for the stronghold page's class names
- [Core] The stronghold preview panel carrying the mod's ratings
- [Core] The detachment list carrying each line-up's average
- [Core] A chip the mod can draw on its own, and one naming behind it
- [Core] The skirmish room's own Rating column carrying the mod's figure
- [Core] The detachment list's flags as a column of their own
- [Core] The battle screens naming the columns above a team's average
- [Core] Real columns: every badge in one drawn to the same width
- [Core] A battle row holding a column's place where it has no figure
- [Core] The Tab screen drawing its figures as columns
- [Core] The Tab screen naming its columns on the heading line

### Improved

- [Core] The battle Tab asking for the pairs apart from the roster
- [Core] A battle asking for its tanks once instead of once a row
- [Core] The preview tagging a badge in its corner, at its usual size
- [Core] The corner chip being large enough to read
- [Core] The probe off, with what it found written down
- [Core] The preview panel's badge matching the list's size
- [Core] The panel reusing the list's own badge element
- [Core] The stronghold page drawing the mod's own badge
- [Core] The detachment list's flags to the end of the clan column
- [Core] The view log to say which build it just loaded
- [Core] The skirmish room to drop the win rate and the battle count
- [Core] A column's name to be drawn as wide as the column

### Fixed

- [Core] Holding Alt emptying a battle row instead of putting it on the tank
- [Core] The Alt swap guarding on a surface that does not exist
- [Core] A skirmish row showing a bare battle count and nothing else
- [Core] A team's average being drawn in a box one badge wide
- [Core] The tagged badges tilting the row, and enlarge their chip
- [Core] A team's average answering a different question from its rows
- [Core] A team's average staying empty when its figures are the tank's
- [Core] The average staying empty where the rows fall back to careers
- [Core] The column's name being written into the site's header icon
- [Core] The preview panel keeping Wargaming's numbers under our column name
- [Core] The extended info key throwing the stronghold page's work away
- [Core] The stronghold window going black on the site's next render
- [Core] A caller being told its answer had landed while it was in the air
- [Core] The site's own figure flashing in the column the mod took over
- [Core] The room column's name sitting beside the figures it names
- [Core] A battle header's column names running into each other
- [Core] The detachment list's figures sitting off the centre of their column
- [Core] A column's name being square where every badge is rounded

<!-- 3 commit(s) not shown, being invisible to a player:
     a failed wgmods hand-off having no way to be retried
     the bot proposing a release with nothing to tell players
     the preview naming each badge instead of listing them underneath
-->

## 0.9.0

### Added

- [Core] Offering a replay whose battle the table cannot hold
- [Core] Personal rating and wtr to the ratings a player can read

### Fixed

- [Core] Ask the server which months it holds instead of mirroring the rule

<!-- 3 commit(s) not shown, being invisible to a player:
     Merge remote-tracking branch 'origin/main'
     the release zip's name to carry the game version
     Merge remote-tracking branch 'origin/main'
-->

## 0.8.0

### Added

- [Core] State the garage as a list, not only as loadouts
- [Core] Open the player's own page from the account card
- [Twitch] Choose where the Twitch chat shows in battle
- [Core] Replace the battle-sharing box with one that hides the battle list
- [Core] The platoons the client numbers to each battle sent
- [Twitch] A size for the chat text, in the panel and in the battle chat

### Improved

- [Core] Drop the fill the hangar's own cards do not have
- [Core] Wear the hangar's own card decor instead of copying it
- [Core] Draw the panel and the card as the hangar draws its own
- [Core] Soften the panel's borrowed noise to the hangar's own read strength
- [Core] Give the chat window the garage's own edge
- [Core] Build for the game client 2.4.1.1

### Fixed

- [Core] Announce the reload the C key starts
- [Core] Point the deferred imports the package split left behind
- [Core] Stop one refused battle from holding up every battle behind it
- [Core] Match the hangar's own hover on the account card
- [Core] The hover layer was three times too strong
- [Core] Give the panel's borrowed noise a widget's strength
- [Core] Let the panel's border take the card's own strength
- [Core] Give the chat panel an edge that survives a render and a battle
- [Core] Keep the window's place over a battle the client started in
- [Core] Read the account from the arena in a battle with no lobby behind it
- [Core] The master switch stopping the battle uploads (#10)
- [Core] Frontline battles naming only the first tank and earning for only one
- [Core] Frontline replays never being sent because their results ran past the header window
- [Core] The settings window taking the mod down at every start
- [Core] Reading an order into the lives of a vehicle that respawned

<!-- 16 commit(s) not shown, being invisible to a player:
     hold the file size convention with a ratchet
     split battles.py into a package
     split loadouts.py into a package
     split replays.py into a package
     split settings_window.py into a package
     split twitch_window.py into a package
     split twitch.py into a package
     split settings.py into a package
     split game_link.py into a package
     split tank_button.py into a package
     split battle.py into a package
     split lobby.py into a package, the last one over the limit
     check every name the mod takes from itself
     the import check failing on the gitignored local settings (#11)
     a release pull request that publishes the mod when merged
     the hand-off of each release to the wgmods publisher
-->

## 0.7.1

### Fixed

- [Core] Read the client's battle result types, not our own module
- [Core] Stop a recovered battle closing the player's results screen

## 0.7.0

### Added

- [Core] Sending a replay in pieces when it is too long for one request
- [Core] Ask for a battle's results as soon as it is announced

### Improved

- [Core] Set the sort dropdown as far from its edge as the title is from its
- [Core] Ask the disk once whether a badge is drawn, not once per draw
- [Core] Pick the newest replays by name instead of statting the folder
- [Core] Let the battle tab screen rest while it is not on screen
- [Core] Announce a reload as its report lands, not half a second later

### Fixed

- [Core] Keep the wanted replays through a rate limit
- [Core] Let the queue past a replay the server keeps refusing
- [Core] Stop offering replays the game will never put on the wire
- [Core] Stop freezing the game thread for a second to save the lookup cache
- [Core] Announce the reload a change of shell starts

### Removed

- [Core] The stack sampler, which broke the game it was measuring

## 0.6.0

### Added

- [Core] The ratings to the battle Tab screen, drawn in its page

### Fixed

- [Core] Send the ammunition and supplies cost the client reports as tuples
- [Core] Stop asking for battle results from inside a battle, and keep the try
- [Core] Sample a battle with one timer instead of one per battle
- [Core] Count a claim before it is sent, so a synchronous answer cannot break it
- [Core] Rebuild the whole receiver list, so the chat keeps its caret
- [Core] Take back the panel marker written before the view drew
- [Core] Answer whether the battle view draws, instead of always no

## 0.5.2

### Fixed

- [Core] The tank page button, the Twitch window and the ratings on the battle
  results screen, none of which appeared on game client 2.4.1.0. That client
  registers a mod's own views itself, and answers the older request with "not
  registered", which reads exactly like a missing file. The mod now declares
  those views the way the client asks for, and still the old way for an
  earlier client.

## 0.5.1

### Fixed

- [Core] The mod not loading at all on game client 2.4.1.0. The client moved the
  registry a Scaleform view declares itself in, and the mod read it by name at
  import time, so that one name took everything down with it: no ratings, no
  flags, no panel, nothing. It is now read through the GUI loader, and a
  client that moves it again costs the views that need it rather than the
  whole mod.

## 0.5.0

For game client 2.4.1.0.

### Added

- [Core] Report the battles this client played, with everything the game's own
  detailed report shows.
- [Core] Sampling where everybody was, while the battle runs, so a battle can be
  watched back on its map at unicum.gg.
- [Core] Sending the battle's own replay file, when the client kept one, under a
  setting of its own.
- [Core] Report the mark of excellence a battle left the gun at, and send the whole
  fleet's mark progress from the garage, for every tank ever played rather
  than only those still owned.
- [Player names on Minimap] A minimap label choice: the vehicle, the player, or both, which can wait for
  Alt like the other battle readings and takes effect without leaving battle.
- [Core] A replay tab on the battle results screen.

### Improved

- [Core] openwg_gameface 1.2.2, the build this client runs.
- [Core] Share battles by default.
- [Core] Ask whether the garage is loaded instead of waiting it out.
- [Statistics] Name the Alt row after its screen, not after the other setting.

### Fixed

- [Core] Resend only the arena description, so another mod's own labels on the
  players panel survive a rating landing.
- [Twitch] The hangar card offering Connect for a Twitch already linked.

<!-- Not shown, being invisible to a player: thirteen fixes to the battle
     reporting, the replay collection, the mark reading, the minimap labels
     and the results tab, all of them to work added in this same version; one
     code comment; and the release build reading the client version off the
     installed client rather than a mirror that lags a game update.
-->

## 0.4.1

### Fixed

- [Statistics] In the battle players list, the language flags no longer sit a couple of pixels above the badges beside them.
- [Statistics] On the loading screen, an image tag no longer shows for a moment next to the team names while the ratings are waiting for Alt.

## 0.4.0

### Added

- [Core] Your tank setups on your own unicum.gg page: equipment, directives, crew skills, field modifications, ammunition and consumables, for every vehicle in your garage. Sent when they change and when you take a tank into battle. On by default; untick Share my loadouts in the settings to stop, and everything already sent is deleted. Supporters can keep theirs off their public page while still contributing to the figures.
- [Statistics] Every rating now carries the player's win rate and battle count beside it, as badges in the same style. Each has its own switch and its own period, and the win rate can be shown to a tenth of a point.
- [Twitch] The Twitch chat a battle opens on carries what was said before it started, instead of opening empty.
- [Core] A Measure what this mod costs switch: it times what the mod does on the game's own thread, and samples which mod that thread is actually in, writing a table to python.log every ten seconds. For answering a frame rate question with a number instead of a guess.

### Improved

- [Core] The mod no longer lists a folder nine times a second in battle. That one call was 3.5% of all the Python the game's own thread ran.

### Fixed

- [Statistics] The contacts list no longer draws flags and badges over the player's name while its images are still loading.

## 0.3.0

### Added

- [Core] Right-click a player, anywhere in the game, and open their unicum.gg page or hand it to ChatGPT, Claude or Scira. In battle, in the battle results, in your contacts and in a skirmish room.
- [Core] The same on any tank: the carousel, the tech tree, the shop and the comparison.
- [Core] Two switches in the settings turn each of them off.

### Changed

- [Core] Installing is only the two files in the archive now. The mod makes what it needs on its first run and restarts the game once, so ratings are coloured badges from your very first battle instead of bare numbers.

## 0.2.0

### Added

- [Core] A settings box that brings back the unicum.gg account card once closed
- [Core] A notice saying where the account card went when it is closed
- [Core, Twitch] The garage twitch panel to the battle queue screen, in a window of its own
- [Core] The twitch panel to the battle loading screen
- [Core] A unicum.gg tab to the game's own settings window
- [Core] A support button to both settings pages
- [Core] Discord and github links beside the support button
- [Core] The alt only choice to the skirmish room
- [Core] The stronghold alt choice, a reset button and a scrolling page
- [Core] Announcing reloads for autoloaders only
- [Core] One command that cuts a release from the commits

### Improved

- [Core] The hot reload note to say a changed AS3 class waits for its app to be rebuilt
- [Core] The settings page into a garage and a battle column, one dropdown per screen, mode and alt choice
- [Core] The tank menu button icon to the hangar's own brushed silver
- [Core] The battle markers to place themselves only when something moved
- [Core] The vehicle markers to draw their shadow without a filter
- [Core] The ai entries to name the build instead of encoding it
- [Core] The written build to read as a list
- [Core] The chatgpt entry to open the page carrying the build

### Fixed

- [Core] The twitch panel notice naming a settings box that does not exist
- [Core] The team average showing its image markup as text while the battle view is still loading
- [Core] The skirmish room's member list jumping as it refreshes
- [Core] The settings tab's ground to start under its sub-tabs, with no frame
- [Core] The settings tab's buttons never reaching python
- [Core] The settings tab reaching python, and its dropdowns' row count
- [Core] The skirmish sort order not coming back from the view
- [Core] A team losing its average on the tab screen
- [Core] The skirmish sort menu showing five rows whatever it holds
- [Core] The markers covering what appears beside a row
- [Core] The claude and chatgpt entries handing a link they refuse to open
- [Core] The scroll bar running to the very bottom of the page
- [Core] The page missing the fade at its edges and its scroll bar sitting too far right
- [Core] Settings tab fade and scroll bar to match the General tab
- [Core] The release finding the client's python, not a name no PATH holds
