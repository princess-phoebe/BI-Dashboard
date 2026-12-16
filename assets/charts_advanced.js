/* ==========================================================================
   Advanced chart renderers (inlined after charts_basic.js by layout.py).

   One simple SVG drawing function per chart type:
     pie        - donut / pie with its legend
     funnel     - conversion funnel
     funnel_compare - two funnels (an earlier and a later period) with the change
     waterfall  - running total of increases and decreases
     heatmap    - cohort table coloured by value
     treemap    - rectangles sized by value
     box        - box plot (median, quartiles, whiskers, outliers)
     ab_test    - A/B experiment card (verdict, change, interval, the two rates)

   Everything numeric (shares, conversion, running totals) is computed in Python;
   the functions here only draw. Charts do not mirror: they are laid out left to
   right, and Hebrew labels inside them are set right-to-left.
   ========================================================================== */
(function () {
  'use strict';

  var Dash = window.Dash;
  var el = Dash.el;
  var svg = Dash.svg;
  var fmt = Dash.fmt;
  var kit = Dash.kit;

  function isNum(v) { return typeof v === 'number' && isFinite(v); }
  function display(value, format) { return fmt.format(value, format === 'number' ? 'auto' : format); }

  /** A text whose left edge sits at x, for Hebrew or Latin content alike. */
  function leftText(className, x, y, text) {
    // With direction rtl, the "end" of the text is its left edge.
    return svg('text', { 'class': className, x: x, y: y, direction: 'rtl', 'text-anchor': 'end', 'dominant-baseline': 'central', text: text });
  }

  /** A text whose right edge sits at x. */
  function rightText(className, x, y, text) {
    return svg('text', { 'class': className, x: x, y: y, direction: 'rtl', 'text-anchor': 'start', 'dominant-baseline': 'central', text: text });
  }

  function chartRoot(container, width, height, label) {
    var chart = el('div', { 'class': 'bi-chart', dir: 'ltr' });
    container.appendChild(chart);
    var root = svg('svg', {
      'class': 'chart-svg', width: width, height: height, viewBox: '0 0 ' + width + ' ' + height,
      role: 'img', tabindex: 0, 'aria-label': label
    });
    chart.appendChild(root);
    return { chart: chart, root: root };
  }

  function addHit(root, interaction, index, x, y, width, height) {
    var hit = svg('rect', { 'class': 'chart-hit', 'data-no-export': '', x: x, y: y, width: width, height: height });
    hit.addEventListener('pointermove', function (e) { interaction.show(index, e); });
    hit.addEventListener('pointerleave', interaction.hide);
    root.appendChild(hit);
  }

  // ====================================================================
  // Pie / donut
  // A slice with a breakdown (data.details) opens it on click; a back button returns.
  // ====================================================================
  function point(cx, cy, radius, angle) {
    return (cx + radius * Math.cos(angle)).toFixed(2) + ' ' + (cy + radius * Math.sin(angle)).toFixed(2);
  }

  /** Path of one slice between two angles (radians, clockwise from 12 o'clock). */
  function slicePath(cx, cy, outer, inner, from, to) {
    var a0 = from - Math.PI / 2;
    var a1 = to - Math.PI / 2;
    var large = to - from > Math.PI ? 1 : 0;
    if (inner <= 0) {
      return 'M' + cx + ' ' + cy + 'L' + point(cx, cy, outer, a0) +
        'A' + outer + ' ' + outer + ' 0 ' + large + ' 1 ' + point(cx, cy, outer, a1) + 'Z';
    }
    return 'M' + point(cx, cy, outer, a0) +
      'A' + outer + ' ' + outer + ' 0 ' + large + ' 1 ' + point(cx, cy, outer, a1) +
      'L' + point(cx, cy, inner, a1) +
      'A' + inner + ' ' + inner + ' 0 ' + large + ' 0 ' + point(cx, cy, inner, a0) + 'Z';
  }

  /** Lightest step of a drill-down level: the smallest slice keeps 30% of its parent's colour. */
  var DRILL_MIN_OPACITY = 0.3;

  function backButton(label, onClick) {
    // Lucide "arrow-right": in a right-to-left page, back points to the right.
    var icon = svg('svg', { 'class': 'bi-ico', viewBox: '0 0 24 24', 'aria-hidden': 'true' },
      [svg('path', { d: 'M5 12h14' }), svg('path', { d: 'm12 5 7 7-7 7' })]);
    var button = el('button', { 'class': 'chart-back', type: 'button', dir: 'rtl', 'data-no-export': '', title: label, 'aria-label': label }, [icon, el('span', { text: 'חזרה' })]);
    button.addEventListener('click', onClick);
    return button;
  }

  function drawPie(container, spec, focusAfter) {
    var d = spec.data;
    container.textContent = '';
    if (!(d.labels || []).length || !isNum(d.total) || d.total <= 0) { Dash.emptyState(container); return; }

    // The level on screen: the whole (top) or the breakdown of one slice (spec._drill).
    var details = Array.isArray(d.details) ? d.details : null;
    var parent = details && isNum(spec._drill) && details[spec._drill] ? spec._drill : null;
    var level = parent === null ? d : details[parent];
    var labels = level.labels;
    var values = level.values;
    var shares = level.shares;
    var canOpen = function (index) { return parent === null && !!details && !!details[index]; };
    var anyOpen = labels.some(function (_, index) { return canOpen(index); });
    // Top level: the design system's colours in order. Breakdown: the parent's own colour,
    // from full strength down to a light step, so it stays clear whose parts these are.
    var paint = function (node, index) {
      if (parent === null) { node.classList.add('fill-s' + kit.slotOf(index + 1)); return; }
      node.classList.add('fill-s' + kit.slotOf(parent + 1));
      var step = labels.length > 1 ? index / (labels.length - 1) : 0;
      node.setAttribute('fill-opacity', (1 - step * (1 - DRILL_MIN_OPACITY)).toFixed(3));
    };

    var width = Math.max(220, Math.floor(container.clientWidth));
    var rowH = 26;
    var headH = parent === null ? 0 : 36;            // breakdown: its name, and the back button
    var beside = width >= 340;                       // legend beside the ring, otherwise under it
    var size = beside ? Math.min(168, Math.max(120, Math.round(width * 0.42))) : Math.min(168, width - 40);
    var legendH = labels.length * rowH;
    var bodyH = beside ? Math.max(size, legendH) : size + 16 + legendH;
    var height = headH + bodyH;
    var cx = beside ? size / 2 : width / 2;
    var cy = headH + (beside ? bodyH / 2 : size / 2);
    var outer = size / 2;
    var inner = d.donut ? outer * 0.62 : 0;
    var legendX = beside ? size + 28 : 4;
    var legendRight = width - 4;
    var legendTop = headH + (beside ? (bodyH - legendH) / 2 : size + 16);

    var summary = labels.map(function (name, i) { return name + ' ' + fmt.percent(shares[i]); }).join(', ') + '.';
    var parts = chartRoot(container, width, height, parent === null
      ? spec.title + ': ' + summary + (anyOpen ? ' חצים לבחירת פלח, Enter להצגת הפירוט שלו.' : '')
      : spec.title + ', פירוט של ' + d.labels[parent] + ': ' + summary + ' Escape לחזרה.');
    var root = parts.root;

    function open(index) {
      if (!canOpen(index)) { return; }
      kit.tooltip.hide();
      spec._drill = index;
      drawPie(container, spec, true);
    }
    function back() {
      kit.tooltip.hide();
      spec._drill = null;
      drawPie(container, spec, true);
    }

    if (parent !== null) {
      var backNode = backButton('חזרה לתמונה המלאה', back);
      parts.chart.appendChild(backNode);
      var heading = 'פירוט של ' + d.labels[parent];
      root.appendChild(rightText('chart-label chart-label--strong', width - 4, 14, kit.fitText(heading, width - 96, 13, 600)));
    }

    var bands = [];
    var angle = 0;
    labels.forEach(function (name, index) {
      var sweep = values[index] / level.total * Math.PI * 2;
      var slice;
      if (sweep >= Math.PI * 2 - 1e-6) {
        // One slice that is the whole: two half turns, because a full-circle arc cannot be drawn.
        slice = svg('path', { 'class': 'chart-slice chart-band', d: slicePath(cx, cy, outer, inner, 0, Math.PI) + slicePath(cx, cy, outer, inner, Math.PI, Math.PI * 2) });
      } else {
        slice = svg('path', { 'class': 'chart-slice chart-band', d: slicePath(cx, cy, outer, inner, angle, angle + sweep) });
      }
      paint(slice, index);
      if (canOpen(index)) { slice.classList.add('is-clickable'); }
      root.appendChild(slice);
      angle += sweep;

      // Legend row: swatch, name, share.
      var y = legendTop + index * rowH + rowH / 2;
      var shareText = fmt.percent(shares[index]);
      var shareW = kit.measure(shareText, 13, 600);
      var row = svg('g', { 'class': 'chart-band' });
      var swatch = svg('circle', { cx: legendX + 7, cy: y, r: 7 });
      paint(swatch, index);
      row.appendChild(swatch);
      // Optional raw value, in the quiet ink, before the share.
      var valueText = d.show_values ? display(values[index], d.format) : '';
      var valueW = valueText ? kit.measure(valueText, 12) + 10 : 0;
      if (valueText && legendRight - shareW - valueW - (legendX + 22) < 60) { valueText = ''; valueW = 0; }
      if (valueText) {
        row.appendChild(svg('text', { 'class': 'chart-tick', x: legendRight - shareW - 10, y: y, 'text-anchor': 'end', 'dominant-baseline': 'central', text: valueText }));
      }
      var shown = kit.fitText(name, legendRight - shareW - valueW - 12 - (legendX + 22), 13);
      var nameNode = leftText('chart-label', legendX + 22, y, shown);
      if (shown !== name) { nameNode.appendChild(svg('title', { text: name })); }
      row.appendChild(nameNode);
      row.appendChild(svg('text', { 'class': 'chart-value chart-value--lg', x: legendRight, y: y, 'text-anchor': 'end', 'dominant-baseline': 'central', text: shareText }));
      root.appendChild(row);
      bands.push([slice, row]);
    });

    if (d.donut) {
      // In a breakdown the middle names the slice that was opened, with its own total.
      var centerText = parent === null ? d.center_label : kit.fitText(d.labels[parent], inner * 2 - 14, 11);
      root.appendChild(svg('text', { 'class': 'chart-center-value', x: cx, y: cy - 4, 'text-anchor': 'middle', 'dominant-baseline': 'central', text: display(level.total, d.format) }));
      if (centerText) {
        root.appendChild(svg('text', { 'class': 'chart-note', x: cx, y: cy + 16, 'text-anchor': 'middle', 'dominant-baseline': 'central', direction: 'rtl', text: centerText }));
      }
    }

    var current = -1;                                // the slice under the pointer / keyboard
    var interaction = kit.bandInteraction(root, bands, labels.length, function (index, event) {
      current = index;
      var rows = [{ label: d.value_label || '', value: fmt.format(values[index], d.format) }];
      if (parent === null) {
        rows.push({ label: 'חלק מהסך הכול', value: fmt.percent(shares[index]) });
      } else {
        rows.push({ label: 'חלק מתוך ' + d.labels[parent], value: fmt.percent(shares[index]) });
        rows.push({ label: 'חלק מהסך הכול', value: fmt.percent(values[index] / d.total * 100) });
      }
      kit.tooltip.show(event, { title: labels[index], rows: rows, note: canOpen(index) ? 'לחיצה מציגה את הפירוט' : '' });
    }, false);
    bands.forEach(function (pair, index) {
      pair[0].addEventListener('pointermove', function (e) { interaction.show(index, e); });
      pair[0].addEventListener('pointerleave', interaction.hide);
      addHit(root, interaction, index, legendX, legendTop + index * rowH, legendRight - legendX, rowH);
      if (canOpen(index)) {
        var hit = root.lastChild;                    // the legend row's hit area
        hit.classList.add('is-clickable');
        pair[0].addEventListener('click', function () { open(index); });
        hit.addEventListener('click', function () { open(index); });
      }
    });
    root.addEventListener('keydown', function (e) {
      if ((e.key === 'Enter' || e.key === ' ') && current !== -1 && root.classList.contains('has-active') && canOpen(current)) {
        e.preventDefault();
        open(current);
      } else if ((e.key === 'Escape' || e.key === 'Backspace') && parent !== null) {
        e.preventDefault();
        back();
      }
    });

    if (parent === null && anyOpen) {
      container.appendChild(el('p', { 'class': 'chart-hint', text: 'לחיצה על פלח מציגה את הפירוט שלו.' }));
    }
    if (focusAfter) { try { root.focus({ preventScroll: true }); } catch (err) { root.focus(); } }
  }

  // data: { labels, values, shares (percent), total, format, donut, show_values, center_label,
  //         value_label, details?: [{ labels, values, shares, total } | null] (one per slice) }
  Dash.register('pie', function (container, spec) { drawPie(container, spec, false); });

  // ====================================================================
  // Funnel
  // data: { labels, values, of_first, of_previous (percent), format, show_values, value_label }
  // Each stage is a bar; the line between two bars says how many continued.
  // ====================================================================
  Dash.register('funnel', function (container, spec) {
    var d = spec.data;
    var labels = d.labels || [];
    var values = d.values || [];
    var numbers = values.filter(isNum);
    container.textContent = '';
    if (!labels.length || !numbers.length) { Dash.emptyState(container); return; }

    var width = Math.max(240, Math.floor(container.clientWidth));
    var barH = 20;
    var showValues = d.show_values !== false;
    var noteH = showValues ? 22 : 12;                // room between two bars for the "continued" line
    var rowH = barH + noteH;
    var height = labels.length * rowH - noteH + 4;
    var labelW = Math.min(Math.max(width * 0.36, 80), 200,
      Math.ceil(Math.max.apply(null, labels.map(function (name) { return kit.measure(name, 13); }))) + 2);
    var valueW = showValues ? Math.ceil(Math.max.apply(null, values.map(function (v) { return isNum(v) ? kit.measure(display(v, d.format), 11, 600) : 0; }))) + 10 : 2;
    var plotLeft = labelW + 10;
    var plotW = Math.max(40, width - plotLeft - valueW);
    var top = Math.max.apply(null, numbers) || 1;

    var parts = chartRoot(container, width, height, spec.title + ': ' + labels.length + ' שלבים, מ-' + labels[0] + ' עד ' + labels[labels.length - 1] + '.');
    var root = parts.root;

    var bands = [];
    labels.forEach(function (name, index) {
      var y = 2 + index * rowH;
      var middle = y + barH / 2;
      var group = svg('g', { 'class': 'chart-band' });
      var shown = kit.fitText(name, labelW, 13);
      var nameNode = rightText('chart-label', labelW, middle, shown);
      if (shown !== name) { nameNode.appendChild(svg('title', { text: name })); }
      group.appendChild(nameNode);
      var value = values[index];
      if (isNum(value)) {
        var barW = Math.max(value > 0 ? 2 : 0, value / top * plotW);
        group.appendChild(kit.pill('chart-bar chart-bar--h fill-s1', plotLeft, y, barW, barH));
        if (showValues) {
          group.appendChild(svg('text', { 'class': 'chart-value', x: plotLeft + barW + 6, y: middle, 'text-anchor': 'start', 'dominant-baseline': 'central', text: display(value, d.format) }));
        }
      } else {
        group.appendChild(svg('text', { 'class': 'chart-tick', x: plotLeft + 2, y: middle, 'text-anchor': 'start', 'dominant-baseline': 'central', text: fmt.missing }));
      }
      if (showValues && index > 0 && isNum(d.of_previous[index])) {
        group.appendChild(leftText('chart-note', plotLeft + 2, y - noteH / 2, fmt.percent(d.of_previous[index]) + ' המשיכו מהשלב הקודם'));
      }
      root.appendChild(group);
      bands.push(group);
    });

    var interaction = kit.bandInteraction(root, bands, labels.length, function (index, event) {
      var rows = [{ label: d.value_label || '', value: isNum(values[index]) ? fmt.format(values[index], d.format) : fmt.missing }];
      if (index > 0) {
        rows.push({ label: 'מתוך השלב הקודם', value: isNum(d.of_previous[index]) ? fmt.percent(d.of_previous[index]) : fmt.missing });
        rows.push({ label: 'מתוך השלב הראשון', value: isNum(d.of_first[index]) ? fmt.percent(d.of_first[index]) : fmt.missing });
      }
      kit.tooltip.show(event, { title: labels[index], rows: rows });
    }, false);
    labels.forEach(function (_, index) {
      addHit(root, interaction, index, 0, Math.max(0, index * rowH - noteH / 2 + 2), width, rowH);
    });
  });

  // ====================================================================
  // Funnel comparison: the same funnel in two periods.
  // Two bars per stage (previous on top, current below). Between the stages: the
  // share that continued in each period and the change in percentage points.
  // ====================================================================
  var BEFORE_WORD = 'קודם';   // short stand-in for the earlier period's name when room is tight
  var LRM = '\u200E';   // keeps "+2.4" together, sign first, inside a right-to-left label

  /** "+2.4 נק׳" / "-1.3 נק׳": a change between two percentages, in percentage points. */
  function pointsText(v) {
    if (!isNum(v)) { return fmt.missing; }
    var text = fmt.number(Math.abs(v), 1, true);
    var sign = Number(text) === 0 ? '' : (v > 0 ? '+' : '-');
    return LRM + sign + text + ' נק׳';
  }

  function deltaClass(v) {
    if (!isNum(v) || Number(Math.abs(v).toFixed(1)) === 0) { return 'chart-delta'; }
    return 'chart-delta ' + (v > 0 ? 'chart-delta--up' : 'chart-delta--down');
  }

  /** The longest of the given wordings that fits the width (the last one is cut if none does). */
  function firstThatFits(options, maxWidth, size) {
    for (var i = 0; i < options.length; i++) {
      if (kit.measure(options[i], size) <= maxWidth) { return options[i]; }
    }
    return kit.fitText(options[options.length - 1], maxWidth, size);
  }

  Dash.register('funnel_compare', function (container, spec) {
    var d = spec.data;
    var labels = d.labels || [];
    var before = d.periods[0];
    var after = d.periods[1];
    var all = before.values.concat(after.values).filter(isNum);
    container.textContent = '';
    if (!labels.length || !all.length) { Dash.emptyState(container); return; }

    var chart = el('div', { 'class': 'bi-chart', dir: 'ltr' });
    container.appendChild(chart);
    // The legend names the two bar colours, so the period never rests on colour alone.
    chart.appendChild(kit.legend([{ label: before.label, key: 'bg-prev' }, { label: after.label, slot: 1 }]));

    var width = Math.max(240, Math.floor(container.clientWidth));
    var showValues = d.show_values !== false;
    var byShare = d.scale !== 'value';
    var barH = 12;
    var barGap = 3;
    var pairH = barH * 2 + barGap;
    var noteH = showValues ? 26 : 12;                 // room between two stages for the conversion line
    var headH = showValues ? 18 : 0;                  // the heading of the change column
    var rowH = pairH + noteH;
    var hasOverall = showValues && labels.length > 1 && (isNum(d.overall.current) || isNum(d.overall.previous));
    var overallH = hasOverall ? 40 : 0;
    var scaleNote = byShare ? 'אורך כל עמודה: החלק מתוך השלב הראשון באותה תקופה.' : '';
    var scaleH = scaleNote ? 22 : 0;
    var bodyH = labels.length * rowH - noteH;
    var height = headH + bodyH + overallH + scaleH + 4;

    var deltaHead = 'שינוי בהמרה';
    var deltas = d.change.of_previous.concat([d.overall.change]);
    var deltaW = showValues
      ? Math.ceil(Math.max.apply(null, [kit.measure(deltaHead, 11, 600)].concat(deltas.map(function (v) { return kit.measure(pointsText(v), 12, 600); })))) + 14
      : 0;
    var overallLabel = 'המרה כוללת';
    var names = hasOverall ? labels.concat([overallLabel]) : labels;
    var labelW = Math.min(Math.max(width * 0.34, 80), 200,
      Math.ceil(Math.max.apply(null, names.map(function (name) { return kit.measure(name, 13, 600); }))) + 2);
    var valueW = showValues
      ? Math.ceil(Math.max.apply(null, before.values.concat(after.values).map(function (v) { return isNum(v) ? kit.measure(display(v, d.format), 11, 600) : 0; }))) + 10
      : 2;
    var plotLeft = labelW + 10;
    var plotW = Math.max(40, width - plotLeft - valueW - deltaW);
    var noteW = Math.max(40, width - plotLeft - deltaW - 4);
    var top = Math.max.apply(null, all) || 1;

    function barWidth(period, index) {
      var value = period.values[index];
      if (!isNum(value)) { return null; }
      var part = byShare ? (isNum(period.of_first[index]) ? period.of_first[index] / 100 : null) : value / top;
      if (part === null) { return null; }
      return Math.max(value > 0 ? 2 : 0, Math.min(1, part) * plotW);
    }

    var summary = spec.title + ': השוואת משפך בין ' + before.label + ' ל' + after.label + ', ' + labels.length + ' שלבים.';
    if (isNum(d.overall.current) && isNum(d.overall.previous)) {
      summary += ' המרה כוללת ' + fmt.percent(d.overall.current) + ' לעומת ' + fmt.percent(d.overall.previous) + '.';
    }
    var root = svg('svg', {
      'class': 'chart-svg', width: width, height: height, viewBox: '0 0 ' + width + ' ' + height,
      role: 'img', tabindex: 0, 'aria-label': summary
    });
    chart.appendChild(root);
    if (showValues) { root.appendChild(rightText('chart-head', width - 2, 8, deltaHead)); }

    var bands = [];
    labels.forEach(function (name, index) {
      var y = headH + 2 + index * rowH;
      var group = svg('g', { 'class': 'chart-band' });
      var shown = kit.fitText(name, labelW, 13);
      var nameNode = rightText('chart-label', labelW, y + pairH / 2, shown);
      if (shown !== name) { nameNode.appendChild(svg('title', { text: name })); }
      group.appendChild(nameNode);

      [[before, 'fill-prev', y, 'chart-note chart-tick'], [after, 'fill-s1', y + barH + barGap, 'chart-value']].forEach(function (row) {
        var period = row[0];
        var middle = row[2] + barH / 2;
        var barW = barWidth(period, index);
        if (barW === null) {
          group.appendChild(svg('text', { 'class': 'chart-tick', x: plotLeft + 2, y: middle, 'text-anchor': 'start', 'dominant-baseline': 'central', text: fmt.missing }));
          return;
        }
        group.appendChild(kit.pill('chart-bar chart-bar--h ' + row[1], plotLeft, row[2], barW, barH));
        if (showValues) {
          group.appendChild(svg('text', { 'class': row[3], x: plotLeft + barW + 6, y: middle, 'text-anchor': 'start', 'dominant-baseline': 'central', text: display(period.values[index], d.format) }));
        }
      });

      if (showValues && index > 0) {
        var now = after.of_previous[index];
        var then = before.of_previous[index];
        var noteY = y - noteH / 2;
        var nowText = isNum(now) ? fmt.percent(now) : fmt.missing;
        // Without a previous value the line names the current one only.
        var wordings = isNum(then)
          ? [
            'המשיכו מהשלב הקודם: ' + nowText + ' · ' + before.label + ': ' + fmt.percent(then),
            'המשיכו: ' + nowText + ' · ' + before.label + ': ' + fmt.percent(then),
            'המשיכו: ' + nowText + ' · ' + BEFORE_WORD + ': ' + fmt.percent(then),
            nowText + ' · ' + BEFORE_WORD + ': ' + fmt.percent(then),
            nowText
          ]
          : ['המשיכו מהשלב הקודם: ' + nowText, 'המשיכו: ' + nowText, nowText];
        group.appendChild(leftText('chart-note', plotLeft + 2, noteY, firstThatFits(wordings, noteW, 11)));
        group.appendChild(rightText(deltaClass(d.change.of_previous[index]), width - 2, noteY, pointsText(d.change.of_previous[index])));
      }
      root.appendChild(group);
      bands.push(group);
    });

    var footY = headH + bodyH + 4;
    if (hasOverall) {
      root.appendChild(svg('line', { 'class': 'chart-rule', x1: 0, x2: width, y1: footY + 10, y2: footY + 10 }));
      var lineY = footY + 28;
      root.appendChild(rightText('chart-label chart-label--strong', labelW, lineY, kit.fitText(overallLabel, labelW, 13, 600)));
      var bigText = isNum(d.overall.current) ? fmt.percent(d.overall.current) : fmt.missing;
      root.appendChild(svg('text', { 'class': 'chart-value chart-value--lg', x: plotLeft + 2, y: lineY, 'text-anchor': 'start', 'dominant-baseline': 'central', text: bigText }));
      var bigW = Math.ceil(kit.measure(bigText, 13, 600)) + 10;
      if (isNum(d.overall.previous)) {
        var wasText = fmt.percent(d.overall.previous);
        root.appendChild(leftText('chart-note', plotLeft + 2 + bigW, lineY,
          firstThatFits([before.label + ': ' + wasText, BEFORE_WORD + ': ' + wasText, wasText], Math.max(20, noteW - bigW), 11)));
      }
      root.appendChild(rightText(deltaClass(d.overall.change), width - 2, lineY, pointsText(d.overall.change)));
    }
    if (scaleNote) {
      root.appendChild(leftText('chart-note', 0, height - 10, kit.fitText(scaleNote, width, 11)));
    }

    var interaction = kit.bandInteraction(root, bands, labels.length, function (index, event) {
      function shownValue(period) { return isNum(period.values[index]) ? fmt.format(period.values[index], d.format) : fmt.missing; }
      function pair(list) {
        return (isNum(after[list][index]) ? fmt.percent(after[list][index]) : fmt.missing)
          + ' (' + before.label + ': ' + (isNum(before[list][index]) ? fmt.percent(before[list][index]) : fmt.missing) + ')';
      }
      var rows = [
        { label: after.label, value: shownValue(after), slot: 1 },
        { label: before.label, value: shownValue(before) },
        { label: 'שינוי בכמות', value: isNum(d.change.values[index]) ? LRM + fmt.signed(d.change.values[index], 'percent') : fmt.missing }
      ];
      if (index > 0) {
        rows.push({ label: 'מתוך השלב הקודם', value: pair('of_previous') });
        rows.push({ label: 'שינוי בהמרה מהשלב הקודם', value: pointsText(d.change.of_previous[index]) });
        rows.push({ label: 'מתוך השלב הראשון', value: pair('of_first') });
      }
      kit.tooltip.show(event, { title: labels[index], rows: rows });
    }, false);
    labels.forEach(function (_, index) {
      addHit(root, interaction, index, 0, Math.max(0, headH + index * rowH - noteH / 2 + 2), width, rowH);
    });
  });

  // ====================================================================
  // Waterfall
  // data: { steps: [{ label, kind: 'total' | 'up' | 'down', value, start, end }],
  //         format, show_values, height }
  // ====================================================================
  var STEP_STYLE = {
    up: { fill: 'fill-s1', key: 'bg-s1', word: 'עלייה' },
    down: { fill: 'fill-s3', key: 'bg-s3', word: 'ירידה' },
    total: { fill: 'fill-total', key: 'bg-total', word: 'סך הכול' }
  };

  Dash.register('waterfall', function (container, spec) {
    var d = spec.data;
    var steps = d.steps || [];
    container.textContent = '';
    if (!steps.length) { Dash.emptyState(container); return; }

    var chart = el('div', { 'class': 'bi-chart', dir: 'ltr' });
    container.appendChild(chart);
    // The legend names the three bar colours, so the meaning never rests on colour alone.
    var kinds = ['up', 'down', 'total'].filter(function (kind) { return steps.some(function (s) { return s.kind === kind; }); });
    chart.appendChild(kit.legend(kinds.map(function (kind) { return { label: STEP_STYLE[kind].word, key: STEP_STYLE[kind].key }; })));

    var width = Math.max(240, Math.floor(container.clientWidth));
    var height = d.height || 220;
    var low = 0;
    var high = 0;
    steps.forEach(function (s) { low = Math.min(low, s.start, s.end); high = Math.max(high, s.start, s.end); });
    var scale = kit.niceScale(low, high, 4);
    var tickText = kit.axisFormat(d.format, Math.max(Math.abs(scale.min), Math.abs(scale.max)), scale.step);
    var tickWidth = Math.max.apply(null, scale.ticks.map(function (t) { return kit.measure(tickText(t), 12); }));
    var showValues = d.show_values !== false;
    var margin = { top: showValues ? 22 : 10, right: 8, bottom: 26, left: Math.ceil(tickWidth) + 12 };
    var plotW = Math.max(40, width - margin.left - margin.right);
    var band = plotW / steps.length;
    if (steps.some(function (s) { return kit.measure(s.label, 12) > band - 6; })) { margin.bottom += 14; }
    var plotH = Math.max(40, height - margin.top - margin.bottom);
    function yAt(value) { return margin.top + (1 - (value - scale.min) / (scale.max - scale.min)) * plotH; }
    var barW = Math.max(4, Math.min(40, band - Math.min(12, Math.max(2, band * 0.3))));
    function barLeft(index) { return margin.left + band * index + (band - barW) / 2; }

    var root = svg('svg', {
      'class': 'chart-svg', width: width, height: height, viewBox: '0 0 ' + width + ' ' + height,
      role: 'img', tabindex: 0,
      'aria-label': spec.title + ': ' + steps.length + ' שלבים, סך סופי ' + fmt.format(steps[steps.length - 1].end, d.format) + '.'
    });
    chart.appendChild(root);

    scale.ticks.forEach(function (tick) {
      var y = Math.round(yAt(tick)) + 0.5;
      root.appendChild(svg('line', { 'class': 'chart-grid', x1: margin.left, x2: margin.left + plotW, y1: y, y2: y }));
      root.appendChild(svg('text', { 'class': 'chart-tick', x: margin.left - 8, y: y, 'text-anchor': 'end', 'dominant-baseline': 'middle', text: tickText(tick) }));
    });

    var labelFits = steps.every(function (s) {
      var text = s.kind === 'total' ? display(s.value, d.format) : fmt.signed(s.value, d.format === 'number' ? 'auto' : d.format);
      return kit.measure(text, 11, 600) <= band - 2;
    });
    var bands = [];
    steps.forEach(function (s, index) {
      var group = svg('g', { 'class': 'chart-band' });
      var yTop = yAt(Math.max(s.start, s.end));
      var yBottom = yAt(Math.min(s.start, s.end));
      var barH = Math.max(s.start === s.end ? 0 : 2, yBottom - yTop);
      var left = barLeft(index);
      group.appendChild(kit.pill('chart-bar chart-bar--float ' + STEP_STYLE[s.kind].fill, left, yTop, barW, barH));
      // A thin line carries the running total over to the next bar.
      if (index < steps.length - 1) {
        var level = Math.round(yAt(s.end)) + 0.5;
        root.appendChild(svg('line', { 'class': 'chart-connector', x1: left + barW, x2: barLeft(index + 1), y1: level, y2: level }));
      }
      if (showValues && labelFits) {
        var text = s.kind === 'total' ? display(s.value, d.format) : fmt.signed(s.value, d.format === 'number' ? 'auto' : d.format);
        group.appendChild(svg('text', { 'class': 'chart-value', x: left + barW / 2, y: yTop - 6, 'text-anchor': 'middle', text: text }));
      }
      var lines = kit.twoLines(s.label, band - 6, 12);
      var nameNode = svg('text', { 'class': 'chart-tick', direction: 'rtl', 'text-anchor': 'middle' });
      lines.forEach(function (line, lineIndex) {
        nameNode.appendChild(svg('tspan', { x: margin.left + band * index + band / 2, y: margin.top + plotH + 18 + lineIndex * 14, text: line }));
      });
      if (lines.join(' ') !== s.label) { nameNode.appendChild(svg('title', { text: s.label })); }
      group.appendChild(nameNode);
      root.appendChild(group);
      bands.push(group);
    });

    var interaction = kit.bandInteraction(root, bands, steps.length, function (index, event) {
      var s = steps[index];
      var rows = s.kind === 'total'
        ? [{ label: 'סך הכול', value: fmt.format(s.value, d.format) }]
        : [{ label: STEP_STYLE[s.kind].word, value: fmt.signed(s.value, d.format) }, { label: 'סך מצטבר', value: fmt.format(s.end, d.format) }];
      kit.tooltip.show(event, { title: s.label, rows: rows });
    }, true);
    steps.forEach(function (_, index) {
      addHit(root, interaction, index, margin.left + band * index, margin.top, band, plotH);
    });
  });

  // ====================================================================
  // Cohort heatmap
  // data: { cohorts, cohort_type, periods, period_keys, values[row][col], sizes,
  //         format, domain: [low, high], cohort_label, size_label }
  // A cell is a light square with a dark square of the same size on top of it; the
  // opacity of the top one is the value. The colours come from the theme (CSS), so
  // the chart follows a theme change without being drawn again.
  // ====================================================================
  var HEAT_TEXT_FLIP = 0.62;   // above this strength the cell text switches to the light ink

  Dash.register('heatmap', function (container, spec) {
    var d = spec.data;
    var cohorts = d.cohorts || [];
    var periods = d.periods || [];
    container.textContent = '';
    if (!cohorts.length || !periods.length) { Dash.emptyState(container); return; }

    var isDate = d.cohort_type === 'date';
    var cohortText = function (index) { return isDate ? fmt.date(cohorts[index]) : String(cohorts[index]); };
    var low = d.domain[0];
    var high = d.domain[1];
    function strength(value) {
      if (high === low) { return 0.6; }
      return Math.min(1, Math.max(0, (value - low) / (high - low)));
    }

    var width = Math.max(260, Math.floor(container.clientWidth));
    var cohortW = Math.min(180, Math.ceil(Math.max.apply(null, cohorts.map(function (_, i) { return kit.measure(cohortText(i), 12); }).concat([kit.measure(d.cohort_label, 11, 600)]))) + 12);
    var hasSizes = Array.isArray(d.sizes);
    var sizeW = hasSizes ? Math.ceil(Math.max.apply(null, d.sizes.map(function (v) { return isNum(v) ? kit.measure(fmt.number(v), 12) : 0; }).concat([kit.measure(d.size_label, 11, 600)]))) + 14 : 0;
    var gridLeft = cohortW + sizeW;
    // On a narrow card the cells keep a readable width and the table scrolls sideways.
    var cellW = Math.max(30, (width - gridLeft) / periods.length);
    var scrolls = gridLeft + cellW * periods.length > width + 0.5;
    if (scrolls) { width = Math.ceil(gridLeft + cellW * periods.length); }
    var cellH = 26;
    var gap = 2;
    var headH = 24;
    var legendH = 30;
    var height = headH + cohorts.length * cellH + legendH;

    var parts = chartRoot(container, width, height, spec.title + ': ' + cohorts.length + ' שורות, ' + periods.length + ' עמודות.');
    var root = parts.root;
    if (scrolls) {
      parts.chart.classList.add('bi-chart--scroll');
      root.style.width = width + 'px';
    }

    // ---- column headers: the full name when it fits, otherwise only the number
    var fullFits = periods.every(function (name) { return kit.measure(name, 11, 600) <= cellW - 4; });
    root.appendChild(leftText('chart-head', 0, headH / 2 - 2, d.cohort_label));
    if (hasSizes) { root.appendChild(rightText('chart-head', gridLeft - 12, headH / 2 - 2, d.size_label)); }
    var headStep = Math.max(1, Math.ceil(18 / cellW));
    periods.forEach(function (name, col) {
      if (col % headStep) { return; }
      var node = svg('text', { 'class': 'chart-head', x: gridLeft + col * cellW + cellW / 2, y: headH / 2 - 2, 'text-anchor': 'middle', 'dominant-baseline': 'central', direction: 'rtl', text: fullFits ? name : d.period_keys[col] });
      if (!fullFits) { node.appendChild(svg('title', { text: name })); }
      root.appendChild(node);
    });

    // ---- rows
    var showText = d.show_values !== false && cellW >= 34;
    var decimals = cellW >= 46 ? 1 : 0;
    function cellLabel(value) { return d.format === 'percent' ? fmt.percent(value, decimals) : display(value, d.format); }
    var cells = [];
    var info = [];
    cohorts.forEach(function (_, row) {
      var y = headH + row * cellH;
      var middle = y + cellH / 2;
      root.appendChild(leftText('chart-tick', 0, middle, kit.fitText(cohortText(row), cohortW - 6, 12)));
      if (hasSizes && isNum(d.sizes[row])) {
        root.appendChild(svg('text', { 'class': 'chart-tick', x: gridLeft - 12, y: middle, 'text-anchor': 'end', 'dominant-baseline': 'central', text: fmt.number(d.sizes[row]) }));
      }
      periods.forEach(function (_, col) {
        var value = d.values[row][col];
        if (!isNum(value)) { return; }
        var t = strength(value);
        var x = gridLeft + col * cellW;
        var box = { x: x + gap / 2, y: y + gap / 2, width: cellW - gap, height: cellH - gap, rx: 4, ry: 4 };
        var cell = svg('g', { 'class': 'chart-cell' });
        cell.appendChild(svg('rect', Object.assign({ 'class': 'heat-low' }, box)));
        cell.appendChild(svg('rect', Object.assign({ 'class': 'heat-high', opacity: t.toFixed(3) }, box)));
        cell.appendChild(svg('rect', Object.assign({ 'class': 'chart-cell__ring' }, box)));
        if (showText) {
          cell.appendChild(svg('text', { 'class': 'heat-text' + (t > HEAT_TEXT_FLIP ? ' heat-text--strong' : ''), x: x + cellW / 2, y: middle, 'text-anchor': 'middle', 'dominant-baseline': 'central', text: cellLabel(value) }));
        }
        root.appendChild(cell);
        cells.push(cell);
        info.push({ row: row, col: col, value: value });
      });
    });

    // ---- scale legend: five steps from the lowest to the highest value
    var legendY = height - 14;
    var lowText = cellLabel(low);
    var legendX = gridLeft + 2;
    root.appendChild(svg('text', { 'class': 'chart-tick', x: legendX, y: legendY, 'text-anchor': 'start', 'dominant-baseline': 'central', text: lowText }));
    var swatchX = legendX + kit.measure(lowText, 12) + 8;
    [0, 0.25, 0.5, 0.75, 1].forEach(function (t, k) {
      var box = { x: swatchX + k * 20, y: legendY - 6, width: 18, height: 12, rx: 3, ry: 3 };
      root.appendChild(svg('rect', Object.assign({ 'class': 'heat-low' }, box)));
      root.appendChild(svg('rect', Object.assign({ 'class': 'heat-high', opacity: t }, box)));
    });
    root.appendChild(svg('text', { 'class': 'chart-tick', x: swatchX + 5 * 20 + 6, y: legendY, 'text-anchor': 'start', 'dominant-baseline': 'central', text: cellLabel(high) }));

    var interaction = kit.bandInteraction(root, cells, cells.length, function (index, event) {
      var cell = info[index];
      var rows = [{ label: periods[cell.col], value: fmt.format(cell.value, d.format) }];
      if (hasSizes && isNum(d.sizes[cell.row])) { rows.push({ label: d.size_label, value: fmt.number(d.sizes[cell.row]) }); }
      kit.tooltip.show(event, { title: d.cohort_label + ' ' + cohortText(cell.row), rows: rows });
    }, true);
    cells.forEach(function (cell, index) {
      cell.addEventListener('pointermove', function (e) { interaction.show(index, e); });
      cell.addEventListener('pointerleave', interaction.hide);
    });
  });

  // ====================================================================
  // Treemap
  // data: { groups: [{ name, slot, total, items: [{ label, value, share }] }],
  //         grouped, total, format, value_label, height }
  // ====================================================================
  /** Squarified layout: returns one { x, y, w, h } per value (values sorted, largest first). */
  function squarify(values, x, y, w, h) {
    var total = values.reduce(function (a, b) { return a + b; }, 0);
    var rects = [];
    if (!(total > 0) || w <= 0 || h <= 0) { return values.map(function () { return { x: x, y: y, w: 0, h: 0 }; }); }
    var areas = values.map(function (v) { return v / total * w * h; });
    var start = 0;
    function worst(from, to, side) {
      var sum = 0;
      var max = 0;
      var min = Infinity;
      for (var i = from; i < to; i++) { sum += areas[i]; max = Math.max(max, areas[i]); min = Math.min(min, areas[i]); }
      return Math.max(side * side * max / (sum * sum), sum * sum / (side * side * min));
    }
    while (start < areas.length) {
      var side = Math.min(w, h);
      var end = start + 1;
      while (end < areas.length && worst(start, end + 1, side) <= worst(start, end, side)) { end += 1; }
      var rowSum = 0;
      for (var i = start; i < end; i++) { rowSum += areas[i]; }
      var offset = 0;
      if (w >= h) {                      // a column on the left, items stacked in it
        var colW = rowSum / h;
        for (var a = start; a < end; a++) { var itemH = areas[a] / colW; rects.push({ x: x, y: y + offset, w: colW, h: itemH }); offset += itemH; }
        x += colW; w -= colW;
      } else {                           // a row on top, items side by side in it
        var rowH = rowSum / w;
        for (var b = start; b < end; b++) { var itemW = areas[b] / rowH; rects.push({ x: x + offset, y: y, w: itemW, h: rowH }); offset += itemW; }
        y += rowH; h -= rowH;
      }
      start = end;
    }
    return rects;
  }

  Dash.register('treemap', function (container, spec) {
    var d = spec.data;
    var groups = d.groups || [];
    container.textContent = '';
    if (!groups.length || !(d.total > 0)) { Dash.emptyState(container); return; }

    var chart = el('div', { 'class': 'bi-chart', dir: 'ltr' });
    container.appendChild(chart);
    if (d.grouped && groups.length > 1) {
      chart.appendChild(kit.legend(groups.map(function (g) { return { label: g.name, slot: g.slot }; })));
    }
    var width = Math.max(240, Math.floor(container.clientWidth));
    var height = d.height || 260;
    var count = 0;
    groups.forEach(function (g) { count += g.items.length; });
    var root = svg('svg', {
      'class': 'chart-svg', width: width, height: height, viewBox: '0 0 ' + width + ' ' + height,
      role: 'img', tabindex: 0, 'aria-label': spec.title + ': ' + count + ' פריטים, סך הכול ' + fmt.format(d.total, d.format) + '.'
    });
    chart.appendChild(root);

    var tiles = [];
    var info = [];
    var groupRects = squarify(groups.map(function (g) { return g.total; }), 0, 0, width, height);
    groups.forEach(function (g, groupIndex) {
      var area = groupRects[groupIndex];
      var rects = squarify(g.items.map(function (item) { return item.value; }), area.x, area.y, area.w, area.h);
      var slot = kit.slotOf(g.slot);
      g.items.forEach(function (item, itemIndex) {
        var r = rects[itemIndex];
        var w = Math.max(0, r.w - 2);
        var h = Math.max(0, r.h - 2);
        var tile = svg('g', { 'class': 'chart-band' });
        tile.appendChild(svg('rect', { 'class': 'chart-bar chart-bar--float fill-s' + slot, x: r.x + 1, y: r.y + 1, width: w, height: h, rx: Math.min(6, w / 2, h / 2), ry: Math.min(6, w / 2, h / 2) }));
        // Name and value inside the tile, when the tile has room for them.
        if (w >= 46 && h >= 24) {
          tile.appendChild(rightText('tile-text tile-text--name on-s' + slot, r.x + r.w - 9, r.y + 15, kit.fitText(item.label, w - 16, 12, 600)));
          if (d.show_values !== false && h >= 42) {
            tile.appendChild(svg('text', { 'class': 'tile-text on-s' + slot, x: r.x + r.w - 9, y: r.y + 31, 'text-anchor': 'end', 'dominant-baseline': 'central', text: kit.fitText(display(item.value, d.format) + ' · ' + fmt.percent(item.share), w - 16, 11) }));
          }
        }
        root.appendChild(tile);
        tiles.push(tile);
        info.push({ item: item, group: g });
      });
    });

    var interaction = kit.bandInteraction(root, tiles, tiles.length, function (index, event) {
      var entry = info[index];
      var rows = [
        { label: d.value_label || '', value: fmt.format(entry.item.value, d.format), slot: d.grouped ? entry.group.slot : null },
        { label: 'חלק מהסך הכול', value: fmt.percent(entry.item.share) }
      ];
      kit.tooltip.show(event, { title: entry.item.label, rows: rows, note: d.grouped ? entry.group.name : null });
    }, true);
    tiles.forEach(function (tile, index) {
      tile.addEventListener('pointermove', function (e) { interaction.show(index, e); });
      tile.addEventListener('pointerleave', interaction.hide);
    });
  });

  // ====================================================================
  // Box plot
  // data: { labels, boxes: [{ n, min, low, q1, median, q3, high, max, mean, outliers,
  //         outlier_count }], format, value_label, height }
  // The quartiles and whiskers are computed in pandas; this only draws them.
  // ====================================================================
  Dash.register('box', function (container, spec) {
    var d = spec.data;
    var labels = d.labels || [];
    var boxes = d.boxes || [];
    container.textContent = '';
    if (!boxes.length) { Dash.emptyState(container); return; }

    var width = Math.max(240, Math.floor(container.clientWidth));
    var height = d.height || 220;
    var low = Infinity;
    var high = -Infinity;
    boxes.forEach(function (b) {
      low = Math.min(low, b.low, b.outliers.length ? b.outliers[0] : b.low);
      high = Math.max(high, b.high, b.outliers.length ? b.outliers[b.outliers.length - 1] : b.high);
    });
    if (low >= 0 && low < (high - low) * 0.6) { low = 0; }     // start at zero when zero is near anyway
    var scale = kit.niceScale(low, high, 4);
    var tickText = kit.axisFormat(d.format, Math.max(Math.abs(scale.min), Math.abs(scale.max)), scale.step);
    var tickWidth = Math.max.apply(null, scale.ticks.map(function (t) { return kit.measure(tickText(t), 12); }));
    var margin = { top: 10, right: 8, bottom: 26, left: Math.ceil(tickWidth) + 12 };
    var plotW = Math.max(40, width - margin.left - margin.right);
    var band = plotW / boxes.length;
    if (labels.some(function (name) { return kit.measure(name, 12) > band - 6; })) { margin.bottom += 14; }
    var plotH = Math.max(40, height - margin.top - margin.bottom);
    function yAt(value) { return margin.top + (1 - (value - scale.min) / (scale.max - scale.min)) * plotH; }
    var boxW = Math.max(8, Math.min(56, band * 0.5));

    var parts = chartRoot(container, width, height, spec.title + ': ' + labels.map(function (name, i) { return name + ' חציון ' + fmt.format(boxes[i].median, d.format); }).join(', ') + '.');
    var root = parts.root;

    scale.ticks.forEach(function (tick) {
      var y = Math.round(yAt(tick)) + 0.5;
      root.appendChild(svg('line', { 'class': 'chart-grid', x1: margin.left, x2: margin.left + plotW, y1: y, y2: y }));
      root.appendChild(svg('text', { 'class': 'chart-tick', x: margin.left - 8, y: y, 'text-anchor': 'end', 'dominant-baseline': 'middle', text: tickText(tick) }));
    });

    var bands = [];
    boxes.forEach(function (b, index) {
      var cx = margin.left + band * index + band / 2;
      var group = svg('g', { 'class': 'chart-band' });
      var cap = boxW * 0.3;
      // Whiskers: from the box to the furthest value that is not an outlier.
      group.appendChild(svg('line', { 'class': 'box-whisker', x1: cx, x2: cx, y1: yAt(b.high), y2: yAt(b.q3) }));
      group.appendChild(svg('line', { 'class': 'box-whisker', x1: cx, x2: cx, y1: yAt(b.q1), y2: yAt(b.low) }));
      group.appendChild(svg('line', { 'class': 'box-whisker', x1: cx - cap, x2: cx + cap, y1: yAt(b.high), y2: yAt(b.high) }));
      group.appendChild(svg('line', { 'class': 'box-whisker', x1: cx - cap, x2: cx + cap, y1: yAt(b.low), y2: yAt(b.low) }));
      // Box: the middle half of the values, with the median across it.
      var top = yAt(b.q3);
      group.appendChild(svg('rect', { 'class': 'box-body', x: cx - boxW / 2, y: top, width: boxW, height: Math.max(2, yAt(b.q1) - top), rx: 4, ry: 4 }));
      group.appendChild(svg('line', { 'class': 'box-median', x1: cx - boxW / 2, x2: cx + boxW / 2, y1: yAt(b.median), y2: yAt(b.median) }));
      if (d.show_values) {
        var medianText = display(b.median, d.format);
        if (kit.measure(medianText, 11, 600) + 6 <= (band - boxW) / 2) {
          group.appendChild(svg('text', { 'class': 'chart-value', x: cx + boxW / 2 + 5, y: yAt(b.median), 'text-anchor': 'start', 'dominant-baseline': 'central', text: medianText }));
        }
      }
      b.outliers.forEach(function (value) {
        group.appendChild(svg('circle', { 'class': 'box-outlier', cx: cx, cy: yAt(value), r: 3 }));
      });
      var lines = kit.twoLines(labels[index], band - 6, 12);
      var nameNode = svg('text', { 'class': 'chart-tick', direction: 'rtl', 'text-anchor': 'middle' });
      lines.forEach(function (line, lineIndex) {
        nameNode.appendChild(svg('tspan', { x: cx, y: margin.top + plotH + 18 + lineIndex * 14, text: line }));
      });
      if (lines.join(' ') !== labels[index]) { nameNode.appendChild(svg('title', { text: labels[index] })); }
      group.appendChild(nameNode);
      root.appendChild(group);
      bands.push(group);
    });

    var interaction = kit.bandInteraction(root, bands, boxes.length, function (index, event) {
      var b = boxes[index];
      var value = function (v) { return fmt.format(v, d.format); };
      kit.tooltip.show(event, {
        title: labels[index],
        rows: [
          { label: 'שפם עליון', value: value(b.high) },
          { label: 'רבעון עליון', value: value(b.q3) },
          { label: 'חציון', value: value(b.median) },
          { label: 'רבעון תחתון', value: value(b.q1) },
          { label: 'שפם תחתון', value: value(b.low) },
          { label: 'מספר תצפיות', value: fmt.number(b.n) },
          { label: 'חריגים', value: fmt.number(b.outlier_count) }
        ]
      });
    }, true);
    boxes.forEach(function (_, index) {
      addHit(root, interaction, index, margin.left + band * index, margin.top, band, plotH);
    });
  });

  // ====================================================================
  // A/B experiment card
  // data: { metric_label, groups: [{ role, label, users, conversions, rate }, ...],
  //         diff, uplift, interval: [low, high] | null, p_value, confidence,
  //         verdict: better | worse | inconclusive | small, verdict_label, verdict_text }
  // Rates, diff and interval are in percent units; everything was computed in Python.
  // ====================================================================
  var AB_BADGES = {
    better: ['bi-badge--success', [['path', { d: 'M20 6 9 17l-5-5' }]]],
    worse: ['bi-badge--danger', [['path', { d: 'M18 6 6 18' }], ['path', { d: 'm6 6 12 12' }]]],
    inconclusive: ['', [['path', { d: 'M5 12h14' }]]],
    small: ['bi-badge--warning', [['path', { d: 'm21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3' }], ['path', { d: 'M12 9v4' }], ['path', { d: 'M12 17h.01' }]]]
  };

  function ltr(text, className) { return el('bdi', { dir: 'ltr', 'class': className || null, text: text }); }
  function signedNumber(v, decimals) { return (v > 0 ? '+' : '') + fmt.number(v, decimals, true); }

  Dash.register('ab_test', function (container, spec) {
    var d = spec.data;
    container.textContent = '';
    var groups = d.groups || [];
    if (groups.length !== 2) { Dash.emptyState(container); return; }
    var control = groups[0];
    var variant = groups[1];
    var card = el('div', { 'class': 'bi-ab' });

    // ---- the verdict, and the size of the change
    var badge = AB_BADGES[d.verdict] || AB_BADGES.inconclusive;
    var verdict = el('span', { 'class': 'bi-badge bi-ab__verdict ' + badge[0] }, [
      svg('svg', { 'class': 'bi-ico', viewBox: '0 0 24 24', 'aria-hidden': 'true' }, badge[1].map(function (shape) { return svg(shape[0], shape[1]); })),
      d.verdict_label
    ]);
    var headline = el('div', { 'class': 'bi-ab__headline' });
    if (d.verdict !== 'small' && isNum(d.uplift)) {
      headline.appendChild(el('p', { 'class': 'bi-ab__uplift' }, [ltr((d.uplift > 0 ? '+' : '') + fmt.percent(d.uplift))]));
      headline.appendChild(el('p', { 'class': 'bi-ab__caption', text: d.metric_label + ': שינוי יחסי מול ' + control.label }));
    } else {
      headline.appendChild(el('p', { 'class': 'bi-ab__caption', text: d.metric_label }));
    }
    card.appendChild(el('div', { 'class': 'bi-ab__top' }, [headline, verdict]));

    // ---- the two groups: rate, and the counts behind it
    var top = Math.max(control.rate, variant.rate);
    var rows = el('div', { 'class': 'bi-ab__groups' });
    groups.forEach(function (g) {
      var fill = el('span', { 'class': 'bi-ab__fill bi-ab__fill--' + g.role });
      fill.style.width = (top > 0 ? Math.max(1, g.rate / top * 100) : 0).toFixed(2) + '%';
      rows.appendChild(el('div', { 'class': 'bi-ab__name' }, [
        el('span', { 'class': 'bi-ab__label', title: g.label, text: g.label }),
        el('span', { 'class': 'bi-ab__count' }, [ltr(fmt.number(g.conversions)), ' מתוך ', ltr(fmt.number(g.users))])
      ]));
      rows.appendChild(el('div', { 'class': 'bi-ab__bar' }, [fill]));
      rows.appendChild(ltr(fmt.percent(g.rate, g.rate < 10 ? 2 : 1), 'bi-ab__rate'));
    });
    card.appendChild(rows);

    // ---- the difference and its confidence interval, against zero
    var level = fmt.number(d.confidence, 1) + '%';
    if (d.interval && isNum(d.diff)) {
      var low = d.interval[0];
      var high = d.interval[1];
      var from = Math.min(low, 0);
      var to = Math.max(high, 0);
      var pad = (to - from) * 0.12 || 1;
      from -= pad; to += pad;
      var at = function (v) { return ((v - from) / (to - from) * 100).toFixed(2) + '%'; };
      var range = el('span', { 'class': 'bi-ab__range' });
      range.style.left = at(low);
      range.style.width = ((high - low) / (to - from) * 100).toFixed(2) + '%';
      var dot = el('span', { 'class': 'bi-ab__dot' });
      dot.style.left = at(d.diff);
      var zero = el('span', { 'class': 'bi-ab__zero' });
      zero.style.left = at(0);
      var zeroLabel = el('span', { 'class': 'bi-ab__zero-label', text: '0' });
      zeroLabel.style.left = at(0);
      // One decimal, or two when a bound is so close to zero that one would print "0.0".
      var places = [low, high, d.diff].some(function (v) { return v !== 0 && Math.abs(v) < 0.05; }) ? 2 : 1;
      var summary = 'הפרש ' + signedNumber(d.diff, places) + ' נקודות אחוז, רווח סמך ' + level + ': ' + fmt.number(low, places, true) + ' עד ' + fmt.number(high, places, true);
      card.appendChild(el('div', { 'class': 'bi-ab__interval' }, [
        el('p', { 'class': 'bi-ab__diff' }, [
          el('span', { 'class': 'bi-ab__diff-main' }, ['הפרש ', ltr(signedNumber(d.diff, places)), ' נק׳']),
          el('span', { 'class': 'bi-ab__diff-ci' }, ['רווח סמך ' + level + ': ', ltr(fmt.number(low, places, true)), ' עד ', ltr(fmt.number(high, places, true)), ' נק׳'])
        ]),
        el('div', { 'class': 'bi-ab__track', dir: 'ltr', role: 'img', 'aria-label': summary }, [zero, range, dot, zeroLabel])
      ]));
    }

    // ---- what the verdict means, and the test behind it
    var foot = [el('span', { text: d.verdict_text })];
    if (isNum(d.p_value)) {
      // Three decimals, or four when three would hide which side of the threshold p is on.
      var alpha = 1 - d.confidence / 100;
      var pText = d.p_value < 0.001 ? 'p < 0.001' : 'p = ' + d.p_value.toFixed(Math.abs(d.p_value - alpha) < 0.0005 ? 4 : 3);
      foot.push(el('span', { 'class': 'bi-ab__p', title: 'מבחן z דו-צדדי להפרש בין שני שיעורים' }, ['רמת ביטחון ' + level + ' · ', ltr(pText)]));
    }
    card.appendChild(el('p', { 'class': 'bi-ab__foot' }, foot));
    container.appendChild(card);
  }, { resize: false });
})();
