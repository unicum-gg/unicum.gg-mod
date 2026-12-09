// The screen a player reads before anything opens: whose account is about to
// be linked, where the password is really typed, and what we read.
//
// It is a window of ours rather than a page of the site's, and that is forced
// rather than chosen. Measured on 2026-12-09: the client's own browser
// answers 418 to unicum.gg, to unicum.gg on a window it has already opened,
// and to a `data:` page with no domain at all. Nothing of ours can be the
// first thing that window shows. So the first screen is this one, drawn by
// the game's own UI engine, and the browser opens on Wargaming behind it.
//
// Opened by src/unicum/core/game_link/entry_window.py, which puts the state
// in this view's model (`state`) and answers its one button.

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

const title = document.createElement("h1");
column.appendChild(title);

const lead = document.createElement("p");
lead.textContent =
    "Wargaming's own page opens next, inside the game, and you type nothing " +
    "on it. Nothing is linked until you come back here.";
column.appendChild(lead);

div("hr", column);

const host = div("host", div("host-row", column));
div("dot", host);
const hostText = document.createElement("span");
host.appendChild(hostText);

// What a player worried about their account needs before clicking, and
// nothing they cannot check themselves. The first, second and fourth are the
// site's own login modal word for word; the third is the one line on
// Wargaming's confirmation screen that reads as a reason to back out, and
// here they meet it seconds later rather than in another browser.
const ASSURANCES = [
    "You sign in on Wargaming's own page, not here. Your password is never " +
        "typed on unicum.gg and never reaches us.",
    "What Wargaming hands back is a token that reads your own account data: " +
        "your battle results, the tanks in your garage, your nickname and " +
        "clan. It is stored encrypted and renewed while this client stays " +
        "linked. Each of those can be turned off in the mod's settings.",
    "Wargaming's own confirmation screen lists a phone number. All it tells " +
        "us is whether one is linked to your account, never the number " +
        "itself, whatever their wording suggests.",
    "unicum.gg is open source, and the code that does this is the first " +
        "thing to read before trusting it.",
];

const card = div("card", column);
for (const text of ASSURANCES) {
    const line = div("line", card);
    div("bullet", line);
    const span = document.createElement("span");
    span.textContent = text;
    line.appendChild(span);
}

const cta = div("cta", div("cta-row", column));
cta.textContent = "Continue with Wargaming";
div("note", column).textContent = "The mod stays off until this is done.";

div("hatch", panel);

function send(item) {
    if (model.model) {
        model.model.onItemClick({ item, text: "" });
    }
}

cta.addEventListener("click", () => send("continue"));

function render(state) {
    if (state.logo) {
        mark.style.backgroundImage = `url(${state.logo})`;
    }
    title.innerHTML = "";
    title.appendChild(document.createTextNode("Link "));
    const who = document.createElement("span");
    who.className = "who";
    who.textContent = state.name || "this account";
    title.appendChild(who);
    title.appendChild(document.createTextNode(" to unicum.gg"));

    hostText.innerHTML = "";
    hostText.appendChild(document.createTextNode("You sign in on "));
    const bold = document.createElement("b");
    bold.textContent = state.portal || "wargaming.net";
    hostText.appendChild(bold);

    fit(state.screen);
}

// The client draws its own interface larger as the resolution goes up, so a
// panel measured in plain pixels reads as small print beside it at 1440p.
// 1080 is the size the client's own interface is drawn at, so that is the
// one the panel is sized against; the ceiling keeps a very tall screen from
// turning it into a poster.
const DESIGNED_FOR = 1080;
const BIGGEST = 1.6;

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
    const scale = Math.min(BIGGEST, Math.max(1, height / DESIGNED_FOR));
    panel.style.transform = `scale(${scale})`;
    const text = `${width},${height}`;
    if (text !== sized) {
        sized = text;
        if (typeof viewEnv !== "undefined" && viewEnv.resizeViewPx) {
            viewEnv.resizeViewPx(width, height);
        }
    }
}

function tick() {
    const current = model.model;
    const json = current && current.state;
    if (json && json !== shown) {
        shown = json;
        try {
            render(JSON.parse(json));
        } catch (error) {
            send("log");
        }
    }
}

setInterval(tick, 250);
requestAnimationFrame(() => requestAnimationFrame(tick));
