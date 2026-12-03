"""The essay's glossary: one home for every hard word, its hover card and the check that keeps them in step.

A term is marked in the prose at its first use as <dfn class="gloss" data-g="KEY" tabindex="0">word</dfn>. This module
holds each KEY's term, a one-line definition and, where it helps, the picture a machine-learning or software reader
already has. It writes the gen:glossary block (a folded list before the references, its hover/tap script and CSS),
and checks that every marked term has an entry, every entry is marked, each KEY is marked once, and no unmarked use
of the term comes before the marked one in the prose.

Kat, 2026-12-02: "every hard word (biology, systems, computing, even 'linter') gets a one-line definition on hover or
tap at first use and an entry in an expandable glossary at the end". The card reads its text from the folded list, so
the words live in one place on the page too (app-design P5: short cards, tap on phones, keyboard focus).

Reads:  every-line-is-a-loop.html
Writes: every-line-is-a-loop.html, between <!-- gen:glossary --> markers (also called by fold_census.py)
Run:    python3 analysis/glossary.py            write the block, then check (exit 1 on a problem)
        python3 analysis/glossary.py --check    check only
"""

from __future__ import annotations

import html as html_lib
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ESSAY = ROOT / 'every-line-is-a-loop.html'

FIELDS = ('Chemistry and physics', 'Cell biology', 'Feedback and control', 'Computing and method')

