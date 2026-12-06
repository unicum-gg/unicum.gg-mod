// The form that collects an opinion on a tank, over the garage.
//
// Run by the loader (res/gui/gameface/mods/unicum/TankButton/TankButton.js) as
// the body of a function of `api` = { model, media, playSound, report }; it
// returns { stop() } and is run again whenever this file changes. It reads the
// hangar's one state channel, the loader model's `twitch` string, for the
// `review` part Python publishes (src/unicum/core/reviews/garage.py), and sends
// reviewClose, reviewSave, reviewConnect and reviewSite back through the
// model's onItemClick. It is opened from the tank menu's "Rate this tank" and
// from the card that offers it (review_card.js).
//
// NOT A SENTENCE HERE IS OURS. Every line about an outcome comes from Python
// (`reviews/wording.py`), because the site distinguishes six outcomes for a
// written review and four refusals, and a panel that invented its own wording
// would drift from them the first time one changed. What this file owns is the
// drawing and the draft.
//
// STARS ARE DRAWN, NOT TYPED. A `★` is a glyph the game's own font may not
// carry, and a missing glyph would be a tofu box in the one control the whole
// feature rests on. These are divs, turned 45 degrees by the stylesheet.
//
// THE DRAFT IS LOCAL, and that is the point: Python republishes the state
// twice a second, so anything read out of it on every render would wipe what
// the player is typing. The draft is filled once, from what the site says they
// said before, and after that only the player writes to it.

const { model, report } = api;
const PANEL_ICONS = __PANEL_ICONS__;

// The axes the site asks about; Python sends which ones exist, in its order.
const AXIS_LABELS = {
    firepower: "Firepower",
    armour: "Armour",
    mobility: "Mobility",
    gunHandling: "Gun handling",
    concealment: "Concealment",
    beginnerFriendliness: "Good for a beginner",
    versatility: "Versatility",
};

const state = {
    alive: true,
    json: null,
    // Which opening of the form is on screen. A change means another vehicle
    // or another opening of this one, so the draft goes with it rather than
    // being sent under the new tank's name.
    editing: null,
    draft: null,
    filled: false,
    // Whether the player has touched this opening's draft. What the site holds
    // is filled in once, and the answer can arrive a round trip after they got
    // the form back (Python defers the read over a vote still on the wire), so
    // it must not be written over something they have already started.
    typed: false,
    // The opening whose field has been focused, which is also the probe below:
    // it concludes from where focus landed, so it may only run on a field that
    // is on screen.
    focused: null,
    detail: false,
    saving: false,
    min: 80,
    max: 900,
    axes: Object.keys(AXIS_LABELS),
    rows: {},
    axisRows: {},
};

function send(item, text) {
    if (model.model) {
        model.model.onItemClick({ item: item, text: text || "" });
    }
}

function stop(event) {
    event.stopPropagation();
}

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

// What the server will measure, measured the same way: the site collapses
// whitespace before it counts, so counting raw characters would light the
// button up on eighty-two characters of double spacing and earn a 400.
// Mirrors normalizeReview (packages/shared/src/wot/tank-ratings.ts).
function normalise(text) {
    return String(text || "")
        .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, "")
        .replace(/\r\n?/g, "\n")
        .replace(/[ \t]+/g, " ")
        .replace(/\n{3,}/g, "\n\n")
        .trim();
}

const veil = element("div", "UnicumReviewEditor_veil");
veil.style.display = "none";
const box = element("div", "UnicumReviewEditor");
box.style.display = "none";
const head = element("div", "UnicumReviewEditor_head", box);
const headText = element("div", "UnicumReviewEditor_headText", head);
const headTitle = element("div", "UnicumReviewEditor_title", headText);
const headTank = element("div", "UnicumReviewEditor_tank", headText);
const headClose = image("UnicumReviewEditor_close", PANEL_ICONS.close, head);
const body = element("div", "UnicumReviewEditor_body", box);
const notice = element("div", "UnicumReviewEditor_notice", body);
const connect = element("div", "UnicumReviewEditor_connect", body);
connect.textContent = "Link your unicum.gg account";
const form = element("div", "UnicumReviewEditor_form", body);
const foot = element("div", "UnicumReviewEditor_foot", box);
const message = element("div", "UnicumReviewEditor_message", foot);
const others = element("div", "UnicumReviewEditor_others", foot);
others.textContent = "What others said";
const save = element("div", "UnicumReviewEditor_save", foot);
save.textContent = "Send";
document.body.appendChild(veil);
document.body.appendChild(box);

