/* ==========================================================================
   Water backdrop (DashboardBuilder(backdrop="water")).

   Soft light ripples, like sunlight on the floor of a pool, behind the dashboard's
   frame. Its colours are the --backdrop-base and --backdrop-light tokens
   (dashboard.css), so it follows the palette and the theme. Nothing is fetched: the
   whole effect is the code below.

   Built to stay light and never to take the page down:
   * WebGL, drawn at a third of the window's size (and never more than about 0.3
     megapixels) and stretched by the browser, which also softens it. One small shader,
     24 frames a second, on the low-power graphics chip where there is a choice.
   * No drawing while the tab is hidden, while printing, or inside an <iframe>
     (embedded dashboards and the portal keep the flat colour).
   * If frames come late, it draws at a lower resolution; if they stay late, it stops
     moving and keeps one still frame.
   * If the graphics context is lost (driver reset, too many contexts) it stops and
     waits for the browser to restore it. Any error removes the canvas: the page keeps
     the flat --backdrop-base colour, which is also what shows without WebGL.
   * It stands still for viewers whose system asks for reduced motion.
   ========================================================================== */
(function () {
  'use strict';
  var body = document.body;
  var root = document.documentElement;
  if (!body || body.getAttribute('data-backdrop') !== 'water') { return; }
  var embedded = false;
  try { embedded = window.self !== window.top; } catch (e) { embedded = true; }
  if (embedded) { return; }

  var FPS_INTERVAL = 1000 / 24;
  var SCALES = [3, 4.5, 6];          // window pixels per drawn pixel, from sharp to cheap
  var MAX_PIXELS = 320000;           // cap for very large screens
  var SPEED = 0.35;

  var VERTEX = 'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}';
  var FRAGMENT = [
    'precision mediump float;',
    'uniform vec2 res;uniform float t;uniform vec3 base;uniform vec3 light;',
    'void main(){',
    '  vec2 uv=gl_FragCoord.xy/res.y*2.2;',
    // a slow, non-repeating drift so the pattern never shows a visible tile
    '  uv+=0.35*vec2(sin(uv.y*1.7+t*0.21)+0.6*sin(uv.y*0.63-t*0.13),cos(uv.x*1.3-t*0.17)+0.6*cos(uv.x*0.71+t*0.11));',
    '  vec2 p=uv*4.5-250.0, q=p; float c=1.0; float k=0.005;',
    '  for(int n=0;n<5;n++){',
    '    float tt=t*(1.0-3.5/float(n+1));',
    '    q=p+vec2(cos(tt-q.x)+sin(tt+q.y),sin(tt-q.y)+cos(tt+q.x));',
    '    c+=1.0/length(vec2(p.x/(sin(q.x+tt)/k),p.y/(cos(q.y+tt)/k)));',
    '  }',
    '  c/=5.0; c=1.17-pow(c,1.4);',
    '  float v=clamp(pow(abs(c),8.0),0.0,1.0);',
    '  gl_FragColor=vec4(mix(base,light,v),1.0);',
    '}'
  ].join('\n');

  var canvas = document.createElement('canvas');
  canvas.className = 'bi-backdrop';
  canvas.setAttribute('aria-hidden', 'true');

  var gl = null;
  var uniforms = null;
  var colours = null;
  var scaleIndex = 0;
  var still = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  var printing = false;
  var lost = false;
  var dead = false;
  var frameId = 0;
  var started = now();
  var lastDraw = -Infinity;
  var lateFrames = 0;
  var checkedFrames = 0;

  function now() { return (window.performance && performance.now) ? performance.now() : Date.now(); }

  /** Give up for good: remove the canvas, the flat colour stays. */
  function stop() {
    dead = true;
    if (frameId) { window.cancelAnimationFrame(frameId); frameId = 0; }
    if (canvas.parentNode) { canvas.parentNode.removeChild(canvas); }
    body.classList.remove('has-backdrop');
  }

  function setup() {
    gl = null;
    try {
      gl = canvas.getContext('webgl', {
        antialias: false, alpha: false, depth: false, stencil: false,
        preserveDrawingBuffer: true, powerPreference: 'low-power', failIfMajorPerformanceCaveat: true
      });
    } catch (e) { gl = null; }
    if (!gl) { return false; }
    function compile(type, source) {
      var shader = gl.createShader(type);
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      return shader;
    }
    var program = gl.createProgram();
    gl.attachShader(program, compile(gl.VERTEX_SHADER, VERTEX));
    gl.attachShader(program, compile(gl.FRAGMENT_SHADER, FRAGMENT));
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) { return false; }
    gl.useProgram(program);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    var position = gl.getAttribLocation(program, 'p');
    gl.enableVertexAttribArray(position);
    gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
    uniforms = {};
    ['res', 't', 'base', 'light'].forEach(function (name) { uniforms[name] = gl.getUniformLocation(program, name); });
    return true;
  }

  // ---- colours: the two tokens, read through the browser (they are color-mix() values)
  var probe = null;
  function tokenRgb(name) {
    var swatch = document.createElement('span');
    swatch.style.cssText = 'position:absolute;width:0;height:0;color:var(' + name + ')';
    body.appendChild(swatch);
    var css = window.getComputedStyle(swatch).color;
    body.removeChild(swatch);
    if (!probe) { probe = document.createElement('canvas').getContext('2d'); }
    probe.clearRect(0, 0, 1, 1);
    probe.fillStyle = '#000';
    probe.fillStyle = css;
    probe.fillRect(0, 0, 1, 1);
    var d = probe.getImageData(0, 0, 1, 1).data;
    return [d[0] / 255, d[1] / 255, d[2] / 255];
  }
  function readColours() { colours = { base: tokenRgb('--backdrop-base'), light: tokenRgb('--backdrop-light') }; }

  function resize() {
    if (!gl) { return; }
    var scale = SCALES[scaleIndex];
    var w = Math.max(1, Math.round(window.innerWidth / scale));
    var h = Math.max(1, Math.round(window.innerHeight / scale));
    if (w * h > MAX_PIXELS) { var shrink = Math.sqrt(MAX_PIXELS / (w * h)); w = Math.round(w * shrink); h = Math.round(h * shrink); }
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    gl.viewport(0, 0, w, h);
  }

  function draw(time) {
    if (dead || lost || !gl) { return; }
    try {
      gl.uniform2f(uniforms.res, canvas.width, canvas.height);
      gl.uniform1f(uniforms.t, 10 + (still ? 0 : (time - started) / 1000 * SPEED));
      gl.uniform3fv(uniforms.base, colours.base);
      gl.uniform3fv(uniforms.light, colours.light);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    } catch (e) { stop(); }
    lastDraw = time;
  }

  function running() { return !dead && !lost && !still && !printing && !document.hidden; }

  /** Late frames mean the computer is busy: draw less, and in the end stand still. */
  function watchPace(time) {
    if (lastDraw === -Infinity) { return; }
    var gap = time - lastDraw;
    if (gap > 1000) { return; }                     // back from a hidden tab or a pause: not a slow frame
    checkedFrames += 1;
    if (gap > FPS_INTERVAL * 2.5) { lateFrames += 1; }
    if (checkedFrames < 48) { return; }
    if (lateFrames > 16) {
      if (scaleIndex < SCALES.length - 1) { scaleIndex += 1; resize(); }
      else { still = true; }
    }
    checkedFrames = 0;
    lateFrames = 0;
  }

  function loop(time) {
    frameId = 0;
    if (!running()) { return; }
    if (time - lastDraw >= FPS_INTERVAL) { watchPace(time); draw(time); }
    if (running()) { frameId = window.requestAnimationFrame(loop); }
  }
  function start() {
    if (!frameId && running() && typeof window.requestAnimationFrame === 'function') {
      lastDraw = -Infinity;
      frameId = window.requestAnimationFrame(loop);
    }
  }

  if (!setup()) { return; }
  body.insertBefore(canvas, body.firstChild);
  body.classList.add('has-backdrop');
  try { readColours(); } catch (e) { stop(); return; }
  resize();
  draw(now());
  start();

  var resizeTimer = 0;
  window.addEventListener('resize', function () {
    window.clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(function () { if (dead) { return; } resize(); draw(now()); }, 150);
  });
  document.addEventListener('visibilitychange', start);
  window.addEventListener('beforeprint', function () { printing = true; });
  window.addEventListener('afterprint', function () { printing = false; start(); });

  // The graphics driver can take the context away (a reset, too many open contexts).
  canvas.addEventListener('webglcontextlost', function (event) {
    event.preventDefault();                          // ask the browser to give it back
    lost = true;
    if (frameId) { window.cancelAnimationFrame(frameId); frameId = 0; }
  });
  canvas.addEventListener('webglcontextrestored', function () {
    lost = false;
    if (!setup()) { stop(); return; }
    resize();
    draw(now());
    start();
  });

  // The theme switch changes the tokens: read them again.
  if (window.MutationObserver) {
    new MutationObserver(function () {
      if (dead) { return; }
      try { readColours(); } catch (e) { stop(); return; }
      draw(now());
    }).observe(root, { attributes: true, attributeFilter: ['data-theme', 'data-palette'] });
  }
})();
