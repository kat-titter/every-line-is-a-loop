"""Deep circuit figures for every-line-is-a-loop.html: the switch (lac operon), the clock (the circadian loop) and the
adapter (chemotaxis), each as three panes. The cell pane draws the biochemistry the way cell biology draws it, with
flux shown as dots travelling along each reaction arrow at a speed set by the live model (the convention of
Falstad's circuit simulator). The circuit pane draws the same thing as a loop of arrows with its signs. The signal
pane is a strip chart of the model, driven by one slider. Every pane renders a complete first frame without JavaScript
(the traces are computed here), and the script then runs the same equations live.

Python twins of the three models check what the figures claim before the page is built:
  switch:  the lac model flips on at a higher lactose level than it flips off at (hysteresis), and remembers.
  clock:   with an 8 h round-trip delay the loop ticks with a period near a day; with no delay it sits still.
  adapter: after a step of attractant, activity returns to its set point exactly; with a leak it sags.

Usage: python3 analysis/circuit_figures.py            # regenerates the blocks between <!-- gen:NAME --> markers
       python3 analysis/circuit_figures.py --check    # runs the model checks only

Reads: every-line-is-a-loop.html (for the markers) and nothing else; the models are computed here.
Writes: every-line-is-a-loop.html, between its gen markers (not with --check).
Run: .venv/bin/python analysis/circuit_figures.py [--check]
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'analysis'))
import bio_figures as BF  # noqa: E402
import groups as GR  # noqa: E402  one model per group of related models
import interactive as IA  # noqa: E402

PAGE = ROOT / 'every-line-is-a-loop.html'
MINUS = '&#8722;'
PW, PH = 350, 300  # cell and circuit panes
SW_, SH = 720, 220  # signal pane, redrawn by the script at the true pixel width
LIFT = ''  # flat: no drop shadow (2026-11-22)
SERIF = ' style="font-family: var(--serif)" font-style="italic"'


# ================================================================ models (Python twins of the script)
SW = {
    'beta': 5.0,
    'basal': 0.05,
    'n': 3,
    'tx': 1.0,
    'ty': 0.2,
    'dt': 0.01,
    'win': 40.0,
    'speed': 1.5,
    'L0': 0.5,
    'sched': [[0.0, 0.5], [6.0, 1.2], [16.0, 0.5]],
    'T0': 34.0,
}  # hours; speed in model hours per wall second


def sw_h(y: float) -> float:
    """Hill rate of the lac switch's feedback at permease level y."""
    return SW['basal'] + (1 - SW['basal']) * y ** SW['n'] / (1 + y ** SW['n'])


def sw_step(x: float, y: float, L: float, dt: float) -> tuple[float, float]:
    """One Euler step of the lac model at lactose L."""
    return x + dt * (SW['beta'] * sw_h(y) - x) / SW['tx'], y + dt * (L * x - y) / SW['ty']


def sw_run(
    schedule: list[list[float]],
    T: float,
    x: float | None = None,
    y: float | None = None,
    dt: float = SW['dt'],
    every: int = 10,
) -> list[tuple]:
    """Run under a schedule [[t, L], ...]; returns samples of (t, L, x)."""
    x = SW['beta'] * SW['basal'] if x is None else x
    y = 0.0 if y is None else y
    out, L, k = [], schedule[0][1], 0
    for i in range(int(T / dt) + 1):
        t = i * dt
        while k + 1 < len(schedule) and schedule[k + 1][0] <= t:
            k += 1
        L = schedule[k][1]
        if i % every == 0:
            out.append((t, L, x, y))
        x, y = sw_step(x, y, L, dt)
    return out


def check_switch() -> tuple[float, float]:
    """Check the lac model's hysteresis; returns where it flips on and where it flips off."""
    # slow ramps: where it flips on, where it flips off
    up = sw_run([[0, 0.0]] + [[t, 1.5 * t / 400] for t in range(1, 401)], 400)
    L_up = next(L for t, L, x, y in up if x > 2.5)
    down = sw_run([[0, 1.5]] + [[t, 1.5 * (1 - t / 400)] for t in range(1, 401)], 400, x=3.5, y=5.0)
    L_down = next(L for t, L, x, y in down if x < 2.5)
    assert L_up > L_down + 0.2, (L_up, L_down)
    # the canned schedule: lactose arrives, leaves again, and the cell stays on
    tr = sw_run(SW['sched'], SW['T0'])
    assert tr[-1][1] == SW['L0'] and tr[-1][2] > 3.0, tr[-1]
    assert tr[int(5 / SW['dt'] / 10)][2] < 0.5
    return L_up, L_down


CK = {'K': 0.3, 'n': 4, 'tm': 1.0, 'tc': 1.0, 'tn': 1.0, 'dt': 0.02, 'T': 72.0, 'D': 9.0, 'Dmax': 12.0, 'sweep': 14.0}


def ck_run(D: float, T: float = CK['T'], dt: float = CK['dt'], every: int = 5) -> list[tuple]:
    """Run the clock with a delay of D hours; samples are (t, m, c, n, activity)."""
    m, c, n = 0.6, 0.2, 0.05
    hist = []
    nd = int(round(D / dt))
    out = []
    for i in range(int(T / dt) + 1):
        hist.append(n)
        nlag = hist[i - nd] if i - nd >= 0 else hist[0]
        if i % every == 0:
            out.append((i * dt, m, c, n, 1 / (1 + (nlag / CK['K']) ** CK['n'])))
        dm = (1 / (1 + (nlag / CK['K']) ** CK['n']) - m) / CK['tm']
        dc = (m - c) / CK['tc']
        dn = (c - n) / CK['tn']
        m, c, n = m + dt * dm, c + dt * dc, n + dt * dn
    return out


def ck_period(tr: list[tuple], after: float = 24.0) -> tuple[float, float | None]:
    """Amplitude and mean peak-to-peak period of n after time `after`; the period is None with under two peaks."""
    ts = [t for t, m, c, n, a in tr if t >= after]
    ns = [n for t, m, c, n, a in tr if t >= after]
    amp = max(ns) - min(ns)
    peaks = [ts[i] for i in range(1, len(ns) - 1) if ns[i] > ns[i - 1] and ns[i] >= ns[i + 1]]
    period = (peaks[-1] - peaks[0]) / (len(peaks) - 1) if len(peaks) > 1 else None
    return amp, period


def check_clock() -> float:
    """Check the clock ticks near a day with an 8 h delay and sits still with none; returns the period."""
    amp, period = ck_period(ck_run(CK['D']))
    assert amp > 0.2 and period and 20 <= period <= 28, (amp, period)
    amp0, _ = ck_period(ck_run(0.0), after=36.0)
    assert amp0 < 0.01, amp0
    return period


AD = {
    'a': 2.0,
    'm0': 2.0,
    'kL': 1.0,
    'K': 1.0,
    'rR': 0.1,
    'rB': 0.3,
    'dt': 0.02,
    'win': 120.0,
    'speed': 4.0,
    'leak': 0.02,
    'L0': 0.0,
    'step': 5.0,
    'tstep': 30.0,
    'T0': 100.0,
    'Lmax': 10.0,
}


def ad_act(m: float, L: float) -> float:
    """Receptor activity at methylation m and attractant L."""
    z = AD['a'] * (m - AD['m0']) - AD['kL'] * math.log(1 + L / AD['K'])
    return 1 / (1 + math.exp(-z))


def ad_run(
    schedule: list[list[float]],
    T: float,
    leak: bool = False,
    m: float | None = None,
    dt: float = AD['dt'],
    every: int = 10,
) -> list[tuple]:
    """Run the adapter under a schedule [[t, L], ...]; samples are (t, L, activity, m)."""
    rR, rB = AD['rR'], AD['rB']
    if m is None:  # start at the set point for the first lactose level
        m = AD['m0'] + (AD['kL'] * math.log(1 + schedule[0][1] / AD['K']) + math.log(rR / (rB - rR))) / AD['a']
    out, k = [], 0
    for i in range(int(T / dt) + 1):
        t = i * dt
        while k + 1 < len(schedule) and schedule[k + 1][0] <= t:
            k += 1
        L = schedule[k][1]
        A = ad_act(m, L)
        if i % every == 0:
            out.append((t, L, A, m))
        m += dt * (rR - rB * A - (AD['leak'] * m if leak else 0))
        m = max(0.0, min(8.0, m))
    return out


def check_adapter() -> tuple[float, float, float]:
    """Check activity returns exactly after a step and sags with a leak; returns the dip and the two final activities."""
    sched = [[0, AD['L0']], [AD['tstep'], AD['step']]]
    tr = ad_run(sched, AD['T0'])
    A0 = AD['rR'] / AD['rB']
    dip = min(A for t, L, A, m in tr if t > AD['tstep'])
    assert dip < A0 - 0.1, dip
    assert abs(tr[-1][2] - A0) < 0.005, tr[-1]
    lk = ad_run(sched, AD['T0'], leak=True, m=tr[0][3])
    assert abs(lk[-1][2] - A0) > 0.03, lk[-1]
    return dip, tr[-1][2], lk[-1][2]


HY = {'s': 0.2, 'T': 3.0, 'Tmax': 12.0, 't0': 1.0, 'end': 24.0, 'dt': 0.01, 'sweep': 9.0}


def hy_run(
    T: float, strength: float = HY['s'], end: float = HY['end'], dt: float = HY['dt'], every: int = 5
) -> list[tuple]:
    """A pulse of the given strength and length; its running total feeds the lac switch in place of lactose.
    Samples: (t, pulse, dose, x)."""
    x, y, I = SW['beta'] * SW['basal'], 0.0, 0.0
    out = []
    for i in range(int(end / dt) + 1):
        t = i * dt
        on = HY['t0'] <= t < HY['t0'] + T
        if i % every == 0:
            out.append((t, strength if on else 0.0, I, x))
        I += dt * (strength if on else 0.0)
        x, y = sw_step(x, y, I, dt)
    return out


def check_hypo() -> tuple:
    """Check the hypothetical switch: a small dose stays off, a larger one flips, and the same dose at twice the strength flips alike."""
    short = hy_run(3.0)[-1]
    long_ = hy_run(6.0)[-1]
    twice = hy_run(3.0, strength=0.4)[-1]
    assert short[3] < 0.6 and long_[3] > 3.0, (short, long_)
    assert abs(twice[2] - long_[2]) < 1e-9 and abs(twice[3] - long_[3]) < 0.05, (twice, long_)
    return short[2], long_[2]


# Figure 1 (#fig-close, hand-written in the page; first frame baked by tools/bake.py): three molecules, each made at
# a Hill rate set by the one before and cleared at rate 1. Closed, Z sets X's rate. One push holds X's rate at the top.
CL = {'a': 10.0, 'n': 3, 'dt': 0.02, 'T': 60.0, 't0': 10.0, 't1': 14.0}


def cl_h(v: float, sign: int) -> float:
    """Hill rate of a ring link: +1 switches on, -1 switches off."""
    q = v ** CL['n']
    return q / (1 + q) if sign > 0 else 1 / (1 + q)


def cl_run(
    signs: list[int], closed: bool, push: bool = True, T: float = CL['T'], dt: float = CL['dt'], every: int = 10
) -> list:
    """The page's sim(), step for step (RK4). signs: +1 switches on, -1 switches off, for X>Y, Y>Z, Z>X.
    Samples: (t, X, Y, Z)."""
    a = CL['a']
    x = [0.0, 0.0, 0.0]
    x[1] = a * cl_h(x[0], signs[0])
    x[2] = a * cl_h(x[1], signs[1])

    def f(x, t):
        u = 1.0 if push and CL['t0'] <= t < CL['t1'] else 0.0
        fb = cl_h(x[2], signs[2]) if closed else 0.0
        return [a * max(u, fb) - x[0], a * cl_h(x[0], signs[0]) - x[1], a * cl_h(x[1], signs[1]) - x[2]]

    out = []
    for i in range(int(round(T / dt)) + 1):
        t = i * dt
        if i % every == 0:
            out.append((t, x[0], x[1], x[2]))
        k1 = f(x, t)
        k2 = f([v + dt / 2 * k for v, k in zip(x, k1)], t + dt / 2)
        k3 = f([v + dt / 2 * k for v, k in zip(x, k2)], t + dt / 2)
        k4 = f([v + dt * k for v, k in zip(x, k3)], t + dt)
        x = [v + dt / 6 * (p + 2 * q + 2 * r + s) for v, p, q, r, s in zip(x, k1, k2, k3, k4)]
    return out


def cl_period(tr: list, after: float = 30.0) -> float | None:
    """Mean time between upward midline crossings, late in the run, read on the molecule that swings most.
    None unless all three swing (the smallest swing of a ticking ring here is 0.74, Z's when Y switches it off)."""
    late = [r for r in tr if r[0] >= after]
    swing = [max(r[j] for r in late) - min(r[j] for r in late) for j in (1, 2, 3)]
    if min(swing) < 0.5:
        return None
    j = 1 + swing.index(max(swing))
    mid = (max(r[j] for r in late) + min(r[j] for r in late)) / 2
    ups = [b[0] for a, b in zip(late, late[1:]) if a[j] < mid <= b[j]]
    return (ups[-1] - ups[0]) / (len(ups) - 1) if len(ups) > 1 else None


def check_close() -> tuple[float, float]:
    """All eight arrow patterns: the open line follows, an even number of switch-offs remembers, an odd number
    ticks, push or no push."""
    periods = {}
    for bits in range(8):
        signs = [-1 if bits >> i & 1 else 1 for i in range(3)]
        k = signs.count(-1)
        # open: every level answers the push and comes back to where it was
        tr = cl_run(signs, closed=False)
        before, peak, end = tr[int(9.8 / 0.2)], tr[int(14.0 / 0.2)], tr[-1]
        assert abs(peak[3] - before[3]) > 5, ('line does not answer', signs, before, peak)
        assert max(abs(e - b) for e, b in zip(end[1:], before[1:])) < 1e-3, ('line does not forget', signs, before, end)
        # closed
        tr = cl_run(signs, closed=True)
        if k % 2 == 0:
            before, end = tr[int(9.8 / 0.2)], tr[-1]
            late = [z for t, x, y, z in tr if t >= 45]
            assert max(late) - min(late) < 1e-3, ('even loop does not rest', signs)
            assert abs(end[3] - before[3]) > 5, ('even loop does not remember', signs, before, end)
            assert cl_period(tr) is None, signs
        else:
            for push in (True, False):
                p = cl_period(cl_run(signs, closed=True, push=push))
                assert p is not None, ('odd loop does not tick', signs, push)
                periods.setdefault(k, []).append(p)
    one, three = periods[1], periods[3]
    assert max(one) - min(one) < 0.1 and abs(sum(one) / len(one) - 3.9) < 0.15, one
    assert max(three) - min(three) < 0.1 and abs(sum(three) / len(three) - 5.0) < 0.15, three
    return sum(one) / len(one), sum(three) / len(three)


