// Checks that every element-card strip shows what its card says, at both knob settings (analysis/elcard_sims.js).
// The signs permit a range; each knob must land on both ends of it, measured from the circuit's own output.
// Run: node tools/check_elsims.js   (exits 1 on the first claim the sims do not bear out)
'use strict';
var S = require('../analysis/elcard_sims.js');
var fails = 0;
function ok(cond, what, r) { console.log((cond ? 'ok   ' : 'FAIL ') + what + (r && r.say ? '  | ' + r.say : '')); if (!cond) fails++; }
function near(a, b, tol) { return Math.abs(a - b) <= tol; }

// self-feeding loops: weak, one state; strong, one state more per loop (2, 3, 4)
[1, 2, 3].forEach(function (m) {
  var A = S.run('states', m, 0, 0, true), B = S.run('states', m, 0, 0, false);
  ok(A.n === m + 1, m + ' self-feeding loop(s), strong: ' + (m + 1) + ' states', A);
  ok(B.n === 1, m + ' self-feeding loop(s), weak: 1 state', B);
});
// a running total on a self-feeding loop: same height, a short pulse is ignored, a long one commits (for j = 1, 2, 3)
[1, 2, 3].forEach(function (j) {
  var A = S.run('commit', 3, 0, j, true), B = S.run('commit', 3, 0, j, false);
  ok(A.committed && A.dose > 0.8, 'commit, j = ' + j + ', long pulse commits', A);
  ok(!B.committed && B.dose < 0.8, 'commit, j = ' + j + ', short pulse ignored', B);
});
// a braking ring: gain above Thron's sec(pi/5)^5 ticks, below it settles
var RA = S.run('ring', 2, 2, 0, true), RB = S.run('ring', 2, 2, 0, false);
ok(near(S.SEC, Math.pow(1 / Math.cos(Math.PI / 5), 5), 1e-12) && near(S.SEC, 2.885, 0.001), 'Thron threshold for 5 steps is 2.885');
ok(RA.gain > S.SEC && RA.ticks, 'ring, strong: gain over the threshold, ticks', RA);
ok(RB.gain < S.SEC && !RB.ticks, 'ring, weak: gain under the threshold, settles', RB);
// a self-feeding switch with a brake: weak holds high, strong fires, stronger still pins it low
var XA = S.run('relax', 2, 1, 0, true), XB = S.run('relax', 2, 1, 0, false), XC = S.relax(0.9);
ok(XA.fires, 'firing switch, strong brake: fires and resets', XA);
ok(!XB.fires && S.relax(0.2).level > 2, 'firing switch, weak brake: holds high', XB);
ok(!XC.fires && XC.level < 1, 'firing switch, brake 0.9: settles low (the third behaviour named on the card)');
// working memory: leaky brake, weak holds, strong lets go; brake through a running total always lets go, sooner when strong
var MA = S.run('memory', 3, 1, 0, true), MB = S.run('memory', 3, 1, 0, false);
ok(MA.set && !MA.holds, 'working memory, strong brake: lets go', MA);
ok(MB.set && MB.holds, 'working memory, weak brake: holds', MB);
var TA = S.run('timer', 3, 1, 1, true), TB = S.run('timer', 3, 1, 1, false);
ok(TA.set && !TA.holds && TB.set && !TB.holds && TA.letGo < TB.letGo, 'timer: lets go at both strengths, sooner when strong', TA);
[2, 3].forEach(function (j) {
  var A = S.run('commitFade', 3, 1, j, true), B = S.run('commitFade', 3, 1, j, false);
  ok(A.set && !A.holds, 'working memory, j = ' + j + ', long pulse: commits, then lets go', A);
  ok(!B.set, 'working memory, j = ' + j + ', short pulse: ignored', B);
});
// a clock with a running total: the mean comes back exactly at both speeds; fast keeps ticking, slow comes to rest
var CA = S.run('clockMean', 3, 3, 1, true), CB = S.run('clockMean', 3, 3, 1, false);
ok(near(CA.mean[0], CA.set, 0.005) && near(CA.mean[1], CA.set, 0.005) && CA.ticks, 'clock + total, fast: mean back to the set point, ticking', CA);
ok(near(CB.mean[1], CB.set, 0.005) && !CB.ticks, 'clock + total, slow: mean back to the set point, at rest', CB);
// the firing clock with a running total: a step speeds it, then the spike interval and the mean return
[true, false].forEach(function (f) {
  var A = S.run('relaxAdapt', 2, 1, 1, f), e = A.every;
  ok(e[1] < 0.95 * e[0] && near(e[2], e[0], 0.01 * e[0]) && near(A.mean[1], A.set, 0.005),
    'firing clock + total, ' + (f ? 'fast' : 'slow') + ': faster after the step, then the old interval and mean', A);
});
var UA = S.run('count', 0, 0, 0, true), UB = S.run('count', 0, 0, 0, false);
ok(UA.lines[0][UA.lines[0].length - 1] > UA.lines[0][0] && UB.lines[0][UB.lines[0].length - 1] < UB.lines[0][0], 'counter: up when in > out, down when in < out');

