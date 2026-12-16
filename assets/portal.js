/* Portal runtime (inlined by portal.py). No network, no libraries.
   Search, topic filter, sort, "new" / "not updated" badges on the viewer's clock,
   pins and "recently opened" in localStorage, dark / light switch shared with the
   dashboards (the same 'dash-theme' key). */
(function () {
  'use strict';
  var root = document.documentElement;
  var $ = function (sel, el) { return (el || document).querySelector(sel); };
  var $$ = function (sel, el) { return Array.prototype.slice.call((el || document).querySelectorAll(sel)); };
  var DATA = JSON.parse($('#portal-data').textContent);
  var S = DATA.settings;
  var DAY = 864e5;

  // ------------------------------------------------------------- storage
  var store = {
    get: function (key, fallback) {
      try { var v = localStorage.getItem(key); return v === null ? fallback : JSON.parse(v); } catch (e) { return fallback; }
    },
    set: function (key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* private mode */ } }
  };
  var PINS = S.storage + ':pins';
  var RECENT = S.storage + ':recent';

  // --------------------------------------------------------------- theme
  var themeBtn = $('#theme-toggle');
  function applyTheme(theme, persist) {
    root.setAttribute('data-theme', theme);
    if (themeBtn) {
      themeBtn.setAttribute('aria-checked', theme === 'dark' ? 'true' : 'false');
      themeBtn.setAttribute('title', theme === 'dark' ? 'מעבר למצב בהיר' : 'מעבר למצב כהה');
    }
    if (persist) { try { localStorage.setItem('dash-theme', theme); } catch (e) { /* ignore */ } }
  }
  if (themeBtn) {
    themeBtn.addEventListener('click', function () {
      applyTheme(root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark', true);
    });
    applyTheme(root.getAttribute('data-theme') === 'dark' ? 'dark' : 'light', false);
  }

  // ---------------------------------------------------------- time words
  var now = new Date();
  function parse(iso) { var d = iso ? new Date(iso) : null; return d && !isNaN(d) ? d : null; }
  function daysAgo(d) {
    var a = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    var b = new Date(d.getFullYear(), d.getMonth(), d.getDate());
    return Math.round((a - b) / DAY);
  }
  function ago(d) {
    var n = daysAgo(d);
    if (n <= 0) { return 'היום, ' + ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2); }
    if (n === 1) { return 'אתמול'; }
    if (n === 2) { return 'שלשום'; }
    if (n < 7) { return 'לפני ' + n + ' ימים'; }
    if (n < 14) { return 'לפני שבוע'; }
    if (n < 30) { return 'לפני ' + Math.floor(n / 7) + ' שבועות'; }
    if (n < 60) { return 'לפני חודש'; }
    if (n < 365) { return 'לפני ' + Math.floor(n / 30) + ' חודשים'; }
    return n < 730 ? 'לפני שנה' : 'לפני ' + Math.floor(n / 365) + ' שנים';
  }

  var byId = {};
  DATA.dashboards.forEach(function (d) { byId[d.id] = d; });
  var cards = $$('.pt-groups .pt-card');

  cards.forEach(function (card) {
    var d = parse(card.getAttribute('data-updated'));
    if (!d) { return; }
    var text = $('.pt-card__when-text', card);
    if (text) { text.textContent = ago(d); }
    var n = daysAgo(d);
    var badges = $('.pt-card__badges', card);
    if (n <= S.newDays) {
      badges.insertAdjacentHTML('beforeend', '<span class="bi-badge pt-badge-new">חדש</span>');
    } else if (S.staleDays && n > S.staleDays) {
      badges.insertAdjacentHTML('beforeend', '<span class="bi-badge bi-badge--warning">לא עודכן ' + ago(d).replace('לפני ', '') + '</span>');
    }
  });
  var latest = $('[data-latest]');
  if (latest) {
    var ld = parse(latest.getAttribute('data-latest'));
    if (ld) { $('.pt-stat__when', latest).textContent = ago(ld); }
  }

  // -------------------------------------------------------------- search
  function norm(s) {
    return String(s || '').toLowerCase()
      .replace(/[֑-ׇ]/g, '')          // niqqud and cantillation
      .replace(/["'`׳״‘’“”]/g, '')  // רמ"ד = רמד
      .replace(/\s+/g, ' ').trim();
  }
  DATA.dashboards.forEach(function (d) { d._text = norm(d.search); });

  var q = $('#pt-q');
  var countEl = $('#pt-count');
  var sortEl = $('#pt-sort');
  var chips = $$('.pt-chip');
  var groups = $$('.pt-group');
  var empty = $('#pt-empty');
  var state = { q: '', topic: '', sort: 'updated' };

  function matchesText(d) {
    if (!state.q) { return true; }
    var words = norm(state.q).split(' ');
    for (var i = 0; i < words.length; i++) { if (d._text.indexOf(words[i]) === -1) { return false; } }
    return true;
  }
  function matches(d) { return (!state.topic || d.topic === state.topic) && matchesText(d); }

  function sortGroup(group) {
    var grid = $('.pt-grid', group);
    var list = $$('.pt-card', grid);
    list.sort(function (a, b) {
      if (state.sort === 'title') { return a.getAttribute('data-title').localeCompare(b.getAttribute('data-title'), 'he'); }
      return (b.getAttribute('data-updated') || '').localeCompare(a.getAttribute('data-updated') || '');
    });
    list.forEach(function (c) { grid.appendChild(c); });
  }

  function render() {
    var shown = 0;
    var topicCounts = {};
    DATA.dashboards.forEach(function (d) {
      var hit = matches(d);
      var card = document.getElementById(d.id);
      if (card) { card.hidden = !hit; }
      if (hit) { shown++; }
      // The chips count what the search finds, whatever topic is picked.
      if (matchesText(d)) {
        topicCounts[d.topic] = (topicCounts[d.topic] || 0) + 1;
        topicCounts[''] = (topicCounts[''] || 0) + 1;
      }
    });
    groups.forEach(function (g) {
      var visible = $$('.pt-card', g).filter(function (c) { return !c.hidden; }).length;
      g.hidden = visible === 0;
      $('.pt-group__count', g).textContent = visible;
      sortGroup(g);
    });
    chips.forEach(function (chip) {
      var t = chip.getAttribute('data-topic');
      var n = topicCounts[t] || 0;
      $('.pt-chip__count', chip).textContent = n;
      chip.classList.toggle('is-zero', n === 0);
      chip.setAttribute('aria-pressed', t === state.topic ? 'true' : 'false');
    });
    var filtering = !!(state.q || state.topic);
    root.classList.toggle('is-searching', !!state.q);
    countEl.textContent = state.q ? (shown === 1 ? 'דשבורד אחד' : shown + ' דשבורדים') : '';
    empty.hidden = shown !== 0 || !DATA.dashboards.length;
    $('#pt-mine').hidden = filtering || !renderMine();
    saveHash();
  }

  // ---------------------------------------------------------- URL state
  // The search and topic live in the address (#topic=...&q=...), so a filtered view
  // can be sent as a link.
  function saveHash() {
    var parts = [];
    if (state.topic) { parts.push('topic=' + encodeURIComponent(state.topic)); }
    if (state.q) { parts.push('q=' + encodeURIComponent(state.q)); }
    var hash = parts.length ? '#' + parts.join('&') : ' ';
    try { history.replaceState(null, '', hash === ' ' ? location.pathname + location.search : hash); } catch (e) { /* file:// in old browsers */ }
  }
  function loadHash() {
    location.hash.replace(/^#/, '').split('&').forEach(function (pair) {
      var kv = pair.split('=');
      try {
        if (kv[0] === 'topic') { state.topic = decodeURIComponent(kv[1] || ''); }
        if (kv[0] === 'q') { state.q = decodeURIComponent(kv[1] || ''); }
      } catch (e) { /* ignore a broken link */ }
    });
    if (state.topic && !chips.some(function (c) { return c.getAttribute('data-topic') === state.topic; })) { state.topic = ''; }
    q.value = state.q;
  }

  // ------------------------------------------------------ pins and recent
  function pins() { return store.get(PINS, []); }
  function cardFor(key) {
    for (var i = 0; i < DATA.dashboards.length; i++) { if (DATA.dashboards[i].key === key) { return DATA.dashboards[i]; } }
    return null;
  }
  function renderMine() {
    var pinned = pins().map(cardFor).filter(Boolean);
    var grid = $('#pt-pinned');
    grid.innerHTML = '';
    pinned.forEach(function (d) {
      var clone = document.getElementById(d.id).cloneNode(true);
      clone.removeAttribute('id');
      clone.hidden = false;
      clone.style.setProperty('--i', 0);
      grid.appendChild(clone);
    });
    $('#pt-pinned-wrap').hidden = pinned.length === 0;

    var recent = store.get(RECENT, []).filter(function (r) { return cardFor(r.key); }).slice(0, 6);
    var list = $('#pt-recent');
    list.innerHTML = '';
    recent.forEach(function (r) {
      var d = cardFor(r.key);
      var sketch = $('.pt-sketch', document.getElementById(d.id));
      var colour = sketch ? sketch.style.getPropertyValue('--s600') : '';
      var li = document.createElement('li');
      var a = document.createElement('a');
      a.href = d.href;
      a.setAttribute('data-key', d.key);
      a.innerHTML = '<span class="pt-recent__dot"></span><span class="pt-recent__name"></span><span class="pt-recent__when"></span>';
      if (colour) { a.firstChild.style.setProperty('--dot', colour); }
      a.children[1].textContent = d.title;
      var when = parse(r.at);
      a.children[2].textContent = when ? ago(when) : '';
      li.appendChild(a);
      list.appendChild(li);
    });
    $('#pt-recent-wrap').hidden = recent.length === 0;
    syncPins();
    return pinned.length > 0 || recent.length > 0;
  }
  function syncPins() {
    var set = pins();
    $$('.pt-card').forEach(function (card) {
      var d = byId[card.getAttribute('data-id')];
      var btn = $('.pt-pin', card);
      if (d && btn) {
        var on = set.indexOf(d.key) !== -1;
        btn.setAttribute('aria-pressed', on ? 'true' : 'false');
        btn.setAttribute('title', on ? 'ביטול הנעיצה' : 'נעיצה בראש הדף');
      }
    });
  }
  function remember(key) {
    var list = store.get(RECENT, []).filter(function (r) { return r.key !== key; });
    list.unshift({ key: key, at: new Date().toISOString() });
    store.set(RECENT, list.slice(0, 12));
  }

  document.addEventListener('click', function (e) {
    var pin = e.target.closest('.pt-pin');
    if (pin) {
      e.preventDefault();
      var d = byId[pin.closest('.pt-card').getAttribute('data-id')];
      var set = pins();
      var at = set.indexOf(d.key);
      if (at === -1) { set.push(d.key); } else { set.splice(at, 1); }
      store.set(PINS, set);
      render();
      return;
    }
    var link = e.target.closest('.pt-card__link, .pt-recent a');
    if (link) {
      var card = link.closest('.pt-card');
      var key = card ? byId[card.getAttribute('data-id')].key : link.getAttribute('data-key');
      if (key) { remember(key); }
    }
  });

  // ------------------------------------------------------------- controls
  q.addEventListener('input', function () { state.q = q.value.trim(); render(); });
  $('#pt-clear').addEventListener('click', function () { q.value = ''; state.q = ''; render(); q.focus(); });
  $('#pt-reset').addEventListener('click', function () { q.value = ''; state.q = ''; state.topic = ''; render(); });
  chips.forEach(function (chip) {
    chip.addEventListener('click', function () {
      var t = chip.getAttribute('data-topic');
      state.topic = state.topic === t ? '' : t;
      render();
    });
  });
  sortEl.addEventListener('change', function () { state.sort = sortEl.value; store.set(S.storage + ':sort', state.sort); render(); });
  document.addEventListener('keydown', function (e) {
    var typing = /^(INPUT|TEXTAREA|SELECT)$/.test((e.target || {}).tagName || '');
    if (e.key === '/' && !typing) { e.preventDefault(); q.focus(); q.select(); }
    if (e.key === 'Escape' && document.activeElement === q && q.value) { q.value = ''; state.q = ''; render(); }
  });
  // Coming back with the browser's Back button: refresh "recently opened".
  window.addEventListener('pageshow', function (e) { if (e.persisted) { render(); } });

  // ----------------------------------------------------------------- start
  var savedSort = store.get(S.storage + ':sort', 'updated');
  if (savedSort === 'title' || savedSort === 'updated') { state.sort = savedSort; sortEl.value = savedSort; }
  loadHash();
  cards.forEach(function (c, i) { c.style.setProperty('--i', Math.min(i, 16)); });
  render();
})();
