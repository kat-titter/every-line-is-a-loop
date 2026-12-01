"""Interactive figures for count-the-elements.html: plain SVG drawn on the server, updated by small inline
scripts (no libraries, no network). Each renders a complete first frame without JavaScript.

loop_toy:  a three-gene ring; click an arrow to flip it between amplify and brake. The ring is simulated live,
           dx_i/dt = beta f(x_{i-1}) - x_i with f = x^n/(1+x^n) (amplify) or 1/(1+x^n) (brake), beta = 4,
           n = 4, from two starting states. Even brakes: the two starts end in different states (a switch).
           Odd brakes: both keep swinging (a clock).
cruise:    cruise control on a hill of adjustable slope, with and without a running total of the shortfall.
coast:     a coastline measured with rulers of 2 to 64 steps.

Reads: nothing; each figure is computed in code.
Writes: nothing; imported by build_post.py, bio_figures.py and circuit_figures.py, which place the returned HTML.
Run: imported, not run.
"""

from __future__ import annotations

import json
import math

SVG = ''  # the stylesheet gives every svg the page's sans; a presentation attribute here would name a font the page never loads
MINUS = '−'


# ---------------------------------------------------------------- three-gene ring
TOY = {'beta': 4.0, 'n': 4.0, 'hi': 2.5, 'lo': 0.2, 'T': 40.0, 'dt': 0.01}


def starts_for(signs: list[int]) -> list[list[float]]:
    """Two starts, each near one of the two patterns a ring with these signs could hold: X high, and X low.
    Gene g is regulated by gene g-1 with sign signs[g]; a negative ring cannot hold either, and swings."""
    out = []
    for x_high in (True, False):
        hs = [x_high]
        for g in (1, 2):
            hs.append(hs[-1] if signs[g] > 0 else not hs[-1])
        out.append([TOY['hi'] if h else TOY['lo'] for h in hs])
    return out


def simulate_ring(
    signs: list[int], beta: float = TOY['beta'], n: float = TOY['n'], T: float = TOY['T'], dt: float = TOY['dt']
) -> list[list[float]]:
    """Python twin of the page's simulation, used to check what the figure claims."""
    out = []
    for x0 in starts_for(signs):
        x = list(x0)
        tr = []
        for i in range(int(T / dt)):
            prev = [x[2], x[0], x[1]]
            f = [(p**n / (1 + p**n)) if s > 0 else (1 / (1 + p**n)) for p, s in zip(prev, signs)]
            x = [xi + dt * (beta * fi - xi) for xi, fi in zip(x, f)]
            if i % 10 == 0:
                tr.append(x[0])
        out.append(tr)
    return out


def check_ring() -> bool:
    """Even brakes: the two starts end apart and still. Odd brakes: both keep swinging."""
    import itertools

    for signs in itertools.product((1, -1), repeat=3):
        k = signs.count(-1)
        a, b = simulate_ring(list(signs))
        late = lambda tr: tr[len(tr) // 2 :]
        swing = lambda tr: max(late(tr)) - min(late(tr))
        if k % 2 == 0:
            assert swing(a) < 0.01 and swing(b) < 0.01 and abs(a[-1] - b[-1]) > 1.0, (k, a[-1], b[-1])
        else:
            assert swing(a) > 0.5 and swing(b) > 0.5, (k, swing(a), swing(b))
    return True


def loop_toy() -> str:
    """The three-gene ring toy: markup, style and script as one string."""
    check_ring()
    pts = [(165, 58), (240, 178), (90, 178)]
    names = ['TetR', 'LacI', 'cI']  # the repressilator's three repressors
    nodes = ''.join(
        f'<circle cx="{x}" cy="{y}" r="22" fill="var(--paper)" stroke="var(--muted)" stroke-width="1.4"/>'
        f'<text x="{x}" y="{y + 5}" text-anchor="middle" font-size="14" font-weight="600" fill="var(--ink)">{t}</text>'
        for (x, y), t in zip(pts, names)
    )
    arrows = ''
    for i in range(3):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % 3]
        L = math.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        sx, sy, ex, ey = x1 + ux * 25, y1 + uy * 25, x2 - ux * 28, y2 - uy * 28
        mx, my = (sx + ex) / 2, (sy + ey) / 2
        # the shaft and its sign badge first, then the invisible 44 px hit shapes on top (transparent fill still takes pointer events)
        arrows += (
            f'<g class="arr" data-i="{i}" role="button" tabindex="0" aria-label="arrow from {names[i]} to {names[(i + 1) % 3]}">'
            f'<line class="shaft" x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="var(--accent-text)" stroke-width="2.2" marker-end="url(#fx-arrow)"/>'
            f'<circle class="badge" cx="{mx - uy * 18:.1f}" cy="{my + ux * 18:.1f}" r="12" fill="var(--paper)" stroke="var(--accent-text)" stroke-width="1.4"/>'
            f'<text x="{mx - uy * 18:.1f}" y="{my + ux * 18 + 5:.1f}" text-anchor="middle" font-size="14" font-weight="600" fill="var(--accent-text)">+</text>'
            f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="transparent" stroke-width="44"/>'
            f'<circle cx="{mx - uy * 18:.1f}" cy="{my + ux * 18:.1f}" r="22" fill="#fff" fill-opacity="0"/></g>'
        )
    ring = (
        f'<svg id="lt-ring" viewBox="0 0 330 230" role="img" aria-label="A ring of three genes; click an arrow to flip it" {SVG}>{arrows}{nodes}'
        '<text id="lt-verdict" x="165" y="222" text-anchor="middle" font-size="14" font-weight="600" fill="var(--ink)"></text></svg>'
    )
    plot = (
        f'<svg id="lt-plot" viewBox="0 0 330 230" role="img" aria-label="Level of X over time from two starts" {SVG}>'
        '<line x1="44" y1="190" x2="316" y2="190" stroke="var(--muted)" stroke-width="1.4"/><line x1="44" y1="30" x2="44" y2="190" stroke="var(--muted)" stroke-width="1.4"/>'
        '<text x="38" y="36" text-anchor="end" font-size="12.5" fill="var(--muted)">high</text>'
        '<text x="38" y="190" text-anchor="end" font-size="12.5" fill="var(--muted)">low</text>'
        '<text x="316" y="206" text-anchor="end" font-size="12.5" fill="var(--muted)">time</text>'
        '<text x="44" y="18" font-size="12.5" fill="var(--muted)">level of TetR, from two starts</text>'
        '<polyline id="lt-a0" fill="none" stroke="var(--ink)" stroke-width="2.2"/>'
        '<polyline id="lt-a1" fill="none" stroke="var(--ink)" stroke-width="1.4" stroke-dasharray="5 4"/>'
        '<g id="lt-glyph"></g>'
        '<text id="lt-out" x="100" y="226" text-anchor="start" font-size="14" font-weight="600" fill="var(--ink)"></text></svg>'
    )
    js = (
        '''<script>
(function () {
  var P = '''
        + json.dumps(TOY)
        + ''';
  var signs = [1, 1, -1];
  var ring = document.getElementById('lt-ring');
  function starts() {
    var out = [];
    [true, false].forEach(function (xh) {
      var hs = [xh];
      for (var g = 1; g < 3; g++) hs.push(signs[g] > 0 ? hs[g - 1] : !hs[g - 1]);
      out.push(hs.map(function (h) { return h ? P.hi : P.lo; }));
    });
    return out;
  }
  function sim(x0) {
    var x = x0.slice(), tr = [], steps = Math.round(P.T / P.dt);
    for (var i = 0; i < steps; i++) {
      var prev = [x[2], x[0], x[1]], nx = [];
      for (var g = 0; g < 3; g++) {
        var p = Math.pow(prev[g], P.n), f = signs[g] > 0 ? p / (1 + p) : 1 / (1 + p);
        nx.push(x[g] + P.dt * (P.beta * f - x[g]));
      }
      x = nx;
      if (i % 10 === 0) tr.push(x[0]);
    }
    return tr;
  }
  function draw() {
    var k = 0;
    [].forEach.call(ring.querySelectorAll('.arr'), function (g) {
      var s = signs[+g.dataset.i], shaft = g.querySelector('.shaft');
      shaft.setAttribute('marker-end', s > 0 ? 'url(#fx-arrow)' : 'url(#fx-bar)');
      shaft.setAttribute('stroke', s > 0 ? 'var(--accent-text)' : 'var(--accent2-text)');
      g.querySelector('.badge').setAttribute('stroke', s > 0 ? 'var(--accent-text)' : 'var(--accent2-text)');
      g.querySelector('text').setAttribute('fill', s > 0 ? 'var(--accent-text)' : 'var(--accent2-text)');
      g.querySelector('text').textContent = s > 0 ? '+' : '\\u2212';
      g.setAttribute('aria-pressed', String(s < 0));
      if (s < 0) k++;
    });
    document.getElementById('lt-verdict').textContent = k + (k === 1 ? ' brake: ' : ' brakes: ') + (k % 2 ? 'a braking loop' : 'an amplifying loop');
    var top = P.beta, runs = starts().map(sim), late = function (t) { return t.slice(Math.floor(t.length / 2)); };
    runs.forEach(function (tr, r) {
      var pts = tr.map(function (v, i) { return (44 + 272 * i / (tr.length - 1)).toFixed(1) + ',' + (190 - 160 * Math.min(v, top) / top).toFixed(1); }).join(' ');
      document.getElementById('lt-a' + r).setAttribute('points', pts);
    });
    var swing = function (t) { var l = late(t); return Math.max.apply(null, l) - Math.min.apply(null, l); };
    var still = swing(runs[0]) < 0.01 && swing(runs[1]) < 0.01;
    // the verdict in the table's words, with the tile's trace glyph before it
    var word = still ? (Math.abs(runs[0][runs[0].length - 1] - runs[1][runs[1].length - 1]) > 1 ? 'holds two states' : 'settles') : 'ticks';
    document.getElementById('lt-out').textContent = word + {'holds two states': ': a switch', 'settles': ': one state', 'ticks': ': a clock'}[word];
    document.getElementById('lt-glyph').innerHTML = '<path d="' + ElCard.tracePath(word, 60, 212) + '" fill="none" stroke="var(--ink)" stroke-width="1.4" stroke-linecap="round"/>';
  }
  function flip(g) { var i = +g.dataset.i; signs[i] = -signs[i]; draw(); }
  ring.addEventListener('click', function (e) { var g = e.target.closest('.arr'); if (g) flip(g); });
  ring.addEventListener('keydown', function (e) { var g = e.target.closest('.arr'); if (g && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); flip(g); } });
  draw();
})();
</script>'''
    )
    return f'<div class="pair interactive"><div>{ring}</div><div>{plot}</div></div>' + js