// ================================================================ the table's test mode: ElSims.respond()
// 1. The ports reproduce the essay's verified models (the numbers analysis/circuit_figures.py asserts).
var M = S.models;
function lac(sched, T, x, y) {   // circuit_figures.sw_run: the lac switch under a schedule [[t, L], ...]; returns [t, L, x] samples
  var s = [x === undefined ? M.SW.beta * M.SW.basal : x, y || 0], out = [], kk = 0, i, dt = 0.01;
  for (i = 0; i <= Math.round(T / dt); i++) { var t = i * dt; while (kk + 1 < sched.length && sched[kk + 1][0] <= t) kk++; out.push([t, sched[kk][1], s[0]]); M.swStep(s, sched[kk][1], M.SW.beta, dt); }
  return out;
}
var ramp = [[0, 0]]; for (var q = 1; q <= 400; q++) ramp.push([q, 1.5 * q / 400]);
var Lup = lac(ramp, 400).filter(function (r) { return r[2] > 2.5; })[0][1];
ok(near(Lup, 0.86, 0.01), 'lac switch port: a slow ramp flips it on at lactose ' + Lup.toFixed(3) + ' (essay: 0.86)');
function hy(T, h) {   // circuit_figures.hy_run: a pulse of height h for T from t = 1; its running total feeds the lac switch
  var s = [M.SW.beta * M.SW.basal, 0], I = 0, dt = 0.01, i;
  for (i = 0; i <= 2400; i++) { var t = i * dt, on = t >= 1 && t < 1 + T; var L = I; I += dt * (on ? h : 0); M.swStep(s, L, M.SW.beta, dt); }
  return [I, s[0]];
}
var H6 = hy(6, 0.2), H3 = hy(3, 0.2), H32 = hy(3, 0.4);
ok(H3[1] < 0.6 && H6[1] > 3 && near(H32[0], H6[0], 1e-9) && near(H32[1], H6[1], 0.05),
  'Figure 9 port: dose ' + H3[0].toFixed(1) + ' stays off, ' + H6[0].toFixed(1) + ' flips, the same dose at twice the strength flips the same');