# key: (field, term as listed, one-line definition, machine-learning picture or '', regex of the forms a reader meets)
TERMS: dict[str, tuple[str, str, str, str, str]] = {
    # chemistry and physics
    'periodic-table': (
        FIELDS[0], 'periodic table',
        'Chemistry’s chart of the elements, in order of atomic number, with elements that behave alike in one column.',
        '', r'periodic tables?'),
    'atomic-weight': (
        FIELDS[0], 'atomic weight',
        'The average mass of an element’s atoms. Mendeleev ordered his table by it.',
        '', r'atomic weights?'),
    'atomic-number': (
        FIELDS[0], 'atomic number',
        'The number of protons in an atom’s nucleus. It fixes which element the atom is, and it is always a whole number.',
        'The index that gives every row its place, where weight was only a noisy feature.', r'atomic numbers?'),
    'eka': (
        FIELDS[0], 'eka-',
        'Mendeleev’s prefix, Sanskrit for “one”, for an unknown element one place below a known one: eka-aluminium became gallium.',
        '', r'eka-\w+'),
    'x-ray-spectrum': (
        FIELDS[0], 'X-ray spectrum',
        'The X-ray frequencies an element gives off when struck. Moseley found they step up by one unit per element.',
        '', r'X-ray spectr(?:um|a)'),
    'electron-shell': (
        FIELDS[0], 'electron shell',
        'A set of electron states of about the same energy. An atom’s outermost shell sets how it reacts.',
        '', r'(?:electron |outer )?shells?'),
    'orbital': (
        FIELDS[0], 'orbital',
        'One state an electron can occupy around a nucleus; each holds two electrons. Shells two to four hold 4, 9 and 16.',
        '', r'orbitals?'),
    'exclusion-principle': (
        FIELDS[0], 'exclusion principle',
        'Pauli’s rule of 1925: no two electrons in an atom share all four quantum numbers. It explains why rows hold 2, 8, 18 and 32.',
        '', r'exclusion principle'),
    'eightfold-way': (
        FIELDS[0], 'Eightfold Way',
        'Murray Gell-Mann’s scheme for sorting particles into families by their symmetries. One family had a gap, and the particle that filled it was found.',
        '', r'Eightfold Way'),
    'brown-dwarf': (
        FIELDS[0], 'brown dwarf',
        'An object too heavy to be a planet and too light to burn hydrogen as a star does: a failed star.',
        '', r'brown dwarfs?'),
    # cell biology
    'pathway': (
        FIELDS[1], 'pathway',
        'A chain of molecules in a cell, each passing a signal on to the next.',
        'A feed-forward network: input layer at the cell’s edge, output at the genes.', r'pathways?'),
    'gene': (
        FIELDS[1], 'gene',
        'A stretch of DNA that a cell reads to make a molecule, usually a protein.',
        '', r'genes?'),
    'dna': (
        FIELDS[1], 'DNA',
        'Deoxyribonucleic acid (DNA): the double-stranded molecule that stores a cell’s genes.',
        '', r'DNA'),
    'retinoic-acid': (
        FIELDS[1], 'retinoic acid',
        'A form of vitamin A, used as a drug in one kind of leukaemia.',
        '', r'retinoic acid'),
    'protein': (
        FIELDS[1], 'protein',
        'A chain of amino acids folded into a working shape. Proteins do most of a cell’s work.',
        '', r'proteins?'),
    'nucleus': (
        FIELDS[1], 'nucleus',
        'The compartment of an animal, plant or yeast cell that holds its DNA. Bacteria have none.',
        '', r'nucle(?:us|i)'),
    'e-coli': (
        FIELDS[1], 'E. coli',
        'Escherichia coli, a gut bacterium and the most studied cell in biology.',
        '', r'E\. coli'),
    'lactose': (
        FIELDS[1], 'lactose',
        'Milk sugar. E. coli eats it only after building a pump to bring it in.',
        '', r'lactose'),
    'repressor': (
        FIELDS[1], 'repressor',
        'A protein that switches a gene off by sitting on its DNA.',
        'A gate whose output is NOT its input.', r'repressors?'),
    'receptor': (
        FIELDS[1], 'receptor',
        'A protein that detects a molecule and passes the news into the cell.',
        '', r'receptors?'),
    'methyl-group': (
        FIELDS[1], 'methyl group',
        'A small chemical tag, one carbon and three hydrogens, that enzymes add to proteins and DNA and strip off again.',
        '', r'methyl (?:groups?|tags?)'),
    'cyanobacteria': (
        FIELDS[1], 'cyanobacteria',
        'Bacteria that live by photosynthesis, once called blue-green algae.',
        '', r'cyanobacteri(?:a|al|um)'),
    'atp': (
        FIELDS[1], 'ATP',
        'Adenosine triphosphate (ATP), the cell’s energy currency, spent and rebuilt all day.',
        '', r'ATP'),
    'yeast': (
        FIELDS[1], 'yeast',
        'Baker’s yeast, Saccharomyces cerevisiae: a single-celled fungus and a workhorse of cell biology.',
        '', r'yeasts?'),
    'osmotic-shock': (
        FIELDS[1], 'osmotic shock',
        'A sudden change in the salt or sugar outside a cell, which pulls water out of it or pushes water in.',
        '', r'osmotic shock|osmo-stress'),
    'hog1': (
        FIELDS[1], 'Hog1',
        'The yeast protein that moves into the nucleus after osmotic shock and helps restore the cell’s water balance.',
        '', r'Hog1'),
    'p53': (
        FIELDS[1], 'p53',
        'A protein that pauses cell division or triggers cell death after DNA damage; a tumour suppressor.',
        '', r'p53'),
    'tumour-suppressor': (
        FIELDS[1], 'tumour suppressor',
        'A gene whose protein holds cell division in check. Losing it lets damaged cells keep dividing.',
        '', r'tumour suppressors?'),
    'epigenetic-age': (
        FIELDS[1], 'epigenetic age',
        'Age estimated from methyl marks on DNA, which shift steadily over a lifetime.',
        '', r'epigenetic (?:age|clocks?)'),
    'germline': (
        FIELDS[1], 'germline',
        'The cells that become eggs and sperm, and so carry a family line forward.',
        '', r'germ ?line|egg and sperm cells'),
    'microfluidic': (
        FIELDS[1], 'microfluidic chamber',
        'A chip with channels finer than a hair, where the liquid around cells can be changed on a schedule under a microscope.',
        '', r'microfluidic (?:chambers?|devices?)'),
    'capsid': (
        FIELDS[1], 'virus shell (capsid)',
        'The protein shell that packs a virus’s genes, built from repeated copies of a few proteins.',
        '', r'capsids?|virus shells?'),
    'remission': (
        FIELDS[1], 'remission',
        'A period in which the signs of a disease have gone or shrunk.',
        '', r'remission'),
    # feedback and control
    'feedback-loop': (
        FIELDS[2], 'feedback loop',
        'A chain of effects that comes back to where it started.',
        'A recurrent connection: a unit’s output fed back, directly or through others, into its own input.',
        r'feedback loops?'),
    'positive-feedback': (
        FIELDS[2], 'self-feeding loop (positive feedback)',
        'A loop whose effects add to the push that started them. It can hold a circuit in one of two states.',
        'A recurrent weight product above zero: activity reinforces itself.', r'self-feeding loops?|positive feedback'),
    'negative-feedback': (
        FIELDS[2], 'brake (negative feedback)',
        'A loop whose effects oppose the push that started them. A prompt brake steadies; a late one overshoots and oscillates.',
        'A recurrent weight product below zero: activity damps itself.', r'brakes?|negative feedback'),
    'loop-gain': (
        FIELDS[2], 'loop gain',
        'How much a small nudge has grown by the time it has gone once round a loop.',
        'The product of the weights once round a recurrent loop: above 1 a nudge explodes, below 1 it vanishes.',
        r'loop[’\']s gain|loop gain|gain'),
    'tipping-point': (
        FIELDS[2], 'tipping point',
        'The level at which a small push sends a system into another state.',
        '', r'tipping points?'),
    'hysteresis': (
        FIELDS[2], 'hysteresis',
        'A system whose way down differs from its way up, so where it is depends on where it has been.',
        'A latch’s memory: the threshold to set is not the threshold to reset.', r'hysteresis'),
    'latch': (
        FIELDS[2], 'latch',
        'Two logic gates that each switch the other off, so the pair holds one bit until something flips it.',
        '', r'latch(?:es)?'),
    'ring-oscillator': (
        FIELDS[2], 'ring oscillator',
        'An odd number of inverters wired in a ring. No setting satisfies them all, so the ring flips forever.',
        '', r'ring oscillators?|ring of an odd number of inverters'),
    'running-total': (
        FIELDS[2], 'running total (integral feedback)',
        'A quantity that adds up how far a level sits from its target, so it stops changing only when the gap is zero.',
        'The integral term of a PID controller, total += error.', r'running totals?'),
    'perfect-adaptation': (
        FIELDS[2], 'exact adaptation',
        'A return to exactly the starting level after a lasting change in input. Biologists also call it perfect adaptation.',
        '', r'(?:exact|perfect) adaptation|adapt exactly|adapts? exactly'),
    'relaxation-oscillator': (
        FIELDS[2], 'relaxation oscillator',
        'A rhythm that builds slowly, fires and resets, like a dripping tap.',
        '', r'relaxation oscillators?'),
    'internal-model': (
        FIELDS[2], 'internal model principle',
        'Francis and Wonham, 1976: a controller that cancels a recurring disturbance exactly, whatever its rates, must contain a copy of it.',
        'A world model, required rather than chosen.', r'internal model(?: principle)?'),
    'good-regulator': (
        FIELDS[2], 'good regulator theorem',
        'Conant and Ashby, 1970: every good regulator of a system must be a model of that system. How much its proof covers is debated.',
        '', r'good regulator(?: theorem)?'),
    'cybernetics': (
        FIELDS[2], 'cybernetics',
        'Norbert Wiener’s 1948 science of control and communication in animals and machines.',
        '', r'cybernetics'),
    'thomas-rules': (
        FIELDS[2], 'Thomas’s sign rules',
        'René Thomas, 1981, since proved: holding several resting states needs a self-feeding loop, and a lasting rhythm needs a brake.',
        '', r'sign rules?|Thomas[’\']s (?:sign )?rules'),
    'gain-floor': (
        FIELDS[2], 'gain floor (secant condition)',
        'The least loop gain a braking ring of n steps needs before it can oscillate: sec(π/n)ⁿ, 8 for three steps, falling toward 1.',
        '', r'gain floors?|secant condition|floor'),
    'critical-slowing': (
        FIELDS[2], 'critical slowing down',
        'Near a tipping point, a system takes longer and longer to recover from small knocks.',
        '', r'critical slowing(?: down)?'),
    'resonance': (
        FIELDS[2], 'ringing (resonance)',
        'Answering one rhythm of pushes more strongly than slower or faster ones.',
        'A band-pass filter.', r'resonan\w+|ringing'),
    'catch-all': (
        FIELDS[2], 'graded response (the catch-all row)',
        'The atlas row for circuits that move when pushed and stay moved: whatever fits no sharper row lands here.',
        'An “other” class. When it grows, the classifier is saying less.', r'catch-all'),
    # computing and method
    'model': (
        FIELDS[3], 'mathematical model (rate equations)',
        'Equations that say how fast each molecule’s amount changes, given the amounts of the others.',
        'The forward function; a simulation is its rollout.', r'rate equations?|mathematical models?'),
    'biomodels': (
        FIELDS[3], 'BioModels',
        'A public library of published mathematical models of biological processes, run by EMBL-EBI.',
        '', r'BioModels'),
    'curated': (
        FIELDS[3], 'curated model',
        'A published model that a curator has re-run until it reproduces its paper’s results.',
        '', r'curated|curators?|curation'),
    'census': (
        FIELDS[3], 'census',
        'Here, reading every model in one library the same way and counting what turns up.',
        '', r'census'),
    'linter': (
        FIELDS[3], 'linter (static analysis)',
        'A program that reads code without running it and flags patterns that are errors or risks.',
        '', r'linter|static analysis'),
    'runtime-test': (
        FIELDS[3], 'runtime test',
        'A check made by running the code and watching what it does.',
        '', r'runtime tests?'),
    'held-out': (
        FIELDS[3], 'held-out set',
        'Data kept sealed until a method is final, then used once to test it.',
        '', r'held[- ]out(?: set| test set| models| batch)?|sealed batch'),
    'fail-line': (
        FIELDS[3], 'fail line (pre-registration)',
        'The result that would count against a claim, written down before the test runs.',
        '', r'fail lines?|pre-registration'),
    'group': (
        FIELDS[3], 'group of models',
        'Models from one paper, one set of equations or one named family, counted once so near-copies do not vote twice.',
        'Deduplicating near-identical rows before you count, so one source cannot dominate.', r'groups? of (?:related |published )?(?:cell )?models'),
    'baseline': (
        FIELDS[3], 'baseline',
        'The simplest rule a new method must beat before it counts as an improvement.',
        '', r'baselines?'),
    'language-model': (
        FIELDS[3], 'language model',
        'A neural network trained to predict the next word of text, such as the model behind a chatbot.',
        '', r'language models?'),
    'cap-set': (
        FIELDS[3], 'cap set',
        'A set of points on a grid with no three in a line. How large one can be is an open problem in mathematics.',
        '', r'cap sets?'),
}