// One row of five marks for one key of the draft. It paints from the draft and
// reads nothing: `paint()` is the only reader.
function starRow(label, key, parent, onPick) {
    const row = element("div", "UnicumReviewEditor_row", parent);
    const name = element("div", "UnicumReviewEditor_label", row);
    name.textContent = label;
    const stars = element("div", "UnicumReviewEditor_stars", row);
    const marks = [];
    for (let i = 1; i <= 5; i++) {
        const mark = element("div", "UnicumReviewEditor_star", stars);
        element("div", "UnicumReviewEditor_starInner", mark).dataset.testId =
            `unicum-star-${key}-${i}`;
        mark.addEventListener("click", (event) => {
            event.stopPropagation();
            onPick(i);
        });
        marks.push(mark);
    }
    return {
        paint(value) {
            for (let i = 0; i < marks.length; i++) {
                marks[i].classList.toggle("UnicumReviewEditor_star__on", !!value && i < value);
            }
        },
    };
}

// A text field that works whether or not this engine has a usable <textarea>.
//
// Gameface's documentation does not say, and the game's own chats all use a
// single-line <input>, so the panel finds out instead of assuming: it asks the
// textarea for focus once and, when focus does not land there, swaps in a
// contenteditable div and says so in the log. Both answer the same calls, so
// nothing below cares which is on screen.
function textField(parent) {
    const area = document.createElement("textarea");
    area.className = "UnicumReviewEditor_text";
    area.setAttribute("rows", "6");
    parent.appendChild(area);
    const handlers = [];
    let node = area;
    let fallback = false;

    function swap() {
        fallback = true;
        const div = element("div", "UnicumReviewEditor_text UnicumReviewEditor_text__div");
        div.setAttribute("contenteditable", "true");
        const text = area.value;
        parent.replaceChild(div, node);
        node = div;
        node.textContent = text;
        for (const [type, handler] of handlers) {
            node.addEventListener(type, handler);
        }
        report("review editor: no usable <textarea>, writing in a contenteditable div");
    }

    return {
        get() {
            return fallback ? node.textContent : node.value;
        },
        set(text) {
            if (fallback) {
                node.textContent = text;
            } else {
                node.value = text;
            }
        },
        // Shut while a vote is on the wire: what comes back is a verdict on
        // what was sent, and a line typed under it would be read as part of
        // the review the site has just answered for.
        lock(shut) {
            if (fallback) {
                node.setAttribute("contenteditable", shut ? "false" : "true");
            } else {
                node.readOnly = !!shut;
            }
        },
        // Once, when the form first opens: focus is the one thing that cannot
        // be known without trying it.
        check() {
            try {
                node.focus();
            } catch (error) {
                swap();
                return;
            }
            if (document.activeElement !== node) {
                swap();
            }
        },
        on(type, handler) {
            handlers.push([type, handler]);
            node.addEventListener(type, handler);
        },
    };
}

const rows = element("div", "UnicumReviewEditor_rows", form);
state.rows.overall = starRow("Overall", "overall", rows, (value) => pick("overall", value));
state.rows.fun = starRow("Fun", "fun", rows, (value) => pick("fun", value));
const more = element("div", "UnicumReviewEditor_more", form);
const axes = element("div", "UnicumReviewEditor_axes", form);
axes.style.display = "none";
const written = element("div", "UnicumReviewEditor_written", form);
const writtenHead = element("div", "UnicumReviewEditor_writtenHead", written);
element("div", "UnicumReviewEditor_label", writtenHead).textContent = "Why?";
const counter = element("div", "UnicumReviewEditor_counter", writtenHead);
const field = textField(written);
const anonymous = element("div", "UnicumReviewEditor_anonymous", form);
const anonymousBox = element("div", "UnicumReviewEditor_check", anonymous);
element("div", "UnicumReviewEditor_checkLabel", anonymous).textContent =
    "Publish it without my name";
const record = element("div", "UnicumReviewEditor_record", form);

function draft() {
    if (!state.draft) {
        state.draft = { overall: null, fun: null, axes: {}, review: "", anonymous: false };
    }
    return state.draft;
}

// A second click on the same mark takes it back, which is the only way to
// unsay an axis: there is no "no answer" mark to click.
function pick(key, value) {
    if (state.saving) {
        return;
    }
    state.typed = true;
    const current = draft();
    current[key] = current[key] === value ? null : value;
    paint();
}