# ---------------------------------------------------------------- cruise control
def cruise_curves(hill: float, ki: float) -> list[float]:
    """Speed trace of the cruise-control car on a hill, with integral gain ki."""
    v, s, dt, tr = 60.0, 0.0, 0.02, []
    for i in range(int(80 / dt) + 1):
        t = i * dt
        e = 60 - v
        s += e * dt
        u = 1.2 + 0.6 * e + ki * s
        if i % 10 == 0:
            tr.append(v)
        v += dt * (0.5 * (u - 0.02 * v) - (hill if t >= 10 else 0.0))
    return tr


def cruise() -> str:
    """The cruise-control figure as one string of markup, style and script."""
    a, b = cruise_curves(0.6, 0.0), cruise_curves(0.6, 0.06)
    assert abs(b[-1] - 60) < 0.05 and 57 < a[-1] < 59.5
    # authored 330 wide; the script widens the viewBox to the container so the text renders at its authored size
    plot = (
        f'<svg id="cc-plot" viewBox="0 0 330 240" role="img" aria-label="Speed over time on a hill, with a simple controller and with a running total" {SVG}>'
        '<line id="cc-x" x1="56" y1="186" x2="312" y2="186" stroke="var(--muted)" stroke-width="1.4"/><line x1="56" y1="34" x2="56" y2="186" stroke="var(--muted)" stroke-width="1.4"/>'
        '<line id="cc-set" x1="56" y1="55.7" x2="312" y2="55.7" stroke="var(--muted)" stroke-width="1.4" stroke-dasharray="4 4"/>'
        '<text x="48" y="59.7" text-anchor="end" font-size="12.5" fill="var(--muted)">60</text>'
        '<text x="48" y="190" text-anchor="end" font-size="12.5" fill="var(--muted)">48</text>'
        '<text x="48" y="24" text-anchor="end" font-size="12.5" fill="var(--muted)">speed</text>'
        '<text id="cc-xl" x="184" y="208" text-anchor="middle" font-size="12.5" fill="var(--muted)">80 seconds; the hill starts at 10</text>'
        '<polyline id="cc-s" fill="none" stroke="var(--muted)" stroke-width="1.4"/>'
        '<polyline id="cc-t" fill="none" stroke="var(--ink)" stroke-width="2.2"/>'
        '<text id="cc-ls" x="312" y="150" text-anchor="end" font-size="14" fill="var(--muted)"></text>'
        '<g id="cc-glyph"></g>'
        '<text id="cc-lt" x="312" y="46" text-anchor="end" font-size="14" font-weight="600" fill="var(--ink)">running total: back to 60</text></svg>'
    )
    ctl = (
        '<div class="ctl"><label for="cc-hill">hill</label>'
        '<input id="cc-hill" type="range" min="0" max="1.4" step="0.1" value="0.6" aria-label="steepness of the hill">'
        '<output id="cc-o" for="cc-hill"></output></div>'
    )
    js = '''<script>
(function () {
  function curve(hill, ki) {
    var v = 60, s = 0, dt = 0.02, tr = [];
    for (var i = 0; i <= 4000; i++) {
      var t = i * dt, e = 60 - v; s += e * dt;
      var u = 1.2 + 0.6 * e + ki * s;
      if (i % 10 === 0) tr.push(v);
      v += dt * (0.5 * (u - 0.02 * v) - (t >= 10 ? hill : 0));
    }
    return tr;
  }
  var svg = document.getElementById('cc-plot'), W = 0;
  var Y = function (v) { return 186 - 152 * (v - 48) / 14; };   // 48 at the axis, 60 at the dashed line (y = 55.7)
  function glyph() {
    // the tile's trace for 'adapts exactly', 8 px before the label
    var t = document.getElementById('cc-lt');
    document.getElementById('cc-glyph').innerHTML = '<path d="' + ElCard.tracePath('adapts exactly', W - 18 - t.getComputedTextLength() - 40, 34) +
      '" fill="none" stroke="var(--ink)" stroke-width="1.4" stroke-linecap="round"/>';
  }
  function draw() {
    glyph();
    var el = document.getElementById('cc-hill'), hill = +el.value;
    el.style.setProperty('--p', ((el.value - el.min) / (el.max - el.min) * 100).toFixed(1) + '%');
    document.getElementById('cc-o').textContent = hill.toFixed(1);
    var s = curve(hill, 0), t = curve(hill, 0.06);
    var pts = function (tr) { return tr.map(function (v, i) { return (56 + (W - 74) * i / (tr.length - 1)).toFixed(1) + ',' + Math.max(34, Math.min(186, Y(v))).toFixed(1); }).join(' '); };
    document.getElementById('cc-s').setAttribute('points', pts(s));
    document.getElementById('cc-t').setAttribute('points', pts(t));
    var end = s[s.length - 1];
    var ls = document.getElementById('cc-ls');
    ls.textContent = 'simple: settles at ' + end.toFixed(1);
    ls.setAttribute('y', Math.min(178, Y(end) + 18).toFixed(1));
  }
  // the plot fills its container: the viewBox widens, the axes and right-anchored labels follow, the text keeps its size
  function size() {
    var w = Math.round(svg.parentNode.getBoundingClientRect().width) || 330;
    if (w === W) return;
    W = w; svg.setAttribute('viewBox', '0 0 ' + W + ' 240');
    ['cc-x', 'cc-set'].forEach(function (id) { document.getElementById(id).setAttribute('x2', W - 18); });
    document.getElementById('cc-xl').setAttribute('x', ((56 + W - 18) / 2).toFixed(1));
    ['cc-ls', 'cc-lt'].forEach(function (id) { document.getElementById(id).setAttribute('x', W - 18); });
    draw();
  }
  document.getElementById('cc-hill').addEventListener('input', draw);
  if ('ResizeObserver' in window) new ResizeObserver(size).observe(svg.parentNode); else addEventListener('resize', size);
  size();
})();
</script>'''
    return f'<div class="interactive">{plot}{ctl}</div>' + js


# ---------------------------------------------------------------- coastline
def coast_points() -> list[tuple[float, float]]:
    """A fixed-seed jagged coastline as points from left to right."""
    import random

    rnd = random.Random(7)
    pts = [(20.0, 100.0), (310.0, 100.0)]
    for _ in range(7):
        new = []
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            mx, my = (xa + xb) / 2, (ya + yb) / 2
            L = math.hypot(xb - xa, yb - ya)
            off = rnd.uniform(-0.34, 0.34) * L
            nx, ny = -(yb - ya) / L, (xb - xa) / L
            new += [(xa, ya), (mx + nx * off, my + ny * off)]
        new.append(pts[-1])
        pts = new
    return pts


def coast() -> tuple[str, dict]:
    """The coastline figure and the ruler lengths it asserts."""
    pts = coast_points()
    lo = min(y for _, y in pts)
    hi = max(y for _, y in pts)
    pts = [(x, 40 + (y - lo) * 110 / (hi - lo)) for x, y in pts]

    def length(n):
        idx = [round(i * (len(pts) - 1) / n) for i in range(n + 1)]
        sel = [pts[i] for i in idx]
        return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(sel, sel[1:]))

    L = {n: length(n) for n in (2, 4, 8, 16, 32, 64)}
    assert all(L[a] < L[b] for a, b in ((2, 4), (4, 8), (8, 16), (16, 32), (32, 64))), L
    plot = (
        f'<svg id="co-plot" viewBox="0 0 330 200" role="img" aria-label="A coastline measured with a ruler of adjustable length" {SVG}>'
        '<polyline points="'
        + ' '.join(f'{x:.1f},{y:.1f}' for x, y in pts)
        + '" fill="none" stroke="var(--muted)" stroke-width="1.1"/>'
        '<polyline id="co-r" fill="none" stroke="var(--muted)" stroke-width="2.2"/><g id="co-d"></g>'
        '<text id="co-out" x="165" y="190" text-anchor="middle" font-size="13.5" fill="var(--ink)"></text></svg>'
    )
    ctl = (
        '<div class="ctl"><label for="co-n">ruler</label>'
        '<input id="co-n" type="range" min="1" max="6" step="1" value="2" aria-label="number of ruler steps, from 2 to 64">'
        '<output id="co-o" for="co-n"></output></div>'
    )
    js = (
        '''<script>
(function () {
  var P = '''
        + json.dumps([[round(x, 1), round(y, 1)] for x, y in pts])
        + ''';
  function sel(n) { var out = []; for (var i = 0; i <= n; i++) out.push(P[Math.round(i * (P.length - 1) / n)]); return out; }
  function len(s) { var L = 0; for (var i = 1; i < s.length; i++) L += Math.hypot(s[i][0] - s[i - 1][0], s[i][1] - s[i - 1][1]); return L; }
  var base = len(sel(2));
  function draw() {
    var el = document.getElementById('co-n'), n = Math.pow(2, +el.value), s = sel(n);
    el.style.setProperty('--p', ((el.value - el.min) / (el.max - el.min) * 100).toFixed(1) + '%');
    document.getElementById('co-r').setAttribute('points', s.map(function (p) { return p[0] + ',' + p[1]; }).join(' '));
    document.getElementById('co-d').innerHTML = s.map(function (p) { return '<circle cx="' + p[0] + '" cy="' + p[1] + '" r="2.6" fill="var(--muted)"/>'; }).join('');
    document.getElementById('co-o').textContent = n + ' steps';
    document.getElementById('co-out').textContent = 'measured length: ' + (len(s) / base).toFixed(2) + ' \\u00d7 the 2-step length';
  }
  document.getElementById('co-n').addEventListener('input', draw);
  draw();
})();
</script>'''
    )
    return f'<div class="solo interactive">{plot}{ctl}</div>' + js, L


