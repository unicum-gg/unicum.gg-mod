// The card on the battle results screen that asks what the player thinks of
// the tank they just played.
//
// Run by the loader (res/gui/gameface/mods/unicum/TankButton/TankButton.js),
// composed into this screen's script by the archive that owns the results view
// (src/unicum/statistics/battle_results/__init__.py) out of what the core
// registered (src/unicum/core/results_canvas.py), as the body of a function of
// `api` = { model, media, playSound, report }; returns { stop() }.
//
// Its state rides in the model's `extra` property, which the core writes and
// nothing else shares, under `reviewPrompt`:
//
//     { show, tank: { id, name, battles } | null, asked }
//
// Python decides `show` (src/unicum/core/reviews/results.py): the setting, the
// battles the site asks for, a tank already judged, a tank waved away. The
// card only draws, and sends resultsReviewRate or resultsReviewLater back.
//
// A layer of its own over the page, like the replay tab's panel and for the
// same reason: everything on this screen belongs to React, and a node put
// among its children is gone on the next render.

const { model, report } = api;

const BOX = "UnicumReviewPrompt";
const POLL_MS = 250;
// How long the player is left alone with their results first. They opened this
// screen to see what the tank did, and being asked in the same instant reads
// as an interruption; the offer waits until they have had a look.
const WAIT_MS = 2500;

const state = { alive: true, json: null, data: null, waited: 0, open: false };

function log(what) {
    try {
        report(`review prompt: ${what}`);
    } catch (error) {
        /* the loader is gone; nothing to do about it here */
    }
}

function element(tag, className, parent) {
    const node = document.createElement(tag);
    node.className = className;
    if (parent) {
        parent.appendChild(node);
    }
    return node;
}

const card = element("div", BOX);
card.style.display = "none";
const title = element("div", `${BOX}_title`, card);
const note = element("div", `${BOX}_note`, card);
const buttons = element("div", `${BOX}_buttons`, card);
const rate = element("div", `${BOX}_button`, buttons);
rate.textContent = "RATE IT";
const later = element("div", `${BOX}_button ${BOX}_button--quiet`, buttons);
later.textContent = "NOT NOW";

function mount() {
    if (!card.parentNode) {
        document.body.appendChild(card);
    }
}

// The tank the card was drawn for travels with the click. This screen is one
// battle among several that may be open, and the garage behind it has its own
// selection: a button that said only "rate it" would be applied to whatever
// the core thought was current by the time it arrived.
function send(item) {
    const tank = (state.data || {}).tank || {};
    if (model.model && tank.id) {
        model.model.onItemClick({ item: item, text: String(tank.id) });
    }
}

function render() {
    const prompt = state.data || {};
    const tank = prompt.tank || {};
    const show = !!prompt.show && state.waited >= WAIT_MS;
    state.open = show;
    card.style.display = show ? "" : "none";
    if (!show) {
        return;
    }
    title.textContent = `What do you think of the ${tank.name || "tank"}?`;
    if (prompt.asked) {
        // The form is in the hangar and cannot be drawn here, so the card says
        // where it went. Saying nothing would read as a click that did nothing.
        note.textContent = "The form is open in the garage, behind this screen.";
        buttons.style.display = "none";
        return;
    }
    note.textContent = tank.battles
        ? `${tank.battles} battles in it, and unicum.gg has no word from you on it.`
        : "unicum.gg has no word from you on it.";
    buttons.style.display = "";
}

function onRate(event) {
    event.stopPropagation();
    send("resultsReviewRate");
}

function onLater(event) {
    event.stopPropagation();
    card.style.display = "none";
    send("resultsReviewLater");
}

function swallow(event) {
    event.stopPropagation();
}

rate.addEventListener("click", onRate);
later.addEventListener("click", onLater);
card.addEventListener("mousedown", swallow);

function readModel() {
    const current = model.model;
    const json = current && current.extra;
    if (!json || json === state.json) {
        return;
    }
    state.json = json;
    try {
        state.data = JSON.parse(json).reviewPrompt || null;
    } catch (error) {
        log(`bad state: ${error}`);
        state.data = null;
    }
}

function poll() {
    if (!state.alive) {
        return;
    }
    // React rebuilds this screen more than once while it settles and takes our
    // card with it when it does, exactly as it does the replay tab's.
    mount();
    readModel();
    if (state.waited < WAIT_MS) {
        state.waited += POLL_MS;
    }
    render();
}

const timer = setInterval(poll, POLL_MS);
poll();

return {
    stop() {
        state.alive = false;
        clearInterval(timer);
        rate.removeEventListener("click", onRate);
        later.removeEventListener("click", onLater);
        card.removeEventListener("mousedown", swallow);
        if (card.parentNode) {
            card.parentNode.removeChild(card);
        }
    },
};