function pickAxis(axis, value) {
    if (state.saving) {
        return;
    }
    state.typed = true;
    const current = draft();
    current.axes[axis] = current.axes[axis] === value ? null : value;
    paint();
}

function axisRow(axis) {
    if (!state.axisRows[axis]) {
        state.axisRows[axis] = starRow(AXIS_LABELS[axis] || axis, axis, axes,
                                       (value) => pickAxis(axis, value));
    }
    return state.axisRows[axis];
}

function fill(rating) {
    const current = { overall: null, fun: null, axes: {}, review: "", anonymous: false };
    if (rating) {
        current.overall = rating.overall || null;
        current.fun = rating.fun || null;
        for (const answer of rating.axes || []) {
            current.axes[answer.axis] = answer.value;
        }
        current.review = rating.review || "";
        current.anonymous = !!rating.anonymous;
    }
    state.draft = current;
    field.set(current.review);
}

// Everything that depends on the draft, drawn without touching the text the
// player is typing.
function paint() {
    const current = draft();
    state.rows.overall.paint(current.overall);
    state.rows.fun.paint(current.fun);
    for (const axis of Object.keys(state.axisRows)) {
        state.axisRows[axis].paint(current.axes[axis]);
    }
    anonymousBox.classList.toggle("UnicumReviewEditor_check__on", !!current.anonymous);
    const length = normalise(current.review).length;
    const short = length > 0 && length < state.min;
    // The site refuses both ends of the rule, so the button has to as well. It
    // only refused the short end at first, and a review one character over the
    // maximum left Send enabled and came back refused by the server, after the
    // player had written the whole thing.
    const over = length > state.max;
    counter.textContent = length === 0
        ? `${state.min} to ${state.max} characters, or nothing at all`
        : short ? `${state.min - length} more to go`
        : over ? `${length - state.max} too many`
        : `${length} / ${state.max}`;
    counter.classList.toggle("UnicumReviewEditor_counter__short", short || over);
    const ready = current.overall && current.fun && !short && !over && !state.saving;
    save.classList.toggle("UnicumReviewEditor_save__off", !ready);
    // Nothing is editable while the request is out. Left open, the stars and
    // the text could be changed under a vote already sent, and the site's
    // answer -- "your review is with a moderator" -- would be shown beside a
    // sentence that never left the client.
    form.classList.toggle("UnicumReviewEditor_form__saving", !!state.saving);
    field.lock(state.saving);
    more.textContent = state.detail ? "Less detail" : "More detail";
}

function onSave(event) {
    event.stopPropagation();
    const current = draft();
    const text = normalise(current.review);
    if (!current.overall || !current.fun || state.saving) {
        return;
    }
    if (text.length > 0 && (text.length < state.min || text.length > state.max)) {
        return;
    }
    const vote = { overall: current.overall, fun: current.fun, anonymous: !!current.anonymous };
    for (const axis of state.axes) {
        if (current.axes[axis] !== undefined) {
            vote[axis] = current.axes[axis];
        }
    }
    // An emptied box withdraws what was written before, which is what the site
    // reads null as. The field is never simply left out: leaving it out means
    // "keep the text as it is", and the player has just cleared it.
    vote.review = text.length ? text : null;
    state.saving = true;
    paint();
    // The opening travels with the vote, and Python drops one drawn for an
    // opening that is no longer open: a click can be a frame ahead of the next
    // drawing, and the results card can open this form on the tank just played
    // in between. It is not one of the site's own fields, so `reviews/vote.py`
    // reads it and leaves it behind.
    send("reviewSave", JSON.stringify(Object.assign({ opening: state.editing }, vote)));
}

