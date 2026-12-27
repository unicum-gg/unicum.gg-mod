// The static content of the link window: the icons it draws, the lines of the
// assurances card, the verified crest, and the site's own words for an ending
// that is not a link. Data only -- no DOM, no behaviour -- so LinkWindow.js
// stays the one file that builds the screens and stays under the line limit
// the checks hold the mod's JavaScript to (sizes.py).

// Phosphor's bold set, the icons the site's own login modal puts on these
// lines, in the same order. Carried as data URIs because the page has no path
// to the mod's files for anything but its own folder, and rasterised from
// markup rather than drawn as inline <svg>, which Gameface only partly reads.
const SHIELD =
    "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNTYgMjU2IiBmaWxsPSIjN2Y3ZjdmIj48cGF0aCBkPSJNMjA4LDM2SDQ4QTIwLDIwLDAsMCwwLDI4LDU2djU2YzAsNTQuMjksMjYuMzIsODcuMjIsNDguNCwxMDUuMjksMjMuNzEsMTkuMzksNDcuNDQsMjYsNDguNDQsMjYuMjlhMTIuMSwxMi4xLDAsMCwwLDYuMzIsMGMxLS4yOCwyNC43My02LjksNDguNDQtMjYuMjksMjIuMDgtMTguMDcsNDguNC01MSw0OC40LTEwNS4yOVY1NkEyMCwyMCwwLDAsMCwyMDgsMzZabS00LDc2YzAsMzUuNzEtMTMuMDksNjQuNjktMzguOTEsODYuMTVBMTI2LjI4LDEyNi4yOCwwLDAsMSwxMjgsMjE5LjM4YTEyNi4xNCwxMjYuMTQsMCwwLDEtMzcuMDktMjEuMjNDNjUuMDksMTc2LjY5LDUyLDE0Ny43MSw1MiwxMTJWNjBIMjA0Wk03OS41MSwxNDQuNDlhMTIsMTIsMCwxLDEsMTctMTdMMTEyLDE0M2w0Ny41MS00Ny41MmExMiwxMiwwLDAsMSwxNywxN2wtNTYsNTZhMTIsMTIsMCwwLDEtMTcsMFoiLz48L3N2Zz4=";
const KEY =
    "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNTYgMjU2IiBmaWxsPSIjN2Y3ZjdmIj48cGF0aCBkPSJNMTk2LDc2YTE2LDE2LDAsMSwxLTE2LTE2QTE2LDE2LDAsMCwxLDE5Niw3NlptNDgsMjIuNzRBODQuMyw4NC4zLDAsMCwxLDE2MC4xMSwxODBIMTYwYTgzLjUyLDgzLjUyLDAsMCwxLTIzLjY1LTMuMzhsLTcuODYsNy44N0ExMiwxMiwwLDAsMSwxMjAsMTg4SDEwOHYxMmExMiwxMiwwLDAsMS0xMiwxMkg4NHYxMmExMiwxMiwwLDAsMS0xMiwxMkg0MGEyMCwyMCwwLDAsMS0yMC0yMFYxODcuMzFhMTkuODYsMTkuODYsMCwwLDEsNS44Ni0xNC4xNGw1My41Mi01My41MkE4NCw4NCwwLDEsMSwyNDQsOTguNzRaTTIwMi40Myw1My41N0E1OS40OCw1OS40OCwwLDAsMCwxNTgsMzZjLTMyLDEtNTgsMjcuODktNTgsNTkuODlhNTkuNjksNTkuNjksMCwwLDAsNC4yLDIyLjE5LDEyLDEyLDAsMCwxLTIuNTUsMTMuMjFMNDQsMTg5djIzSDYwVjIwMGExMiwxMiwwLDAsMSwxMi0xMkg4NFYxNzZhMTIsMTIsMCwwLDEsMTItMTJoMTlsOS42NS05LjY1YTEyLDEyLDAsMCwxLDEzLjIyLTIuNTVBNTkuNTgsNTkuNTgsMCwwLDAsMTYwLDE1NmguMDhjMzIsMCw1OC44Ny0yNi4wNyw1OS44OS01OEE1OS41NSw1OS41NSwwLDAsMCwyMDIuNDMsNTMuNTdaIi8+PC9zdmc+";