def check_all() -> None:
    """Run every model check and print the summary line."""
    print(
        'close the line: all 8 arrow patterns hold (open follows, even remembers, odd ticks); period %.1f with one switch-off, %.1f with three'
        % check_close()
    )
    print('switch: flips on at L =', *('%.2f' % v for v in check_switch()))
    print('clock: period at D = %g h is %.1f h; no delay settles' % (CK['D'], check_clock()))
    print('adapter: dips to %.2f, returns to %.3f; with a leak %.3f' % check_adapter())
    print(
        'hypothetical switch: dose %.2f stays off, dose %.2f flips; the same dose at twice the strength flips the same'
        % check_hypo()
    )
    print('spine: %d cells, in one table' % check_spine())


# ================================================================ drawing helpers
def fx(d: str, kind: str, key: str, width: float = 2.2) -> str:
    """A reaction arrow that carries flux: the script puts travelling dots on every path.fx."""
    color = 'var(--accent-text)' if kind == 'act' else 'var(--accent2-text)'
    mk = 'fx-arrow' if kind == 'act' else 'fx-bar'
    return f'<path class="fx" data-k="{key}" d="{d}" fill="none" stroke="{color}" stroke-width="{width}" marker-end="url(#{mk})"/>'


def label(
    x: float, y: float, t: str, anchor: str = 'middle', fill: str = 'var(--ink)', size: float = 12, extra: str = ''
) -> str:
    """SVG text label."""
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{fill}"{extra}>{t}</text>'


def mono(
    x: float, y: float, t: str, anchor: str = 'start', fill: str = 'var(--muted)', size: float = 12, extra: str = ''
) -> str:
    """SVG text in the code font."""
    return (
        f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{fill}" '
        f'style="font-family: var(--code)"{extra}>{t}</text>'
    )


def pill(x: float, y: float, w: float, t: str, h: float = 28, sub: str | None = None) -> str:
    """A named node: a rounded box sized to its name."""
    s = (
        f'<rect x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" rx="{h / 2}" fill="var(--paper)" '
        f'stroke="var(--muted)" stroke-width="1.4" {LIFT}/>'
    )
    if sub:
        s += label(x, y + 1, t, size=12.5, extra=' font-weight="600"') + label(
            x, y + 12, sub, size=10.5, fill='var(--muted)'
        )
    else:
        s += label(x, y + 4.5, t, size=12.5, extra=' font-weight="600"')
    return s


def trim(
    x1: float, y1: float, w1: float, h1: float, x2: float, y2: float, w2: float, h2: float, pad: float = 4
) -> tuple:
    """Start and end of a straight edge between two pills, trimmed to their rims."""
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L

    def exit_dist(w, h):
        tx = (w / 2 + pad) / abs(ux) if ux else 1e9
        ty = (h / 2 + pad) / abs(uy) if uy else 1e9
        return min(tx, ty)

    e1, e2 = exit_dist(w1, h1), exit_dist(w2, h2) + 4
    return x1 + ux * e1, y1 + uy * e1, x2 - ux * e2, y2 - uy * e2, ux, uy


def edge(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
    kind: str,
    key: str,
    curve: float = 0,
    muted: bool = False,
) -> str:
    """a, b = (x, y, w, h). kind act or rep. curve bends the edge sideways (positive = right of travel)."""
    sx, sy, ex, ey, ux, uy = trim(*a, *b)
    if curve:
        mx, my = (sx + ex) / 2 - uy * curve, (sy + ey) / 2 + ux * curve
        d = f'M{sx:.1f} {sy:.1f}Q{mx:.1f} {my:.1f} {ex:.1f} {ey:.1f}'
    else:
        d = f'M{sx:.1f} {sy:.1f}L{ex:.1f} {ey:.1f}'
    if muted:
        return f'<path d="{d}" fill="none" stroke="var(--muted)" stroke-width="1.4" marker-end="url(#fx-arrow-muted)"/>'
    return fx(d, kind, key)


def pane(svg_inner: str, w: float, h: float, aria: str, extra: str = '') -> str:
    """One pane's svg element around svg_inner."""
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{aria}"{extra}>{svg_inner}</svg>'


def pane_html(kind: str, title: str, readout_id: str, readout_initial: str, svg: str) -> str:
    """A pane: mono header (what it is | live readout), then the drawing."""
    return (
        f'<div class="pane pane-{kind}"><div class="pane-h"><span class="pane-k">{title}</span>'
        f'<output class="pane-r" id="{readout_id}" aria-live="off">{readout_initial}</output></div>{svg}</div>'
    )


def sugar(x: float, y: float, r: float = 5.2) -> str:
    """A disaccharide: two fused hexagons, drawn large enough to read at pane scale."""

    def hexagon(cx, cy):
        pts_ = ' '.join(
            f'{cx + r * math.cos(math.radians(60 * i)):.1f},{cy + r * math.sin(math.radians(60 * i)):.1f}'
            for i in range(6)
        )
        return f'<polygon points="{pts_}" fill="var(--paper)" stroke="var(--ink)" stroke-width="1"/>'

    return hexagon(x, y) + hexagon(x + r * 1.75, y)


# ================================================================ the switch (lac operon)
def cell_switch() -> str:
    """The switch's cell pane: the lac operon drawn as biochemistry."""
    p = 'csw'
    s = BF.defs(p)
    # the cell: a rounded outline with the bilayer along its top edge
    s += '<rect x="22" y="70" width="306" height="212" rx="52" fill="var(--paper)" stroke="var(--muted)" stroke-width="1.4"/>'
    s += BF.bilayer(90, 63, 170, p)
    # LacY, a helix bundle through the membrane
    s += ''.join(
        f'<rect x="{x}" y="56" width="4.4" height="28" rx="2" fill="var(--accent)"/>'
        for x in (164, 170.5, 177, 183.5, 190)
    )
    s += label(154, 92, 'LacY', anchor='end', size=12, extra=' font-weight="600"')
    # lactose outside, flowing in through the pump
    s += (
        '<g class="pool" data-k="out">'
        + ''.join(sugar(x, y) for x, y in ((34, 28), (58, 16), (80, 32), (104, 18), (126, 34)))
        + '</g>'
    )
    s += label(14, 50, 'extracellular lactose', anchor='start', fill='var(--muted)', size=12)
    s += fx('M120 34 L160 52', 'act', 'in')
    s += fx('M177 86 L177 118', 'act', 'pump')
    # lactose inside: the pool that the loop fills
    s += (
        '<g class="pool" data-k="y">'
        + ''.join(sugar(x, y) for x, y in ((170, 130), (194, 140), (166, 152), (190, 162), (214, 152)))
        + '</g>'
    )
    s += label(190, 182, 'inside', fill='var(--muted)', size=12)
    # LacI, a tetramer; lactose disables it; it blocks the genes at the operator
    s += ''.join(
        f'<circle cx="{x}" cy="{y}" r="9.5" fill="var(--accent2)" {LIFT}/>'
        for x, y in ((92, 164), (110, 164), (92, 182), (110, 182))
    )
    s += label(101, 208, 'LacI', size=12, extra=' font-weight="600"')
    s += fx('M164 150 L128 164', 'rep', 'free')
    s += (
        BF.gene(178, 244, 80, p)
        + '<rect x="166" y="237" width="8" height="14" rx="1.5" fill="var(--accent2)"/>'
        + BF.helix(60, 300, 244)
    )
    s += label(218, 270, '<tspan font-style="italic">lacZYA</tspan>', size=12)
    s += fx('M116 196 L162 232', 'rep', 'block')
    s += fx('M232 230 C262 170 236 110 200 78', 'act', 'make')
    s += label(
        246, 118, '(' + MINUS + ')(' + MINUS + ') = (+)', anchor='start', fill='var(--muted)', size=11.5, extra=SERIF
    )
    return pane(
        s,
        PW,
        PH,
        'The lac operon drawn as a cell: lactose outside enters through the LacY pump, lactose inside '
        'disables the repressor LacI, LacI blocks the lacZYA genes, and the genes make more LacY. Two repressions in '
        'one loop cancel: an amplifying loop.',
        ' data-sim="sw"',
    )


def circuit_switch() -> str:
    """The switch's circuit pane: its loops of arrows with signs."""
    A, B, C, D = (90, 70, 84, 28), (260, 70, 110, 28), (260, 200, 70, 28), (90, 200, 92, 28)
    s = ''
    s += edge(A, B, 'act', 'pump')
    s += edge(B, C, 'rep', 'free')
    s += edge(C, D, 'rep', 'block')
    s += edge(D, A, 'act', 'make')
    s += (
        pill(*A[:2], A[2], 'LacY')
        + pill(*B[:2], B[2], 'lactose in')
        + pill(*C[:2], C[2], 'LacI')
        + pill(*D[:2], D[2], '<tspan font-style="italic">lacZYA</tspan>')
    )
    s += '<path d="M150 107 a28 28 0 1 1 0.1 0" fill="none" stroke="var(--accent)" stroke-width="1.4" stroke-dasharray="3 3"/>'
    s += label(150, 141, '+', size=16, fill='var(--accent-text)', extra=' font-weight="600"')
    return pane(
        s,
        PW,
        PH,
        'The same circuit as a loop of four arrows: LacY activates lactose inside, which represses LacI, '
        'which represses lacZYA, which activates LacY. Two repressions cancel: one amplifying loop, no brake.',
    )


def axes(
    w: float,
    h: float,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    xlab: str,
    ylab: str,
    ticks_x: list,
    ticks_y: list,
    grid: bool = True,
) -> str:
    """Axes, ticks and labels for a strip chart."""
    s = ''
    if grid:
        for tx, _ in ticks_x:
            X = x0 + (x1 - x0) * tx
            s += f'<line x1="{X:.1f}" y1="{y1}" x2="{X:.1f}" y2="{y0}" stroke="var(--rule)" stroke-width="0.8"/>'
        for ty, _ in ticks_y:
            Y = y0 - (y0 - y1) * ty
            s += f'<line x1="{x0}" y1="{Y:.1f}" x2="{x1}" y2="{Y:.1f}" stroke="var(--rule)" stroke-width="0.8"/>'
    s += f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y0}" stroke="var(--muted)" stroke-width="1.4"/>'
    s += f'<line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y1}" stroke="var(--muted)" stroke-width="1.4"/>'
    for tx, t in ticks_x:
        X = x0 + (x1 - x0) * tx
        s += mono(X, y0 + 15, t, anchor='middle')
    for ty, t in ticks_y:
        Y = y0 - (y0 - y1) * ty
        s += mono(x0 - 6, Y + 4, t, anchor='end')
    s += mono(x1, y0 + 32, xlab, anchor='end')
    s += mono(x0, y1 - 8, ylab, anchor='start', fill='var(--ink)')
    return s


def legend(items: list[tuple], x: float, y: float) -> str:
    """A key row: each item is (label, colour, width, dash); the swatch is drawn exactly as the series is. Each item is
    a group with its row offset in data-x, so the script can lay the items out again on a narrow pane (positions are
    absolute, not transforms, so every overlap checker sees them where they are)."""
    out, cx = [], x
    for label_, color, width, dash in items:
        d = f' stroke-dasharray="{dash}"' if dash else ''
        out.append(
            f'<g class="li" data-x="{cx - x:.0f}">'
            f'<line x1="{cx:.0f}" y1="{y - 4}" x2="{cx + 22:.0f}" y2="{y - 4}" stroke="{color}" stroke-width="{width}" stroke-linecap="round"{d}/>'
            + mono(cx + 28, y, label_, fill='var(--muted)')
            + '</g>'
        )
        cx += 28 + len(label_) * 7.3 + 18
    return '<g class="legend">' + ''.join(out) + '</g>'


def pts(
    samples: list[tuple],
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    tmin: float,
    tmax: float,
    vmin: float,
    vmax: float,
    ti: int = 0,
    vi: int = 2,
) -> str:
    """Polyline points for a series: column ti against column vi of each sample, scaled into the box."""
    out = []
    for sm in samples:
        t, v = sm[ti], sm[vi]
        if t < tmin or t > tmax:
            continue
        X = x0 + (x1 - x0) * (t - tmin) / (tmax - tmin)
        Y = y0 - (y0 - y1) * (v - vmin) / (vmax - vmin)
        out.append(f'{X:.1f},{Y:.1f}')
    return ' '.join(out)


SIG = {'x0': 56, 'x1': SW_ - 16, 'y0': 160, 'y1': 28}


def signal_switch() -> str:
    """The switch's signal pane: a strip chart of the model."""
    tr = sw_run(SW['sched'], SW['T0'])
    x0, x1, y0, y1 = SIG['x0'], SIG['x1'], SIG['y0'], SIG['y1']
    tmin, tmax = SW['T0'] - SW['win'], SW['T0']
    s = (
        '<g class="ax">'
        + axes(
            SW_,
            SH,
            x0,
            x1,
            y0,
            y1,
            'time, h (the last 40 h)',
            'level, relative',
            [(i / 4, '') for i in range(5)],
            [(0, '0'), (2.5 / 5.8, '2.5'), (5 / 5.8, '5')],
        )
        + '</g>'
    )
    s += f'<polyline class="tr-in" points="{pts(tr, x0, x1, y0, y1, tmin, tmax, 0, 1.6, vi=1)}" fill="none" stroke="var(--muted)" stroke-width="1.4" stroke-dasharray="5 4"/>'
    s += f'<polyline class="tr" points="{pts(tr, x0, x1, y0, y1, tmin, tmax, 0, 5.8)}" fill="none" stroke="var(--accent-text)" stroke-width="2.2" stroke-linejoin="round"/>'
    s += f'<circle class="now" cx="{x1}" cy="{y0 - (y0 - y1) * tr[-1][2] / 5.8:.1f}" r="4" fill="var(--accent-text)"/>'
    s += legend(
        [('LacY, the pump', 'var(--accent-text)', 2.2, ''), ('extracellular lactose (slider)', 'var(--muted)', 1.4, '5 4')],
        x0,
        y0 + 32,
    )
    return pane(
        s,
        SW_,
        SH,
        'Strip chart of the pump level over the last forty hours: lactose rose at hour 6 and fell back '
        'at hour 16, the pump switched on and has stayed on.',
        ' data-chart="sw" preserveAspectRatio="none"',
    )


def fig_switch() -> tuple[str, str]:
    """The switch figure: (panes, controls and chain)."""
    end = sw_run(SW['sched'], SW['T0'])[-1]
    panes = (
        pane_html('cell', 'cell', 'sw-r1', f'lactose in  {end[3]:.2f}', cell_switch())
        + pane_html('circuit', 'circuit', 'sw-r2', '1 positive loop', circuit_switch())
        + pane_html('signal', 'level', 'sw-r3', f'LacY  {end[2]:.2f}  on', signal_switch())
    )
    ctl = (
        '<div class="ctl"><label for="sw-L">extracellular lactose</label>'
        f'<input id="sw-L" type="range" min="0" max="150" value="{int(SW["L0"] * 100)}" aria-label="Lactose outside the cell" style="--p: {SW["L0"] / 1.5 * 100:.0f}%">'
        f'<output for="sw-L" id="sw-Lv">{SW["L0"]:.2f}</output></div>'
    )
    return f'<div class="deep">{panes}</div>', ctl