# ---------------------------------------------------------------- amplify and brake, with a slider
def gauges() -> str:
    """The amplify-and-brake slider figure as one string of markup, style and script."""

    def panel(pid, title, label, arrow):
        nodes = ''.join(
            f'<circle cx="{x}" cy="62" r="22" fill="var(--paper)" stroke="var(--muted)" stroke-width="1.4"/>'
            f'<text x="{x}" y="67" text-anchor="middle" font-size="14" font-weight="600" fill="var(--ink)">{t}</text>'
            for x, t in ((95, 'A'), (235, 'B'))
        )
        col = 'var(--accent-text)' if arrow == 'fx-arrow' else 'var(--accent2-text)'
        mk = f'<line x1="120" y1="62" x2="210" y2="62" stroke="{col}" stroke-width="2.2" marker-end="url(#{arrow})"/>'
        bars = ''.join(
            f'<rect x="{x - 14}" y="96" width="28" height="70" rx="4" fill="none" stroke="var(--muted)" stroke-width="1.4"/>'
            f'<rect id="{pid}-{t}" x="{x - 14}" y="131" width="28" height="35" rx="4" fill="var(--muted)"/>'
            for x, t in ((95, 'A'), (235, 'B'))
        )
        return (
            f'<svg viewBox="0 0 330 222" role="img" aria-label="{title}: {label}" {SVG}>'
            f'<text x="165" y="22" text-anchor="middle" font-size="14" font-weight="600" fill="var(--ink)">{title}</text>{mk}{nodes}{bars}'
            f'<text x="165" y="212" text-anchor="middle" font-size="14" fill="var(--ink)">{label}</text></svg>'
        )

    a = panel('gp', 'amplify (+)', 'more A, more B', 'fx-arrow')
    b = panel('gm', f'brake ({MINUS})', 'more A, less B', 'fx-bar')
    ctl = (
        '<div class="ctl"><label for="ga-s">level of A</label>'
        '<input id="ga-s" type="range" min="0" max="1" step="0.05" value="0.5" aria-label="level of A"><output id="ga-o" for="ga-s"></output></div>'
    )
    js = '''<script>
(function () {
  function bar(id, f) { var r = document.getElementById(id), h = 4 + 62 * f; r.setAttribute('height', h.toFixed(1)); r.setAttribute('y', (166 - h).toFixed(1)); }
  function draw() {
    var el = document.getElementById('ga-s'), a = +el.value;
    el.style.setProperty('--p', ((el.value - el.min) / (el.max - el.min) * 100).toFixed(1) + '%');
    document.getElementById('ga-o').textContent = Math.round(a * 100) + '%';
    bar('gp-A', a); bar('gm-A', a);
    bar('gp-B', a); bar('gm-B', 1 - a);
  }
  document.getElementById('ga-s').addEventListener('input', draw);
  draw();
})();
</script>'''
    return f'<div class="interactive"><div class="pair"><div>{a}</div><div>{b}</div></div>{ctl}</div>' + js


# ---------------------------------------------------------------- the data, step by step
def funnel(stages: list) -> str:
    """stages: list of (count, total, title, what, why). Rows are buttons; the panel explains the chosen step."""
    rows = ''.join(
        f'<button type="button" class="f-row" data-i="{i}" aria-pressed="{str(i == 0).lower()}">'
        f'<span class="f-n">{c:,}</span><span class="f-bar"><span style="width:{max(2, 100 * c / tot):.1f}%"></span></span>'
        f'<span class="f-t">{t}</span></button>'
        for i, (c, tot, t, _, _) in enumerate(stages)
    )
    # every panel is in the page, stacked in one grid cell; a click shows one, so the figure never changes height
    on = ' class="on"'
    panels = ''.join(
        f'<div{on if i == 0 else ""}><p><b>What.</b> {w}</p><p><b>Why.</b> {y}</p></div>'
        for i, (_, _, _, w, y) in enumerate(stages)
    )
    js = '''<script>
(function () {
  var root = document.getElementById('funnel'), panel = document.getElementById('f-panel');
  function show(i) {
    [].forEach.call(root.querySelectorAll('.f-row'), function (b) { b.setAttribute('aria-pressed', String(+b.dataset.i === i)); });
    [].forEach.call(panel.children, function (d, j) { d.classList.toggle('on', j === i); });
  }
  root.addEventListener('click', function (e) { var b = e.target.closest('.f-row'); if (b) show(+b.dataset.i); });
})();
</script>'''
    return (
        f'<div class="interactive" id="funnel">{rows}<div class="f-panel" id="f-panel" aria-live="polite">{panels}</div></div>'
        + js
    )


# ---------------------------------------------------------------- explore the census
# The model explorer: browse first. Every model of the census in one matrix, what it does by how many loops it has;
# a cell lists its models. The named examples and the search by name come after, as two more ways in.
EX_ROWS = [  # (the census's behaviour word, a plain gloss of its rule in Supplement C)
    ('ticks', 'keeps a steady rhythm'),
    ('holds two states', 'rests in one of two states'),
    ('settles', 'comes to rest'),
    ('rings, then settles', 'swings, then rests'),
    ('settles anywhere', 'rests where it is left'),
    ('never settles', 'fits none of these'),
    ('grows without limit', 'a level keeps climbing'),
    ('driven from outside', 'pushed on a schedule'),
    ('not run', 'could not be run'),
]
EX_COLS = [('0', '0'), ('1', '1'), ('2', '2'), ('3', '3'), ('4', '4 or more'), ('x', 'too many')]


def ex_bucket(loops: str) -> str:
    """The loop column of a model: its count up to three, '4' for more, 'x' where the search hit its step limit."""
    w = loops.split()[0]
    return 'x' if not w.isdigit() else str(min(int(w), 4))


def explorer(rows: list, picks: list) -> str:
    """rows: list of dicts (id, name, loops, pattern, element, does). picks: (label, search term, plain gloss).

    A matrix of every model (what it does by how many loops) is in the HTML, so it reads without JavaScript; each
    count is a button that lists its models. The named examples and the search box are the second and third way in.
    """
    n = len(rows)
    cell = {}
    for r in rows:
        k = (r['does'], ex_bucket(r['loops']))
        cell[k] = cell.get(k, 0) + 1
    assert sum(cell.values()) == n and all(d in dict(EX_ROWS) for d, _ in cell), 'every model sits in one cell of the matrix'
    top = max(cell.values())

    def btn(d, c, k, what):
        if not k:
            return '<td class="ex-0" aria-label="none">&#8211;</td>'
        tot = ' ex-tot' if d == '' or c == '' else ''
        a = '' if tot else f' style="--a: {0.04 + 0.26 * math.sqrt(k / top):.2f}"'
        return (
            f'<td><button type="button" class="ex-c{tot}" data-row="{d}" data-col="{c}" aria-pressed="false" '
            f'aria-label="{k} models: {what}"{a}>{k}</button></td>'
        )

    head = (
        '<thead><tr><td rowspan="2" class="ex-corner">when run, the model</td>'
        f'<th scope="colgroup" colspan="{len(EX_COLS)}" class="ex-ch">has this many <a href="#close">loops</a></th>'
        '<th scope="col" rowspan="2" class="ex-all">all</th></tr><tr>'
        + ''.join(f'<th scope="col"><span class="cl">{lab}</span></th>' for _, lab in EX_COLS)
        + '</tr></thead>'
    )
    body = ''
    for i, (d, gloss) in enumerate(EX_ROWS):
        tr = f'<th scope="row">{trace_svg(d)}<span class="ex-rn"><b>{d}</b><i>{gloss}</i></span></th>'
        for c, lab in EX_COLS:
            loops = 'too many loops to list' if c == 'x' else f'{lab} loops'
            tr += btn(i, c, cell.get((d, c), 0), f'{d}, {loops}')
        tr += btn(i, '', sum(v for (dd, _), v in cell.items() if dd == d), d)
        body += f'<tr>{tr}</tr>'
    foot = '<tr class="ex-foot"><th scope="row"><span class="ex-rn"><b>all</b></span></th>'
    for c, lab in EX_COLS:
        loops = 'too many loops to list' if c == 'x' else f'{lab} loops'
        foot += btn('', c, sum(v for (_, cc), v in cell.items() if cc == c), loops)
    foot += btn('', '', n, 'every model') + '</tr>'
    matrix = (
        f'<table class="ex-mx"><caption>All {n} <a href="#count">curated models</a>, by what each does and how many loops it has</caption>'
        f'{head}<tbody>{body}{foot}</tbody></table>'
    )
    chips = ''.join(
        f'<li><button type="button" class="pick" data-q="{q}" aria-pressed="false">{lab}</button><span>{gloss}</span></li>'
        for lab, q, gloss in picks
    )
    js = (
        '''<script>
(function () {
  var R = '''
        + json.dumps(rows, separators=(',', ':'))
        + ''';
  var ROWS = '''
        + json.dumps([d for d, _ in EX_ROWS], separators=(',', ':'))
        + ''';
  var box = document.getElementById('ex'), q = document.getElementById('ex-q'), list = document.getElementById('ex-list'), count = document.getElementById('ex-count');
  var sel = {d: '0', l: '1'}, all = false, PIN = '12';   // opens on the clocks with one loop, the repressilator first
  var el = null;   // {num, lab}: one square of the table, opened from its card's count
  function esc(s) { return String(s).replace(/[&<>]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;'}[c]; }); }
  function bucket(r) { var k = parseInt(r.loops, 10); return isNaN(k) ? 'x' : String(Math.min(k, 4)); }
  function signs(p) {   // the sign pattern in words, in the page's two colours
    var a = (p.match(/\\+/g) || []).length, b = (p.match(/\\u2212/g) || []).length, out = [];
    if (a) out.push('<span class="sp">' + a + ' self-feeding</span>');
    if (b) out.push('<span class="sn">' + b + (b > 1 ? ' brakes' : ' brake') + '</span>');
    return out.join(', ');
  }
  function draw() {
    var term = q.value.trim().toLowerCase(), hit, what;
    if (term) {
      hit = R.filter(function (r) { return r.name.toLowerCase().indexOf(term) >= 0 || r.id.indexOf(term) >= 0; });
      what = 'named \\u201c' + esc(q.value.trim()) + '\\u201d';
    } else if (el) {
      hit = R.filter(function (r) { return r.element === el.num; });
      what = 'on element ' + el.num + ': ' + esc(el.lab) + ' <button type="button" class="ex-more ex-back">back to all ' + R.length + '</button>';
    } else {
      hit = R.filter(function (r) { return (sel.d === '' || r.does === ROWS[+sel.d]) && (sel.l === '' || bucket(r) === sel.l); });
      hit.sort(function (x, y) { return (y.id === PIN) - (x.id === PIN); });
      what = [sel.d === '' ? '' : ROWS[+sel.d], sel.l === '' ? '' : sel.l === 'x' ? 'too many loops to list' : sel.l === '4' ? '4 or more loops' : sel.l === '1' ? '1 loop' : sel.l + ' loops'].filter(Boolean).join(', ');
    }
    [].forEach.call(box.querySelectorAll('.ex-c'), function (b) { b.setAttribute('aria-pressed', String(!term && !el && b.dataset.row === sel.d && b.dataset.col === sel.l)); });
    [].forEach.call(box.querySelectorAll('.pick'), function (b) { b.setAttribute('aria-pressed', String(b.dataset.q.toLowerCase() === term)); });
    var cap = all ? hit.length : 6;
    count.innerHTML = '<b>' + hit.length + '/' + R.length + ' models</b> ' + what;
    list.innerHTML = hit.length ? hit.slice(0, cap).map(function (r) {
      var bits = [esc(r.loops)], s = signs(r.pattern);
      if (s) bits.push(s);
      if (r.element !== null) bits.push('<a href="#fig-ptable">element ' + esc(r.element) + '</a>');
      bits.push(esc(r.does));
      return '<li><a class="ex-name" href="https://www.ebi.ac.uk/biomodels/BIOMD' + ('0000000000' + r.id).slice(-10) + '">' + esc(r.name) + '</a><span class="ex-meta">' + bits.map(function (b) { return '<span>' + b + '</span>'; }).join('') + '</span></li>';
    }).join('') + (hit.length > cap ? '<li><button type="button" class="ex-more">show all ' + hit.length + '</button></li>' : '')
      : '<li class="ex-meta">no model named that; try a shorter word</li>';
  }
  box.addEventListener('click', function (e) {
    var b = e.target.closest('.ex-c'), p = e.target.closest('.pick');
    if (b) { sel = {d: b.dataset.row, l: b.dataset.col}; el = null; q.value = ''; all = false; draw(); }
    else if (p) { q.value = p.dataset.q; el = null; all = false; draw(); }
    else if (e.target.closest('.ex-back')) { el = null; sel = {d: '', l: ''}; all = false; draw(); }
    else if (e.target.closest('.ex-more')) { all = true; draw(); }
  });
  q.addEventListener('input', function () { all = false; draw(); });
  // a count on a tile's card ("45 curated models") lists the models on that square, here
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('.ec-open');
    if (!a) return;
    el = {num: +a.dataset.el, lab: a.dataset.lab}; q.value = ''; all = true;
    for (var d = box.closest('details'); d; d = d.parentElement && d.parentElement.closest('details')) d.open = true;
    draw(); count.setAttribute('tabindex', '-1'); count.focus({preventScroll: true}); count.scrollIntoView({block: 'start'});
    e.preventDefault();
  });
  draw();
})();
</script>'''
    )
    return (
        f'<div class="interactive explorer" id="ex">{matrix}'
        '<p class="ex-count" id="ex-count" aria-live="polite"></p><ol class="ex-list" id="ex-list"></ol>'
        f'<p class="ex-lab">or start from a circuit with a name</p><ul class="ex-picks" id="ex-picks">{chips}</ul>'
        '<label class="ex-lab" for="ex-q">or find a model by name</label><input id="ex-q" type="search" autocomplete="off">'
        '</div>' + js
    )


