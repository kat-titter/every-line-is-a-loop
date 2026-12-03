"""What each element of the loop table does: names, behaviour, examples and, for blanks, predictions.

An element is (n, k, j): n feedback loops, k of them braking, j of them through a running total.
Discovered elements take their name and examples from the essay's example key (every-line-is-a-loop.html).
Blanks are predicted the way Mendeleev predicted gallium, from their neighbours: an element behaves like its
parent without running totals, (n, k, 0), changed by what a running total does on the kind of loop it sits on.

  On a braking loop, a running total makes the loop return exactly to its set point after a change
  (integral feedback; Yi et al. 2000, Briat et al. 2016). This is established.
  On an amplifying loop, a running total adds up the input until the loop commits. This is a hypothesis.

The table does not say which loops carry the running totals. At least j - (n - k) of them must sit on braking
loops and at least j - k on amplifying loops; when neither bound bites, the element could do either.

Each card also reads behaviour as a range: what the signs permit, what decides which shows, the live strip that plays
it with one knob (headline(); the sims are analysis/elcard_sims.js), and for blanks what they could explain.

Provides: symbol(), describe(), card_blank() and check_unique() for the 30 elements, imported by build_post.py.
Run: imported, not run.
"""

from __future__ import annotations

# parent elements (no running total): name, short tile label, what it does, behaviour trace (its label, in the field's
# terms: Kat, 2026-12-02, "every label"; the sentence of what it does keeps the plain picture)
PARENT = {
    (0, 0): ('counter', 'counter', 'No feedback: a line that adds up or runs down, with nothing to stop it.', 'integrates'),
    (1, 0): ('switch', 'switch', 'Holds one of two states; a strong enough pulse flips it.', 'bistable'),
    (1, 1): ('clock', 'clock', 'Ticks, or holds a level steady.', 'sustained oscillation'),
    (2, 0): ('memory', 'memory', 'Holds one of several states and keeps it.', 'multistable'),
    (2, 1): (
        'relaxation oscillator',
        'oscillator',
        'Builds up, fires and resets: a spike or a tick.',
        'relaxation oscillation',
    ),
    (2, 2): ('coupled clocks', 'two clocks', 'Two rhythms that pull on each other.', 'sustained oscillation'),
    (3, 0): ('multistate memory', 'fates', 'Holds one of many stable states, like a cell fate.', 'multistable'),
    (3, 1): ('working memory', 'working', 'Holds a state for a while, then lets it go.', 'transient memory'),
    (3, 2): ('mixed clock', 'mixed', 'Ticks at any speed, with a self-feeding loop among its brakes.', 'sustained oscillation'),
    (3, 3): ('clock, no memory', 'pulses', 'Rhythm with nothing to hold a state: pulses that reset.', 'sustained oscillation'),
}
ADAPTER = ('adapter', 'adapter', 'Responds to a change, then returns exactly to where it was.', 'perfect adaptation')

# A shorthand, as chemistry has Na and Fe: two letters for each named element. Elements not yet named take their
# parent's symbol plus an integral sign per running total (Sw∫, Ro∫²), the way chemistry gives undiscovered elements
# systematic names until they are confirmed.
# Each symbol is unique, and none reuses a chemical element's symbol or a code from the essay's example key.
SYMBOL = {
    (0, 0): 'Ct',
    (1, 0): 'Sw',
    (1, 1): 'Tk',
    (2, 0): 'Me',
    (2, 1): 'Ro',
    (2, 2): 'Cp',
    (3, 0): 'Mm',
    (3, 1): 'Wm',
    (3, 2): 'Mx',
    (3, 3): 'Ps',
}
CHEMICAL = set(
    '''H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr
Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb
Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og'''.split()  # noqa: SIM905 - a list this long is easier to read as words
)
ESSAY_CODES = set('Am Df Dv Ag Ev Al Rs Ck Lc Lh Ch Hg Gl Hs Kc Pc Ap Cc Sg Pl Eg Cr Nf'.split())  # noqa: SIM905 - same


def symbol(n: int, k: int, j: int) -> tuple[str, str]:
    """(plain text, html) of the element's symbol."""
    if (n, k, j) == (1, 1, 1):
        return 'Ad', 'Ad'
    base = SYMBOL[(n, k)]
    if j == 0:
        return base, base
    sup = {2: '\u00b2', 3: '\u00b3'}.get(j, '')
    sup_html = f'<sup>{j}</sup>' if j > 1 else ''
    return base + '\u222b' + sup, f'{base}<span class="sy-i">\u222b{sup_html}</span>'