# ================================================================ the clock (the circadian loop)
def cell_clock() -> str:
    """The clock's cell pane."""
    p = 'cck'
    s = BF.defs(p)
    s += '<ellipse cx="175" cy="150" rx="138" ry="92" fill="var(--paper)" stroke="var(--muted)" stroke-width="1.4"/>'
    s += '<ellipse cx="175" cy="150" rx="132" ry="86" fill="none" stroke="var(--muted)" stroke-width="1.4"/>'
    s += label(175, 226, 'nucleus', fill='var(--muted)', size=12)
    s += BF.gene(186, 150, 76, p) + BF.helix(66, 286, 150)
    s += label(224, 180, '<tspan font-style="italic">Per, Cry</tspan>', size=12)
    s += BF.lobe(136, 118, 16, 12, p) + BF.lobe(160, 114, 15, 11, p)
    s += label(146, 92, 'CLOCK:BMAL1', size=12, extra=' font-weight="600"')
    s += fx('M174 122 Q186 124 190 136', 'act', 'on')
    # the mRNA leaves, a ribosome reads it, PER and CRY are made in the cytoplasm
    s += fx('M262 150 C292 150 306 184 300 214 C294 240 272 252 246 258', 'act', 'out', width=1.6)
    s += '<circle cx="262" cy="150" r="2.6" fill="var(--accent-text)"/>'
    s += label(344, 140, 'mRNA', anchor='end', fill='var(--muted)', size=12)
    s += '<circle cx="258" cy="256" r="7.5" fill="var(--muted)" opacity="0.45"/><circle cx="264" cy="245" r="5" fill="var(--muted)" opacity="0.45"/>'
    s += BF.lobe(200, 268, 15, 11, p, 'b') + BF.lobe(224, 272, 14, 10, p, 'b')
    s += label(212, 294, 'PER:CRY', size=12, extra=' font-weight="600"')
    # the pool in the nucleus: PER:CRY that has come back in, sitting on CLOCK:BMAL1
    s += '<g class="pool" data-k="n">' + BF.lobe(96, 136, 12, 9, p, 'b') + BF.lobe(114, 142, 11, 8, p, 'b') + '</g>'
    # back into the nucleus, where they switch CLOCK:BMAL1 off
    s += fx('M184 266 C96 262 70 196 112 132', 'rep', 'back')
    s += label(334, 22, 'one trip round: about a day', anchor='end', fill='var(--muted)', size=12)
    return pane(
        s,
        PW,
        PH,
        'The circadian clock drawn as a cell: in the nucleus CLOCK and BMAL1 switch on the Per and Cry '
        'genes; the mRNA leaves, PER and CRY are made in the cytoplasm, return and switch CLOCK and BMAL1 off. '
        'One braking loop, about a day round.',
        ' data-sim="ck"',
    )


def circuit_clock() -> str:
    """The clock's circuit pane."""
    A, B, C = (90, 80, 118, 28), (270, 80, 90, 28), (180, 200, 96, 28)
    s = edge(A, B, 'act', 'on') + edge(B, C, 'act', 'make') + edge(C, A, 'rep', 'back')
    s += (
        pill(*A[:2], A[2], 'CLOCK:BMAL1')
        + pill(*B[:2], B[2], '<tspan font-style="italic">Per, Cry</tspan>')
        + pill(*C[:2], C[2], 'PER:CRY')
    )
    s += '<path d="M180 104 a24 24 0 1 1 0.1 0" fill="none" stroke="var(--accent2)" stroke-width="1.4" stroke-dasharray="3 3"/>'
    s += label(180, 134, MINUS, size=16, fill='var(--accent2-text)', extra=' font-weight="600"')
    return pane(
        s,
        PW,
        PH,
        'The same circuit as a loop of three arrows: CLOCK:BMAL1 activates Per and Cry, which make '
        'PER:CRY, which represses CLOCK:BMAL1. One braking loop.',
    )


def signal_clock() -> str:
    """The clock's signal pane."""
    tr = ck_run(CK['D'])
    x0, x1, y0, y1 = SIG['x0'], SIG['x1'], SIG['y0'], SIG['y1']
    s = (
        '<g class="ax">'
        + axes(
            SW_,
            SH,
            x0,
            x1,
            y0,
            y1,
            'time, h',
            'level, fraction of peak',
            [(i / 6, str(i * 12)) for i in range(7)],
            [(0, '0'), (1 / 1.15, '1')],
        )
        + '</g>'
    )
    s += f'<polyline class="tr-in" points="{pts(tr, x0, x1, y0, y1, 0, CK["T"], 0, 1.15, vi=4)}" fill="none" stroke="var(--muted)" stroke-width="1.4" stroke-dasharray="5 4"/>'
    s += f'<polyline class="tr" points="{pts(tr, x0, x1, y0, y1, 0, CK["T"], 0, 1.15, vi=3)}" fill="none" stroke="var(--accent2-text)" stroke-width="2.2" stroke-linejoin="round"/>'
    s += f'<circle class="now" cx="{x0}" cy="{y0 - (y0 - y1) * tr[0][3] / 1.15:.1f}" r="4" fill="var(--accent2-text)"/>'
    s += legend(
        [
            ('PER:CRY in the nucleus', 'var(--accent2-text)', 2.2, ''),
            ('CLOCK:BMAL1 activity', 'var(--muted)', 1.4, '5 4'),
        ],
        x0,
        y0 + 32,
    )
    return pane(
        s,
        SW_,
        SH,
        'Three days of the model: PER:CRY in the nucleus rises and falls with a period near a day, '
        'and CLOCK:BMAL1 activity runs opposite to it.',
        ' data-chart="ck" preserveAspectRatio="none"',
    )


def fig_clock() -> tuple[str, str]:
    """The clock figure: (panes, controls and chain)."""
    period = check_clock()
    panes = (
        pane_html('cell', 'cell', 'ck-r1', 'PER:CRY in  0.05', cell_clock())
        + pane_html('circuit', 'circuit', 'ck-r2', '1 negative loop', circuit_clock())
        + pane_html('signal', 'level', 'ck-r3', f'period  {period:.0f} h', signal_clock())
    )
    ctl = (
        '<div class="ctl"><label for="ck-D">added delay</label>'
        f'<input id="ck-D" type="range" min="0" max="{int(CK["Dmax"] * 10)}" value="{int(CK["D"] * 10)}" aria-label="Extra delay before PER:CRY acts, in hours" style="--p: 75%">'
        f'<output for="ck-D" id="ck-Dv">{CK["D"]:.1f} h</output></div>'
    )
    return f'<div class="deep">{panes}</div>', ctl


# ================================================================ the adapter (chemotaxis)
def cell_adapter() -> str:
    """The adapter's cell pane."""
    p = 'cad'
    s = BF.defs(p)
    s += BF.bilayer(20, 66, 310, p)
    # the receptor, a dimer through the membrane with its ligand bulb outside
    s += ''.join(
        f'<rect x="{x}" y="48" width="9" height="128" rx="4" fill="var(--rule)" stroke="var(--muted)" stroke-width="0.8"/>'
        for x in (160, 173)
    )
    s += BF.lobe(164, 42, 7, 6, p, 'g') + BF.lobe(178, 42, 7, 6, p, 'g')
    s += (
        '<g class="pool" data-k="L">'
        + ''.join(
            f'<circle cx="{x}" cy="{y}" r="2.6" fill="var(--muted)"/>'
            for x, y in ((214, 30), (226, 22), (238, 32), (250, 24), (262, 34), (224, 40), (246, 42))
        )
        + '</g>'
    )
    s += label(272, 50, 'food', anchor='start', fill='var(--muted)', size=12)
    # methyl groups on the receptor: the running total
    s += '<g class="pool" data-k="m">' + ''.join(BF.tagged(148, y, 'Me') for y in (92, 112, 132, 152)) + '</g>'
    s += label(18, 126, 'methyl', anchor='start', fill='var(--muted)', size=12) + label(
        18, 142, 'groups', anchor='start', fill='var(--muted)', size=12
    )
    s += label(60, 102, 'CheR', size=12, extra=' font-weight="600"') + fx('M80 100 L136 95', 'act', 'add')
    s += label(66, 166, 'CheB', size=12, extra=' font-weight="600"') + fx('M86 160 L136 150', 'rep', 'remove')
    # CheA below the receptor, with its phosphate; it drives the motor and switches CheB on
    s += BF.lobe(168, 206, 14, 10, p) + BF.lobe(188, 210, 13, 9, p) + BF.tagged(208, 196, 'P', r=8)
    s += label(224, 224, 'CheA', anchor='start', size=12, extra=' font-weight="600"')
    s += fx('M170 178 L170 194', 'act', 'act')
    s += fx('M152 208 C120 208 98 196 80 174', 'act', 'cheb')
    s += fx('M176 220 L176 248', 'act', 'motor')
    s += label(176, 266, 'run or tumble', fill='var(--muted)', size=12)
    s += '<path d="M226 258 q6 -6 12 0 t12 0 t12 0" fill="none" stroke="var(--muted)" stroke-width="1.1"/>'
    s += label(
        176,
        288,
        'methyl count &#8776; &#8747; (set point ' + MINUS + ' activity) dt',
        fill='var(--muted)',
        size=11.5,
        extra=SERIF,
    )
    return pane(
        s,
        PW,
        PH,
        'Bacterial chemotaxis drawn as a cell: attractant lowers the activity of the receptor and its '
        'kinase CheA; CheR adds methyl groups to the receptor at a steady rate and CheB, switched on by CheA, '
        'removes them, so the methyl count keeps a running total and activity returns exactly.',
        ' data-sim="ad"',
    )


def circuit_adapter() -> str:
    """The adapter's circuit pane."""
    A, B, C = (175, 70, 92, 28), (270, 190, 80, 28), (90, 190, 92, 28)
    s = edge(A, B, 'act', 'cheb') + edge(B, C, 'rep', 'remove') + edge(C, A, 'act', 'act')
    s += '<path d="M30 110 L52 176" fill="none" stroke="var(--muted)" stroke-width="1.4" marker-end="url(#fx-arrow-muted)"/>'
    s += label(26, 100, 'CheR, steady', anchor='start', fill='var(--muted)', size=12)
    s += pill(*A[:2], A[2], 'activity') + pill(*B[:2], B[2], 'CheB') + pill(*C[:2], C[2], 'methyl &#8747;')
    s += '<path d="M178 136 a24 24 0 1 1 0.1 0" fill="none" stroke="var(--accent2)" stroke-width="1.4" stroke-dasharray="3 3"/>'
    s += label(178, 166, MINUS, size=16, fill='var(--accent2-text)', extra=' font-weight="600"')
    return pane(
        s,
        PW,
        PH,
        'The same circuit as a loop: activity activates CheB, CheB represses the methyl count, the '
        'methyl count activates activity; CheR feeds the count steadily from outside the loop. One braking '
        'loop through a running total.',
    )


def signal_adapter() -> str:
    """The adapter's signal pane."""
    sched = [[0, AD['L0']], [AD['tstep'], AD['step']]]
    tr = ad_run(sched, AD['T0'])
    x0, x1, y0, y1 = SIG['x0'], SIG['x1'], SIG['y0'], SIG['y1']
    tmin, tmax = 0, AD['win']
    s = (
        '<g class="ax">'
        + axes(
            SW_,
            SH,
            x0,
            x1,
            y0,
            y1,
            'time, s (the last 120 s)',
            'activity, 0 to 1',
            [(i / 4, '') for i in range(5)],
            [(0, '0'), (1 / 3 / 1.15, 'set'), (1 / 1.15, '1')],
        )
        + '</g>'
    )
    s += f'<polyline class="tr-in" points="{pts(tr, x0, x1, y0, y1, tmin, tmax, 0, 10.5, vi=1)}" fill="none" stroke="var(--muted)" stroke-width="1.4" stroke-dasharray="5 4"/>'
    s += f'<polyline class="tr2" points="{pts(tr, x0, x1, y0, y1, tmin, tmax, 0, 8.4, vi=3)}" fill="none" stroke="var(--accent-text)" stroke-width="1.4"/>'
    s += f'<polyline class="tr" points="{pts(tr, x0, x1, y0, y1, tmin, tmax, 0, 1.15, vi=2)}" fill="none" stroke="var(--accent2-text)" stroke-width="2.2" stroke-linejoin="round"/>'
    s += f'<circle class="now" cx="{x0 + (x1 - x0) * tr[-1][0] / AD["win"]:.1f}" cy="{y0 - (y0 - y1) * tr[-1][2] / 1.15:.1f}" r="4" fill="var(--accent2-text)"/>'
    s += legend(
        [
            ('activity', 'var(--accent2-text)', 2.2, ''),
            ('methyl tags', 'var(--accent-text)', 1.4, ''),
            ('food (slider)', 'var(--muted)', 1.4, '5 4'),
        ],
        x0,
        y0 + 32,
    )
    return pane(
        s,
        SW_,
        SH,
        'Strip chart: food steps up at 30 s, receptor activity dips and climbs back to its set '
        'point exactly, while the methyl tags ramp to a new level and stays there.',
        ' data-chart="ad" preserveAspectRatio="none"',
    )


def fig_adapter() -> tuple[str, str]:
    """The adapter figure: (panes, controls and chain)."""
    panes = (
        pane_html('cell', 'cell', 'ad-r1', 'methyl  2.0', cell_adapter())
        + pane_html('circuit', 'circuit', 'ad-r2', '1 negative loop, &#8747;', circuit_adapter())
        + pane_html('signal', 'level', 'ad-r3', 'activity  0.333  at set point', signal_adapter())
    )
    ctl = (
        '<div class="ctl ctl-2"><label for="ad-L">attractant</label>'
        f'<input id="ad-L" type="range" min="0" max="{int(AD["Lmax"] * 10)}" value="{int(AD["step"] * 10)}" aria-label="Food outside the cell" style="--p: 50%">'
        f'<output for="ad-L" id="ad-Lv">{AD["step"]:.1f}</output>'
        '<button type="button" class="chip tog" id="ad-leak" aria-pressed="false">leaky integrator</button></div>'
    )
    return f'<div class="deep">{panes}</div>', ctl


