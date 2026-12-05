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
- **Back** maps to `history.back()` — VIDAA sends keyCode 461; 8, 10009
  and `Escape`/`BrowserBack` are handled too. At the root history entry
  the key passes through so the TV can exit to the launcher
- Focus survives re-renders (MutationObserver re-seats it), scroll
  containers follow, and text inputs keep caret editing for Left/Right
- Open modal dialogs (`[aria-modal="true"]`, `role="alertdialog"`) trap
  focus; `aria-hidden`/`inert` subtrees are skipped
- Held keys don't auto-repeat — this CEF build omits `e.repeat`, so
  repeats are detected by "no keyup yet" instead
- Auto-enables on VIDAA/Hisense/SmartTV user agents, `?tv=1` in the URL, or
  `localStorage.vela_tv_nav = "1"`. Fully inert for desktop users —
  arrows, Enter and Back behave natively, so it is safe to ship always-on.

## Files

| File | Purpose |
| --- | --- |
| `tv-nav.js` | the navigation engine — the only file a host page needs |
| `index.html` | test bench: tile grid + text input + modal dialog, to verify navigation on the TV |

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

## Installing on the TV (rooted)

`build-ipk.py` produces `dist/vela-dev.ipk` — a VIDAA package whose
postinst registers the **Vela** tile in `/APPS/websdk/Appinfo.json`,
pointing at `https://vela-dev.spiritnetworks.org/vela?tv=1`. Rebuild with
a different URL via `python build-ipk.py <url>`.

```sh
scp -P 2222 dist/vela-dev.ipk root@<tv>:/tmp/
ssh -p 2222 root@<tv> 'opkg --force-reinstall install /tmp/vela-dev.ipk'
```

(Or push the file through the alvidda `server/tv` exec channel and run the
same opkg line. If opkg ever rejects the unsigned package, the vendor
path `/usr/local/scripts/ipk_install.sh /tmp/vela-dev.ipk` is the
alternative.) Restart the TV if the tile doesn't show immediately.

Without root, open `https://vela-dev.spiritnetworks.org/vela/install-vela`
in the TV's browser instead — same registry entry via the HiUtils bridge.

## Testing on the TV

Serve this folder on the LAN (`npx serve .` / `python -m http.server`) and
open `index.html` on the TV — arrows should move a white ring, OK clicks a
tile (see the log line), Back returns to the launcher.

Things to exercise:

- Grid: every arrow moves to the adjacent tile
- Search input: Left/Right move the text caret, Up/Down leave the field
- Settings tile opens a modal — focus jumps inside and cannot escape
  until Save/Cancel closes it
- Held arrow = one move, not a stream (key-repeat suppression)

Bump the `?v=N` on the script tag after changing `tv-nav.js` — the VIDAA
webview caches aggressively.
