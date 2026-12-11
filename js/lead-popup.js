/* The Write to Stav popup (2026-12-07, Ron's pick: the short ask, built from the approved mockup).
   site_chrome.popup_tag() adds this script, deferred, to every English page except /contact/, /privacy/, 404.html and
   the redirect stubs; data-endpoint is site_chrome.FORM_ENDPOINT (no endpoint, no tag) and data-key the storage key
   form_js() also writes after a send from the main form.
   Behaviour: opens after 60 s of visible tab time summed across the visit's pages (sessionStorage), paused while the
   tab is hidden, and never while the visitor is filling a form on the page (a field has focus or typed text): it waits
   for focus to leave the form and opens only if the fields are untouched; a send from that form keeps it away for good. Once per visitor: shown or closed, it stays away 7 days (localStorage); after a send, for good.
   Closes on the X, Escape, a backdrop click and a mail link click (so the mail fallback panel is never under it);
   focus stays inside while open and goes back after; the page does not scroll behind it. Nothing loads before it is
   needed: its stylesheet and the photo are requested a few seconds before it opens.
   Sending: the same Formspree endpoint and the same way as the contact form (fetch, FormData, Accept: application/json);
   GA4 generate_lead with form_loc "popup" on a send and popup_shown when it opens, through the page's own gtag().
   Test hook, honoured only on localhost and 127.0.0.1: ?popup_t=5 opens after 5 s, ?popup_reset=1 clears both stores. */
