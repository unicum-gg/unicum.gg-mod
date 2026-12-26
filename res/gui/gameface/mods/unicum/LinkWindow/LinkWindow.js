// The one screen a player sees while their client is being linked, and the
// one container it happens in.
//
// It is a window of ours rather than a page of the site's, and that is forced
// rather than chosen. Measured on 2026-12-09: the client's own browser
// answers 418 to unicum.gg, to unicum.gg on a window it has already opened,
// and to a `data:` page with no domain at all. Nothing of ours can be the
// first thing that window shows. So the first screen is this one, drawn by
// the game's own UI engine.
//
// And the page that comes next is drawn HERE too, rather than in a window of
// the client's. The client can make a browser without making a window for it
// (`useBrowserWindow=False`), hand the page its texture, and route the mouse
// into it from `data-browser-id`; its own browser page does exactly this and
// nothing more. So the screen the player reads before Wargaming and the page
// they read on Wargaming are the same surface, with the same header and the
// same backdrop, instead of two containers with two different frames.
//
// Opened by src/unicum/core/game_link/entry_window.py, which puts the state
// in this view's model (`state`, `browser`) and answers its buttons.

import { ModelObserver } from "../../libs/model.js";

const model = ModelObserver();

let shown = "";
let sized = "";

function div(className, parent) {
    const node = document.createElement("div");
    node.className = className;
    if (parent) {
        parent.appendChild(node);
    }
    return node;
}

const panel = div("panel", document.body);

div("rule rule-left", panel);
div("rule rule-right", panel);

const bar = document.createElement("header");
bar.className = "bar";
panel.appendChild(bar);
const mark = div("mark", bar);
div("wordmark", bar).textContent = "unicum.gg";
div("where", bar).textContent = "Account link";

const main = document.createElement("main");
panel.appendChild(main);
const column = div("column", main);

// Where the client's browser is painted.
const web = div("web", main);
web.setAttribute("data-browser-scroll-speed", "20");

// The client's own browser page focuses the web view when the pointer
// enters it, and it has to: measured 2026-12-09, without this the wheel
// reaches the page but a CLICK does not, so Wargaming's CONFIRM did
// nothing at all and the whole link was dead with no error anywhere.
// The web view ignores clicks unless it holds the focus, and it does not
// keep it by itself. Entering and moving cover the ordinary case; the tick
// below covers the one that bit: a pointer ALREADY inside the box when the
// page appears enters nothing and moves not at all, so the first press --
// Wargaming's CONFIRM, as often as not -- was simply dropped.
web.addEventListener("mouseenter", () => send("focus"));
web.addEventListener("mousemove", () => send("focus"));


const title = document.createElement("h1");
column.appendChild(title);

// General on purpose: the mods ship as separate archives, so the screen says
// the one thing true of all of them rather than selling any single feature.
const lead = document.createElement("p");
lead.textContent =
    "Create a session to unlock your full stats on unicum.gg.";
column.appendChild(lead);

// --- the last screen ------------------------------------------------------
//
// The site has a page for this (`/connect/done`) and that is what every
// browser but this one sees. Inside the window it would arrive wearing its
// own header, underneath ours, saying the same two words. So the ending is
// drawn where the beginning was, from the same page, in the same face, with
// the site's own words and its own verified crest.

// The crest the site paints beside a verified account: its flat-top hexagon,
// its blue, its white check. Rebuilt here from the same numbers rather than
// approximated, because it is an identity mark and a near-miss reads as a
// different badge.
const CREST =
    "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAxMDAgODYuNiI+PGRlZnM+PGxpbmVhckdyYWRpZW50IGlkPSJjIiB4MT0iMCIgeTE9IjAiIHgyPSIwIiB5Mj0iMSI+PHN0b3Agb2Zmc2V0PSIwIiBzdG9wLWNvbG9yPSIjM2I5ZWZmIi8+PHN0b3Agb2Zmc2V0PSIxIiBzdG9wLWNvbG9yPSIjMWY2ZmQ2Ii8+PC9saW5lYXJHcmFkaWVudD48L2RlZnM+PHBhdGggZD0iTTI1IDEuNSBMNzUgMS41IEw5OSA0My4zIEw3NSA4NS4xIEwyNSA4NS4xIEwxIDQzLjMgWiIgZmlsbD0idXJsKCNjKSIgc3Ryb2tlPSIjMWY2ZmQ2IiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lam9pbj0icm91bmQiLz48cGF0aCBkPSJNMjYgMyBINzQiIHN0cm9rZT0icmdiYSgyNTUsMjU1LDI1NSwuMzUpIiBzdHJva2Utd2lkdGg9IjMiIGZpbGw9Im5vbmUiLz48cGF0aCBkPSJNMzEgNDQgTDQ0IDU4IEw3MCAyOCIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjZmZmIiBzdHJva2Utd2lkdGg9IjkiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPjwvc3ZnPg==";