# ---------------------------------------------------------------- science is a loop
def science_loop(stages: list) -> str:
    """stages: list of (name, this_round, next_round). Drawn as a loop of nodes; click one to read what comes next.
    this_round is kept for the record; the sections above already tell it, so the panel shows only the next round."""
    n = len(stages)
    cx, cy, r = 165, 150, 96
    pts = [(cx + r * math.sin(2 * math.pi * i / n), cy - r * math.cos(2 * math.pi * i / n)) for i in range(n)]
    arcs = ''
    for i in range(n):
        a0, a1 = 360 * i / n + 16, 360 * (i + 1) / n - 16
        x0, y0 = cx + r * math.sin(math.radians(a0)), cy - r * math.cos(math.radians(a0))
        x1, y1 = cx + r * math.sin(math.radians(a1)), cy - r * math.cos(math.radians(a1))
        arcs += f'<path d="M{x0:.1f} {y0:.1f}A{r} {r} 0 0 1 {x1:.1f} {y1:.1f}" fill="none" stroke="var(--muted)" stroke-width="2.2" marker-end="url(#fx-arrow-muted)"/>'
    nodes = ''.join(
        f'<g class="sl-node" data-i="{i}" role="button" tabindex="0" aria-label="{name}">'
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="24" fill="var(--paper)" stroke="var(--muted)" stroke-width="1.4"/>'
        f'<text x="{x:.1f}" y="{y + 4.5:.1f}" text-anchor="middle" font-size="12.5" fill="var(--ink)">{name}</text></g>'
        for i, ((x, y), (name, _, _)) in enumerate(zip(pts, stages))
    )
    svg = (
        f'<svg id="sl" viewBox="0 0 330 300" role="img" aria-label="The research loop: {", ".join(s[0] for s in stages)}, and back again" {SVG}>'
        f'{arcs}{nodes}<text x="{cx}" y="{cy + 5}" text-anchor="middle" font-size="14" font-weight="600" fill="var(--ink)">round two</text></svg>'
    )
    # every panel is in the page, stacked in one grid cell; a click shows one, so the figure never changes height
    on = ' class="on"'
    panels = ''.join(
        f'<div{on if i == 0 else ""}><p class="label">{name}</p><p><b>Next.</b> {nxt}</p></div>'
        for i, (name, _, nxt) in enumerate(stages)
    )
    js = '''<script>
(function () {
  var svg = document.getElementById('sl'), panel = document.getElementById('sl-panel');
  function show(i) {
    [].forEach.call(svg.querySelectorAll('.sl-node'), function (g) {
      var on = +g.dataset.i === i, c = g.querySelector('circle');
      c.setAttribute('fill', on ? 'var(--accent-tint)' : 'var(--paper)'); c.setAttribute('stroke', on ? 'var(--ink)' : 'var(--muted)'); c.setAttribute('stroke-width', on ? '2' : '1.4');
      g.setAttribute('aria-pressed', String(on));
    });
    [].forEach.call(panel.children, function (d, j) { d.classList.toggle('on', j === i); });
  }
  svg.addEventListener('click', function (e) { var g = e.target.closest('.sl-node'); if (g) show(+g.dataset.i); });
  svg.addEventListener('keydown', function (e) { var g = e.target.closest('.sl-node'); if (g && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); show(+g.dataset.i); } });
  show(0);
})();
</script>'''
    return (
        f'<div class="interactive sl-wrap"><div class="solo">{svg}</div><div class="f-panel" id="sl-panel" aria-live="polite">{panels}</div></div>'
        + js
    )


# ---------------------------------------------------------------- hero: the loop table as a 3D spiral
# The spiral of Figure S6 (one turn per row, elements from 30 to 330 degrees) lifted into a cone: each turn
# drops by HERO['hs'], so the line that starts at element 0 winds into one loop per row. Orthographic view,
# turned by phi about the vertical axis and tilted by 'tilt' radians; depth sorts and shades.
HERO = {
    'th0': 30.0,
    'th1': 330.0,
    'r0': 0.30,
    'b': 0.235,
    'hs': 0.36,
    'apex': -0.30,
    'tilt': 0.5,
    'phi': -18.0,
    'lab': 60,
    'smax': 230,
}


def hero_world(elements: list[dict]) -> tuple[list, list]:
    """elements: dicts with n, i (index in row), L (row length). Returns (r, theta, y) per element and the spiral."""
    H = HERO
    pts = []
    for e in elements:
        if e['n'] == 0:
            pts.append((0.0, 0.0, H['apex']))
            continue
        th = H['th0'] + (H['th1'] - H['th0']) * e['i'] / (e['L'] - 1)
        u = e['n'] - 1 + th / 360
        pts.append((H['r0'] + H['b'] * u, th, H['hs'] * u))
    line = [(0.0, 0.0, H['apex']), (0.0, 0.0, H['apex'] / 2)]
    t = H['th0']
    while t <= 2 * 360 + H['th1'] + 0.01:
        u = t / 360
        line.append((H['r0'] + H['b'] * u, t % 360, H['hs'] * u))
        t += 4
    return pts, line


def hero_layout(W: float) -> tuple[float, float, float, float]:
    """Scale, centre x, top and height of the hero view for width W."""
    H = HERO
    e = H['tilt']
    cx = (W - H['lab'] - 8) / 2 if W < 560 else W / 2
    S = min((min(cx, W - cx - H['lab'] - 8) - 14) / 1.05, H['smax'])
    top = -H['apex'] * math.cos(e) * S + 26
    height = top + (H['hs'] * 2.92 * math.cos(e) + (H['r0'] + H['b'] * 2.92) * math.sin(e)) * S + 28
    return S, cx, top, height


def hero_proj(
    p: tuple[float, float, float], phi: float, S: float, cx: float, top: float
) -> tuple[float, float, float, float]:
    """Project a world point to screen x, screen y, depth and z after turning by phi degrees."""
    r, th, y = p
    e = HERO['tilt']
    a = math.radians(th + phi)
    X, Z = r * math.sin(a), -r * math.cos(a)
    return cx + X * S, top + (y * math.cos(e) + Z * math.sin(e)) * S, Z * math.cos(e) - y * math.sin(e), Z


def hero_frame(elements: list[dict], W: float, phi: float) -> tuple:
    """SVG body for one view: spiral segments and element orbs, painted back to front, plus row labels."""
    pts, line = hero_world(elements)
    S, cx, top, height = hero_layout(W)
    rmax = HERO['r0'] + HERO['b'] * 2.92
    items = []
    proj = [hero_proj(p, phi, S, cx, top) for p in line]
    for (x0, y0, d0, z0), (x1, y1, d1, z1) in zip(proj, proj[1:]):
        f = ((z0 + z1) / 2 / rmax + 1) / 2
        items.append(
            (
                (d0 + d1) / 2,
                f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="var(--muted)" '
                f'stroke-width="{(1.1 + 1.4 * f) * S / 200:.2f}" stroke-linecap="round" opacity="{0.22 + 0.73 * f:.2f}"/>',
            )
        )
    for el, p in zip(elements, pts):
        x, y, d, z = hero_proj(p, phi, S, cx, top)
        f = (z / rmax + 1) / 2 if p[0] else 1.0
        k = 0.9 + 0.2 * f
        if el['status'] == 'found':
            rr = (2.4 + 1.15 * math.sqrt(min(el['count'], 100))) * S / 200 * k
            body = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rr:.1f}" fill="var(--accent)" opacity="{0.62 + 0.38 * f:.2f}"/>'
        else:
            rr = max(2.6, 3.2 * S / 200) * k
            body = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rr:.1f}" fill="var(--paper)" stroke="var(--muted)" stroke-width="1.2" opacity="{0.5 + 0.5 * f:.2f}"/>'
        items.append((d + 0.001, body))
    items.sort(key=lambda t: t[0])
    # each row label sits 21 px beyond its own turn, at the turn's mid height; the hint sits in the stage's bottom-left
    labels = ''.join(
        f'<text x="{cx + (HERO["r0"] + HERO["b"] * (n + 0.1)) * S + 21:.1f}" y="{top + (HERO["apex"] if n == 0 else HERO["hs"] * (n - 0.5)) * math.cos(HERO["tilt"]) * S + 4:.1f}" '
        f'fill="var(--muted)">{lab}</text>'
        for n, lab in ((0, 'no loop'), (1, '1 loop'), (2, '2 loops'), (3, '3 loops'))
    )
    hint = f'<text x="0" y="{height - 8:.1f}" fill="var(--muted)">drag to turn, tap an element</text>'
    return ''.join(b for _, b in items) + labels + hint, height


