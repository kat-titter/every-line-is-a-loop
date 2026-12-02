"""The element detail dialog, measured: its two columns end together and no empty band sits inside it.

For every element of the periodic table that opens one (27 of 30: the three walked elements lead to their walk-through), open its detail dialog at 1280 and 400 px, light and dark, and measure:
  - each column's content bottom (the lowest painted descendant, not the stretched grid box);
  - the gap between the columns' bottoms (two columns at 1280) must be under GAP px;
  - inside each column, the gap between one block and the next must be under GAP px (no empty band);
  - no sideways overflow, no text under 12 px, no console errors.
With --shots DIR NUM..., also saves a still of each named element's dialog (and its shape glyph at 4x) into DIR.

Run: python3 tools/check_detail.py [--url URL] [--shots DIR 2 8 16 24]   (exit 1 on any failure)
Uses the installed Google Chrome through Playwright (channel="chrome"); the page must be served (default :4191).
"""

from __future__ import annotations

import sys

from playwright.sync_api import sync_playwright

URL = 'http://localhost:4191/every-line-is-a-loop.html'
GAP = 40
args = sys.argv[1:]
if '--url' in args:
    i = args.index('--url')
    URL = args[i + 1]
    del args[i : i + 2]
SHOTS, NUMS = None, []
if '--shots' in args:
    i = args.index('--shots')
    SHOTS, NUMS = args[i + 1], [int(a) for a in args[i + 2 :]]

# Register every element's card (ElCard.html fills the registry openDetail reads), then measure one dialog per call.
SETUP = """() => {
  var src = [].map.call(document.scripts, function (s) { return s.textContent; }).find(function (t) { return t.indexOf("box = document.getElementById('ptable')") > 0; });
  var a = src.indexOf('var E = ') + 8, depth = 0, i = a;
  for (; i < src.length; i++) { var c = src[i]; if (c === '[') depth++; else if (c === ']') { depth--; if (!depth) break; } }
  var E = JSON.parse(src.slice(a, i + 1));
  E.forEach(function (e) { ElCard.html(e); });
  return E.filter(function (e) { return !e.walk && ElSims.KNOB[e.kind]; }).map(function (e) { return e.num; });   // the three walked elements open their walk-through instead
}"""
MEASURE = """(num) => {
  ElCard.openDetail(num);
  var d = document.querySelector('dialog.el-detail'), body = d.querySelector('.ed-body');
  function bottom(el) {   // the lowest painted descendant
    var b = -1e9, all = [el].concat([].slice.call(el.querySelectorAll('*')));
    all.forEach(function (x) { var r = x.getBoundingClientRect(); if (r.height > 0 && r.width > 0 && getComputedStyle(x).visibility !== 'hidden' && x.tagName !== 'DIV') b = Math.max(b, r.bottom); });
    return b;
  }
  function top(el) {
    var t = 1e9, all = [el].concat([].slice.call(el.querySelectorAll('*')));
    all.forEach(function (x) { var r = x.getBoundingClientRect(); if (r.height > 0 && r.width > 0 && x.tagName !== 'DIV') t = Math.min(t, r.top); });
    return t;
  }
  // the blocks: each grid item, or its children when the item is a column wrapper
  var cols = {};
  [].forEach.call(body.children, function (c) {
    var r = c.getBoundingClientRect(); if (!r.width) return;
    var key = Math.round(r.left);
    (cols[key] = cols[key] || []).push(c);
  });
  var keys = Object.keys(cols).map(Number).sort(function (a, b) { return a - b; }), out = {cols: [], bands: []};
  keys.forEach(function (k) {
    var blocks = [];
    cols[k].forEach(function (c) { var kids = c.children.length && c.classList.contains('ed-col') ? [].slice.call(c.children) : [c]; blocks = blocks.concat(kids); });
    blocks = blocks.filter(function (b) { return b.getBoundingClientRect().height > 0; }).map(function (b) { return [top(b), bottom(b), b.className]; }).sort(function (a, b) { return a[0] - b[0]; });
    out.cols.push(blocks.length ? blocks[blocks.length - 1][1] : 0);
    for (var q = 1; q < blocks.length; q++) out.bands.push([blocks[q][0] - blocks[q - 1][1], blocks[q - 1][2] + ' > ' + blocks[q][2]]);
  });
  var small = [].filter.call(d.querySelectorAll('p, span, li, b, i, a, button, text, output, td, th'), function (x) {
    if (!x.textContent.trim() || x.children.length && x.tagName !== 'P') return false;
    var fs = parseFloat(getComputedStyle(x).fontSize), svg = x.closest('svg');
    if (svg && x.tagName === 'text') { var m = x.getScreenCTM(); fs = fs * (m ? Math.hypot(m.a, m.b) : 1); }   // rotated titles scale by the matrix's length, not its a
    return fs < 11.5;
  }).map(function (x) { return x.tagName + ':' + x.textContent.slice(0, 30); });
  var res = {num: num, cols: out.cols, bands: out.bands, over: d.scrollWidth - d.clientWidth, small: small.slice(0, 3)};
  d.close();
  return res;
}"""
OPEN = """(num) => { ElCard.openDetail(num); var d = document.querySelector('dialog.el-detail'); d.scrollTop = 0; return true; }"""


