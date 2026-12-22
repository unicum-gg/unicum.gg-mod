// The bare in-game web view: the client's browser, painted in a window of
// ours, taking the mouse and the keyboard, and nothing around it yet.
//
// Opened by src/unicum/core/webview. The model carries the viewport's size
// and the screen's, both in pixels, and the id of the browser to paint once
// Python has made it. The one command back, onItemClick({item, text}), is the
// page's only voice: "focus" when the pointer is over the view, "close" when
// the player clicks away from it, "log" because Gameface swallows its own
// console and a page that cannot draw would otherwise say nothing.
//
// The painting is the account link's, proven first in its LinkWindow: the
// browser id goes on a <div data-browser-id>, which routes input into it, and
// its texture is asked for with viewEnv.getWebBrowserTexturePath and set as
// the background. The texture does not exist the instant the browser does
// (~70ms later), so it is asked for again for a few seconds and then left.

import { ModelObserver } from "../../libs/model.js";

const model = ModelObserver();

function send(item, text) {
    const m = model.model;
    if (m) {
        m.onItemClick({ item, text: text || "" });
    }
}

function say(text) {
    send("log", text);
}

const backdrop = document.createElement("div");
backdrop.className = "backdrop";
document.body.appendChild(backdrop);

const view = document.createElement("div");
view.className = "view";
view.setAttribute("data-browser-scroll-speed", "20");
backdrop.appendChild(view);

// Away from the viewport closes; this is the only way out until the chrome
// grows a button of its own.
backdrop.addEventListener("click", (event) => {
    if (event.target === backdrop) {
        send("close");
    }
});

// The browser ignores clicks unless it holds the focus, and it does not keep
// it by itself. Entering and moving cover the ordinary case; the tick below
// covers a pointer already inside the box when the view appears, which enters
// nothing and moves not at all (measured on the link, 2026-12-09).
view.addEventListener("mouseenter", () => send("focus"));
view.addEventListener("mousemove", () => send("focus"));

let sized = "";
let drawn = 0;
let tries = 0;
let holding = 0;
const GIVE_UP = 40; // ~10s at 250ms: long enough for the texture, then quiet.

function tick() {
    const m = model.model;
    if (!m) {
        return;
    }
    const screenW = m.screenW || 0;
    const screenH = m.screenH || 0;
    const width = m.width || 0;
    const height = m.height || 0;
    if (screenW && screenH) {
        const key = `${screenW}x${screenH}`;
        if (key !== sized) {
            sized = key;
            // One CSS pixel == one screen pixel == one texture pixel. Without
            // this the view has its own coordinate space and the box, the
            // texture and the click all disagree.
            document.body.style.width = `${screenW}px`;
            document.body.style.height = `${screenH}px`;
            if (typeof viewEnv !== "undefined" && viewEnv.resizeViewPx) {
                viewEnv.resizeViewPx(screenW, screenH);
            }
        }
    }
    if (width && height) {
        view.style.width = `${width}px`;
        view.style.height = `${height}px`;
    }
    paint(parseInt(m.browser, 10) || 0, width, height);
    if (drawn) {
        holding += 1;
        if (holding >= 4) {
            holding = 0;
            send("focus");
        }
    }
}

function paint(id, width, height) {
    if (id !== drawn) {
        drawn = id;
        tries = 0;
        if (!id) {
            view.removeAttribute("data-browser-id");
            view.style.backgroundImage = "";
            return;
        }
        view.setAttribute("data-browser-id", `${id}`);
    }
    if (!id || tries > GIVE_UP) {
        return;
    }
    tries += 1;
    if (typeof viewEnv === "undefined" || !viewEnv.getWebBrowserTexturePath || !width || !height) {
        return;
    }
    const path = viewEnv.getWebBrowserTexturePath(id, width, height, 1);
    if (path) {
        view.style.backgroundImage = `url(${path})`;
    }
}

// Once every 250ms while the view is up: cheap, and the only thing that makes
// a press work without a mouse move first.
setInterval(tick, 250);
requestAnimationFrame(() => requestAnimationFrame(tick));