MARK = re.compile(r'<dfn class="gloss" data-g="([\w-]+)"[^>]*>(.*?)</dfn>', re.S)


def _esc(s: str) -> str:
    return html_lib.escape(s, quote=False)


def block() -> str:
    """The gen:glossary block: its section with the folded list, then the card's CSS and script."""
    groups = []
    for field in FIELDS:
        rows = []
        for k, (f, term, defn, ml, _) in sorted(TERMS.items(), key=lambda kv: kv[1][1].lower()):
            if f != field:
                continue
            extra = f'<span class="gloss-ml"><span class="gloss-k">machine learning</span>{_esc(ml)}</span>' if ml else ''
            rows.append(f'<dt id="gloss-{k}">{_esc(term)}</dt><dd><span class="gloss-d">{_esc(defn)}</span>{extra}</dd>')
        groups.append(f'<h3>{field}</h3>\n<dl class="gloss-list">\n' + '\n'.join(rows) + '\n</dl>')
    n = len(TERMS)
    return (
        '<section id="glossary">\n<div class="text">\n<p class="kicker"><span class="n">12</span>glossary</p>\n'
        '<h2>Every hard word, in one line</h2>\n</div>\n'
        f'<details class="fold" id="gloss-fold">\n<summary><span>the glossary: {n} words from four fields, '
        'each also a hover or tap card where it first appears</span></summary>\n<div class="text">\n'
        + '\n'.join(groups)
        + '\n</div>\n</details>\n</section>\n'
        + CSS
        + SCRIPT
    )


