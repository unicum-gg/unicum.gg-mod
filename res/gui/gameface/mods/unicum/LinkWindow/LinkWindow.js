// The one screen a player sees while their client is being linked, and the
// one container it happens in.
//
// It is a window of ours rather than a page of the site's, and that is forced
// rather than chosen. Measured on 2026-12-09: the client's own browser answers
// 418 to unicum.gg, to unicum.gg on a window it has already opened, and to a
// `data:` page with no domain at all. Nothing of ours can be the first thing
// that window shows, so the first screen is this one, drawn by the game's own
// UI engine. The page that comes next is drawn HERE too: the client hands its
// browser's texture to this surface (`data-browser-id`), so the screen before
// Wargaming and the page on Wargaming share one header and one backdrop.
//
// Opened by src/unicum/core/game_link/entry_window.py, which puts the state in
// this view's model (`state`, `browser`) and answers its buttons. The static
// content (icons, the assurances, the crest, the refusal wording) is in
// content.js, and the scaling in scaling.js, so this file stays the one that
// builds the screens and stays under the line limit the checks hold it to.

import { ModelObserver } from "../../libs/model.js";
import { fit, hold, panelScale } from "./scaling.js";
import { ASSURANCES, CREST, REFUSALS } from "./content.js";

const model = ModelObserver();

let shown = "";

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

// The finishing spinner: a real element, not ::before (see LinkWindow.css).
div("spinner", web);

// The client's own browser page focuses the web view when the pointer enters
// it, and it has to: measured 2026-12-09, without this the wheel reaches the
// page but a CLICK does not, so Wargaming's CONFIRM did nothing at all and the
// whole link was dead with no error anywhere. Entering and moving cover the
// ordinary case; the tick below covers a pointer ALREADY inside the box when
// the page appears, which enters nothing and whose first press was dropped.
web.addEventListener("mouseenter", () => send("focus"));
web.addEventListener("mousemove", () => send("focus"));

const title = document.createElement("h1");
column.appendChild(title);

// General on purpose, and a decision rather than a shortcut. The mods ship as
// separate archives with separate pages, and somebody who downloaded the
// reload announcer never asked for anything to do with statistics. So the lead
// says the one thing true of all of them rather than selling a single feature.
const lead = document.createElement("p");
lead.textContent =
    "unicum.gg's mods are used with a unicum.gg account. It is one click on " +
    "Wargaming's own page, and you type nothing on it.";
column.appendChild(lead);

div("hr", column);

const host = div("host", div("host-row", column));
div("dot", host);
const hostText = document.createElement("span");
host.appendChild(hostText);

// What the mod shares, laid out one line at a time, from content.js.
const card = div("card", column);
for (const [icon, text] of ASSURANCES) {
    const line = div("line", card);
    div("icon", line).style.backgroundImage = `url("${icon}")`;
    const span = document.createElement("span");
    span.textContent = text;
    line.appendChild(span);
}

// The primary: links the account AND shares the three uploads. The quiet line
// below it (`.decline`) links without sharing; each upload then has its own
// box in the settings, per account.
const cta = div("cta", div("cta-row", column));
cta.textContent = "Continue with Wargaming";

// Create the session without sharing, in the muted grey of a sentence rather
// than a second button. Only the first words are the click; the rest is plain
// beside them, in one flex row (a clickable run inside a paragraph cannot be
// drawn here -- a text node beside an element takes its own block box in
// Gameface, and the sentence came out stacked, measured 2026-12-09).
const decline = div("decline", column);
const declineLink = document.createElement("span");
declineLink.className = "decline-link";
declineLink.textContent = "Continue without sharing";
decline.appendChild(declineLink);
const declineRest = document.createElement("span");
declineRest.className = "decline-rest";
declineRest.textContent =
    "and you can turn each kind on later in the mod's settings.";
decline.appendChild(declineRest);

// The way out of the window itself, a few words of the sentence that says why
// leaving costs nothing. A cross would read as "close the mod", and this
// window is the container for the whole trip.
div("note", column).textContent =
    "Nothing is linked until you come back here, and everything you have "
    + "installed keeps working without it.";
const leave = div("leave", column);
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

// --- the last screen ------------------------------------------------------
//
// The site has a page for this (`/connect/done`) and that is what every
// browser but this one sees. Inside the window it would arrive wearing its own
// header, under ours, so the ending is drawn where the beginning was, from the
// same page, in the same face, with the site's own verified crest.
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