TRACE = {
    'ticks': 'M1 8Q4 1 7 8T13 8T19 8T25 8T31 8',
    'holds two states': 'M1 8C8 8 10 2.5 31 2.5M1 8C8 8 10 13.5 31 13.5',
    'settles': 'M1 2C7 13 14 12.5 31 12.5',
    'rings, then settles': 'M1 8Q3.5 0 6 8T11 8Q13.5 3.5 16 8T21 8Q23 6.5 25 8L31 8',
    'settles anywhere': 'M1 3H31M1 8H31M1 13H31',
    'grows without limit': 'M1 14C14 14 24 10 31 1',
    'driven from outside': 'M1 13H7V3H13V13H19V3H25V13H31',
    'counts': 'M1 14L31 2',
    'fires and resets': 'M1 13Q6 12 8 3L9 13Q14 12 16 3L17 13Q22 12 24 3L25 13',
    'holds, then fades': 'M1 13H5V3H17C23 3 25 13 31 13',
    'adapts exactly': 'M1 12H8V3C13 3 17 12 31 12',
    'adds up, commits': 'M1 14L17 9L19 2H31',
}


def trace_path(word: str, dx: float, dy: float) -> str:
    """A trace's path data moved by (dx, dy), for drawing it inside a larger figure. The traces use absolute commands
    only, so each number shifts by dx (x), dy (y) or, after H and V, by the one that applies."""
    import re

    def shift(m):
        c, nums = m.group(1), [float(n) for n in m.group(2).split()]
        out = [n + dx if c == 'H' else n + dy if c == 'V' else n + (dy if i % 2 else dx) for i, n in enumerate(nums)]
        return c + ' '.join(f'{n:g}' for n in out)

    return re.sub(r'([MLQTCHV])([^MLQTCHV]*)', shift, TRACE[word])


def trace_svg(word: str, dashed: bool = False) -> str:
    """A small SVG of the trace for a behaviour word; dashed means predicted."""
    dash = ' stroke-dasharray="3 2.5"' if dashed else ''
    # ink for an observed trace, muted for a predicted (dashed) one: the trace says what, not which sign
    return (
        f'<svg width="32" height="16" viewBox="0 0 32 16" aria-hidden="true"><path d="{TRACE.get(word, "M1 8H31")}" fill="none" '
        f'stroke="{"var(--muted)" if dashed else "var(--ink)"}" stroke-width="1.4" stroke-linecap="round"{dash}/></svg>'
    )