# the essay's example key, by element (n, k, j); names as the essay gives them
ESSAY_EXAMPLES = {
    (0, 0, 0): ['amyloid growth', 'differentiation', 'development', 'aging', 'evolution'],
    (1, 0, 0): ['allosteric flip', 'riboswitch', 'CaMKII autophosphorylation', 'lac operon bistability', 'LH surge'],
    (1, 1, 1): ['chemotaxis adaptation', 'Hog1 osmoadaptation'],
    (1, 1, 0): ['glucose homeostasis', 'Hes1 and p53–Mdm2 oscillations', 'KaiABC'],
    (2, 0, 0): ['Polycomb read–write memory'],
    (2, 1, 0): ['action potential, pacemaker', 'cell cycle'],
    (2, 2, 0): ['segmentation clock'],
    (3, 0, 0): ['pluripotency core (OCT4, SOX2, NANOG)'],
    (3, 1, 0): ['EGFR and its phosphatases'],
    (3, 2, 0): ['circadian clock'],
    (3, 3, 0): ['NF-κB with IκBα, IκBε and A20'],
}

ADAPT = 'brings it back exactly after a change'
ACCUM = 'adds up its input and commits once the total is high enough'
NUMWORD = {1: 'one', 2: 'two', 3: 'three'}
LOOK_ADAPT = 'sensing, and holding a level steady, where cells return exactly to a set point: chemotaxis, osmotic stress, synthetic running totals'
LOOK_ACCUM = 'decisions that depend on how long or how strongly a signal lasts, such as commitment points in the cell cycle and in cell fate'


def _totals_clause(kind: str, j: int) -> str:
    """What j running totals of one kind do, spelled so one, two and three read differently down a column
    (Kat, 2026-12-01: the practical difference between a column's squares was unclear)."""
    if kind == 'adapt':
        return f'Its running total {ADAPT}.' if j == 1 else f'Its {NUMWORD[j]} running totals {ADAPT}.'
    if kind == 'accum':
        if j == 1:
            return f'Its running total {ACCUM}.'
        return f'Each of its {NUMWORD[j]} running totals adds up one input, and it commits once {"both" if j == 2 else "all three"} are full.'
    # both kinds present at once (j >= 2)
    if j == 2:
        return f'One running total {ADAPT}; the other {ACCUM}.'
    return f'Of its {NUMWORD[j]} running totals, some bring it back exactly after a change, and the rest add up their input and commit once full.'


# ---- behaviour as a range: the signs permit, the strength decides (Kat, 2026-12-01: "how does shape lead to function?")
# Each element's headline behaviour is its parent's defining behaviour plus what a running total changes, and each
# names the live-strip circuit (analysis/elcard_sims.js) that plays it, with one knob. Where the table leaves a total's
# loop open, the headline takes the brake reading, the established one, and the card says what the other would do.


def headline(n: int, k: int, j: int) -> tuple[str, str]:
    """(strip kind, headline behaviour word) for the tile glyph and the live strip."""
    if n == 0:
        return 'count', 'integrates'
    if (n, k, j) == (1, 1, 1):
        return 'adapt', 'perfect adaptation'
    parent = PARENT[(n, k)][3]
    if j == 0:
        if k == 0:
            return 'states', parent
        if (n, k) == (2, 1):
            return 'relax', parent
        if (n, k) == (3, 1):
            return 'memory', parent
        return 'ring', parent
    if k == 0:
        return 'commit', 'dose integration, then switching'
    if (n, k) == (2, 1):
        return 'relaxAdapt', 'spikes, period adapts perfectly'
    if (n, k) == (3, 1):
        return ('timer', 'timer') if j == 1 else ('commitFade', 'dose integration, then timer')
    return 'clockMean', 'oscillates, mean adapts perfectly'