# ================================================================ the hypothetical element (Sw∫)
def circuit_hypo() -> str:
    """The hypothetical switch's circuit pane."""
    A, B, S = (110, 190, 70, 28), (260, 190, 70, 28), (185, 90, 110, 28)
    s = '<path d="M30 96 L118 94" fill="none" stroke="var(--muted)" stroke-width="1.4" marker-end="url(#fx-arrow-muted)" class="fx" data-k="in"/>'
    s = s.replace('class="fx" data-k="in"', '')  # the input arrow carries dots too, drawn muted
    s = '<path class="fx" data-k="in" d="M30 96 L118 94" fill="none" stroke="var(--muted)" stroke-width="1.4" marker-end="url(#fx-arrow-muted)"/>'
    s += label(30, 82, 'a pulse', anchor='start', fill='var(--muted)', size=12)
    s += edge(S, A, 'act', 'sum', curve=-10)
    s += edge(A, B, 'act', 'ab', curve=-24)
    s += edge(B, A, 'act', 'ba', curve=-24)
    s += pill(*S[:2], S[2], 'integrator &#8747;') + pill(*A[:2], A[2], 'A') + pill(*B[:2], B[2], 'B')
    s += label(185, 195, '+', size=16, fill='var(--accent-text)', extra=' font-weight="600"')
    s += mono(20, 276, '1 positive loop  1 integrator', size=12, fill='var(--ink)')
    return pane(
        s,
        PW,
        PH,
        'A hypothetical element: a pulse feeds a running total, and the running total feeds an amplifying '
        'loop of A and B, the switch of Figure 3 with the total in place of lactose.',
        ' data-sim="hy"',
    )


def recipe_hypo() -> str:
    """The hypothetical switch's recipe pane."""
    rows = (
        ('input', 'a pulse of height 0.2 for T hours'),
        ('integrator', 'dose = 0.2 &#215; T, never forgotten'),
        ('switch', 'the lac loop of Figure 3, fed the dose'),
        ('flips when', f'dose passes {sw_thresholds()[1]:.2f}, the lac switch\'s own threshold'),
        ('never matters', 'how high the pulse was'),
    )
    s = ''
    for i, (k, v) in enumerate(rows):
        y = 44 + i * 46
        s += mono(20, y, k, fill='var(--muted)') + label(20, y + 18, v, anchor='start', size=12)
    return pane(
        s,
        PW,
        PH,
        'The recipe: a pulse, its running total, the lac switch fed the total; it flips when the dose passes the switch\'s threshold, whatever the pulse\'s height.',
    )


def signal_hypo() -> str:
    """The hypothetical switch's signal pane."""
    tr = hy_run(HY['T'])
    x0, x1, y0, y1 = SIG['x0'], SIG['x1'], SIG['y0'], SIG['y1']
    s = (
        '<g class="ax">'
        + axes(
            SW_,
            SH,
            x0,
            x1,
            y0,
            y1,
            'time, h',
            'level, relative',
            [(i / 4, str(i * 6)) for i in range(5)],
            [(0, '0'), (2.5 / 5.8, '2.5'), (5 / 5.8, '5')],
        )
        + '</g>'
    )
    s += f'<polyline class="tr-in" points="{pts(tr, x0, x1, y0, y1, 0, HY["end"], 0, 0.5, vi=1)}" fill="none" stroke="var(--muted)" stroke-width="1.4" stroke-dasharray="5 4"/>'
    s += f'<polyline class="tr2" points="{pts(tr, x0, x1, y0, y1, 0, HY["end"], 0, 2.9, vi=2)}" fill="none" stroke="var(--ink)" stroke-width="1.4"/>'
    s += f'<polyline class="tr" points="{pts(tr, x0, x1, y0, y1, 0, HY["end"], 0, 5.8, vi=3)}" fill="none" stroke="var(--accent-text)" stroke-width="2.2" stroke-linejoin="round"/>'
    s += f'<circle class="now" cx="{x0}" cy="{y0 - (y0 - y1) * tr[0][3] / 5.8:.1f}" r="4" fill="var(--accent-text)"/>'
    s += legend(
        [
            ('the switch, A', 'var(--accent-text)', 2.2, ''),
            ('integrator', 'var(--ink)', 1.4, ''),
            ('the pulse (slider)', 'var(--muted)', 1.4, '5 4'),
        ],
        x0,
        y0 + 32,
    )
    return pane(
        s,
        SW_,
        SH,
        'A day of the model: the pulse, its running total climbing and holding, and the switch, which flips only '
        'if the total passes the threshold.',
        ' data-chart="hy" preserveAspectRatio="none"',
    )


def fig_hypo() -> tuple[str, str]:
    """The hypothetical switch figure: (panes, controls and chain)."""
    lo, hi = check_hypo()
    panes = (
        pane_html('circuit', 'circuit', 'hy-r1', f'dose  {HY["s"] * HY["T"]:.2f}', circuit_hypo())
        + pane_html('circuit', 'recipe', 'hy-r2', 'Sw&#8747;, element 2', recipe_hypo())
        + pane_html('signal', 'level', 'hy-r3', 'switch  off', signal_hypo())
    )
    ctl = (
        '<div class="ctl ctl-2"><label for="hy-T">pulse length</label>'
        f'<input id="hy-T" type="range" min="0" max="{int(HY["Tmax"] * 10)}" value="{int(HY["T"] * 10)}" aria-label="Length of the input pulse, in hours" style="--p: {HY["T"] / HY["Tmax"] * 100:.0f}%">'
        f'<output for="hy-T" id="hy-Tv">{HY["T"]:.1f} h</output>'
        '<button type="button" class="chip tog" id="hy-x2" aria-pressed="false">twice the height, half the length</button></div>'
    )
    return f'<div class="deep">{panes}</div>', ctl


# ================================================================ early is reversible (the switch's two thresholds)
def sw_steady(L: float, n: int = 6000) -> list[float]:
    """Steady states of the lac switch at lactose L: x = beta h(L x), found exactly by scanning x for sign changes and
    refining each root by bisection. Returns the roots, low to high (one or three)."""
    import bisect  # noqa: F401  (kept local: the module stays dependency-free)

    g = lambda x: SW['beta'] * sw_h(L * x) - x
    xs = [SW['beta'] * i / n for i in range(n + 1)]
    roots = []
    for a, b in zip(xs, xs[1:]):
        ga, gb = g(a), g(b)
        if ga == 0:
            roots.append(a)
        elif ga * gb < 0:
            for _ in range(60):
                m = (a + b) / 2
                if g(a) * g(m) <= 0:
                    b = m
                else:
                    a = m
            roots.append((a + b) / 2)
    return roots


def sw_thresholds(lo: float = 0.1, hi: float = 1.4, steps: int = 2600) -> tuple[float, float]:
    """Where the switch commits (the low state vanishes) and where it lets go (the high state vanishes)."""
    three = [round(lo + (hi - lo) * i / steps, 4) for i in range(steps + 1)]
    bist = [L for L in three if len(sw_steady(L, 1500)) == 3]
    return min(bist), max(bist)


def fig_window() -> tuple[str, str]:
    """The early-or-late plot of the disease figure: where the switch commits and lets go as the push rises and
    falls. Returns (svg, key rows)."""
    L_off, L_on = sw_thresholds()
    assert 0.3 < L_off < 0.4 and 0.75 < L_on < 0.9, (L_off, L_on)
    Ls = [round(0.005 * i, 3) for i in range(0, 281)]  # 0 to 1.4
    roots = {L: sw_steady(L, 3000) for L in Ls}
    W, H = 380, 270  # drawn narrow so its 12 px labels stay near 11 px on a phone
    x0, x1, y0, y1 = 52, 364, 214, 40
    X = lambda L: x0 + (x1 - x0) * L / 1.4
    Y = lambda v: y0 - (y0 - y1) * v / 5.4
    s = (
        '<g class="ax">'
        + axes(
            W,
            H,
            x0,
            x1,
            y0,
            y1,
            'input toward disease',
            'the switch',
            [(L / 1.4, f'{L:g}') for L in (0, 0.5, 1.0)],
            [(0, 'off'), (5 / 5.4, 'on')],
        )
        + '</g>'
    )
    # the thresholds where the switch commits and where it lets go, measured on the model
    for L, word in ((L_off, 'off at'), (L_on, 'on at')):
        s += f'<line x1="{X(L):.1f}" y1="{y0}" x2="{X(L):.1f}" y2="{y1 - 20}" stroke="var(--muted)" stroke-width="1" stroke-dasharray="2 3"/>'
        s += mono(
            X(L), y1 - 26, f'{word} {L:.2f}', anchor='middle', fill='var(--ink)'
        )  # a row of its own, above the axis title
    lo = [(L, r[0]) for L, r in roots.items() if L <= L_on]
    hi = [(L, r[-1]) for L, r in roots.items() if L >= L_off]
    mid = [(L, r[1]) for L, r in roots.items() if len(r) == 3]
    pts_ = lambda seg: ' '.join(f'{X(L):.1f},{Y(v):.1f}' for L, v in seg)
    s += f'<polyline points="{pts_(mid)}" fill="none" stroke="var(--muted)" stroke-width="1" stroke-dasharray="2 3"/>'
    s += f'<polyline points="{pts_(lo)}" fill="none" stroke="var(--accent-text)" stroke-width="2.2"/>'
    s += f'<polyline points="{pts_(hi)}" fill="none" stroke="var(--accent-text)" stroke-width="2.2"/>'
    # the jumps: on where the low state vanishes, off where the high state vanishes
    s += (
        f'<path d="M{X(L_on):.1f} {Y(lo[-1][1]) - 6:.1f}V{Y(sw_steady(L_on + 0.01)[-1]) + 10:.1f}" fill="none" stroke="var(--accent-text)" '
        f'stroke-width="1.4" stroke-dasharray="4 3" marker-end="url(#fx-arrow)"/>'
    )
    s += (
        f'<path d="M{X(L_off):.1f} {Y(hi[0][1]) + 6:.1f}V{Y(sw_steady(L_off - 0.01)[0]) - 10:.1f}" fill="none" stroke="var(--accent-text)" '
        f'stroke-width="1.4" stroke-dasharray="4 3" marker-end="url(#fx-arrow)"/>'
    )
    # a treatment pushing back: caught early, before it commits; caught late, after
    e0, e1 = round(L_on - 0.06, 2), round(L_on - 0.24, 2)
    ve = sw_steady(e0)[0]
    s += f'<circle cx="{X(e0):.1f}" cy="{Y(ve):.1f}" r="4.5" fill="var(--paper)" stroke="var(--accent2-text)" stroke-width="2"/>'
    s += f'<path d="M{X(e0) - 8:.1f} {Y(ve) - 14:.1f}H{X(e1):.1f}" fill="none" stroke="var(--accent2-text)" stroke-width="2.2" marker-end="url(#fx-arrow-rose)"/>'
    s += mono(
        (X(e0) - 8 + X(e1)) / 2, Y(ve) - 30, 'early', anchor='middle', fill='var(--accent2-text)'
    )  # above its arrow and the tipping curve
    l0, l1 = 1.05, L_off - 0.07
    vl = sw_steady(l0)[-1]
    s += f'<circle cx="{X(l0):.1f}" cy="{Y(vl):.1f}" r="4.5" fill="var(--paper)" stroke="var(--accent2-text)" stroke-width="2"/>'
    s += f'<path d="M{X(l0) - 8:.1f} {Y(vl) + 16:.1f}H{X(l1):.1f}" fill="none" stroke="var(--accent2-text)" stroke-width="2.2" marker-end="url(#fx-arrow-rose)"/>'
    s += mono(X(l0) + 10, Y(vl) + 20, 'late', fill='var(--accent2-text)')
    fig_window.thresholds = (L_off, L_on)
    aria = (
        f'The lac switch read as a disease: as the push rises the switch stays off until {L_on:.2f}, then jumps on; as the push '
        f'falls it stays on until {L_off:.2f}. Caught early, before it commits, a short push back keeps it off; caught late, '
        f'the push back must go below {L_off:.2f}.'
    )
    key = (
        '<span><svg width="34" height="12" viewBox="0 0 34 12" aria-hidden="true"><path d="M2 6H31" stroke="var(--accent-text)" stroke-width="2.2"/></svg>the switch, settled at each push</span>'
        '<span><svg width="34" height="12" viewBox="0 0 34 12" aria-hidden="true"><path d="M2 6H31" stroke="var(--muted)" stroke-width="1" stroke-dasharray="2 3"/></svg>the tipping point between them</span>'
        '<span><svg width="34" height="12" viewBox="0 0 34 12" aria-hidden="true"><path d="M31 6H5" stroke="var(--accent2-text)" stroke-width="2.2" marker-end="url(#fx-arrow-rose)"/></svg>a treatment pushing back</span>'
    )
    return pane(s, W, H, aria, ' id="dz-plot"'), key


# ================================================================ shared pieces
def glyph(word: str, color: str = 'var(--ink)', dashed: bool = False) -> str:
    """The small trace glyph for a behaviour word."""
    dash = ' stroke-dasharray="3 2"' if dashed else ''
    return (
        f'<svg class="gl" width="32" height="16" viewBox="0 0 32 16" aria-hidden="true"><path d="{IA.TRACE[word]}" fill="none" '
        f'stroke="{color}" stroke-width="1.6" stroke-linecap="round"{dash}/></svg>'
    )


def shape_glyph(brakes: int, integ: bool = False) -> str:
    """A ring in the loop's colour with its sign, and the integral sign when the loop runs through a running total."""
    color = 'var(--accent2-text)' if brakes else 'var(--accent-text)'
    sign = MINUS if brakes else '+'
    extra = (
        f'<text x="29" y="13" font-size="10" fill="var(--ink)" style="font-family: var(--serif)" font-style="italic">&#8747;</text>'
        if integ
        else ''
    )
    return (
        f'<svg class="gl gl-w" width="44" height="18" viewBox="0 0 44 18" aria-hidden="true"><circle cx="9" cy="9" r="5.6" fill="none" stroke="{color}" stroke-width="1.6"/>'
        f'<text x="19" y="13.5" font-size="12" font-weight="600" fill="{color}">{sign}</text>{extra}</svg>'
    )


# ---------------------------------------------------------------- the spine: shape, behaviour, function
# One fixed phrase per cell, and one home: the table in chapter 01 (gen:spine), drawn from this dict by spine_row().
# Until 2026-11-22 each circuit's figure repeated its row; Kat: "avoid having the same element in two places".
# check_spine() asserts the table holds every cell and that no figure on the page repeats a row.
# A "|" in a value marks the only place its line may break. Behaviour words are the atlas's row names (remembers,
# ticks, returns exactly). `trace` keys IA.TRACE, the census's glyph for that behaviour.
SPINE = {
    'switch': {
        'name': 'switch',
        'brakes': 0,
        'integ': False,
        'trace': 'holds two states',
        'shape': 'positive feedback',
        'behaviour': 'bistable,|if strong enough',
        'function': 'copies food|that lasts',
    },
    'clock': {
        'name': 'clock',
        'brakes': 1,
        'integ': False,
        'trace': 'ticks',
        'shape': 'negative feedback',
        'behaviour': 'oscillates,|if strong and late',
        'function': 'copies the day',
    },
    'adapter': {
        'name': 'adapter',
        'brakes': 1,
        'integ': True,
        'trace': 'adapts exactly',
        'shape': 'negative feedback,|through an integrator',
        'behaviour': 'perfect adaptation,|at any gain',
        'function': 'copies the|background',
    },
    'swint': {
        'name': 'Sw&#8747;',
        'brakes': 0,
        'integ': True,
        'trace': 'adds up, commits',
        'shape': 'positive feedback,|through an integrator',
        'behaviour': 'switches on|the integrated dose',
        'function': 'copies a dose',
        'predicted': True,
    },
}
SPINE_COLS = ('shape', 'behaviour', 'function')


