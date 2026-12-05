# vela-vidaa

VIDAA / D-pad remote navigation layer for the [Vela](https://github.com/darkjezza/vela)
web app — and any web app that needs TV-remote navigation on Hisense VIDAA TVs.

## What it is

`tv-nav.js` — a self-contained, framework-agnostic spatial-navigation engine.
Drop a `<script>` tag into any page and the D-pad works:

- **Arrows** move a visible focus ring between clickable elements
  (`a`, `button`, `role="button"`, `role="link"`, `role="tab"`, `input`,
  `select`, `textarea`, `[tabindex]`, `[data-tv-focusable]`)
- **OK / Enter** clicks the focused element
- **Back** maps to `history.back()` — VIDAA sends keyCode 461; 8 and 10009
  are handled too
- Focus survives re-renders (MutationObserver re-seats it), scroll
  containers follow, and text inputs keep caret editing for Left/Right
- Auto-enables on VIDAA/Hisense/SmartTV user agents, `?tv=1` in the URL, or
  `localStorage.vela_tv_nav = "1"`. Inert for desktop users — a plain arrow
  press with no focus ring does nothing, so it is safe to ship always-on.

## Files

| File | Purpose |
| --- | --- |
| `tv-nav.js` | the navigation engine — the only file a host page needs |
| `index.html` | test bench: an 8-tile grid to verify navigation on the TV |

## Integrating into Vela

The same file is committed in the Vela fork at
`apps/vela/public/tv-nav.js` with a `<script src="/vela/tv-nav.js">` tag in
`apps/vela/public/index.html` — it ships with the static export, no bundler
work. After the next web deploy, the VIDAA tile URL forces it on:
`https://vela.spiritnetworks.org/vela?tv=1`.

## Integrating into any other app

```html
<script src="tv-nav.js"></script>
```

That is the whole integration. Make sure clickable things are semantic
(`role="button"`, `tabindex="0"`, or real elements) — divs with only
onClick handlers are invisible to it.

## Testing on the TV

Serve this folder on the LAN (`npx serve .` / `python -m http.server`) and
open `index.html` on the TV — arrows should move a white ring, OK clicks a
tile (see the log line), Back returns to the launcher.
