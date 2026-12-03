// The element cards' live strips: one small honest circuit per behaviour, each with ONE knob.
// The signs permit a range of behaviours; the knob sets a strength (or a pulse length) and the circuit decides.
// Every line drawn is the circuit's own Euler output; every readout is measured from that output, not written in.
// Inlined into the page by analysis/interactive.py; checked by `node tools/check_elsims.js`.
// a = n - k self-feeding loops, k braking, j running totals.
// ElSims.respond() (below the strips) is the table's test mode: one input, every element's circuit, one time axis.
var ElSims = (function () {
  function hk(v, K, P) { var q = Math.pow(Math.max(v, 0) / K, P); return q / (1 + q); }   // rising Hill
  function fix(v, d) { return v.toFixed(d === undefined ? 2 : d); }
  // upward crossings of a level, as indices into a full-resolution series
  function ups(arr, from, to, level) { var u = [], i; for (i = Math.max(1, from); i < to; i++) if (arr[i - 1] < level && arr[i] >= level) u.push(i); return u; }
  // mean over whole cycles: from the first upward crossing of the level to the last, so no part-cycle tips it
  function cycleMean(arr, from, to, level) {
    var u = ups(arr, from, to, level), a = u.length > 1 ? u[0] : from, z = u.length > 1 ? u[u.length - 1] : to, s = 0, i;
    for (i = a; i < z; i++) s += arr[i];
    return s / (z - a);
  }
  // the mean over the last period at every sampled point (null until a whole period has passed), drawn faint
  function runMean(arr, per, every) {
    var out = [], p = Math.round(per), s = 0, i;
    for (i = 0; i < arr.length; i++) { s += arr[i]; if (i >= p) s -= arr[i - p]; if (i % every === 0) out.push(i >= p ? s / p : null); }
    return out;
  }
  // mean time between spikes (upward crossings), in the sim's time units
  function interval(arr, from, to, level, dt) { var u = ups(arr, from, to, level); return u.length > 1 ? (u[u.length - 1] - u[0]) / (u.length - 1) * dt : Infinity; }

  // ---- self-feeding loops: weak, one state; strong, one more state per loop ----
  // Hub X and one partner per loop; partner p adds 3^p to X and is switched on by X at a threshold between two levels
  // (Hill 6), so each partner that is on holds the next one off. The levels grow threefold, so the strip draws them on a log scale. Weak loops cannot hold even the first partner on: every
  // start ends low. Strong loops make each partner a stable step: m loops, m + 1 states.
  function states(m, strong) {
    var s = strong ? 1 : 0.15, dt = 0.02, N = Math.round(40 / dt), L = [], K = [], lines = [], ends = [], q, i, p;
    for (q = 0; q <= m; q++) L.push(0.1 + (Math.pow(3, q) - 1) / 2);
    for (p = 0; p < m; p++) K.push(Math.sqrt(L[p] * L[p + 1]));
    for (q = 0; q <= m; q++) {
      var x = L[q] * s + 0.1 * (1 - s), P = [], tr = [];
      for (p = 0; p < m; p++) P.push(p < q ? s : 0);
      for (i = 0; i < N; i++) {
        var sum = 0; for (p = 0; p < m; p++) sum += P[p] * Math.pow(3, p);
        x += dt * (0.1 + sum - x);
        for (p = 0; p < m; p++) P[p] += dt * (s * hk(x, K[p], 6) - P[p]);
        if (i % 8 === 0) tr.push(x);
      }
      lines.push(tr); ends.push(x);
    }
    var lv = [];
    ends.slice().sort(function (a, b) { return a - b; }).forEach(function (v) { if (!lv.length || v - lv[lv.length - 1] > 0.2) lv.push(v); });
    return {lines: lines, log: true, lo: 0.08, hi: L[m] * 1.4, n: lv.length, T: 40, y: 'amount of X',
      key: [['line', 'X, from ' + (m + 1) + ' starting levels']],
      say: lv.length === 1 ? 'every start ends at one level: 1 stable state' : 'starts end on ' + lv.length + ' levels: ' + lv.length + ' stable states'};
  }

  // ---- a running total feeding a switch: a short pulse is ignored, a long one of the same height commits ----
  // j totals, each adding up its own signal (pulses of height 0.2, staggered so each builds in turn); the switch reads
  // their product, so it commits only once every total has passed 0.80. The switch is bistable on its own, so once
  // flipped it stays; the totals never forget either (pure running totals).
  function commit(j, long) {
    var dt = 0.01, N = Math.round(30 / dt), T = long ? 6 : 2.5, H = 0.2, x = 0.2, y = 0.16, I = [], tr = [], tots = [], band = [], k, i;
    for (k = 0; k < j; k++) { I.push(0); tots.push([]); }
    for (i = 0; i < N; i++) {
      var t = i * dt, drive = 1, anyOn = false;
      for (k = 0; k < j; k++) { var t0 = 1 + k * 2.5, on = t >= t0 && t < t0 + T; anyOn = anyOn || on; I[k] += dt * (on ? H : 0); drive *= hk(I[k], 0.8, 6); }
      x += dt * (0.2 + 3.8 * hk(y, 1.6, 4) - x);
      y += dt * (x * (0.8 + 6 * drive) - y);
      if (i % 6 === 0) { tr.push(x); for (k = 0; k < j; k++) tots[k].push(I[k] / 0.8 * 2.2); band.push(anyOn ? 1 : 0); }
    }
    var on_ = x > 2;
    return {lines: [tr], totals: tots, guide: 2.2, guideLab: 'integrator 0.80', lo: 0, hi: 4.4, band: band, committed: on_, dose: H * T, T: 30, y: 'amount of X',
      key: [['line', 'X, the switch']].concat(tots.map(function (_, q) { return ['tot' + (q + 1), j > 1 ? 'integrator ' + (q + 1) : 'integrator']; }), [['guide', 'integrator threshold, 0.80'], ['band', 'input on, height 0.2']]),
      say: (long ? 'long' : 'short') + ' pulse, dose ' + fix(H * T) + (j > 1 ? ' each' : '') + (on_ ? ' > 0.80: switches' : ' < 0.80: no response')};
  }

  // ---- a braking ring: settles below Thron's secant threshold, ticks above it ----
  // Five steps in a ring, the last switching the first off (Hill 4); loop gain G = 4 (1 - x*/b) at the steady state x*.
  var RING = 5, RH = 4, SEC = Math.pow(1 / Math.cos(Math.PI / RING), RING);
  function ringFix(b) { var lo = 0, hi = b, mid = 0, k; for (k = 0; k < 60; k++) { mid = (lo + hi) / 2; if (mid < b / (1 + Math.pow(mid, RH))) lo = mid; else hi = mid; } return mid; }
  function ringGain(b) { return RH * (1 - ringFix(b) / b); }
  function ringStep(xs, b, extra, dt) {
    var nx = xs.slice(), s;
    nx[0] += dt * (Math.max(0, b / (1 + Math.pow(xs[RING - 1], RH)) + extra) - xs[0]);
    for (s = 1; s < RING; s++) nx[s] += dt * (xs[s - 1] - xs[s]);
    return nx;
  }
  function ring(strong) {
    var b = strong ? 13 : 2.5, dt = 0.02, N = Math.round(90 / dt), xf = ringFix(b), xs = [], full = [], tr = [], i, s;
    for (s = 0; s < RING; s++) xs.push(xf * (s === 0 ? 1.6 : 1));             // a push off the steady state
    for (i = 0; i < N; i++) { xs = ringStep(xs, b, 0, dt); full.push(xs[RING - 1]); if (i % 7 === 0) tr.push(xs[RING - 1]); }
    var late = full.slice(Math.round(N * 0.6)), sw = Math.max.apply(null, late) - Math.min.apply(null, late), G = ringGain(b), tick = sw > 0.05 * xf;
    return {lines: [tr], lo: 0, hi: 4.2, ticks: tick, gain: G, T: 90, y: 'amount of X', key: [['line', 'X, the ring\u2019s fifth step, after a perturbation']],
      say: 'loop gain ' + fix(G, 1) + (G > SEC ? ' > ' : ' < ') + fix(SEC) + ', the 5-step threshold: ' + (tick ? 'sustained oscillation' : 'stable steady state')};
  }

  // ---- a self-feeding switch with a slow brake: weak brake holds, strong brake fires and resets ----
  // x feeds itself (Hill 4) on a basal input; y follows x slowly and switches x off with strength c.
  // (A brake stronger still, c = 0.9, pins x low: the third behaviour the signs permit.)
  var RA = 0.8, REPS = 0.08;
  function relaxStep(st, c, u, dt) {
    var x = st[0], y = st[1];
    st[0] = x + dt * ((RA + u + 3 * hk(x, 1.5, 4)) / (1 + Math.pow(c * y, 2)) - x);
    st[1] = y + dt * REPS * (x - y);
  }
  function relax(c) {
    var st = [0.3, 0.3], dt = 0.02, N = Math.round(200 / dt), full = [], tr = [], i;
    for (i = 0; i < N; i++) { relaxStep(st, c, 0, dt); full.push(st[0]); if (i % 10 === 0) tr.push(st[0]); }
    var late = full.slice(Math.round(N / 2)), lo = Math.min.apply(null, late), hi = Math.max.apply(null, late);
    return {full: full, tr: tr, fires: hi - lo > 1, level: late[late.length - 1], dt: dt};
  }
  function relaxCard(strong) {
    var r = relax(strong ? 0.5 : 0.2), per = interval(r.full, Math.round(r.full.length / 2), r.full.length, 1.6, r.dt);
    return {lines: [r.tr], lo: 0, hi: 3.4, fires: r.fires, T: 200, y: 'amount of X', key: [['line', 'X, positive feedback and slow negative feedback']],
      say: 'negative feedback gain ' + (strong ? 'high: relaxation oscillation, period ' + Math.round(per) : 'low: high steady state at ' + fix(r.level, 1))};
  }

  // ---- working memory: two self-feeding loops hold a state, one brake wears it away ----
  // A pulse sets it; the brake b follows the state. Leaky brake (the parent): weak holds, strong lets go.
  // Brake through a running total of (state - 0.5): it always lets go, and the strength only sets when.
  // acc (1 or 2): the setting signals arrive through that many running totals (pulses staggered), read together, so a
  // short pulse is ignored and a long one commits.
  function memory(opt) {
    var dt = 0.02, N = Math.round(120 / dt), x = 0.2, p = 0.2, b = 0, I = [0, 0], tr = [], band = [], tots = [[], []], bt = [], i, q, held = 0, letGo = null;
    var c = opt.strong ? 0.6 : 0.25, T = opt.acc ? (opt.long ? 6 : 2.5) : 3, na = opt.acc || 0, end = 4 + (na > 1 ? 2.5 : 0) + T;
    for (i = 0; i < N; i++) {
      var t = i * dt, on = t >= 4 && t < end, kick;
      // a pulse kicks the state up while it lasts; through running totals, the kick is theirs, read by a switch at 0.80 each
      if (na) {
        kick = t < end + 2 ? 3 : 0;
        for (q = 0; q < na; q++) { I[q] += dt * (t >= 4 + 2.5 * q && t < 4 + 2.5 * q + T ? 0.2 : 0); kick *= hk(I[q], 0.8, 6); }
      } else kick = on ? 3 : 0;
      x += dt * ((0.2 + 3.8 * hk(p, 1.6, 4) + kick) / (1 + Math.pow(c * b, 2)) - x);
      p += dt * (x - p);
      b += dt * 0.05 * (opt.integral ? x - 0.5 : x - b); if (b < 0) b = 0;
      if (x > 2) held++; else if (held > 100 && letGo === null) letGo = t;
      if (i % 10 === 0) { tr.push(x); band.push(on ? 1 : 0); for (q = 0; q < na; q++) tots[q].push(I[q] / 0.8 * 2.2); bt.push(b); }
    }
    var set = held > 100, stays = x > 2;
    var what = !set ? 'no response' : stays ? 'persistent memory' : (na ? 'switches, then ' : '') + 'released at t = ' + Math.round(letGo);
    // the brake's running total, when it is one, drawn last (its square is the last in the shape), scaled to the plot
    tots = tots.slice(0, na);
    var bmax = Math.max.apply(null, bt) || 1;
    if (opt.integral) tots.push(bt.map(function (v) { return v / bmax * 3.3; }));
    return {lines: [tr], totals: tots, lo: 0, hi: 4.4, band: band, set: set, holds: stays, letGo: letGo, T: 120, y: 'amount of X',
      guide: na ? 2.2 : undefined, guideLab: na ? 'integrator 0.80' : undefined,
      key: [['line', 'X, held by two positive feedback loops']].concat(tots.map(function (_, q) { return ['tot' + (q + 1), (tots.length > 1 ? 'integrator ' + (q + 1) : 'integrator') + (opt.integral && q === tots.length - 1 ? ', on the negative loop (scaled)' : '')]; }),
        na ? [['guide', 'integrator threshold, 0.80'], ['band', 'input on, height 0.2']] : [['band', 'input pulse']]),
      say: (na ? (opt.long ? 'long' : 'short') + ' pulse, dose ' + fix(0.2 * T) + (na > 1 ? ' each' : '') + (set ? ' > 0.80: ' : ' < 0.80: ') : 'negative feedback gain ' + (opt.strong ? 'high: ' : 'low: ')) + what};
  }

  // ---- a clock whose mean is held by a running total: a push lifts it, the total brings the mean back exactly ----
  // The ticking five-step ring (b = 13); a running total u of (set point - output) adds to its production, where the
  // push (+3) also lands, so at steady state u cancels the push and the mean is the set point again, exactly.
  // What the total's speed decides: a fast total keeps the clock ticking through the push; with a slow one, rest and
  // rhythm both exist, and the push knocks the clock to rest, still at its old mean.
  var KI = [0.3, 0.08], KA = [0.006, 0.003], DSTEP = 3;
  function clockMean(strong) {
    var b = 13, ki = strong ? KI[0] : KI[1], dt = 0.02, N = Math.round(300 / dt), step = 40, xs = [], u = 0, full = [], tr = [], i, s;
    for (s = 0; s < RING; s++) xs.push(1.6);
    var pre = [];                                                       // the free clock's own mean is the set point
    for (i = 0; i < Math.round(300 / dt); i++) { xs = ringStep(xs, b, 0, dt); pre.push(xs[RING - 1]); }
    var r = cycleMean(pre, Math.round(pre.length / 2), pre.length, 2);
    for (i = 0; i < Math.round(600 / dt); i++) { xs = ringStep(xs, b, u, dt); u += dt * ki * (r - xs[RING - 1]); }   // settle with the total on
    for (i = 0; i < N; i++) {
      var d = i * dt >= step ? DSTEP : 0;
      xs = ringStep(xs, b, u + d, dt); u += dt * ki * (r - xs[RING - 1]); full.push(xs[RING - 1]);
    }
    for (i = 0; i < N; i += 10) tr.push(full[i]);
    var k0 = Math.round(step / dt), before = cycleMean(full, 0, k0, 2),
      after = cycleMean(full, N - Math.round(60 / dt), N, 2), late = full.slice(N - Math.round(60 / dt)),
      tick = Math.max.apply(null, late) - Math.min.apply(null, late) > 0.5;
    return {lines: [tr], faint: [runMean(full, interval(full, 0, k0, 2, dt) / dt, 10)], guide: r, guideLab: 'set', lo: 0, hi: 5, mark: step / (N * dt), mean: [before, after], set: r, T: 300, y: 'amount of X',
      key: [['line', 'X, the clock'], ['faint', 'period-averaged X'], ['guide', 'set point'], ['mark', 'step disturbance, +3 to production']],
      ticks: tick,
      say: 'period-averaged X ' + fix(before) + ' before the step, ' + fix(after) + ' after: ' + (tick ? 'sustained oscillation' : 'perfect adaptation, stable steady state')};
  }

  // ---- the firing switch with a running total on its input: a step speeds it up, then the total brings it back ----
  // The total u of (set point - x) adds to the input where the step (+0.15) lands, so at steady state it cancels the step
  // exactly and the spikes return to their old pace.
  var RSTEP = 0.15;
  function relaxAdapt(strong) {
    var c = 0.5, ki = strong ? KA[0] : KA[1], dt = 0.02, N = Math.round(1100 / dt), step = 160, st = [0.3, 0.3], u = 0, full = [], tr = [], i;
    var free = relax(c), r = cycleMean(free.full, Math.round(free.full.length / 2), free.full.length, 1.6);
    for (i = 0; i < Math.round(1500 / dt); i++) { relaxStep(st, c, u, dt); u += dt * ki * (r - st[0]); }   // settle with the total on
    for (i = 0; i < N; i++) {
      var inp = i * dt >= step ? RSTEP : 0;
      relaxStep(st, c, inp + u, dt); u += dt * ki * (r - st[0]); full.push(st[0]);
      if (i % 10 === 0) tr.push(st[0]);
    }
    var k0 = Math.round(step / dt), w = Math.round(120 / dt);
    var before = interval(full, 0, k0, 1.6, dt), just = interval(full, k0, k0 + Math.round(80 / dt), 1.6, dt), after = interval(full, N - w, N, 1.6, dt);
    return {lines: [tr], faint: [runMean(full, before / dt, 10)], guide: r, guideLab: 'set', lo: 0, hi: 3.4, mark: step / (N * dt), every: [before, just, after], set: r,
      T: 1100, y: 'amount of X', key: [['line', 'X, spiking'], ['faint', 'period-averaged X'], ['guide', 'set point'], ['mark', 'step input, +0.15']],
      mean: [cycleMean(full, 0, k0, 1.6), cycleMean(full, N - w, N, 1.6)],
      say: 'period ' + Math.round(before) + '; after the step ' + Math.round(just) + ', then ' + Math.round(after) + ' again'};
  }

  // ---- a running total with no loop: counts up while more comes in than goes out, runs down otherwise ----
  function count(up) {
    var x = up ? 0.5 : 4.5, dt = 0.1, N = Math.round(60 / dt), tr = [], i, rate = up ? 0.07 : -0.07;
    for (i = 0; i < N; i++) { x = Math.max(0, x + dt * rate); if (i % 2 === 0) tr.push(x); }
    return {lines: [tr], lo: 0, hi: 5, T: 60, y: 'integrator state', key: [['line', 'the integrator']], say: up ? 'net flux in > out: integrates, nothing stops it' : 'net flux in < out: depletes to empty'};
  }

  // ================================================================ the table's test: one input, every circuit
  // ElSims.respond(kind, n, k, j, test) runs the element's circuit under one shared input on one shared time axis
  // (0 to 60, arbitrary units; the input starts at 10), so the tiles can be read side by side as small multiples.
  // The four circuits the essay walks through are its own verified models, ported from analysis/circuit_figures.py:
  // the lac switch (SW), Figure 9's accumulating switch (HY), the chemotaxis adapter (AD) and the delayed clock (CK).
  // The rest are the strips' circuits above. Each circuit reads the input at its hub in its own units, through one
  // gain fixed per circuit (GAIN), so the same input is strong or weak for every tile alike: each circuit's height
  // threshold sits between the long weak pulse and the short strong one. The firing switch runs on a faster clock
  // (speed, circuit units per axis unit), since every axis here is arbitrary.
  var TT = 60, T0 = 10, SAMP = 0.2, NS = Math.round(TT / SAMP) + 1;   // SAMP divides every circuit's dt (x speed) exactly
  var TESTS = [['none', 'no input'], ['short', 'short strong pulse'], ['long', 'long weak pulse'], ['step', 'step'], ['loop', 'low vs high loop gain']];
  // the input: height and length (axis units). The long weak pulse is Figure 9's own (0.2 for 6, a dose of 1.2); the
  // short strong one is five times as high for a third of the time; the step holds 0.5 from t = 10 on
  var PULSE = {short: [1, 2], long: [0.2, 6], step: [0.5, Infinity], loop: [1, 2]};
  function input(test, t) { var p = PULSE[test]; return p && t >= T0 && t < T0 + p[1] ? p[0] : 0; }
  function inputSeries(test) { var out = [], i; for (i = 0; i < NS; i++) out.push(input(test, i * SAMP)); return out; }
  function dose(test) { var p = PULSE[test]; return p ? p[0] * Math.min(p[1], TT - T0) : 0; }

  // the essay's models, constants as in analysis/circuit_figures.py
  var SW = {beta: 5, basal: 0.05, n: 3, tx: 1, ty: 0.2, L0: 0.5};
  var AD = {a: 2, m0: 2, kL: 1, K: 1, rR: 0.1, rB: 0.3};
  var CK = {K: 0.3, n: 4, tm: 1, tc: 1, tn: 1, D: 9};
  function swH(y) { var q = Math.pow(Math.max(y, 0), SW.n); return SW.basal + (1 - SW.basal) * q / (1 + q); }
  // one Euler step of the lac switch at lactose L; beta is the self-feeding loop's strength
  function swStep(s, L, beta, dt) { var x = s[0], y = s[1]; s[0] = x + dt * (beta * swH(y) - x) / SW.tx; s[1] = y + dt * (L * x - y) / SW.ty; }
  function adAct(m, L) { return 1 / (1 + Math.exp(-(AD.a * (m - AD.m0) - AD.kL * Math.log(1 + L / AD.K)))); }

  // run a model on the shared axis: init() gives its state, step(state, u, dt) moves it, read(state) is what the tile
  // draws. pre: axis units run with no input first, so "no input" shows what the circuit does on its own.
  function onAxis(test, m) {
    var s = m.init(), sp = m.speed || 1, dt = m.dt, per = Math.round(SAMP * sp / dt), out = [], i, q;
    if (Math.abs(per * dt - SAMP * sp) > 1e-9) throw new Error('sample spacing must be a whole number of steps');
    for (i = 0; i < Math.round((m.pre || 0) * sp / dt); i++) m.step(s, 0, dt);
    for (i = 0; i < NS; i++) {
      out.push(m.read(s));
      for (q = 0; q < per; q++) m.step(s, m.gain * input(test, (i + q / per) * SAMP), dt);
    }
    out.held = m.held ? m.held(s) : null;
    return out;
  }

  // each kind's circuit, built for one loop strength (strong: the strength its strip shows first)
  var GAIN = {count: 1, sw: 1, hy: 1, states: 1.25, commit: 1, ck: 0.5, ring: 3, adapt: 10, relax: 0.5, memory: 3};
  function circuit(kind, n, k, j, strong) {
    var m = n - k, i;
    switch (kind) {
      case 'count': // a running total with no loop: it adds up whatever comes in
        return {lo: 0, hi: 2.4, dt: 0.05, gain: GAIN.count, init: function () { return [0]; }, step: function (s, u, dt) { s[0] += dt * u; }, read: function (s) { return s[0]; }};
      case 'states':
        if (m === 1) // the lac switch, its lactose at 0.5 (inside the window where it holds either state) plus the input
          return {lo: 0, hi: 5.5, dt: 0.01, pre: 40, gain: GAIN.sw, init: function () { return [SW.beta * SW.basal, 0]; },
            step: function (s, u, dt) { swStep(s, SW.L0 + u, strong ? SW.beta : 2.5, dt); }, read: function (s) { return s[0]; }};
        return ladderModel(m, strong, 0);
      case 'commit':
        if (n === 1) // Figure 9: the input's running total feeds the lac switch in place of lactose
          return {lo: 0, hi: 5.5, dt: 0.01, pre: 0, gain: GAIN.hy, init: function () { return [SW.beta * SW.basal, 0, 0]; },
            step: function (s, u, dt) { var I = s[2]; s[2] += dt * u; swStep(s, I, strong ? SW.beta : 2.5, dt); }, read: function (s) { return s[0]; }};
        return ladderModel(n, strong, j);
      case 'adapt': // the adapter: methylation m brings receptor activity back exactly to rR / rB; the brake's speed is its strength
        return {lo: 0, hi: 0.8, dt: 0.02, pre: 60, gain: GAIN.adapt, init: function () { return [AD.m0 + Math.log(AD.rR / (AD.rB - AD.rR)) / AD.a, 0]; },
          step: function (s, L, dt) { var A = adAct(s[0], L), f = strong ? 1 : 0.5; s[1] = L; s[0] = Math.max(0, Math.min(8, s[0] + dt * f * (AD.rR - AD.rB * A))); },
          read: function (s) { return adAct(s[0], s[1]); }};
      case 'ring':
        if (n === 1) return ckModel(strong);
        return ringModel(strong, 0);
      case 'clockMean': return ringModel(strong, 1);
      case 'relax': return relaxModel(strong, 0);
      case 'relaxAdapt': return relaxModel(strong, 1);
      case 'memory': return memoryModel(strong, 0, 0);
      case 'timer': return memoryModel(strong, 1, 0);
      case 'commitFade': return memoryModel(strong, 1, j - 1);
    }
    return null;
  }
  // a ladder: hub X and one partner per self-feeding loop, each switching on at its own height above the rung below it
  // (0.3, 0.4, 0.5) and, once on, adding a rung (1) that holds it on. So an input above a rung's height climbs it and the
  // circuit stays there after the input ends: m loops, m + 1 rungs. tot: the input reaches X through that many running
  // totals of it (filled together, read as one) and a reader that saturates (0.9 I / (I + 1.8)), so X climbs by dose,
  // one rung at a time: a dose of 0.6 stays under the first rung, 0.9 climbs one, and as in Figure 9 the same dose at
  // twice the height climbs the same (pinned in tools/check_elsims.js).
  function ladderModel(m, strong, tot) {
    var s = strong ? 1 : 0.15, K = [], p;
    for (p = 0; p < m; p++) K.push(0.1 + p + 0.3 + 0.1 * p);
    var rungs = []; for (p = 0; p <= m; p++) rungs.push(0.1 + p);
    return {lo: 0, hi: m + 1.9, dt: 0.01, pre: 10, gain: tot ? GAIN.commit : GAIN.states, guides: rungs,
      init: function () { var st = [0.1, 0]; for (p = 0; p < m; p++) st.push(0); return st; },
      step: function (st, u, dt) {
        var x = st[0], sum = 0, inn = u; for (p = 0; p < m; p++) sum += st[2 + p];
        if (tot) { inn = 0.9 * st[1] / (st[1] + 1.8); st[1] += dt * u; }   // the total, in input units
        st[0] = x + dt * (0.1 + sum + inn - x);
        for (p = 0; p < m; p++) st[2 + p] += dt * (s / (1 + Math.exp(-(x - K[p]) / 0.01)) - st[2 + p]);
      }, read: function (st) { return st[0]; }, held: function (st) { var q = 0; for (p = 0; p < m; p++) q += st[2 + p] > 0.5 ? 1 : 0; return q; }};
  }
  // the essay's clock: three steps and a delay of 9 h; the input adds to the first step's production
  function ckModel(strong) {
    var g = strong ? 1 : 0.2, dt = 0.02, nd = Math.round(CK.D / dt);
    return {lo: 0, hi: 1.1, dt: dt, pre: 96, gain: GAIN.ck, init: function () { return {m: 0.6, c: 0.2, n: 0.05, h: [], i: 0}; },
      step: function (s, u, dt) {
        s.h.push(s.n); var lag = s.i - nd >= 0 ? s.h[s.i - nd] : s.h[0]; s.i++;
        var f = g / (1 + Math.pow(lag / CK.K, CK.n));
        var m = s.m, c = s.c; s.m += dt * (f + u - m) / CK.tm; s.c += dt * (m - c) / CK.tc; s.n += dt * (c - s.n) / CK.tn;
      }, read: function (s) { return s.n; }};
  }
  // the five-step braking ring; with a total (tot), a running total of (set point - output) adds to its production
  function ringModel(strong, tot) {
    var b = strong ? 13 : 2.5, ki = 0.6, r = 0, xs = [], pre = [], i;   // ki: twice the strip's fast total, so the mean is back inside the window
    for (i = 0; i < RING; i++) xs.push(1.6);
    for (i = 0; i < 15000; i++) { xs = ringStep(xs, b, 0, 0.02); pre.push(xs[RING - 1]); }   // the free ring, on its own cycle
    if (tot) r = strong ? cycleMean(pre, 7500, 15000, 2) : pre[pre.length - 1];               // the set point is its own mean
    return {lo: 0, hi: 5, dt: 0.02, pre: 120, gain: GAIN.ring, set: tot ? r : undefined,
      init: function () { return xs.concat([0]); },
      step: function (st, u, dt) {
        var xs = ringStep(st.slice(0, RING), b, st[RING] + u, dt), q;
        for (q = 0; q < RING; q++) st[q] = xs[q];
        if (tot) st[RING] += dt * ki * (r - xs[RING - 1]);
      }, read: function (st) { return st[RING - 1]; }};
  }
  // the firing switch (Ro); with a total, a running total of (set point - x) adds to its input
  function relaxModel(strong, tot) {
    var c = strong ? 0.5 : 0.2, ki = 0.006, free = relax(c), r = 0;
    if (tot) r = free.fires ? cycleMean(free.full, Math.round(free.full.length / 2), free.full.length, 1.6) : free.level;
    return {lo: 0, hi: 3.4, dt: 0.02, speed: 3, pre: 120, gain: GAIN.relax, set: tot ? r : undefined,
      init: function () { return [0.3, 0.3, 0]; },
      step: function (st, u, dt) { var w = [st[0], st[1]]; relaxStep(w, c, u + st[2], dt); if (tot) st[2] += dt * ki * (r - w[0]); st[0] = w[0]; st[1] = w[1]; },
      read: function (st) { return st[0]; }};
  }
  // working memory: two self-feeding loops hold a state, one brake wears it away. integral: the brake keeps a running
  // total of (state - 0.5). acc: that many running totals of the input, read together, gate the input that sets it.
  function memoryModel(strong, integral, acc) {
    var c = strong ? 0.6 : 0.25, sp = 1;
    return {lo: 0, hi: 6.5, dt: 0.02, speed: sp, gain: GAIN.memory,
      init: function () { var st = [0.2, 0.2, 0]; for (var q = 0; q < acc; q++) st.push(0); return st; },
      step: function (st, u, dt) {
        var kick = u, q;
        if (acc) { kick = GAIN.memory; for (q = 0; q < acc; q++) { kick *= hk(st[3 + q], 0.8, 6); st[3 + q] += dt * u / GAIN.memory / sp; } }
        var x = st[0], p = st[1], b = st[2];
        st[0] = x + dt * ((0.2 + 3.8 * hk(p, 1.6, 4) + kick) / (1 + Math.pow(c * b, 2)) - x);
        st[1] = p + dt * (x - p);
        st[2] = Math.max(0, b + dt * 0.05 * (integral ? x - 0.5 : x - b));
      }, read: function (st) { return st[0]; }};
  }

  // what a run did, measured from its own output: the words on the tile's card and the numbers the checks pin
  function at(t) { return Math.min(NS - 1, Math.round(t / SAMP)); }
  function swingOf(a, from, to) { var lo = Infinity, hi = -Infinity, i; for (i = from; i < to; i++) { lo = Math.min(lo, a[i]); hi = Math.max(hi, a[i]); } return hi - lo; }
  function measure(kind, n, line, c, test) {
    var base = line[at(T0) - 1], end = line[NS - 1], after = line.slice(at(T0)), span = c.hi - c.lo;
    var M = {end: end, base: base, peak: Math.max.apply(null, after), trough: Math.min.apply(null, after),
      before: swingOf(line, 0, at(T0)), late: swingOf(line, at(40), NS), held: line.held};
    var ticks = M.late > 0.15 * span, ticked = M.before > 0.15 * span, say;
    M.ticks = ticks;
    if (c.set !== undefined) M.mean = cycleMean(line, at(30), NS, c.set);
    // when a held state lets go: the first time after the input that it falls back under 2 having been over it
    if (/memory|timer|commitFade/.test(kind)) {
      var up = false, i; M.letGo = null;
      for (i = at(T0); i < NS; i++) { if (line[i] > 2) up = true; else if (up && M.letGo === null) M.letGo = i * SAMP; }
      M.set = up;
    }
    switch (kind) {
      case 'count': say = end === 0 ? 'no input, so it stays at 0' : test === 'step' ? 'integrates while the input lasts' : 'integrates the whole dose, ' + fix(end, 1); break;
      case 'states':
        if (n === 1) say = end > 2.5 ? 'switches on and stays on' : M.peak > base + 0.5 ? 'transient response' : 'no response';
        else say = !M.held ? (M.peak > base + 0.5 ? 'transient response' : 'no response') : 'steps up ' + M.held + (M.held > 1 ? ' stable states' : ' stable state') + ' and stays';
        break;
      case 'commit':
        if (n === 1) say = end > 2.5 ? 'dose integration, then switching' : end > base + 0.5 ? 'graded response to its dose, no switch' : test === 'none' ? 'stays off' : 'dose under threshold, stays off';
        else say = M.held ? 'dose integration, up ' + M.held + (M.held > 1 ? ' stable states' : ' stable state') : end > base + 0.3 ? 'graded response to its dose, no switch' : test === 'none' ? 'stays off' : 'dose under threshold, stays off';
        break;
      case 'adapt':
        say = test === 'none' ? 'steady state ' + fix(end, 3) : (M.trough < base - 0.05 ? 'dips to ' + fix(M.trough) : 'rises to ' + fix(M.peak)) + ', perfect adaptation to ' + fix(end, 3); break;
      case 'ring': case 'clockMean':
        say = ticks ? (ticked ? 'sustained oscillation' : 'starts oscillating') : ticked ? 'stops oscillating' : M.peak - M.trough > 0.1 * span ? 'damped oscillation' : 'stable steady state';
        if (c.set !== undefined) say += ticks ? ', period-averaged X held at ' + fix(M.mean) : ', at its set point';
        break;
      case 'relax': case 'relaxAdapt':
        var gap = swingOf(line, at(T0 + 5), at(T0 + 20)) < 0.3 * span;   // a stretch with no spike after the input arrives
        say = ticks ? (gap && kind === 'relaxAdapt' ? 'stalls, then spikes again' : 'keeps spiking') : ticked ? 'stops spiking, high steady state' : 'high steady state'; break;
      default:
        say = !M.set ? (test === 'none' ? 'stays low' : 'no response') : M.letGo === null ? 'set: persistent memory' : 'set, released at t = ' + Math.round(M.letGo);
    }
    M.say = say;
    return M;
  }
  function respond(kind, n, k, j, test) {
    var strong = circuit(kind, n, k, j, true), lines = [onAxis(test, strong)], ms = [measure(kind, n, lines[0], strong, test)];
    if (test === 'loop' && kind !== 'count') { var weak = circuit(kind, n, k, j, false); lines.push(onAxis(test, weak)); ms.push(measure(kind, n, lines[1], weak, test)); }
    return {T: TT, t0: T0, lo: strong.lo, hi: strong.hi, lines: lines, u: inputSeries(test), set: strong.set, guides: strong.guides || [], dose: dose(test), m: ms,
      say: ms.length > 1 ? 'high gain: ' + ms[0].say + '; low gain: ' + ms[1].say : ms[0].say};
  }

  // each strip's knob: [what it sets, the setting that shows the defining behaviour (drawn first), the other setting]
  var KNOB = {
    states: ['loop gain', 'high', 'low'], commit: ['pulse', 'long', 'short'], ring: ['loop gain', 'high', 'low'],
    relax: ['negative feedback gain', 'high', 'low'], memory: ['negative feedback gain', 'high', 'low'], timer: ['negative feedback gain', 'high', 'low'],
    commitFade: ['pulse', 'long', 'short'], clockMean: ['integral gain K<sub>I</sub>', 'high', 'low'], relaxAdapt: ['integral gain K<sub>I</sub>', 'high', 'low'],
    count: ['net flux', 'in > out', 'in < out']
  };
  function run(kind, n, k, j, first) {
    switch (kind) {
      case 'states': return states(n - k, first);
      case 'commit': return commit(j, first);
      case 'ring': return ring(first);
      case 'relax': return relaxCard(first);
      case 'memory': return memory({strong: first});
      case 'timer': return memory({strong: first, integral: true});
      case 'commitFade': return memory({acc: j - 1, long: first, strong: true, integral: true});
      case 'clockMean': return clockMean(first);
      case 'relaxAdapt': return relaxAdapt(first);
      case 'count': return count(first);
    }
    return null;
  }
  var api = {respond: respond, TESTS: TESTS, PULSE: PULSE, T0: T0, TT: TT, SAMP: SAMP, models: {SW: SW, AD: AD, CK: CK, swStep: swStep, adAct: adAct, circuit: circuit, onAxis: onAxis}, set: function (o) { if (o.KI) KI = o.KI; if (o.KA) KA = o.KA; if (o.STEP) RSTEP = o.STEP; if (o.D) DSTEP = o.D; }, run: run, KNOB: KNOB, SEC: SEC, ringGain: ringGain, relax: relax};
  if (typeof module !== 'undefined') module.exports = api;
  return api;
})();