CSS = """<style>
  /* a glossed word: a dotted underline (the field's convention for "hover me"), solid on hover or focus */
  dfn.gloss { font-style: normal; text-decoration: underline dotted var(--muted); text-decoration-thickness: 1.5px; text-underline-offset: 0.22em; cursor: help; border-radius: 2px; }
  dfn.gloss:hover, dfn.gloss:focus-visible, dfn.gloss[aria-expanded="true"] { text-decoration-color: var(--ink); text-decoration-style: solid; }
  dfn.gloss:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }
  .gloss-card { position: absolute; z-index: 60; max-width: min(340px, calc(100vw - 26px)); padding: var(--s4) var(--s4) var(--s3); background: var(--paper); color: var(--ink); border: 1px solid var(--muted); border-radius: var(--s4); font: 400 var(--t2)/1.45 var(--sans); }  /* as the page's other cards (#ff-card, #q-card): a muted border, no shadow */
  .gloss-card[hidden] { display: none; }
  .gloss-card b { display: block; font: 600 var(--t2)/1.35 var(--sans); margin: 0 0 var(--s1); }
  .gloss-card .gloss-ml, .gloss-list .gloss-ml { display: block; margin-top: var(--s2); color: var(--muted); }
  .gloss-k { font: 500 var(--t1)/1.4 var(--code); letter-spacing: 0.06em; color: var(--muted); margin-right: var(--s3); }
  .gloss-card a { display: inline-flex; align-items: center; min-height: 32px; font: 500 var(--t1)/1.4 var(--code); color: var(--muted); }
  .gloss-list { margin: 0 0 var(--s5); display: grid; grid-template-columns: minmax(0, 13em) minmax(0, 1fr); column-gap: var(--s5); }
  .gloss-list dt { font: 600 var(--t3)/1.45 var(--sans); padding: var(--s3) 0; border-top: 1px solid var(--rule); }
  .gloss-list dd { margin: 0; font: 400 var(--t3)/1.45 var(--sans); padding: var(--s3) 0; border-top: 1px solid var(--rule); }
  .gloss-list dt:target, .gloss-list dt:target + dd { background: var(--accent-tint); }
  #gloss-fold h3 { font: 500 var(--t1)/1.4 var(--code); letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); margin: var(--s5) 0 var(--s3); }
  @media (max-width: 560px) { .gloss-list { grid-template-columns: 1fr; } .gloss-list dd { border-top: 0; padding-top: 0; } }
  @media print { .gloss-card { display: none !important; } dfn.gloss { text-decoration: none; } }
</style>
"""