def element_card_js() -> str:
    """One card renderer shared by the hero and the table: what an element does, drawn.
    window.ElCard.html(el) builds the card; window.ElCard.place(card, x, y, r, w, h, avoid, ry) puts it beside a point
    (r clears it sideways, ry below and above; ry defaults to r)."""
    return (
        """<script>
window.ElCard = (function () {
  var TRACE = """
        + json.dumps(TRACE)
        + """;
  function esc(x) { return String(x).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function trace(w, dashed) {
    return '<svg width="32" height="16" viewBox="0 0 32 16" aria-hidden="true"><path d="' + (TRACE[w] || 'M1 8H31') +
      '" fill="none" stroke="' + (dashed ? 'var(--muted)' : 'var(--ink)') + '" stroke-width="1.4" stroke-linecap="round"' + (dashed ? ' stroke-dasharray="3 2.5"' : '') + '/></svg>';
  }
  // a trace's path data moved by (dx, dy), to draw it inside a larger figure (the traces use absolute commands only)
  function tracePath(w, dx, dy) {
    return (TRACE[w] || 'M1 8H31').replace(/([MLQTCHV])([^MLQTCHV]*)/g, function (_, c, nums) {
      return c + nums.trim().split(/[\\s,]+/).map(function (n, i) { n = +n; return +(c === 'H' ? n + dx : c === 'V' ? n + dy : n + (i % 2 ? dy : dx)).toFixed(1); }).join(' ');
    });
  }
  // the circuit in the field's notation: X, Y, Z are genes or proteins; -> activates, -| represses;
  // a square marked with an integral sign keeps a running total. Each loop pairs the hub X with one partner.
  function edge(x1, y1, x2, y2, bend, kind) {
    var mx = (x1 + x2) / 2, my = (y1 + y2) / 2, dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy), nx = -dy / L, ny = dx / L;
    var cx = mx + nx * bend, cy = my + ny * bend;
    function toward(px, py, qx, qy, d) { var ux = qx - px, uy = qy - py, l = Math.hypot(ux, uy); return [px + ux / l * d, py + uy / l * d]; }
    var s = toward(x1, y1, cx, cy, 12.5), e = toward(x2, y2, cx, cy, 13.5);
    // the head is the page's shared marker: fx-arrow activates, fx-bar represses
    return '<path d="M' + s[0].toFixed(1) + ' ' + s[1].toFixed(1) + 'Q' + cx.toFixed(1) + ' ' + cy.toFixed(1) + ' ' + e[0].toFixed(1) + ' ' + e[1].toFixed(1) +
      '" fill="none" stroke="' + (kind === 'act' ? 'var(--accent-text)' : 'var(--accent2-text)') + '" stroke-width="1.4" marker-end="url(#' + (kind === 'act' ? 'fx-arrow' : 'fx-bar') + ')"/>';
  }
  function node(x, y, lab, integ) {
    return integ
      ? '<rect x="' + (x - 11) + '" y="' + (y - 11) + '" width="22" height="22" rx="4" fill="var(--accent-tint)" stroke="var(--muted)" stroke-width="1.4"/>' +
        '<text x="' + x + '" y="' + (y + 5) + '" text-anchor="middle" font-size="16" font-style="italic" style="font-family: var(--serif)" fill="var(--ink)">∫</text>'
      : '<circle cx="' + x + '" cy="' + y + '" r="11" fill="var(--paper)" stroke="var(--muted)" stroke-width="1.4"/>' +
        '<text x="' + x + '" y="' + (y + 4.5) + '" text-anchor="middle" font-size="12" font-weight="600" fill="var(--ink)">' + lab + '</text>';
  }
  function glyph(n, k, j) {
    var out = '', H, i;
    if (!n) {
      H = 30;
      out = edge(18, 15, 70, 15, 0, 'act') + edge(70, 15, 122, 15, 0, 'act') + node(18, 15, 'X') + node(70, 15, 'Y') + node(122, 15, 'Z');
      return '<svg width="140" height="' + H + '" viewBox="0 0 140 ' + H + '" aria-hidden="true">' + out + '</svg>';
    }
    H = n === 1 ? 44 : n === 2 ? 80 : 112;
    var ys = n === 1 ? [H / 2] : n === 2 ? [H / 2 - 20, H / 2 + 20] : [H / 2 - 38, H / 2, H / 2 + 38], hx = 18, sx = 112, nodes = node(hx, H / 2, 'X');
    for (i = 0; i < n; i++) {
      var brake = i >= n - k, integ = i >= n - j;
      out += edge(hx, H / 2, sx, ys[i], 9, 'act') + edge(sx, ys[i], hx, H / 2, 9, brake ? 'rep' : 'act');
      nodes += node(sx, ys[i], 'YZW'[i], integ);
    }
    return '<svg width="140" height="' + H + '" viewBox="0 0 140 ' + H + '" aria-hidden="true">' + out + nodes + '</svg>';
  }
  var STATUS = {found: function (e) { return (e.groups === e.count ? '' : e.groups + (e.groups === 1 ? ' group, ' : ' groups, ')) + e.count + (e.count === 1 ? ' curated model' : ' curated models'); },
                known: function () { return 'known from experiments'; }, candidate: function (e) { return e.note || 'candidates to check'; },
                blank: function () { return 'not found yet'; }};
  // the loop in words, the way Figure 6 gives a chemical element its shape line (sodium: "1 outer electron")
  function shapeWords(e) {
    if (!e.n) return 'no loop; a running total on its own';
    var amp = e.n - e.k, parts = [e.n + (e.n > 1 ? ' loops' : ' loop')];
    if (amp && e.k) parts.push(amp + ' self-feeding, ' + e.k + ' braking');
    else if (e.k) parts.push(e.k > 1 ? 'all braking' : 'braking');
    else parts.push(e.n > 1 ? 'all self-feeding' : 'self-feeding');
    if (e.j) parts.push(e.j > 1 ? e.j + ' through running totals' : 'one through a running total');
    return parts.join(' \u00b7 ');
  }
  // one card, read like a chemical element in Figure 6: shape, then behaviour, then function; the census evidence follows once pinned
  function html(e) {
    // a count that the explorer can list is a link to that list (the models on this square); it works once the card is pinned
    var st = STATUS[e.status](e), lab = e.symHtml.replace(/<[^>]+>/g, '') + ', ' + e.name;
    if (e.count > 0 && (e.status === 'found' || e.num === 0) && document.getElementById('ex')) st = '<a class="ec-open" href="#ex" data-el="' + e.num + '" data-lab="' + esc(lab) + '">' + st + '</a>';
    // the three worked elements lead with a door to their walk-through; the rest get a live signal strip (below)
    var door = e.walk ? '<p class="ec-door"><a href="' + e.walk.href + '">Walk through the ' + esc(e.walk.name) + ' \u2192</a></p>' : '';
    var h = '<div class="ec-top"><span class="ec-k">element ' + e.num + '</span><span class="ec-s ec-' + e.status + '">' + st + '</span></div>' +
      '<p class="ec-t"><span class="ec-sym">' + e.symHtml + '</span>' + esc(e.name) + '</p>' + door +
      '<p class="ec-fh">shape</p><div class="ec-glyph" role="img" aria-label="' + esc(e.sig) + '">' + glyph(e.n, e.k, e.j) +
      '<p class="ec-key"><span class="sp">\u2192 switches on</span><span class="sn">\u22a3 switches off</span>' + (e.j ? '<span>\u222b running total</span>' : '') + '</p></div>' +
      '<p class="ec-sw">' + esc(shapeWords(e)) + '</p>' +
      '<p class="ec-fh">behaviour</p><p class="ec-d">' + esc(e.does) + '</p>' +
      // the live strip, right after the sentence: the headline behaviour run from the element's own loop signs (see simFor);
      // the worked three lead with a door instead (above). The named-trace list follows.
      (e.walk ? '' :
        '<div class="ec-sim" data-n="' + e.n + '" data-k="' + e.k + '" data-j="' + e.j + '" data-word="' +
        esc(e.predicted ? e.traces[e.traces.length - 1] : e.traces[0]) + '" data-pred="' + (e.predicted ? 1 : '') +
        '"><svg class="ec-sim-svg" viewBox="0 0 232 56" preserveAspectRatio="none" aria-hidden="true"><g class="ec-sim-g"></g></svg></div>') +
      '<ul class="ec-tr">' + e.traces.map(function (w, i) {
        var pred = e.predicted && i > 0;
        return '<li>' + trace(w, pred) + '<span>' + esc(w) + (pred ? ' <i>predicted</i>' : '') + '</span></li>';
      }).join('') + '</ul>';
    // function and the census evidence read once the card is pinned; the hover peek stays to shape and behaviour
    var more = '';
    // function: the cellular roles the essay names; for a blank, the job the address predicts
    if (e.essay.length) more += '<p class="ec-fh">function</p><p class="ec-x">' + e.essay.slice(0, 5).map(esc).join(', ') + '</p>';
    else if (e.look) more += '<p class="ec-fh">' + (e.status === 'found' ? 'function' : 'predicted function') + '</p><p class="ec-l">' + esc(e.look) + '</p>';
    if (e.observed.length) more += '<p class="ec-h">what its curated models do</p><ul class="ec-tr ec-obs">' + e.observed.map(function (d) {
      return '<li>' + trace(d[0]) + '<span>' + esc(d[0]) + '</span><b>' + d[1] + '</b></li>'; }).join('') + '</ul>';
    if (e.examples.length) more += '<p class="ec-h">example models</p><p class="ec-x">' + e.examples.slice(0, 4).map(esc).join(', ') + '</p>';
    if (e.candidates.length) more += '<p class="ec-h">candidates, <a href="#loose-reading">loose reading</a></p><p class="ec-l">' + e.candidates.map(esc).join('; ') + '</p>';
    if (more) h += '<div class="ec-more">' + more + '</div>';
    return h;
  }
  // beside the point, never over it: right, left, below, above; among the spots that fit, the one covering the fewest of
  // the rects in avoid. On a phone the card is a fixed sheet at the bottom, or at the top when the point is in the lower half.
  function place(card, x, y, r, w, h, avoid, ry) {
    ry = ry || r;
    if (matchMedia('(max-width: 700px)').matches) { card.classList.toggle('up', card.parentNode.getBoundingClientRect().top + y > innerHeight / 2); card.style.left = card.style.top = ''; return; }
    var cw = card.offsetWidth, ch = card.offsetHeight;
    var cx = function (v) { return Math.min(Math.max(0, v), Math.max(0, w - cw)); }, cy = function (v) { return Math.min(Math.max(0, v), Math.max(0, h - ch)); };
    var spots = [[x + r, cy(y - ch / 2)], [x - r - cw, cy(y - ch / 2)], [cx(x - cw / 2), y + ry], [cx(x - cw / 2), y - ry - ch]];
    var fitsFn = function (s) { return s[0] >= 0 && s[0] + cw <= w && s[1] >= 0 && s[1] + ch <= h; };
    var fits = spots.filter(fitsFn); if (!fits.length) fits = [[cx(x - cw / 2), y + ry]];
    var hits = function (s) { return (avoid || []).filter(function (a) { return a[0] < s[0] + cw && a[0] + a[2] > s[0] && a[1] < s[1] + ch && a[1] + a[3] > s[1]; }).length; };
    var fit = fits.reduce(function (b, s) { return hits(s) < hits(b) ? s : b; }, fits[0]);
    card.style.left = fit[0] + 'px'; card.style.top = fit[1] + 'px';
  }
  // ---- the live signal strip: one honest circuit ODE per behaviour, picked by the element's own loop signs ----
  // Each is a small Euler run of a real circuit that genuinely shows the behaviour (verified in analysis against the
  // hand-tuned figures): a positive loop is bistable, a delayed negative ring ticks, a brake-plus-running-total
  // returns exactly, a running total feeding a switch adds up and commits. No behaviour is faked; the drawn line is
  // the circuit's own output. a = n - k amplifying loops, k braking, j running totals.
  var SB = 4.0, BAS = 0.05;
  function hup(v) { var q = v * v * v; return q / (1 + q); }
  function hdn(v) { var q = v * v * v; return 1 / (1 + q); }
  function hk(v, K, P, up) { var q = Math.pow(v / K, P); return up ? q / (1 + q) : 1 / (1 + q); }
  function simBistable() {                                   // holds two states: hub + positive partner, two starts end apart
    var out = [], dt = 0.02, N = Math.round(60 / dt);
    [true, false].forEach(function (xh) {
      var x = xh ? SB : 0.02, p = xh ? SB : 0.02, tr = [], i;
      for (i = 0; i < N; i++) { x += dt * (SB * (BAS + (1 - BAS) * hup(p)) - x); p += dt * (SB * hup(x) - p); if (i % 5 === 0) tr.push(x); }
      out.push(tr);
    });
    return {lines: out, lo: 0, hi: SB};
  }
  function simRing(k, a) {                                   // ticks / fires: 3-stage negative ring with a delay; gain grows with k, a positive loop sharpens it
    var m = 0.6, c = 0.2, nn = 0.05, hist = [], dt = 0.02, N = Math.round(120 / dt), nd = Math.round(6.0 / dt), tr = [], i;
    var Kfb = 0.5 / (1 + 0.5 * (k - 1)), P = a >= 1 ? 5 : 4;
    for (i = 0; i < N; i++) { hist.push(nn); var nlag = i - nd >= 0 ? hist[i - nd] : hist[0];
      var drive = hk(nlag, Kfb, P, false); m += dt * (drive - m); c += dt * (m - c); nn += dt * (c - nn); if (i % 5 === 0) tr.push(nn); }
    return {lines: [tr], lo: 0, hi: 1, loop: true};
  }
  function simHoldFade() {                                   // holds, then fades: a bistable hold eroded by a slow running total
    var x = SB, p = SB, s = 0, dt = 0.02, N = Math.round(120 / dt), tr = [], i;
    for (i = 0; i < N; i++) { var t = i * dt; x += dt * (SB * (BAS + (1 - BAS) * hup(p)) / (1 + (s / 3.0) * (s / 3.0)) - x);
      p += dt * (SB * hup(x) - p); s += dt * (t > 25 ? x / 70.0 : 0); if (i % 5 === 0) tr.push(x); }
    return {lines: [tr], lo: 0, hi: SB};
  }
  function simAdapt() {                                      // adapts exactly: integral feedback; a step in, a dip, exact return (start at the set point so it reads flat first)
    var A = 1 / 3, m = 1.653, dt = 0.02, N = Math.round(100 / dt), tr = [], i;
    for (i = 0; i < N; i++) { var t = i * dt, L = t < 28 ? 0 : 5; var z = 2 * (m - 2) - Math.log(1 + L);
      A = 1 / (1 + Math.exp(-z)); m += dt * (0.1 - 0.3 * A); m = Math.max(0, Math.min(8, m)); if (i % 5 === 0) tr.push(A); }
    return {lines: [tr], lo: 0, hi: 1};
  }
  function simAccum() {                                      // adds up, commits: a running total of a pulse feeds a switch, and it flips
    var x = 5 * 0.05, y = 0, I = 0, dt = 0.01, N = Math.round(24 / dt), tr = [], i;
    var swh = function (yy) { return 0.05 + 0.95 * yy * yy * yy / (1 + yy * yy * yy); };
    for (i = 0; i < N; i++) { var t = i * dt, on = t >= 1 && t < 7; I += dt * (on ? 0.2 : 0);
      x += dt * (5 * swh(y) - x); y += dt * (I * x - y) / 0.2; if (i % 2 === 0) tr.push(x); }
    return {lines: [tr], lo: 0, hi: 5};
  }
  function simCount() {                                      // counts: a bare running total, no loop to stop it
    var x = 0, dt = 0.1, N = Math.round(60 / dt), tr = [], i;
    for (i = 0; i < N; i++) { x += dt * 0.08; if (i % 2 === 0) tr.push(x); }
    return {lines: [tr], lo: 0, hi: 5};
  }
  function simFor(word, n, k, j) {
    var a = n - k;
    if (word === 'holds two states') return simBistable();
    if (word === 'ticks' || word === 'fires and resets') return simRing(k, a);
    if (word === 'holds, then fades') return simHoldFade();
    if (word === 'adapts exactly') return simAdapt();
    if (word === 'adds up, commits') return simAccum();
    if (word === 'counts') return simCount();
    return null;                                             // unknown behaviour: fall back to the static glyph (no claim beyond the trace)
  }
  var SW = 232, SH = 56, PADX = 6, PADT = 9, PADB = 11;
  function strokePts(tr, lo, hi) {
    var w = SW - 2 * PADX, h = SH - PADT - PADB;
    return tr.map(function (v, i) {
      var y = PADT + h * (1 - (v - lo) / (hi - lo + 1e-9));
      return (PADX + w * i / (tr.length - 1)).toFixed(1) + ',' + Math.max(PADT, Math.min(PADT + h, y)).toFixed(1);
    });
  }
  // start the strip in a pinned card; one rAF per card, cancelled by stop(). Honours prefers-reduced-motion (draws whole, still).
  function play(card) {
    stop(card);
    var box = card.querySelector('.ec-sim'); if (!box) return;
    var g = box.querySelector('.ec-sim-g'); if (!g) return;
    var pred = !!box.dataset.pred, col = pred ? 'var(--muted)' : 'var(--ink)', da = pred ? ' stroke-dasharray="4 3"' : '';
    var sim = simFor(box.dataset.word, +box.dataset.n, +box.dataset.k, +box.dataset.j);
    if (!sim) { g.innerHTML = '<path d="' + tracePath(box.dataset.word, PADX + 6, (SH - 16) / 2) + '" fill="none" stroke="' + col + '" stroke-width="1.6" stroke-linecap="round"' + da + '/>'; return; }
    var pts = sim.lines.map(function (tr) { return strokePts(tr, sim.lo, sim.hi); });
    var base = '<line x1="' + PADX + '" y1="' + (SH - PADB) + '" x2="' + (SW - PADX) + '" y2="' + (SH - PADB) + '" stroke="var(--rule)" stroke-width="1"/>';
    var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    function render(head) {
      var s = base, dot = '';
      pts.forEach(function (line, li) {
        var dash = li === 1 ? ' stroke-dasharray="5 4"' : da, sw = li === 0 ? 1.8 : 1.4;
        var up = still ? line : line.slice(0, Math.max(2, Math.round(head * (line.length - 1)) + 1));
        s += '<polyline points="' + line.join(' ') + '" fill="none" stroke="' + col + '" stroke-width="' + sw + '" opacity="0.2" stroke-linecap="round"' + dash + '/>';
        s += '<polyline points="' + up.join(' ') + '" fill="none" stroke="' + col + '" stroke-width="' + sw + '" stroke-linecap="round"' + dash + '/>';
        if (!still && up.length) { var p = up[up.length - 1].split(','); dot += '<circle cx="' + p[0] + '" cy="' + p[1] + '" r="2.4" fill="' + col + '"/>'; }
      });
      g.innerHTML = s + dot;
    }
    if (still) { render(1); return; }
    var dur = sim.loop ? 2600 : 3400, t0 = null;
    function frame(t) {
      if (!card.classList.contains('pinned') || !document.body.contains(box)) { card._raf = null; return; }
      if (t0 === null) t0 = t;
      render(((t - t0) % dur) / dur);
      card._raf = requestAnimationFrame(frame);
    }
    card._raf = requestAnimationFrame(frame);
  }
  function stop(card) { if (card && card._raf) { cancelAnimationFrame(card._raf); card._raf = null; } }
  return {html: html, place: place, trace: trace, tracePath: tracePath, TRACE: TRACE, play: play, stop: stop};
})();
</script>"""
    )