def spine_cells(key: str) -> dict[str, str]:
    """The inner HTML of one circuit's three cells: its glyph (shape: the loop ring; behaviour: the trace; function:
    words only, since a pictogram said nothing the words did not) and its fixed words."""
    d = SPINE[key]

    def clauses(value: str) -> str:
        return '<span class="ch-t">' + ' '.join(f'<span class="nb">{c}</span>' for c in value.split('|')) + '</span>'

    dashed = bool(d.get('predicted'))
    return {
        'shape': shape_glyph(d['brakes'], d['integ']) + clauses(d['shape']),
        'behaviour': glyph(d['trace'], dashed=dashed) + clauses(d['behaviour']),
        'function': clauses(d['function']),
    }


def spine_row(key: str, link: bool = False) -> str:
    """One <tr> of the spine: the circuit's name, then shape, behaviour, function. The same string in the table and
    under the circuit's figure (there the name links back to the table)."""
    d, cells = SPINE[key], spine_cells(key)
    name = f'<a href="#fig-spine">{d["name"]}</a>' if link else d['name']
    if d.get('predicted'):
        name += '<span class="sp-p">predicted</span>'
    tds = ''.join(f'<td><span class="sp-h">{c}</span><span class="sp-v">{cells[c]}</span></td>' for c in SPINE_COLS)
    cls = ' class="sp-pred"' if d.get('predicted') else ''
    return f'<tr{cls}><th scope="row">{name}</th>{tds}</tr>'


SPINE_HEAD = '<thead><tr><th scope="col">circuit</th>' + ''.join(f'<th scope="col">{c}</th>' for c in SPINE_COLS) + '</tr></thead>'


def spine_table() -> str:
    """Chapter 01's table: every circuit's shape, behaviour and function, one row each."""
    rows = ''.join(spine_row(k) for k in SPINE)
    return (
        '<div class="pane one"><table class="spine" aria-label="Shape, behaviour and function of each circuit">'
        + SPINE_HEAD
        + f'<tbody>{rows}</tbody></table></div>'
    )


def check_spine(page: pathlib.Path | None = None) -> int:
    """Shape, behaviour, function has one home, the table in chapter 01 (Kat, 2026-11-22: "avoid having the same
    element in two places"). The table carries every cell; on `page`, no figure repeats a row of it."""
    table, n = spine_table(), 0
    for key in SPINE:
        for col, cell in spine_cells(key).items():
            assert f'<td><span class="sp-h">{col}</span><span class="sp-v">{cell}</span></td>' in table, (key, col)
            n += 1
    assert re.findall(r'<th scope="col">(.*?)</th>', table) == ['circuit', *SPINE_COLS]
    if page is not None:
        s = page.read_text(encoding='utf-8')
        assert s.count('<!-- gen:spine -->') == 1 and 'class="spine one"' not in s, 'a spine row is repeated outside the table'
    return n


def defs_html() -> str:
    """Hidden svg defs shared by the figures: arrowheads and bars."""
    return (
        '<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>'
        '<marker id="fx-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="var(--ink)"/></marker>'
        '<marker id="fx-arrow-muted" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="var(--muted)"/></marker>'
        '<marker id="fx-arrow-ink" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="var(--ink)"/></marker>'
        '<marker id="fx-bar" viewBox="0 0 3 10" refX="2" refY="5" markerWidth="3" markerHeight="10" markerUnits="userSpaceOnUse" orient="auto"><path d="M1.5 0V10" stroke="var(--accent2-text)" stroke-width="2.2"/></marker>'
        '<marker id="fx-arrow-rose" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="var(--accent2-text)"/></marker>'
        '<marker id="fx-bar-muted" viewBox="0 0 3 10" refX="2" refY="5" markerWidth="3" markerHeight="10" markerUnits="userSpaceOnUse" orient="auto"><path d="M1.5 0V10" stroke="var(--muted)" stroke-width="2.2"/></marker>'
        '</defs></svg>'
    )


# ================================================================ a switch-off is a half-twist (the sign as a shape)
def band_svg(half_twists: int, w: float = 230, h: float = 176) -> str:
    """A paper ring with 0, 1 or 2 half-twists, drawn as depth-sorted quads. A ring with two sides is painted lime on
    one side and gray on the other; the Moebius strip has one side, so it takes one colour (rose, a brake)."""
    R, hw, tilt, N = 64.0, 19.0, math.radians(57), 144
    cx, cy = w / 2, 84
    rose = half_twists % 2 == 1
    light = (0.0, -0.45, 0.89)

    def P(u, v):
        th = half_twists * u / 2
        r = R + v * math.sin(th)
        x, y, z = r * math.cos(u), r * math.sin(u), v * math.cos(th)
        return x, y * math.cos(tilt) - z * math.sin(tilt), y * math.sin(tilt) + z * math.cos(tilt)

    quads = []
    for i in range(N):
        u0, u1 = 2 * math.pi * i / N, 2 * math.pi * (i + 1) / N
        a, b, c, d = P(u0, -hw), P(u1, -hw), P(u1, hw), P(u0, hw)
        e1 = [b[k] - a[k] for k in range(3)]
        e2 = [d[k] - a[k] for k in range(3)]
        n = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
        ln = math.sqrt(sum(t * t for t in n)) or 1.0
        n = tuple(t / ln for t in n)
        front = n[2] > 0  # the camera looks down the z axis
        shade = abs(sum(n[k] * light[k] for k in range(3)))
        quads.append(((a[2] + b[2] + c[2] + d[2]) / 4, (a, b, c, d), front, shade))
    quads.sort(key=lambda q: q[0])
    out = ''
    for _, pts4, front, shade in quads:
        base = (
            'var(--accent2)'
            if rose
            else ('var(--accent)' if front else 'color-mix(in srgb, var(--muted) 42%, var(--paper))')
        )
        edge_c = 'var(--accent2-text)' if rose else ('var(--accent-text)' if front else 'var(--muted)')
        dark = int(round(16 * (1 - shade)))
        fill = f'color-mix(in srgb, {base} {100 - dark}%, #000)'
        sx = lambda q: f'{cx + q[0]:.1f},{cy - q[1]:.1f}'
        out += (
            f'<polygon points="{" ".join(sx(q) for q in pts4)}" style="fill: {fill}; stroke: {fill}" stroke-width="0.9" stroke-linejoin="round"/>'
            f'<path d="M{sx(pts4[0])}L{sx(pts4[1])}M{sx(pts4[2])}L{sx(pts4[3])}" stroke="{edge_c}" stroke-width="1.2" fill="none"/>'
        )
    return out


def band_frames(half_twists: int, w: float = 230, M: int = 160) -> list[list[float]]:
    """The nudge's path round a band over two laps, with band_svg's geometry: each sample is the projected centre
    point, the tip of an arrow laid across the strip (so it turns with the twist) and 1 if that point faces the viewer.
    After one lap the arrow on a Moebius strip points to the other edge; after two it is back (an ant comes home upside
    down, then upright)."""
    R, hw, tilt = 64.0, 19.0, math.radians(57)
    cx, cy = w / 2, 84

    def P(u, v):
        th = half_twists * u / 2
        r = R + v * math.sin(th)
        x, y, z = r * math.cos(u), r * math.sin(u), v * math.cos(th)
        return x, y * math.cos(tilt) - z * math.sin(tilt), y * math.sin(tilt) + z * math.cos(tilt)

    out = []
    for i in range(M + 1):
        u = 4 * math.pi * i / M
        c, t = P(u, 0.0), P(u, hw * 0.92)
        out.append([round(cx + c[0], 1), round(cy - c[1], 1), round(cx + t[0], 1), round(cy - t[1], 1), int(c[2] >= 0)])
    return out


def fig_bands() -> str:
    """The three paper rings as one figure. An arrow (the nudge) travels round each band and turns with the twist;
    the trace below records which way it comes home after each lap. With an even number of half-twists it always
    comes home upright, so the loop remembers; with one, it comes home flipped and needs a second lap, so the loop
    ticks once every two laps. The static first frame shows both laps' trace, so the figure reads without JavaScript;
    the script replays the walk while the figure is on screen (not under prefers-reduced-motion)."""
    w, h = 230, 244
    X0, X1, yh, yl = 60.0, w - 26.0, 192.0, 214.0  # the trace's own axis: upright (the start) high, flipped low
    cells = [
        (0, '0 switch-offs', '+ two sides', 'var(--accent-text)'),
        (1, '1 switch-off', MINUS + ' one side', 'var(--accent2-text)'),
        (2, '2 switch-offs', '+ two sides', 'var(--accent-text)'),
    ]
    aria = {
        0: 'A plain ring: an arrow walked round it comes home pointing the same way every lap, so the loop remembers',
        1: 'A Moebius strip: an arrow walked round it comes home flipped after one lap and upright after two, so the loop ticks once every two laps',
        2: 'A ring with two half-twists: the arrow comes home upright every lap, as two switch-offs make a self-feeding loop',
    }
    frames, panes = [], []
    for k, top, bottom, col in cells:
        fr = band_frames(k, w)
        frames.append(fr)
        s1, s2 = round(math.cos(k * math.pi)), 1  # which way the arrow points on coming home after lap 1 and lap 2
        Xm, y = (X0 + X1) / 2, lambda s: yh if s > 0 else yl
        trace = f'{X0},{yh} {Xm},{yh} {Xm},{y(s1)} {X1},{y(s1)} {X1},{y(s2)}'
        hx, hy = fr[0][0], fr[0][1]
        inner = mono(w / 2, 18, top, anchor='middle', fill='var(--ink)') + band_svg(k, w, h)
        inner += f'<circle cx="{hx}" cy="{hy}" r="4.5" fill="none" stroke="var(--muted)" stroke-width="1.2"/>'  # home
        inner += (
            f'<g class="mb-m"><line class="mb-arr" x1="{hx}" y1="{hy}" x2="{fr[0][2]}" y2="{fr[0][3]}" stroke="var(--ink)" '
            f'stroke-width="1.6" marker-end="url(#fx-arrow-ink)"/><circle class="mb-dot" cx="{hx}" cy="{hy}" r="3.2" fill="var(--ink)"/></g>'
        )
        inner += mono(w / 2, 158, bottom, anchor='middle', fill=col, size=12)
        inner += mono(X1, 179, 'bistable' if k % 2 == 0 else 'oscillates: 2 laps', anchor='end', fill='var(--muted)', size=12)
        inner += mono(X0 - 6, yh + 4, 'upright', anchor='end', fill='var(--muted)', size=12)
        inner += mono(X0 - 6, yl + 4, 'flipped', anchor='end', fill='var(--muted)', size=12)
        inner += (
            f'<clipPath id="mbc{k}"><rect class="mb-clip" x="{X0 - 4}" y="184" width="{X1 - X0 + 12}" height="40" '
            f'data-x0="{X0}" data-x1="{X1}"/></clipPath>'
            f'<polyline clip-path="url(#mbc{k})" points="{trace}" fill="none" stroke="var(--ink)" stroke-width="1.6" stroke-linejoin="round"/>'
        )
        for lap, (xx, s) in enumerate(((Xm, s1), (X1, s2)), start=1):
            c = 'var(--accent-text)' if s > 0 else 'var(--accent2-text)'  # lime: home upright; rose: home flipped
            inner += f'<g class="mb-home" data-at="{lap / 2}"><circle cx="{xx}" cy="{y(s)}" r="4.5" fill="{c}"/></g>'
            inner += mono(xx, 236, f'lap {lap}', anchor='middle', fill='var(--muted)', size=12)
        panes.append(f'<div class="mb-p">{pane(inner, w, h, aria[k])}</div>')
    gap = '<div class="trio-a" aria-hidden="true"></div>'
    js = (
        '<script>\n(function () {\n'
        "  var fig = document.getElementById('fig-bands'); if (!fig) return;\n"
        '  var F = ' + json.dumps(frames, separators=(',', ':')) + ';\n'
        "  var panes = [].slice.call(fig.querySelectorAll('.mb-p'));\n"
        "  if (!panes.length || (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) || !('IntersectionObserver' in window)) return;\n"
        '  var LAP = 3400, HOLD = 1400, t0 = null, seen = false;\n'
        '  function at(fr, f) { var x = f * (fr.length - 1), i = Math.min(fr.length - 2, Math.floor(x)), a = x - i, p = fr[i], q = fr[i + 1];\n'
        '    return [p[0] + (q[0] - p[0]) * a, p[1] + (q[1] - p[1]) * a, p[2] + (q[2] - p[2]) * a, p[3] + (q[3] - p[3]) * a, a < 0.5 ? p[4] : q[4]]; }\n'
        '  function frame(t) {\n'
        '    if (!seen) { t0 = null; return; }\n'
        '    if (t0 === null) t0 = t;\n'
        '    var f = Math.min(1, ((t - t0) % (2 * LAP + HOLD)) / (2 * LAP));\n'
        '    panes.forEach(function (p, k) {\n'
        '      var q = at(F[k], f), arr = p.querySelector(\'.mb-arr\'), dot = p.querySelector(\'.mb-dot\'), clip = p.querySelector(\'.mb-clip\');\n'
        "      arr.setAttribute('x1', q[0].toFixed(1)); arr.setAttribute('y1', q[1].toFixed(1)); arr.setAttribute('x2', q[2].toFixed(1)); arr.setAttribute('y2', q[3].toFixed(1));\n"
        "      dot.setAttribute('cx', q[0].toFixed(1)); dot.setAttribute('cy', q[1].toFixed(1));\n"
        "      p.querySelector('.mb-m').setAttribute('opacity', q[4] ? 1 : 0.55);\n"
        "      clip.setAttribute('width', (f * (clip.dataset.x1 - clip.dataset.x0) + 8).toFixed(1));\n"
        "      [].forEach.call(p.querySelectorAll('.mb-home'), function (g) { g.setAttribute('opacity', f >= +g.dataset.at - 0.002 ? 1 : 0); });\n"
        '    });\n'
        '    requestAnimationFrame(frame);\n'
        '  }\n'
        '  new IntersectionObserver(function (es) { var was = seen; seen = es[0].isIntersecting; if (seen && !was) requestAnimationFrame(frame); }).observe(fig);\n'
        '})();\n</script>'
    )
    return '<div class="trio-f">' + gap.join(panes) + '</div>' + js