THRON = "loop gain against Thron's threshold, sec(π/n)ⁿ for n steps: below it, a stable steady state; above, it can oscillate"
STATES_UP_TO = {1: 'two', 2: 'three', 3: 'four'}
RANGE = {
    'count': ('integrating up, or depleting to empty', 'net flux, in against out; no feedback opposes it'),
    'ring': ('a stable steady state, or sustained oscillation', THRON),
    'relax': (
        'a high steady state, relaxation oscillation, or a low steady state',
        'negative feedback gain against the positive loop: low, a high steady state; middling, spikes; high, pinned low',
    ),
    'memory': (
        'persistent memory, or transient memory',
        'negative feedback gain against the two positive loops: low, persistent memory; high, transient memory',
    ),
    'commit': (
        'no response, or dose integration, then switching for good',
        "the input's dose, height times time, against a threshold, not its height alone",
    ),
    'timer': (
        'a timer, late or early, but never persistent memory',
        'negative feedback gain sets when: the integrator fills while the state holds, and the hold ends once it is full',
    ),
    'commitFade': (
        'no response, or dose integration, then a timer',
        "the input's dose decides whether it switches; the negative feedback decides how long it holds",
    ),
    'relaxAdapt': (
        'faster spikes for a while, then perfect adaptation of the period',
        'integral gain sets how soon the period comes back; where it comes back to is set by the integrator, at any gain',
    ),
    'clockMean': (
        'sustained oscillation around a held mean, or a stable steady state at it',
        'integral gain: high keeps it oscillating through a step disturbance, low lets the step stop it; the mean adapts perfectly either way',
    ),
}
RAMP = {2: 'a push that rises steadily', 3: 'a push that rises ever faster'}


def card_range(n: int, k: int, j: int) -> tuple[str, str]:
    """(what its signs permit, what decides which behaviour shows): one line each on the pinned card."""
    kind, _ = headline(n, k, j)
    if kind == 'adapt':
        return 'a dip and perfect adaptation, fast or slow', 'negative feedback gain sets the dip and the speed; the integrator fixes where it returns, at any gain'
    if kind == 'states':
        return (
            'monostable or bistable' if n == 1 else f'monostable, or up to {STATES_UP_TO[n]} stable states',
            'loop gain: low, monostable; high, bistable'
            if n == 1
            else 'loop gain: low, monostable; high, one more stable state for each loop that switches at its own level',
        )
    permits, decided = RANGE[kind]
    if kind == 'ring' and (n, k) == (2, 2):
        permits = 'a stable steady state, or coupled oscillation'
    return permits, decided


def card_totals(n: int, k: int, j: int) -> str:
    """What the j running totals mean on this element (Francis-Wonham internal model on a brake; commit on a
    self-feeding loop). Empty for j = 0."""
    if j == 0 or (n, k, j) == (1, 1, 1):
        return '' if j == 0 else 'Its running total sits on the brake, so it returns exactly after a step.'
    kind, _ = headline(n, k, j)
    if kind == 'commit':
        if j == 1:
            return 'Its running total adds up the input; it commits once the total passes a threshold.'
        return f'It commits only once {"both" if j == 2 else "all three"} of its inputs have built up, each in its own running total.'
    if kind == 'timer':
        return (
            'Read on its brake, the total fills while the state holds, so the hold always ends. Read on a self-feeding '
            'loop instead, it would commit the state once its input had built up.'
        )
    if kind == 'commitFade':
        lead = 'One running total adds up the input and commits it' if j == 2 else 'Two running totals add up their inputs, and it commits once both are full'
        return lead + '; read on the brake, the ' + ('other' if j == 2 else 'third') + ' makes the hold end on time.'
    # the brake reading: as many totals on brakes as there are brakes, the rest forced onto self-feeding loops
    B = min(j, k)
    A, forced = j - B, max(0, j - (n - k))
    lead = 'Its' if forced >= B else ('Read on a brake, its' if B == 1 else 'Read on brakes, its')
    if A:
        lead = 'One' if B == 1 else 'Two of its'
    if B == 1:
        line = f'{lead} running total returns its mean exactly after a step.'
    else:
        line = (
            f'{lead} {"" if A else NUMWORD[B] + " "}running totals return its mean exactly after a step; in series, they would '
            f'hold it even against {RAMP[B]}, as control\u2019s internal model principle says.'
        )
    if A:
        return line + f' The {"other" if j == 2 else "third"} would commit it once its input had built up.'
    if forced < B:
        return line + ' Read on a self-feeding loop instead, a total would commit it once its input had built up.'
    return line