def periodic_table(elements: list[dict], found_top: list, found_rest: list) -> str:
    """The loop table as one figure: a k-by-j block per loop count (k across: loops that brake; j down: loops
    through a running total), each element a tile showing what it does; point at one for its card.
    The axes follow chart practice, each named once outside the tiles. Rows share one y axis down the left:
    "running totals", a tick at every row from 0 and a line from the 0 row to the last (row j lines up across all
    blocks). Columns are a grouped axis along the top: "loops" as a bracket over each block numbered 1 to 3, and
    "brakes" as a tick per column numbered from 0 in every block (brakes restart per block). Element 0 has no
    loop, so nothing to brake or to run through a running total: it sits apart, below the axes, as "no loop".
    The second y axis (pt-y2) is drawn only where the 3-loop block wraps onto its own line, on a phone."""
    by = {(e['n'], e['k'], e['j']): e for e in elements}

    def counted(e):
        """A tile's count: groups of related models, then every model in brackets where the two differ."""
        return str(e['groups']) + (f'<i>({e["count"]})</i>' if e['count'] != e['groups'] else '')

    def tile(e):
        bottom = counted(e) if e['status'] == 'found' else '?'
        pred = e['predicted'] and e['status'] != 'found'
        # a filled corner marker on the three elements the article walks through
        walk = e.get('walk')
        mark = '<span class="pt-walk" aria-hidden="true">▸</span>' if walk else ''
        walked = ', walked through in the article' if walk else ''
        return (
            f'<button type="button" class="pt-el pt-{e["status"]}{" pt-worked" if walk else ""}" data-i="{elements.index(e)}" '
            f'aria-label="element {e["num"]}, {e["name"]}, {e["statusText"]}{walked}">'
            f'{mark}<span class="pt-n">{e["num"]}</span><span class="pt-sig">{e["sigShort"]}</span><span class="pt-sym">{e["symHtml"]}</span>'
            f'<span class="pt-tr" aria-hidden="true">{trace_svg(e["traces"][-1] if pred else e["traces"][0], pred)}</span>'
            f'<span class="pt-c">{bottom}</span></button>'
        )

    def yaxis(cls, titled):
        ticks = ''.join(f'<span>{j}</span>' for j in range(4))
        top = (
            '<p class="pt-ax pt-ax-t">loops</p><p class="pt-ax pt-ax-t">brakes</p>'
            if titled
            else '<p class="pt-ax pt-ax-t"></p><p class="pt-ax pt-ax-t"></p>'
        )
        title = '<p class="pt-ax pt-ax-yt">running totals</p>' if titled else ''
        return f'<div class="pt-yaxis {cls}" aria-hidden="true">{top}<div class="pt-ax-r">{title}<p class="pt-ax pt-ax-rt">{ticks}</p></div></div>'

    blocks = [yaxis('pt-y1', True)]
    for n in range(1, 4):
        tiles = [tile(by[(n, k, j)]) for j in range(n + 1) for k in range(n + 1)]
        cols = f'grid-template-columns: repeat({n + 1}, var(--tile))'
        axes = (
            f'<p class="pt-ax pt-ax-g"><b aria-hidden="true">{n}</b><span class="pt-ax-sr">{n} loop{"s" if n > 1 else ""}</span></p>'
            f'<p class="pt-ax pt-ax-k" style="{cols}" aria-hidden="true">{"".join(f"<span>{k}</span>" for k in range(n + 1))}</p>'
        )
        if n == 3:
            blocks.append(yaxis('pt-y2', False))
        blocks.append(
            f'<div class="pt-block pt-b{n}">{axes}<div class="pt-grid" style="{cols}">{"".join(tiles)}</div></div>'
        )
    zero = f'<div class="pt-zero"><p class="pt-ax pt-ax-z">no loop</p>{tile(by[(0, 0, 0)])}</div>'
    s8 = by[(2, 1, 0)]
    keybox = (
        '<div class="pt-keybox"><p class="pt-h"><b>how to read a tile</b></p><div class="pt-anat">'
        f'<span class="pt-el pt-found pt-big" aria-hidden="true"><span class="pt-n">{s8["num"]}</span><span class="pt-sig">{s8["sigShort"]}</span>'
        f'<span class="pt-sym pt-sample">{s8["symHtml"]}</span><span class="pt-tr">{trace_svg(s8["traces"][0])}</span><span class="pt-c">{counted(s8)}</span></span>'
        '<span class="pt-a" style="top: 0">element number</span>'
        '<span class="pt-a" style="top: 18px"><span class="sp">+</span> self-feeding, <span class="sn">&#8722;</span> brake, &#8747; running total</span>'
        f'<span class="pt-a" style="top: 42px">symbol: {s8["sym"]}, {s8["name"]}</span>'
        '<span class="pt-a" style="top: 74px">what it does (dashed: predicted)</span>'
        '<span class="pt-a" style="top: 108px">groups found (models); ? if none yet</span></div></div>'
    )
    blocks.insert(3, keybox)
    html_ = ''.join(blocks)
    data = json.dumps(elements, separators=(',', ':'))
    js = (
        """<script>
(function () {
  var E = """
        + data
        + """, box = document.getElementById('ptable'), card = document.getElementById('pt-card'), pinned = -1;
  function unpress() { [].forEach.call(box.querySelectorAll('.pt-el[data-i]'), function (x) { x.setAttribute('aria-pressed', 'false'); }); }
  function show(b) {
    if (!b) { card.classList.remove('on'); ElCard.stop(card); return; }
    card.innerHTML = ElCard.html(E[+b.dataset.i]);
    card.classList.add('on');
    card.classList.toggle('pinned', pinned >= 0);   // a hover card peeks; a pinned card reads in full
    if (pinned >= 0) ElCard.play(card); else ElCard.stop(card);   // the live strip runs only in a pinned card
    // the card may use the page margins beside the figure (room) and lands where it covers the fewest tiles
    var br = box.getBoundingClientRect(), r = b.getBoundingClientRect();
    var vw = document.documentElement.clientWidth, room = Math.max(0, Math.min(br.left, vw - br.right) - 8);
    var avoid = [].map.call(box.querySelectorAll('.pt-el[data-i]'), function (t) { var q = t.getBoundingClientRect(); return [q.left - br.left + room, q.top - br.top, q.width, q.height]; });
    ElCard.place(card, r.left - br.left + r.width / 2 + room, r.top - br.top + r.height / 2, r.width / 2 + 8, box.clientWidth + 2 * room, Math.max(box.clientHeight, card.offsetHeight), avoid, r.height / 2 + 8);
    if (card.style.left) card.style.left = (parseFloat(card.style.left) - room) + 'px';
  }
  // only real tiles (data-i) open a card; the sample tile in the key is a picture
  box.addEventListener('pointerover', function (ev) { var b = ev.target.closest('.pt-el[data-i]'); if (b && pinned < 0) show(b); });
  box.addEventListener('pointerleave', function () { if (pinned < 0) show(null); });
  box.addEventListener('focusin', function (ev) { var b = ev.target.closest('.pt-el[data-i]'); if (b) show(b); });
  box.addEventListener('click', function (ev) {
    if (card.contains(ev.target)) return;
    var b = ev.target.closest('.pt-el[data-i]');
    if (!b) { pinned = -1; show(null); unpress(); return; }
    pinned = pinned === +b.dataset.i ? -1 : +b.dataset.i; show(pinned < 0 ? null : b);
    [].forEach.call(box.querySelectorAll('.pt-el[data-i]'), function (x) { x.setAttribute('aria-pressed', String(+x.dataset.i === pinned)); });
  });
  // Escape anywhere, or a click outside the figure, lets a pinned card go
  document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && pinned >= 0) { pinned = -1; show(null); unpress(); } });
  document.addEventListener('click', function (ev) { if (pinned >= 0 && !box.contains(ev.target)) { pinned = -1; show(null); unpress(); } });
})();
</script>"""
    )
    tile = lambda cls: f'<span class="pt-key pt-{cls}" aria-hidden="true"></span>'
    key = (
        f'<div class="pt-legend"><span>{tile("found")}found in published cell models: groups (models)</span>'
        f'<span>{tile("known")}known from experiments, not in the models</span>'
        f'<span>{tile("candidate")}blank: <a href="#loose-reading">a looser test</a> finds candidates</span>'
        f'<span>{tile("blank")}blank: nothing found yet</span>'
        f'<span><span class="pt-walk-key" aria-hidden="true">▸</span> walked through in the article</span></div>'
    )
    gaps = (
        f'<p class="pt-gap"><span><b>{found_top[0]}/{found_top[1]}</b> found with no running total (top rows)</span>'
        f'<span><b>{found_rest[0]}/{found_rest[1]}</b> found with one or more (rows below)</span></p>'
    )
    return (
        f'<div class="interactive ptable" id="ptable"><div class="pt-blocks">{html_}</div>{zero}{gaps}{key}'
        f'<div class="pt-card ecard" id="pt-card" role="status" aria-live="polite"></div></div>' + js
    )