SCRIPT = """<script>
(function () { /* glossary cards: hover with a mouse, focus with the keyboard, tap on a phone; Esc or a tap elsewhere closes */
  var card = document.createElement('div'), cur = null, pinned = false, tShow = 0, tHide = 0;
  card.className = 'gloss-card'; card.id = 'gloss-card'; card.setAttribute('role', 'tooltip'); card.hidden = true;
  document.body.appendChild(card);
  function entry(k) { return document.getElementById('gloss-' + k); }
  function place(el) {
    var r = el.getBoundingClientRect(), w = card.offsetWidth, h = card.offsetHeight, vw = document.documentElement.clientWidth;
    var x = Math.max(13, Math.min(r.left, vw - w - 13)), below = window.innerHeight - r.bottom > h + 13;
    card.style.left = (x + window.scrollX) + 'px';
    card.style.top = ((below ? r.bottom + 8 : r.top - h - 8) + window.scrollY) + 'px';
  }
  function show(el) {
    var dt = entry(el.dataset.g); if (!dt) return;
    clearTimeout(tHide);
    if (cur && cur !== el) cur.removeAttribute('aria-expanded');
    cur = el;
    var dd = dt.nextElementSibling;
    card.innerHTML = '<b>' + dt.innerHTML + '</b>' + dd.innerHTML + '<a href="#gloss-' + el.dataset.g + '">in the glossary</a>';
    card.hidden = false; place(el);
    el.setAttribute('aria-describedby', 'gloss-card'); el.setAttribute('aria-expanded', 'true');
  }
  function hide() {
    card.hidden = true; pinned = false;
    if (cur) { cur.removeAttribute('aria-describedby'); cur.removeAttribute('aria-expanded'); cur = null; }
  }
  function later() { clearTimeout(tShow); clearTimeout(tHide); tHide = setTimeout(function () { if (!pinned) hide(); }, 220); }
  document.addEventListener('pointerover', function (e) {
    if (e.pointerType !== 'mouse') return;
    var el = e.target.closest && e.target.closest('dfn.gloss');
    if (el) { clearTimeout(tHide); clearTimeout(tShow); tShow = setTimeout(function () { show(el); }, 120); }
    else if (e.target.closest && e.target.closest('#gloss-card')) clearTimeout(tHide);
  });
  document.addEventListener('pointerout', function (e) {
    if (e.pointerType !== 'mouse') return;
    if (e.target.closest && (e.target.closest('dfn.gloss') || e.target.closest('#gloss-card'))) later();
  });
  document.addEventListener('click', function (e) {
    var el = e.target.closest && e.target.closest('dfn.gloss');
    if (el) { if (cur === el && pinned) hide(); else { show(el); pinned = true; } return; }
    var a = e.target.closest && e.target.closest('#gloss-card a');
    if (a) { var f = document.getElementById('gloss-fold'); if (f) f.open = true; hide(); return; }
    if (!(e.target.closest && e.target.closest('#gloss-card'))) hide();
  });
  document.addEventListener('focusin', function (e) { var el = e.target.closest && e.target.closest('dfn.gloss'); if (el) show(el); });
  document.addEventListener('focusout', function (e) { if (e.target.closest && e.target.closest('dfn.gloss') && !pinned) later(); });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && cur) { var el = cur; hide(); el.focus(); }
    if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('dfn.gloss')) { e.preventDefault(); show(e.target); pinned = true; }
  });
  window.addEventListener('resize', function () { if (cur) place(cur); });
  if (location.hash.indexOf('#gloss-') === 0) { var f = document.getElementById('gloss-fold'); if (f) f.open = true; }
})();
</script>
"""