(function () {
  'use strict';
  var me = document.currentScript;
  var ENDPOINT = me && me.getAttribute('data-endpoint');
  var KEY = (me && me.getAttribute('data-key')) || 'theodora_lead_popup';
  var ACC = KEY + '_ms';
  var CSS = '/css/lead-popup.css?v=STAMP';
  var PHOTO = '/images/stav-popup-portrait.webp';
  var AVATAR = '/images/stav-popup-avatar.webp';
  var EMAIL = 'stav@stavtheodor.com';
  var DAY = 864e5, AWAY = 7 * DAY, FOREVER = 3650 * DAY;
  var path = location.pathname;
  if (!ENDPOINT || !window.fetch || !window.FormData) { return; }
  if (/^\/(contact|privacy)(\/|$)/.test(path) || /\/he\/?$/.test(path) || /\/he\//.test(path)) { return; }
  if ((document.documentElement.getAttribute('lang') || 'en').toLowerCase().indexOf('en') !== 0) { return; }

  var LIMIT = 60000, hook = false;
  if (/^(localhost|127\.0\.0\.1)$/.test(location.hostname)) {
    var q = new URLSearchParams(location.search);
    if (q.get('popup_reset') === '1') { try { localStorage.removeItem(KEY); sessionStorage.removeItem(ACC); } catch (e) {} }
    var tq = parseFloat(q.get('popup_t'));
    if (tq > 0) { LIMIT = tq * 1000; hook = true; }
  }
  /* automated browsers (the site's own checks, audits) never get it unless a test asks with the hook, as GA_SNIPPET does */
  if (navigator.webdriver && !hook) { return; }

  function blocked() {
    try { var v = JSON.parse(localStorage.getItem(KEY) || 'null'); return !!(v && v.until > Date.now()); } catch (e) { return false; }
  }
  function mark(state, ms) {
    try { localStorage.setItem(KEY, JSON.stringify({ state: state, at: Date.now(), until: Date.now() + ms })); return true; } catch (e) { return false; }
  }
  /* without working storage it could not keep its once-only promise, so it never arms at all */
  function storageOk() {
    try {
      var t = KEY + '_probe';
      localStorage.setItem(t, '1'); localStorage.removeItem(t);
      sessionStorage.setItem(t, '1'); sessionStorage.removeItem(t);
      return true;
    } catch (e) { return false; }
  }

  var XICON = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M6 6l12 12M18 6L6 18"/></svg>';
  var MAIL = 'mailto:' + EMAIL;
  var THANKS =
    '<div class="form-thanks" hidden>' +
      '<svg class="ty-check" viewBox="0 0 52 52" width="44" height="44" aria-hidden="true" focusable="false"><circle cx="26" cy="26" r="24"/><path d="M15 27l7 7 15-16"/></svg>' +
      '<h2 class="serif ty-head" tabindex="-1">Thank you<span class="ty-named" hidden>, <bdi class="ty-name"></bdi></span>.</h2>' +
      '<p class="ty-next">I will read your message myself and reply from <bdi class="ty-addr">' + EMAIL + '</bdi>.</p>' +
      '<p class="ty-spam">No reply from me? Check your spam folder or <a class="ty-link" href="' + MAIL + '">write to me directly</a>.</p>' +
    '</div>';

  function field(cls, name, label, input, err) {
    return '<label class="' + cls + '"><span class="lp-lab">' + label + '</span>' + input +
      (err ? '<span class="lp-err" id="lp-err-' + name + '" hidden>' + err + '</span>' : '') + '</label>';
  }
  function form() {
    return '<form class="contact-form" novalidate data-loc="popup">' +
      '<input type="hidden" name="_subject" value="' + ('Website popup: Write to Stav, ' + path).replace(/[&<>"]/g, '') + '">' +
      '<input type="text" name="_gotcha" tabindex="-1" autocomplete="off" style="position:absolute;left:-9999px" aria-hidden="true">' +
      '<p class="lp-effort">A few lines are enough to start.</p>' +
      field('half', 'name', 'Your name', '<input type="text" name="name" autocomplete="name" required aria-describedby="lp-err-name">', 'Please add your name.') +
      field('half', 'email', 'Email', '<input type="email" name="email" autocomplete="email" required aria-describedby="lp-err-email">', 'Please add your email.') +
      field('half lp-pair', 'phone', 'Phone <span class="lp-opt">(optional)</span>', '<input type="tel" name="phone" autocomplete="tel" inputmode="tel">', '') +
      field('half lp-pair', 'hometown', 'Where is your space?', '<input type="text" name="hometown" autocomplete="address-level2" required placeholder="Town or city" aria-describedby="lp-err-hometown">', 'Please add the town.') +
      field('', 'message', 'Your message', '<input type="text" name="message" required placeholder="One wall or a whole home" aria-describedby="lp-err-message">', 'Please add a few lines.') +
      '<input type="hidden" name="page" value="">' +
      '<input type="hidden" name="landing_page" value="">' +
      '<input type="hidden" name="referrer" value="">' +
      '<input type="hidden" name="source" value="">' +
      '<button type="submit" class="lp-go">Write to Stav</button>' +
      '<p class="form-error" hidden>Your message did not go through. Please write to <a href="' + MAIL + '" dir="ltr">' + EMAIL + '</a> or call <a href="tel:+12013518367" data-loc="form" dir="ltr">(201) 351-8367</a>.</p>' +
      '<p class="lp-fine">Or <a href="' + MAIL + '">write to me directly</a>.</p>' +
    '</form>';
  }
  function markup(small) {
    return '<div class="lp-backdrop" data-lp-close></div>' +
      '<div class="lp-card" role="dialog" aria-modal="true" aria-labelledby="lp-title" tabindex="-1">' +
        '<button type="button" class="lp-x" aria-label="Close">' + XICON + '</button>' +
        '<figure class="lp-photo"><img ' + (small ? '' : 'src="' + PHOTO + '" ') + 'alt="Stav Theodor" width="900" height="1505" decoding="async"><figcaption>Stav Theodor</figcaption></figure>' +
        '<div class="lp-scroll">' +
          '<img class="lp-avatar" ' + (small ? 'src="' + AVATAR + '" ' : '') + 'alt="" width="64" height="64" decoding="async">' +
          '<h2 class="lp-head" id="lp-title">Let\'s find the right art for your space.</h2>' +
          '<p class="lp-lead">Tell me about your space and I\'ll come back with art chosen for it,&nbsp;personally.</p>' +
          '<div class="contact-box" aria-live="polite">' + form() + THANKS + '</div>' +
        '</div>' +
      '</div>';
  }

  /* each required field: an error under it when empty (or a bad email), focus on the first one; true when all is fine */
  var EMAIL_OK = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
  function check(f) {
    var first = null;
    f.querySelectorAll('input[required]').forEach(function (el) {
      var err = f.querySelector('#lp-err-' + el.name), v = el.value.trim(), msg = '';
      if (!err.hasAttribute('data-empty')) { err.setAttribute('data-empty', err.textContent); }
      if (!v) { msg = err.getAttribute('data-empty'); }
      else if (el.type === 'email' && !EMAIL_OK.test(v)) { msg = 'That email does not look right.'; }
      err.textContent = msg || err.getAttribute('data-empty');
      err.hidden = !msg;
      if (msg) { el.setAttribute('aria-invalid', 'true'); if (!first) { first = el; } } else { el.removeAttribute('aria-invalid'); }
    });
    f.classList.toggle('lp-has-errors', !!first);
    if (first) { first.focus(); }
    return !first;
  }

  function visit() {
    if (window.theodoraVisit) { return window.theodoraVisit; }
    try { return JSON.parse(sessionStorage.getItem('theodoraVisit') || 'null') || {}; } catch (e) { return {}; }
  }

  var root, card, isOpen = false, prevFocus = null, inerted = [], closeTimer = 0, sent = false;
  var cssReady = false, cssLink = null, small = false;

  function focusables() {
    return Array.prototype.filter.call(card.querySelectorAll('a[href], button, input:not([type=hidden]):not([disabled]):not([tabindex="-1"]), textarea, select, [tabindex]:not([tabindex="-1"])'), function (el) {
      return el.offsetParent !== null || el === document.activeElement;
    });
  }

  function build() {
    document.documentElement.setAttribute('data-lp', 'b');
    root = document.createElement('div');
    root.className = 'lp-root';
    root.hidden = true;
    root.innerHTML = markup(small);
    document.body.appendChild(root);
    card = root.querySelector('.lp-card');
    var f = root.querySelector('form');
    var box = f.parentNode, ty = box.querySelector('.form-thanks');
    var err = f.querySelector('.form-error'), btn = f.querySelector('button[type=submit]');
    f.querySelector('[name=page]').value = path;

    /* input inside the popup stays inside it: the page's own wheel, touch and key handlers (the homepage's opening
       skips ahead on a wheel or a key) never see it, so nothing behind moves */
    ['wheel', 'touchstart', 'touchmove', 'pointerdown', 'keydown'].forEach(function (t) {
      root.addEventListener(t, function (e) { e.stopPropagation(); }, { passive: true });
    });
    root.querySelector('.lp-x').addEventListener('click', close);
    root.querySelector('[data-lp-close]').addEventListener('click', close);
    /* a mail link closes the popup first, so the site's mail fallback panel opens on a page you can use */
    card.addEventListener('click', function (e) {
      var a = e.target.closest && e.target.closest('a[href^="mailto:"]');
      if (a) { close(); }
    });

    /* an error clears as soon as its field is filled in */
    f.addEventListener('input', function (e) {
      var el = e.target;
      if (el.getAttribute('aria-invalid') !== 'true') { return; }
      var v = el.value.trim();
      if (v && (el.type !== 'email' || EMAIL_OK.test(v))) {
        el.removeAttribute('aria-invalid');
        var m = f.querySelector('#lp-err-' + el.name);
        if (m) { m.hidden = true; }
        if (!f.querySelector('[aria-invalid="true"]')) { f.classList.remove('lp-has-errors'); }
      }
    });

    f.addEventListener('submit', function (e) {
      e.preventDefault();
      if (f.classList.contains('sending')) { return; }
      if (!check(f)) { return; }
      var v = visit();
      f.querySelector('[name=landing_page]').value = v.landing || '';
      f.querySelector('[name=referrer]').value = v.referrer || '';
      f.querySelector('[name=source]').value = v.source || '';
      f.querySelector('[name=page]').value = path;
      f.classList.add('sending');
      btn.setAttribute('aria-disabled', 'true');
      err.hidden = true;
      var first = (f.querySelector('[name=name]').value || '').trim().split(/\s+/)[0] || '';
      if (first) { first = first.charAt(0).toUpperCase() + first.slice(1); }
      fetch(ENDPOINT, { method: 'POST', body: new FormData(f), headers: { Accept: 'application/json' } })
        .then(function (r) {
          if (!r.ok) { throw new Error(r.status); }
          sent = true;
          mark('sent', FOREVER);
          ty.querySelectorAll('.ty-name').forEach(function (s) { s.textContent = first; });
          ty.querySelectorAll('.ty-named').forEach(function (s) { s.hidden = !first; });
          ty.hidden = false;
          box.classList.add('sent');
          f.setAttribute('aria-hidden', 'true');
          f.querySelectorAll('input, button, a').forEach(function (el) { el.tabIndex = -1; });
          root.classList.add('is-sent');
          var h = ty.querySelector('.ty-head');
          if (h) { try { h.focus({ preventScroll: true }); } catch (x) { h.focus(); } }
          if (window.gtag) { window.gtag('event', 'generate_lead', { form_id: 'contact', form_loc: 'popup', page_path: path }); }
          if (window.thAB) { window.thAB('lead'); }
        })
        .catch(function () {
          f.classList.remove('sending');
          btn.removeAttribute('aria-disabled');
          err.hidden = false;
        });
    });
  }

  function lockScroll(on) {
    var de = document.documentElement, lenis = window.__theodoraLenis;
    if (on) {
      var sw = window.innerWidth - de.clientWidth;
      de.style.overflow = 'hidden';
      if (sw > 0) { de.style.paddingRight = sw + 'px'; }
      if (lenis && lenis.stop) { try { lenis.stop(); } catch (e) {} }
    } else {
      de.style.overflow = '';
      de.style.paddingRight = '';
      if (lenis && lenis.start) { try { lenis.start(); } catch (e) {} }
    }
  }

  /* a few seconds ahead: the stylesheet, and the one photo this width shows */
  function prepare() {
    if (cssLink) { return; }
    small = !!(window.matchMedia && window.matchMedia('(max-width: 720px)').matches);
    cssLink = document.createElement('link');
    cssLink.rel = 'stylesheet';
    cssLink.href = CSS;
    cssLink.onload = function () { cssReady = true; if (pending) { tryOpen(); } };
    document.head.appendChild(cssLink);
    var img = new Image();
    img.decoding = 'async';
    img.src = small ? AVATAR : PHOTO;
  }

  var pending = false;
  function open() {
    if (isOpen || blocked()) { return; }
    prepare();
    if (!cssReady) { pending = true; return; }
    pending = false;
    if (!mark('shown', AWAY)) { return; }
    if (!root) { build(); }
    isOpen = true;
    clearTimeout(closeTimer);
    prevFocus = document.activeElement;
    root.hidden = false;
    lockScroll(true);
    inerted = Array.prototype.filter.call(document.body.children, function (el) { return el !== root && !el.inert && el.tagName !== 'SCRIPT'; });
    inerted.forEach(function (el) { el.inert = true; });
    requestAnimationFrame(function () { requestAnimationFrame(function () {
      root.classList.add('is-open');
      card.focus({ preventScroll: true });
    }); });
    document.addEventListener('keydown', onKey, true);
    if (window.gtag) { window.gtag('event', 'popup_shown', { popup_id: 'write_to_stav', page_path: path }); }
  }

  function close() {
    if (!isOpen) { return; }
    isOpen = false;
    if (!sent) { mark('closed', AWAY); }
    root.classList.remove('is-open');
    document.removeEventListener('keydown', onKey, true);
    inerted.forEach(function (el) { el.inert = false; });
    inerted = [];
    lockScroll(false);
    closeTimer = setTimeout(function () { root.hidden = true; }, 360);
    if (prevFocus && prevFocus.focus && document.contains(prevFocus)) { try { prevFocus.focus({ preventScroll: true }); } catch (e) {} }
  }

  function onKey(e) {
    if (e.key === 'Escape') { e.preventDefault(); close(); return; }
    if (e.key !== 'Tab') { return; }
    var list = focusables();
    if (!list.length) { e.preventDefault(); card.focus(); return; }
    var first = list[0], last = list[list.length - 1], a = document.activeElement;
    if (e.shiftKey && (a === first || a === card || !card.contains(a))) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && (a === last || !card.contains(a))) { e.preventDefault(); first.focus(); }
  }

  /* never over someone filling a form on the page: a field of the page has focus, or holds text the visitor typed.
     The popup's own fields do not count. */
  function busy() {
    var a = document.activeElement;
    if (a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && !(root && root.contains(a))) { return true; }
    return Array.prototype.some.call(document.querySelectorAll('input, textarea'), function (el) {
      if (root && root.contains(el)) { return false; }
      if (el.tagName === 'INPUT' && !/^(text|email|tel|search|url|number|)$/i.test(el.getAttribute('type') || '')) { return false; }
      return el.value.trim() !== '' && el.value !== el.defaultValue;
    });
  }
  /* at the 60 s mark, and again each time focus leaves a field: open only once the page's forms are left untouched;
     a send from the page's own form sets the sent flag (form_js), and then it never opens */
  var waiting = false;
  function tryOpen() {
    if (isOpen || blocked()) { if (waiting) { document.removeEventListener('focusout', onFocusOut, true); waiting = false; } return; }
    if (busy()) {
      if (!waiting) { document.addEventListener('focusout', onFocusOut, true); waiting = true; }
      return;
    }
    if (waiting) { document.removeEventListener('focusout', onFocusOut, true); waiting = false; }
    open();
  }
  function onFocusOut() { setTimeout(tryOpen, 0); }

  /* visible time across the visit, paused while the tab is hidden */
  function start() {
    if (!storageOk() || blocked()) { return; }
    var acc = 0;
    try { acc = parseFloat(sessionStorage.getItem(ACC)) || 0; } catch (e) {}
    var last = Date.now();
    document.addEventListener('visibilitychange', function () { last = Date.now(); });
    var iv = setInterval(function () {
      var now = Date.now();
      if (!document.hidden) { acc += Math.min(now - last, 1000); }
      last = now;
      try { sessionStorage.setItem(ACC, String(acc)); } catch (e) {}
      if (blocked()) { clearInterval(iv); return; }
      if (acc >= LIMIT - 4000) { prepare(); }
      if (acc >= LIMIT) { clearInterval(iv); tryOpen(); }
    }, 250);
  }

  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', start); } else { start(); }
})();