def hero(elements: list[dict]) -> str:
    """elements: dicts as for periodic_table, plus i (index in row) and L (row length). Returns the hero figure."""
    W = 720
    body, height = hero_frame(elements, W, HERO['phi'])
    pts, line = hero_world(elements)
    data = {'el': elements, 'pts': pts, 'line': line, 'H': HERO}
    svg = (
        f'<svg id="hero-svg" viewBox="0 0 {W} {height:.0f}" role="img" tabindex="0" '
        f'aria-label="The loop table drawn as a spiral cone, one turn per row of 4, 9 and 16 elements, with the elements that curated models occupy filled and sized by count. Drag to turn, tap an element to read it" '
        f'font-size="12"><g id="hero-g">{body}</g></svg>'
    )
    js = (
        """<script>
(function () {
  var D = """
        + json.dumps(data, separators=(',', ':'))
        + """;
  var H = D.H, svg = document.getElementById('hero-svg'), g = document.getElementById('hero-g'), card = document.getElementById('hero-card');
  var W = 0, S, cx, top, height, phi = H.phi, hover = -1, pinned = -1, drag = null, vel = 0, speed = 0, seen = true, last = null, lastMove = 0, turned = false;
  var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var e = H.tilt, ce = Math.cos(e), se = Math.sin(e), rmax = H.r0 + H.b * 2.92, P = [];
  function layout() {
    cx = W < 560 ? (W - H.lab - 8) / 2 : W / 2; S = Math.min((Math.min(cx, W - cx - H.lab - 8) - 14) / 1.05, H.smax); top = -H.apex * ce * S + 26;
    height = top + (H.hs * 2.92 * ce + rmax * se) * S + 28;
  }
  function proj(p) {
    var a = (p[1] + phi) * Math.PI / 180, X = p[0] * Math.sin(a), Z = -p[0] * Math.cos(a);
    return [cx + X * S, top + (p[2] * ce + Z * se) * S, Z * ce - p[2] * se, Z];
  }
  function draw() {
    var items = [], i, q = D.line.map(proj), on = pinned >= 0 ? pinned : hover;
    for (i = 0; i + 1 < q.length; i++) {
      var f = ((q[i][3] + q[i + 1][3]) / 2 / rmax + 1) / 2;
      items.push([(q[i][2] + q[i + 1][2]) / 2, '<line x1="' + q[i][0].toFixed(1) + '" y1="' + q[i][1].toFixed(1) + '" x2="' + q[i + 1][0].toFixed(1) + '" y2="' + q[i + 1][1].toFixed(1) +
        '" stroke="var(--muted)" stroke-width="' + ((1.1 + 1.4 * f) * S / 200).toFixed(2) + '" stroke-linecap="round" opacity="' + (0.22 + 0.73 * f).toFixed(2) + '"/>']);
    }
    P = [];
    D.pts.forEach(function (p, j) {
      var c = proj(p), f = p[0] ? (c[3] / rmax + 1) / 2 : 1, k = 0.9 + 0.2 * f, el = D.el[j], n = el.status === 'found' ? el.count : 0, rr, body;
      if (n) {
        rr = (2.4 + 1.15 * Math.sqrt(Math.min(n, 100))) * S / 200 * k;
        body = '<circle cx="' + c[0].toFixed(1) + '" cy="' + c[1].toFixed(1) + '" r="' + rr.toFixed(1) + '" fill="var(--accent)" opacity="' + (0.62 + 0.38 * f).toFixed(2) + '"/>';
      } else {
        rr = Math.max(2.6, 3.2 * S / 200) * k;
        body = '<circle cx="' + c[0].toFixed(1) + '" cy="' + c[1].toFixed(1) + '" r="' + rr.toFixed(1) + '" fill="var(--paper)" stroke="var(--muted)" stroke-width="1.2" opacity="' + (0.5 + 0.5 * f).toFixed(2) + '"/>';
      }
      if (j === on) body += '<circle cx="' + c[0].toFixed(1) + '" cy="' + c[1].toFixed(1) + '" r="' + (rr + 4).toFixed(1) + '" fill="none" stroke="var(--ink)" stroke-width="2"/>';
      P.push([c[0], c[1], rr]);
      items.push([c[2] + 0.001, body]);
    });
    items.sort(function (a, b) { return a[0] - b[0]; });
    // each row label sits 21 px beyond its own turn; the hint stays until the reader turns the cone or opens a card
    var labs = [[0, 'no loop'], [1, '1 loop'], [2, '2 loops'], [3, '3 loops']].map(function (r) {
      var y = top + (r[0] ? H.hs * (r[0] - 0.5) : H.apex) * ce * S + 4;
      return '<text x="' + (cx + (H.r0 + H.b * (r[0] + 0.1)) * S + 21).toFixed(1) + '" y="' + y.toFixed(1) + '" fill="var(--muted)">' + r[1] + '</text>';
    }).join('');
    if (!turned) labs += '<text x="0" y="' + (height - 8).toFixed(1) + '" fill="var(--muted)">drag to turn, tap an element</text>';
    g.innerHTML = items.map(function (t) { return t[1]; }).join('') + labs;
    if (on >= 0) placeCard(on);
  }
  function placeCard(j) { var k = svg.getBoundingClientRect().width / W; ElCard.place(card, P[j][0] * k, P[j][1] * k, P[j][2] * k + 13, svg.clientWidth, Math.max(svg.clientHeight, card.offsetHeight)); }
  function say(j) {
    if (j < 0 || !P[j]) { card.classList.remove('on'); ElCard.stop(card); return; }
    card.innerHTML = ElCard.html(D.el[j]); card.classList.add('on'); card.classList.toggle('pinned', pinned >= 0); placeCard(j);
    if (pinned >= 0) ElCard.play(card); else ElCard.stop(card);   // the live strip runs only in a pinned card
  }
  function size() {
    var w = Math.round(svg.parentNode.getBoundingClientRect().width);
    if (!w || w === W) return;
    W = w; layout(); svg.setAttribute('viewBox', '0 0 ' + W + ' ' + Math.round(height)); svg.style.height = Math.round(height) + 'px'; draw();
  }
  function pick(ev) {
    var b = svg.getBoundingClientRect(), x = (ev.clientX - b.left) * W / b.width, y = (ev.clientY - b.top) * W / b.width, best = -1, bd = 1e9;
    P.forEach(function (p, j) { var d = Math.hypot(p[0] - x, p[1] - y); if (d < Math.max(22, p[2] + 7) && d < bd) { bd = d; best = j; } });
    return best;
  }
  // drag turns the cone and lets it coast; a tap on an element pins its card; hovering shows it
  var downX = 0, moved = false;
  svg.addEventListener('pointerdown', function (ev) { drag = ev.clientX; downX = ev.clientX; moved = false; vel = 0; lastMove = ev.timeStamp; svg.setPointerCapture(ev.pointerId); });
  svg.addEventListener('pointermove', function (ev) {
    if (drag !== null) {
      var dx = ev.clientX - drag, dt = Math.max(1, ev.timeStamp - lastMove);
      if (Math.abs(ev.clientX - downX) > 4) { moved = true; turned = true; }
      phi += dx * 0.5; vel = dx * 0.5 / dt; drag = ev.clientX; lastMove = ev.timeStamp; draw(); return;
    }
    if (pinned >= 0) return;
    var j = pick(ev); if (j !== hover) { hover = j; svg.classList.toggle('over', j >= 0); draw(); say(j); }
  });
  svg.addEventListener('pointerup', function (ev) {
    drag = null;
    if (!moved) { var j = pick(ev); pinned = j === pinned ? -1 : j; hover = -1; if (pinned >= 0) turned = true; draw(); say(pinned); vel = 0; }
  });
  svg.addEventListener('pointerleave', function () { svg.classList.remove('over'); if (drag === null && pinned < 0) { hover = -1; draw(); say(-1); } });
  svg.addEventListener('keydown', function (ev) {
    if (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight') { ev.preventDefault(); turned = true; phi += ev.key === 'ArrowLeft' ? -12 : 12; draw(); }
    else if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') { ev.preventDefault(); pinned = ((pinned < 0 ? (ev.key === 'ArrowDown' ? -1 : 0) : pinned) + (ev.key === 'ArrowDown' ? 1 : D.el.length - 1)) % D.el.length; draw(); say(pinned); }
    else if (ev.key === 'Escape') { pinned = -1; hover = -1; draw(); say(-1); }
  });
  // a pinned card is part of the stage: focus leaving the stage (a tap outside, Tab away) lets it go, a tap on the card keeps it
  var stage = svg.parentNode;
  stage.addEventListener('focusout', function (ev) { if (!ev.relatedTarget || !stage.contains(ev.relatedTarget)) { pinned = -1; hover = -1; draw(); say(-1); } });
  document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && pinned >= 0) { pinned = -1; hover = -1; draw(); say(-1); } });
  if ('IntersectionObserver' in window) new IntersectionObserver(function (es) { seen = es[0].isIntersecting; }).observe(svg);
  function tick(t) {
    var dt = last === null ? 0 : Math.min(50, t - last); last = t;
    if (seen && drag === null && !document.hidden) {
      var idle = hover < 0 && pinned < 0 && !still;
      speed += ((idle ? 0.006 : 0) - speed) * Math.min(1, dt / 400);
      vel *= Math.pow(0.995, dt);
      if (Math.abs(vel) > 0.0005 || Math.abs(speed) > 0.0002) { phi += (vel + speed) * dt; draw(); }
    }
    requestAnimationFrame(tick);
  }
  if ('ResizeObserver' in window) new ResizeObserver(size).observe(svg.parentNode); else window.addEventListener('resize', size);
  size();
  requestAnimationFrame(tick);
})();
</script>"""
    )
    orb = '<svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><circle cx="9" cy="9" r="7" fill="var(--accent)"/></svg>'
    ring = '<svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><circle cx="9" cy="9" r="3.6" fill="var(--paper)" stroke="var(--muted)" stroke-width="1.2"/></svg>'
    return (
        f'<figure class="hero" id="hero"><div class="hero-stage">{svg}<div class="hero-card ecard" id="hero-card" role="status" aria-live="polite" tabindex="-1"></div></div>'
        f'<figcaption class="hero-key"><span class="key">one turn per row: 4, 9 and 16 elements</span>'
        f'<span class="key">{orb}found, sized by how many</span>'
        f'<span class="key">{ring}not found yet</span></figcaption></figure>' + js
    )