# The experiment that tells each shape apart from its neighbours, the one the table's test mode plays in miniature
# (ElSims.respond): (method, what it shows). Predicted elements whose running total sits on a brake add the build that
# would make one, an antithetic total (two molecules that destroy each other; Briat 2016, Aoki 2019, refs 46 and 47).
TEST_WITH = {
    'count': ('a step then a ramp', 'a step becomes a climb that never stops; nothing inside brings it back.'),
    'states': ('a hysteresis sweep', 'raise the input slowly, then lower it; it flips up and back at two different levels.'),
    'commit': (
        'a dose-by-duration grid',
        'pulses of many heights and lengths; a total commits wherever height times length is enough, a plain switch only where the height is.',
    ),
    'ring': ('a gain titration', "tune one loop's strength until it starts to tick; Thron's threshold says where."),
    'relax': ('a gain titration', 'tune the brake: weak holds high, middling fires, strong pins it low.'),
    'memory': ('a gain titration', 'weaken the brake until a held state stops letting go.'),
    'timer': ('a gain titration', 'weaken the brake; a plain brake ends up holding for good, a brake through a total still lets go on time.'),
    'commitFade': ('a dose-by-duration grid', 'it commits where height times length is enough, then lets go on time.'),
    'adapt': ('a step then a ramp', 'a step comes back exactly; holding against a ramp takes a second total in series.'),
    'relaxAdapt': ('a step then a ramp', 'a step stalls or speeds the firing for a while, then the old pace returns.'),
    'clockMean': ('a step then a ramp', "a step leaves its mean where it was, where a plain clock's mean moves or its ticking stops."),
}
BUILD = ('a synthetic antithetic build', 'wire a total made of two molecules that destroy each other onto its brake, then run the test above.')
LADDER = ' Each extra self-feeding loop adds one more level.'


def card_test(n: int, k: int, j: int) -> list[list[str]]:
    """[[method, what it shows], ...] for the detail dialog's "test it with" line: the experiment that separates this
    shape from its neighbours, then, for a predicted element with a total on a brake, how to build one."""
    kind, _ = headline(n, k, j)
    method, shows = TEST_WITH[kind]
    if kind == 'states' and n > 1:
        shows += LADDER
    out = [[method, shows]]
    if j and k and (n, k, j) != (1, 1, 1) and kind in ('timer', 'commitFade', 'clockMean', 'relaxAdapt'):
        out.append(list(BUILD))
    return out


# For blanks and candidates: what it could explain (speculative, uncited), why the census missed it (the essay's four
# chemistry reasons in ch 04, "why chemistry's blanks hid"), and where to look next (each source checked 2026-12-01).
COULD = {
    'commit': {
        (1, 0): 'decisions that read how long a signal lasts, not how high: morphogen exposure time, the restriction point, sporulation',
        (2, 0): 'a memory that counts: pulses or divisions before it moves to its next state',
        (3, 0): 'a fate among several, chosen only once enough signal has added up: T cells summing brief contacts',
    },
    'timer': 'memory with an expiry date: stress priming that lasts hours rather than for good',
    'commitFade': 'a response that commits on dose and expires on schedule: priming after repeated stress, trained immunity',
    'clockMean': {
        (2, 2): 'two coupled rhythms that hold their mean exactly: temperature-compensated clocks, the segmentation clock',
        (3, 2): 'a circadian-like clock that keeps its mean exactly while conditions change: temperature compensation',
        (3, 3): 'pulses whose average dose is held exactly: NF-κB pulses, calcium oscillations',
    },
}
MISSED = {
    'technetium': 'Like technetium, gone before it is weighed: models tend to start or stop at the committed state, leaving the total out.',
    'argon': 'Like argon, invisible to the method: models usually leave out the slow tally of divisions, pulses or time held.',
    'gallium': 'Like gallium, not found yet: few curated models are this big; only {three} of {models} have three loops.',
    'hafnium': 'Like hafnium, hidden among look-alikes: a total that leaks a little passes for a plain brake.',
}
NEXT = {
    'technetium': "live single-cell recordings of signals that pulse or persist (p53, NF-κB, ERK, Msn2); BioModels' non-curated models",
    'argon': "models that keep the slow process: BioModels' non-curated models, the Physiome Model Repository",
    'gallium': 'larger signed networks (SIGNOR, OmniPath, Reactome) and logical models (Cell Collective, GINsim)',
    'hafnium': 'a push that rises and falls at many speeds, as in Supplement F; clock models in JWS Online and Physiome',
}


