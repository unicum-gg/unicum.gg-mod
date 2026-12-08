// The screen the garage shows until this client is linked to an account.
//
// Run by the same loader as the account card and the Twitch panel
// (res/gui/gameface/mods/unicum/TankButton/TankButton.js), as the body of a
// function of `api` = { model, media, playSound, report }, and run again
// whenever this file changes: it returns { stop() }.
//
// It is a takeover rather than a card because the mod does nothing for an
// unlinked client: no ratings, no uploads, no panel. A player who skipped
// this would be running an installed mod that is switched off and has not
// said so. So the garage is covered until the one button here is pressed,
// and the page that opens a click later (unicum.gg/connect/done) is the same
// screen in another engine -- same grid, same colours, same words.
//
// `gateConnect` goes back to Python through the model's onItemClick
// (src/unicum/core/link_gate.py), which is what opens Wargaming's own page in
// the client's browser.

const { model, report } = api;
// Replaced by Python with data URIs of web/hangar/panel_icons/*.png.
const PANEL_ICONS = __PANEL_ICONS__;

const state = { alive: true, json: null, shown: false, name: "" };

function div(className, parent) {
    const node = document.createElement("div");
    node.className = className;
    if (parent) {
        parent.appendChild(node);
    }
    return node;
}

const root = div("UnicumGate");
root.style.display = "none";

div("UnicumGate__rule UnicumGate__rule--left", root);
div("UnicumGate__rule UnicumGate__rule--right", root);

const bar = div("UnicumGate__bar", root);
const mark = div("UnicumGate__mark", bar);
mark.style.backgroundImage = `url(${PANEL_ICONS.unicum})`;
div("UnicumGate__wordmark", bar).textContent = "unicum.gg";
div("UnicumGate__where", bar).textContent = "Account link";

const body = div("UnicumGate__body", root);
const column = div("UnicumGate__column", body);

const title = div("UnicumGate__title", column);
const lead = div("UnicumGate__lead", column);
lead.textContent =
    "Wargaming confirms this account is yours. Their page opens next, inside " +
    "the game, and you type nothing on it.";

div("UnicumGate__hr", column);

const host = div("UnicumGate__host", column);
div("UnicumGate__dot", host);
const hostText = document.createElement("span");
host.appendChild(hostText);

// What a player worried about their account needs to know before clicking,
// and nothing they cannot check themselves. The first, second and fourth are
// the site's login modal word for word; the third is the one line on
// Wargaming's own confirmation screen that reads as a reason to back out, and
// here they meet it three seconds later rather than in another browser.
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

const card = div("UnicumGate__card", column);
for (const text of ASSURANCES) {
    const line = div("UnicumGate__line", card);
    div("UnicumGate__bullet", line);
    const span = document.createElement("span");
    span.textContent = text;
    line.appendChild(span);
}

const cta = div("UnicumGate__cta", column);
cta.textContent = "Continue with Wargaming";
div("UnicumGate__note", column).textContent =
    "The mod stays off until this is done.";

document.body.appendChild(root);

function onConnectClick() {
    try {
        model.model.onItemClick({ item: "gateConnect", text: "" });
    } catch (err) {
        report(`gate: the connect click did not reach the mod: ${err}`);
    }
}

cta.addEventListener("click", onConnectClick);
// Nothing behind the gate is reachable while it is up, including the clicks
// that would otherwise fall through to the hangar's own widgets.
function swallow(event) {
    event.stopPropagation();
}
root.addEventListener("mousedown", swallow);
root.addEventListener("click", swallow);

function render(data) {
    const gate = data.gate || {};
    const name = gate.name || "";
    const wanted = Boolean(gate.shown);
    if (wanted !== state.shown) {
        state.shown = wanted;
        root.style.display = wanted ? "" : "none";
    }
    if (!wanted) {
        return;
    }
    if (name !== state.name) {
        state.name = name;
        title.innerHTML = "";
        title.appendChild(document.createTextNode("Link "));
        const who = document.createElement("span");
        who.className = "UnicumGate__who";
        who.textContent = name || "this account";
        title.appendChild(who);
        title.appendChild(document.createTextNode(" to unicum.gg"));
    }
    const portal = gate.portal || "wargaming.net";
    const wanted_host = `You sign in on ${portal}`;
    if (hostText.textContent !== wanted_host) {
        hostText.innerHTML = "";
        hostText.appendChild(document.createTextNode("You sign in on "));
        const bold = document.createElement("b");
        bold.textContent = portal;
        hostText.appendChild(bold);
    }
}

function poll() {
    if (!state.alive) {
        return;
    }
    const current = model.model;
    const json = current && current.twitch;
    if (!json || json === state.json) {
        return;
    }
    state.json = json;
    try {
        render(JSON.parse(json));
    } catch (err) {
        report(`gate: the state did not parse: ${err}`);
    }
}

const timer = setInterval(poll, 250);
poll();


return {
    stop() {
        state.alive = false;
        clearInterval(timer);
        cta.removeEventListener("click", onConnectClick);
        root.removeEventListener("mousedown", swallow);
        root.removeEventListener("click", swallow);
        if (root.parentNode) {
            root.parentNode.removeChild(root);
        }
    },
};
