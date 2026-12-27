// How the link panel scales to the screen.
//
// Split out of LinkWindow.js to keep that file under the 400-line limit, but
// it is a concern of its own too: it is the twin of `_scale` in
// entry_window.py, and the two sums must stay identical. If they drift, the
// browser texture the client paints and the box the page asks for disagree,
// and Gameface answers a texture of nothing at all (measured 2026-12-09).

const DESIGNED_FOR = 1440;
const BIGGEST = 1.6;

// The panel's own chrome, above and below the web page, in its own units.
const BAR = 56;
const HATCH = 32;

// Set from the last screen size handed to the view, so a repeat does not ask
// the client to resize to the size it already is.
let sized = "";

// The same sum as `_scale` in entry_window.py, and it has to stay the same.
export function panelScale(screen) {
    const height = screen && screen[1] ? screen[1] : DESIGNED_FOR;
    return Math.min(BIGGEST, Math.max(1, height / DESIGNED_FOR));
}

// 1:1 up to 1440p, and larger only above it, where 1006 plain pixels would
// be a postage stamp. The same sum as `_scale` in entry_window.py.
export function fit(screen, panel) {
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
export function hold(state, panel) {
    if (!state.webBox) {
        return;
    }
    const scale = panelScale(state.screen);
    const tall = Math.round(state.webBox[1] / scale);
    panel.style.height = `${BAR + tall + HATCH}px`;
}
