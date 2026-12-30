// The card in the garage that asks: a tank played enough to be judged, and no
// verdict from this player yet.
//
// Run by the loader (res/gui/gameface/mods/unicum/TankButton/TankButton.js) as
// the body of a function of `api` = { model, media, playSound, report }; it
// returns { stop() }. It reads the hangar's one state channel, the loader
// model's `twitch` string, for the `review` part Python publishes
// (src/unicum/core/reviews/garage.py), and sends back reviewOpen (the card was
// clicked) and reviewDismiss (its cross), each naming the tank the card drew:
// the carousel can move between a drawing and a click on it, and the card must
// not open the form on, or silence, a tank it never showed.
//
// Apart from the editor it opens (review_editor.js) because they are two
// different things: this one speaks first and has a setting that silences it,
// the editor is only ever opened on purpose. Python decides whether this is
// drawn at all; the card itself only draws.
//
// It stands under the account card, measured off that card rather than off the
// hangar: the account card already does the work of following the mission
// column, and two things measuring the same column would drift apart by a
// pixel and look it.

const { model, report } = api;
const PANEL_ICONS = __PANEL_ICONS__;

const state = { alive: true, json: null, shown: false, tank: null };

// Pixels to the rem the hangar lays out in; 1 when the view does not say.
const toRem = (px) => (typeof viewEnv !== "undefined" && viewEnv.pxToRem ? viewEnv.pxToRem(px) : px);
// The gap the hangar leaves between two of its cards.
const CARD_GAP = 8;

function element(tag, className, parent) {
    const node = document.createElement(tag);
    node.className = className;
    if (parent) {
        parent.appendChild(node);
    }
    return node;
}

function image(className, url, parent) {
    const node = element("div", className, parent);
    node.style.backgroundImage = `url(${url})`;
    node.style.backgroundRepeat = "no-repeat";
    node.style.backgroundSize = "contain";
    node.style.backgroundPosition = "50% 50%";
    return node;
}

const card = element("div", "UnicumReviewCard");
card.style.display = "none";
const row = element("div", "UnicumReviewCard_row", card);
image("UnicumReviewCard_logo", PANEL_ICONS.unicum, row);
const text = element("div", "UnicumReviewCard_text", row);
const title = element("div", "UnicumReviewCard_title", text);
const subtitle = element("div", "UnicumReviewCard_subtitle", text);
const close = image("UnicumReviewCard_button", PANEL_ICONS.close, row);
document.body.appendChild(card);

function send(item) {
    if (model.model) {
        model.model.onItemClick({ item: item, text: state.tank ? String(state.tank) : "" });
    }
}

// Under the account card when there is one on screen, at the stylesheet's own
// place when there is not: the player can hide that card, and a card that
// jumps to the top of the column when its neighbour goes would read as a
// different card.
function place() {
    const above = document.querySelector(".UnicumAccountCard");
    const rect = above && above.style.display !== "none" ? above.getBoundingClientRect() : null;
    if (!rect || rect.height <= 0) {
        card.style.top = "";
        card.style.width = "";
        card.style.right = "";
        return;
    }
    card.style.top = `${Math.round(toRem(rect.bottom)) + CARD_GAP}rem`;
    card.style.width = `${Math.round(toRem(rect.width))}rem`;
    card.style.right = `${Math.round(toRem(window.innerWidth - rect.right))}rem`;
}

function render(data) {
    const review = (data && data.review) || {};
    const tank = review.tank || {};
    state.tank = tank.id || null;
    state.shown = !!review.offered;
    card.style.display = state.shown ? "" : "none";
    if (!state.shown) {
        return;
    }
    title.textContent = `Rate the ${tank.name || "tank"}`;
    subtitle.textContent = tank.battles
        ? `${tank.battles} battles, and no verdict from you yet`
        : "Say what you think of it";
    place();
}

function onCardClick(event) {
    event.stopPropagation();
    send("reviewOpen");
}

function onCloseClick(event) {
    event.stopPropagation();
    card.style.display = "none";
    send("reviewDismiss");
}

function stop(event) {
    event.stopPropagation();
}

close.addEventListener("click", onCloseClick);
row.addEventListener("click", onCardClick);
card.addEventListener("mousedown", stop);

function poll() {
    if (!state.alive) {
        return;
    }
    if (state.shown) {
        place();
    }
    const current = model.model;
    const json = current && current.twitch;
    if (!json || json === state.json) {
        return;
    }
    state.json = json;
    try {
        render(JSON.parse(json));
    } catch (error) {
        report(`review card: render failed: ${error}`);
    }
}

const timer = setInterval(poll, 250);
poll();

return {
    stop() {
        state.alive = false;
        clearInterval(timer);
        close.removeEventListener("click", onCloseClick);
        row.removeEventListener("click", onCardClick);
        card.removeEventListener("mousedown", stop);
        if (card.parentNode) {
            card.parentNode.removeChild(card);
        }
    },
};