def _prose(essay: str) -> str:
    """The essay's prose from the epigraph to the supplement, gen blocks and headings out, tags stripped; each marked
    term left as \\x00KEY\\x00 so its place can be compared with the first unmarked use."""
    start = essay.index('class="epigraph"') if 'class="epigraph"' in essay else 0
    end = essay.index('<section id="supplement">')
    s = essay[start:end]
    s = re.sub(r'<!-- gen:([\w-]+) -->.*?<!-- /gen:\1 -->', ' ', s, flags=re.S)
    s = re.sub(r'<(script|style|svg|h[1-4]|summary|figure|table|nav)\b.*?</\1>', ' ', s, flags=re.S)  # tables are reference
    s = MARK.sub(lambda m: f' \x00{m.group(1)}\x00 ', s)
    s = re.sub(r'<[^>]+>', ' ', s)
    return re.sub(r'\s+', ' ', html_lib.unescape(s))


def check(essay: str) -> list[str]:
    """Every problem with the glossary on this page, as lines; empty when the glossary and the prose agree."""
    problems = []
    marks = MARK.findall(essay)
    used = [k for k, _ in marks]
    for k in sorted(set(used) - set(TERMS)):
        problems.append(f'marked but no entry: {k}')
    for k in sorted(set(TERMS) - set(used)):
        problems.append(f'entry never marked in the prose: {k} ({TERMS[k][1]})')
    for k in sorted({k for k in used if used.count(k) > 1}):
        problems.append(f'marked {used.count(k)} times (once, at first use): {k}')
    text = _prose(essay)
    for k in set(used) & set(TERMS):
        at = text.find(f'\x00{k}\x00')
        if at < 0:
            continue  # marked only outside the checked prose (a fold title or figure); the entry still counts
        m = re.search(r'(?<![\w-])(?:' + TERMS[k][4] + r')(?![\w-])', text[:at], flags=re.I if k not in ('atp', 'hog1', 'dna') else 0)
        if m:
            problems.append(f'used before its mark: {k}: “…{text[max(0, m.start() - 50): m.end() + 30].strip()}…”')
    if '<!-- gen:glossary -->' not in essay:
        problems.append('no gen:glossary block')
    return problems


def inject(essay: str) -> str:
    """The essay with its gen:glossary block rewritten."""
    pat = re.compile(r'(<!-- gen:glossary -->).*?(<!-- /gen:glossary -->)', re.S)
    assert pat.search(essay), 'no gen:glossary markers'
    return pat.sub(lambda m: m.group(1) + '\n' + block() + '\n' + m.group(2), essay, count=1)  # as fold_census writes it


def main() -> int:
    essay = ESSAY.read_text(encoding='utf-8')
    if '--check' not in sys.argv:
        essay = inject(essay)
        ESSAY.write_text(essay, encoding='utf-8')
    problems = check(essay)
    marked = len(set(k for k, _ in MARK.findall(essay)) & set(TERMS))
    print(f'glossary: {len(TERMS)} entries, {marked} marked in the prose, {len(problems)} problems')
    for p in problems:
        print('  ' + p)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