function render(data) {
    const review = (data && data.review) || {};
    // The tank the form is open ON, which is what it will send to. Not
    // review.tank, which is the one selected in the garage right now: a player
    // who opens this and then clicks another tank in the carousel behind it
    // would have seen that one's name over the stars they are giving this one.
    const tank = review.editing || {};
    const open = !!review.open;
    veil.style.display = open ? "" : "none";
    box.style.display = open ? "" : "none";
    if (!open) {
        state.editing = null;
        state.filled = false;
        return;
    }
    const answer = review.answer || null;
    const length = (answer && answer.reviewLength) || {};
    state.min = length.min || state.min;
    state.max = length.max || state.max;
    state.axes = review.axes || state.axes;
    state.saving = review.state === "saving";
    headTitle.textContent = "What do you think?";
    headTank.textContent = tank.name || "";
    // The opening and not the tank: closing the form and opening it again on
    // the same tank is a new form, and between two polls neither the closed
    // state nor a change of id is ever seen, so the previous draft would be
    // sent as this opening's.
    if (tank.opening !== state.editing) {
        state.editing = tank.opening;
        state.detail = false;
        state.filled = false;
        state.typed = false;
        fill(null);
    }
    // Filled once, when the site's answer arrives: it carries what this
    // account said about this tank before, including a review still with a
    // moderator, and the form is an edit of that rather than a blank page.
    if (!state.filled && answer) {
        state.filled = true;
        if (answer.rating && !state.typed) {
            fill(answer.rating);
        }
    }
    const eligible = !!(answer && answer.eligible);
    const linked = !!review.linked;
    connect.style.display = linked ? "none" : "";
    form.style.display = linked && eligible ? "" : "none";
    save.style.display = linked && eligible ? "" : "none";
    const waiting = review.state === "loading";
    // Whenever there is something to say and no form to say it under: an
    // account the site no longer knows the link of gets the Connect button,
    // and the sentence above it is the only place the reason is given.
    notice.style.display = !eligible && (waiting || !!review.message) ? "" : "none";
    notice.textContent = waiting ? "Asking unicum.gg about this tank..." : review.message || "";
    message.textContent = review.state === "saving" ? "Sending..."
        : (eligible && review.message) || review.status || "";
    message.classList.toggle("UnicumReviewEditor_message__bad", review.state === "failed");
    for (const axis of state.axes) {
        axisRow(axis);
    }
    axes.style.display = state.detail ? "" : "none";
    // The site can close written reviews while the stars stay open, and then
    // there is no box to fill: hiding it is the honest answer, since text sent
    // while they are closed is not kept.
    written.style.display = answer && answer.reviewsOpen === false ? "none" : "";
    const own = (answer && answer.record) || null;
    record.textContent = own
        ? `Signed with your record: ${own.battles} battles` +
          (own.winrate != null ? `, ${Math.round(own.winrate * 10) / 10}% wins` : "") +
          (own.avgDamage != null ? `, ${Math.round(own.avgDamage)} damage` : "")
        : "";
    paint();
    // Last, and only on a form that is on screen: `field.check()` concludes
    // from where focus landed, and a field inside a hidden form never takes
    // it -- asked while the site was still being read, or for an account that
    // may not rate this tank, it swapped in the fallback div on clients whose
    // textarea was fine.
    if (linked && eligible && state.focused !== state.editing) {
        state.focused = state.editing;
        field.check();
    }
}

function onKeyDown(event) {
    // Typing must not reach the hangar, which has a hotkey on most letters.
    // The Twitch panel's rule and for its reason: a focused field is what
    // makes the hangar's own shortcuts stand aside, everything else is stopped
    // here, and Escape is ours.
    event.stopPropagation();
    if (event.key === "Escape" || event.keyCode === 27) {
        event.preventDefault();
        if (typeof viewEnv !== "undefined" && viewEnv.setEventHandled) {
            viewEnv.setEventHandled();
        }
        send("reviewClose");
    }
}

function onInput() {
    if (state.saving) {
        return;
    }
    state.typed = true;
    draft().review = field.get();
    paint();
}

field.on("input", onInput);
field.on("keydown", onKeyDown);
field.on("keyup", stop);
headClose.addEventListener("click", (event) => {
    event.stopPropagation();
    send("reviewClose");
});
veil.addEventListener("click", (event) => {
    event.stopPropagation();
    send("reviewClose");
});
more.addEventListener("click", (event) => {
    event.stopPropagation();
    state.detail = !state.detail;
    axes.style.display = state.detail ? "" : "none";
    paint();
});
anonymous.addEventListener("click", (event) => {
    event.stopPropagation();
    if (state.saving) {
        return;
    }
    state.typed = true;
    const current = draft();
    current.anonymous = !current.anonymous;
    paint();
});
connect.addEventListener("click", (event) => {
    event.stopPropagation();
    send("reviewConnect");
});
others.addEventListener("click", (event) => {
    event.stopPropagation();
    send("reviewSite");
});
save.addEventListener("click", onSave);
box.addEventListener("mousedown", stop);
veil.addEventListener("mousedown", stop);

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
    } catch (error) {
        report(`review editor: render failed: ${error}`);
    }
}

const timer = setInterval(poll, 250);
poll();

return {
    stop() {
        state.alive = false;
        clearInterval(timer);
        for (const node of [veil, box]) {
            if (node.parentNode) {
                node.parentNode.removeChild(node);
            }
        }
    },
};