// Each opens in the player's OWN browser: unicum.gg answers 418 to the game's
// browser and discord.gg is not on its list, so the mod hands the address over
// rather than navigating here. entry_window._out builds each one.
const OUT = [
    ["profile", "Open your unicum.gg page",
        "your battles, ratings and the tanks you play"],
    ["site", "Explore unicum.gg",
        "maps, leaderboards and the latest replays"],
    ["discord", "Join the Discord",
        "where this gets built, and where to ask"],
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

// The way back from Wargaming's pages, where we control nothing. It does not
// end the link: it puts the player back on the screen above.
const back = div("back", bar);
back.textContent = "Cancel";

div("hatch", panel);

function send(item, text) {
    if (model.model) {
        model.model.onItemClick({ item, text: text || "" });
    }
}

// Gameface swallows its own console, so without this a page that cannot draw
// says nothing at all and reads as a page that drew nothing.
function say(text) {
    send("log", text);
}

// Continue shares; the quiet line links without sharing. Both open the same
// sign-in; entry_window records the sharing choice only on the first.
cta.addEventListener("click", () => { panel.classList.add("opening"); setTimeout(() => panel.classList.remove("opening"), 8000); send("continue"); });
declineLink.addEventListener("click", () => { panel.classList.add("opening"); setTimeout(() => panel.classList.remove("opening"), 8000); send("continue_noshare"); });
back.addEventListener("click", () => { panel.classList.remove("opening"); send("cancel"); });
// The same item as the bar's: with no attempt open, `cancel` closes the
// window, which is exactly what this says it does.
leaveLink.addEventListener("click", () => { panel.classList.remove("opening"); send("cancel"); });

function render(state) {
    if (state.logo) {
        mark.style.backgroundImage = `url(${state.logo})`;
    }
    // All of it inside ONE inline child. A text node that is a direct sibling
    // of an element gets a block box of its own in Gameface, which put each of
    // the three pieces on a line of its own.
    title.innerHTML = "";
    const line = document.createElement("span");
    line.appendChild(document.createTextNode("Link "));
    const who = document.createElement("span");
    who.className = "who";
    who.textContent = state.name || "this account";
    line.appendChild(who);
    // A no-break space ( ), because an ordinary one at the START of a text
    // node is dropped here: with a plain space the title read "Easilyto unicum.gg".
    line.appendChild(document.createTextNode(" to unicum.gg"));
    title.appendChild(line);

    hostText.innerHTML = "";
    hostText.appendChild(document.createTextNode("You sign in on "));
    const bold = document.createElement("b");
    bold.textContent = state.portal || "wargaming.net";
    hostText.appendChild(bold);

    fit(state.screen, panel);
    hold(state, panel);
}

// The web box comes from Python (`web_box` in entry_window.py) in SCREEN
// pixels, because the client lays the page out at the size it renders it and
// the texture has to be asked for at exactly that size.
let drawn = 0;
let tries = 0;
const GIVE_UP = 40;

let ended = "";
let doneOk = true;

function showDone(json) {
    if (json === ended) {
        return;
    }
    ended = json;
    if (!json) {
        panel.classList.remove("over");
        panel.classList.remove("refused");
        panel.classList.remove("linked");
        panel.classList.remove("pending");
        return;
    }
    let parsed = null;
    try {
        parsed = JSON.parse(json);
    } catch (error) {
        say("the ending would not parse");
    }
    // The bridge home: the browser has started back and its /connect/done is
    // covered, but the last screen names the account and that name is what the
    // next ask is for. So a dark panel of ours sits over the web box, the same
    // size, until finished/failed replaces it -- the site's raw ending page,
    // under our header for the second the account takes to answer, is the jolt
    // this removes.
    if (parsed && parsed.pending) {
        panel.classList.remove("linked");
        panel.classList.remove("refused");
        panel.classList.add("pending");
        return;
    }
    panel.classList.remove("pending");
    const name = (parsed && parsed.name) || "";
    const why = (parsed && parsed.state) || "error";
    doneOk = !parsed || parsed.ok !== false;
    const refusal = REFUSALS[why] || REFUSALS.error;

    doneTitle.innerHTML = "";
    const line = document.createElement("span");
    if (doneOk) {
        line.appendChild(document.createTextNode("This client is"));
        if (name) {
            const who = document.createElement("span");
            who.className = "who";
            // No-break space ( ): a plain leading space is dropped here, so
            // the success title read "This client isEasily".
            who.textContent = " " + name;
            line.appendChild(who);
        }
    } else {
        line.appendChild(document.createTextNode(refusal[0]));
    }
    doneTitle.appendChild(line);

    // A success says that it worked and stops. Every sentence that could go
    // here is about what the mod will now read, and the screen that ASKED is
    // where that belongs.
    doneLead.textContent = doneOk
        ? ""
        : refusal[1].replace("%s", name || "another player");
    backToGarage.textContent = doneOk ? "Back to the garage" : "Try again";
    doneNote.textContent = doneOk
        ? "The links above open in your own browser."
        : "";
    // A class, not `hidden`: setting the property does nothing here, and the
    // badge and the links stayed on a screen saying it had failed.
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
        panel.classList.remove("opening");  // the click is answered; the page or first screen takes over
        if (!id) {
            panel.classList.remove("reading");
            web.removeAttribute("data-browser-id");
            web.style.backgroundImage = "";
            return;
        }
        const [wide, tall] = state.webBox;
        const scale = panelScale(state.screen);
        // The box is written in the panel's units; the panel's own transform
        // puts it back on the screen at the texture's exact pixel size.
        web.style.width = `${Math.round(wide / scale)}px`;
        web.style.height = `${Math.round(tall / scale)}px`;
        web.setAttribute("data-browser-id", `${id}`);
        panel.classList.add("reading");
    }
    if (!id || tries > GIVE_UP) {
        return;
    }
    tries += 1;
    // The texture does not exist the instant the browser does: the client logs
    // `onTextureStateChanged` about seventy milliseconds later, so it is asked
    // for again for a few seconds, and then left alone.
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
