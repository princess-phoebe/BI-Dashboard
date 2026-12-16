/* ==========================================================================
   Dashboard core runtime (inlined into the generated HTML by layout.py).
   Vanilla JS, no dependencies, no network access.

   Exposes a single global, `Dash`:
     Dash.data                      JSON injected from Python
     Dash.register(kind, renderFn)  chart modules register their renderer here
     Dash.fmt                       number / percent / compact / date formatting
     Dash.el / Dash.svg             tiny DOM helpers
     Dash.emptyState(el, message)   standard "no data" message
   and wires up: theme toggle, sidebar accordion, smooth scrolling, scroll spy,
   global search and printing.
   ========================================================================== */
(function () {
  'use strict';

  var root = document.documentElement;
  var body = document.body;
  var SVG_NS = 'http://www.w3.org/2000/svg';
  var EMPTY_MESSAGE = 'אין נתונים להצגה בטווח שנבחר';

  function $(sel, ctx) { return (ctx || document).querySelector(sel); }
  function $all(sel, ctx) { return Array.prototype.slice.call((ctx || document).querySelectorAll(sel)); }

  // ------------------------------------------------------------------ data
  var DATA = { components: {}, meta: {} };
  try {
    var dataNode = document.getElementById('dashboard-data');
    if (dataNode) { DATA = JSON.parse(dataNode.textContent); }
  } catch (err) {
    console.error('Dashboard data could not be parsed', err);
  }

  // ------------------------------------------------------------ formatting
  function isNum(v) { return typeof v === 'number' && isFinite(v); }

  function trimZeros(text) {
    return text.indexOf('.') === -1 ? text : text.replace(/\.?0+$/, '');
  }

  function groupThousands(text) {
    var parts = text.split('.');
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    return parts.join('.');
  }

  var fmt = {
    missing: '—',

    /** 12450 -> "12,450"; decimals are trimmed unless `fixed` is true. */
    number: function (v, decimals, fixed) {
      if (!isNum(v)) { return fmt.missing; }
      var d = decimals == null ? 0 : decimals;
      var text = Math.abs(v).toFixed(d);
      if (!fixed) { text = trimZeros(text); }
      var isZero = Number(text) === 0;
      return (v < 0 && !isZero ? '-' : '') + groupThousands(text);
    },

    /** 14.2 -> "14.2%" (input is already in percent units). */
    percent: function (v, decimals) {
      if (!isNum(v)) { return fmt.missing; }
      var d = decimals == null ? 1 : decimals;
      var text = Math.abs(v).toFixed(d);
      var isZero = Number(text) === 0;
      return (v < 0 && !isZero ? '-' : '') + groupThousands(text) + '%';
    },

    /** 1234567 -> "1.2M", 45000 -> "45K"; below 1,000 falls back to number(). */
    compact: function (v) {
      if (!isNum(v)) { return fmt.missing; }
      var abs = Math.abs(v);
      var units = [[1e9, 'B'], [1e6, 'M'], [1e3, 'K']];
      for (var i = 0; i < units.length; i++) {
        if (abs >= units[i][0]) {
          var scaled = abs / units[i][0];
          var text = trimZeros(scaled.toFixed(scaled >= 100 ? 0 : 1));
          // 999,950 would print as "1000K": promote it to the next unit instead.
          if (Number(text) >= 1000 && i > 0) { text = '1'; i -= 1; }
          return (v < 0 ? '-' : '') + text + units[i][1];
        }
      }
      return fmt.number(v, abs < 10 && abs % 1 !== 0 ? 1 : 0);
    },

    /** Signed variant for deltas: "+3.4%" / "-1.2%". */
    signed: function (v, spec) {
      if (!isNum(v)) { return fmt.missing; }
      var text = fmt.format(v, spec);
      return v > 0 && text.charAt(0) !== '-' ? '+' + text : text;
    },

    /** "2026-11-30" -> "30/11/2026" (style "short" -> "30/11"). Non-dates pass through. */
    date: function (v, style) {
      if (v == null || v === '') { return fmt.missing; }
      var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(v));
      if (!m) { return String(v); }
      if (style === 'short') { return m[3] + '/' + m[2]; }
      if (style === 'month') { return m[2] + '/' + m[1]; }
      return m[3] + '/' + m[2] + '/' + m[1];
    },

    /**
     * Format by spec name. Specs: "number" (default), "auto" (abbreviated from 10,000,
     * e.g. 10.4K, as the design asks for tight spaces), "decimal" (1 decimal),
     * "decimal2", "percent", "compact", "date", "date_short", "text".
     */
    format: function (v, spec) {
      switch (spec) {
        case 'auto': return isNum(v) ? (Math.abs(v) >= 10000 ? fmt.compact(v) : fmt.number(v, 1)) : (v == null ? fmt.missing : String(v));
        case 'percent': return fmt.percent(v);
        case 'compact': return fmt.compact(v);
        case 'decimal': return fmt.number(v, 1);
        case 'decimal2': return fmt.number(v, 2);
        case 'date': return fmt.date(v);
        case 'date_short': return fmt.date(v, 'short');
        case 'text': return v == null ? fmt.missing : String(v);
        default: return isNum(v) ? fmt.number(v, 0) : (v == null ? fmt.missing : String(v));
      }
    }
  };

  // ------------------------------------------------------------ DOM helpers
  function setAttrs(node, attrs) {
    if (!attrs) { return; }
    Object.keys(attrs).forEach(function (key) {
      var value = attrs[key];
      if (value == null || value === false) { return; }
      if (key === 'text') { node.textContent = value; }
      else if (key === 'class') { node.setAttribute('class', value); }
      else { node.setAttribute(key, value); }
    });
  }

  function append(node, children) {
    if (children == null) { return; }
    if (!Array.isArray(children)) { children = [children]; }
    children.forEach(function (child) {
      if (child == null) { return; }
      node.appendChild(typeof child === 'string' ? document.createTextNode(child) : child);
    });
  }

  /** Create an HTML element. Text always goes through textContent (never innerHTML). */
  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    setAttrs(node, attrs);
    append(node, children);
    return node;
  }

  /** Create an SVG element. */
  function svg(tag, attrs, children) {
    var node = document.createElementNS(SVG_NS, tag);
    setAttrs(node, attrs);
    append(node, children);
    return node;
  }

  function emptyState(container, message) {
    container.textContent = '';
    container.appendChild(el('div', { 'class': 'bi-slot bi-slot--auto', text: message || EMPTY_MESSAGE }));
  }

  // -------------------------------------------------------- safe storage
  // Inside an iframe the platform may block localStorage; never let that break the page.
  var store = {
    get: function (key) { try { return window.localStorage.getItem(key); } catch (e) { return null; } },
    set: function (key, value) { try { window.localStorage.setItem(key, value); } catch (e) { /* ignore */ } }
  };

  // ---------------------------------------------------------------- theme
  var THEME_KEY = 'dash-theme';
  var themeBtn = $('#theme-toggle');

  function currentTheme() { return root.getAttribute('data-theme') === 'dark' ? 'dark' : 'light'; }

  function applyTheme(theme, persist) {
    root.setAttribute('data-theme', theme);
    if (themeBtn) {
      var label = theme === 'dark' ? 'מעבר למצב בהיר' : 'מעבר למצב כהה';
      themeBtn.setAttribute('aria-checked', theme === 'dark' ? 'true' : 'false');
      // The stand-alone switch explains itself in a tooltip; the row in the actions
      // menu has its own text.
      if (themeBtn.classList.contains('bi-theme-switch')) { themeBtn.setAttribute('title', label); }
    }
    if (persist) { store.set(THEME_KEY, theme); }
    document.dispatchEvent(new CustomEvent('dash:theme', { detail: { theme: theme } }));
  }

  if (themeBtn) {
    themeBtn.addEventListener('click', function () {
      applyTheme(currentTheme() === 'dark' ? 'light' : 'dark', true);
    });
  }
  applyTheme(currentTheme(), false);

  // ------------------------------------------------------------ scrolling
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /** Scroll to an element without touching the URL (safe inside an iframe). */
  function scrollToElement(target, flash) {
    if (!target) { return; }
    target.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
    if (flash) {
      target.classList.remove('flash');
      void target.offsetWidth; // restart the animation
      target.classList.add('flash');
    }
  }

  function scrollToId(id, flash) { scrollToElement(document.getElementById(id), flash); }

  // ------------------------------------------------------ sidebar + pages
  var sidebar = $('#sidebar');

  // A sticky menu must not stick once the layout wraps and the menu sits above the
  // content (narrow screens): there it would cover the page. Side by side, the two
  // columns start at different x positions; stacked, they share one.
  (function () {
    var frame = sidebar && sidebar.parentNode;
    var main = $('.bi-main');
    if (!frame || !main || !sidebar.classList.contains('bi-sidebar--sticky')) { return; }
    function syncStacked() {
      var a = sidebar.getBoundingClientRect();
      var b = main.getBoundingClientRect();
      frame.classList.toggle('is-stacked', Math.abs(a.left - b.left) < 2 && Math.abs(a.right - b.right) < 2);
    }
    syncStacked();
    window.addEventListener('resize', syncStacked);
    // Inside an iframe the first layout can run before the frame has its size.
    window.addEventListener('load', syncStacked);
    if (window.ResizeObserver) { new ResizeObserver(syncStacked).observe(frame); }
  })();
  // "pages": every category is its own page. "scroll": all categories on one long page.
  var pagesMode = body.getAttribute('data-category-mode') === 'pages';
  var categories = $all('.bi-page[id]');
  var navGroups = $all('.bi-nav__group');

  function searching() { return body.classList.contains('is-searching'); }

  // A category's list of sections has two ways to show:
  //   is-hover  - the pointer is over the category: a small panel beside the menu.
  //   is-pinned - the category (or its arrow) was clicked: the list stays under it until
  //               the arrow is clicked again.
  function syncExpanded(group) {
    var button = $('.bi-nav__chev', group);
    if (!button) { return; }
    var open = group.classList.contains('is-pinned') || group.classList.contains('is-hover');
    button.setAttribute('aria-expanded', open ? 'true' : 'false');
  }

  function setPinned(group, pinned) {
    group.classList.toggle('is-pinned', pinned);
    group.classList.remove('is-hover');
    syncExpanded(group);
  }

  /** Mark one category as the current one in the menu (the green bar). */
  function markCurrentGroup(catId) {
    navGroups.forEach(function (group) {
      var item = $('.bi-nav__item', group);
      if (!item) { return; }
      if (group.getAttribute('data-cat') === catId) { item.setAttribute('aria-current', 'page'); }
      else { item.removeAttribute('aria-current'); }
    });
  }

  /** Pages mode: make one category the visible page. */
  function showCategory(catId) {
    var target = document.getElementById(catId);
    if (!target) { return; }
    var opened = !target.classList.contains('is-current');
    categories.forEach(function (category) { category.classList.toggle('is-current', category === target); });
    // Every visit to a category plays the entrance animation of its cards again.
    if (opened) { replayEntrance(target); } else { enterVisible(target); }
    markCurrentGroup(catId);
    queueSpy();
  }

  function scrollToTop() { root.scrollIntoView({ behavior: 'instant', block: 'start' }); }

  /** Navigate to a category or section by id (used by the menu). */
  function goTo(targetId) {
    var target = document.getElementById(targetId);
    if (!target) { return; }
    var category = target.closest('.bi-page');
    if (pagesMode && category) {
      var changed = !category.classList.contains('is-current');
      if (changed) { showCategory(category.id); }
      if (!searching()) {
        if (target === category) { scrollToTop(); return; }
        if (changed) { scrollToTop(); }
      }
    }
    pinnedId = target === category ? null : targetId;
    scrollToElement(target, false);
    queueSpy();
  }

  // ---- hover panel
  var hoverGroup = null;
  var hoverOpenTimer = 0;
  var hoverCloseTimer = 0;
  var HOVER_OPEN_MS = 90;    // short pause, so sweeping across the menu opens nothing
  var HOVER_CLOSE_MS = 140;  // time to move the pointer from the category into the panel

  /** Hide the open panel. A pending open of another category is left alone. */
  function hidePanel() {
    window.clearTimeout(hoverCloseTimer);
    hoverCloseTimer = 0;
    if (hoverGroup) {
      hoverGroup.classList.remove('is-hover');
      syncExpanded(hoverGroup);
      hoverGroup = null;
    }
  }

  /** Close now and cancel whatever was about to open (scroll, click, Escape, leaving the page). */
  function closeHover() {
    window.clearTimeout(hoverOpenTimer);
    hidePanel();
  }

  /** Close shortly, unless the pointer comes back to the open category or its panel. */
  function closeHoverSoon() {
    if (!hoverGroup || hoverCloseTimer) { return; }
    hoverCloseTimer = window.setTimeout(hidePanel, HOVER_CLOSE_MS);
  }

  /** Put the panel beside the menu, level with its category. False when there is no room. */
  function placePanel(group) {
    var list = $('.bi-nav__sub', group);
    var row = $('.bi-nav__item', group);
    if (!list || !row || !sidebar) { return false; }
    var rtl = window.getComputedStyle(sidebar).direction === 'rtl';
    var viewWidth = document.documentElement.clientWidth;
    var viewHeight = window.innerHeight;
    var side = sidebar.getBoundingClientRect();
    var rowBox = row.getBoundingClientRect();
    // Distance from the viewport's inline-start edge to the menu's far (inline-end) edge.
    var start = rtl ? viewWidth - side.left : side.right;
    if (viewWidth - start < 216) { return false; } // the menu spans the screen: click only
    list.style.setProperty('--fly-start', Math.max(0, start - 4) + 'px');
    list.style.setProperty('--fly-top', Math.round(rowBox.top) + 'px');
    group.classList.add('is-hover');
    var overflow = rowBox.top + list.offsetHeight + 8 - viewHeight;
    if (overflow > 0) { list.style.setProperty('--fly-top', Math.max(8, Math.round(rowBox.top - overflow)) + 'px'); }
    return true;
  }

  function openHover(group) {
    if (searching() || group.classList.contains('is-pinned')) { return; }
    if (hoverGroup && hoverGroup !== group) { closeHover(); }
    if (placePanel(group)) { hoverGroup = group; syncExpanded(group); }
  }

  if (sidebar) {
    navGroups.forEach(function (group) {
      if (!$('.bi-nav__sub', group)) { return; }
      group.addEventListener('mouseenter', function () {
        window.clearTimeout(hoverOpenTimer);
        if (hoverGroup === group) {
          // Back on the open category (or in its panel): keep it.
          window.clearTimeout(hoverCloseTimer);
          hoverCloseTimer = 0;
          return;
        }
        // Another category: the open panel keeps counting down to its own close. Only
        // this category's opening is scheduled, and it replaces the open panel if it happens.
        hoverOpenTimer = window.setTimeout(function () { openHover(group); }, HOVER_OPEN_MS);
      });
      group.addEventListener('mouseleave', function () {
        window.clearTimeout(hoverOpenTimer);
        if (hoverGroup === group) { closeHoverSoon(); }
      });
    });
    // Safety net: wherever the pointer is, a panel never outlives it. Covers a leave
    // event the browser did not deliver (fast moves, a panel that moved under the pointer).
    document.addEventListener('mouseover', function (event) {
      if (hoverGroup && !hoverGroup.contains(event.target)) { closeHoverSoon(); }
    });
    // The pointer left the page (for example out of the iframe), or the window lost focus.
    document.documentElement.addEventListener('mouseleave', closeHover);
    window.addEventListener('blur', closeHover);
    // The panel is fixed to the viewport, so it must not stay behind when the page moves.
    window.addEventListener('scroll', closeHover, { passive: true, capture: true });
    window.addEventListener('resize', closeHover);
    document.addEventListener('keydown', function (event) { if (event.key === 'Escape') { closeHover(); } });

    sidebar.addEventListener('click', function (event) {
      // The arrow beside a category: opens its list of sections, the next click closes it.
      var button = event.target.closest('.bi-nav__chev');
      if (button) {
        var group = button.closest('.bi-nav__group');
        window.clearTimeout(hoverOpenTimer);
        if (hoverGroup === group) { hoverGroup = null; window.clearTimeout(hoverCloseTimer); }
        setPinned(group, !group.classList.contains('is-pinned'));
        return;
      }
      // A category name, or a section: go to its page and position.
      var link = event.target.closest('a[data-target]');
      if (link) {
        event.preventDefault();
        window.clearTimeout(hoverOpenTimer);
        if (link.classList.contains('bi-nav__item--parent')) {
          // The category opens together with its list of sections (which then stays
          // open until its arrow is clicked).
          var parentGroup = link.closest('.bi-nav__group');
          if (hoverGroup === parentGroup) { hoverGroup = null; window.clearTimeout(hoverCloseTimer); }
          if (!searching()) { setPinned(parentGroup, true); }
        }
        closeHover();
        goTo(link.getAttribute('data-target'));
      }
    });
  }

  // ---- overview page: a category card opens its category, exactly like its menu entry.
  document.addEventListener('click', function (event) {
    var link = event.target.closest ? event.target.closest('a.bi-catcard__link[data-target]') : null;
    if (!link) { return; }
    event.preventDefault();
    var targetId = link.getAttribute('data-target');
    var entry = sidebar ? $all('.bi-nav__item[data-target]', sidebar).filter(function (item) { return item.getAttribute('data-target') === targetId; })[0] : null;
    if (entry) { entry.click(); } else { goTo(targetId); }
    // Opened from the keyboard: the card is no longer on screen, so focus moves to the
    // heading of the page that opened.
    var page = document.getElementById(targetId);
    var heading = page ? $('.bi-page-head__title', page) : null;
    if (event.detail === 0 && heading) {
      heading.setAttribute('tabindex', '-1');
      heading.focus({ preventScroll: true });
    }
  });

  // Scroll spy: highlight the section currently at the top of the viewport.
  // It only highlights; it never opens or closes menu categories by itself.
  var spySections = $all('.bi-section[id]');
  var navLinksById = {};
  $all('.bi-nav__subitem[data-target]').forEach(function (link) { navLinksById[link.getAttribute('data-target')] = link; });
  var activeLink = null;
  var spyQueued = false;
  // A section picked from the menu stays highlighted (even when the page is too short
  // to bring it to the top) until the viewer scrolls by hand.
  var pinnedId = null;
  ['wheel', 'touchmove', 'keydown'].forEach(function (type) {
    window.addEventListener(type, function () { pinnedId = null; }, { passive: true });
  });

  function shownSections() {
    return spySections.filter(function (section) {
      if (section.offsetParent === null) { return false; }
      if (!pagesMode || searching()) { return true; }
      var category = section.closest('.bi-page');
      return !!category && category.classList.contains('is-current');
    });
  }

  function updateSpy() {
    spyQueued = false;
    var sections = shownSections();
    var link = null;
    if (sections.length) {
      var line = 120;
      var current = sections[0];
      for (var i = 0; i < sections.length; i++) {
        if (sections[i].getBoundingClientRect().top <= line) { current = sections[i]; }
        else { break; }
      }
      var pinned = pinnedId ? document.getElementById(pinnedId) : null;
      if (pinned && sections.indexOf(pinned) !== -1) {
        var top = pinned.getBoundingClientRect().top;
        if (top >= 0 && top < window.innerHeight) { current = pinned; }
      }
      link = navLinksById[current.id] || null;
    }
    if (link === activeLink) { return; }
    if (activeLink) { activeLink.classList.remove('is-active'); }
    activeLink = link;
    if (activeLink) { activeLink.classList.add('is-active'); }
    // One long page: the green bar follows the category being read.
    if (!pagesMode && activeLink) {
      var group = activeLink.closest('.bi-nav__group');
      if (group) { markCurrentGroup(group.getAttribute('data-cat')); }
    }
  }

  function queueSpy() {
    if (spyQueued) { return; }
    spyQueued = true;
    window.requestAnimationFrame(updateSpy);
  }
  window.addEventListener('scroll', queueSpy, { passive: true });
  window.addEventListener('resize', queueSpy);

  // --------------------------------------------------------------- search
  var searchInput = $('#global-search');
  var searchCount = $('#search-count');
  var searchClear = $('#search-clear');
  var searchIndex = null;   // built lazily, after the charts have rendered
  var searchHits = [];
  var searchPos = -1;
  var searchTimer = null;
  var lastHit = null;       // last result the viewer stepped to

  /**
   * Normalise text for matching: lower-case Latin letters and drop Hebrew niqqud /
   * cantillation marks. `map[i]` is the index in the original string of normalised
   * character i, so matches can be highlighted in the original text.
   */
  function normalize(text) {
    var out = '';
    var map = [];
    for (var i = 0; i < text.length; i++) {
      var code = text.charCodeAt(i);
      if (code >= 0x0591 && code <= 0x05C7) { continue; }
      var ch = text.charAt(i);
      var lower = ch.toLowerCase();
      out += lower.length === 1 ? lower : ch;
      map.push(i);
    }
    return { text: out, map: map };
  }

  function searchableTextNodes(element) {
    var nodes = [];
    var walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT, {
      acceptNode: function (node) {
        if (!node.nodeValue || !node.nodeValue.trim()) { return NodeFilter.FILTER_REJECT; }
        var parent = node.parentElement;
        if (!parent || parent.closest('script, style, .bi-card__actions, [data-no-search]')) {
          return NodeFilter.FILTER_REJECT;
        }
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    while (walker.nextNode()) { nodes.push(walker.currentNode); }
    return nodes;
  }

  function buildSearchIndex() {
    searchIndex = $all('[data-searchable]').map(function (element) {
      var parts = searchableTextNodes(element).map(function (node) { return node.nodeValue; });
      var extra = element.getAttribute('data-search');
      if (extra) { parts.push(extra); }
      return { element: element, text: normalize(parts.join(' \n ')).text };
    });
  }

  function clearMarks() {
    $all('mark.search-mark').forEach(function (mark) {
      var parent = mark.parentNode;
      parent.replaceChild(document.createTextNode(mark.textContent), mark);
      parent.normalize();
    });
  }

  function highlight(element, tokens) {
    searchableTextNodes(element).forEach(function (node) {
      if (node.parentNode.namespaceURI === SVG_NS) { return; } // SVG text is matched but not wrapped
      var norm = normalize(node.nodeValue);
      var ranges = [];
      tokens.forEach(function (token) {
        var from = 0;
        var at;
        while ((at = norm.text.indexOf(token, from)) !== -1) {
          ranges.push([norm.map[at], norm.map[at + token.length - 1] + 1]);
          from = at + token.length;
        }
      });
      if (!ranges.length) { return; }
      ranges.sort(function (a, b) { return a[0] - b[0]; });
      var merged = [ranges[0]];
      for (var i = 1; i < ranges.length; i++) {
        var last = merged[merged.length - 1];
        if (ranges[i][0] <= last[1]) { last[1] = Math.max(last[1], ranges[i][1]); }
        else { merged.push(ranges[i]); }
      }
      // Wrap from the end so earlier offsets stay valid.
      for (var j = merged.length - 1; j >= 0; j--) {
        var tail = node.splitText(merged[j][0]);
        tail.splitText(merged[j][1] - merged[j][0]);
        var mark = document.createElement('mark');
        mark.className = 'search-mark';
        tail.parentNode.replaceChild(mark, tail);
        mark.appendChild(tail);
      }
    });
  }

  function setCount(text) { if (searchCount) { searchCount.textContent = text; } }

  function resetSearch() {
    clearMarks();
    body.classList.remove('is-searching', 'search-none');
    $all('.search-hit').forEach(function (n) { n.classList.remove('search-hit'); });
    $all('.search-empty').forEach(function (n) { n.classList.remove('search-empty'); });
    $all('.search-hidden').forEach(function (n) { n.classList.remove('search-hidden'); });
    $all('.bi-nav__count').forEach(function (n) { n.textContent = ''; });
    searchHits = [];
    searchPos = -1;
    setCount('');
  }

  function runSearch() {
    var query = normalize(searchInput.value.trim()).text;
    resetSearch();
    lastHit = null;
    if (!query) { return; }
    if (!searchIndex) { buildSearchIndex(); }
    var tokens = query.split(/\s+/).filter(Boolean);

    body.classList.add('is-searching');
    searchIndex.forEach(function (entry) {
      var matches = tokens.every(function (token) { return entry.text.indexOf(token) !== -1; });
      if (matches) {
        entry.element.classList.add('search-hit');
        highlight(entry.element, tokens);
        searchHits.push(entry.element);
      }
    });

    // Sidebar: keep only categories / sections that contain a hit, with a hit count.
    navGroups.forEach(function (group) {
      var category = document.getElementById(group.getAttribute('data-cat'));
      var headHit = !!(category && $('.bi-page-head.search-hit', category));
      // Hits that sit on the page itself, outside any section (e.g. the executive summary).
      var ownHit = !!category && $all('.search-hit', category).some(function (hit) { return !hit.closest('.bi-section'); });
      var anySection = false;
      $all('.bi-nav__subrow', group).forEach(function (row) {
        var link = $('.bi-nav__subitem', row);
        var section = document.getElementById(link.getAttribute('data-target'));
        var count = section ? $all('.search-hit', section).length : 0;
        if (section) { section.classList.toggle('search-empty', count === 0); }
        row.classList.toggle('search-hidden', count === 0 && !headHit);
        var badge = $('.bi-nav__count', row);
        if (badge) { badge.textContent = count ? String(count) : ''; }
        if (count) { anySection = true; }
      });
      group.classList.toggle('search-hidden', !anySection && !ownHit);
      if (category) { category.classList.toggle('search-empty', !anySection && !ownHit); }
    });

    queueSpy();
    if (!searchHits.length) {
      body.classList.add('search-none');
      setCount('אין תוצאות');
    } else {
      setCount(searchHits.length === 1 ? 'תוצאה אחת' : searchHits.length + ' תוצאות');
    }
  }

  function stepSearch(direction) {
    if (!searchHits.length) { return; }
    searchPos = (searchPos + direction + searchHits.length) % searchHits.length;
    lastHit = searchHits[searchPos];
    scrollToElement(lastHit, true);
    setCount((searchPos + 1) + ' / ' + searchHits.length);
  }

  function clearSearch() {
    if (!searchInput) { return; }
    searchInput.value = '';
    resetSearch();
    queueSpy();
    // Pages mode: stay on the page of the result the viewer was looking at.
    if (pagesMode && lastHit) {
      var category = lastHit.closest('.bi-page') || categories[0];
      if (category) { showCategory(category.id); }
      lastHit.scrollIntoView({ behavior: 'instant', block: 'start' });
    }
    lastHit = null;
  }

  if (searchInput) {
    searchInput.addEventListener('input', function () {
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(runSearch, 90);
    });
    searchInput.addEventListener('keydown', function (event) {
      if (event.key === 'Enter') {
        event.preventDefault();
        window.clearTimeout(searchTimer);
        if (searchPos === -1) { runSearch(); }
        stepSearch(event.shiftKey ? -1 : 1);
      } else if (event.key === 'Escape') {
        clearSearch();
        searchInput.blur();
      }
    });
  }
  if (searchClear) {
    searchClear.addEventListener('click', function () { clearSearch(); searchInput.focus(); });
  }

  document.addEventListener('keydown', function (event) {
    var typing = /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName) || event.target.isContentEditable;
    if (event.key === '/' && !typing && searchInput) {
      event.preventDefault();
      searchInput.focus();
      searchInput.select();
    } else if (event.key === 'Escape') {
      if (body.classList.contains('is-searching')) { clearSearch(); }
    }
  });

  // ------------------------------------------- "how is this calculated"
  // One pop-over for the whole page. Resting the pointer on a card's info button fills it
  // from the hidden note that layout.py wrote into the card and shows it next to the
  // button; moving the pointer away closes it. A click does nothing.
  var infoPop = null;
  var openInfoButton = null;
  var infoOpenTimer = 0;
  var infoCloseTimer = 0;
  var INFO_OPEN_MS = 120;     // short pause, so sweeping across a card opens nothing
  var INFO_CLOSE_MS = 160;    // time to move the pointer from the button into the note

  function cancelInfoClose() {
    window.clearTimeout(infoCloseTimer);
    infoCloseTimer = 0;
  }

  function closeInfo() {
    window.clearTimeout(infoOpenTimer);
    cancelInfoClose();
    if (!openInfoButton) { return; }
    var button = openInfoButton;
    openInfoButton = null;
    button.setAttribute('aria-expanded', 'false');
    button.removeAttribute('aria-describedby');
    if (infoPop) { infoPop.hidden = true; }
  }

  /** Close shortly, unless the pointer comes back to the button or goes into the note. */
  function closeInfoSoon() {
    window.clearTimeout(infoOpenTimer);
    if (!openInfoButton || infoCloseTimer) { return; }
    infoCloseTimer = window.setTimeout(function () { infoCloseTimer = 0; closeInfo(); }, INFO_CLOSE_MS);
  }

  function placeInfo(button) {
    var gap = 6;
    var edge = 8;
    var rect = button.getBoundingClientRect();
    var width = infoPop.offsetWidth;
    var height = infoPop.offsetHeight;
    var viewW = document.documentElement.clientWidth;
    var viewH = window.innerHeight;
    // Opens towards the inside of the card (the buttons sit at the card's left edge).
    var left = Math.min(Math.max(edge, rect.left), viewW - width - edge);
    var top = rect.bottom + gap;
    if (top + height > viewH - edge && rect.top - gap - height >= edge) { top = rect.top - gap - height; }
    infoPop.style.left = Math.max(edge, left) + 'px';
    infoPop.style.top = Math.max(edge, Math.min(top, viewH - height - edge)) + 'px';
  }

  function openInfo(button) {
    window.clearTimeout(infoOpenTimer);
    cancelInfoClose();
    if (button === openInfoButton) { return; }
    var note = document.getElementById(button.getAttribute('data-info'));
    if (!note) { return; }
    closeInfo();
    if (!infoPop) {
      infoPop = el('div', { 'class': 'bi-popover', id: 'bi-info-pop', role: 'tooltip' });
      body.appendChild(infoPop);
    }
    infoPop.textContent = '';
    Array.prototype.forEach.call(note.childNodes, function (child) { infoPop.appendChild(child.cloneNode(true)); });
    infoPop.hidden = false;
    button.setAttribute('aria-expanded', 'true');
    button.setAttribute('aria-describedby', 'bi-info-pop');
    openInfoButton = button;
    placeInfo(button);
  }

  function infoButtonAt(target) { return target && target.closest ? target.closest('.bi-card-info') : null; }

  document.addEventListener('mouseover', function (event) {
    var button = infoButtonAt(event.target);
    if (button) {
      cancelInfoClose();
      if (button === openInfoButton) { return; }
      window.clearTimeout(infoOpenTimer);
      infoOpenTimer = window.setTimeout(function () { openInfo(button); }, INFO_OPEN_MS);
      return;
    }
    // Inside the note: it stays, so its text can be read to the end, selected and copied.
    if (infoPop && infoPop.contains(event.target)) { cancelInfoClose(); return; }
    closeInfoSoon();
  });
  // The pointer left the page (for example out of the iframe), or the window lost focus.
  document.documentElement.addEventListener('mouseleave', closeInfo);
  window.addEventListener('blur', closeInfo);

  // The pop-over is fixed to the window, so it closes when what it points at moves.
  window.addEventListener('scroll', function (event) {
    if (openInfoButton && !(infoPop && infoPop.contains(event.target))) { closeInfo(); }
  }, true);
  window.addEventListener('resize', closeInfo);

  // ---------------------------------------------------------- actions menu
  // DashboardBuilder(actions_menu=True): one round button in the top bar that grows into
  // a menu holding the dark / light switch and the PDF export. The growing itself is CSS
  // (dashboard.css); here the menu is measured, opened, closed and driven by the keyboard.
  var actions = $('#actions');
  var actionsToggle = actions ? $('.bi-actions__toggle', actions) : null;
  var closeActions = function () {};
  if (actions && actionsToggle) {
    var actionsInner = $('.bi-actions__inner', actions);
    var actionItems = function () { return $all('.bi-actions__item', actions); };
    var actionsOpen = function () { return actions.classList.contains('is-open'); };

    closeActions = function (returnFocus) {
      if (!actionsOpen()) { return; }
      // A row that holds the focus is about to be hidden: the focus goes back to the button.
      var focusInside = actions.contains(document.activeElement) && document.activeElement !== actionsToggle;
      actions.classList.remove('is-open');
      actionsToggle.setAttribute('aria-expanded', 'false');
      if (returnFocus || focusInside) { actionsToggle.focus(); }
    };

    var openActions = function (focusItem) {
      // The menu's own size, and the side it has room to grow to.
      actions.classList.remove('bi-actions--flip');
      var width = actionsInner.offsetWidth;
      var height = actionsInner.offsetHeight;
      var rect = actions.getBoundingClientRect();
      var viewWidth = document.documentElement.clientWidth;
      var rtl = window.getComputedStyle(actions).direction === 'rtl';
      var edge = 8;
      // Usual side: anchored at the button's inline-end edge, growing towards the search.
      var fits = rtl ? rect.left + width <= viewWidth - edge : rect.right - width >= edge;
      var fitsFlipped = rtl ? rect.right - width >= edge : rect.left + width <= viewWidth - edge;
      if (!fits && fitsFlipped) { actions.classList.add('bi-actions--flip'); }
      actions.style.setProperty('--menu-w', width + 'px');
      actions.style.setProperty('--menu-h', height + 'px');
      actions.classList.add('is-open');
      actionsToggle.setAttribute('aria-expanded', 'true');
      if (focusItem) {
        var items = actionItems();
        var target = focusItem === 'last' ? items[items.length - 1] : items[0];
        // The rows become focusable when the menu is shown (visibility in the CSS).
        if (target) { window.requestAnimationFrame(function () { target.focus(); }); }
      }
    };

    actionsToggle.addEventListener('click', function (event) {
      if (actionsOpen()) { closeActions(false); }
      else { openActions(event.detail === 0 ? 'first' : null); }   // detail 0: from the keyboard
    });

    actions.addEventListener('click', function (event) {
      var item = event.target.closest('.bi-actions__item');
      // The dark / light row is a switch: the menu stays open so the change is seen.
      // Any other row is an action: the menu closes and the action runs.
      if (item && item.getAttribute('role') !== 'menuitemcheckbox') { closeActions(event.detail === 0); }
    });

    actions.addEventListener('keydown', function (event) {
      var key = event.key;
      var items = actionItems();
      var at = items.indexOf(document.activeElement);
      if (key === 'Escape') {
        if (actionsOpen()) { event.stopPropagation(); closeActions(true); }
      } else if (key === 'ArrowDown' || key === 'ArrowUp') {
        event.preventDefault();
        if (!actionsOpen()) { openActions(key === 'ArrowDown' ? 'first' : 'last'); return; }
        var next = at === -1 ? (key === 'ArrowDown' ? 0 : items.length - 1) : (at + (key === 'ArrowDown' ? 1 : -1) + items.length) % items.length;
        if (items[next]) { items[next].focus(); }
      } else if (key === 'Home' || key === 'End') {
        if (!actionsOpen() || !items.length) { return; }
        event.preventDefault();
        items[key === 'Home' ? 0 : items.length - 1].focus();
      } else if (key === 'Tab') {
        closeActions(false);
      }
    });

    // A click anywhere else, focus moving elsewhere, or a change of the window's size.
    document.addEventListener('click', function (event) {
      if (actionsOpen() && !actions.contains(event.target)) { closeActions(false); }
    });
    actions.addEventListener('focusout', function (event) {
      if (actionsOpen() && event.relatedTarget && !actions.contains(event.relatedTarget)) { closeActions(false); }
    });
    window.addEventListener('resize', function () { closeActions(false); });
  }

  // ---------------------------------------------------------------- print
  var themeBeforePrint = null;
  // Always print on a light background, then restore the viewer's theme.
  var printOpened = false;
  window.addEventListener('beforeprint', function () {
    printOpened = true;
    closeInfo();
    closeActions(false);
    if (themeBeforePrint !== null) { return; }
    themeBeforePrint = currentTheme();
    if (themeBeforePrint === 'dark') { applyTheme('light', false); }
  });
  window.addEventListener('afterprint', function () {
    if (themeBeforePrint === 'dark') { applyTheme('dark', false); }
    themeBeforePrint = null;
  });

  // "Export to PDF" (DashboardBuilder(pdf_button=True)): the browser's own print window,
  // where the viewer saves as PDF. The print styles do the rest.
  var pdfBtn = $('#pdf-export');
  if (pdfBtn) {
    pdfBtn.addEventListener('click', function () {
      printOpened = false;
      try { window.print(); } catch (err) { /* reported below */ }
      // A sandboxed iframe without "allow-modals" ignores the call silently.
      window.setTimeout(function () {
        if (!printOpened && Dash.kit && Dash.kit.toast) { Dash.kit.toast('חלון ההדפסה נחסם בדפדפן. אפשר לנסות Ctrl+P.'); }
      }, 500);
    });
  }

  // --------------------------------------------------------- user greeting
  var greetingNode = $('#user-greeting');
  var userNameNode = $('#user-name');
  var userAvatarNode = $('#user-avatar');

  /** Greeting by the viewer's own clock: morning 05-12, noon 12-17, otherwise evening. */
  function updateGreeting() {
    var greetings = (DATA.meta && DATA.meta.greetings) || {};
    var hour = new Date().getHours();
    var key = hour >= 5 && hour < 12 ? 'morning' : (hour >= 12 && hour < 17 ? 'noon' : 'evening');
    if (greetingNode && greetings[key]) { greetingNode.textContent = greetings[key]; }
  }

  function initials(name) {
    return name.split(/\s+/).filter(Boolean).slice(0, 2).map(function (word) { return word.charAt(0); }).join('');
  }

  /** Replace the displayed user name (and the initials avatar, when no photo is shown). */
  function setUser(name) {
    name = String(name == null ? '' : name).trim();
    if (!name || !userNameNode) { return; }
    userNameNode.textContent = name;
    userNameNode.setAttribute('title', name);
    if (userAvatarNode && !$('img', userAvatarNode)) { userAvatarNode.textContent = initials(name); }
  }

  updateGreeting();
  window.setInterval(updateGreeting, 5 * 60 * 1000);
  // Optional: a hosting platform can pass the viewer's name in the address, e.g. dashboard.html?user=Dana
  try {
    var userParam = new URLSearchParams(window.location.search).get('user');
    if (userParam) { setUser(userParam); }
  } catch (e) { /* ignore */ }

  // ------------------------------------------------------ component render
  var renderers = {};
  var rendererOptions = {};

  /** Draw one component. Renderers must be idempotent: they are called again on resize. */
  function renderComponent(container) {
    var id = container.getAttribute('data-component');
    var spec = DATA.components ? DATA.components[id] : null;
    if (!spec) { return; }                       // static component: HTML came from Python
    var render = renderers[spec.kind];
    try {
      if (!render) { throw new Error('No renderer registered for "' + spec.kind + '"'); }
      render(container, spec);
      if (!container._dashRendered) { watchEntrance(container); }
      container._dashRendered = true;
      if (typeof Dash.afterRender === 'function') { Dash.afterRender(container, spec); }
    } catch (err) {
      // One broken component must never take the rest of the dashboard down.
      console.error('Component ' + id + ' failed to render', err);
      container.textContent = '';
      container.appendChild(el('div', { 'class': 'bi-slot bi-slot--auto', text: 'לא ניתן להציג את הרכיב.' }));
    }
  }

  // ---------------------------------------------------- entrance animation
  // When a card comes on screen its numbers count up, its bars grow and its lines are
  // drawn (DashboardBuilder(animate=True)): once per visit to its category page, and
  // never when the viewer asked the system for reduced motion. The drawing itself is
  // CSS: see charts.css.
  var animateOn = body.getAttribute('data-animate') === 'on' && !reduceMotion && typeof window.requestAnimationFrame === 'function';
  var ENTRANCE_MS = 1000;

  /** Count a displayed number up to its value: "82.4K" runs 0.0K ... 82.4K. */
  function countUp(node, duration) {
    // A count that is still running holds a partial number: start again from the real one.
    if (node._countFinal != null) { node.textContent = node._countFinal; }
    var finalText = node.textContent;
    var match = /\d[\d,]*(?:\.\d+)?/.exec(finalText);
    if (!match) { return; }
    var goal = Number(match[0].replace(/,/g, ''));
    if (!isFinite(goal) || goal === 0) { return; }
    var decimals = match[0].indexOf('.') === -1 ? 0 : match[0].length - match[0].indexOf('.') - 1;
    var before = finalText.slice(0, match.index);
    var after = finalText.slice(match.index + match[0].length);
    var started = null;
    var run = (node._countRun || 0) + 1;
    node._countRun = run;
    node._countFinal = finalText;
    function frame(now) {
      if (node._countRun !== run) { return; }           // a newer count took over
      if (started === null) { started = now; }
      var t = Math.min(1, (now - started) / duration);
      if (t >= 1 || !node.isConnected) { node.textContent = finalText; node._countFinal = null; return; }
      var eased = 1 - Math.pow(1 - t, 3);
      node.textContent = before + groupThousands((goal * eased).toFixed(decimals)) + after;
      window.requestAnimationFrame(frame);
    }
    node.textContent = before + groupThousands((0).toFixed(decimals)) + after;
    window.requestAnimationFrame(frame);
  }

  function drawLines(card) {
    $all('.chart-line', card).forEach(function (path) {
      if (typeof path.getTotalLength !== 'function' || typeof path.animate !== 'function') { return; }
      var length = path.getTotalLength();
      if (!(length > 0)) { return; }
      path.animate(
        [{ strokeDasharray: length + ' ' + length, strokeDashoffset: length }, { strokeDasharray: length + ' ' + length, strokeDashoffset: 0 }],
        { duration: 800, easing: 'cubic-bezier(.3,.7,.2,1)' }
      );
    });
  }

  function enterCard(card) {
    if (card._entered) { return; }
    card._entered = true;
    if (entranceObserver) { entranceObserver.unobserve(card); }
    window.clearTimeout(card._enterTimer);
    if (card.classList.contains('is-entering')) {
      // Still playing from a moment ago: restart the CSS animations from their first frame.
      card.classList.remove('is-entering');
      void card.offsetWidth;
    }
    card.classList.add('is-entering');
    $all('.bi-stat__value bdi, .bi-ab__uplift bdi, .bi-catcard__value', card).forEach(function (node) { countUp(node, 700); });
    drawLines(card);
    card._enterTimer = window.setTimeout(function () { card.classList.remove('is-entering'); }, ENTRANCE_MS);
  }

  function onScreen(card) {
    var rect = card.getBoundingClientRect();
    return rect.height > 0 && rect.bottom > 0 && rect.top < window.innerHeight && window.getComputedStyle(card).visibility !== 'hidden';
  }

  var entranceObserver = animateOn && window.IntersectionObserver ? new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      if (entry.isIntersecting && entry.intersectionRect.height > 0 && onScreen(entry.target)) { enterCard(entry.target); }
    });
  }, { threshold: [0, 0.01, 0.2] }) : null;

  /** Called once per component, right after its first drawing. */
  function watchEntrance(container) {
    var card = container.closest('.bi-card');
    if (!entranceObserver || !card || card._watched) { return; }
    card._watched = true;
    if (onScreen(card)) { enterCard(card); } else { entranceObserver.observe(card); }
  }

  /** Cards that have just been brought on screen at once (a category page was opened). */
  function enterVisible(scope) {
    if (!entranceObserver) { return; }
    $all('.bi-card', scope).forEach(function (card) { if (card._watched && !card._entered && onScreen(card)) { enterCard(card); } });
  }

  /** A category page was opened again: its cards animate once more, each when it comes on screen. */
  function replayEntrance(scope) {
    if (!entranceObserver) { return; }
    $all('.bi-card', scope).forEach(function (card) {
      if (!card._watched) { return; }
      card._entered = false;
      if (onScreen(card)) { enterCard(card); } else { entranceObserver.observe(card); }
    });
  }

  // ---- "switch": one card, several versions of a component (layout.switchable).
  // Every version arrives ready-made in the data; the toggle only picks which one is drawn.
  // data: { label, selected, options: [{ label, kind, data, export }] }
  function drawSwitchView(container, spec, isRedraw) {
    var option = spec.data.options[container._switchIndex];
    var view = container._switchView;
    spec.export = option.export || null;
    spec.exportTitle = spec.title + ' ' + option.label;
    // A width change redraws SVG charts only; HTML components (tables) keep their state.
    if (isRedraw && view && (rendererOptions[option.kind] || {}).resize === false) { return; }
    if (!isRedraw || !view) {
      // A fresh node per version, with its own id for the SVG ids drawn inside it.
      var next = el('div', { 'class': 'bi-switch__view', 'data-component': container.getAttribute('data-component') + '-v' + container._switchIndex });
      if (view) { container.replaceChild(next, view); } else { container.appendChild(next); }
      view = container._switchView = next;
    }
    view.textContent = '';
    if (!option.data) { emptyState(view); return; }
    var render = renderers[option.kind];
    if (!render) { throw new Error('No renderer registered for "' + option.kind + '"'); }
    render(view, { kind: option.kind, title: spec.title, subtitle: spec.subtitle, data: option.data, 'export': option.export });
  }

  renderers['switch'] = function (container, spec) {
    var options = spec.data.options || [];
    if (!container._switchBar) {
      container.textContent = '';
      container._switchIndex = Math.min(Math.max(0, spec.data.selected || 0), options.length - 1);
      var bar = container._switchBar = el('div', { 'class': 'bi-switch', role: 'group', 'aria-label': spec.data.label || '' });
      options.forEach(function (option, index) {
        var button = el('button', { 'class': 'bi-switch__btn', type: 'button', 'aria-pressed': String(index === container._switchIndex), text: option.label });
        button.addEventListener('click', function () {
          if (container._switchIndex === index) { return; }
          container._switchIndex = index;
          Array.prototype.forEach.call(bar.children, function (other, at) { other.setAttribute('aria-pressed', String(at === index)); });
          try {
            drawSwitchView(container, spec, false);
          } catch (err) {
            console.error('Component view failed to render', err);
            container._switchView.textContent = '';
            container._switchView.appendChild(el('div', { 'class': 'bi-slot bi-slot--auto', text: 'לא ניתן להציג את הרכיב.' }));
          }
          if (typeof Dash.afterRender === 'function') { Dash.afterRender(container, spec); }
          searchIndex = null;
        });
        bar.appendChild(button);
      });
      container.appendChild(el('div', { 'class': 'bi-switch__row', 'data-no-export': '' }, [bar]));
      drawSwitchView(container, spec, false);
      return;
    }
    drawSwitchView(container, spec, true);
  };

  // ---- "category_link": a category's card on the overview page (layout.add_overview).
  // The card itself is ready-made HTML; only the category's highlighted number is
  // formatted here, by the same formatter as the KPI cards.
  // data: { highlight: { value, format, prefix, suffix } }
  renderers.category_link = function (container, spec) {
    var node = $('.bi-catcard__value', container);
    var highlight = spec.data && spec.data.highlight;
    if (!node || !highlight) { return; }
    var known = highlight.value != null;
    node.textContent = (known ? highlight.prefix || '' : '') + fmt.format(highlight.value, highlight.format) + (known ? highlight.suffix || '' : '');
  };
  rendererOptions.category_link = { resize: false };

  var pendingRender = [];
  var renderQueued = false;

  function flushRender() {
    renderQueued = false;
    var batch = pendingRender;
    pendingRender = [];
    batch.forEach(renderComponent);
    searchIndex = null;
    queueSpy();
  }

  function scheduleRender(container) {
    if (pendingRender.indexOf(container) === -1) { pendingRender.push(container); }
    if (!renderQueued) { renderQueued = true; window.requestAnimationFrame(flushRender); }
  }

  // Components are drawn when their card first gets a width, and redrawn when it changes.
  var resizeObserver = window.ResizeObserver ? new ResizeObserver(function (entries) {
    entries.forEach(function (entry) {
      var width = Math.round(entry.contentRect.width);
      var container = entry.target;
      if (width <= 0 || width === container._dashWidth) { return; }
      container._dashWidth = width;
      // Pure-HTML components (KPI, table) are drawn once; SVG charts are redrawn to fit.
      var spec = DATA.components[container.getAttribute('data-component')];
      var options = rendererOptions[spec.kind] || {};
      if (container._dashRendered && options.resize === false) { return; }
      scheduleRender(container);
    });
  }) : null;

  function renderAll() {
    $all('[data-component]').forEach(function (container) {
      var id = container.getAttribute('data-component');
      if (!DATA.components || !DATA.components[id]) { return; }
      if (resizeObserver) { resizeObserver.observe(container); }
      else { renderComponent(container); }
    });
    queueSpy();
  }

  var Dash = window.Dash = {
    data: DATA,
    fmt: fmt,
    el: el,
    svg: svg,
    emptyState: emptyState,
    scrollToId: scrollToId,
    goTo: goTo,
    showCategory: showCategory,
    setUser: setUser,
    normalize: function (text) { return normalize(text).text; },
    renderers: renderers,
    /** options.resize === false: draw once, do not redraw when the card width changes. */
    register: function (kind, renderFn, options) {
      renderers[kind] = renderFn;
      rendererOptions[kind] = options || {};
    },
    afterRender: null,
    store: store,
    renderAll: renderAll,
    theme: currentTheme
  };

  /**
   * Charts measure their labels, so the embedded font has to be ready before the first
   * drawing. It is part of this file, so this takes a few milliseconds; the timer is a
   * safety net that draws the charts anyway.
   */
  function start() {
    var embedded = document.getElementById('bi-font');
    var fonts = document.fonts;
    if (!embedded || !embedded.textContent || !fonts || !fonts.load) { renderAll(); return; }
    var started = false;
    function go() { if (!started) { started = true; renderAll(); } }
    var family = window.getComputedStyle(root).fontFamily;
    Promise.all([fonts.load('400 14px ' + family, '\u05d0\u05d1\u05d2 abc 123'), fonts.load('600 14px ' + family, '\u05d0\u05d1\u05d2 abc 123')]).then(go, go);
    window.setTimeout(go, 1000);
  }

  // Chart modules are inlined after this file; render once they have all registered.
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', start); }
  else { window.setTimeout(start, 0); }
})();
