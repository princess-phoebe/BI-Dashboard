/* ==========================================================================
   Chart kit: shared building blocks for all chart renderers.
   Inlined after core.js. Adds `Dash.kit`:

     tooltip.show(event, {title, rows}) / tooltip.hide()
     niceScale(min, max, count)       rounded axis ticks
     measure(text, size, weight)      text width in pixels
     fitText(text, maxWidth, size)    truncate with an ellipsis so it fits
     legend(items)                    HTML legend for two or more series
     pill(cls, x, y, w, h)            a bar with fully rounded ends
     twoLines(text, maxWidth, size)   wrap a name onto at most two lines
     bandInteraction(...)             hover + keyboard for charts made of bands
     axisFormat(format, max)          value formatter for axis ticks
     toast(message)                   short confirmation message

   and the two card buttons every chart gets:
     copy as image (PNG to the clipboard)  +  download the data as Excel (.xlsx)
   Both work fully in the browser: no server, no libraries.
   ========================================================================== */
(function () {
  'use strict';

  var Dash = window.Dash;
  var el = Dash.el;
  var svg = Dash.svg;
  var fmt = Dash.fmt;
  var SVG_NS = 'http://www.w3.org/2000/svg';

  function cssVar(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }

  /** Categorical slot 1-5 (the design system's fixed order). */
  function slotOf(slot) { return ((Number(slot || 1) - 1) % 5 + 5) % 5 + 1; }

  // ---------------------------------------------------------------- toast
  var toastNode = null;
  var toastTimer = null;

  function toast(message) {
    if (!toastNode) {
      toastNode = el('div', { 'class': 'bi-toast', role: 'status', 'aria-live': 'polite' });
      document.body.appendChild(toastNode);
    }
    toastNode.textContent = message;
    toastNode.classList.add('is-visible');
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () { toastNode.classList.remove('is-visible'); }, 2600);
  }

  // -------------------------------------------------------------- tooltip
  var tipNode = null;

  var tooltip = {
    /**
     * content: { title, rows: [{ label, value, slot }], note }
     * Values lead (strong), labels follow; all text goes through textContent.
     */
    show: function (event, content) {
      if (!tipNode) {
        tipNode = el('div', { 'class': 'bi-tooltip', role: 'tooltip' });
        document.body.appendChild(tipNode);
      }
      tipNode.textContent = '';
      if (content.title) { tipNode.appendChild(el('div', { 'class': 'bi-tooltip__title', text: content.title })); }
      (content.rows || []).forEach(function (row) {
        tipNode.appendChild(el('div', { 'class': 'bi-tooltip__row' }, [
          row.slot ? el('span', { 'class': 'bi-tooltip__key bg-s' + slotOf(row.slot) }) : null,
          el('span', { 'class': 'bi-tooltip__label', text: row.label }),
          el('bdi', { 'class': 'bi-tooltip__value', text: row.value })
        ]));
      });
      if (content.note) { tipNode.appendChild(el('div', { 'class': 'bi-tooltip__note', text: content.note })); }
      tipNode.classList.add('is-visible');
      tooltip.move(event);
    },
    move: function (event) {
      if (!tipNode || !event) { return; }
      var pad = 14;
      var box = tipNode.getBoundingClientRect();
      var x = event.clientX + pad;
      var y = event.clientY + pad;
      if (x + box.width > window.innerWidth - 8) { x = event.clientX - box.width - pad; }
      if (y + box.height > window.innerHeight - 8) { y = event.clientY - box.height - pad; }
      tipNode.style.left = Math.max(8, x) + 'px';
      tipNode.style.top = Math.max(8, y) + 'px';
    },
    hide: function () { if (tipNode) { tipNode.classList.remove('is-visible'); } }
  };
  window.addEventListener('scroll', tooltip.hide, { passive: true });

  // --------------------------------------------------------------- scales
  /** Rounded axis: returns { min, max, step, ticks } covering [min, max]. */
  function niceScale(min, max, count) {
    if (!isFinite(min) || !isFinite(max)) { min = 0; max = 1; }
    if (min === max) {
      if (min === 0) { max = 1; }
      else if (min > 0) { min = 0; }
      else { max = 0; }
    }
    var span = max - min;
    var rough = span / Math.max(1, count || 5);
    var power = Math.pow(10, Math.floor(Math.log(rough) / Math.LN10));
    var unit = rough / power;
    var step = (unit <= 1 ? 1 : unit <= 2 ? 2 : unit <= 2.5 ? 2.5 : unit <= 5 ? 5 : 10) * power;
    var lo = Math.floor(min / step + 1e-9) * step;
    var hi = Math.ceil(max / step - 1e-9) * step;
    var ticks = [];
    for (var v = lo; v <= hi + step * 1e-6; v += step) { ticks.push(Math.abs(v) < step * 1e-9 ? 0 : Number(v.toPrecision(12))); }
    return { min: lo, max: hi, step: step, ticks: ticks };
  }

  /** Formatter for axis ticks: compact once the axis reaches 10,000; one style per axis. */
  function axisFormat(format, maxAbs, step) {
    if (format === 'percent') {
      var pctDecimals = step != null && step % 1 !== 0 ? 1 : 0;
      return function (v) { return fmt.percent(v, pctDecimals); };
    }
    if (maxAbs >= 10000) { return fmt.compact; }
    var decimals = step != null && step % 1 !== 0 ? (step * 10 % 1 !== 0 ? 2 : 1) : 0;
    return function (v) { return fmt.number(v, decimals); };
  }

  // ---------------------------------------------------------- text sizing
  var measureCtx = null;

  // Text is measured in the font the charts are drawn in. That font is set on the
  // dashboard's root element (.bi-app), not on <body>, so it has to be read from there.
  var fontRoot = document.querySelector('.bi-app') || document.body;
  function fontFamily() { return getComputedStyle(fontRoot).fontFamily; }

  // Exported images are drawn outside the page, where generic font names can resolve
  // differently, so the export names concrete fallbacks after Heebo.
  var EXPORT_FONT = 'Heebo, "Arial Hebrew", "Segoe UI", Arial, sans-serif';

  function measure(text, size, weight) {
    if (!measureCtx) { measureCtx = document.createElement('canvas').getContext('2d'); }
    measureCtx.font = (weight || 400) + ' ' + (size || 12) + 'px ' + fontFamily();
    // A small allowance covers rounding differences between canvas and SVG text.
    return measureCtx.measureText(String(text)).width * 1.02;
  }

  /** Truncate with "…" until the text fits maxWidth. The full text belongs in a tooltip. */
  function fitText(text, maxWidth, size, weight) {
    text = String(text == null ? '' : text);
    if (measure(text, size, weight) <= maxWidth) { return text; }
    var lo = 0;
    var hi = text.length;
    while (lo < hi) {
      var mid = Math.ceil((lo + hi) / 2);
      if (measure(text.slice(0, mid).trim() + '…', size, weight) <= maxWidth) { lo = mid; }
      else { hi = mid - 1; }
    }
    return lo > 0 ? text.slice(0, lo).trim() + '…' : '…';
  }

  // ---------------------------------------------------------- shared marks
  /** A pill: fully rounded ends (limited by the shorter side). */
  function pill(className, x, y, width, height) {
    var radius = Math.min(width, height) / 2;
    return svg('rect', { 'class': className, x: x, y: y, width: Math.max(0, width), height: Math.max(0, height), rx: radius, ry: radius });
  }

  /** Break a name into at most two lines that fit maxWidth; the rest is cut with "…". */
  function twoLines(text, maxWidth, size) {
    if (measure(text, size) <= maxWidth) { return [text]; }
    var words = text.split(/\s+/);
    var first = '';
    var used = 0;
    while (used < words.length) {
      var candidate = first ? first + ' ' + words[used] : words[used];
      if (measure(candidate, size) > maxWidth) { break; }
      first = candidate;
      used += 1;
    }
    if (!first) { return [fitText(text, maxWidth, size)]; }
    return [first, fitText(words.slice(used).join(' '), maxWidth, size)];
  }

  /** Hover and keyboard for charts made of bands (one per category). */
  function bandInteraction(root, bands, count, showTooltip, vertical) {
    var active = -1;
    function nodesOf(index) { return Array.isArray(bands[index]) ? bands[index] : [bands[index]]; }
    function mark(index, on) { nodesOf(index).forEach(function (node) { node.classList.toggle('is-active', on); }); }
    function show(index, event) {
      if (active !== index) {
        if (active !== -1) { mark(active, false); }
        active = index;
        mark(index, true);
        root.classList.add('has-active');
      }
      if (!event) {
        var box = nodesOf(index)[0].getBoundingClientRect();
        event = { clientX: box.left + box.width / 2, clientY: box.top };
      }
      showTooltip(index, event);
    }
    function hide() {
      if (active !== -1) { mark(active, false); }
      active = -1;
      root.classList.remove('has-active');
      tooltip.hide();
    }
    root.addEventListener('keydown', function (e) {
      var forward = vertical ? 'ArrowRight' : 'ArrowDown';
      var back = vertical ? 'ArrowLeft' : 'ArrowUp';
      if (e.key !== forward && e.key !== back) { return; }
      e.preventDefault();
      var next = active === -1 ? 0 : active + (e.key === forward ? 1 : -1);
      show(Math.min(count - 1, Math.max(0, next)));
    });
    root.addEventListener('focus', function () { if (root.matches(':focus-visible')) { show(0); } });
    root.addEventListener('blur', hide);
    return { show: show, hide: hide };
  }

  /**
   * Value labels that never sit on top of each other.
   * place(x, y, text, options) draws the label centred on x (baseline y) only when its
   * box is free; it returns true when the label was drawn. options: { className, force }.
   */
  function labelLayer(root, width) {
    var taken = [];
    var layer = svg('g', { 'class': 'chart-values' });
    root.appendChild(layer);
    function free(box) {
      if (box.x0 < 0 || box.x1 > width) { return false; }
      return !taken.some(function (other) { return box.x0 < other.x1 + 3 && box.x1 > other.x0 - 3 && box.y0 < other.y1 && box.y1 > other.y0; });
    }
    return {
      fits: function (x, y, text) {
        var half = measure(text, 11, 600) / 2;
        return free({ x0: x - half, x1: x + half, y0: y - 11, y1: y + 3 });
      },
      place: function (x, y, text, options) {
        options = options || {};
        var half = measure(text, 11, 600) / 2;
        var box = { x0: x - half, x1: x + half, y0: y - 11, y1: y + 3 };
        if (!options.force && !free(box)) { return false; }
        taken.push(box);
        layer.appendChild(svg('text', { 'class': 'chart-value' + (options.className ? ' ' + options.className : ''), x: x, y: y, 'text-anchor': 'middle', text: text }));
        return true;
      },
      reserve: function (x0, y0, x1, y1) { taken.push({ x0: x0, x1: x1, y0: y0, y1: y1 }); }
    };
  }

  // --------------------------------------------------------------- legend
  /**
   * Legend for two or more series: 14px round swatches, in series order.
   * Charts and their legends do not mirror, so the legend is laid out left to right.
   * items: [{ label, slot }]  (or { label, key: 'css-class' } for a swatch outside the five slots)
   */
  function legend(items) {
    var node = el('div', { 'class': 'bi-legend', dir: 'ltr' });
    items.forEach(function (item) {
      node.appendChild(el('span', { 'class': 'bi-legend__item', title: item.label }, [
        el('span', { 'class': 'bi-legend__key ' + (item.key || 'bg-s' + slotOf(item.slot)) }),
        el('span', { 'class': 'bi-legend__label', dir: 'auto', text: item.label })
      ]));
    });
    return node;
  }

  // ====================================================================
  // Copy as image
  // ====================================================================
  var STYLE_PROPS = [
    'fill', 'fill-opacity', 'stroke', 'stroke-width', 'stroke-opacity', 'stroke-linecap',
    'stroke-linejoin', 'stroke-dasharray', 'opacity', 'font-family', 'font-size', 'font-weight',
    'font-variant-numeric', 'text-anchor', 'dominant-baseline', 'direction', 'unicode-bidi', 'visibility', 'display'
  ];

  /** Copy computed styles onto a detached SVG clone, so it looks the same outside the page. */
  function inlineStyles(source, clone) {
    var computed = getComputedStyle(source);
    var style = '';
    STYLE_PROPS.forEach(function (prop) {
      style += prop + ':' + (prop === 'font-family' ? EXPORT_FONT : computed.getPropertyValue(prop)) + ';';
    });
    clone.setAttribute('style', style);
    clone.removeAttribute('class');
    for (var i = 0; i < source.children.length; i++) { inlineStyles(source.children[i], clone.children[i]); }
  }

  // Extra room on both sides of the exported chart, so a label is never cut off when
  // the image is drawn with a slightly wider font than the one measured on the page.
  var EXPORT_BLEED = 12;

  /** The embedded font rules, so the exported chart is drawn in the same typeface. */
  function embeddedFontCss() {
    var node = document.getElementById('bi-font');
    return node ? node.textContent : '';
  }

  function svgToImage(svgNode) {
    var box = svgNode.getBoundingClientRect();
    var clone = svgNode.cloneNode(true);
    inlineStyles(svgNode, clone);
    Array.prototype.slice.call(clone.querySelectorAll('[data-no-export]')).forEach(function (n) { n.parentNode.removeChild(n); });
    var width = box.width + EXPORT_BLEED * 2;
    clone.setAttribute('xmlns', SVG_NS);
    clone.setAttribute('width', width);
    clone.setAttribute('height', box.height);
    clone.setAttribute('viewBox', (-EXPORT_BLEED) + ' 0 ' + width + ' ' + box.height);
    var fontCss = embeddedFontCss();
    if (fontCss) {
      var style = document.createElementNS(SVG_NS, 'style');
      style.textContent = fontCss;
      clone.insertBefore(style, clone.firstChild);
    }
    var source = new XMLSerializer().serializeToString(clone);
    var url = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(source);
    function load() {
      return new Promise(function (resolve, reject) {
        var image = new Image();
        image.onload = function () { resolve(image); };
        image.onerror = function () { reject(new Error('The chart could not be converted to an image')); };
        image.src = url;
      });
    }
    function pack(image) { return { image: image, width: box.width, height: box.height, bleed: EXPORT_BLEED }; }
    if (!fontCss) { return load().then(pack); }
    // An image decodes its embedded font in the background: the first load warms it up,
    // the second one is drawn with the font in place.
    return load().then(function (first) {
      var ready = first.decode ? first.decode().catch(function () {}) : Promise.resolve();
      return ready.then(function () { return new Promise(function (resolve) { window.setTimeout(resolve, 60); }); });
    }).then(load).then(pack);
  }

  function wrapLines(ctx, text, maxWidth) {
    var words = String(text).split(/\s+/);
    var lines = [];
    var line = '';
    words.forEach(function (word) {
      var candidate = line ? line + ' ' + word : word;
      if (line && ctx.measureText(candidate).width > maxWidth) { lines.push(line); line = word; }
      else { line = candidate; }
    });
    if (line) { lines.push(line); }
    return lines;
  }

  /**
   * Compose title + subtitle + legend + chart into one PNG, sized for slides (2x).
   * Returns a Promise of a Blob.
   */
  function cardToPng(card) {
    var chartSvg = card.querySelector('svg.chart-svg');
    if (!chartSvg) { return Promise.reject(new Error('No chart to export')); }
    return svgToImage(chartSvg).then(function (chart) {
      var scale = 2;
      var pad = 20;
      var width = Math.round(chart.width) + pad * 2;
      var family = EXPORT_FONT;
      var ink = cssVar('--ink');
      var ink2 = cssVar('--ink-muted');
      var titleNode = card.querySelector('.bi-card__title');
      var subtitleNode = card.querySelector('.bi-card__sub');
      var legendItems = Array.prototype.slice.call(card.querySelectorAll('.bi-legend__item'));

      var canvas = document.createElement('canvas');
      var ctx = canvas.getContext('2d');

      // First pass: measure the header so the canvas can be sized.
      ctx.font = '500 17px ' + family;
      // A card with a toggle: the picture says which version it shows.
      var viewNode = card.querySelector('.bi-switch__btn[aria-pressed="true"]');
      var titleText = (titleNode ? titleNode.textContent : '') + (titleNode && viewNode ? ' · ' : '') + (viewNode ? viewNode.textContent : '');
      var titleLines = titleText ? wrapLines(ctx, titleText, width - pad * 2) : [];
      ctx.font = '400 12px ' + family;
      var subtitleLines = subtitleNode ? wrapLines(ctx, subtitleNode.textContent, width - pad * 2) : [];
      var legendRows = [[]];
      var cursor = 0;
      legendItems.forEach(function (item) {
        var label = item.textContent;
        ctx.font = '400 13px ' + family;
        var itemWidth = 14 + 8 + ctx.measureText(label).width + 20;
        if (cursor + itemWidth > width - pad * 2 && legendRows[legendRows.length - 1].length) { legendRows.push([]); cursor = 0; }
        legendRows[legendRows.length - 1].push({ label: label, width: itemWidth, node: item });
        cursor += itemWidth;
      });
      if (!legendItems.length) { legendRows = []; }

      var headerHeight = titleLines.length * 24 + subtitleLines.length * 16 + (titleLines.length || subtitleLines.length ? 14 : 0);
      var legendHeight = legendRows.length * 22 + (legendRows.length ? 6 : 0);
      var height = pad + headerHeight + legendHeight + Math.round(chart.height) + pad;

      canvas.width = width * scale;
      canvas.height = height * scale;
      ctx.scale(scale, scale);
      ctx.fillStyle = cssVar('--surface') || '#ffffff';
      ctx.fillRect(0, 0, width, height);

      // Hebrew header: right-aligned, right-to-left.
      ctx.direction = 'rtl';
      ctx.textAlign = 'right';
      ctx.textBaseline = 'alphabetic';
      var y = pad;
      ctx.fillStyle = ink;
      ctx.font = '500 17px ' + family;
      titleLines.forEach(function (line) { y += 24; ctx.fillText(line, width - pad, y - 6); });
      ctx.fillStyle = ink2;
      ctx.font = '400 12px ' + family;
      subtitleLines.forEach(function (line) { y += 16; ctx.fillText(line, width - pad, y - 4); });
      if (titleLines.length || subtitleLines.length) { y += 14; }

      // Legend: left to right, like the chart itself.
      ctx.textAlign = 'left';
      ctx.font = '400 13px ' + family;
      legendRows.forEach(function (row) {
        var x = pad;
        row.forEach(function (item) {
          var key = item.node.querySelector('.bi-legend__key');
          ctx.fillStyle = getComputedStyle(key).backgroundColor;
          ctx.beginPath();
          ctx.arc(x + 7, y + 10, 7, 0, Math.PI * 2);
          ctx.fill();
          ctx.fillStyle = ink;
          ctx.fillText(item.label, x + 22, y + 15);
          x += item.width;
        });
        y += 22;
      });
      if (legendRows.length) { y += 6; }

      ctx.drawImage(chart.image, pad - chart.bleed, y, chart.width + chart.bleed * 2, chart.height);
      return new Promise(function (resolve, reject) {
        canvas.toBlob(function (blob) { blob ? resolve(blob) : reject(new Error('PNG encoding failed')); }, 'image/png');
      });
    });
  }

  function safeFileName(name, fallback) {
    var cleaned = String(name || '').replace(/[\\/:*?"<>|\u0000-\u001f]+/g, ' ').replace(/\s+/g, ' ').trim();
    return (cleaned || fallback || 'chart').slice(0, 80);
  }

  function downloadBlob(blob, fileName) {
    var url = URL.createObjectURL(blob);
    var link = el('a', { href: url, download: fileName });
    link.style.display = 'none';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    window.setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
  }

  function copyCardImage(card, title) {
    var png = cardToPng(card);
    var canCopy = navigator.clipboard && typeof navigator.clipboard.write === 'function' && typeof window.ClipboardItem === 'function';
    var copied = canCopy
      // Handing the clipboard a promise keeps the click's permission while the image is drawn.
      ? navigator.clipboard.write([new window.ClipboardItem({ 'image/png': png })])
      : Promise.reject(new Error('Clipboard images are not available here'));
    return copied.then(function () {
      toast('התמונה הועתקה, ואפשר להדביק אותה במצגת.');
    }).catch(function () {
      // Blocked (for example by the hosting iframe): fall back to a file download.
      return png.then(function (blob) {
        downloadBlob(blob, safeFileName(title, 'chart') + '.png');
        toast('ההעתקה נחסמה בדפדפן, ולכן התמונה הורדה כקובץ.');
      }).catch(function (err) {
        console.error(err);
        toast('לא ניתן היה ליצור תמונה מהגרף.');
      });
    });
  }

  // ====================================================================
  // Excel (.xlsx) export
  // An .xlsx file is a ZIP archive of a few XML files. This writes both by hand.
  // ====================================================================
  var crcTable = null;

  function crc32(bytes) {
    if (!crcTable) {
      crcTable = [];
      for (var n = 0; n < 256; n++) {
        var c = n;
        for (var k = 0; k < 8; k++) { c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; }
        crcTable[n] = c >>> 0;
      }
    }
    var crc = 0xFFFFFFFF;
    for (var i = 0; i < bytes.length; i++) { crc = crcTable[(crc ^ bytes[i]) & 0xFF] ^ (crc >>> 8); }
    return (crc ^ 0xFFFFFFFF) >>> 0;
  }

  /** Build an uncompressed ZIP archive. files: [{ name, text }] */
  function zipStore(files) {
    var encoder = new TextEncoder();
    var chunks = [];
    var central = [];
    var offset = 0;
    var now = new Date();
    var dosTime = (now.getHours() << 11) | (now.getMinutes() << 5) | (now.getSeconds() >> 1);
    var dosDate = ((now.getFullYear() - 1980) << 9) | ((now.getMonth() + 1) << 5) | now.getDate();

    files.forEach(function (file) {
      var name = encoder.encode(file.name);
      var data = encoder.encode(file.text);
      var crc = crc32(data);

      var local = new DataView(new ArrayBuffer(30));
      local.setUint32(0, 0x04034b50, true);
      local.setUint16(4, 20, true);
      local.setUint16(6, 0x0800, true);      // file names are UTF-8
      local.setUint16(8, 0, true);           // stored (no compression)
      local.setUint16(10, dosTime, true);
      local.setUint16(12, dosDate, true);
      local.setUint32(14, crc, true);
      local.setUint32(18, data.length, true);
      local.setUint32(22, data.length, true);
      local.setUint16(26, name.length, true);
      local.setUint16(28, 0, true);
      chunks.push(new Uint8Array(local.buffer), name, data);

      var entry = new DataView(new ArrayBuffer(46));
      entry.setUint32(0, 0x02014b50, true);
      entry.setUint16(4, 20, true);
      entry.setUint16(6, 20, true);
      entry.setUint16(8, 0x0800, true);
      entry.setUint16(10, 0, true);
      entry.setUint16(12, dosTime, true);
      entry.setUint16(14, dosDate, true);
      entry.setUint32(16, crc, true);
      entry.setUint32(20, data.length, true);
      entry.setUint32(24, data.length, true);
      entry.setUint16(28, name.length, true);
      entry.setUint32(42, offset, true);
      central.push(new Uint8Array(entry.buffer), name);

      offset += 30 + name.length + data.length;
    });

    var centralSize = central.reduce(function (sum, part) { return sum + part.length; }, 0);
    var end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true);
    end.setUint16(8, files.length, true);
    end.setUint16(10, files.length, true);
    end.setUint32(12, centralSize, true);
    end.setUint32(16, offset, true);

    return new Blob(chunks.concat(central, [new Uint8Array(end.buffer)]), {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    });
  }

  function xmlEscape(value) {
    return String(value)
      .replace(/[^\u0009\u000A\u000D -퟿-�\uD800-\uDFFF]/g, '')
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function columnName(index) {
    var name = '';
    for (var n = index + 1; n > 0; n = Math.floor((n - 1) / 26)) { name = String.fromCharCode(65 + (n - 1) % 26) + name; }
    return name;
  }

  function excelDateSerial(value) {
    var m = /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2})(?::(\d{2}))?)?/.exec(String(value));
    if (!m) { return null; }
    var days = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])) / 86400000 + 25569;
    var seconds = Number(m[4] || 0) * 3600 + Number(m[5] || 0) * 60 + Number(m[6] || 0);
    return days + seconds / 86400;
  }

  // Cell style ids (see the cellXfs list in stylesXml): header, whole number, decimal, percent, date.
  var XF = { header: 1, integer: 2, decimal: 3, percent: 4, date: 5 };

  function cellXml(ref, value, type) {
    if (value == null || value === '') { return ''; }
    if (type === 'date') {
      var serial = excelDateSerial(value);
      if (serial != null) { return '<c r="' + ref + '" s="' + XF.date + '"><v>' + serial + '</v></c>'; }
    }
    if (typeof value === 'number' && isFinite(value)) {
      var style = type === 'percent' ? XF.percent : (value % 1 === 0 ? XF.integer : XF.decimal);
      return '<c r="' + ref + '" s="' + style + '"><v>' + value + '</v></c>';
    }
    return '<c r="' + ref + '" t="inlineStr"><is><t xml:space="preserve">' + xmlEscape(value) + '</t></is></c>';
  }

  /**
   * table: { sheet, columns: [{ label, type: 'text' | 'number' | 'percent' | 'date' }], rows: [[...]] }
   * The sheet is right-to-left, the header row is bold and frozen, numbers stay numbers
   * and dates are real Excel dates.
   */
  function buildXlsx(table) {
    var columns = table.columns || [];
    var rows = table.rows || [];
    var widths = columns.map(function (column) { return String(column.label).length; });

    var sheetRows = '<row r="1">' + columns.map(function (column, c) {
      return '<c r="' + columnName(c) + '1" t="inlineStr" s="' + XF.header + '"><is><t xml:space="preserve">' + xmlEscape(column.label) + '</t></is></c>';
    }).join('') + '</row>';

    rows.forEach(function (row, r) {
      sheetRows += '<row r="' + (r + 2) + '">' + columns.map(function (column, c) {
        var value = row[c];
        var shown = column.type === 'date' ? 10 : String(value == null ? '' : value).length;
        if (shown > widths[c]) { widths[c] = shown; }
        return cellXml(columnName(c) + (r + 2), value, column.type);
      }).join('') + '</row>';
    });

    var cols = '<cols>' + widths.map(function (width, c) {
      return '<col min="' + (c + 1) + '" max="' + (c + 1) + '" width="' + Math.min(60, Math.max(10, width + 4)) + '" customWidth="1"/>';
    }).join('') + '</cols>';

    var sheetName = xmlEscape(String(table.sheet || 'נתונים').replace(/[\[\]:*?\/\\]/g, ' ').slice(0, 31) || 'נתונים');
    var head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
    var main = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main';
    var rel = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
    var pkg = 'http://schemas.openxmlformats.org/package/2006';

    var stylesXml = head + '<styleSheet xmlns="' + main + '">' +
      '<numFmts count="3"><numFmt numFmtId="164" formatCode="#,##0.0#"/>' +
      '<numFmt numFmtId="165" formatCode="0.0&quot;%&quot;"/><numFmt numFmtId="166" formatCode="dd/mm/yyyy"/></numFmts>' +
      '<fonts count="2"><font><sz val="11"/><name val="Arial"/></font><font><b/><sz val="11"/><name val="Arial"/></font></fonts>' +
      '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>' +
      '<fill><patternFill patternType="solid"><fgColor rgb="FFE8F3EC"/><bgColor indexed="64"/></patternFill></fill></fills>' +
      '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>' +
      '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>' +
      '<cellXfs count="6">' +
      '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>' +
      '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>' +
      '<xf numFmtId="3" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>' +
      '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>' +
      '<xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>' +
      '<xf numFmtId="166" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>' +
      '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>';

    var sheetXml = head + '<worksheet xmlns="' + main + '">' +
      '<sheetViews><sheetView rightToLeft="1" workbookViewId="0">' +
      '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>' +
      cols + '<sheetData>' + sheetRows + '</sheetData></worksheet>';

    return zipStore([
      { name: '[Content_Types].xml', text: head + '<Types xmlns="' + pkg + '/content-types">' +
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
          '<Default Extension="xml" ContentType="application/xml"/>' +
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' +
          '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' +
          '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>' +
          '</Types>' },
      { name: '_rels/.rels', text: head + '<Relationships xmlns="' + pkg + '/relationships">' +
          '<Relationship Id="rId1" Type="' + rel + '/officeDocument" Target="xl/workbook.xml"/></Relationships>' },
      { name: 'xl/workbook.xml', text: head + '<workbook xmlns="' + main + '" xmlns:r="' + rel + '">' +
          '<sheets><sheet name="' + sheetName + '" sheetId="1" r:id="rId1"/></sheets></workbook>' },
      { name: 'xl/_rels/workbook.xml.rels', text: head + '<Relationships xmlns="' + pkg + '/relationships">' +
          '<Relationship Id="rId1" Type="' + rel + '/worksheet" Target="worksheets/sheet1.xml"/>' +
          '<Relationship Id="rId2" Type="' + rel + '/styles" Target="styles.xml"/></Relationships>' },
      { name: 'xl/styles.xml', text: stylesXml },
      { name: 'xl/worksheets/sheet1.xml', text: sheetXml }
    ]);
  }

  function downloadExcel(table, title) {
    try {
      downloadBlob(buildXlsx(table), safeFileName(table.filename || title, 'data') + '.xlsx');
      toast('קובץ ה-Excel הורד.');
    } catch (err) {
      console.error(err);
      toast('לא ניתן היה ליצור קובץ Excel.');
    }
  }

  // ====================================================================
  // Card buttons
  // ====================================================================
  // Lucide icons (24x24): "copy" and "download".
  var ICONS = {
    copy: [['rect', { width: 14, height: 14, x: 8, y: 8, rx: 2, ry: 2 }],
           ['path', { d: 'M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2' }]],
    excel: [['path', { d: 'M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4' }],
            ['path', { d: 'm7 10 5 5 5-5' }], ['path', { d: 'M12 15V3' }]]
  };

  function actionButton(icon, label, onClick) {
    var button = el('button', { 'class': 'bi-card-action', type: 'button', title: label, 'aria-label': label });
    button.appendChild(svg('svg', { 'class': 'bi-ico', viewBox: '0 0 24 24', 'aria-hidden': 'true' },
      ICONS[icon].map(function (shape) { return svg(shape[0], shape[1]); })));
    button.addEventListener('click', onClick);
    return button;
  }

  /**
   * Called by core.js after every component render. The card buttons are added once and
   * then shown or hidden to fit what is drawn (a card with a toggle changes its content):
   * "copy as image" needs a chart, "Excel" needs a table behind the component.
   */
  Dash.afterRender = function (container, spec) {
    var card = container.closest('.bi-card');
    var actions = card ? card.querySelector('.bi-card__actions') : null;
    if (!actions) { return; }
    var hasChart = !!container.querySelector('svg.chart-svg');
    var hasTable = !!(spec.export && spec.export.columns && spec.export.columns.length);
    if (!actions._buttons) {
      if (!hasChart && !hasTable && spec.kind !== 'switch') { return; }
      actions._buttons = {
        copy: actionButton('copy', 'העתקה כתמונה', function () { copyCardImage(card, spec.exportTitle || spec.title); }),
        excel: actionButton('excel', 'הורדה ל-Excel', function () { downloadExcel(spec.export, spec.exportTitle || spec.title); })
      };
      actions.appendChild(actions._buttons.copy);
      actions.appendChild(actions._buttons.excel);
    }
    actions._buttons.copy.hidden = !hasChart;
    actions._buttons.excel.hidden = !hasTable;
  };

  Dash.kit = {
    cssVar: cssVar,
    slotOf: slotOf,
    toast: toast,
    tooltip: tooltip,
    niceScale: niceScale,
    axisFormat: axisFormat,
    measure: measure,
    fitText: fitText,
    legend: legend,
    pill: pill,
    twoLines: twoLines,
    bandInteraction: bandInteraction,
    labelLayer: labelLayer,
    cardToPng: cardToPng,
    buildXlsx: buildXlsx,
    downloadBlob: downloadBlob
  };
})();