function ad(sched, T) {   // circuit_figures.ad_run: activity under attractant steps, from the set point
  var m = M.AD.m0 + Math.log(M.AD.rR / (M.AD.rB - M.AD.rR)) / M.AD.a, out = [], kk = 0, dt = 0.02, i;
  for (i = 0; i <= Math.round(T / dt); i++) { var t = i * dt; while (kk + 1 < sched.length && sched[kk + 1][0] <= t) kk++; var A = M.adAct(m, sched[kk][1]); out.push([t, A]); m = Math.max(0, Math.min(8, m + dt * (M.AD.rR - M.AD.rB * A))); }
  return out;
}
var AR = ad([[0, 0], [30, 5]], 100), adDip = Math.min.apply(null, AR.filter(function (r) { return r[0] > 30; }).map(function (r) { return r[1]; }));
ok(near(adDip, 0.079, 0.005) && near(AR[AR.length - 1][1], 1 / 3, 0.005), 'adapter port: a step dips it to ' + adDip.toFixed(3) + ' and it returns to ' + AR[AR.length - 1][1].toFixed(3));
var ckc = M.circuit('ring', 1, 1, 0, true), ckl = M.onAxis('none', ckc), pk = [];
for (q = 1; q < ckl.length - 1; q++) if (ckl[q] > ckl[q - 1] && ckl[q] >= ckl[q + 1]) pk.push(q * S.SAMP);
var ckP = (pk[pk.length - 1] - pk[0]) / (pk.length - 1);
ok(near(ckP, 23.7, 0.5), 'clock port: ticks every ' + ckP.toFixed(1) + ' h with the 9 h delay (essay: 23.7)');

// 2. Each contrast the test mode is built to show, measured from the tiles' own runs.
function R(kind, n, k, j, t) { return S.respond(kind, n, k, j, t); }
var long_ = S.PULSE.long, short_ = S.PULSE.short;
ok(near(long_[0] * long_[1], 1.2, 1e-9) && long_[0] === 0.2, 'the long weak pulse is Figure 9’s own: height 0.2 for 6, a dose of 1.2');
var swL = R('states', 1, 0, 0, 'long'), swS = R('states', 1, 0, 0, 'short');
ok(0.5 + long_[0] < Lup && swL.m[0].end < 0.6, 'long weak pulse: the switch ignores it (lactose ' + (0.5 + long_[0]) + ' < ' + Lup.toFixed(2) + ')', swL);
ok(swS.m[0].end > 3, 'short strong pulse: the switch flips on and stays on', swS);
var hyL = R('commit', 1, 0, 1, 'long');
ok(hyL.m[0].end > 3 && near(hyL.dose, 1.2, 1e-9), 'long weak pulse: the accumulating switch commits on its dose of 1.2', hyL);
var adS = R('adapt', 1, 1, 1, 'step'), tkS = R('ring', 1, 1, 0, 'step');
ok(adS.m[0].trough < 1 / 3 - 0.1 && near(adS.m[0].end, 1 / 3, 0.005), 'step: the adapter dips and returns to 0.333', adS);
ok(tkS.m[0].ticks && tkS.m[0].late > 0.2, 'step: the clock keeps ticking', tkS);
var wmL = R('memory', 3, 1, 0, 'loop'), tmL = R('timer', 3, 1, 1, 'loop');
ok(wmL.m[1].set && wmL.m[1].letGo === null && wmL.m[0].letGo !== null, 'weak vs strong: working memory holds with a weak brake, lets go with a strong one', wmL);
ok(tmL.m[0].letGo !== null && tmL.m[1].letGo !== null && tmL.m[0].letGo < tmL.m[1].letGo, 'weak vs strong: Wm∫ lets go on a timer at both, sooner when strong', tmL);
var wmLong = R('memory', 3, 1, 0, 'long'), cfLong = R('commitFade', 3, 1, 2, 'long');
ok(!wmLong.m[0].set && cfLong.m[0].set && cfLong.m[0].letGo !== null, 'long weak pulse: working memory ignores it; Wm∫² commits on its dose, then lets go', cfLong);
var roS = R('relax', 2, 1, 0, 'step'), raS = R('relaxAdapt', 2, 1, 1, 'step'), raN = R('relaxAdapt', 2, 1, 1, 'none');
function spikes(line, from) { var u = 0, i; for (i = Math.round(from / S.SAMP) + 1; i < line.length; i++) if (line[i - 1] < 1.6 && line[i] >= 1.6) u++; return u; }
ok(spikes(roS.lines[0], 25) === 0 && spikes(raS.lines[0], 30) >= 2 && spikes(raN.lines[0], 30) >= 2,
  'step: the firing switch stops firing; with a total it stalls, then fires again (' + spikes(raS.lines[0], 30) + ' spikes after t = 30)', raS);
