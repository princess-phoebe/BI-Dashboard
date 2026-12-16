/* ==========================================================================
   Basic components: KPI card, data table, line chart.
   (Bar chart variants are added to this file in the next step.)
   Each renderer is a plain function: (container, spec) -> draws into container.
   ========================================================================== */
(function () {
  'use strict';

  var Dash = window.Dash;
  var el = Dash.el;
  var svg = Dash.svg;
  var fmt = Dash.fmt;
  var kit = Dash.kit;

  function isNum(v) { return typeof v === 'number' && isFinite(v); }

  // Lucide icon shapes used inside components.
  var SHAPES = {
    'trending-up': [['path', { d: 'M22 7 13.5 15.5 8.5 10.5 2 17' }], ['path', { d: 'M16 7h6v6' }]],
    'trending-down': [['path', { d: 'M22 17 13.5 8.5 8.5 13.5 2 7' }], ['path', { d: 'M16 17h6v-6' }]],
    'minus': [['path', { d: 'M5 12h14' }]],
    'arrow-down': [['path', { d: 'M12 5v14' }], ['path', { d: 'm19 12-7 7-7-7' }]],
    'search': [['circle', { cx: 11, cy: 11, r: 8 }], ['path', { d: 'm21 21-4.3-4.3' }]],
    'check': [['path', { d: 'M20 6 9 17l-5-5' }]]
  };

  function icon(name, extraClass) {
    return svg('svg', { 'class': 'bi-ico' + (extraClass ? ' ' + extraClass : ''), viewBox: '0 0 24 24', 'aria-hidden': 'true' },
      SHAPES[name].map(function (shape) { return svg(shape[0], shape[1]); }));
  }

  // ====================================================================
  // KPI card  (design: .bi-card.bi-stat)
  // data: { value, text, format, prefix, suffix, delta, delta_format, direction,
  //         sentiment, phrase, phrase_short,
  //         target: { value, label, reached, gap, progress } | null }
  // ====================================================================
  Dash.register('kpi', function (container, spec) {
    var d = spec.data;
    container.textContent = '';

    var titles = el('div', null, [el('h3', { 'class': 'bi-card__title', text: spec.title })]);
    if (spec.subtitle) { titles.appendChild(el('p', { 'class': 'bi-card__sub', text: spec.subtitle })); }
    container.appendChild(el('div', { 'class': 'bi-card__head' }, [titles]));

    var hasValue = d.text != null || isNum(d.value);
    var shown = fmt.missing;
    var full = null;
    if (d.text != null) {
      shown = String(d.text);
    } else if (isNum(d.value)) {
      shown = (d.prefix || '') + fmt.format(d.value, d.format) + (d.suffix || '');
      // The exact figure stays available on hover when the card shows an abbreviation.
      var exact = (d.prefix || '') + fmt.number(d.value, 2) + (d.format === 'percent' ? '%' : '') + (d.suffix || '');
      if (exact !== shown) { full = exact; }
    }
    container.appendChild(el('p', { 'class': 'bi-stat__value', title: full }, [el('bdi', { text: shown })]));

    if (!hasValue) {
      container.appendChild(el('p', { 'class': 'bi-stat__empty', text: 'אין נתונים להצגה בטווח שנבחר' }));
      return;
    }
    if (isNum(d.delta) && d.direction) {
      var tone = d.sentiment === 'bad' ? ' bi-stat__delta--down' : (d.sentiment === 'neutral' ? ' bi-stat__delta--flat' : '');
      var glyph = d.direction === 'up' ? 'trending-up' : (d.direction === 'down' ? 'trending-down' : 'minus');
      var size = Math.abs(d.delta);
      var chipText = d.delta_format === 'percent' ? fmt.percent(size)
        : (d.delta_format === 'points' ? fmt.number(size, 1, true) + ' נק׳'
          : (d.prefix || '') + fmt.format(size, d.format) + (d.suffix || ''));
      container.appendChild(el('p', { 'class': 'bi-stat__delta' + tone }, [
        el('span', { 'class': 'bi-delta', dir: 'ltr' }, [icon(glyph), chipText]),
        el('span', { 'class': 'bi-stat__phrase', title: d.phrase || null, text: d.phrase_short || d.phrase || '' })
      ]));
    }

    // ---- target: a progress bar, the goal, and "reached" or the gap that is left
    var goal = d.target;
    if (goal && isNum(goal.value) && isNum(d.value)) {
      var inUnits = function (v) { return (d.prefix || '') + fmt.format(v, d.format) + (d.suffix || ''); };
      // The gap between two percentages is in percentage points.
      var gapText = d.format === 'percent' ? fmt.number(goal.gap, 1) + ' נק׳' : inUnits(goal.gap);
      var state = goal.reached
        ? el('span', { 'class': 'bi-target__state bi-target__state--reached' }, [icon('check'), 'הושג'])
        : el('span', { 'class': 'bi-target__state' }, ['פער ', el('bdi', { text: gapText })]);
      var block = el('div', { 'class': 'bi-target' });
      if (isNum(goal.progress)) {
        var share = Math.round(goal.progress * 100);
        var meter = el('div', { 'class': 'bi-meter', role: 'img', 'aria-label': 'התקדמות ליעד: ' + share + '%' });
        var fill = el('span', { 'class': 'bi-meter__fill' });
        fill.style.width = share + '%';
        meter.appendChild(fill);
        block.appendChild(meter);
      }
      block.appendChild(el('p', { 'class': 'bi-target__text' }, [
        el('span', { 'class': 'bi-target__goal' }, [goal.label + ' ', el('bdi', { text: inUnits(goal.value) })]),
        state
      ]));
      container.appendChild(block);
    }
  }, { resize: false });

  // ====================================================================
  // Data table
  // data: { columns: [{ label, type, format }], rows: [[...]], page_size, filterable,
  //         sort: { index, desc } | null, note }
  // ====================================================================
  Dash.register('table', function (container, spec) {
    var d = spec.data;
    var columns = d.columns || [];
    var rows = d.rows || [];
    container.textContent = '';
    if (!columns.length || !rows.length) { Dash.emptyState(container); return; }

    function cellText(value, column) {
      if (value == null || value === '') { return fmt.missing; }
      return fmt.format(value, column.format);
    }

    // Pre-compute display and search text once; sorting uses the raw values.
    var records = rows.map(function (row) {
      var texts = columns.map(function (column, c) { return cellText(row[c], column); });
      return { raw: row, texts: texts, search: Dash.normalize(texts.join(' ')) };
    });

    var state = { sort: d.sort ? { index: d.sort.index, desc: !!d.sort.desc } : null, query: '', page: 0 };
    var pageSize = d.page_size > 0 ? d.page_size : rows.length;

    var countNode = el('span', { 'class': 'bi-table-count', 'aria-live': 'polite' });
    var filterInput = null;
    if (d.filterable && rows.length > 5) {
      filterInput = el('input', { type: 'search', placeholder: 'סינון שורות בטבלה', 'aria-label': 'סינון שורות בטבלה', autocomplete: 'off' });
      container.appendChild(el('div', { 'class': 'bi-table-tools', 'data-no-search': '' }, [
        el('label', { 'class': 'bi-table-filter' }, [icon('search', 'bi-ico--sm'), filterInput]),
        countNode
      ]));
    }

    var headRow = el('tr');
    var headCells = columns.map(function (column, c) {
      var numeric = column.type === 'number';
      var button = el('button', { 'class': 'bi-table__sort', type: 'button', title: 'מיון לפי ' + column.label },
        [el('span', { text: column.label }), icon('arrow-down')]);
      button.addEventListener('click', function () {
        if (state.sort && state.sort.index === c) { state.sort.desc = !state.sort.desc; }
        else { state.sort = { index: c, desc: numeric }; }   // numbers start from the largest
        state.page = 0;
        draw();
      });
      var th = el('th', { scope: 'col', 'class': numeric ? 'is-num' : null }, [button]);
      headRow.appendChild(th);
      return th;
    });
    var tbody = el('tbody');
    var table = el('table', { 'class': 'bi-table' }, [el('thead', null, [headRow]), tbody]);
    container.appendChild(el('div', { 'class': 'bi-table-scroll' }, [table]));

    var prev = el('button', { 'class': 'bi-btn bi-btn--outline bi-btn--sm', type: 'button', text: 'הקודם' });
    var next = el('button', { 'class': 'bi-btn bi-btn--outline bi-btn--sm', type: 'button', text: 'הבא' });
    var pageRange = el('bdi');
    var pageTotal = el('bdi');
    var pageInfo = el('span', { 'aria-live': 'polite' }, [pageRange, ' מתוך ', pageTotal]);
    var pager = el('div', { 'class': 'bi-table-pager', 'data-no-search': '' }, [pageInfo, prev, next]);
    container.appendChild(pager);
    if (d.note) { container.appendChild(el('p', { 'class': 'bi-table-note', text: d.note })); }

    prev.addEventListener('click', function () { state.page -= 1; draw(); });
    next.addEventListener('click', function () { state.page += 1; draw(); });
    if (filterInput) {
      filterInput.addEventListener('input', function () {
        state.query = Dash.normalize(filterInput.value.trim());
        state.page = 0;
        draw();
      });
    }

    function compare(a, b, index, desc) {
      var x = a.raw[index];
      var y = b.raw[index];
      var xMissing = x == null || x === '';
      var yMissing = y == null || y === '';
      if (xMissing || yMissing) { return xMissing === yMissing ? 0 : (xMissing ? 1 : -1); } // missing values last
      var result = isNum(x) && isNum(y) ? x - y : String(x).localeCompare(String(y), 'he', { numeric: true });
      return desc ? -result : result;
    }

    function draw() {
      var tokens = state.query ? state.query.split(/\s+/) : [];
      var visible = records.filter(function (record) {
        return tokens.every(function (token) { return record.search.indexOf(token) !== -1; });
      });
      if (state.sort) {
        var sort = state.sort;
        visible = visible.slice().sort(function (a, b) { return compare(a, b, sort.index, sort.desc); });
      }
      var pages = Math.max(1, Math.ceil(visible.length / pageSize));
      state.page = Math.min(Math.max(0, state.page), pages - 1);
      var start = state.page * pageSize;
      var slice = visible.slice(start, start + pageSize);

      headCells.forEach(function (th, c) {
        if (state.sort && state.sort.index === c) { th.setAttribute('aria-sort', state.sort.desc ? 'descending' : 'ascending'); }
        else { th.removeAttribute('aria-sort'); }
      });

      tbody.textContent = '';
      slice.forEach(function (record) {
        var tr = el('tr');
        columns.forEach(function (column, c) {
          var text = record.texts[c];
          var numeric = column.type === 'number' || column.type === 'date';
          tr.appendChild(el('td', { 'class': column.type === 'number' ? 'is-num' : null, title: text },
            [numeric ? el('bdi', { text: text }) : text]));
        });
        tbody.appendChild(tr);
      });
      if (!slice.length) {
        tbody.appendChild(el('tr', { 'class': 'bi-table__none' }, [el('td', { colspan: columns.length, text: 'אין שורות שתואמות לסינון.' })]));
      }

      countNode.textContent = state.query ? visible.length + ' מתוך ' + records.length + ' שורות' : '';
      pager.style.display = visible.length > pageSize ? '' : 'none';
      pageRange.textContent = (start + 1) + '–' + (start + slice.length);
      pageTotal.textContent = String(visible.length);
      prev.disabled = state.page === 0;
      next.disabled = state.page >= pages - 1;
    }

    draw();
  }, { resize: false });

  // ====================================================================
  // Line chart
  // data: { x_type: 'date' | 'category', x: [...], series: [{ name, slot, values }],
  //         format, events: [{ x, label }], y_zero, height }
  // ====================================================================
  /**
   * A target line (target= on line and bar charts): dashed across the plot, with its
   * label ("יעד 18%") in the right margin, level with the line, where nothing else is drawn.
   * target: { value, label } | null. targetRoom() is the margin the label needs.
   */
  function targetText(target, format) { return target.label + ' ' + fmt.format(target.value, format); }
  function targetRoom(target, format) {
    return target ? Math.ceil(kit.measure(targetText(target, format), 11, 600)) + 10 : 0;
  }
  function drawTarget(root, target, format, yAt, left, plotW) {
    if (!target) { return; }
    var y = Math.round(yAt(target.value)) + 0.5;
    root.appendChild(svg('line', { 'class': 'chart-target', x1: left, x2: left + plotW, y1: y, y2: y }));
    // direction rtl + anchor "end" pins the text's left edge at x.
    root.appendChild(svg('text', { 'class': 'chart-target-label', x: left + plotW + 6, y: y, 'text-anchor': 'end', 'dominant-baseline': 'central', direction: 'rtl', text: targetText(target, format) }));
  }

  /**
   * Keeps a value label off the target line: a label whose box (baseline y) the line
   * would cross moves just above the line (or just below it, for a label under a bar).
   */
  function clearOfTarget(y, target, yAt, below) {
    if (!target) { return y; }
    var line = yAt(target.value);
    if (line <= y - 13 || line >= y + 5) { return y; }
    return below ? line + 15 : line - 6;
  }

  function dateToMs(value) {
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(value));
    return m ? Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : NaN;
  }

  Dash.register('line', function (container, spec) {
    var d = spec.data;
    var xs = d.x || [];
    var series = d.series || [];
    var values = [];
    series.forEach(function (s) { s.values.forEach(function (v) { if (isNum(v)) { values.push(v); } }); });
    container.textContent = '';
    if (!xs.length || !values.length) { Dash.emptyState(container); return; }

    var isDate = d.x_type === 'date';
    var formatX = function (value, style) { return isDate ? fmt.date(value, style) : String(value); };
    var formatY = function (value) { return fmt.format(value, d.format); };

    var chart = el('div', { 'class': 'bi-chart', dir: 'ltr' });
    container.appendChild(chart);
    if (series.length > 1) {
      chart.appendChild(kit.legend(series.map(function (s) { return { label: s.name, slot: s.slot }; })));
    }

    // ---- geometry
    var width = Math.max(240, Math.floor(container.clientWidth));
    var height = d.height || 200;
    var events = (d.events || []).slice();
    var low = Math.min.apply(null, values);
    var high = Math.max.apply(null, values);
    if (d.y_zero !== false) { low = Math.min(0, low); high = Math.max(0, high); }
    var target = d.target && isNum(d.target.value) ? d.target : null;
    if (target) { low = Math.min(low, target.value); high = Math.max(high, target.value); }
    var scale = kit.niceScale(low, high, height < 220 ? 3 : 4);
    var tickText = kit.axisFormat(d.format, Math.max(Math.abs(scale.min), Math.abs(scale.max)), scale.step);
    var tickWidth = Math.max.apply(null, scale.ticks.map(function (t) { return kit.measure(tickText(t), 12); }));
    var margin = { top: events.length ? 28 : (d.show_values ? 20 : 10), right: Math.max(20, targetRoom(target, d.format)), bottom: 26, left: Math.ceil(tickWidth) + 12 };
    var plotW = Math.max(40, width - margin.left - margin.right);
    var plotH = Math.max(40, height - margin.top - margin.bottom);

    var times = isDate ? xs.map(dateToMs) : null;
    var tMin = isDate ? times[0] : 0;
    var tMax = isDate ? times[times.length - 1] : 0;
    function xAt(index) {
      if (xs.length === 1) { return margin.left + plotW / 2; }
      if (isDate && tMax > tMin) { return margin.left + (times[index] - tMin) / (tMax - tMin) * plotW; }
      return margin.left + index / (xs.length - 1) * plotW;
    }
    function yAt(value) { return margin.top + (1 - (value - scale.min) / (scale.max - scale.min)) * plotH; }

    var root = svg('svg', {
      'class': 'chart-svg', width: width, height: height, viewBox: '0 0 ' + width + ' ' + height,
      role: 'img', tabindex: 0,
      'aria-label': spec.title + ': ' + series.map(function (s) { return s.name; }).join(', ') +
        '. ' + formatX(xs[0]) + ' עד ' + formatX(xs[xs.length - 1]) + '.'
    });
    chart.appendChild(root);

    // ---- y gridlines and tick labels
    scale.ticks.forEach(function (tick) {
      var y = Math.round(yAt(tick)) + 0.5;
      root.appendChild(svg('line', { 'class': 'chart-grid', x1: margin.left, x2: margin.left + plotW, y1: y, y2: y }));
      root.appendChild(svg('text', { 'class': 'chart-tick', x: margin.left - 8, y: y, 'text-anchor': 'end', 'dominant-baseline': 'middle', text: tickText(tick) }));
    });

    // ---- x tick labels: as many as fit without touching
    var sample = isDate ? formatX(xs[xs.length - 1], 'short') : null;
    var slot = isDate ? kit.measure(sample, 12) + 18 : Math.min(120, Math.max(48, plotW / Math.min(xs.length, 8)));
    var maxLabels = Math.max(2, Math.floor(plotW / slot));
    var step = Math.max(1, Math.ceil(xs.length / maxLabels));
    for (var i = 0; i < xs.length; i += step) {
      var label = isDate ? formatX(xs[i], 'short') : kit.fitText(xs[i], slot - 10, 12);
      var anchor = i === 0 && xs.length > 1 && !isDate ? 'start' : 'middle';
      var tickNode = svg('text', { 'class': 'chart-tick', x: xAt(i), y: margin.top + plotH + 18, 'text-anchor': anchor, text: label });
      if (!isDate && label !== String(xs[i])) { tickNode.appendChild(svg('title', { text: String(xs[i]) })); }
      root.appendChild(tickNode);
    }

    // ---- event markers (e.g. a feature launch)
    var lastLabelEnd = -Infinity;
    events.forEach(function (event) {
      var x = null;
      if (isDate) {
        var t = dateToMs(event.x);
        if (isFinite(t) && t >= tMin && t <= tMax && tMax > tMin) { x = margin.left + (t - tMin) / (tMax - tMin) * plotW; }
        else if (isFinite(t) && xs.length === 1 && t === tMin) { x = xAt(0); }
      } else {
        var at = xs.indexOf(event.x);
        if (at !== -1) { x = xAt(at); }
      }
      if (x == null) { return; }
      x = Math.round(x) + 0.5;
      root.appendChild(svg('line', { 'class': 'chart-event', x1: x, x2: x, y1: margin.top - 6, y2: margin.top + plotH }));
      var text = kit.fitText(event.label, Math.min(240, plotW), 11, 500);
      var textWidth = kit.measure(text, 11, 500);
      var center = Math.min(Math.max(x, margin.left + textWidth / 2), margin.left + plotW - textWidth / 2);
      if (center - textWidth / 2 > lastLabelEnd + 8) {
        root.appendChild(svg('text', { 'class': 'chart-event-label', x: center, y: margin.top - 12, 'text-anchor': 'middle', direction: 'rtl', text: text }));
        lastLabelEnd = center + textWidth / 2;
      }
      var hit = svg('rect', { 'class': 'chart-hit', 'data-no-export': '', x: x - 10, y: 0, width: 20, height: margin.top });
      hit.addEventListener('pointermove', function (e) { kit.tooltip.show(e, { title: event.label, note: formatX(event.x) }); });
      hit.addEventListener('pointerleave', kit.tooltip.hide);
      root.appendChild(hit);
    });

    drawTarget(root, target, d.format, yAt, margin.left, plotW);

    // ---- lines (a missing value breaks the line instead of dropping to zero)
    series.forEach(function (s) {
      var slotClass = kit.slotOf(s.slot);
      var path = '';
      var pen = false;
      var lastIndex = -1;
      var pointCount = 0;
      s.values.forEach(function (value, index) {
        if (!isNum(value)) { pen = false; return; }
        path += (pen ? 'L' : 'M') + xAt(index).toFixed(1) + ' ' + yAt(value).toFixed(1);
        pen = true;
        lastIndex = index;
        pointCount += 1;
      });
      if (pointCount > 1) { root.appendChild(svg('path', { 'class': 'chart-line stroke-s' + slotClass, d: path })); }
      // Isolated points (no neighbour on either side) and the latest point get a dot.
      s.values.forEach(function (value, index) {
        if (!isNum(value)) { return; }
        var alone = !isNum(s.values[index - 1]) && !isNum(s.values[index + 1]);
        if (alone || index === lastIndex) {
          root.appendChild(svg('circle', { 'class': 'chart-dot fill-s' + slotClass, cx: xAt(index), cy: yAt(value), r: 4 }));
        }
      });
    });

    // ---- optional value labels: the latest point of every line first, then as many
    // earlier points as fit without touching (the tooltip always has every value)
    if (d.show_values) {
      var labels = kit.labelLayer(root, width);
      var labelFormat = d.format === 'number' ? 'auto' : d.format;
      var widest = 0;
      series.forEach(function (s) { s.values.forEach(function (v) { if (isNum(v)) { widest = Math.max(widest, kit.measure(fmt.format(v, labelFormat), 11, 600)); } }); });
      var spacing = xs.length > 1 ? plotW / (xs.length - 1) : plotW;
      var every = Math.max(1, Math.ceil((widest + 8) / spacing));
      var lastOf = series.map(function (s) { var last = -1; s.values.forEach(function (v, i) { if (isNum(v)) { last = i; } }); return last; });
      series.forEach(function (s, k) {
        // The latest label ends at the plot edge when a target label sits in the margin beside it.
        if (lastOf[k] !== -1) { labels.place(xAt(lastOf[k]) - (lastOf[k] === xs.length - 1 ? widest / 2 - (target ? 0 : 6) : 0), clearOfTarget(yAt(s.values[lastOf[k]]) - 9, target, yAt), fmt.format(s.values[lastOf[k]], labelFormat)); }
      });
      series.forEach(function (s, k) {
        for (var at = lastOf[k] - every; at >= 0; at -= every) {
          if (!isNum(s.values[at])) { continue; }
          var pointText = fmt.format(s.values[at], labelFormat);
          // The first point sits on the axis: its label starts there instead of covering the ticks.
          var pointX = at === 0 ? xAt(0) + kit.measure(pointText, 11, 600) / 2 - 2 : xAt(at);
          labels.place(pointX, clearOfTarget(yAt(s.values[at]) - 9, target, yAt), pointText);
        }
      });
    }

    // ---- hover / keyboard: a crosshair finds the X, one tooltip lists every series
    var focusLayer = svg('g', { 'data-no-export': '' });
    root.appendChild(focusLayer);
    var active = -1;

    function showAt(index, event) {
      active = index;
      focusLayer.textContent = '';
      var x = Math.round(xAt(index)) + 0.5;
      focusLayer.appendChild(svg('line', { 'class': 'chart-crosshair', x1: x, x2: x, y1: margin.top, y2: margin.top + plotH }));
      var rows = [];
      series.forEach(function (s) {
        var value = s.values[index];
        if (isNum(value)) {
          focusLayer.appendChild(svg('circle', { 'class': 'chart-dot fill-s' + kit.slotOf(s.slot), cx: xAt(index), cy: yAt(value), r: 4 }));
        }
        rows.push({ label: s.name, value: isNum(value) ? formatY(value) : fmt.missing, slot: s.slot });
      });
      if (!event) {
        var box = root.getBoundingClientRect();
        event = { clientX: box.left + xAt(index), clientY: box.top + margin.top };
      }
      kit.tooltip.show(event, { title: formatX(xs[index]), rows: rows });
    }

    function hide() { active = -1; focusLayer.textContent = ''; kit.tooltip.hide(); }

    function nearest(clientX) {
      var px = clientX - root.getBoundingClientRect().left;
      var best = 0;
      var bestDistance = Infinity;
      for (var k = 0; k < xs.length; k++) {
        var distance = Math.abs(xAt(k) - px);
        if (distance < bestDistance) { bestDistance = distance; best = k; }
      }
      return best;
    }

    var overlay = svg('rect', { 'class': 'chart-hit', 'data-no-export': '', x: margin.left, y: margin.top, width: plotW, height: plotH });
    overlay.addEventListener('pointermove', function (e) { showAt(nearest(e.clientX), e); });
    overlay.addEventListener('pointerleave', hide);
    root.appendChild(overlay);

    root.addEventListener('keydown', function (e) {
      if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') { return; }
      e.preventDefault();
      var nextIndex = active === -1 ? xs.length - 1 : active + (e.key === 'ArrowRight' ? 1 : -1);
      showAt(Math.min(xs.length - 1, Math.max(0, nextIndex)));
    });
    root.addEventListener('focus', function () { if (root.matches(':focus-visible')) { showAt(xs.length - 1); } });
    root.addEventListener('blur', hide);
  });

  // ====================================================================
  // Bar charts
  // data: { x_type: 'date' | 'category', x: [...], series: [{ name, slot, values, raw? }],
  //         format, raw_format?, show_values, height }
  // Design rules: bars are full pills with 12px gaps, one green for a single series,
  // the five fixed colours for several, values in a tooltip.
  // ====================================================================
  var BAR_GAP = 12;
  var pill = kit.pill;
  var twoLines = kit.twoLines;
  var bandInteraction = kit.bandInteraction;

  function barValues(series) {
    var values = [];
    series.forEach(function (s) { s.values.forEach(function (v) { if (isNum(v)) { values.push(v); } }); });
    return values;
  }

  /** Tooltip rows for one category: every series, and the total for stacked bars. */
  function barTooltipRows(d, series, index, mode) {
    var rows = [];
    var total = 0;
    var counted = 0;
    series.forEach(function (s) {
      var value = s.values[index];
      var text = isNum(value) ? fmt.format(value, d.format) : fmt.missing;
      if (mode === 'stacked100' && isNum(value) && s.raw && isNum(s.raw[index])) {
        text += ' (' + fmt.format(s.raw[index], d.raw_format || 'number') + ')';
      }
      // Stacked bars: the amount, and its share of the whole bar.
      if (mode === 'stacked' && isNum(value) && s.shares && isNum(s.shares[index])) {
        text += ' (' + fmt.percent(s.shares[index]) + ')';
      }
      var counts = mode === 'stacked100' ? (s.raw ? s.raw[index] : null) : value;
      if (isNum(counts)) { total += counts; counted += 1; }
      rows.push({ label: s.name, value: text, slot: series.length > 1 ? s.slot : null });
    });
    if ((mode === 'single' || mode === 'horizontal') && series[0] && series[0].shares && isNum(series[0].shares[index])) {
      rows.push({ label: 'חלק מהסך הכול', value: fmt.percent(series[0].shares[index]) });
    }
    if ((mode === 'stacked' || mode === 'stacked100') && counted > 1) {
      rows.push({ label: 'סך הכול', value: fmt.format(total, mode === 'stacked100' ? (d.raw_format || 'number') : d.format) });
    }
    return rows;
  }

  function drawVerticalBars(container, spec, mode) {
    var d = spec.data;
    var xs = d.x || [];
    var series = d.series || [];
    var values = barValues(series);
    container.textContent = '';
    if (!xs.length || !values.length) { Dash.emptyState(container); return; }

    var stacked = mode === 'stacked' || mode === 'stacked100';
    var isDate = d.x_type === 'date';
    var formatX = function (value, style) { return isDate ? fmt.date(value, style) : String(value); };

    var chart = el('div', { 'class': 'bi-chart', dir: 'ltr' });
    container.appendChild(chart);
    if (series.length > 1) {
      chart.appendChild(kit.legend(series.map(function (s) { return { label: s.name, slot: s.slot }; })));
    }

    // ---- value axis
    var width = Math.max(240, Math.floor(container.clientWidth));
    var height = d.height || 200;
    var low = 0;
    var high = 0;
    if (stacked) {
      xs.forEach(function (_, i) {
        var total = 0;
        series.forEach(function (s) { if (isNum(s.values[i]) && s.values[i] > 0) { total += s.values[i]; } });
        high = Math.max(high, total);
      });
    } else {
      low = Math.min(0, Math.min.apply(null, values));
      high = Math.max(0, Math.max.apply(null, values));
    }
    var target = mode !== 'stacked100' && d.target && isNum(d.target.value) ? d.target : null;
    if (target) { low = Math.min(low, target.value); high = Math.max(high, target.value); }
    var scale = mode === 'stacked100'
      ? { min: 0, max: 100, step: 25, ticks: [0, 25, 50, 75, 100] }
      : kit.niceScale(low, high, height < 220 ? 3 : 4);
    var tickText = kit.axisFormat(d.format, Math.max(Math.abs(scale.min), Math.abs(scale.max)), scale.step);
    var tickWidth = Math.max.apply(null, scale.ticks.map(function (t) { return kit.measure(tickText(t), 12); }));
    var showValues = !!d.show_values;
    var margin = { top: showValues && mode !== 'stacked100' ? 24 : 10, right: Math.max(8, targetRoom(target, d.format)), bottom: 26, left: Math.ceil(tickWidth) + 12 };
    var plotW = Math.max(40, width - margin.left - margin.right);
    // A second line under the bars when a category name does not fit its band.
    if (!isDate) {
      var roomPerName = plotW / xs.length - 6;
      if (xs.some(function (name) { return kit.measure(String(name), 12) > roomPerName; })) { margin.bottom += 14; }
    }
    var plotH = Math.max(40, height - margin.top - margin.bottom);
    function yAt(value) { return margin.top + (1 - (value - scale.min) / (scale.max - scale.min)) * plotH; }
    var zeroY = yAt(0);

    // ---- bands: one per category; the bar (or group of bars) is centred in its band
    var band = plotW / xs.length;
    var perBand = mode === 'grouped' ? series.length : 1;
    var inner = perBand > 1 ? (showValues ? 4 : 2) : 0;
    var gap = Math.min(BAR_GAP, Math.max(2, band * 0.3));
    // Bars get a little wider when values are written on them, so the numbers have room.
    var maxBar = mode === 'grouped' ? (showValues ? 34 : 24) : (showValues && stacked ? 56 : 40);
    var barW = Math.max(2, Math.min(maxBar, (band - gap - inner * (perBand - 1)) / perBand));
    var groupW = barW * perBand + inner * (perBand - 1);
    function bandLeft(index) { return margin.left + band * index; }
    function groupLeft(index) { return bandLeft(index) + (band - groupW) / 2; }

    var root = svg('svg', {
      'class': 'chart-svg', width: width, height: height, viewBox: '0 0 ' + width + ' ' + height,
      role: 'img', tabindex: 0,
      'aria-label': spec.title + ': ' + xs.length + ' עמודות' +
        (series.length > 1 ? ', ' + series.map(function (s) { return s.name; }).join(', ') : '') + '.'
    });
    chart.appendChild(root);

    scale.ticks.forEach(function (tick) {
      var y = Math.round(yAt(tick)) + 0.5;
      root.appendChild(svg('line', { 'class': 'chart-grid', x1: margin.left, x2: margin.left + plotW, y1: y, y2: y }));
      root.appendChild(svg('text', { 'class': 'chart-tick', x: margin.left - 8, y: y, 'text-anchor': 'end', 'dominant-baseline': 'middle', text: tickText(tick) }));
    });

    // ---- category labels. Dates: as many as fit. Names: every bar gets its name, on up to
    // two lines, cut with "…" when it is longer (the full name is in the tooltip).
    var labelY = margin.top + plotH + 18;
    if (isDate) {
      var wanted = kit.measure(formatX(xs[xs.length - 1], 'short'), 12) + 10;
      var step = Math.max(1, Math.ceil(wanted / band));
      for (var i = 0; i < xs.length; i += step) {
        root.appendChild(svg('text', { 'class': 'chart-tick', x: bandLeft(i) + band / 2, y: labelY, 'text-anchor': 'middle', text: formatX(xs[i], 'short') }));
      }
    } else {
      var nameStep = Math.max(1, Math.ceil(26 / band));
      for (var n = 0; n < xs.length; n += nameStep) {
        var name = String(xs[n]);
        var lines = twoLines(name, band * nameStep - 6, 12);
        var nameNode = svg('text', { 'class': 'chart-tick', direction: 'rtl', 'text-anchor': 'middle' });
        lines.forEach(function (line, lineIndex) {
          nameNode.appendChild(svg('tspan', { x: bandLeft(n) + band * nameStep / 2, y: labelY + lineIndex * 14, text: line }));
        });
        if (lines.join(' ') !== name) { nameNode.appendChild(svg('title', { text: name })); }
        root.appendChild(nameNode);
      }
    }

    // ---- bars
    var clipBase = 'clip-' + (container.getAttribute('data-component') || 'chart') + '-';
    var defs = svg('defs');
    root.appendChild(defs);
    var bands = [];
    var valueLabels = [];      // above the bars: [{ index, x, y, text }]
    var innerLabels = [];      // inside stacked segments: [{ x, y, text, slot }]
    var valueFormat = d.format === 'number' ? 'auto' : d.format;
    xs.forEach(function (_, index) {
      var group = svg('g', { 'class': 'chart-band' });
      var left = groupLeft(index);
      if (stacked) {
        var total = 0;
        series.forEach(function (s) { if (isNum(s.values[index]) && s.values[index] > 0) { total += s.values[index]; } });
        if (total > 0) {
          // The whole stack is one pill; the segments are cut out of it, 2px apart.
          var top = yAt(total);
          var stackH = Math.max(2, zeroY - top);
          var clipId = clipBase + index;
          var clip = svg('clipPath', { id: clipId });
          clip.appendChild(pill(null, left, zeroY - stackH, barW, stackH));
          defs.appendChild(clip);
          var segments = svg('g', { 'class': 'chart-stack', 'clip-path': 'url(#' + clipId + ')' });
          var capR = Math.min(barW, stackH) / 2;
          // Width of the pill at height y (narrower inside the round caps).
          var roomAt = function (y) {
            var depth = Math.min(y - top, zeroY - y);
            if (depth >= capR) { return barW; }
            if (depth <= 0) { return 0; }
            return 2 * Math.sqrt(capR * capR - (capR - depth) * (capR - depth));
          };
          var running = 0;
          series.forEach(function (s) {
            var value = s.values[index];
            if (!isNum(value) || value <= 0) { return; }
            var y0 = yAt(running);
            var y1 = yAt(running + value);
            var segH = y0 - y1;
            var cut = running > 0 && segH >= 4 ? 2 : 0;
            segments.appendChild(svg('rect', { 'class': 'chart-bar fill-s' + kit.slotOf(s.slot), x: left, y: y1, width: barW, height: Math.max(0.5, segH - cut) }));
            if (showValues && segH >= 15) {
              var segText = mode === 'stacked100' ? fmt.percent(value, 0) : fmt.format(value, valueFormat);
              // The stack is a pill, so its two end segments are narrower near the round caps:
              // the label takes the first spot (middle, then towards the flat edge) where
              // its whole box is inside the shape, and is left out when there is none.
              var segWidth = kit.measure(segText, 11, 600) + 6;
              var spots = [(y0 + y1) / 2 - cut / 2, y0 - cut - 9, y1 + 9];
              for (var at = 0; at < spots.length; at++) {
                var spot = spots[at];
                if (spot - 7 < y1 || spot + 7 > y0 - cut) { continue; }
                if (target && Math.abs(spot - yAt(target.value)) < 9) { continue; }   // under the target line
                if (segWidth <= Math.min(roomAt(spot - 7), roomAt(spot + 7))) {
                  innerLabels.push({ x: left + barW / 2, y: spot, text: segText, slot: kit.slotOf(s.slot) });
                  break;
                }
              }
            }
            running += value;
          });
          group.appendChild(segments);
          if (showValues && mode === 'stacked') {
            valueLabels.push({ index: index, x: left + barW / 2, y: clearOfTarget(zeroY - stackH - 6, target, yAt), text: fmt.format(total, valueFormat) });
          }
        }
      } else {
        series.forEach(function (s, k) {
          var value = s.values[index];
          if (!isNum(value)) { return; }
          var x = left + k * (barW + inner);
          var y = yAt(value);
          var barH = Math.max(value === 0 ? 0 : 2, Math.abs(zeroY - y));
          var barTop = value >= 0 ? zeroY - barH : zeroY;
          group.appendChild(pill('chart-bar' + (value < 0 ? ' chart-bar--down' : '') + ' fill-s' + kit.slotOf(s.slot), x, barTop, barW, barH));
          if (showValues) {
            valueLabels.push({ index: index, x: x + barW / 2, y: clearOfTarget(value >= 0 ? barTop - 6 : barTop + barH + 14, target, yAt, value < 0), text: fmt.format(value, valueFormat) });
          }
        });
      }
      root.appendChild(group);
      bands.push(group);
    });

    // Values inside the stacked segments (already limited to the segments with room).
    innerLabels.forEach(function (item) {
      root.appendChild(svg('text', { 'class': 'chart-value on-s' + item.slot, x: item.x, y: item.y, 'text-anchor': 'middle', 'dominant-baseline': 'central', text: item.text }));
    });
    // Values above the bars: every bar when they all fit, otherwise every 2nd, 3rd ...
    // category, so the labels never touch. The tooltip always has every value.
    if (valueLabels.length) {
      for (var every = 1; every <= 6; every++) {
        var trial = kit.labelLayer(svg('g'), width);
        var chosen = valueLabels.filter(function (item) { return (xs.length - 1 - item.index) % every === 0; });
        if (chosen.every(function (item) { return trial.place(item.x, item.y, item.text); })) {
          var layer = kit.labelLayer(root, width);
          chosen.forEach(function (item) { layer.place(item.x, item.y, item.text, { force: true }); });
          break;
        }
      }
    }

    // The target line goes over the bars, so it reads across the whole chart.
    drawTarget(root, target, d.format, yAt, margin.left, plotW);

    // ---- hover / keyboard: the whole band is the target, the tooltip lists its values
    var interaction = bandInteraction(root, bands, xs.length, function (index, event) {
      kit.tooltip.show(event, { title: formatX(xs[index]), rows: barTooltipRows(d, series, index, mode) });
    }, true);
    xs.forEach(function (_, index) {
      var hit = svg('rect', { 'class': 'chart-hit', 'data-no-export': '', x: bandLeft(index), y: margin.top, width: band, height: plotH });
      hit.addEventListener('pointermove', function (e) { interaction.show(index, e); });
      hit.addEventListener('pointerleave', interaction.hide);
      root.appendChild(hit);
    });
  }

  Dash.register('bar', function (container, spec) { drawVerticalBars(container, spec, 'single'); });
  Dash.register('grouped_bar', function (container, spec) { drawVerticalBars(container, spec, 'grouped'); });
  Dash.register('stacked_bar', function (container, spec) { drawVerticalBars(container, spec, 'stacked'); });
  Dash.register('stacked_bar_100', function (container, spec) { drawVerticalBars(container, spec, 'stacked100'); });

  // --------------------------------------------------------------------
  // Horizontal bars: a ranking. Name on the left, bar, value at the end of the bar.
  // (Charts do not mirror, so bars grow to the right even on a Hebrew page.)
  // --------------------------------------------------------------------
  Dash.register('horizontal_bar', function (container, spec) {
    var d = spec.data;
    var names = d.x || [];
    var s = (d.series || [])[0];
    container.textContent = '';
    if (!s || !names.length || !barValues([s]).length) { Dash.emptyState(container); return; }
    var values = s.values;
    var numbers = barValues([s]);
    var showValues = d.show_values !== false;
    var formatValue = function (v) { return fmt.format(v, d.format === 'number' ? 'auto' : d.format); };

    var chart = el('div', { 'class': 'bi-chart', dir: 'ltr' });
    container.appendChild(chart);

    var width = Math.max(240, Math.floor(container.clientWidth));
    var barH = 16;
    var rowH = barH + BAR_GAP;
    var axisH = showValues ? 0 : 24;
    var height = names.length * rowH + 4 + axisH;
    var labelW = Math.min(Math.max(width * 0.42, 80), 220,
      Math.ceil(Math.max.apply(null, names.map(function (n) { return kit.measure(n, 13); }))) + 2);
    var valueW = showValues
      ? Math.ceil(Math.max.apply(null, values.map(function (v) { return isNum(v) ? kit.measure(formatValue(v), 11, 600) : 0; }))) + 10
      : 12;
    var plotLeft = labelW + 10;
    var plotW = Math.max(40, width - plotLeft - valueW);
    var low = Math.min(0, Math.min.apply(null, numbers));
    var high = Math.max(0, Math.max.apply(null, numbers));
    var scale = showValues
      ? { min: low, max: high === low ? low + 1 : high, ticks: [] }
      : kit.niceScale(low, high, plotW < 260 ? 2 : 4);
    function xAt(value) { return plotLeft + (value - scale.min) / (scale.max - scale.min) * plotW; }
    var zeroX = xAt(0);

    var root = svg('svg', {
      'class': 'chart-svg', width: width, height: height, viewBox: '0 0 ' + width + ' ' + height,
      role: 'img', tabindex: 0, 'aria-label': spec.title + ': ' + names.length + ' שורות, ' + s.name + '.'
    });
    chart.appendChild(root);

    if (!showValues) {
      var tickText = kit.axisFormat(d.format, Math.max(Math.abs(scale.min), Math.abs(scale.max)), scale.step);
      scale.ticks.forEach(function (tick) {
        var x = Math.round(xAt(tick)) + 0.5;
        root.appendChild(svg('line', { 'class': 'chart-grid', x1: x, x2: x, y1: 0, y2: height - axisH }));
        root.appendChild(svg('text', { 'class': 'chart-tick', x: x, y: height - 6, 'text-anchor': 'middle', text: tickText(tick) }));
      });
    }

    var bands = [];
    names.forEach(function (name, index) {
      var group = svg('g', { 'class': 'chart-band' });
      var top = 2 + index * rowH + BAR_GAP / 2 - 2;
      var middle = top + barH / 2;
      var shown = kit.fitText(name, labelW, 13);
      // direction rtl + anchor "start" pins the Hebrew name's right edge next to the bar.
      var labelNode = svg('text', { 'class': 'chart-label', x: labelW, y: middle, direction: 'rtl', 'text-anchor': 'start', 'dominant-baseline': 'central', text: shown });
      if (shown !== name) { labelNode.appendChild(svg('title', { text: name })); }
      group.appendChild(labelNode);
      var value = values[index];
      if (isNum(value)) {
        var barW = Math.max(value === 0 ? 0 : 2, Math.abs(xAt(value) - zeroX));
        var barLeft = value >= 0 ? zeroX : zeroX - barW;
        group.appendChild(pill('chart-bar chart-bar--h' + (value < 0 ? ' chart-bar--left' : '') + ' fill-s1', barLeft, top, barW, barH));
        if (showValues) {
          group.appendChild(svg('text', { 'class': 'chart-value', x: Math.max(zeroX, barLeft + barW) + 6, y: middle, 'text-anchor': 'start', 'dominant-baseline': 'central', text: formatValue(value) }));
        }
      } else if (showValues) {
        group.appendChild(svg('text', { 'class': 'chart-tick', x: zeroX + 2, y: middle, 'text-anchor': 'start', 'dominant-baseline': 'central', text: fmt.missing }));
      }
      root.appendChild(group);
      bands.push(group);
    });

    var interaction = bandInteraction(root, bands, names.length, function (index, event) {
      var value = values[index];
      var rows = [{ label: s.name, value: isNum(value) ? fmt.format(value, d.format) : fmt.missing }];
      if (s.shares && isNum(s.shares[index])) { rows.push({ label: 'חלק מהסך הכול', value: fmt.percent(s.shares[index]) }); }
      kit.tooltip.show(event, { title: names[index], rows: rows });
    }, false);
    names.forEach(function (_, index) {
      var hit = svg('rect', { 'class': 'chart-hit', 'data-no-export': '', x: 0, y: 2 + index * rowH, width: width, height: rowH });
      hit.addEventListener('pointermove', function (e) { interaction.show(index, e); });
      hit.addEventListener('pointerleave', interaction.hide);
      root.appendChild(hit);
    });
  });
})();
