# Discord presence: the statuses to show

Every state a player can be in, and what the Rich Presence shows for it. Build
order is at the bottom; tick a line off as it ships.

## The frame

The "Playing" line is fixed to the app's name, **World of Tanks (unicum.gg)**,
and cannot be set per activity. Everything else is ours to fill:

- **details** — line 1
- **state** — line 2
- **large image** + its hover text
- **small image** (a badge on the large one) + its hover text
- **timestamps** — an elapsed clock (from a start) or a countdown (to an end)
- **party** — a `current / max` count, drawn as its own little group pill
- up to **two buttons** (label + url)

What the mod can read today, and so what these may rest on: garage vs battle
(`isPlayerAccount`), the current vehicle (`g_currentVehicle`: name, tier,
nation, class), the arena (`geometryName` for the map, `gameplayName` + arena
type for the mode, the team scores, alive/dead), and the prebattle unit
(platoon, detachment and training rooms carry a member list).

Discord rate-limits SET_ACTIVITY to a handful of updates per 20s, so the live
numbers (score, damage) refresh on a timer of a few seconds, not every shot.

## In the garage

- [x] **Garage, a tank selected** — the default
  - details: `In the Garage`
  - state: `<tank> · Tier <n>` e.g. `Object 140 · Tier X`
  - large image: a garage/hangar still or the unicum.gg mark · small image: the
    tank's nation or class
  - clock: time in the garage

- [ ] **Garage, in a platoon**
  - details: `In the Garage`
  - state: `In a Platoon`
  - party: `2 / 3`

- [ ] **A special mode's lobby** (Frontline, Onslaught, Steel Hunter…)
  - details: `In the <Mode> lobby`
  - state: the tank, or the mode

- [ ] **Detachment room (Stronghold / Skirmish)**
  - details: `In a Stronghold detachment`
  - state: the tank, or the detachment
  - **party: the member count** `7 / 15`

- [ ] **Training room**
  - details: `In a Training Room`
  - **party: the player count** `4 / 30`

## Between

- [x] **Searching for a battle** (the queue) — shipped
  - details: `Finding a battle`
  - state: `<tank> · Tier <n>` (the tank being queued in)
  - detected from the client's own prebattle dispatcher (`entity.isInQueue()`)

- [ ] **Loading into battle**
  - details: `Loading…`
  - state: `<map>`

## In battle

- [x] **In battle, alive** — the core
  - details: `<map> · <mode>` e.g. `Himmelsdorf · Random Battle`
  - **state: the live `Score 4:5 · 2,340 dmg`** — the frag score and the
    player's own damage dealt, which is the part worth watching and is what
    makes it feel live
  - clock: elapsed since the battle began (held stable while the score moves)
  - still to do: large image = **the map**, small image = **the tank**
    (class/nation), both of which need art uploaded to the Discord app

- [x] **In battle, destroyed (spectating)**
  - details: `<map> · <mode>`
  - state: `Destroyed · <own damage>` e.g. `Destroyed · 2,340 dmg`

- [ ] **Battle results (brief)**
  - details: `Reviewing the battle`

## Edges / optional

- [ ] **Launch / login screen** — nothing, or a quiet `Launching…`
- Long idle in the garage stays "In the Garage" (no special state).

## Modes to name (for the mode token)

**Shipped, and from the client itself rather than a table.** The mode is read
the way the battle results read it: a random battle shows its gameplay
(Standard Battle / Encounter / Assault) via `#arenas:type/<gameplay>/name`,
every other GUI type shows `#menu:loading/battleTypes/<arenaGuiType>`. Both are
the client's own localised strings, so the names follow the client's language
and no mode table can drift. (The tier numeral is likewise the client's own
`int2roman`, not a table, so XI and beyond read right.)

## The unicum.gg layer (what sets it apart from a generic presence)

- **Button "My unicum.gg profile"** → the player's own page, not just the site.
- A second button is possible: "Get the mod" / "unicum.gg".
- The mark's hover text: `unicum.gg`.

## Privacy / settings (opt-in, per account)

The player can switch off, line by line: master on/off · show the **tank** · the
**map** · the **mode** · the **platoon** · the **score** · the **damage**. Plus
**"Quiet in battle"** (just `In battle`, no map or numbers) and
**"Show nothing"** (push no activity at all).

## Build order

- **v1 (in place / near)**: garage + tank, in battle + map, the unicum.gg
  button, the clock.
- **v2 (shipped, less the images)**: the clean mode token, the tier in the
  garage, the live score + damage in battle, and the destroyed state are in.
  Left over: small image = tank, large image = map, which both need art
  uploaded to the Discord app.
- **v3**: the queue ("Finding a battle") is in. Left: party/member counts
  (platoon, detachment, training), special-mode lobbies, the battle-results and
  loading states, the images, and the full opt-in settings.