const done = div("done", main);

const stamp = div("stamp", done);
div("crest", stamp).style.backgroundImage = `url("${CREST}")`;
const stampText = document.createElement("span");
stampText.textContent = "Verified account";
stamp.appendChild(stampText);

const doneTitle = document.createElement("h1");
done.appendChild(doneTitle);

const doneLead = document.createElement("p");
done.appendChild(doneLead);

// Opens in the player's OWN browser: discord.gg is not on the list the game's
// browser will load, so the mod hands the address over rather than navigating
// here.
const OUT = [
    ["discord", "Join the Discord", "where this gets built, and where to ask"],
];

const outCard = div("out", done);
for (const [where, label, note] of OUT) {
    const row = div("out-row", outCard);
    const text = div("out-text", row);
    div("out-label", text).textContent = label;
    div("out-note", text).textContent = note;
    div("out-arrow", row).textContent = "→";
    row.addEventListener("click", () => send(where));
}

const backToGarage = div("cta", div("cta-row", done));
backToGarage.addEventListener("click", () => send(doneOk ? "close" : "retry"));

const doneNote = div("note", done);

const cta = div("cta", div("cta-row", column));
cta.textContent = "Create session";
// The way out of this screen is the quiet line below the button (`.leave`),
// not a control at the edge of the bar: a cross would read as "close the
// mod", and this window is the container for the whole trip. It is a line of
// its own rather than a clickable run inside a paragraph, which cannot be
// drawn here -- a text node beside an element takes its own block box in
// Gameface, and the sentence came out stacked (measured 2026-12-09).
const leave = div("leave", column);
// Only "Leave this for now" is the way out; the rest is plain text beside it,
// in one flex row so the two keep a single line (a clickable run inside a
// paragraph could not be drawn here -- see the note above the button).
const leaveLink = document.createElement("span");
leaveLink.className = "leave-link";
leaveLink.textContent = "Leave this for now";
leave.appendChild(leaveLink);
const leaveRest = document.createElement("span");
leaveRest.className = "leave-rest";
// No leading space: Gameface collapses one at the start of a flex item, so the
// gap from the link is a margin on `.leave-rest` instead.
leaveRest.textContent = "and it comes back next time you are in the garage.";
leave.appendChild(leaveRest);

// The way back from Wargaming's pages, where we control nothing and a page
// that fails to load leaves no button at all. It does not end the link: it
// puts the player back on the screen above, where the sentence under the
// button is the way out of the window itself.
const back = div("back", bar);
back.textContent = "Cancel";

div("hatch", panel);

function send(item, text) {
    if (model.model) {
        model.model.onItemClick({ item, text: text || "" });
    }
}

// Gameface swallows its own console, so without this a page that cannot
// draw says nothing at all and reads as a page that drew nothing.
function say(text) {
    send("log", text);
}

cta.addEventListener("click", () => send("continue"));
back.addEventListener("click", () => send("cancel"));
// The same item as the bar's: with no attempt open, `cancel` closes the
// window, which is exactly what this says it does.
leaveLink.addEventListener("click", () => send("cancel"));

const DESIGNED_FOR = 1440;
const BIGGEST = 1.6;

// The same sum as `_scale` in entry_window.py, and it has to stay the same.
function panelScale(screen) {
    const height = screen && screen[1] ? screen[1] : DESIGNED_FOR;
    return Math.min(BIGGEST, Math.max(1, height / DESIGNED_FOR));
}

// 1:1 up to 1440p, and larger only above it, where 1006 plain pixels would
// be a postage stamp. The same sum as `_scale` in entry_window.py.
function fit(screen) {
    if (!screen || screen.length !== 2) {
        return;
    }
    const [width, height] = screen;
    if (!width || !height) {
        return;
    }
    document.body.style.width = `${width}px`;
    document.body.style.height = `${height}px`;
    // Only when it actually scales. A transform, even an identity one,
    // gives the element its own coordinate space, and the engine works out
    // where a click lands in the web view's texture from that: with it the
    // press reached the page but never the browser.
    const scale = panelScale(screen);
    if (scale === 1) {
        panel.style.transform = "";
    } else {
        panel.style.transform = `scale(${scale})`;
    }
    const text = `${width},${height}`;
    if (text !== sized) {
        sized = text;
        if (typeof viewEnv !== "undefined" && viewEnv.resizeViewPx) {
            viewEnv.resizeViewPx(width, height);
        }
    }
}

// The one height the panel keeps on all three screens, in its own units:
// the header, the web page, the hatch. Taken from the page's size because
// that is the screen that cannot be made to fit anything else.
function hold(state) {
    if (!state.webBox) {
        return;
    }
    const scale = panelScale(state.screen);
    const tall = Math.round(state.webBox[1] / scale);
    panel.style.height = `${BAR + tall + HATCH}px`;
}

