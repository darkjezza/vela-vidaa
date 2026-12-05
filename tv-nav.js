/* Vela TV navigation layer — VIDAA / D-pad remote support.
 *
 * Drop-in, framework-agnostic: the Expo web build renders pressables as
 * role="button" divs, so arrow keys drive a spatial-focus engine over the
 * real DOM. No bundler changes; this file is served as a static asset.
 *
 * Behaviour:
 *   - Arrow keys      move a visible focus ring between clickable elements
 *   - OK / Enter      clicks the focused element (types into real inputs)
 *   - Back            history.back() — VIDAA sends 461, some builds 8/10009;
 *                     at the root page the event passes through so the TV can
 *                     exit to the launcher. Escape works too (desktop testing).
 *   - Focus auto-follows DOM changes (MutationObserver)
 *   - Scroll containers follow the focused element
 *   - Open modal dialogs ([aria-modal="true"], role="alertdialog") trap focus
 *
 * Enable: VIDAA/SmartTV user agents get it automatically; anything else can
 * force it with ?tv=1 or flip localStorage.vela_tv_nav = "1". On desktop a
 * single arrow press while enabled=false does nothing, so it is inert for
 * normal web users.
 */
(function () {
  "use strict";
  if (window.__velaTvNav) return;
  window.__velaTvNav = true;

  // tabindex="-1" is excluded: it marks programmatic-only focus targets — landmark
  // containers like RN-web's <main tabindex="-1"> — which would otherwise swallow
  // every control inside them via the nested-ancestor skip, and win firstFocusable
  // by sheer area with an invisible full-screen ring.
  var FOCUSABLE = [
    'a[href]', 'button', '[role="button"]', '[role="link"]', '[role="tab"]',
    '[role="menuitem"]', '[role="option"]', '[role="switch"]', '[role="checkbox"]',
    '[role="radio"]', '[role="slider"]', 'input', 'select', 'textarea',
    '[tabindex]:not([tabindex="-1"])', '[data-tv-focusable]'
  ].join(',');
  var CLS = 'vela-tv-focus';
  var BACK_CODES = { 8: 1, 461: 1, 10009: 1 };
  var DIR = { 37: 'left', 38: 'up', 39: 'right', 40: 'down' };
  var current = null;
  var enabled = detectTV();

  function detectTV() {
    try {
      if (/(vidaa|hisense|smart[-_ ]?tv|tizen|webos|netcast|bravia|maple)/i.test(navigator.userAgent)) return true;
      if (/[?&]tv=1\b/.test(location.search)) return true;
      return localStorage.getItem('vela_tv_nav') === '1';
    } catch (_) { return false; }
  }

  var css = document.createElement('style');
  css.textContent =
    '.' + CLS + '{outline:3px solid #fff !important;outline-offset:2px !important;' +
    'box-shadow:0 0 18px rgba(255,255,255,0.45) !important;border-radius:6px !important;' +
    'position:relative !important;z-index:2147483646 !important;}' +
    '.' + CLS + ' *{z-index:2147483646 !important;}';
  (document.head || document.documentElement).appendChild(css);

  function rect(el) { return el.getBoundingClientRect(); }

  function focusable(el) {
    if (!el || el.nodeType !== 1) return false;
    if (el.disabled || el.getAttribute('aria-disabled') === 'true') return false;
    var r = rect(el);
    if (r.width < 2 || r.height < 2) return false;
    var cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || cs.pointerEvents === 'none') return false;
    return true;
  }

  // When a modal dialog is open, focus is trapped inside it.
  function modalRoot() {
    var mods = document.querySelectorAll('[aria-modal="true"],[role="alertdialog"]');
    for (var i = mods.length - 1; i >= 0; i--) if (focusable(mods[i])) return mods[i];
    return null;
  }

  function candidates() {
    var modal = modalRoot();
    var all = document.querySelectorAll(FOCUSABLE), out = [];
    for (var i = 0; i < all.length; i++) {
      var el = all[i];
      if (modal && !modal.contains(el)) continue;
      if (el.closest('[aria-hidden="true"],[inert]')) continue;
      // Skip elements buried under a focusable ancestor — the ancestor owns the click.
      var p = el.parentElement, nested = false;
      while (p) { if (p.matches && p.matches(FOCUSABLE) && focusable(p)) { nested = true; break; } p = p.parentElement; }
      if (!nested && focusable(el)) out.push(el);
    }
    return out;
  }

  function isTextInput(el) {
    if (!el) return false;
    var t = (el.tagName || '').toLowerCase();
    return t === 'input' || t === 'textarea' || el.isContentEditable;
  }

  function score(from, to, dir) {
    var a = rect(from), b = rect(to);
    var ax = a.left + a.width / 2, ay = a.top + a.height / 2;
    var bx = b.left + b.width / 2, by = b.top + b.height / 2;
    var dx = bx - ax, dy = by - ay;
    var primary = dir === 'left' ? -dx : dir === 'right' ? dx : dir === 'up' ? -dy : dy;
    if (primary <= 1) return -1;                       // must be strictly in that direction
    var secondary = dir === 'left' || dir === 'right' ? Math.abs(dy) : Math.abs(dx);
    // Overlap on the cross-axis is nearly free; pure distance still counts.
    var overlap = dir === 'left' || dir === 'right'
      ? Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top))
      : Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left));
    // Floor at 0.5: overlap must never reject a candidate that IS in the
    // direction — -1 is reserved for "not in this direction" only.
    return Math.max(primary + secondary * 2 - overlap * 3, 0.5);
  }

  function nearest(dir) {
    if (!current) return null;
    var best = null, bestScore = Infinity;
    var list = candidates();
    for (var i = 0; i < list.length; i++) {
      var el = list[i];
      if (el === current) continue;
      var s = score(current, el, dir);
      if (s >= 0 && s < bestScore) { bestScore = s; best = el; }
    }
    return best;
  }

  function firstFocusable() {
    var list = candidates(), best = null, area = -1;
    for (var i = 0; i < list.length; i++) {
      var r = rect(list[i]);
      if (r.top > innerHeight || r.bottom < 0) continue;
      var a = r.width * r.height;
      if (a > area) { area = a; best = list[i]; }
    }
    return best || list[0] || null;
  }

  function focus(el) {
    if (current === el) return;
    if (current) { current.classList.remove(CLS); try { current.blur(); } catch (_) {} }
    current = el || null;
    if (!current) return;
    current.classList.add(CLS);
    try { current.scrollIntoView({ block: 'nearest', inline: 'nearest' }); } catch (_) {}
    if (isTextInput(current)) { try { current.focus(); } catch (_) {} }
  }

  function clickFocused() {
    if (!current) return;
    if (isTextInput(current)) { current.focus(); return; } // let the IME / caret take OK
    if (typeof current.click === 'function') current.click();
    else current.dispatchEvent(new MouseEvent('click', { bubbles: true }));
  }

  var held = {};
  document.addEventListener('keyup', function (e) { held[e.keyCode || e.which || e.key] = false; }, true);
  window.addEventListener('blur', function () { held = {}; }, true);
  // keyCode covers VIDAA's CEF; e.key is the fallback for newer engines.
  var KEY_DIR = { ArrowLeft: 'left', ArrowUp: 'up', ArrowRight: 'right', ArrowDown: 'down' };
  function dirOf(e) { return DIR[e.keyCode || e.which] || KEY_DIR[e.key] || null; }
  function isBack(e) {
    var code = e.keyCode || e.which;
    return !!(BACK_CODES[code] || e.key === 'Escape' || e.key === 'BrowserBack' || e.key === 'GoBack');
  }

  document.addEventListener('keydown', function (e) {
    // Fully inert until a TV is detected: native arrows, Enter and Back untouched.
    if (!enabled) return;
    var code = e.keyCode || e.which || e.key;
    // One action per physical press: this CEF build does not set e.repeat,
    // so held keys arrive as fresh keydowns. Ignore the key until keyup.
    if (held[code]) { e.preventDefault(); return; }
    held[code] = true;
    if (isBack(e)) {
      // In a text field, Back is the browser/OS's job (IME close).
      if (isTextInput(document.activeElement)) return;
      if (history.length > 1) { e.preventDefault(); history.back(); }
      // At the root page, let the event through so VIDAA can exit to the launcher.
      return;
    }
    var dir = dirOf(e);
    var isOk = code === 13 || e.key === 'Enter';
    if (!dir && !isOk) return;
    if (isOk) { if (current) { e.preventDefault(); clickFocused(); } return; }
    if (!current || !document.contains(current)) { e.preventDefault(); focus(firstFocusable()); return; }
    // Inside text inputs, Left/Right edit the caret; Up/Down leave the field.
    if (isTextInput(current) && (dir === 'left' || dir === 'right')) return;
    e.preventDefault();
    focus(nearest(dir) || current);
  }, true);

  // Refocus if the focused node was re-rendered away (RN-web swaps nodes often),
  // or if a modal opened over it.
  new MutationObserver(function () {
    if (!enabled || !current) return;
    var modal = modalRoot();
    if (!document.contains(current) || !focusable(current)
        || current.closest('[aria-hidden="true"],[inert]')
        || (modal && !modal.contains(current))) {
      focus(firstFocusable());
    }
  }).observe(document.documentElement, {
    childList: true, subtree: true,
    attributes: true,
    attributeFilter: ['class', 'style', 'hidden', 'inert', 'aria-modal', 'aria-hidden', 'tabindex', 'disabled', 'aria-disabled']
  });
})();