def run() -> int:
    fails, errs = [], []
    with sync_playwright() as p:
        b = p.chromium.launch(channel='chrome')
        for w in (1280, 400):
            for scheme in ('light', 'dark'):
                ctx = b.new_context(viewport={'width': w, 'height': 900 if w > 500 else 860}, color_scheme=scheme, reduced_motion='reduce')
                pg = ctx.new_page()
                pg.on('console', lambda m: errs.append(f'{w} {scheme}: {m.text}') if m.type == 'error' else None)
                pg.on('pageerror', lambda e: errs.append(f'{w} {scheme}: {e}'))
                pg.goto(URL, wait_until='load')
                nums = pg.evaluate(SETUP)
                worst = (-1, -1)
                for n in nums:
                    r = pg.evaluate(MEASURE, n)
                    diff = max(r['cols']) - min(r['cols']) if len(r['cols']) > 1 else 0
                    band = max([x[0] for x in r['bands']] or [0])
                    worst = max(worst, (diff, n))
                    if diff > GAP:
                        fails.append(f'{w} {scheme} element {n}: columns end {diff:.0f} px apart')
                    for gap, where in r['bands']:
                        if gap > GAP:
                            fails.append(f'{w} {scheme} element {n}: empty band {gap:.0f} px ({where})')
                    if r['over'] > 1:
                        fails.append(f'{w} {scheme} element {n}: sideways overflow {r["over"]} px')
                    if r['small']:
                        fails.append(f'{w} {scheme} element {n}: text under 12 px {r["small"]}')
                print(f'{w} {scheme}: {len(nums)} dialogs, widest column gap {worst[0]:.0f} px (element {worst[1]})')
                if SHOTS and scheme == 'light':
                    for n in NUMS:
                        pg.evaluate(OPEN, n)
                        pg.wait_for_timeout(150)
                        d = pg.locator('dialog.el-detail')
                        d.screenshot(path=f'{SHOTS}/detail_{n}_{w}.png')
                        if w == 1280:
                            g = pg.locator('dialog.el-detail .ed-a .ec-glyph svg').first
                            g.screenshot(path=f'{SHOTS}/glyph_{n}.png', scale='device')
                        pg.evaluate("() => document.querySelector('dialog.el-detail').close()")
                ctx.close()
        b.close()
    for f in fails + errs:
        print('FAIL', f)
    print('PASS' if not (fails or errs) else f'{len(fails) + len(errs)} failures')
    return 1 if fails or errs else 0


if __name__ == '__main__':
    sys.exit(run())