def card_blank(n: int, k: int, j: int, three: int, models: int) -> dict:
    """could (speculative), missed and next for a blank or candidate element; empty where the element has no total.
    three, models: curated models with three loops, and all of them (the census's counts, for the gallium line)."""
    kind, _ = headline(n, k, j)
    could = COULD.get(kind)
    if isinstance(could, dict):
        could = could[(n, k)]
    if not could:
        return {}
    reason = (
        'gallium'
        if n == 3 and kind in ('commit', 'timer', 'commitFade')
        else 'argon'
        if (n, k) == (2, 0)
        else 'technetium'
        if kind == 'commit'
        else 'hafnium'
    )
    return {'could': could, 'missed': MISSED[reason].format(three=three, models=models), 'next': NEXT[reason]}


def describe(n: int, k: int, j: int) -> dict:
    """name, short label, what it does, traces (defining behaviour first), predicted?, where to look, plus the card's
    range (permits, decided), what its totals mean, the experiment that tests it, and the live strip's kind and headline word"""
    out = _describe(n, k, j)
    kind, word = headline(n, k, j)
    permits, decided = card_range(n, k, j)
    out.update(kind=kind, word=word, permits=permits, decided=decided, totals=card_totals(n, k, j), test=card_test(n, k, j))
    if j and (n, k, j) != (1, 1, 1):
        out['traces'] = [out['traces'][0], word]
    return out


def _describe(n: int, k: int, j: int) -> dict:
    if (n, k, j) == (1, 1, 1):
        name, short, does, trace = ADAPTER
        return {'name': name, 'short': short, 'does': does, 'traces': [trace], 'predicted': False, 'look': LOOK_ADAPT}
    name, short, does, trace = PARENT[(n, k)]
    if j == 0:
        return {'name': name, 'short': short, 'does': does, 'traces': [trace], 'predicted': False, 'look': ''}
    must_adapt, must_accum = j > n - k, j > k
    many = '' if j == 1 else f', {j} running totals'
    if must_adapt and not must_accum:
        return {
            'name': f'adapting {name}{many}',
            'short': 'adapts',
            'does': f'{does} {_totals_clause("adapt", j)}',
            'traces': [trace, 'perfect adaptation'],
            'predicted': True,
            'look': LOOK_ADAPT,
        }
    if must_accum and not must_adapt:
        return {
            'name': f'accumulating {name}{many}',
            'short': 'adds up',
            'does': f'{does} {_totals_clause("accum", j)}',
            'traces': [trace, 'dose integration, then switching'],
            'predicted': True,
            'look': LOOK_ACCUM,
        }
    if must_adapt and must_accum:
        return {
            'name': f'adapting, accumulating {name}{many}',
            'short': 'both',
            'does': f'{does} {_totals_clause("both", j)}',
            'traces': [trace, 'perfect adaptation', 'dose integration, then switching'],
            'predicted': True,
            'look': f'{LOOK_ADAPT}; and {LOOK_ACCUM}',
        }
    return {
        'name': f'{name} with {"a running total" if j == 1 else f"{j} running totals"}',
        'short': 'totals',
        'does': f'{does} On a braking loop its running total {ADAPT}; on an amplifying loop it {ACCUM}.',
        'traces': [trace, 'perfect adaptation', 'dose integration, then switching'],
        'predicted': True,
        'look': f'{LOOK_ADAPT}; or {LOOK_ACCUM}',
    }


def check_unique(elements: list[tuple[int, int, int]]) -> tuple[list[str], list[str]]:
    """Every element's symbol and name are its own; base symbols avoid chemistry's and the essay's codes."""
    syms = [symbol(*e)[0] for e in elements]
    names = [describe(*e)['name'] for e in elements]
    assert len(set(syms)) == len(syms), sorted(x for x in syms if syms.count(x) > 1)
    assert len(set(names)) == len(names), sorted(x for x in names if names.count(x) > 1)
    bases = set(SYMBOL.values()) | {'Ad'}
    assert not bases & CHEMICAL, bases & CHEMICAL
    assert not bases & ESSAY_CODES, bases & ESSAY_CODES
    return syms, names