# ================================================================ chemistry's chain: shell, reaction, use
def atom_svg(name: str, sym: str, shells: list[int], w: float = 230, h: float = 262, rows: tuple = ()) -> str:
    """A Bohr picture of one atom (inner shells hollow, the outer shell filled) over its shape, behaviour, function."""
    cx, cy, r0, dr = w / 2, 92, 16, 14
    s = mono(cx, 16, name, anchor='middle', fill='var(--ink)')
    s += f'<circle cx="{cx}" cy="{cy}" r="12" style="fill: var(--plate)" stroke="var(--muted)" stroke-width="1"/>'
    s += label(cx, cy + 4, sym, size=12)
    for i, n in enumerate(shells):
        r = r0 + dr * (i + 1)
        outer = i == len(shells) - 1
        s += f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="var(--rule)" stroke-width="1.2"/>'
        for e in range(n):
            a = -math.pi / 2 + 2 * math.pi * e / n + (0.0 if outer else math.pi / n)
            x, y = cx + r * math.cos(a), cy + r * math.sin(a)
            fill = 'var(--ink)' if outer else 'var(--paper)'
            s += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.6" style="fill: {fill}" stroke="var(--ink)" stroke-width="1.2"/>'
    for j, (k, v) in enumerate(rows):
        y = 172 + 32 * j
        s += mono(16, y, k, fill='var(--muted)') + label(16, y + 16, v, anchor='start', size=12)
    return s


def fig_chem() -> str:
    """Three atoms drawn as Bohr pictures with the loops they match."""
    w, h = 230, 262
    atoms = [
        ('sodium', 'Na', (2, 8, 1), ('1 outer electron', 'gives it away, fizzes in water', 'salt, nerve signals')),
        ('neon', 'Ne', (2, 8), ('outer shell full', 'reacts with nothing', 'glowing signs')),
        ('carbon', 'C', (2, 4), ('4/8 outer places', 'makes four bonds', 'the backbone of life')),
    ]
    panes = []
    for name, sym, shells, (a, b, c) in atoms:
        inner = atom_svg(name, sym, shells, w, h, (('shape', a), ('behaviour', b), ('function', c)))
        panes.append(f'<div>{pane(inner, w, h, f"{name.capitalize()}: {a}; {b}; used for {c}".replace("/", " of "))}</div>')
    gap = '<div class="trio-a" aria-hidden="true"></div>'
    return '<div class="trio-f">' + gap.join(panes) + '</div>'


# ================================================================ the blank band: occupancy under two readings of a running total
def fig_band() -> str:
    """Rows one to three of the table as k-by-j grids (brakes across, running totals down, as in the hero table), filled where the census
    placed a model, under the strict reading (returns exactly) and the loose one (within a tenth). From
    results/tables_traj.json, the main definition (reference 24 filters plus rank condition)."""
    D = json.loads((ROOT / 'results' / 'tables_traj.json').read_text())
    D = D['defs']['ref24_rank'] if 'defs' in D else D['ref24_rank']
    w, h, c, gap = 300, 168, 22, 28
    panes = []
    for key, title in (('essay', 'strict: perfect adaptation'), ('essay_near', 'loose: within a tenth')):
        s = mono(w / 2, 18, title, anchor='middle', fill='var(--ink)')
        x, filled_all = 14, 0
        for nu in (1, 2, 3):
            row = D['rows'][str(nu)][key]
            cells = {tuple(int(t) for t in k.strip('()').split(',')): v for k, v in row['cells'].items()}
            filled_all += row['occupied']
            y0 = 40
            for k in range(nu + 1):
                for j in range(nu + 1):
                    X, Y = x + k * c, y0 + j * c
                    n = cells.get((k, j), 0)
                    if n:
                        s += f'<rect x="{X + 1}" y="{Y + 1}" width="{c - 2}" height="{c - 2}" rx="3" style="fill: var(--found, var(--hl))"/>'
                        s += f'<text x="{X + c / 2}" y="{Y + c / 2 + 4}" text-anchor="middle" font-size="11" fill="var(--ink)" style="font-family: var(--code)">{n}</text>'
                    else:
                        s += f'<rect x="{X + 1}" y="{Y + 1}" width="{c - 2}" height="{c - 2}" rx="3" fill="none" stroke="var(--muted)" stroke-width="1" stroke-dasharray="2 2"/>'
            s += mono(
                x + (nu + 1) * c / 2,
                150,
                f'{row["occupied"]}/{row["predicted"]}',
                anchor='middle',
                fill='var(--ink)',
            )
            x += (nu + 1) * c + gap
        aria = f'{title}: rows one to three filled ' + ', '.join(
            f'{D["rows"][str(nu)][key]["occupied"]} of {D["rows"][str(nu)][key]["predicted"]}' for nu in (1, 2, 3)  # keep-of: a screen reader says "2 of 4"
        )
        panes.append(f'<div>{pane(s, w, h, aria)}</div>')
    return '<div class="duo-f">' + ''.join(panes) + '</div>'


# ================================================================ the atlas: rows by how a circuit answers a push
ATLAS_GLYPH = {
    'ticks': IA.TRACE['ticks'],
    'remembers': IA.TRACE['holds two states'],
    'returns exactly': IA.TRACE['adapts exactly'],
    'returns partly': 'M1 12H8V3C13 3 17 8 31 8',
    'rings': IA.TRACE['rings, then settles'],
    'follows': 'M1 12H8C11 4 14 4 31 4',
}
ATLAS_RULE = {'ticks': ('-', 'has negative feedback'), 'remembers': ('+', 'has positive feedback')}
# each row's label in the field's terms; the keys are the census's row names (results/fingerprints.json)
ATLAS_LABEL = {'ticks': 'oscillates', 'remembers': 'bistable', 'returns exactly': 'perfect adaptation',
               'returns partly': 'partial adaptation', 'rings': 'resonance', 'follows': 'graded response'}


def fig_atlas() -> str:
    """One row per answer: how many groups of related models give it (one lime square each, the model count in
    brackets), how many different wirings (loop addresses) among its models, and, where a theorem applies, that every
    member meets it. An HTML table so it reflows on a phone. From results/fingerprints.json, the census's loop records
    and the groups of results/data_audit.json."""
    F = json.loads((ROOT / 'results' / 'fingerprints.json').read_text())
    S = {}
    for l in open(ROOT / 'results' / 'r31_structure_traj.jsonl'):
        r = json.loads(l)
        if 'defs' in r:
            S[r['model']] = r
    rows = ['ticks', 'remembers', 'returns exactly', 'returns partly', 'rings', 'follows']
    ok = [m for m in F['models'] if m.get('status') == 'ok' and m.get('row') in rows]
    # a row's size as evidence: one model per group of related models, filed by that model's own answer, so the six
    # rows add up to the groups filed (results/data_audit.json, atlas rows, one per publication group)
    one = set(GR.firsts(m['model'] for m in ok))
    body = ''
    for r in rows:
        mem = [m for m in ok if m['row'] == r]
        addrs = {tuple(m['address']) for m in mem if m.get('address')}
        glyph = (
            f'<svg class="gl" width="40" height="20" viewBox="0 0 32 16" aria-hidden="true"><path d="{ATLAS_GLYPH[r]}" '
            'fill="none" stroke="var(--ink)" stroke-width="1.6" stroke-linecap="round"/></svg>'
        )
        n_groups = sum(1 for m in mem if m['model'] in one)
        squares = ''.join('<i></i>' for _ in range(n_groups))
        if r in ATLAS_RULE:
            sign, word = ATLAS_RULE[r]
            key = 'plain_negative' if sign == '-' else 'plain_positive'
            met = sum(
                1
                for m in mem
                if S.get(m['model'], {}).get(key) or (sign == '+' and S.get(m['model'], {}).get('refined_positive'))
            )
            assert met == len(mem), f'{r}: {len(mem) - met} members break the sign rule'
            rule = f'every one {word}'  # an exception needs only one case, so the rule is read on every model
        else:
            rule = ''
        body += (
            f'<tr><th scope="row">{glyph}{ATLAS_LABEL[r]}</th><td class="sq"><span class="squares">{squares}</span>'
            f'<span class="n">{n_groups} <span class="raw">({len(mem)})</span></span></td>'
            f'<td class="n">{len(addrs) if addrs else "&#8211;"}</td><td class="rule">{rule}</td></tr>'
        )
    return (
        '<table class="atlas"><thead><tr><th scope="col">answer</th><th scope="col">groups (models)</th>'
        '<th scope="col">wirings</th><th scope="col">rule</th></tr></thead><tbody>' + body + '</tbody></table>'
    )


# ================================================================ diseases as rows of the spine
# One figure (Figure 12): the shared circuit and the early-or-late plot on top, then one row per disease under the
# spine's own columns. Selecting a row relabels the circuit; aging has no loop, so its row draws a bare counter and
# the plot gives way to a note. Every cell restates the page at the scope it already had; `ev` marks where the
# evidence stands (shown, predicted, conjecture, blank = nothing stated yet).
DZ_ICON = {
    'cells': (
        'one cell becomes two, then four',
        '<circle cx="6" cy="16" r="3.4"/><circle cx="15" cy="10" r="3.4"/><circle cx="15" cy="22" r="3.4"/>'
        '<circle cx="25.5" cy="5" r="3"/><circle cx="25.5" cy="12.3" r="3"/><circle cx="25.5" cy="19.7" r="3"/>'
        '<circle cx="25.5" cy="27" r="3"/>',
    ),
    'antibody': (
        'an antibody',
        '<path d="M16 28.5V17"/><path d="M16 17L8.5 7"/><path d="M16 17L23.5 7"/>'
        '<path d="M6.3 8.7L10.7 5.3"/><path d="M25.7 8.7L21.3 5.3"/>',
    ),
    'brain': (
        'a brain',
        '<path d="M16 5.5c-1.6-1.7-5.4-1.6-6.5 1-2.8.2-4.6 2.8-3.8 5.4-2.1 1.1-2.1 5 0 6.1-.3 2.9 2.6 5.1 5.5 4.2 1 2.2 3.6 3 4.8 1.3"/>'
        '<path d="M16 5.5c1.6-1.7 5.4-1.6 6.5 1 2.8.2 4.6 2.8 3.8 5.4 2.1 1.1 2.1 5 0 6.1.3 2.9-2.6 5.1-5.5 4.2-1 2.2-3.6 3-4.8 1.3"/>'
        '<path d="M16 5.5v18"/><path d="M10.2 11.5c1.8.1 3 1.2 3 3"/><path d="M21.8 11.5c-1.8.1-3 1.2-3 3"/>'
        '<path d="M9.5 18.2c1.6.2 2.9-.6 3.6-1.8"/><path d="M22.5 18.2c-1.6.2-2.9-.6-3.6-1.8"/>',
    ),
    'hourglass': (
        'an hourglass',
        '<path d="M9 4h14M9 28h14"/><path d="M10.5 4c0 6 5.5 8 5.5 12s-5.5 6-5.5 12"/>'
        '<path d="M21.5 4c0 6-5.5 8-5.5 12s5.5 6 5.5 12"/>'
        '<path d="M12.6 27.2c1-2.4 2.3-3.8 3.4-3.8s2.4 1.4 3.4 3.8z" fill="currentColor" stroke="none"/>',
    ),
}


def cite(*ns: int) -> str:
    """A citation marker as the page writes it."""
    return '<span class="cite">[' + ', '.join(f'<a href="#r{n}">{n}</a>' for n in ns) + ']</span>'


DZ_EV = {'shown': 'p-f', 'predicted': 'p-e', 'conjecture': 'p-c', 'blank': 'p-0'}
DZ_COLS = (('shape', 'which loop breaks'), ('behaviour', 'what drifts first'), ('function', 'what treatment restores'))

# name; icon; the circuit's three names (loop held on, brake lost, what piles up); loop = False draws a bare counter;
# then one list of (evidence, sentence) per column of the spine
DZ = [
    {
        'name': 'cancer',
        'icon': 'cells',
        'a': 'growth',
        'b': 'p53',
        'p': 'tumour mass',
        'loop': True,
        'shape': [('shown', f'A growth switch stuck on, its brakes deleted {cite(17)}.')],
        'behaviour': [('predicted', f'After DNA damage, a weakening p53 brake should pulse late {cite(64)}.')],
        'function': [
            ('shown', f'Late, the brake must go back: restoring p53 shrank established tumours in mice {cite(18, 19)}.'),
            (
                'shown',
                f'Retinoic acid alone, in acute promyelocytic leukaemia: 23/24 remissions, eight relapses within months {cite(68)}.',
            ),
        ],
    },
    {
        'name': 'autoimmunity',
        'icon': 'antibody',
        'a': 'effector T cells',
        'b': 'regulatory T cells',
        'p': 'tissue damage',
        'loop': True,
        'shape': [
            (
                'shown',
                'Immune memory is a switch; regulatory T cells and checkpoints are its brakes. Mutations in one gene, '
                f'FOXP3, cause IPEX, a fatal immune dysregulation {cite(20)}.',
            )
        ],
        'behaviour': [('blank', 'No test written yet.')],
        'function': [
            (
                'shown',
                'Cancer&#8217;s loop with the push reversed: checkpoint blockade treats cancer by removing the brakes '
                f'on T cells, and its immune-related adverse events are autoimmunity in the same patient {cite(21)}.',
            )
        ],
    },
    {
        'name': 'neurodegeneration',
        'icon': 'brain',
        'a': 'seeded aggregation',
        'b': 'clearance',
        'p': 'aggregates',
        'loop': True,
        'shape': [
            (
                'shown',
                f'A misfolded seed converts healthy protein into more seeds {cite(22)}; amyloid is cleared more slowly {cite(65)}.',
            )
        ],
        'behaviour': [
            ('shown', f'Amyloid shows on scans fifteen years before symptoms, in inherited Alzheimer&#8217;s {cite(63)}.'),
            ('predicted', f'Its nightly rhythm should flatten years before plaques {cite(65, 66)}.'),
        ],
        'function': [
            (
                'shown',
                f'Late, the push must go far: lecanemab, clearing amyloid after symptoms, only slowed decline {cite(67)}.',
            )
        ],
    },
    {
        'name': 'aging',
        'icon': 'hourglass',
        'a': 'a counter',
        'b': 'no brake',
        'p': 'marks on DNA',
        'loop': False,
        'shape': [
            (
                'conjecture',
                f'No loop to break: a counter that only goes up. A family&#8217;s resets, early in the embryo {cite(11, 13)}.',
            )
        ],
        'behaviour': [
            (
                'shown',
                'Nothing drifts toward a tipping point; the count itself is read. Partial reprogramming restored '
                f'youthful methylation and vision in old mice {cite(12)}.',
            )
        ],
        'function': [
            (
                'shown',
                'No brake to put back, only a reset: short cycles eased the signs of aging and lengthened life in mice '
                f'that age early {cite(69)}.',
            )
        ],
    },
]


def dz_aria(d: dict) -> str:
    if not d['loop']:
        return f'{d["name"].capitalize()}: {d["a"]} with no loop and {d["b"]}; {d["p"]} piling up and never returning'
    return (
        f'{d["name"].capitalize()}: {d["a"]} held on, a self-feeding loop; its brake, {d["b"]}, lost; '
        f'{d["p"]} piling up and never returning'
    )