var cpS = R('ring', 2, 2, 0, 'step'), cmS = R('clockMean', 2, 2, 1, 'step');
ok(!cpS.m[0].ticks && cmS.m[0].ticks && near(cmS.m[0].mean, cmS.set, 0.01), 'step: two clocks stop; with a total they keep ticking, mean ' + cmS.m[0].mean.toFixed(3) + ' at its set point ' + cmS.set.toFixed(3), cmS);
[[1, 'states', 1], [2, 'states', 2], [3, 'states', 3]].forEach(function (c) {
  var st = R('states', c[0], 0, 0, 'step'), lw = R('states', c[0], 0, 0, 'long');
  var steps = c[0] === 1 ? (st.m[0].end > 3 ? 1 : 0) : st.m[0].held;
  ok(steps === c[2] && (c[0] === 1 ? lw.m[0].end < 0.6 : lw.m[0].held === 0), c[0] + ' self-feeding loop(s), step: ' + steps + ' more state(s) held; long weak pulse: none', st);
});
var meL = R('commit', 2, 0, 1, 'long');
ok(meL.m[0].held >= 1, 'long weak pulse: Me∫ commits by dose, a rung at a time', meL);
S.PULSE.dose06 = [0.2, 3]; S.PULSE.dose09 = [0.2, 4.5]; S.PULSE.twice = [0.4, 3];   // test-only inputs, removed below
[2, 3].forEach(function (n) {
  var lo = R('commit', n, 0, 1, 'dose06'), mid = R('commit', n, 0, 1, 'dose09'), tw = R('commit', n, 0, 1, 'twice'), lg = R('commit', n, 0, 1, 'long');
  ok(!lo.m[0].held && mid.m[0].held === 1 && tw.m[0].held === lg.m[0].held,
    n + ' self-feeding loops + a total: dose 0.6 stays off, 0.9 climbs one rung, 1.2 at twice the height climbs as many as at 0.2 (' + lg.m[0].held + ')', tw);
});
delete S.PULSE.dose06; delete S.PULSE.dose09; delete S.PULSE.twice;
ok(near(R('count', 0, 0, 0, 'short').m[0].end, 2, 1e-6) && near(R('count', 0, 0, 0, 'long').m[0].end, 1.2, 1e-6), 'counter: keeps the whole dose of each pulse');
// 3. Every element runs under every test, finite and on the shared axis.
var bad = 0, nEl = 0;
for (var n = 0; n <= 3; n++) for (var k = 0; k <= n; k++) for (var j = 0; j <= n; j++) {
  if (!n && (k || j)) continue; nEl++;
  var kind = !n ? 'count' : n === 1 && k === 1 && j === 1 ? 'adapt' : !j ? (!k ? 'states' : n === 2 && k === 1 ? 'relax' : n === 3 && k === 1 ? 'memory' : 'ring')
    : !k ? 'commit' : n === 2 && k === 1 ? 'relaxAdapt' : n === 3 && k === 1 ? (j === 1 ? 'timer' : 'commitFade') : 'clockMean';
  S.TESTS.forEach(function (t) { var r = R(kind, n, k, j, t[0]); r.lines.forEach(function (l) { if (l.length !== r.u.length || l.some(function (v) { return !isFinite(v); })) bad++; }); if (!r.say) bad++; });
}
ok(!bad && nEl === 30, 'all 30 elements answer all ' + S.TESTS.length + ' tests on one time axis');
console.log(fails ? fails + ' failed' : 'all strips bear out their cards');
process.exit(fails ? 1 : 0);
