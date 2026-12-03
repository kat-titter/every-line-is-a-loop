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
import pathlib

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
    var word = still ? (Math.abs(runs[0][runs[0].length - 1] - runs[1][runs[1].length - 1]) > 1 ? 'bistable' : 'stable steady state') : 'sustained oscillation';
    document.getElementById('lt-out').textContent = word + {'bistable': ': a switch', 'stable steady state': ': one state', 'sustained oscillation': ': a clock'}[word];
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
    // the tile's trace for 'perfect adaptation', 8 px before the label
    var t = document.getElementById('cc-lt');
    document.getElementById('cc-glyph').innerHTML = '<path d="' + ElCard.tracePath('perfect adaptation', W - 18 - t.getComputedTextLength() - 40, 34) +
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
EX_ROWS = [  # (the census's behaviour name, a plain gloss of its rule in Supplement C); the row shows field()
    ('ticks', 'keeps a steady rhythm'),
    ('holds two states', 'rests in one of two or more states'),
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
        tr = f'<th scope="row">{trace_svg(d)}<span class="ex-rn"><b>{field(d)}</b><i>{gloss}</i></span></th>'
        for c, lab in EX_COLS:
            loops = 'too many loops to list' if c == 'x' else f'{lab} loops'
            tr += btn(i, c, cell.get((d, c), 0), f'{field(d)}, {loops}')
        tr += btn(i, '', sum(v for (dd, _), v in cell.items() if dd == d), field(d))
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
    if (a) out.push('<span class="sp">' + a + ' positive</span>');
    if (b) out.push('<span class="sn">' + b + ' negative</span>');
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


TRACE = {  # each behaviour's glyph, keyed by its label in the field's terms (Kat, 2026-12-02: "every label")
    'sustained oscillation': 'M1 8Q4 1 7 8T13 8T19 8T25 8T31 8',
    'multistable': 'M1 8C8 8 10 2.5 31 2.5M1 8C8 8 10 13.5 31 13.5',
    'bistable': 'M1 8C8 8 10 2.5 31 2.5M1 8C8 8 10 13.5 31 13.5',
    'stable steady state': 'M1 2C7 13 14 12.5 31 12.5',
    'damped oscillation': 'M1 8Q3.5 0 6 8T11 8Q13.5 3.5 16 8T21 8Q23 6.5 25 8L31 8',
    'continuum of steady states': 'M1 3H31M1 8H31M1 13H31',
    'unbounded growth': 'M1 14C14 14 24 10 31 1',
    'externally forced': 'M1 13H7V3H13V13H19V3H25V13H31',
    'integrates': 'M1 14L31 2',
    'relaxation oscillation': 'M1 13Q6 12 8 3L9 13Q14 12 16 3L17 13Q22 12 24 3L25 13',
    'transient memory': 'M1 13H5V3H17C23 3 25 13 31 13',
    'perfect adaptation': 'M1 12H8V3C13 3 17 12 31 12',
    # the integral-loop headlines: the parent's behaviour plus what the integrator changes (analysis/elements.headline)
    'dose integration, then switching': 'M1 14L17 9L19 2H31',
    'timer': 'M1 13H4V3H22V13H31',
    'dose integration, then timer': 'M1 14L9 11L11 3H22V13H31',
    'spikes, period adapts perfectly': 'M1 13Q5 12 7 3L8 13Q10 12 11 3L12 13Q14 12 15 3L16 13Q20 12 22 3L23 13Q27 12 29 3L30 13',
    'oscillates, mean adapts perfectly': 'M1 10Q3 4 5 10T9 10Q11 1 13 7T17 7Q19 3 21 9T25 10T29 10',
}
# The census writes its behaviours under its own names (results/*.jsonl, build_post.what_it_does); labels show the
# field's term for each. FIELD is that one map; TRACE also answers to the census names, so every lookup still draws.
FIELD = {
    'ticks': 'sustained oscillation', 'holds two states': 'multistable', 'settles': 'stable steady state',
    'rings, then settles': 'damped oscillation', 'settles anywhere': 'continuum of steady states',
    'never settles': 'no steady state', 'grows without limit': 'unbounded growth', 'driven from outside': 'externally forced',
    'counts': 'integrates', 'fires and resets': 'relaxation oscillation', 'holds, then fades': 'transient memory',
    'adapts exactly': 'perfect adaptation', 'adds up, commits': 'dose integration, then switching',
}
TRACE.update({k: TRACE[v] for k, v in FIELD.items() if v in TRACE})


def field(word: str) -> str:
    """The field's term for a census behaviour name (the name itself when it already is one)."""
    return FIELD.get(word, word)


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
    sims = (pathlib.Path(__file__).with_name('elcard_sims.js')).read_text(encoding='utf-8')
    return (
        '<script>\n'
        + sims
        + """</script>
<script>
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
  // Every line end has its own spot on a node's rim, so no two heads ever meet: a line leaves its node at angle a1 and
  // reaches the next at angle a2 (each measured at its own node, pointing out), just outside the rim (a circle of radius
  // 11, or the 22 px square of a running total). The line is a cubic whose ends leave halfway between straight out of the
  // rim and straight along the line, so each head points near its node's centre and no line wiggles.
  function rim(x, y, a, sq, gap) { var r = (sq ? 11 / Math.max(Math.abs(Math.cos(a)), Math.abs(Math.sin(a))) : 11) + gap; return [x + Math.cos(a) * r, y + Math.sin(a) * r]; }
  function pt(p) { return p[0].toFixed(1) + ' ' + p[1].toFixed(1); }
  function unit(x, y) { var l = Math.hypot(x, y); return [x / l, y / l]; }
  function edge(x1, y1, a1, sq1, x2, y2, a2, sq2, kind) {
    var s = rim(x1, y1, a1, sq1, 1.5), e = rim(x2, y2, a2, sq2, 2.5), L = Math.min(26, 0.32 * Math.hypot(e[0] - s[0], e[1] - s[1]));
    var ch = unit(e[0] - s[0], e[1] - s[1]), d1 = unit(Math.cos(a1) + ch[0], Math.sin(a1) + ch[1]), d2 = unit(Math.cos(a2) - ch[0], Math.sin(a2) - ch[1]);
    var c1 = [s[0] + d1[0] * L, s[1] + d1[1] * L], c2 = [e[0] + d2[0] * L, e[1] + d2[1] * L];
    // the head is the page's shared marker: fx-arrow activates, fx-bar represses
    return '<path d="M' + pt(s) + 'C' + pt(c1) + ' ' + pt(c2) + ' ' + pt(e) +
      '" fill="none" stroke="' + (kind === 'act' ? 'var(--ink)' : 'var(--accent2-text)') + '" stroke-width="1.4" marker-end="url(#' + (kind === 'act' ? 'fx-arrow' : 'fx-bar') + ')"/>';
  }
  // a running total is a square in its own shade of one blue (total 1 lightest), the same shade as its line in the detail plot
  function node(x, y, lab, integ) {
    return integ
      ? '<rect x="' + (x - 11) + '" y="' + (y - 11) + '" width="22" height="22" rx="4" fill="var(--tot-tint)" stroke="var(--tot' + integ + ')" stroke-width="2"/>' +
        '<text x="' + x + '" y="' + (y + 5) + '" text-anchor="middle" font-size="16" font-style="italic" style="font-family: var(--serif)" fill="var(--tot' + integ + ')">∫</text>'
      : '<circle cx="' + x + '" cy="' + y + '" r="11" fill="var(--paper)" stroke="var(--muted)" stroke-width="1.4"/>' +
        '<text x="' + x + '" y="' + (y + 4.5) + '" text-anchor="middle" font-size="12" font-weight="600" fill="var(--ink)">' + lab + '</text>';
  }
  function glyph(n, k, j) {
    var out = '', H, i, D = Math.PI / 180;
    if (!n) {
      H = 30;
      out = edge(18, 15, 0, 0, 70, 15, Math.PI, 0, 'act') + edge(70, 15, 0, 0, 122, 15, Math.PI, 0, 'act') + node(18, 15, 'X') + node(70, 15, 'Y') + node(122, 15, 'Z');
      return '<svg width="140" height="' + H + '" viewBox="0 0 140 ' + H + '" aria-hidden="true">' + out + '</svg>';
    }
    H = n === 1 ? 44 : n === 2 ? 80 : 112;
    var ys = n === 1 ? [H / 2] : n === 2 ? [H / 2 - 20, H / 2 + 20] : [H / 2 - 38, H / 2, H / 2 + 38], hx = 18, sx = 112, nodes = node(hx, H / 2, 'X');
    // X's right side holds 2n ends, evenly spread over a fan (50, 120 or 150 degrees), top to bottom: each loop's way back
    // (a head) just above its way out (a tail), so the heads on X sit two steps apart. A partner holds its two ends 28
    // degrees either side of the line to X: the way back leaves from above, the way out lands below.
    var fan = (n === 1 ? 50 : n === 2 ? 120 : 150) * D, step = fan / (2 * n - 1);
    for (i = 0; i < n; i++) {
      var brake = i >= n - k, integ = i >= n - j ? i - (n - j) + 1 : 0, back = Math.atan2(H / 2 - ys[i], hx - sx);
      var aBack = -fan / 2 + 2 * i * step, aOut = aBack + step;
      out += edge(hx, H / 2, aOut, 0, sx, ys[i], back - 28 * D, integ, 'act') + edge(sx, ys[i], back + 28 * D, integ, hx, H / 2, aBack, 0, brake ? 'rep' : 'act');
      nodes += node(sx, ys[i], 'YZW'[i], integ);
    }
    return '<svg width="140" height="' + H + '" viewBox="0 0 140 ' + H + '" aria-hidden="true">' + out + nodes + '</svg>';
  }
  var STATUS = {found: function (e) { return (e.groups === e.count ? '' : e.groups + (e.groups === 1 ? ' group, ' : ' groups, ')) + e.count + (e.count === 1 ? ' curated model' : ' curated models'); },
                known: function () { return 'known from experiments'; }, candidate: function (e) { return e.note || 'candidates to check'; },
                blank: function () { return 'not found yet'; }};
  // the loop in words, the way Figure 6 gives a chemical element its shape line (sodium: "1 outer electron")
  function shapeWords(e) {
    if (!e.n) return 'no loop; an integrator, no feedback';
    var amp = e.n - e.k, parts = [e.n + (e.n > 1 ? ' feedback loops' : ' feedback loop')];
    if (amp && e.k) parts.push(amp + ' positive, ' + e.k + ' negative');
    else if (e.k) parts.push(e.k > 1 ? 'all negative' : 'negative');
    else parts.push(e.n > 1 ? 'all positive' : 'positive');
    if (e.j) parts.push(e.j > 1 ? e.j + ' through integrators' : 'one through an integrator');
    return parts.join(' \u00b7 ');
  }
  // one card, read like a chemical element in Figure 6: shape, then behaviour. The card stays short: once pinned it adds
  // the headline trace and one button into the element's detail (a dialog with the circuit run large, see detail()).
  var REG = {};
  function head(e) {
    // a count that the explorer can list is a link to that list (the models on this square); it works once the card is pinned
    var st = STATUS[e.status](e), lab = e.symHtml.replace(/<[^>]+>/g, '') + ', ' + e.name;
    if (e.count > 0 && (e.status === 'found' || e.num === 0) && document.getElementById('ex')) st = '<a class="ec-open" href="#ex" data-el="' + e.num + '" data-lab="' + esc(lab) + '">' + st + '</a>';
    return '<div class="ec-top"><span class="ec-k">element ' + e.num + '</span><span class="ec-s ec-' + e.status + '">' + st + '</span></div>' +
      '<p class="ec-t"><span class="ec-sym">' + e.symHtml + '</span>' + esc(e.name) + '</p>';
  }
  // the shape names its hub once, where the reader first meets the letters (Kat, 2026-12-02: "what exactly is signal?")
  function shape(e, plot) {
    var hub = e.n ? 'X is the hub molecule its loops share' + (plot ? '; the plot follows how much X there is.' : '.') : 'X, Y and Z are molecules in a chain; each switches on the next.';
    return '<p class="ec-fh">shape</p><div class="ec-glyph" role="img" aria-label="' + esc(e.sig) + '">' + glyph(e.n, e.k, e.j) +
      '<p class="ec-key"><span class="sp">\u2192 activates</span><span class="sn">\u22a3 inhibits</span>' + (e.j ? '<span class="st">\u222b integrator' + (e.j > 1 ? 's, a shade each' : '') + '</span>' : '') + '</p></div>' +
      '<p class="ec-sw">' + esc(shapeWords(e)) + '</p><p class="ec-sw">' + esc(hub) + '</p>';
  }
  function traces(e) {
    return '<ul class="ec-tr">' + e.traces.map(function (w, i) {
      var pred = e.predicted && i > 0;
      return '<li>' + trace(w, pred) + '<span>' + esc(w) + (pred ? ' <i>predicted</i>' : '') + '</span></li>';
    }).join('') + '</ul>';
  }
  function html(e) {
    REG[e.num] = e;
    // the three worked elements lead to their walk-through; the rest open their detail, where the circuit runs large
    var go = e.walk ? '<p class="ec-door"><a href="' + e.walk.href + '">Walk through the ' + esc(e.walk.name) + ' \u2192</a></p>'
      : ElSims.KNOB[e.kind] ? '<p class="ec-door"><button type="button" class="ec-go" data-num="' + e.num + '">Run it, and what decides it \u2192</button></p>' : '';
    return head(e) + shape(e) + '<p class="ec-fh">behaviour</p><p class="ec-d">' + esc(e.does) + '</p>' + traces(e) + go;
  }
  // the detail: the same element, room to read it. Left, shape and behaviour; right, the circuit run large (labelled axes,
  // a key outside the plot, one knob) with the summary under it; then what it could be and the census evidence, as
  // blocks that balance() packs into whichever column is shorter, so neither column ends in a block of empty space.
  function models(list) {   // each census model: its BioModels entry (the model and its SBML) and its paper
    return '<ul class="ed-models">' + list.map(function (m) {
      return '<li><span>' + esc(m[0]) + '</span> <a href="https://www.ebi.ac.uk/biomodels/' + m[1] + '" target="_blank" rel="noopener">BioModels</a>' +
        (m[2] ? ' <a href="' + m[2] + '" target="_blank" rel="noopener">paper</a>' : '') + '</li>';
    }).join('') + '</ul>';
  }
  function detail(e) {
    var k = ElSims.KNOB[e.kind], blank = !e.essay.length && e.could;
    function row(lab, val) { return val ? '<tr><th scope="row">' + lab + '</th><td>' + val + '</td></tr>' : ''; }
    function cap(x) { return x.charAt(0).toUpperCase() + x.slice(1); }   // a method, then what it shows, as two sentences (each text may hold a colon of its own)
    function sent(x) { x = cap(x); return /[.!?]$/.test(x) ? x : x + '.'; }   // every value in a table reads as a sentence: a capital, a full stop (Kat, 2026-12-02)
    function blk(name, body, movable) { return '<div class="ed-blk' + (movable ? ' ed-mv' : '') + '" data-b="' + name + '">' + body + '</div>'; }
    // one summary, the same rows in the same order in every element (a row with nothing to say is left out); an element
    // not found yet adds a second table in the same style, what it could be, which balance() may move apart from the first
    var t = e.test || [];
    var sum = '<p class="ec-fh">summary</p><table class="ed-sum"><tbody>' + row('permits', esc(sent(e.permits))) + row('decided by', esc(sent(e.decided))) +
      row('integral loops', e.totals ? esc(sent(e.totals)) : '') + row('test it with', t[0] ? esc(cap(t[0][0]) + '. ' + cap(t[0][1])) : '') + row('build it with', t[1] ? esc(cap(t[1][0]) + '. ' + cap(t[1][1])) : '') + '</tbody></table>';
    var ifx = blank ? '<p class="ec-fh">if it exists</p><table class="ed-sum"><tbody>' + row('could explain', esc(cap(e.could)) + ' <span class="ed-q">(speculative)</span>.') +
      row('why not found', esc(sent(e.missed))) + row('look next', esc(sent(e.next))) + '</tbody></table>' : '';
    var sim = '<div class="ed-sim ec-sim" data-kind="' + e.kind + '" data-n="' + e.n + '" data-k="' + e.k + '" data-j="' + e.j + '" data-pred="' + (e.predicted ? 1 : '') + '">' +
      '<div class="pane-h"><output class="pane-r ec-read" aria-live="polite"></output></div>' +
      '<svg class="ed-plot" role="img" aria-label="' + esc('A small circuit with ' + shapeWords(e) + ', run in the browser: ' + e.word) + '"></svg>' +
      '<p class="ed-key"></p>' +
      '<div class="ec-knob" role="group" aria-label="' + k[0].replace(/<[^>]+>/g, '') + '"><span class="ec-knob-k">' + k[0] + '</span>' +
      '<button type="button" data-v="1" aria-pressed="true">' + esc(k[1]) + '</button><button type="button" data-v="0" aria-pressed="false">' + esc(k[2]) + '</button></div>' +
      '<p class="ed-note">A sketch, not a measurement: a small circuit with this shape, ' + (e.predicted ? 'its behaviour predicted from the shape, ' : '') +
      'run in your browser; the readout is measured from the run. Gene circuits run over minutes to hours, so rather than invent a scale the axes stay in arbitrary units.</p></div>';
    var mv = ifx ? blk('ifexists', ifx, 1) : '';
    if (e.essay.length) mv += blk('function', '<p class="ec-h">function</p><p class="ec-x">' + e.essay.slice(0, 5).map(esc).join(', ') + '</p>', 1);
    else if (!blank && e.look) mv += blk('function', '<p class="ec-h">' + (e.status === 'found' ? 'function' : 'predicted function') + '</p><p class="ec-l">' + esc(e.look) + '</p>', 1);
    if (e.observed.length) mv += blk('observed', '<p class="ec-h">what its curated models do</p><ul class="ec-tr ec-obs">' + e.observed.map(function (d) {
      return '<li>' + trace(d[0]) + '<span>' + esc(d[0]) + '</span><b>' + d[1] + '</b></li>'; }).join('') + '</ul>', 1);
    if (e.examples.length) mv += blk('examples', '<p class="ec-h">example models</p>' + models(e.examples.slice(0, 4)), 1);
    if (e.candidates.length) mv += blk('candidates', '<p class="ec-h">candidates, <a href="#loose-reading">loose reading</a></p>' + models(e.candidates), 1);
    return '<div class="ed-head">' + head(e) + '<button type="button" class="ed-x" aria-label="Close">\u00d7</button></div>' +
      '<div class="ed-body"><div class="ed-col ed-a">' + blk('shape', shape(e, true)) + blk('behaviour', '<p class="ec-fh">behaviour</p><p class="ec-d">' + esc(e.does) + '</p>' + traces(e)) + '</div>' +
      '<div class="ed-col ed-right">' + blk('sim', sim) + blk('summary', sum, 1) + '</div></div><div class="ed-more">' + mv + '</div>';
  }
  // Pack the movable blocks so the two columns end together (Kat, 2026-12-02: "avoid these big blocks of negative
  // space"). The summary goes under the plot or, failing that, under the shape; each other block goes left, right or
  // below both; every arrangement is scored from measured heights, and the plot's height (230 to 440 px) takes up what
  // is left over. Blocks keep their order inside a column. On a phone everything is one column, in reading order.
  function balance(d) {
    var A = d.querySelector('.ed-a'), B = d.querySelector('.ed-right'), more = d.querySelector('.ed-more'), box = d.querySelector('.ec-sim');
    var ORDER = ['summary', 'ifexists', 'function', 'observed', 'examples', 'candidates'];
    var mv = [].slice.call(d.querySelectorAll('.ed-mv')).sort(function (m, n) { return ORDER.indexOf(m.dataset.b) - ORDER.indexOf(n.dataset.b); });
    mv.forEach(function (m) { (m.dataset.b === 'summary' ? B : more).appendChild(m); });
    delete box.dataset.h; if (d._redraw) d._redraw();
    if (matchMedia('(max-width: 760px)').matches || !mv.length) { more.hidden = !more.children.length; return; }   // the dialog's one-column width (build_post CSS)
    var hA = [], hB = [], gap = parseFloat(getComputedStyle(A).rowGap) || 0;
    mv.forEach(function (m) { A.appendChild(m); hA.push(m.offsetHeight); B.appendChild(m); hB.push(m.offsetHeight); more.appendChild(m); });
    var a0 = A.offsetHeight, b0 = B.offsetHeight, H0 = box.querySelector('.ed-plot').getBoundingClientRect().height, best = null, c, i;
    for (c = 0; c < Math.pow(3, mv.length); c++) {
      var a = a0, b = b0, below = 0, cost = 0, x = c;
      for (i = 0; i < mv.length; i++) {
        var w = x % 3; x = (x - w) / 3;
        if (mv[i].dataset.b === 'summary') { if (w === 2) { cost = -1; break; } if (w === 0) cost += 40; }   // under the plot, else under the shape
        if (w === 0) a += gap + hA[i]; else if (w === 1) b += gap + hB[i]; else below++;
      }
      if (cost < 0) continue;
      var dh = Math.max(230 - H0, Math.min(440 - H0, a - b)), miss = Math.abs(a - b - dh);
      cost += (miss > 24 ? 1000 + miss : miss) + below * 60 + Math.abs(dh) * 0.3;
      if (!best || cost < best.cost) best = {cost: cost, c: c, dh: dh};
    }
    for (i = 0, x = best.c; i < mv.length; i++) { var q = x % 3; x = (x - q) / 3; (q === 0 ? A : q === 1 ? B : more).appendChild(mv[i]); }
    more.hidden = !more.children.length;
    box.dataset.h = Math.round(H0 + best.dh); if (d._redraw) d._redraw();
  }
  // one dialog for the page, filled per element; a click inside it stays inside (a pinned card behind it keeps its pin)
  var dlg = null;
  function openDetail(num) {
    var e = REG[num]; if (!e) return;
    if (!dlg) {
      dlg = document.createElement('dialog'); dlg.className = 'el-detail'; document.body.appendChild(dlg);
      dlg.addEventListener('click', function (ev) {
        if (ev.target === dlg || ev.target.closest('.ed-x')) dlg.close();     // the backdrop or the close button
        else if (ev.target.closest('a[href^="#"]')) { dlg.close(); return; }   // a link into the essay leaves it; the page's own handlers act
        ev.stopPropagation();
      });
      dlg.addEventListener('keydown', function (ev) { if (ev.key === 'Escape') ev.stopPropagation(); });
      dlg.addEventListener('close', function () { stop(dlg); if (dlg._from) dlg._from.focus(); });
      addEventListener('resize', function () { if (dlg.open) balance(dlg); });
    }
    dlg._from = document.activeElement;
    dlg.setAttribute('aria-label', 'element ' + e.num + ', ' + e.name);
    dlg.innerHTML = detail(e); dlg.showModal(); dlg.querySelector('.ed-x').focus();
    play(dlg); balance(dlg);
  }
  document.addEventListener('click', function (ev) { var b = ev.target.closest && ev.target.closest('.ec-go'); if (b) { ev.stopPropagation(); openDetail(+b.dataset.num); } }, true);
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
  // ---- the detail's plot: ElSims runs the circuit at the knob's setting; play() draws it large and sweeps a cursor ----
  // The plot is drawn at the pane's own pixel width, so its 12 px labels stay 12 px on a phone; the key sits outside it.
  var M = {l: 76, r: 14, t: 14, b: 44};   // l is set per run by margins()
  function play(card) {
    stop(card);
    var box = card.querySelector('.ec-sim'); if (!box) return;
    var svg = box.querySelector('.ed-plot'), read = box.querySelector('.ec-read'), keyEl = box.querySelector('.ed-key'); if (!svg) return;
    var pred = !!box.dataset.pred, col = 'var(--ink)', da = pred ? ' stroke-dasharray="6 4"' : '';   // X reads darkest; dashed while predicted
    var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches, sim, W, H, t0 = null;
    function size() { W = Math.max(280, Math.round(box.clientWidth)); H = +box.dataset.h || (W < 420 ? 230 : 270); svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.style.height = H + 'px'; }
    function X(i, n) { return M.l + (W - M.l - M.r) * i / (n - 1); }
    function Y(v) {
      var h = H - M.t - M.b, f = sim.log ? (Math.log(Math.max(v, sim.lo)) - Math.log(sim.lo)) / (Math.log(sim.hi) - Math.log(sim.lo)) : (v - sim.lo) / (sim.hi - sim.lo);
      return Math.max(M.t, Math.min(M.t + h, M.t + h * (1 - f)));
    }
    function poly(tr, upto, attrs) {   // a polyline up to sample upto, broken where the series has no value yet
      var out = '', run = [], n = tr.length, i;
      for (i = 0; i <= upto; i++) { var v = tr[i]; if (v === null || v === undefined) { if (run.length > 1) out += '<polyline points="' + run.join(' ') + '" fill="none" ' + attrs + '/>'; run = []; } else run.push(X(i, n).toFixed(1) + ',' + Y(v).toFixed(1)); }
      if (run.length > 1) out += '<polyline points="' + run.join(' ') + '" fill="none" ' + attrs + '/>';
      return out;
    }
    function txt(x, y, t, anchor, fill) { return '<text x="' + x + '" y="' + y + '" text-anchor="' + (anchor || 'start') + '" font-size="12" fill="' + (fill || 'var(--muted)') + '" style="font-family: var(--code)">' + esc(t) + '</text>'; }
    function axes() {
      // y ticks: the range's ends, and the middle unless a threshold or set point is drawn there (the key names it: a
      // total's threshold is in the total's own units, so a number for it on X's axis would misread)
      var b = H - M.b, s = '', ticks = sim.log ? [sim.lo * 1.25, sim.hi / 1.4] : [sim.lo, sim.hi].concat(sim.guide === undefined ? [(sim.lo + sim.hi) / 2] : []);
      ticks.forEach(function (v) { var y = Y(v).toFixed(1); s += '<line x1="' + M.l + '" y1="' + y + '" x2="' + (W - M.r) + '" y2="' + y + '" stroke="var(--rule)" stroke-width="0.8"/>' + txt(M.l - 6, +y + 4, sim.log ? (v < 1 ? 'low' : 'high') : (+v.toFixed(1)).toString(), 'end'); });
      [0, 0.5, 1].forEach(function (f) { var x = (M.l + (W - M.l - M.r) * f).toFixed(1); s += '<line x1="' + x + '" y1="' + M.t + '" x2="' + x + '" y2="' + b + '" stroke="var(--rule)" stroke-width="0.8"/>' + txt(x, b + 16, String(Math.round(sim.T * f)), f === 0 ? 'start' : f === 1 ? 'end' : 'middle'); });
      s += '<line x1="' + M.l + '" y1="' + b + '" x2="' + (W - M.r) + '" y2="' + b + '" stroke="var(--muted)" stroke-width="1.2"/><line x1="' + M.l + '" y1="' + b + '" x2="' + M.l + '" y2="' + M.t + '" stroke="var(--muted)" stroke-width="1.2"/>';
      // standard scientific axes, titles as quantity (unit): the y title rotated up the left edge, the x title centred under the axis
      var cy = ((M.t + b) / 2).toFixed(1);
      s += '<text x="12" y="' + cy + '" transform="rotate(-90 12 ' + cy + ')" text-anchor="middle" font-size="12" fill="var(--ink)" style="font-family: var(--code)">' + esc(ytitle()) + '</text>';
      return s + txt(((M.l + W - M.r) / 2).toFixed(1), M.own ? H - 22 : H - 6, 'time (AU)', 'middle', 'var(--ink)') + txt(0, H - 6, 'AU: arbitrary units', 'start');
    }
    // standard scientific axes, on one line each (Kat, 2026-12-02: "Y rotated 90 degrees on the left, and then time
    // centred"; "(AU) ... define AU as arbitrary units" in the bottom left; "one y-axis should fit on one line")
    function ytitle() { return sim.y + (sim.log ? ' (AU, log)' : ' (AU)'); }
    function margins() {   // the left margin: the rotated title, a gap, the widest tick label, a gap
      var labs = sim.log ? ['high', 'low'] : [sim.lo, sim.hi, (sim.lo + sim.hi) / 2].map(function (v) { return (+v.toFixed(1)).toString(); });
      M.l = Math.round(15 + 10 + Math.max.apply(null, labs.map(function (l) { return l.length; })) * 7.3 + 6);
      // the AU definition shares the x title's line, bottom left, unless the two would meet (a phone): then its own line below
      M.own = 19 * 7.3 + 16 > (M.l + W - M.r) / 2 - 9 * 7.3 / 2; M.b = M.own ? 60 : 44;
    }
    function render(head) {
      margins();
      var b = H - M.b, s = axes(), dot = '';
      if (sim.band) sim.band.forEach(function (on, i) { if (on && (i === 0 || !sim.band[i - 1])) { var z = i; while (z < sim.band.length && sim.band[z]) z++;
        s += '<rect x="' + X(i, sim.band.length).toFixed(1) + '" y="' + (b - 7) + '" width="' + (X(z - 1, sim.band.length) - X(i, sim.band.length)).toFixed(1) + '" height="7" fill="var(--muted)" opacity="0.45"/>'; } });
      if (sim.mark !== undefined) { var mx = (M.l + (W - M.l - M.r) * sim.mark).toFixed(1); s += '<line x1="' + mx + '" y1="' + M.t + '" x2="' + mx + '" y2="' + b + '" stroke="var(--muted)" stroke-width="1.2" stroke-dasharray="3 3"/>'; }
      if (sim.guide !== undefined) { var gy = Y(sim.guide).toFixed(1); s += '<line x1="' + M.l + '" y1="' + gy + '" x2="' + (W - M.r) + '" y2="' + gy + '" stroke="var(--muted)" stroke-width="1.2" stroke-dasharray="2 3"/>'; }
      (sim.faint || []).forEach(function (tr) { s += poly(tr, still ? tr.length - 1 : Math.round(head * (tr.length - 1)), 'stroke="var(--muted)" stroke-width="1.4"'); });
      (sim.totals || []).forEach(function (tr, q) { s += poly(tr, still ? tr.length - 1 : Math.round(head * (tr.length - 1)), 'stroke="var(--tot' + (q + 1) + ')" stroke-width="2"'); });
      sim.lines.forEach(function (tr, li) {
        var up = still ? tr.length - 1 : Math.max(1, Math.round(head * (tr.length - 1)));
        s += poly(tr, tr.length - 1, 'stroke="' + col + '" stroke-width="2" opacity="0.18" stroke-linecap="round"' + da);
        s += poly(tr, up, 'stroke="' + col + '" stroke-width="2" stroke-linecap="round"' + da);
        if (!still && tr[up] !== null) dot += '<circle cx="' + X(up, tr.length).toFixed(1) + '" cy="' + Y(tr[up]).toFixed(1) + '" r="3.4" fill="' + col + '"/>';
      });
      svg.innerHTML = s + dot;
    }
    // the key, outside the plot: one swatch per mark, in the plot's own strokes
    var SWATCH = {line: function () { return '<line x1="1" y1="7" x2="23" y2="7" stroke="' + col + '" stroke-width="2"' + da + '/>'; },
      faint: function () { return '<line x1="1" y1="7" x2="23" y2="7" stroke="var(--muted)" stroke-width="1.4"/>'; },
      guide: function () { return '<line x1="1" y1="7" x2="23" y2="7" stroke="var(--muted)" stroke-width="1.2" stroke-dasharray="2 3"/>'; },
      band: function () { return '<rect x="1" y="4" width="22" height="7" fill="var(--muted)" opacity="0.45"/>'; },
      mark: function () { return '<line x1="12" y1="0" x2="12" y2="14" stroke="var(--muted)" stroke-width="1.2" stroke-dasharray="3 3"/>'; }};
    [1, 2, 3].forEach(function (q) { SWATCH['tot' + q] = function () { return '<line x1="1" y1="7" x2="23" y2="7" stroke="var(--tot' + q + ')" stroke-width="2"/>'; }; });
    function load(first) {
      sim = ElSims.run(box.dataset.kind, +box.dataset.n, +box.dataset.k, +box.dataset.j, first);
      [].forEach.call(box.querySelectorAll('.ec-knob button'), function (b) { b.setAttribute('aria-pressed', String((b.dataset.v === '1') === first)); });
      read.textContent = sim.say; t0 = null;
      keyEl.innerHTML = (sim.key || []).map(function (kk) { return '<span><svg width="24" height="14" viewBox="0 0 24 14" aria-hidden="true">' + SWATCH[kk[0]]() + '</svg>' + esc(kk[1]) + '</span>'; }).join('');
    }
    box.onclick = function (ev) { var b = ev.target.closest('.ec-knob button'); if (!b) return; load(b.dataset.v === '1'); if (still) render(1); };
    card._redraw = function () { size(); render(still ? 1 : 0); };
    size(); load(true);
    if (still) { render(1); return; }
    var DUR = 4200;
    function frame(t) {
      if (!document.body.contains(box) || (card.tagName === 'DIALOG' && !card.open)) { card._raf = null; return; }
      if (t0 === null) t0 = t;
      render(Math.min(1, (t - t0) / DUR));
      if (t - t0 > DUR * 1.5) t0 = t;   // hold the finished run a beat, then sweep again
      card._raf = requestAnimationFrame(frame);
    }
    card._raf = requestAnimationFrame(frame);
  }
  function stop(card) { if (card && card._raf) { cancelAnimationFrame(card._raf); card._raf = null; } }
  return {html: html, detail: detail, openDetail: openDetail, place: place, trace: trace, tracePath: tracePath, TRACE: TRACE, play: play, stop: stop, glyph: glyph};
})();
</script>"""
    )


# The table's test: one input for every tile (ElSims.respond in elcard_sims.js, which holds these labels too).
TESTS = [('none', 'no input'), ('short', 'short strong pulse'), ('long', 'long weak pulse'), ('step', 'step'), ('loop', 'low vs high loop gain')]


def test_control() -> str:
    """The control above the table: five tests, and the one input they share drawn beside them on the tiles' time axis
    (the script draws the input; the key names the marks every tile then draws)."""
    sims = pathlib.Path(__file__).with_name('elcard_sims.js').read_text(encoding='utf-8')
    assert all(f"['{k}', '{lab}']" in sims for k, lab in TESTS), 'test labels must match ElSims.TESTS'
    btns = ''.join(f'<button type="button" data-t="{k}" aria-pressed="false">{lab}</button>' for k, lab in TESTS)
    def sw(body: str) -> str:
        return f'<svg width="24" height="14" viewBox="0 0 24 14" aria-hidden="true">{body}</svg>'

    band = sw('<rect x="1" y="9" width="22" height="4" rx="1" fill="var(--muted)" opacity="0.45"/>')
    line, dash = '<line x1="1" y1="7" x2="23" y2="7" stroke="{c}" stroke-width="1.6"{d}/>', ' stroke-dasharray="3 2.5"'
    key = (
        f'<span>{band}input</span>'
        f'<span>{sw(line.format(c="var(--ink)", d=""))}answer</span>'
        f'<span>{sw(line.format(c="var(--ink)", d=dash))}predicted</span>'
        f'<span class="pt-test-weak">{sw(line.format(c="var(--muted)", d=""))}low loop gain</span>'
        '<span>AU: arbitrary units</span>'
    )
    return (
        '<div class="pt-test">'
        f'<div class="pt-test-c" role="group" aria-label="test every element with one input"><p class="pt-test-k">test with one input</p><div class="pt-test-b">{btns}</div><p class="pt-test-def">The input is an outside molecule, such as an inducer, that speeds up the making of X, the hub molecule of every circuit.</p></div>'
        '<div class="pt-test-in"><svg class="pt-test-svg" width="248" height="96" viewBox="0 0 248 96" role="img" aria-label="the input every tile receives"></svg>'
        f'<p class="pt-test-key">{key}</p></div>'
        '<p class="pt-test-say" aria-live="polite"></p></div>'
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
        # a filled corner marker on the three elements the article walks through
        walk = e.get('walk')
        mark = '<span class="pt-walk" aria-hidden="true">▸</span>' if walk else ''
        walked = ', walked through in the article' if walk else ''
        return (
            f'<button type="button" class="pt-el pt-{e["status"]}{" pt-worked" if walk else ""}" data-i="{elements.index(e)}" '
            f'aria-label="element {e["num"]}, {e["name"]}, {e["statusText"]}{walked}">'
            f'{mark}<span class="pt-n">{e["num"]}</span><span class="pt-sig">{e["sigShort"]}</span><span class="pt-sym">{e["symHtml"]}</span>'
            f'<span class="pt-tr" aria-hidden="true">{trace_svg(e["word"], e["predicted"])}</span>'
            f'<span class="pt-c">{bottom}</span></button>'
        )

    def yaxis(cls, titled):
        ticks = ''.join(f'<span>{j}</span>' for j in range(4))
        top = (
            '<p class="pt-ax pt-ax-t">feedback loops</p><p class="pt-ax pt-ax-t">negative loops</p>'
            if titled
            else '<p class="pt-ax pt-ax-t"></p><p class="pt-ax pt-ax-t"></p>'
        )
        title = '<p class="pt-ax pt-ax-yt">integral loops</p>' if titled else ''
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
        '<span class="pt-a" style="top: 18px"><span class="sp">+</span> positive, <span class="sn">&#8722;</span> negative, &#8747; integral</span>'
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
  // ---- the test: one input for every tile. Each tile swaps its glyph for its own circuit's answer, drawn on the shared
  // time axis of the input beside the control; a cursor sweeps all of them together (still under reduced motion).
  var test = null, runs = {}, raf = null, t0 = null, seen = true, still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  var tiles = [].slice.call(box.querySelectorAll('.pt-el[data-i]')), ctl = box.querySelector('.pt-test'), insvg = ctl.querySelector('.pt-test-svg');
  var LAB = {}; [].forEach.call(ctl.querySelectorAll('button'), function (b) { LAB[b.dataset.t] = b.textContent; });
  tiles.forEach(function (b) { b.dataset.label = b.getAttribute('aria-label'); });
  var TW = 56, TH = 34, IN = {l: 22, r: 8, t: 22, b: 38, w: 248, h: 96};
  function results(t) { return runs[t] || (runs[t] = E.map(function (e) { return ElSims.respond(e.kind, e.n, e.k, e.j, t); })); }
  function pts(line, lo, hi, X, Y) { var n = line.length; return line.map(function (v, i) { return X(i / (n - 1)).toFixed(1) + ',' + Y((v - lo) / (hi - lo)).toFixed(1); }).join(' '); }
  function strip(r, x0, x1, y, h) {   // when the input is on, as a band on the time axis
    var a = -1, out = '', i, n = r.u.length; function X(f) { return x0 + (x1 - x0) * f; }
    for (i = 0; i <= n; i++) { var on = i < n && r.u[i] > 0; if (on && a < 0) a = i; if (!on && a >= 0) { out += '<rect x="' + X(a / (n - 1)).toFixed(1) + '" y="' + y + '" width="' + Math.max(1, X((i - 1) / (n - 1)) - X(a / (n - 1))).toFixed(1) + '" height="' + h + '" fill="var(--muted)" opacity="0.45"/>'; a = -1; } }
    return out;
  }
  function tileSvg(e, r, i) {
    var X = function (f) { return 1 + (TW - 2) * f; }, Y = function (f) { return 29 - 27 * f; }, da = e.predicted ? ' stroke-dasharray="3 2.5"' : '', s = strip(r, 1, TW - 1, 31, 3), lines = '';
    r.guides.forEach(function (g) { var y = Y((g - r.lo) / (r.hi - r.lo)).toFixed(1); s += '<line x1="1" y1="' + y + '" x2="' + (TW - 1) + '" y2="' + y + '" stroke="var(--muted)" stroke-width="0.8" opacity="0.5" vector-effect="non-scaling-stroke"/>'; });   // a ladder's rungs
    r.lines.forEach(function (l, q) {
      var p = pts(l, r.lo, r.hi, X, Y), st = 'fill="none" vector-effect="non-scaling-stroke" stroke-linejoin="round" stroke-linecap="round" stroke="' + (q ? 'var(--muted)' : 'var(--ink)') + '" stroke-width="' + (q ? 1.3 : 1.5) + '"' + da;
      s += '<polyline points="' + p + '" ' + st + ' opacity="0.2"/>'; lines = '<polyline points="' + p + '" ' + st + '/>' + lines;   // the strong loop drawn last, on top
    });
    return '<svg viewBox="0 0 ' + TW + ' ' + TH + '" preserveAspectRatio="none" aria-hidden="true"><clipPath id="ptc' + i + '"><rect class="pt-clip" x="0" y="0" width="' + (still ? TW : 0) + '" height="' + TH + '"/></clipPath>' +
      s + '<g clip-path="url(#ptc' + i + ')">' + lines + '</g></svg>';
  }
  function txt(x, y, t, a) { return '<text x="' + x + '" y="' + y + '" text-anchor="' + (a || 'start') + '" font-size="12" fill="var(--muted)" style="font-family: var(--code)">' + t + '</text>'; }
  function inputSvg(r) {   // the input, once: the same 0 to 60 the tiles draw, its height on the y axis
    var x0 = IN.l, x1 = IN.w - IN.r, y0 = IN.t, y1 = IN.h - IN.b, X = function (f) { return x0 + (x1 - x0) * f; }, Y = function (v) { return y1 - (y1 - y0) * v; }, s = '';
    [0, 1].forEach(function (v) { s += '<line x1="' + x0 + '" y1="' + Y(v) + '" x2="' + x1 + '" y2="' + Y(v) + '" stroke="var(--rule)" stroke-width="0.8"/>' + txt(x0 - 6, Y(v) + 4, v, 'end'); });
    [[0, 'start'], [10 / 60, 'middle'], [1, 'end']].forEach(function (c) { s += txt(X(c[0]), y1 + 16, Math.round(60 * c[0]), c[1]); });
    s += txt(X(0.5), IN.h - 4, 'time (AU)', 'middle');   // axis titles as quantity (unit), the time title centred on its own line under the ticks
    if (r) {
      var n = r.u.length, d = 'M' + X(0) + ' ' + Y(0);
      r.u.forEach(function (v, i) { d += 'L' + X(i / (n - 1)).toFixed(1) + ' ' + Y(v).toFixed(1); });
      s += '<path d="' + d + 'L' + X(1) + ' ' + Y(0) + 'Z" fill="var(--muted)" opacity="0.45"/>';
      s += '<line class="pt-cur" x1="' + X(still ? 1 : 0) + '" y1="' + y0 + '" x2="' + X(still ? 1 : 0) + '" y2="' + y1 + '" stroke="var(--ink)" stroke-width="1.2"/>';
    }
    s += '<line x1="' + x0 + '" y1="' + y1 + '" x2="' + x1 + '" y2="' + y1 + '" stroke="var(--muted)" stroke-width="1.2"/><line x1="' + x0 + '" y1="' + y0 + '" x2="' + x0 + '" y2="' + y1 + '" stroke="var(--muted)" stroke-width="1.2"/>';
    insvg.innerHTML = s + txt(x0, 12, 'input (AU)');   // AU is defined in the key under this chart
  }
  function sweep(f) {
    tiles.forEach(function (b) { var c = b.querySelector('.pt-clip'); if (c) c.setAttribute('width', (1 + (TW - 2) * f).toFixed(1)); });
    var cur = insvg.querySelector('.pt-cur'), x = (IN.l + (IN.w - IN.r - IN.l) * f).toFixed(1); if (cur) { cur.setAttribute('x1', x); cur.setAttribute('x2', x); }
  }
  var DUR = 5200;
  function frame(t) {
    if (!test || !seen) { raf = null; return; }
    if (t0 === null) t0 = t;
    sweep(Math.min(1, (t - t0) / DUR));
    if (t - t0 > DUR + 1600) t0 = t;   // hold the finished answers a beat, then sweep again
    raf = requestAnimationFrame(frame);
  }
  function go() { if (!still && test && seen && !raf) { t0 = null; raf = requestAnimationFrame(frame); } }
  function setTest(t) {
    test = t; box.classList.toggle('testing', !!t);
    [].forEach.call(ctl.querySelectorAll('button'), function (b) { b.setAttribute('aria-pressed', String(b.dataset.t === t)); });
    ctl.classList.toggle('loop', t === 'loop');
    var rs = t ? results(t) : null;
    tiles.forEach(function (b) {
      var old = b.querySelector('.pt-run'); if (old) old.remove();
      if (!t) { b.setAttribute('aria-label', b.dataset.label); return; }
      var i = +b.dataset.i, sp = document.createElement('span'); sp.className = 'pt-run'; sp.setAttribute('aria-hidden', 'true');
      sp.innerHTML = tileSvg(E[i], rs[i], i); b.appendChild(sp);
      b.setAttribute('aria-label', b.dataset.label + '; ' + LAB[t] + ': ' + rs[i].say);
    });
    inputSvg(rs ? rs[0] : null);
    ctl.querySelector('.pt-test-say').textContent = t ? 'Every square now shows its own circuit\u2019s answer to: ' + LAB[t] + '.' : '';
    if (raf) { cancelAnimationFrame(raf); raf = null; }
    go();
    if (pinned >= 0) show(tiles[pinned]);
  }
  ctl.addEventListener('click', function (ev) { var b = ev.target.closest('button[data-t]'); if (!b) return; ev.stopPropagation(); setTest(test === b.dataset.t ? null : b.dataset.t); });
  if ('IntersectionObserver' in window) new IntersectionObserver(function (es) { seen = es[0].isIntersecting; go(); }).observe(box);
  document.addEventListener('visibilitychange', function () { seen = !document.hidden; go(); });
  inputSvg(null);
  function show(b) {
    if (!b) { card.classList.remove('on'); ElCard.stop(card); return; }
    var i0 = +b.dataset.i, h0 = ElCard.html(E[i0]);
    if (test) { var cut = h0.indexOf('<p class="ec-fh">'); h0 = h0.slice(0, cut) + '<p class="ec-test"><span class="ec-rk">' + LAB[test] + '</span>' + results(test)[i0].say + '</p>' + h0.slice(cut); }
    card.innerHTML = h0;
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
        f'<p class="pt-gap"><span><b>{found_top[0]}/{found_top[1]}</b> found with no integral loop (top rows)</span>'
        f'<span><b>{found_rest[0]}/{found_rest[1]}</b> found with one or more (rows below)</span></p>'
    )
    return (
        f'<div class="interactive ptable" id="ptable">{test_control()}<div class="pt-blocks">{html_}</div>{zero}{gaps}{key}'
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
