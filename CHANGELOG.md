# Changelog

## 0.21.3

### Fixed

- Say signing in at the login screen, not loading into battle

## 0.21.2

### Fixed

- Hold a link's sign-in token to the request that asked for it

## 0.21.1

### Fixed

- Point the profile link at the linked account, not the live nickname

## 0.21.0

### Added

- A link-without-sharing choice and site links to the account link screen

### Fixed

- The account link title losing the space before the nickname
- The account's sharing choice not being honored on link

## 0.20.0

### Added

- The russian statistics listing

### Improved

- The hub listings to opt-in, sharing off until the player turns it on
- The listings to say the replays ride with the battles
- The account-link screen into a one-click session flow
- The opt-in comments to the session link flow
- The listings to the one-click session flow

### Fixed

- The hub-page write being refused without a Referer
- The completion screen note that still said two links
- Record the opt-in for the linked account, not the one signed in now

<!-- 2 commit(s) not shown, being invisible to a player:
     split the link window's scaling into its own module
     the size check to also cover the mod's gameface js
-->

## 0.19.0

### Added

- The sharing opt-in so nothing uploads until the player turns it on

### Fixed

- The sharing-off drop so it spares another account's unsent battles

## 0.18.0

### Added

- A release runbook for shipping and publishing a mod
- The discord russian hub listing
- The discord mod's hub page id
- Discord to the hub-links blurb
- A replay-chat disclosure to the account link screen

### Fixed

- Make the russian-listing reminder not read as an exhaustive list
- Make the build mod order deterministic and read manifests as utf-8
- Read the manifest with io.open so Python 2.7 imports mods too
- Hold the account selector in development and release discord presence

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

- A discord rich presence mod
- Queue, platoon, loading and a richer battle to the presence

### Improved

- Pace the discord presence under the update rate limit

### Fixed

- Answer discord's keepalive and let stop break a blocked read
- Keep a mod's saved settings across its section registration
- Hold the discord pipe fd and clock steady under teardown and display
- Gate the discord presence on the pack-wide master switch
- Stop the preserve pass from reviving a rejected uploads answer
- Name an out-of-date mod archive instead of dropping it in silence
- Keep the failed-install log honest and its check off the live session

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

- Keep the context-menu hook working after a reload purges its module
- Scope the closed-archive replay cleanup and its pause to the owning account
- Keep the replay opt-out and backoff per account on every path

## 0.16.3

### Improved

- Spell out that sharing your vehicles includes the garage roster and marks of excellence

### Fixed

- Turning off replay sharing no longer drops another account's replays on a shared computer

<!-- 1 commit(s) not shown, being invisible to a player:
     the tool that reads the moderation's comments now posts on the field the hub expects
-->

## 0.16.2

### Improved

- Scrub credentials from our own logs, not only the browser's
- The reload listing to say standalone starts on Every gun
- The Twitch panel says it is off on an unsupported realm, not a dead Connect
- The skirmish listing: the sort works without linking
- Bring the Russian reload listing in line with the English

### Fixed

- Stop the battle Twitch window covering the players panel's top rows
- Never offer the account link or request a token off EU/NA/ASIA
- Drop only the unreadable replay, not the queue's head

## 0.16.1

### Fixed

- Keep the sign-in token out of game.log on every path

<!-- 1 commit(s) not shown, being invisible to a player:
     a way to read the moderation's comments, and say what the panel shows now
-->

## 0.16.0

### Added

- What every battle screen says, and the frame rate back

### Fixed

- Stop opening the Discord on every click after linking
- Keep the build a vehicle was last used with when its slots empty

## 0.15.3

### Improved

- Build for the game client 2.4.2.2

<!-- 1 commit(s) not shown, being invisible to a player:
     releasing a new game client with no pull request to merge
-->

## 0.15.2

### Improved

- Align the shared paragraphs across every mod readme
- Give the accounts readme the section the six others have
- Give the Twitch panel one line of its own in the settings

### Fixed

- Keep a pasted link inside the Twitch panel
- Give a Twitch name its colour back in the garage panel
- Write resource files where the client reads them
- Reopen a Twitch chat connection that has gone silent
- Drop the invisible characters a Twitch bot pads its messages with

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

- The detachment readmes with the text the page already serves

### Fixed

- The hub notes carrying a commit a player never sees