const PHONE =
    "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNTYgMjU2IiBmaWxsPSIjN2Y3ZjdmIj48cGF0aCBkPSJNMTc2LDEySDgwQTI4LDI4LDAsMCwwLDUyLDQwVjIxNmEyOCwyOCwwLDAsMCwyOCwyOGg5NmEyOCwyOCwwLDAsMCwyOC0yOFY0MEEyOCwyOCwwLDAsMCwxNzYsMTJaTTc2LDc2SDE4MFYxODBINzZabTQtNDBoOTZhNCw0LDAsMCwxLDQsNFY1Mkg3NlY0MEE0LDQsMCwwLDEsODAsMzZabTk2LDE4NEg4MGE0LDQsMCwwLDEtNC00VjIwNEgxODB2MTJBNCw0LDAsMCwxLDE3NiwyMjBaIi8+PC9zdmc+";
const UPLOAD =
    "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNTYgMjU2IiBmaWxsPSIjN2Y3ZjdmIj48cGF0aCBkPSJNMjIwLDE2NHY0MGEyMCwyMCwwLDAsMS0yMCwyMEg1NmEyMCwyMCwwLDAsMS0yMC0yMFYxNjRhMTIsMTIsMCwwLDEsMjQsMHYzNkgxOTZWMTY0YTEyLDEyLDAsMCwxLDI0LDBaTTg0LjQ5LDEwMC40OSwxMTYsNjl2NzVhMTIsMTIsMCwwLDAsMjQsMFY2OWwzMS41MSwzMS41MmExMiwxMiwwLDAsMCwxNy0xN2wtNTItNTJhMTIsMTIsMCwwLDAtMTcsMGwtNTIsNTJhMTIsMTIsMCwwLDAsMTcsMTdaIi8+PC9zdmc+";
const GITHUB =
    "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNTYgMjU2IiBmaWxsPSIjN2Y3ZjdmIj48cGF0aCBkPSJNMjEyLjYyLDc1LjE3QTYzLjcsNjMuNywwLDAsMCwyMDYuMzksMjYsMTIsMTIsMCwwLDAsMTk2LDIwYTYzLjcxLDYzLjcxLDAsMCwwLTUwLDI0SDEyNkE2My43MSw2My43MSwwLDAsMCw3NiwyMGExMiwxMiwwLDAsMC0xMC4zOSw2LDYzLjcsNjMuNywwLDAsMC02LjIzLDQ5LjE3QTYxLjUsNjEuNSwwLDAsMCw1MiwxMDR2OGE2MC4xLDYwLjEsMCwwLDAsNDUuNzYsNTguMjhBNDMuNjYsNDMuNjYsMCwwLDAsOTIsMTkydjRINzZhMjAsMjAsMCwwLDEtMjAtMjAsNDQuMDUsNDQuMDUsMCwwLDAtNDQtNDQsMTIsMTIsMCwwLDAsMCwyNCwyMCwyMCwwLDAsMSwyMCwyMCw0NC4wNSw0NC4wNSwwLDAsMCw0NCw0NEg5MnYxMmExMiwxMiwwLDAsMCwyNCwwVjE5MmEyMCwyMCwwLDAsMSw0MCwwdjQwYTEyLDEyLDAsMCwwLDI0LDBWMTkyYTQzLjY2LDQzLjY2LDAsMCwwLTUuNzYtMjEuNzJBNjAuMSw2MC4xLDAsMCwwLDIyMCwxMTJ2LThBNjEuNSw2MS41LDAsMCwwLDIxMi42Miw3NS4xN1pNMTk2LDExMmEzNiwzNiwwLDAsMS0zNiwzNkgxMTJhMzYsMzYsMCwwLDEtMzYtMzZ2LThhMzcuODcsMzcuODcsMCwwLDEsNi4xMy0yMC4xMiwxMS42NSwxMS42NSwwLDAsMCwxLjU4LTExLjQ5LDM5LjksMzkuOSwwLDAsMS0uNC0yNy43MiwzOS44NywzOS44NywwLDAsMSwyNi40MSwxNy44QTEyLDEyLDAsMCwwLDExOS44Miw2OGgzMi4zNWExMiwxMiwwLDAsMCwxMC4xMS01LjUzLDM5Ljg0LDM5Ljg0LDAsMCwxLDI2LjQxLTE3LjgsMzkuOSwzOS45LDAsMCwxLS40LDI3LjcyLDEyLDEyLDAsMCwwLDEuNjEsMTEuNTNBMzcuODUsMzcuODUsMCwwLDEsMTk2LDEwNFoiLz48L3N2Zz4=";