def dz_icon(key: str) -> str:
    aria, body = DZ_ICON[key]
    return (
        f'<svg class="dz-ic" viewBox="0 0 32 32" role="img" aria-label="{aria}" fill="none" '
        f'stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )


def dz_circuit() -> str:
    """The shared circuit, drawn once: a self-feeding loop held on, its brake lost, and what piles up. The three
    names carry ids so a row can relabel them; g#dz-loop holds the marks a bare counter (aging) does not have."""
    w, h = 350, 300
    A, B = (175, 48, 200, 44), (175, 160, 200, 44)
    first = DZ[0]
    s = '<g id="dz-loop">'
    s += '<path d="M120 73V135" fill="none" stroke="var(--accent-text)" stroke-width="2.2" marker-end="url(#fx-arrow)"/>'
    s += '<path d="M230 135V73" fill="none" stroke="var(--accent2)" stroke-width="2.2" stroke-dasharray="4 4" marker-end="url(#fx-bar)"/>'
    s += label(112, 108, '+ held on', anchor='end', size=12, fill='var(--accent-text)')
    s += label(238, 108, MINUS + ' lost', anchor='start', size=12, fill='var(--accent2-text)')
    s += '</g>'
    for (x, y, pw, ph), slot in ((A, 'a'), (B, 'b')):
        s += (
            f'<rect id="dz-r{slot}" x="{x - pw / 2}" y="{y - ph / 2}" width="{pw}" height="{ph}" rx="{ph / 2 - 6}" fill="var(--paper)" '
            f'stroke="var(--muted)" stroke-width="1.4"/>'
        )
        s += label(x, y + 4.5, first[slot], size=12.5, extra=f' id="dz-{slot}" font-weight="600"')
    # what piles up: a ramp on its own axes, the quantity named on the y axis
    x0, x1, y0, y1 = 30, 320, 272, 216
    s += f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y0}" stroke="var(--muted)" stroke-width="1.4"/>'
    s += f'<line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y1}" stroke="var(--muted)" stroke-width="1.4"/>'
    s += f'<path d="M{x0} {y0 - 2}H110C180 {y0 - 6} 250 {y0 - 34} {x1} {y1 + 4}" fill="none" stroke="var(--accent-text)" stroke-width="2.2"/>'
    s += mono(x0, y1 - 8, first['p'], anchor='start', fill='var(--ink)', extra=' id="dz-p"')
    s += mono(x1, y0 + 18, 'time', anchor='end')
    return pane(s, w, h, dz_aria(first), ' id="dz-svg"')


def dz_table() -> str:
    """One row per disease under the spine's columns; each sentence wears its evidence mark."""

    def cell(d: dict, col: str, sub: str) -> str:
        lines = ''.join(
            f'<span class="q-l"><span class="pip {DZ_EV[ev]}" role="img" aria-label="{ev if ev != "blank" else "nothing stated yet"}"></span><span>{text}</span></span>'
            for ev, text in d[col]
        )
        return f'<td><span class="q-h">{col}: {sub}</span>{lines}</td>'

    head = '<th scope="col">disease</th>' + ''.join(
        f'<th scope="col">{c}<span class="dz-sub">{sub}</span></th>' for c, sub in DZ_COLS
    )
    rows = ''
    for i, d in enumerate(DZ):
        btn = (
            f'<button type="button" class="dz-row" data-i="{i}" aria-pressed="{"true" if i == 0 else "false"}">'
            f'{dz_icon(d["icon"])}{d["name"]}</button>'
        )
        rows += (
            ('<tr class="on">' if i == 0 else '<tr>')
            + f'<th scope="row">{btn}</th>'
            + ''.join(cell(d, c, sub) for c, sub in DZ_COLS)
            + '</tr>'
        )
    return f'<table class="q-dz dzt"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>'


def fig_disease() -> str:
    """The disease figure. Without JavaScript it reads whole: the circuit wears cancer's names, the plot is drawn,
    and the table holds every claim. With it, a row's button relabels the circuit and names the plot."""
    plot, plot_key = fig_window()
    first = DZ[0]
    top = (
        '<div class="deep">'
        + pane_html('dz', 'one circuit', 'dz-r1', first['name'], dz_circuit())
        + pane_html(
            'dz',
            'caught early or late',
            'dz-r2',
            first['name'],
            plot + '<p class="dz-none" id="dz-none" hidden>A counter has no tipping point to catch early.</p>',
        )
        + f'<div class="pane pane-dzt">{dz_table()}</div>'
        + '</div>'
    )
    ev_key = ''.join(
        f'<span><span class="pip {DZ_EV[k]}"></span>{word}</span>'
        for k, word in (('shown', 'shown'), ('predicted', 'predicted'), ('conjecture', 'conjecture'), ('blank', 'blank'))
    )
    return f'<div id="dz">{top}<p class="keyrow">{ev_key}</p><p class="keyrow">{plot_key}</p></div>'


# ================================================================ hero: three live traces
def hero() -> str:
    """The page's opening figure."""
    sw = sw_run(SW['sched'], SW['T0'])
    ck = ck_run(CK['D'])
    ad = ad_run([[0, AD['L0']], [AD['tstep'], AD['step']]], AD['T0'])
    w, h = 230, 70

    def strip(name, word, points, color, after):
        return (
            f'<div class="hs"><svg viewBox="0 0 {w} {h}" role="img" aria-label="{name}: {after}">'
            f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round" pathLength="1" class="hs-tr"/>'
            f'</svg><div class="hs-l"><span class="hs-n">{name}</span><span class="hs-w">{glyph(word, color)}{after}</span></div></div>'
        )

    a = pts(sw, 8, w - 8, h - 8, 10, 0, SW['T0'], 0, 4.2)
    b = pts(ck, 8, w - 8, h - 8, 10, 0, CK['T'], 0, 1.05, vi=3)
    c = pts(ad, 8, w - 8, h - 8, 10, 0, AD['T0'], 0, 1.05, vi=2)
    return (
        '<div class="hero-row">'
        + strip('switch', 'holds two states', a, 'var(--accent-text)', 'bistable: switches once, stays')
        + strip('clock', 'ticks', b, 'var(--accent2-text)', 'one negative loop: oscillates')
        + strip('adapter', 'adapts exactly', c, 'var(--accent2-text)', 'perfect adaptation')
        + '</div>'
    )


# ================================================================ the script
def script() -> str:
    """The page's one <script>: the model constants as P, then the JS parts below in one closure.

    The parts share that closure's names, so the order holds: helpers first, the loop last, after the
    four figures it drives."""
    P = {
        'sw': SW,
        'ck': CK,
        'ad': AD,
        'hy': HY,
        'swp': {k: SW[k] for k in ('beta', 'basal', 'n', 'tx', 'ty')},
        'sig': SIG,
        'dz': [{'name': d['name'], 'a': d['a'], 'b': d['b'], 'p': d['p'], 'loop': d['loop'], 'aria': dz_aria(d)} for d in DZ],
    }
    return (
        '<script>\n(function () {\n  var P = '
        + json.dumps(P)
        + ';\n'
        + '\n'.join([JS_HELPERS, JS_FLUX, JS_CHART, JS_SWITCH, JS_CLOCK, JS_ADAPTER, JS_HYPO, JS_DISEASE, JS_LOOP])
        + '})();\n</script>'
    )


JS_HELPERS = '''\
  var NS = 'http://www.w3.org/2000/svg';
  var RM = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function $(id) { return document.getElementById(id); }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function setP(input) { var r = (input.value - input.min) / (input.max - input.min); input.style.setProperty('--p', (r * 100).toFixed(1) + '%'); }
'''


JS_FLUX = '''\
  // ---- flux: dots travelling along every reaction arrow of a cell pane, at a speed set by the model
  function Flux(svg) {
    this.items = [];
    var self = this;
    svg.querySelectorAll('path.fx').forEach(function (p) {
      var len = p.getTotalLength(), n = Math.max(2, Math.round(len / 24)), g = document.createElementNS(NS, 'g');
      g.setAttribute('class', 'dots');
      var dots = [];
      for (var i = 0; i < n; i++) {
        var c = document.createElementNS(NS, 'circle'), p0 = p.getPointAtLength(0);
        c.setAttribute('r', '2.4'); c.setAttribute('fill', p.getAttribute('stroke')); c.setAttribute('cx', p0.x.toFixed(1)); c.setAttribute('cy', p0.y.toFixed(1)); c.setAttribute('opacity', '0');
        g.appendChild(c); dots.push(c);
      }
      p.parentNode.insertBefore(g, p.nextSibling);
      self.items.push({ k: p.getAttribute('data-k'), p: p, len: len, n: n, dots: dots, off: 0 });
    });
    this.pools = {};
    svg.querySelectorAll('g.pool').forEach(function (g) { self.pools[g.getAttribute('data-k')] = Array.prototype.slice.call(g.children); });
  }
  Flux.prototype.draw = function (rates, pools, dtWall) {
    this.items.forEach(function (f) {
      var r = clamp(rates[f.k] || 0, 0, 1), sp = f.len / f.n;
      if (!RM) f.off = (f.off + dtWall * 70 * r) % sp;
      for (var i = 0; i < f.n; i++) {
        var s = (f.off + i * sp) % f.len, d = f.dots[i];
        if (s > f.len - 9) { d.setAttribute('opacity', '0'); continue; }
        var pt = f.p.getPointAtLength(s);
        d.setAttribute('cx', pt.x.toFixed(1)); d.setAttribute('cy', pt.y.toFixed(1));
        d.setAttribute('opacity', (0.18 + 0.82 * r).toFixed(2));
      }
    });
    for (var k in pools) {
      var els = this.pools[k]; if (!els) continue;
      var v = clamp(pools[k], 0, 1) * els.length;
      els.forEach(function (e, i) { e.setAttribute('opacity', clamp(v - i, 0, 1).toFixed(2)); });
    }
  };
'''


JS_CHART = '''\
  // ---- a strip chart redrawn at the pane's true pixel width
  function Chart(svg, win, ymax, ymax2, inmax) {
    this.svg = svg; this.win = win; this.ymax = ymax; this.ymax2 = ymax2; this.inmax = inmax;
    this.tr = svg.querySelector('.tr'); this.tr2 = svg.querySelector('.tr2'); this.trin = svg.querySelector('.tr-in'); this.now = svg.querySelector('.now');
    this.ax = svg.querySelector('.ax'); this.buf = [];
    this.fit();
  }
  Chart.prototype.fit = function () {
    var w = Math.max(300, this.svg.clientWidth || 720), S = P.sig;
    this.svg.setAttribute('viewBox', '0 0 ' + w + ' 220'); this.svg.setAttribute('preserveAspectRatio', 'xMinYMin meet');
    this.x0 = S.x0; this.x1 = w - 16; this.y0 = S.y0; this.y1 = S.y1;
    var self = this, ticks = this.ax.querySelectorAll('text');
    // x ticks were placed at fractions of the old width: re-place them, and the axis line, and the x label
    this.ax.querySelectorAll('line').forEach(function (l) {
      var x1 = +l.getAttribute('x1'), x2 = +l.getAttribute('x2');
      if (x1 === x2 && x1 > S.x0) { var f = (x1 - S.x0) / (704 - S.x0); l.setAttribute('x1', (self.x0 + (self.x1 - self.x0) * f).toFixed(1)); l.setAttribute('x2', l.getAttribute('x1')); }
      else if (x1 !== x2) l.setAttribute('x2', (x2 > 100 ? self.x1 : x2));
    });
    ticks.forEach(function (t) {
      var x = +t.getAttribute('x');
      if (t.getAttribute('text-anchor') === 'end' && x > 100) t.setAttribute('x', self.x1);
      else if (t.getAttribute('text-anchor') === 'middle') { var f = (x - S.x0) / (704 - S.x0); t.setAttribute('x', (self.x0 + (self.x1 - self.x0) * f).toFixed(1)); }
    });
    // on a narrow pane the note drops under the axis label instead of running into it
    var items = this.svg.querySelectorAll('.legend .li'), narrow = w < 600, ly = S.y0 + 32;
    items.forEach(function (g, i) {
      var lx = narrow ? S.x0 : S.x0 + (+g.getAttribute('data-x')), y = narrow ? ly + 16 + 14 * i : ly, ln = g.querySelector('line'), tx = g.querySelector('text');
      ln.setAttribute('x1', lx); ln.setAttribute('x2', lx + 22); ln.setAttribute('y1', y - 4); ln.setAttribute('y2', y - 4);
      tx.setAttribute('x', lx + 28); tx.setAttribute('y', y);
    });
    this.svg.setAttribute('viewBox', '0 0 ' + w + ' ' + (narrow ? 220 + 14 * items.length : 220));
  };
  Chart.prototype.push = function (t, v, v2, vin) { this.buf.push([t, v, v2, vin]); var t0 = t - this.win; while (this.buf.length && this.buf[0][0] < t0) this.buf.shift(); };
  Chart.prototype.draw = function (tNow, fixed) {
    var x0 = this.x0, x1 = this.x1, y0 = this.y0, y1 = this.y1, win = this.win, ymax = this.ymax, ymax2 = this.ymax2, inmax = this.inmax;
    var tmin = fixed ? 0 : tNow - win, a = [], b = [], c = [];
    for (var i = 0; i < this.buf.length; i++) {
      var s = this.buf[i], X = (x0 + (x1 - x0) * (s[0] - tmin) / win).toFixed(1);
      a.push(X + ',' + (y0 - (y0 - y1) * s[1] / ymax).toFixed(1));
      if (this.tr2 && s[2] != null) b.push(X + ',' + (y0 - (y0 - y1) * s[2] / ymax2).toFixed(1));
      if (this.trin && s[3] != null) c.push(X + ',' + (y0 - (y0 - y1) * s[3] / inmax).toFixed(1));
    }
    this.tr.setAttribute('points', a.join(' '));
    if (this.tr2) this.tr2.setAttribute('points', b.join(' '));
    if (this.trin) this.trin.setAttribute('points', c.join(' '));
    var last = this.buf[this.buf.length - 1];
    if (last && this.now) { this.now.setAttribute('cx', (x0 + (x1 - x0) * (last[0] - tmin) / win).toFixed(1)); this.now.setAttribute('cy', (y0 - (y0 - y1) * last[1] / ymax).toFixed(1)); }
  };
'''