const BAR = 56;
const HATCH = 32;

function render(state) {
    if (state.logo) {
        mark.style.backgroundImage = `url(${state.logo})`;
    }
    title.textContent = "Create session";

    fit(state.screen);
    hold(state);
}

// The web box comes from Python (`web_box` in entry_window.py) in SCREEN
// pixels, because the client lays the page out at the size it renders it and
// the texture has to be asked for at exactly that size. Measured 2026-12-09:
// asked for with a scale factor instead, Gameface answered a texture of
// nothing at all, silently, through a perfectly valid-looking path.
let drawn = 0;
let tries = 0;
const GIVE_UP = 40;

let ended = "";
let doneOk = true;

// The site's own words for each ending that is not a link, taken from
// /connect/done so the two cannot drift. The page still answers all of them
// for the player's own browser, and for every version already published;
// these are the ones that can reach THIS window.
const REFUSALS = {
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

function showDone(json) {
    if (json === ended) {
        return;
    }
    ended = json;
    if (!json) {
        panel.classList.remove("over");
        panel.classList.remove("refused");
        panel.classList.remove("linked");
        return;
    }
    let name = "";
    let why = "error";
    doneOk = true;
    try {
        const state = JSON.parse(json);
        name = state.name || "";
        why = state.state || "error";
        doneOk = state.ok !== false;
    } catch (error) {
        say("the ending would not parse");
    }
    const refusal = REFUSALS[why] || REFUSALS.error;

    doneTitle.innerHTML = "";
    const line = document.createElement("span");
    if (doneOk) {
        line.appendChild(document.createTextNode("This client is"));
        if (name) {
            const who = document.createElement("span");
            who.className = "who";
            who.textContent = " " + name;
            line.appendChild(who);
        }
    } else {
        line.appendChild(document.createTextNode(refusal[0]));
    }
    doneTitle.appendChild(line);

    // A success says that it worked and stops. Every sentence that could go
    // here is about what the mod will now read, and the screen that ASKS is
    // where that belongs: said again on the screen that confirms, it reopens
    // a question the player has just closed.
    doneLead.textContent = doneOk
        ? ""
        : refusal[1].replace("%s", name || "another player");
    backToGarage.textContent = doneOk ? "Back to the garage" : "Try again";
    doneNote.textContent = doneOk
        ? "The two links above open in your own browser."
        : "";
    // A class, not `hidden`: setting the property does nothing here, and
    // the badge and the two links stayed on a screen saying it had failed.
    if (doneOk) {
        panel.classList.remove("refused");
        panel.classList.add("linked");
    } else {
        panel.classList.remove("linked");
        panel.classList.add("refused");
    }
    panel.classList.add("over");
}

function showBrowser(id, state) {
    if (id !== drawn) {
        drawn = id;
        tries = 0;
        if (!id) {
            panel.classList.remove("reading");
            web.removeAttribute("data-browser-id");
            web.style.backgroundImage = "";
            return;
        }
        const [wide, tall] = state.webBox;
        const scale = panelScale(state.screen);
        // The box is written in the panel's units; the panel's own transform
        // puts it back on the screen at the texture's exact pixel size, so
        // the page is drawn sharp rather than stretched.
        web.style.width = `${Math.round(wide / scale)}px`;
        web.style.height = `${Math.round(tall / scale)}px`;
        web.setAttribute("data-browser-id", `${id}`);
        panel.classList.add("reading");
    }
    if (!id || tries > GIVE_UP) {
        return;
    }
    tries += 1;
    // The texture does not exist the instant the browser does: the client
    // logs `onTextureStateChanged` about seventy milliseconds later, and a
    // path asked for before that paints nothing. So it is asked for again
    // for a few seconds, and then left alone.
    if (typeof viewEnv === "undefined" || !viewEnv.getWebBrowserTexturePath) {
        return;
    }
    const [wide, tall] = state.webBox;
    const path = viewEnv.getWebBrowserTexturePath(id, wide, tall, 1);
    if (path) {
        web.style.backgroundImage = `url(${path})`;
    }
}

let state = null;

function tick() {
    const current = model.model;
    if (!current) {
        return;
    }
    const json = current.state;
    if (json && json !== shown) {
        shown = json;
        try {
            state = JSON.parse(json);
            render(state);
        } catch (error) {
            say("the state would not parse");
        }
    }
    showDone(current.done || "");
    if (state) {
        showBrowser(parseInt(current.browser, 10) || 0, state);
    }
    if (drawn) {
        holding += 1;
        if (holding >= 4) {
            holding = 0;
            send("focus");
        }
    }
}

// Once a second while the page is up, which is cheap and is the only thing
// that makes a press work without a mouse move first.
let holding = 0;

setInterval(tick, 250);
requestAnimationFrame(() => requestAnimationFrame(tick));