// The crest the site paints beside a verified account: its flat-top hexagon,
// its blue, its white check. Rebuilt from the same numbers rather than
// approximated, because it is an identity mark and a near-miss reads wrong.
export const CREST =
    "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAxMDAgODYuNiI+PGRlZnM+PGxpbmVhckdyYWRpZW50IGlkPSJjIiB4MT0iMCIgeTE9IjAiIHgyPSIwIiB5Mj0iMSI+PHN0b3Agb2Zmc2V0PSIwIiBzdG9wLWNvbG9yPSIjM2I5ZWZmIi8+PHN0b3Agb2Zmc2V0PSIxIiBzdG9wLWNvbG9yPSIjMWY2ZmQ2Ii8+PC9saW5lYXJHcmFkaWVudD48L2RlZnM+PHBhdGggZD0iTTI1IDEuNSBMNzUgMS41IEw5OSA0My4zIEw3NSA4NS4xIEwyNSA4NS4xIEwxIDQzLjMgWiIgZmlsbD0idXJsKCNjKSIgc3Ryb2tlPSIjMWY2ZmQ2IiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lam9pbj0icm91bmQiLz48cGF0aCBkPSJNMjYgMyBINzQiIHN0cm9rZT0icmdiYSgyNTUsMjU1LDI1NSwuMzUpIiBzdHJva2Utd2lkdGg9IjMiIGZpbGw9Im5vbmUiLz48cGF0aCBkPSJNMzEgNDQgTDQ0IDU4IEw3MCAyOCIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjZmZmIiBzdHJva2Utd2lkdGg9IjkiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPjwvc3ZnPg==";

// What a player worried about their account needs before they create the
// session, and nothing they cannot check themselves. The first, second and
// fifth are the site's own login modal word for word; the third is the one
// line on Wargaming's confirmation screen that reads as a reason to back out.
//
// The fourth is the other direction, and it says plainly what creating the
// session shares: Wargaming's review of the mods asked for exactly this, what
// is sent and when. It is the same text as the hub listing and the settings
// tooltips, so a player who reads it twice reads it the same. Creating the
// session turns the three on; "Continue without sharing" leaves them off, and
// each has its own box in the settings afterwards.
export const ASSURANCES = [
    [SHIELD,
        "You sign in on Wargaming's own page, not here. Your password is " +
        "never typed on unicum.gg and never reaches us."],
    [KEY,
        "What Wargaming hands back is a token that reads your own account " +
        "data: your battle results, the tanks in your garage, your nickname " +
        "and clan. It is stored encrypted and renewed while this client " +
        "stays linked."],
    [PHONE,
        "Wargaming's own confirmation screen lists a phone number. All it " +
        "tells us is whether one is linked to your account, never the " +
        "number itself, whatever their wording suggests."],
    [UPLOAD,
        "Creating the session shares your own play with unicum.gg: each " +
        "battle's result and its replay file, sent after the battle when you " +
        "are back in the garage, and how your vehicles are set up, read in " +
        "the garage. A replay is the game's own recording, so it carries that " +
        "battle's chat, what other players typed in it included. Nothing is " +
        "ever sent while you are in a battle. Create the session without this " +
        "with the line under the button, and turn any of the three off per " +
        "account in the mod's settings."],
    [GITHUB,
        "unicum.gg is open source, and the code that does this is the first " +
        "thing to read before trusting it."],
];

// The site's own words for each ending that is not a link, taken from
// /connect/done so the two cannot drift. `linked` is deliberately not here: a
// success is never read off an address, only off the site answering that the
// account really linked.
export const REFUSALS = {
    "error": [
        "That did not go through",
        "Wargaming did not finish the sign-in, so there is nothing to link " +
            "yet. Nothing was sent and nothing was changed.",
    ],
    "wrong-account": [
        "That is not the account you are playing",
        "Wargaming answered for %s, and this game is signed in as someone " +
            "else. Sign out on wargaming.net, or link from the account the " +
            "game is on.",
    ],
    "taken": [
        "This client is already linked",
        "Another unicum.gg account already holds this client. Unlink it " +
            "there first, then link this one.",
    ],
};