JS_SWITCH = '''\
  // ---- the switch: the lac operon
  var sw = (function () {
    var Q = P.sw, el = $('sw-L'); if (!el) return null;
    var st = { x: Q.beta * Q.basal, y: 0, L: Q.L0, t: 0 }, chart = new Chart(document.querySelector('svg[data-chart="sw"]'), Q.win, 4.2, null, 1.6);
    var flux = new Flux(document.querySelector('svg[data-sim="sw"]'));
    function h(y) { var p = Math.pow(y, Q.n); return Q.basal + (1 - Q.basal) * p / (1 + p); }
    function step(dt) { var hx = h(st.y); st.x += dt * (Q.beta * hx - st.x) / Q.tx; st.y += dt * (st.L * st.x - st.y) / Q.ty; st.t += dt; }
    function advance(hours) { var n = Math.round(hours / Q.dt); for (var i = 0; i < n; i++) { step(Q.dt); if (i % 10 === 0) chart.push(st.t, st.x, null, st.L); } }
    // replay the recorded history so the chart starts where the first frame left it
    var k = 0; for (var t = 0; t < Q.T0; t += 1) { while (k + 1 < Q.sched.length && Q.sched[k + 1][0] <= t) k++; st.L = Q.sched[k][1]; advance(1); }
    st.L = Q.L0; chart.draw(st.t);
    function readouts() {
      $('sw-r1').textContent = 'lactose in  ' + st.y.toFixed(2);
      $('sw-r3').textContent = 'LacY  ' + st.x.toFixed(2) + (st.x > 2 ? '  on' : st.x < 0.6 ? '  off' : '  deciding');
    }
    function paint(dtWall) {
      var hx = h(st.y);
      flux.draw({ 'in': st.L / 1.5, pump: clamp(st.L * st.x / 4, 0, 1), free: hx, block: 1 - hx, make: hx }, { out: st.L / 1.5, y: st.y / 4 }, dtWall);
      chart.draw(st.t);
    }
    el.addEventListener('input', function () {
      st.L = el.value / 100; $('sw-Lv').textContent = st.L.toFixed(2); setP(el);
      if (RM) { advance(20); paint(0); readouts(); }
    });
    paint(0); readouts();
    return { tick: function (dtWall) { advance(dtWall * Q.speed); paint(dtWall); }, readouts: readouts, chart: chart, box: el.closest('figure') };
  })();
'''


JS_CLOCK = '''\
  // ---- the clock: the circadian loop, recomputed for three days whenever the delay moves; a playhead sweeps it
  var ck = (function () {
    var Q = P.ck, el = $('ck-D'); if (!el) return null;
    var chart = new Chart(document.querySelector('svg[data-chart="ck"]'), Q.T, 1.15, null, 1.15);
    var flux = new Flux(document.querySelector('svg[data-sim="ck"]'));
    var run = [], D = Q.D, ph = 0, period = null;
    function compute() {
      var m = 0.6, c = 0.2, n = 0.05, hist = [], nd = Math.round(D / Q.dt), N = Math.round(Q.T / Q.dt);
      run = []; chart.buf = [];
      for (var i = 0; i <= N; i++) {
        hist.push(n);
        var nlag = i - nd >= 0 ? hist[i - nd] : hist[0], act = 1 / (1 + Math.pow(nlag / Q.K, Q.n));
        if (i % 5 === 0) { run.push([i * Q.dt, m, c, n, act]); chart.push(i * Q.dt, n, null, act); }
        var dm = (act - m) / Q.tm, dc = (m - c) / Q.tc, dn = (c - n) / Q.tn;
        m += Q.dt * dm; c += Q.dt * dc; n += Q.dt * dn;
      }
      // period from the peaks after the first day
      var ts = [], ns = [];
      run.forEach(function (r) { if (r[0] >= 24) { ts.push(r[0]); ns.push(r[3]); } });
      var peaks = [], lo = Math.min.apply(null, ns), hi = Math.max.apply(null, ns);
      for (var j = 1; j < ns.length - 1; j++) if (ns[j] > ns[j - 1] && ns[j] >= ns[j + 1]) peaks.push(ts[j]);
      period = (hi - lo > 0.02 && peaks.length > 1) ? (peaks[peaks.length - 1] - peaks[0]) / (peaks.length - 1) : null;
      chart.draw(0, true);
      $('ck-r3').textContent = period ? 'period  ' + period.toFixed(0) + ' h' : 'settles  no tick';
      $('ck-r2').textContent = '1 negative loop' + (period ? '' : ', too quick');
    }
    function at(t) { var i = clamp(Math.round(t / Q.dt / 5), 0, run.length - 1); return run[i]; }
    function paint(dtWall) {
      var r = at(ph), act = r[4];
      flux.draw({ on: act, out: r[1], make: r[1], back: Math.pow(r[3] / Q.K, Q.n) / (1 + Math.pow(r[3] / Q.K, Q.n)) }, { n: r[3] / 0.9 }, dtWall);
      if (chart.now) { chart.now.setAttribute('cx', (chart.x0 + (chart.x1 - chart.x0) * ph / Q.T).toFixed(1)); chart.now.setAttribute('cy', (chart.y0 - (chart.y0 - chart.y1) * r[3] / 1.15).toFixed(1)); }
    }
    function readouts() { $('ck-r1').textContent = 'PER:CRY in  ' + at(ph)[3].toFixed(2); }
    el.addEventListener('input', function () { D = el.value / 10; $('ck-Dv').textContent = D.toFixed(1) + ' h'; setP(el); compute(); paint(0); readouts(); });
    compute(); ph = RM ? 30 : 0; paint(0); readouts();
    return { tick: function (dtWall) { ph = (ph + dtWall * Q.T / Q.sweep) % Q.T; paint(dtWall); }, readouts: readouts, chart: chart, box: el.closest('figure') };
  })();
'''


JS_ADAPTER = '''\
  // ---- the adapter: chemotaxis
  var ad = (function () {
    var Q = P.ad, el = $('ad-L'); if (!el) return null;
    var leak = false, tog = $('ad-leak');
    var chart = new Chart(document.querySelector('svg[data-chart="ad"]'), Q.win, 1.15, 8.4, 10.5);
    var flux = new Flux(document.querySelector('svg[data-sim="ad"]'));
    var A0 = Q.rR / Q.rB;
    var st = { m: Q.m0 + (Q.kL * Math.log(1 + Q.L0 / Q.K) + Math.log(Q.rR / (Q.rB - Q.rR))) / Q.a, L: Q.L0, t: 0 };
    function act(m, L) { var z = Q.a * (m - Q.m0) - Q.kL * Math.log(1 + L / Q.K); return 1 / (1 + Math.exp(-z)); }
    function step(dt) { var A = act(st.m, st.L); st.m += dt * (Q.rR - Q.rB * A - (leak ? Q.leak * st.m : 0)); st.m = clamp(st.m, 0, 8); st.t += dt; }
    function advance(sec) { var n = Math.round(sec / Q.dt); for (var i = 0; i < n; i++) { step(Q.dt); if (i % 10 === 0) chart.push(st.t, act(st.m, st.L), st.m, st.L); } }
    st.L = Q.L0; advance(Q.tstep); st.L = Q.step; advance(Q.T0 - Q.tstep); chart.draw(st.t);
    function readouts() {
      var A = act(st.m, st.L), d = A - A0;
      $('ad-r1').textContent = 'methyl  ' + st.m.toFixed(1);
      $('ad-r3').textContent = 'activity  ' + A.toFixed(3) + (Math.abs(d) < 0.004 ? '  at set point' : d < 0 ? '  below' : '  above');
    }
    function paint(dtWall) {
      var A = act(st.m, st.L);
      flux.draw({ add: Q.rR / Q.rR * 0.5, remove: Q.rB * A / Q.rR * 0.5, act: A, cheb: A, motor: A }, { m: st.m / 6, L: st.L / Q.Lmax }, dtWall);
      chart.draw(st.t);
    }
    el.addEventListener('input', function () { st.L = el.value / 10; $('ad-Lv').textContent = st.L.toFixed(1); setP(el); if (RM) { advance(60); paint(0); readouts(); } });
    tog.addEventListener('click', function () { leak = !leak; tog.setAttribute('aria-pressed', leak ? 'true' : 'false'); if (RM) { advance(60); paint(0); readouts(); } });
    paint(0); readouts();
    return { tick: function (dtWall) { advance(dtWall * Q.speed); paint(dtWall); }, readouts: readouts, chart: chart, box: el.closest('figure') };
  })();
'''


JS_HYPO = '''\
  // ---- the hypothetical element: a pulse's running total feeds the lac switch; recomputed on input, swept by a playhead
  var hy = (function () {
    var Q = P.hy, W = P.swp, el = $('hy-T'); if (!el) return null;
    var chart = new Chart(document.querySelector('svg[data-chart="hy"]'), Q.end, 5.8, 2.9, 0.5);
    var flux = new Flux(document.querySelector('svg[data-sim="hy"]'));
    var tog = $('hy-x2'), twice = false, run = [], ph = 0, T = Q.T;
    function h(y) { var p = Math.pow(y, W.n); return W.basal + (1 - W.basal) * p / (1 + p); }
    function compute() {
      var str = twice ? 2 * Q.s : Q.s, len = twice ? T / 2 : T, x = W.beta * W.basal, y = 0, I = 0, N = Math.round(Q.end / Q.dt);
      run = []; chart.buf = [];
      for (var i = 0; i <= N; i++) {
        var t = i * Q.dt, on = t >= Q.t0 && t < Q.t0 + len, u = on ? str : 0;
        if (i % 5 === 0) { run.push([t, u, I, x]); chart.push(t, x, I, u); }
        I += Q.dt * u; var hx = h(y); x += Q.dt * (W.beta * hx - x) / W.tx; y += Q.dt * (I * x - y) / W.ty;
      }
      chart.draw(0, true);
      var dose = str * len, last = run[run.length - 1];
      $('hy-r1').textContent = 'dose  ' + dose.toFixed(2);
      $('hy-r3').textContent = 'switch  ' + (last[3] > 2 ? 'on' : 'off');
    }
    function at(t) { return run[clamp(Math.round(t / Q.dt / 5), 0, run.length - 1)]; }
    function paint(dtWall) {
      var r = at(ph);
      flux.draw({ 'in': r[1] / 0.4, sum: Math.min(1, r[2] / 1.2), ab: r[3] / 5, ba: r[3] / 5 }, {}, dtWall);
      if (chart.now) { chart.now.setAttribute('cx', (chart.x0 + (chart.x1 - chart.x0) * ph / Q.end).toFixed(1)); chart.now.setAttribute('cy', (chart.y0 - (chart.y0 - chart.y1) * r[3] / 5.8).toFixed(1)); }
    }
    function readouts() {}
    el.addEventListener('input', function () { T = el.value / 10; $('hy-Tv').textContent = T.toFixed(1) + ' h'; setP(el); compute(); paint(0); });
    tog.addEventListener('click', function () { twice = !twice; tog.setAttribute('aria-pressed', twice ? 'true' : 'false'); compute(); paint(0); });
    compute(); ph = RM ? Q.end : 0; paint(0);
    return { tick: function (dtWall) { ph = (ph + dtWall * Q.end / Q.sweep) % Q.end; paint(dtWall); }, readouts: readouts, chart: chart, box: el.closest('figure') };
  })();
'''


JS_DISEASE = '''\
  // ---- diseases as rows: a row's button relabels the one circuit and names the plot; aging draws a bare counter
  (function () {
    var box = $('dz'); if (!box) return;
    var N = P.dz, svg = $('dz-svg'), rows = [].slice.call(box.querySelectorAll('.dzt tbody tr'));
    var btns = rows.map(function (r) { return r.querySelector('.dz-row'); });
    function show(i) {
      var d = N[i];
      rows.forEach(function (r, k) { r.classList.toggle('on', k === i); btns[k].setAttribute('aria-pressed', k === i ? 'true' : 'false'); });
      $('dz-a').textContent = d.a; $('dz-b').textContent = d.b; $('dz-p').textContent = d.p;
      $('dz-r1').textContent = d.name; $('dz-r2').textContent = d.name;
      svg.setAttribute('aria-label', d.aria);
      box.classList.toggle('dz-count', !d.loop);
      $('dz-plot').style.display = d.loop ? '' : 'none'; $('dz-none').hidden = d.loop;
    }
    rows.forEach(function (r, k) {
      r.addEventListener('click', function (e) { if (!e.target.closest('a')) show(k); });   // a citation link stays a link
    });
  })();
'''


JS_LOOP = '''\
  // ---- one loop for all four; a figure runs only while it is on screen
  var sims = [sw, ck, ad, hy].filter(Boolean), last = null, frame = 0;
  sims.forEach(function (s) { s.on = !('IntersectionObserver' in window); });
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (es) { es.forEach(function (e) { sims.forEach(function (s) { if (s.box === e.target) s.on = e.isIntersecting; }); }); }, { rootMargin: '80px' });
    sims.forEach(function (s) { if (s.box) io.observe(s.box); });
  }
  function loop(now) {
    var dt = last == null ? 0 : clamp((now - last) / 1000, 0, 0.05); last = now; frame++;
    sims.forEach(function (s) { if (!s.on) return; s.tick(dt); if (frame % 6 === 0) s.readouts(); });
    requestAnimationFrame(loop);
  }
  if (!RM) requestAnimationFrame(loop);
  var ro = 'ResizeObserver' in window ? new ResizeObserver(function () { sims.forEach(function (s) { s.chart.fit(); s.chart.draw(s.chart.buf.length ? s.chart.buf[s.chart.buf.length - 1][0] : 0, s.fixed); }); }) : null;
  if (ro) sims.forEach(function (s) { ro.observe(s.chart.svg); });
  // charts drawn once over a fixed window keep their whole trace on a refit
  sims.forEach(function (s) { s.fixed = (s === ck || s === hy); });
  document.querySelectorAll('.ctl input[type=range]').forEach(setP);
'''


# ================================================================ injection
BLOCKS = {
    'defs': defs_html,
    'spine': spine_table,
    'bands': fig_bands,
    'band': fig_band,
    'atlas': fig_atlas,
    'chem': fig_chem,
    'hypo': lambda: fig_hypo()[0],
    'hypo-ctl': lambda: fig_hypo()[1],
    'switch': lambda: fig_switch()[0],
    'switch-ctl': lambda: fig_switch()[1],
    'clock': lambda: fig_clock()[0],
    'clock-ctl': lambda: fig_clock()[1],
    'adapter': lambda: fig_adapter()[0],
    'adapter-ctl': lambda: fig_adapter()[1],
    'disease': fig_disease,
    'script': script,
}


def inject(page: pathlib.Path = PAGE) -> None:
    """Write each generated block between its gen markers in the page."""
    s = page.read_text(encoding='utf-8')
    for name, fn in BLOCKS.items():
        pat = re.compile(r'(<!-- gen:' + name + r' -->).*?(<!-- /gen:' + name + r' -->)', re.S)
        assert pat.search(s), name
        body = fn()
        s = pat.sub(lambda m: m.group(1) + '\n' + body + '\n' + m.group(2), s, count=1)  # noqa: B023 - sub() calls it at once, in this iteration
    page.write_text(s, encoding='utf-8')
    print('injected', ', '.join(BLOCKS), 'into', page.name)


if __name__ == '__main__':
    check_all()
    if '--check' not in sys.argv:
        inject()
    check_spine(PAGE)  # the page as it now stands: the table once, no row repeated
    print('spine on the page: one table, no row repeated under a figure')