<!-- 1 commit(s) not shown, being invisible to a player:
     the per-page zips to the release
-->

<!-- 1 commit(s) held back, touching only a mod this release does not
     ship (in development: restyle):
     the reload shots and the cover cut from them
-->

## 0.15.0

### Added

- Make the hub steps that lived in my memory part of the tools
- Say in the journal whether a battle is announcing, once each way
- Start announcing on when the mod came alone, off when it came in the pack
- Say why a reload was not announced, once per reason per battle
- A setting for the shortest reload announced, which was a constant
- Announce the gun overheating, which arrives nowhere near a reload
- The realm the game's own window cannot serve

### Improved

- Build for the game client 2.4.2.1

### Fixed

- Find the release's own files, wherever the release is run from
- Say which reload actually changes the chat line
- The in-game link refusing every player but ours

<!-- 1 commit(s) not shown, being invisible to a player:
     Revert "📝 fix say which reload actually changes the chat line"
-->

## 0.14.7

### Improved

- Link the account from inside the game, with no sign-in token written to game.log

### Fixed

- Say on the link screen that uploads start at once, and that skipping costs nothing
- Keep every spelling of a token out of the lines the mod writes to the log

## 0.14.6

### Fixed

- Stop an upload at the door of a battle, not only before it starts
- Stop a transfer when the account changes under it, rather than re-signing it

## 0.14.5

### Fixed

- Read the account and its link in one breath, so they cannot disagree
- Send a battle only to the account that played it
- Keep a replay with the account that played the battle it belongs to
- Hold a loadout withdrawal to its account at the moment it is sent
- Guess at nobody for a withdrawal that names no account

<!-- 1 commit(s) held back, touching only a mod this release does not
     ship (in development: restyle):
     the reload page's gallery, waiting on the two shots only the player can take
-->

## 0.14.4

### Fixed

- Owe a loadout withdrawal to the account that asked for it, and to no other

## 0.14.3

### Fixed

- Stop an upload the moment the player withdraws it, not after it
- Carry an older choice to stop an upload forward, instead of dropping it
- Say which box stops an upload, in the two tooltips that denied there was one

## 0.14.2

### Fixed

- Take the wargaming token out of every address of ours

### Removed

- The leftovers of the proof the moderator refused

<!-- 3 commit(s) held back, touching only a mod this release does not
     ship (in development: restyle):
     the detachment list crop the skirmish cover is built on
     the five images sent to the skirmish page
     put the composed gallery on the skirmish page, not raw frames
-->

## 0.14.1

### Improved

- Say the way out in a line of its own, naming no other mod
- Take the replays with the battles when they are turned off
- Drop the battles still waiting when the box is unticked
- Untick the replay box with the battle box, on screen and on disk
- Tick the battle results back when the replays are asked for

### Fixed

- Draw the way out on the link window's first screen
- Draw the last screen whoever opened the link window
- Leave the loadout-hiding box out when no account is linked

## 0.14.0

### Added

- A box that stops each upload, kept per account

### Improved

- Say what the mod sends and when, on the link screen and in every listing
- Offer the account link once per sign-in, instead of every other minute, and
  open nothing at all without showing that screen first

## 0.13.0

### Added

- The restyle as a mod of the pack
- A real backdrop filter behind the settings window
- A local override to leave a mod uninstalled
- The login-screen account selector with Game Center sign-in
- The account settings to the settings window
- The five minimap shots and the cover cut from them
- The minimap hub page and its cross-links
- The cross-links between every hub page, as names only
- The russian page of the minimap mod
- A setting for the order a detachment list opens in
- The russian pages of the reload announcer and the detachment sort
- The images actually sent to the minimap page
- Linking your account from inside the game: one screen says what the account is for and what is read, Wargaming’s own page opens in that same window, and the answer is shown there too
- The link offering itself when the garage has no account behind it

### Improved

- The backdrop into glass instead of a plain blur
- The pack to install one archive per mod
- Name the mod and its version in every request it makes
- The minimap labels to start on the player name, behind Alt
- The pack description to fit the hub's ceiling
- The pack page to say what the mod really sends, in both languages
- The detachment page for the fixes and the hub's ceiling
- The link window drawn in the site’s own typeface and icons, centred and sized to the screen
- Show the loadouts switch to everyone and say what it needs
- Answer the loadouts switch with a dialog, not a garage notice

### Fixed

- The statistics archive shipping without its flags or its markers
- The room flags never reaching the view
- The minimap settings hiding with the ratings archive
- Every tank menu entry doing nothing when clicked
- The description leaving out the battles and the replays it sends
- The sort dropdown drawing without the mod that names its orders
- The settings window naming the detachment orders its own way
- The rating order being offered without the archive that fills it
- The settings window offering an order the room does not
- The in-game link landing on wargaming.net's home page
- The in-game link asking for a second confirmation
- The login screen losing its e-mail box when nothing is remembered

### Removed

- The minimap labels from the ratings page
- The wargaming token from every upload
- The full-screen screen drawn over the garage
- The Manoeuvres probe, which had outlived its question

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

- Building one archive per product, and the contract their entries keep
- The settings showing only the products that are installed
- The product descriptions to the ignore list, except the core's
- One settings entry per product, named for the sidebar that lists them

### Improved

- The log to name the settings entries where they are registered
- The third-party settings page with the sections the game's tab has
- The core's settings sections: General rather than Garage
- Build for the game client 2.4.2.1

### Fixed

- A product's entry starting the whole mod, and its page never appearing
- Applying settings from another tab jumping to the unicum.gg one
- The account card belonging to the Twitch product
- The account card drawing empty, its state published to nobody

### Removed

- The two boxes that could stop an upload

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

- A client keeping the secret the site mints for it
- The proof of an account saying what it did

### Fixed

- The uploads proving the account with half a browser sign-in
- An upload burning its token request inside the mint cooldown
- An upload giving up on a token the other two had just taken

## 0.10.1

### Improved

- Build for the game client 2.4.2.0

## 0.10.0

### Added

- The body of a refusal to the loadout sweep's log
- What a player does on this tank, in this mode, to the battle Tab
- Holding Alt to put a battle row on the tank that player brought
- Choosing whether a battle row rests on the tank or on the career
- Drawing the tank's whole record where the mode has none
- A dropdown choosing which figures a battle row shows
- The Tab screen honouring the figures choice, and a win rate where there is no rating
- The average win rate beside a team's average rating
- The results screen honouring the figures choice
- A preview of the battle row in the settings
- The same preview to the Garage tab, and correct what it said about counts
- The preview naming each figure it draws
- The preview drawing captioned badges
- The preview following a choice before it is applied
- The period to the corner chip
- Every screen previewing its own row
- The sample row carrying the name its badges hang off
- The mod's rating taking over the stronghold table's Rating column
- A one-shot probe for the stronghold page's class names
- The stronghold preview panel carrying the mod's ratings
- The detachment list carrying each line-up's average
- A chip the mod can draw on its own, and one naming behind it
- The skirmish room's own Rating column carrying the mod's figure
- The detachment list's flags as a column of their own
- The battle screens naming the columns above a team's average
- Real columns: every badge in one drawn to the same width
- A battle row holding a column's place where it has no figure
- The Tab screen drawing its figures as columns
- The Tab screen naming its columns on the heading line

### Improved

- The battle Tab asking for the pairs apart from the roster
- A battle asking for its tanks once instead of once a row
- The preview tagging a badge in its corner, at its usual size
- The corner chip being large enough to read
- The probe off, with what it found written down
- The preview panel's badge matching the list's size
- The panel reusing the list's own badge element
- The stronghold page drawing the mod's own badge
- The detachment list's flags to the end of the clan column
- The view log to say which build it just loaded
- The skirmish room to drop the win rate and the battle count
- A column's name to be drawn as wide as the column

### Fixed

- Holding Alt emptying a battle row instead of putting it on the tank
- The Alt swap guarding on a surface that does not exist
- A skirmish row showing a bare battle count and nothing else
- A team's average being drawn in a box one badge wide
- The tagged badges tilting the row, and enlarge their chip
- A team's average answering a different question from its rows
- A team's average staying empty when its figures are the tank's
- The average staying empty where the rows fall back to careers
- The column's name being written into the site's header icon
- The preview panel keeping Wargaming's numbers under our column name
- The extended info key throwing the stronghold page's work away
- The stronghold window going black on the site's next render
- A caller being told its answer had landed while it was in the air
- The site's own figure flashing in the column the mod took over
- The room column's name sitting beside the figures it names
- A battle header's column names running into each other
- The detachment list's figures sitting off the centre of their column
- A column's name being square where every badge is rounded

<!-- 3 commit(s) not shown, being invisible to a player:
     a failed wgmods hand-off having no way to be retried
     the bot proposing a release with nothing to tell players
     the preview naming each badge instead of listing them underneath
-->

## 0.9.0

### Added

- Offering a replay whose battle the table cannot hold
- Personal rating and wtr to the ratings a player can read

### Fixed

- Ask the server which months it holds instead of mirroring the rule

<!-- 3 commit(s) not shown, being invisible to a player:
     Merge remote-tracking branch 'origin/main'
     the release zip's name to carry the game version
     Merge remote-tracking branch 'origin/main'
-->

## 0.8.0

### Added

- State the garage as a list, not only as loadouts
- Open the player's own page from the account card
- Choose where the Twitch chat shows in battle
- Replace the battle-sharing box with one that hides the battle list
- The platoons the client numbers to each battle sent
- A size for the chat text, in the panel and in the battle chat

### Improved

- Drop the fill the hangar's own cards do not have
- Wear the hangar's own card decor instead of copying it
- Draw the panel and the card as the hangar draws its own
- Soften the panel's borrowed noise to the hangar's own read strength
- Give the chat window the garage's own edge
- Build for the game client 2.4.1.1

### Fixed

- Announce the reload the C key starts
- Point the deferred imports the package split left behind
- Stop one refused battle from holding up every battle behind it
- Match the hangar's own hover on the account card
- The hover layer was three times too strong
- Give the panel's borrowed noise a widget's strength
- Let the panel's border take the card's own strength
- Give the chat panel an edge that survives a render and a battle
- Keep the window's place over a battle the client started in
- Read the account from the arena in a battle with no lobby behind it
- The master switch stopping the battle uploads (#10)
- Frontline battles naming only the first tank and earning for only one
- Frontline replays never being sent because their results ran past the header window
- The settings window taking the mod down at every start
- Reading an order into the lives of a vehicle that respawned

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

- Read the client's battle result types, not our own module
- Stop a recovered battle closing the player's results screen

## 0.7.0

### Added

- Sending a replay in pieces when it is too long for one request
- Ask for a battle's results as soon as it is announced

### Improved

- Set the sort dropdown as far from its edge as the title is from its
- Ask the disk once whether a badge is drawn, not once per draw
- Pick the newest replays by name instead of statting the folder
- Let the battle tab screen rest while it is not on screen
- Announce a reload as its report lands, not half a second later

### Fixed

- Keep the wanted replays through a rate limit
- Let the queue past a replay the server keeps refusing
- Stop offering replays the game will never put on the wire
- Stop freezing the game thread for a second to save the lookup cache
- Announce the reload a change of shell starts

### Removed

- The stack sampler, which broke the game it was measuring

## 0.6.0

### Added

- The ratings to the battle Tab screen, drawn in its page

### Fixed

- Send the ammunition and supplies cost the client reports as tuples
- Stop asking for battle results from inside a battle, and keep the try
- Sample a battle with one timer instead of one per battle
- Count a claim before it is sent, so a synchronous answer cannot break it
- Rebuild the whole receiver list, so the chat keeps its caret
- Take back the panel marker written before the view drew
- Answer whether the battle view draws, instead of always no

## 0.5.2

### Fixed

- The tank page button, the Twitch window and the ratings on the battle
  results screen, none of which appeared on game client 2.4.1.0. That client
  registers a mod's own views itself, and answers the older request with "not
  registered", which reads exactly like a missing file. The mod now declares
  those views the way the client asks for, and still the old way for an
  earlier client.

## 0.5.1

### Fixed

- The mod not loading at all on game client 2.4.1.0. The client moved the
  registry a Scaleform view declares itself in, and the mod read it by name at
  import time, so that one name took everything down with it: no ratings, no
  flags, no panel, nothing. It is now read through the GUI loader, and a
  client that moves it again costs the views that need it rather than the
  whole mod.

## 0.5.0

For game client 2.4.1.0.

### Added

- Report the battles this client played, with everything the game's own
  detailed report shows.
- Sampling where everybody was, while the battle runs, so a battle can be
  watched back on its map at unicum.gg.
- Sending the battle's own replay file, when the client kept one, under a
  setting of its own.
- Report the mark of excellence a battle left the gun at, and send the whole
  fleet's mark progress from the garage, for every tank ever played rather
  than only those still owned.
- A minimap label choice: the vehicle, the player, or both, which can wait for
  Alt like the other battle readings and takes effect without leaving battle.
- A replay tab on the battle results screen.

### Improved

- openwg_gameface 1.2.2, the build this client runs.
- Share battles by default.
- Ask whether the garage is loaded instead of waiting it out.
- Name the Alt row after its screen, not after the other setting.

### Fixed

- Resend only the arena description, so another mod's own labels on the
  players panel survive a rating landing.
- The hangar card offering Connect for a Twitch already linked.

<!-- Not shown, being invisible to a player: thirteen fixes to the battle
     reporting, the replay collection, the mark reading, the minimap labels
     and the results tab, all of them to work added in this same version; one
     code comment; and the release build reading the client version off the
     installed client rather than a mirror that lags a game update.
-->

## 0.4.1

### Fixed

- In the battle players list, the language flags no longer sit a couple of pixels above the badges beside them.
- On the loading screen, an image tag no longer shows for a moment next to the team names while the ratings are waiting for Alt.

## 0.4.0

### Added

- Your tank setups on your own unicum.gg page: equipment, directives, crew skills, field modifications, ammunition and consumables, for every vehicle in your garage. Sent when they change and when you take a tank into battle. On by default; untick Share my loadouts in the settings to stop, and everything already sent is deleted. Supporters can keep theirs off their public page while still contributing to the figures.
- Every rating now carries the player's win rate and battle count beside it, as badges in the same style. Each has its own switch and its own period, and the win rate can be shown to a tenth of a point.
- The Twitch chat a battle opens on carries what was said before it started, instead of opening empty.
- A Measure what this mod costs switch: it times what the mod does on the game's own thread, and samples which mod that thread is actually in, writing a table to python.log every ten seconds. For answering a frame rate question with a number instead of a guess.

### Improved

- The mod no longer lists a folder nine times a second in battle. That one call was 3.5% of all the Python the game's own thread ran.

### Fixed

- The contacts list no longer draws flags and badges over the player's name while its images are still loading.

## 0.3.0

### Added

- Right-click a player, anywhere in the game, and open their unicum.gg page or hand it to ChatGPT, Claude or Scira. In battle, in the battle results, in your contacts and in a skirmish room.
- The same on any tank: the carousel, the tech tree, the shop and the comparison.
- Two switches in the settings turn each of them off.

### Changed

- Installing is only the two files in the archive now. The mod makes what it needs on its first run and restarts the game once, so ratings are coloured badges from your very first battle instead of bare numbers.

## 0.2.0

### Added

- A settings box that brings back the unicum.gg account card once closed
- A notice saying where the account card went when it is closed
- The garage twitch panel to the battle queue screen, in a window of its own
- The twitch panel to the battle loading screen
- A unicum.gg tab to the game's own settings window
- A support button to both settings pages
- Discord and github links beside the support button
- The alt only choice to the skirmish room
- The stronghold alt choice, a reset button and a scrolling page
- Announcing reloads for autoloaders only
- One command that cuts a release from the commits

### Improved

- The hot reload note to say a changed AS3 class waits for its app to be rebuilt
- The settings page into a garage and a battle column, one dropdown per screen, mode and alt choice
- The tank menu button icon to the hangar's own brushed silver
- The battle markers to place themselves only when something moved
- The vehicle markers to draw their shadow without a filter
- The ai entries to name the build instead of encoding it
- The written build to read as a list
- The chatgpt entry to open the page carrying the build

### Fixed

- The twitch panel notice naming a settings box that does not exist
- The team average showing its image markup as text while the battle view is still loading
- The skirmish room's member list jumping as it refreshes
- The settings tab's ground to start under its sub-tabs, with no frame
- The settings tab's buttons never reaching python
- The settings tab reaching python, and its dropdowns' row count
- The skirmish sort order not coming back from the view
- A team losing its average on the tab screen
- The skirmish sort menu showing five rows whatever it holds
- The markers covering what appears beside a row
- The claude and chatgpt entries handing a link they refuse to open
- The scroll bar running to the very bottom of the page
- The page missing the fade at its edges and its scroll bar sitting too far right
- Settings tab fade and scroll bar to match the General tab
- The release finding the client's python, not a name no PATH holds
