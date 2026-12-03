"""Check every data fact on the essay against the results files that produce it.

Reads every-line-is-a-loop.html, results/*.json(l) and the essay's model code (analysis/circuit_figures.py).
Writes results/fact_trace.md: one row per fact (what the page should say, where, the source file and key, match),
then the three read budgets (analysis/read_budgets.py) against their targets, then every other sentence on the page
that carries a number, classed as cited (a reference marker) or unclassified.
Exits 1 if any fact is missing from the page, a known slip is back, or the masthead's read time is not the main read's
(a budget over its target is reported, not failed), so it can run before every publish:

    .venv/bin/python tools/check_facts.py [--page PATH]

A fact is a phrase built from computed values. It matches when the phrase appears, after whitespace is collapsed,
in the text of its section. Generated blocks (between gen: markers) are checked here too; the same numbers are
asserted again where build_post.py, fold_census.py and circuit_figures.py write them.
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import sys
from collections import Counter
from dataclasses import dataclass
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
sys.path.insert(0, str(ROOT / "analysis"))

WORDS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
    "twenty",
]


TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def word(n: int, cap: bool = False) -> str:
    """A count as the page writes it in words ("five", "twenty-four"), capitalised at the start of a sentence."""
    w = WORDS[n] if n < len(WORDS) else TENS[n // 10] + (f"-{WORDS[n % 10]}" if n % 10 else "")
    return w.capitalize() if cap else w


def pct(x: float, places: int = 1) -> str:
    """A fraction as a percentage string without the sign: 0.6591 -> '65.9'."""
    return f"{100 * x:.{places}f}"


def load(name: str):
    return json.loads((RESULTS / name).read_text())


def load_jsonl(name: str) -> dict[str, dict]:
    return {r["model"]: r for r in map(json.loads, (RESULTS / name).open()) if r}


# ------------------------------------------------------------------ the page as text, by section and kind


@dataclass
class Block:
    section: str
    kind: str  # main, fold, caption, table, card, figure (Figure 8's pipeline drawing), supplement, refs
    text: str
    gen: str  # the gen: block that writes it, or ""
    label: bool  # a heading, kicker, control or readout rather than prose
    row: int  # the table row it sits in, or 0


class _PageText(HTMLParser):
    SKIP = {"script", "style", "svg", "math"}
    BLOCK = {
        "p",
        "li",
        "h1",
        "h2",
        "h3",
        "h4",
        "td",
        "th",
        "figcaption",
        "summary",
        "caption",
        "pre",
        "div",
        "tr",
        "blockquote",
        "dt",
        "dd",
    }
    LABEL = {"h1", "h2", "h3", "h4", "summary", "nav", "label", "output", "button", "th"}

    def __init__(self) -> None:
        super().__init__()
        self.skip = 0
        self.section = "top"
        self.folds = self.captions = self.tables = self.labels = 0
        self.rows = self.row = 0
        self.pf = False  # inside Figure 8's pipeline drawing, whose step labels are page text
        self.gen: list[str] = []
        self.buf: list[str] = []
        self.blocks: list[Block] = []

    def kind(self) -> str:
        if self.section in ("supplement", "refs"):
            return self.section
        if self.pf:
            return "figure"
        return "caption" if self.captions else "table" if self.tables else "fold" if self.folds else "main"

    def flush(self) -> None:
        text = " ".join("".join(self.buf).split())
        if text:
            self.blocks.append(
                Block(self.section, self.kind(), text, self.gen[-1] if self.gen else "", self.labels > 0, self.row)
            )
        self.buf = []

    def handle_comment(self, data):
        mark = data.strip()
        if mark.startswith("gen:"):
            self.flush()
            self.gen.append(mark)
        elif mark.startswith("/gen:") and self.gen:
            self.flush()
            self.gen.pop()

    def handle_starttag(self, tag, attrs):
        if tag == "svg" and dict(attrs).get("id") == "pf" and not self.skip:
            self.flush()
            self.pf = True
            return
        if self.pf:
            if tag == "g" and "pf-node" in (dict(attrs).get("class") or ""):
                self.flush()
            elif tag == "text":
                self.buf.append(" ")
            return
        if tag in self.SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in self.BLOCK or tag == "section":
            self.flush()
        if tag == "section" and dict(attrs).get("id"):
            self.section = dict(attrs)["id"]
        self.folds += tag == "details"
        self.captions += tag == "figcaption"
        self.tables += tag == "table"
        self.labels += tag in self.LABEL
        a = dict(attrs)
        if a.get("data-d"):  # a hover card (Figure 14): its text and its sources
            self.blocks.append(
                Block(
                    self.section,
                    "card",
                    " ".join(
                        f"{a.get('data-t', '')}, {a.get('data-k', '')}: {a['data-d']} {a.get('data-s', '')}".split()
                    ),
                    "",
                    False,
                    0,
                )
            )
        if tag == "tr":
            self.rows += 1
            self.row = self.rows

    def handle_endtag(self, tag):
        if self.pf:
            if tag in ("svg", "g"):
                self.flush()
            self.pf = tag != "svg"
            return
        if tag in self.SKIP:
            self.skip -= 1
            return
        if self.skip:
            return
        if tag in self.BLOCK:
            self.flush()
        self.folds -= tag == "details"
        self.captions -= tag == "figcaption"
        self.tables -= tag == "table"
        self.labels -= tag in self.LABEL
        if tag == "tr":
            self.row = 0

    def handle_data(self, data):
        if not self.skip:
            self.buf.append(data)


def page_blocks(path: pathlib.Path) -> list[Block]:
    """Visible text of the page (no scripts, styles, drawings or MathML), one block per paragraph, cell or caption."""
    parser = _PageText()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.flush()
    return parser.blocks


# ------------------------------------------------------------------ values, each computed from its source


def values() -> tuple[dict[str, object], dict[str, str]]:
    """Every number the facts quote, with the file and key it comes from."""
    import build_post
    import circuit_figures as cf
    from fold_census import truth_numbers

    v: dict[str, object] = {}
    src: dict[str, str] = {}

    def put(name: str, value: object, source: str) -> None:
        v[name], src[name] = value, source

    tables = load("tables_traj.json")
    rank = tables["defs"]["ref24_rank"]
    rows = {n: rank["rows"][str(n)] for n in (1, 2, 3)}
    struct = load_jsonl("r31_structure_traj.jsonl")
    dyn = load_jsonl("r31_dynamics.jsonl")
    tt = "tables_traj.json"

    put("census", sum(tables["census"].values()), f"{tt} census (sum)")
    put("usable", tables["usable"], f"{tt} usable")
    put("excluded", v["census"] - v["usable"], f"{tt} census - usable")
    put(
        "complete",
        tables["integrators"]["models with complete ref24_rank enumeration"],
        f"{tt} integrators.models with complete ref24_rank enumeration",
    )
    put("small", sum(rows[n]["models"] for n in (1, 2, 3)), f"{tt} defs.ref24_rank.rows[1..3].models")
    put("le3", sum(rank["distribution"].get(c, 0) for c in "0123"), f"{tt} defs.ref24_rank.distribution[0..3]")
    put("unfinished", rank["distribution"]["over budget"], f"{tt} defs.ref24_rank.distribution['over budget']")
    put("forced", tables["theorem_checks"]["forced models excluded"], f"{tt} theorem_checks.forced models excluded")
    run_alone = sum(
        1
        for m, d in dyn.items()
        if d.get("status") == "ok" and not d.get("forced") and struct.get(m, {}).get("status") == "ok"
    )
    put("run_alone", run_alone, "r31_dynamics.jsonl: status ok, not forced (as build_post.build)")
    put(
        "spent",
        sum(1 for d in dyn.values() if str(d.get("status", "")).startswith("budget")),
        "r31_dynamics.jsonl status starts with 'budget' (dynamics.WORK_BUDGET spent)",
    )
    why = Counter(build_post.why_excluded(r) for r in struct.values() if r.get("status") != "ok")
    for key, label in (
        ("delays", "use built-in delays"),
        ("onoff", "use on-off rules"),
        ("unset", "have values the solver cannot set"),
        ("no_arrows", "gave no arrows at the states read"),
    ):
        put(key, why[label], f"r31_structure_traj.jsonl status != ok, classed by build_post.why_excluded: {label}")

    # occupancy of rows one to three, strict reading; a cell key is "(k, j)"
    cells = {n: rows[n]["essay"]["cells"] for n in (1, 2, 3)}
    nort_total = sum(n + 1 for n in (1, 2, 3))
    rt_total = sum((n + 1) ** 2 - (n + 1) for n in (1, 2, 3))
    nort = sum(1 for n in (1, 2, 3) for c in cells[n] if c.endswith(", 0)"))
    rt = sum(1 for n in (1, 2, 3) for c in cells[n] if not c.endswith(", 0)"))
    put("nort_total", nort_total, "rows one to three: elements with j = 0")
    put("nort", nort, f"{tt} defs.ref24_rank.rows[1..3].essay.cells with j = 0")
    put("rt_total", rt_total, "rows one to three: elements with j > 0")
    put("rt", rt, f"{tt} defs.ref24_rank.rows[1..3].essay.cells with j > 0")
    put("rt_blank", rt_total - rt, "rt_total - rt")
    put("rt_blank_word", word(rt_total - rt), "rt_total - rt, in words")
    put("rt_total_word", word(rt_total), "rt_total, in words")
    put("squares", nort_total + rt_total, "4 + 9 + 16")
    put(
        "rt_found_models",
        cells[2].get("(1, 1)", 0) + cells[2].get("(1, 2)", 0) + cells[3].get("(2, 1)", 0),
        f"{tt} cells (2,1,1) + (2,1,2) + (3,2,1)",
    )
    put("ad_models", cells[1].get("(1, 1)", 0), f"{tt} defs.ref24_rank.rows[1].essay.cells['(1, 1)']")
    put(
        "ro_models",
        cells[2].get("(1, 0)", 0),
        f"{tt} defs.ref24_rank.rows[2].essay.cells['(1, 0)'] (Ro, the hero legend's sample)",
    )
    loose = {n: rows[n]["essay_near"]["occupied"] for n in (1, 2, 3)}
    put("loose_full_12", loose[1] == 4 and loose[2] == 9, f"{tt} rows[1,2].essay_near.occupied == 4, 9")
    put("loose_blank3", 16 - loose[3], f"16 - {tt} rows[3].essay_near.occupied")
    rnd = load("tables_random.json")["defs"]["ref24_rank"]["rows"]
    put("random2", rnd["2"]["essay"]["occupied"], "tables_random.json rows[2].essay.occupied")
    put("random3", rnd["3"]["essay"]["occupied"], "tables_random.json rows[3].essay.occupied")
    for n in (1, 2, 3):
        put(f"kinds{n}", rows[n]["distinct_autonomous_behaviours"], f"{tt} rows[{n}].distinct_autonomous_behaviours")
        put(f"coarse{n}", len(rows[n]["coarse_behaviours"]), f"{tt} rows[{n}].coarse_behaviours (count)")
        put(f"types4_{n}", rows[n]["types4"]["occupied"], f"{tt} rows[{n}].types4.occupied")
        put(f"types3_{n}", rows[n]["types3"]["occupied"], f"{tt} rows[{n}].types3.occupied")
    put(
        "unsettled",
        sum(rows[n]["behaviours"].get("unsettled", 0) for n in (1, 2, 3)),
        f"{tt} rows[1..3].behaviours.unsettled",
    )
    put("nu_differs", sum(rows[n]["nu_differs"] for n in (1, 2, 3)), f"{tt} rows[1..3].nu_differs")
    put("kpf_differs", sum(rows[n]["k_pf_differs"] for n in (1, 2, 3)), f"{tt} rows[1..3].k_pf_differs")
    put("split_moved", tables["split"]["moved"], f"{tt} split.moved")
    defs = tables["defs"]
    put(
        "loops_counted",
        " ".join(
            f"{label} " + " ".join(str(defs[d]["rows"][n]["models"]) for n in "123")
            for d, label in (
                ("thomas", "every loop, as drawn"),
                ("ref24", "after the filters"),
                ("ref24_rank", "after the filters and the rank test (used here)"),
            )
        ),
        f"{tt} defs.*.rows[1..3].models",
    )
    rep, r24 = tables["replication"]["with reactions"], tables["replication"]["reference 24"]
    put("rep_n", rep["models"], f"{tt} replication['with reactions'].models")
    for key, field in (
        ("nobrake", "no negative circuit"),
        ("nopos", "no positive circuit"),
        ("norefined", "no refined positive circuit"),
    ):
        put(
            f"r24_{key}",
            f"{100 * r24[field] / r24['models']:.0f}%",
            f"{tt} replication['reference 24']['{field}'] / models",
        )
        put(
            f"rep_{key}",
            f"{100 * rep[field] / rep['models']:.0f}%",
            f"{tt} replication['with reactions']['{field}'] / models",
        )
    m270 = struct["BIOMD0000000270"]["defs"]["ref24_rank"]
    put(
        "erk_loops",
        m270["c"] if m270["k"] == m270["c"] else -1,
        "r31_structure_traj.jsonl BIOMD0000000270 defs.ref24_rank (c, all braking)",
    )
    put("paired", len(tables["paired_totals"]["models with one"]), f"{tt} paired_totals.models with one")
    integ = load_jsonl("r31_integrators.jsonl")
    put(
        "loose_models",
        sum(1 for d in integ.values() if d.get("near_integrators")),
        "r31_integrators.jsonl near_integrators non-empty",
    )
    put(
        "pair_unchecked",
        sum(d.get("pair_unchecked") or 0 for d in integ.values()),
        "r31_integrators.jsonl sum pair_unchecked",
    )
    controls = tables["controls"]
    put("schaber_loops", f"{controls['BIOMD0000000429']['loops']:,}", f"{tt} controls.BIOMD0000000429.loops")
    put("petelenz_loops", f"{controls['BIOMD0000000603']['loops']:,}", f"{tt} controls.BIOMD0000000603.loops")
    rep12 = struct["BIOMD0000000012"]
    put("rep_species", word(rep12["species"]).capitalize(), "r31_structure_traj.jsonl BIOMD0000000012 species")
    put("rep_reactions", word(rep12["reactions"]), "r31_structure_traj.jsonl BIOMD0000000012 reactions")
    runs12 = dyn["BIOMD0000000012"]["runs"]
    put(
        "rep_ticks_all",
        word(len(runs12)) if all(r == "oscillating" for r in runs12) else "not all",
        "r31_dynamics.jsonl BIOMD0000000012 runs (one label per start)",
    )

    # the proven rules, gain, families, step and return
    truth = load("truth_tests.json")
    N = truth_numbers()
    put("auto", N["auto"], "truth_tests.json rules.autonomous")
    # Figure 8's pipeline: what each step set aside, by subtraction
    put("not_listed", v["usable"] - v["complete"], f"{tt} usable - integrators.models with complete enumeration")
    put("not_own", v["usable"] - v["run_alone"], f"{tt} usable - r31_dynamics.jsonl run on their own")
    put(
        "unlabelled",
        v["run_alone"] - v["auto"],
        "r31_dynamics.jsonl run on their own - truth_tests.json rules.autonomous",
    )
    put("mem", N["mem"], "truth_tests.json rules.memory (memory_without_amplifying_loop empty)")
    put("clk", N["clk"], "truth_tests.json rules.clock (clock_without_braking_loop empty)")
    put(
        "single",
        len(N["single"]) if len(N["s_above"]) + len(N["s_below"]) == len(N["single"]) else -1,
        "truth_tests.json gain_brake, rings single as drawn (fold_census.truth_numbers), all called",
    )
    put("rings", len(N["rings"]), "truth_tests.json gain_brake, measurable rings")
    put("rings_hit", len(N["above"]) + len(N["below"]), "truth_tests.json gain_brake: clocks above floor + calm below")
    put(
        "miss_year",
        re.findall(r"\d{4}", struct[N["miss"][0]["model"]]["name"])[0] if len(N["miss"]) == 1 else "more than one miss",
        "truth_tests.json gain_brake: the one ring that ticks at or below its floor (the year in its name)",
    )
    put(
        "miss_name",
        ", ".join(struct[r["model"]]["name"].split(" - ")[0].replace("_", " ") for r in N["miss"]),
        "truth_tests.json gain_brake: ticks at or below floor",
    )
    put("toggle_tip", f"{N['tip']:.2f}", "truth_tests.json gain_amplify BIOMD0000000507 unstable state G")
    put(
        "toggle_rest",
        f"{N['rest'][0]:.3f} and {N['rest'][1]:.2f}",
        "truth_tests.json gain_amplify BIOMD0000000507 stable states G",
    )
    rep_gain = next(r["G"] for r in N["rings"] if r["model"] == "BIOMD0000000012")
    put("rep_gain", f"{rep_gain:.1f}", "truth_tests.json gain_brake BIOMD0000000012 G")
    fly = truth["families"]["fruit fly day clock"]
    put("fly_models", len(fly), "truth_tests.json families['fruit fly day clock'] (count)")
    put(
        "fly_addresses",
        len({(m["loops"], m["brakes"], m["running_totals"]) for m in fly}),
        "truth_tests.json families['fruit fly day clock'] distinct (loops, brakes, totals)",
    )
    put(
        "fly_all_tick",
        all("oscillating" in m["behaviours"] for m in fly),
        "truth_tests.json families['fruit fly day clock'] behaviours",
    )
    put("fams", len(N["fams"]), "truth_tests.json families, Smallbone left out (fold_census.truth_numbers)")
    put("fams_word", word(len(N["fams"])), "truth_tests.json families (fold_census.truth_numbers), in words")
    put("fams_does", sum(N["does"].values()), "truth_tests.json families: one set of behaviours")
    put(
        "fams_moved_word",
        word(v["fams"] - v["fams_does"]),
        "truth_tests.json families: more than one set of behaviours, in words",
    )
    put("fams_sits", sum(N["sits"].values()), "truth_tests.json families: one (loops, brakes, totals)")
    EL = load("essential_loops.json")
    el_pred = EL["fail_line_2"]["predicts"]["reduced, 1 to 16 loops"]
    el_census, el_r31 = EL["fail_line_2"]["census"], EL["models"]["r31"]
    put("el_f1", EL["fail_line_1"]["families_agreeing"], "essential_loops.json fail_line_1.families_agreeing")
    put("el_f1_of", EL["fail_line_1"]["of"], "essential_loops.json fail_line_1.of")
    put("el_f3", EL["fail_line_3"]["agree"], "essential_loops.json fail_line_3.agree")
    put("el_f3_of", EL["fail_line_3"]["families_scored"], "essential_loops.json fail_line_3.families_scored")
    put("el_fly_big", el_r31["BIOMD0000000298"]["raw"][0], "essential_loops.json models.r31 BIOMD0000000298 raw loops")
    put(
        "el_fly_small", el_r31["BIOMD0000000016"]["raw"][0], "essential_loops.json models.r31 BIOMD0000000016 raw loops"
    )
    assert el_r31["BIOMD0000000298"]["reduced"] == el_r31["BIOMD0000000016"]["reduced"] == [1, 1, 0]
    put(
        "el_rand_p",
        f'{EL["controls"]["random_families"]["p_random_at_least_observed"]:.2f}',
        "essential_loops.json controls.random_families.p_random_at_least_observed",
    )
    put("el_n", el_pred["n"], "essential_loops.json fail_line_2.predicts, reduced, 1 to 16 loops: n")
    put("el_tick", el_census["ticking_reduced"], "essential_loops.json fail_line_2.census.ticking_reduced")
    put(
        "el_vals",
        el_census["ticking_distinct_values"],
        "essential_loops.json fail_line_2.census.ticking_distinct_values",
    )
    put("el_acc", pct(el_pred["accuracy"]["address"]), "essential_loops.json fail_line_2.predicts accuracy.address")
    put("el_sign", pct(el_pred["accuracy"]["sign"]), "essential_loops.json fail_line_2.predicts accuracy.sign")
    put("settling", N["settling"], "truth_tests.json step, status ok")
    put("exact", N["exact"], "truth_tests.json step, exact_returns non-empty")
    put("robust", len(N["robust"]), "robust_return.json, a robust pair")
    put("band", len(N["band"]), "robust_return.json robust, 1 to 3 loops")
    put(
        "band_list",
        ", ".join(
            f"{m['name'].split(' - ')[0].replace('_', ' ')} ({m['loops']} loop{'s' if m['loops'] > 1 else ''})"
            for m in N["band"]
        ),
        "robust_return.json robust, 1 to 3 loops: name and loops",
    )
    tr4 = load("trace_four.json")
    kinds = Counter(x["kind"] for x in tr4["all robust returns"])
    put("robust_exact", kinds["exact"], "trace_four.json all robust returns, kind == exact")
    four = {x["model"] for x in tr4["the four"]}
    put(
        "four_exact",
        word(sum(1 for x in tr4["all robust returns"] if x["model"] in four and x["kind"] == "exact")).capitalize(),
        "trace_four.json all robust returns of the four, kind == exact",
    )

    # the atlas
    fp = load("fingerprints.json")
    answers = ["ticks", "remembers", "returns exactly", "returns partly", "rings", "follows"]
    filed = [m for m in fp["models"] if m.get("status") == "ok" and m.get("row") in answers]
    put("fp_models", len(fp["models"]), "fingerprints.json models (count)")
    put("fp_read", sum(fp["rows"].values()), "fingerprints.json rows (sum, flat included)")
    put("fp_flat", fp["rows"]["flat"], "fingerprints.json rows.flat")
    put("fp_filed", len(filed), "fingerprints.json models filed in the six rows")
    for a in answers:
        key = a.replace(" ", "_")
        put(f"fp_{key}", fp["rows"][a], f"fingerprints.json rows['{a}']")
        put(
            f"wire_{key}",
            len({tuple(m["address"]) for m in filed if m["row"] == a and m.get("address")}),
            f"fingerprints.json models in '{a}', distinct address",
        )
    put(
        "wire_max",
        max(v[f"wire_{a.replace(' ', '_')}"] for a in answers),
        "fingerprints.json, most addresses in one row",
    )
    ticks = [m for m in filed if m["row"] == "ticks"]
    remembers = [m for m in filed if m["row"] == "remembers"]
    put(
        "ticks_brake",
        sum(1 for m in ticks if struct[m["model"]].get("plain_negative")),
        "fingerprints.json ticks x r31_structure_traj plain_negative",
    )
    put(
        "rem_selffeed",
        sum(
            1
            for m in remembers
            if struct[m["model"]].get("plain_positive") or struct[m["model"]].get("refined_positive")
        ),
        "fingerprints.json remembers x r31_structure_traj plain/refined_positive",
    )
    yeast = next(c for c in fp["checks"] if c["model"] == "BIOMD0000000603")
    put(
        "yeast_min",
        round((yeast["solver_stopped_at"] - 3600) / 60),
        "fingerprints.json checks BIOMD0000000603 solver_stopped_at, salt step at 3600",
    )
    put(
        "yeast_fold",
        round(yeast["trace"][-1][1]),
        "fingerprints.json checks BIOMD0000000603 last trace point (relative to before the step)",
    )
    put(
        "tyson_row",
        next(c for c in fp["checks"] if c["model"] == "BIOMD0000000312")["row"],
        "fingerprints.json checks BIOMD0000000312 row",
    )

    # the address test
    ap, hap = load("address_predicts.json"), load("holdout_score.json")["the address"]
    amended = ap["amended_primary"]
    put("ap_n", amended["n"], "address_predicts.json amended_primary.n (first form void)")
    put("ap_address", pct(amended["accuracy"]["address"]), "address_predicts.json amended_primary.accuracy.address")
    put("ap_sign", pct(amended["accuracy"]["sign"]), "address_predicts.json amended_primary.accuracy.sign")
    put("hap_n", hap["n"], "holdout_score.json 'the address'.n")
    put("hap_address", pct(hap["accuracy"]["address"]), "holdout_score.json 'the address'.accuracy.address")
    put("hap_sign", pct(hap["accuracy"]["sign"]), "holdout_score.json 'the address'.accuracy.sign")

    # the hold-out
    ho = load("holdout_score.json")
    hids = load("holdout_ids.json")
    put("ho_listed", len(hids["holdout"]), "holdout_ids.json holdout (count)")
    put("ho_n", ho["sign rules"]["n"], "holdout_score.json 'sign rules'.n")
    put("models_670", v["auto"] + v["ho_n"], "truth_tests.json rules.autonomous + holdout_score.json 'sign rules'.n")
    cands = ho["sign rules"]["candidate exceptions"]
    put("ho_cands", len(cands), "holdout_score.json 'sign rules'.candidate exceptions (count)")
    hand = {h["model"]: h for h in load("holdout_handcheck.json")}

    def cleared(c: dict) -> bool:
        h = hand[c["model"]]
        further = h.get("further check", {})
        if c["rule"] == "ticks with no brake":
            return h["has a brake"] or further.get("peaks of N_CTL in the second half of a 4000-unit run") == 0
        return further.get("stable fixed points") == 0

    put("ho_cands_word", word(len(cands)), "holdout_score.json 'sign rules'.candidate exceptions (count, in words)")
    put("ho_read", ho["funnel"]["read as equations"], "holdout_score.json funnel['read as equations']")
    put("ho_run_alone", ho["funnel"]["run on their own"], "holdout_score.json funnel['run on their own']")
    put(
        "ho_unusable",
        v["ho_listed"] - v["ho_read"],
        "holdout_ids.json holdout (count) - holdout_score.json funnel['read as equations']",
    )
    put(
        "ho_not_own",
        v["ho_read"] - v["ho_run_alone"],
        "holdout_score.json funnel['read as equations'] - funnel['run on their own'] (forced, timed out or failed)",
    )
    put("ho_small", ho["funnel"]["one to three loops"], "holdout_score.json funnel['one to three loops']")
    put("ho_atlas_read", ho["funnel"]["atlas read"], "holdout_score.json funnel['atlas read']")
    put("ho_flat", ho["six answers"]["rows"]["flat"], "holdout_score.json 'six answers'.rows.flat")
    put(
        "blind_n",
        len(ho["six answers"]["twenty for the blind read"]),
        "holdout_score.json 'six answers'.twenty for the blind read (count)",
    )
    put("ho_follows_pct", pct(ho["six answers"]["follows share"]), "holdout_score.json 'six answers'.follows share")
    put(
        "ho_cleared",
        sum(cleared(c) for c in cands),
        "holdout_handcheck.json: brake found, or no ticking / no two states on a closer run",
    )
    put(
        "ho_rings",
        ho["strength"]["single as drawn"] if not ho["strength"]["misses (ticks at or below floor)"] else -1,
        "holdout_score.json strength.single as drawn, no misses",
    )
    six = ho["six answers"]
    put("ho_filed", six["filed"], "holdout_score.json 'six answers'.filed")
    put("ho_follows", six["rows"]["follows"], "holdout_score.json 'six answers'.rows.follows")
    put(
        "ho_over_half",
        "just over half" if 0.5 < six["follows share"] < 0.55 else f"{six['follows share']:.2f}",
        "holdout_score.json 'six answers'.follows share",
    )
    put(
        "r31_follows",
        f"{100 * six['release 31 follows share']:.0f}%",
        "holdout_score.json 'six answers'.release 31 follows share",
    )
    blank = ho["blank squares"]
    put(
        "ho_new_rt",
        len(blank["newly filled, empty in release 31"]),
        "holdout_score.json 'blank squares'.newly filled, empty in release 31",
    )
    put(
        "ho_row3_rt",
        sum(
            1
            for k in blank["squares filled in the hold-out (loops, brakes, totals)"]
            if k.startswith("(3,") and not k.endswith(", 0)")
        ),
        "holdout_score.json blank squares: row 3 squares with a total",
    )
    hk = blank["kinds of behaviour against squares, by row"]
    put("ho_kinds2", hk["2"][0], "holdout_score.json 'blank squares'.kinds of behaviour, row 2")
    put("ho_kinds3", hk["3"][0], "holdout_score.json 'blank squares'.kinds of behaviour, row 3")

    # PR #1's audit: what a clean record is worth, and the loose reading's dial (analysis/audit.py)
    au = load("audit.json")
    sw, cl, dl = au["rules"]["switch"], au["rules"]["clock"], au["dial"]
    sweep = dl["sweep"]
    put("au_auto", au["rules"]["autonomous"], "audit.json rules.autonomous")
    put("sw_without", sw["models_without"], "audit.json rules.switch.models_without")
    put("sw_expected", f"{sw['expected_without_by_chance']:.1f}", "audit.json rules.switch.expected_without_by_chance")
    put(
        "sw_half",
        "about half the time" if 0.4 < sw["p_none_by_chance"] < 0.6 else f"{sw['p_none_by_chance']:.2f} of the time",
        "audit.json rules.switch.p_none_by_chance",
    )
    put("cl_without", cl["models_without"], "audit.json rules.clock.models_without")
    put("cl_expected", round(cl["expected_without_by_chance"]), "audit.json rules.clock.expected_without_by_chance")
    put(
        "cl_odds",
        f"one in {round(1 / cl['p_none_by_chance'] / 1e6)} million",
        "audit.json rules.clock.p_none_by_chance (as audit.odds)",
    )
    tails = round(math.log2(1 / cl["p_none_by_chance"]))
    put("cl_tails", tails, "audit.json rules.clock.p_none_by_chance: log2(1/p), rounded")
    put("cl_tails_word", word(tails), "audit.json rules.clock.p_none_by_chance: log2(1/p), in words")
    put("tails_odds", f"{round(2**tails / 1e6)} million", "2 ** cl_tails, in millions")
    put("sw_with", sw["models_with_loop"], "audit.json rules.switch.models_with_loop")
    put("sw_beh", sw["behaving_with_loop"], "audit.json rules.switch.behaving_with_loop")
    put("cl_with", cl["models_with_loop"], "audit.json rules.clock.models_with_loop")
    put("cl_beh", cl["behaving_with_loop"], "audit.json rules.clock.behaving_with_loop")
    put(
        "sw_one_in",
        round(sw["models_with_loop"] / sw["behaving_with_loop"]),
        "audit.json switch: with loop / switching",
    )
    put(
        "cl_in_ten",
        round(10 * cl["behaving_with_loop"] / cl["models_with_loop"]),
        "audit.json clock: ticking / with brake, in tenths",
    )
    put("sw_prec", f"{100 * sw['behaving_with_loop'] / sw['models_with_loop']:.0f}%", "audit.json switch: precision")
    put("cl_prec", f"{100 * cl['behaving_with_loop'] / cl['models_with_loop']:.0f}%", "audit.json clock: precision")
    put(
        "sw_recall",
        "perfect" if sw["behaving_without_loop"] == 0 else "imperfect",
        "audit.json rules.switch.behaving_without_loop == 0",
    )
    put(
        "cl_recall",
        "perfect" if cl["behaving_without_loop"] == 0 else "imperfect",
        "audit.json rules.clock.behaving_without_loop == 0",
    )
    put("dial_strict", dl["strict"]["filled"], "audit.json dial.strict.filled")
    put("dial_zero", sweep["0.0"]["filled"], "audit.json dial.sweep['0.0'].filled")
    put("dial_hundredth", sweep["0.01"]["filled"], "audit.json dial.sweep['0.01'].filled")
    put("dial_tenth", sweep["0.1"]["filled"], "audit.json dial.sweep['0.1'].filled")
    put("dial_one", sweep["1.0"]["filled"], "audit.json dial.sweep['1.0'].filled")
    put("dial_added", sweep["0.1"]["filled"] - dl["strict"]["filled"], "audit.json dial: sweep['0.1'] - strict")
    put("new_cells", dl["new_cells_at_zero"], "audit.json dial.new_cells_at_zero")
    put("models_zero", dl["models_at_zero"], "audit.json dial.models_at_zero")
    put("volt_word", word(dl["voltage_models"]), "audit.json dial.voltage_models, in words")
    put("volt_alone", dl["cells_on_voltage_alone"], "audit.json dial.cells_on_voltage_alone")
    put(
        "volt_all_osc",
        "Every one of those voltages oscillates"
        if dl["voltage_models_oscillate"] == dl["voltage_models"]
        else f"{dl['voltage_models_oscillate']} of those voltages oscillate",
        "audit.json dial.voltage_models_oscillate == voltage_models",
    )
    put(
        "volt_half",
        "half" if 2 * dl["voltage_models"] == dl["models_at_zero"] else f"{dl['voltage_models']}",
        "audit.json dial.voltage_models / models_at_zero",
    )
    put("readings_below", f"{dl['readings_below_one']:,}", "audit.json dial.readings_below_one")
    put("readings_zero", dl["readings_at_zero"], "audit.json dial.readings_at_zero")

    # nesting
    nest = load("nesting.json")
    toy = nest["toy"]
    put("mixed_models", nest["census"]["mixed_two_loop_models"], "nesting.json census.mixed_two_loop_models")
    put("toy_draws", toy["settings"]["draws"], "nesting.json toy.settings.draws")
    put("toy_clocks", toy["amplify fast"]["keeps time"], "nesting.json toy['amplify fast']['keeps time']")
    put("toy_swapped", toy["brake fast"]["keeps time"], "nesting.json toy['brake fast']['keeps time']")
    tt_ = nest["census"]["transit_time"]["table"]
    put(
        "transit",
        f"{tt_['amplifying']['keeps time']}/{sum(tt_['amplifying'].values())} against {tt_['braking']['keeps time']}/{sum(tt_['braking'].values())}",
        "nesting.json census.transit_time.table",
    )
    put(
        "brake_fast_clocks",
        word(tt_["braking"]["keeps time"]),
        "nesting.json census.transit_time.table.braking['keeps time']",
    )
    count = {r["loops"]: r for r in nest["count"]}
    put(
        "ordered",
        ", ".join(str(count[n]["types_ordered"]) for n in (1, 2)) + f" and {count[3]['types_ordered']}",
        "nesting.json count[1..3].types_ordered",
    )
    put(
        "electrons",
        ", ".join(str(count[n]["chemistry_2n2"]) for n in (1, 2)) + f" and {count[3]['chemistry_2n2']}",
        "nesting.json count[1..3].chemistry_2n2",
    )

    # the depletion clocks (Figure S8), and the essay's own model figures
    put(
        "dep_clocks",
        len(build_post.DEPLETION_KIND),
        "build_post.DEPLETION_KIND, asserted equal to the clocks with no brake in tables (build_post.build)",
    )
    L_off, L_on = cf.sw_thresholds()
    put("sw_off", f"{L_off:.2f}", "circuit_figures.sw_thresholds (lac model, where it lets go)")
    put("sw_on", f"{L_on:.2f}", "circuit_figures.sw_thresholds (lac model, where it commits)")
    put("ck_delay", word(int(cf.CK["D"])), "circuit_figures.CK['D']")
    put("ck_period", round(cf.check_clock()), "circuit_figures.check_clock (period at CK['D'])")
    put(
        "secant",
        ", ".join(f"{1 / math.cos(math.pi / n) ** n:.3g} for n = {n}" for n in (3, 4))
        + f" and {1 / math.cos(math.pi / 6) ** 6:.3g} for n = 6",
        "sec(pi/n)^n, Thron 1991",
    )
    put("secant6", f"{1 / math.cos(math.pi / 6) ** 6:.3g}", "sec(pi/6)^6")
    put("ad_set", f"{cf.AD['rR'] / cf.AD['rB']:.3f}", "circuit_figures.AD rR / rB")
    put("close_patterns", 2**3, "circuit_figures.check_close: 2^3 arrow patterns")

    from fold_census import read_time

    put("read_min", read_time(PAGE_TEXT[0])[2], "fold_census.read_time on the page (main read, 230 words a minute)")
    data = ROOT / "data" / "r31.tar.bz2"
    put(
        "release_mb",
        round(data.stat().st_size / 1e6) if data.exists() else "193 (data/ not present)",
        "data/r31.tar.bz2 size in MB (get_biomodels.sh)",
    )
    # one model per group of related models (analysis/groups.py; results/data_audit.json, page counts by group)
    import groups as GR

    da = load("data_audit.json")
    pc, gr = da["page counts by group"], da["grouped recounts"]
    PG, ONE = "publication groups", "one per publication group"
    dj = "data_audit.json 'page counts by group'"
    f31, fho = pc["funnel"]["r31"], pc["funnel"]["holdout"]
    put("g_both", pc["both sets"]["behaviour labelled"][PG], f"{dj}.both sets.behaviour labelled.{PG}")
    for name, key in (
        ("usable", "read as equations"),
        ("small", "one to three loops"),
        ("auto", "behaviour labelled"),
        ("fp_read", "atlas read"),
        ("fp_flat", "atlas flat"),
        ("fp_filed", "atlas filed"),
        ("ap_n", "address test"),
    ):
        assert f31[key]["models"] == v[name], (name, f31[key]["models"], v[name])
        put(f"g_{name}", f31[key][PG], f"{dj}.funnel.r31.{key}.{PG}")
    for name, key, raw in (
        ("ho_small", "one to three loops", "ho_small"),
        ("ho_n", "behaviour labelled", "ho_n"),
        ("ho_atlas_read", "atlas read", "ho_atlas_read"),
        ("ho_flat", "atlas flat", "ho_flat"),
        ("ho_filed", "atlas filed", "ho_filed"),
        ("hap_n", "address test", "hap_n"),
    ):
        assert fho[key]["models"] == v[raw], (name, fho[key]["models"], v[raw])
        put(f"g_{name}", fho[key][PG], f"{dj}.funnel.holdout.{key}.{PG}")
    # groups are not additive: a group can hold a flat model and a filed one, or models from both sets
    fpm = load("fingerprints.json")["models"]
    lab = GR.labels()
    g_flat = {lab[m["model"]] for m in fpm if m.get("status") == "ok" and m.get("row") == "flat"}
    g_filed = {lab[m["model"]] for m in fpm if m.get("status") == "ok" and m.get("row") != "flat"}
    assert len(g_flat) == v["g_fp_flat"] and len(g_filed) == v["g_fp_filed"]
    assert v["g_fp_read"] == len(g_flat | g_filed)
    put("g_fp_flat_filed_word", word(len(g_flat & g_filed)), "fingerprints.json + groups.labels(): groups holding a flat and a filed model")
    span = v["g_auto"] + v["g_ho_n"] - v["g_both"]
    put("g_span_word", word(span, cap=True), "g_auto + g_ho_n - g_both: groups with behaviour-labelled models in both sets")
    # the same counts recomputed here from the labels, so the audit's section and groups.py cannot drift apart
    autos = [m for m, d in dyn.items() if d.get("status") == "ok" and not d.get("forced") and d.get("behaviours")]
    assert GR.count(autos) == v["g_auto"] and GR.count(m["model"] for m in filed) == v["g_fp_filed"]
    put(
        "dup_models",
        da["duplicates"]["groups"]["r31"]["publication"]["models in groups of 2 or more"],
        "data_audit.json duplicates.groups.r31.publication.models in groups of 2 or more",
    )
    sr = pc["sign rules"]["r31"][ONE]
    gsw, gcl = sr["switch"], sr["clock"]
    assert sr["autonomous"] == v["g_auto"] and gsw["behaving_without_loop"] == 0 and gcl["behaving_without_loop"] == 0
    sg = f"{dj}.sign rules.r31.{ONE}"
    put("g_mem", gsw["behaving"], f"{sg}.switch.behaving")
    put("g_clk", gcl["behaving"], f"{sg}.clock.behaving")
    put("g_sw_without", gsw["models_without"], f"{sg}.switch.models_without")
    put("g_sw_expected", f"{gsw['expected_without_by_chance']:.1f}", f"{sg}.switch.expected_without_by_chance")
    put(
        "g_sw_none",
        "about three times in five"
        if 0.55 < gsw["p_none_by_chance"] < 0.65
        else f"{gsw['p_none_by_chance']:.2f} of the time",
        f"{sg}.switch.p_none_by_chance",
    )
    put("g_cl_without", gcl["models_without"], f"{sg}.clock.models_without")
    put("g_cl_expected", round(gcl["expected_without_by_chance"]), f"{sg}.clock.expected_without_by_chance")
    put("g_cl_odds", f"one in {round(1 / gcl['p_none_by_chance'] / 1e3)} thousand", f"{sg}.clock.p_none_by_chance")
    g_tails = round(math.log2(1 / gcl["p_none_by_chance"]))
    put("g_cl_tails", g_tails, f"{sg}.clock.p_none_by_chance: log2(1/p), rounded")
    put("g_cl_tails_word", word(g_tails), f"{sg}.clock.p_none_by_chance: log2(1/p), in words")
    put("g_tails_odds", f"{round(2**g_tails / 1e3)} thousand", "2 ** g_cl_tails, in thousands")
    put("g_sw_with", gsw["models_with_loop"], f"{sg}.switch.models_with_loop")
    put("g_sw_beh", gsw["behaving_with_loop"], f"{sg}.switch.behaving_with_loop")
    put("g_cl_with", gcl["models_with_loop"], f"{sg}.clock.models_with_loop")
    put("g_cl_beh", gcl["behaving_with_loop"], f"{sg}.clock.behaving_with_loop")
    put(
        "g_sw_one_in", round(gsw["models_with_loop"] / gsw["behaving_with_loop"]), f"{sg}.switch: with loop / switching"
    )
    put(
        "g_cl_in_ten",
        round(10 * gcl["behaving_with_loop"] / gcl["models_with_loop"]),
        f"{sg}.clock: ticking / with brake, in tenths",
    )
    put("g_sw_prec", f"{100 * gsw['behaving_with_loop'] / gsw['models_with_loop']:.0f}%", f"{sg}.switch: precision")
    put("g_cl_prec", f"{100 * gcl['behaving_with_loop'] / gcl['models_with_loop']:.0f}%", f"{sg}.clock: precision")
    gg = gr["gain"]
    for name, st in (("single", "r31"), ("ho_rings", "holdout")):
        one = gg[st][ONE]
        assert gg[st]["single rings as drawn"] == v[name] and one["rings"] == one["called"]
        put(f"g_{name}", one["rings"], f"data_audit.json 'grouped recounts'.gain.{st}.{ONE} (rings, all called)")
    rf = pc["rings the filters leave"]["r31"][ONE]
    put("g_rings", rf["rings"], f"{dj}.rings the filters leave.r31.{ONE}.rings")
    put("g_rings_hit", rf["called"], f"{dj}.rings the filters leave.r31.{ONE}.called")
    ga = "data_audit.json 'grouped recounts'.address test"
    for name, st in (("ap", "r31"), ("hap", "holdout")):
        one = gr["address test"][st]["one model per publication group"]
        assert one["n"] == v[f"g_{name}_n"] and one["verdict"] == "FAIL"
        put(
            f"g_{name}_address",
            pct(one["accuracy"]["address"]),
            f"{ga}.{st}.one model per publication group.accuracy.address",
        )
        put(f"g_{name}_sign", pct(one["accuracy"]["sign"]), f"{ga}.{st}.one model per publication group.accuracy.sign")
    gt = "data_audit.json 'grouped recounts'.atlas rows"
    a31, aho = gr["atlas rows"]["r31"][ONE], gr["atlas rows"]["holdout"][ONE]
    assert a31["filed"] == v["g_fp_filed"] and aho["filed"] == v["g_ho_filed"]
    for a in answers:
        put(f"g_fp_{a.replace(' ', '_')}", a31["rows"][a], f"{gt}.r31.{ONE}.rows['{a}']")
    ar = pc["atlas rows"]["r31"]["as published"]
    put(
        "atlas_rules_hold",
        "every one"
        if ar["ticks"] == ar["ticks with a brake"] and ar["remembers"] == ar["remembers with a self-feeding loop"]
        else "NOT every one",
        f"{dj}.atlas rows.r31.as published: every ticking model has a brake, every remembering one a self-feeding loop",
    )
    put("g_r31_follows", f"{100 * a31['follows share']:.0f}%", f"{gt}.r31.{ONE}.follows share")
    put("g_ho_follows", aho["rows"]["follows"], f"{gt}.holdout.{ONE}.rows.follows")
    put("g_ho_follows_pct", pct(aho["follows share"]), f"{gt}.holdout.{ONE}.follows share")
    lin = gr["atlas rows"]["holdout"]["one per lineage group"]
    put("lin_ho_follows", f"{lin['rows']['follows']}/{lin['filed']}", f"{gt}.holdout.one per lineage group")
    put(
        "lin_half",
        "exactly half" if lin["rows"]["follows"] * 2 == lin["filed"] else "not half",
        f"{gt}.holdout.one per lineage group",
    )
    vd = da["verdicts under grouping"]["follows line, hold-out (FAIL if follows share > 1/2)"]
    recs = [x for k, x in vd.items() if k != "as published"]
    assert vd["as published"] == "FAIL" and vd[ONE] == "PASS"
    put(
        "follows_still_fail",
        f"{recs.count('FAIL')}/{len(recs)}",
        "data_audit.json 'verdicts under grouping'.follows line, hold-out: recounts that still FAIL",
    )
    stp = pc["step test"]
    put("g_exact", stp[ONE]["exact"], f"{dj}.step test.{ONE}.exact")
    put("g_settling", stp[ONE]["settling"], f"{dj}.step test.{ONE}.settling")
    put("g_robust", stp["robust returns"][PG], f"{dj}.step test.robust returns.{PG}")
    so = gr["speed order"][ONE]
    (ka, na_), (kb, nb_) = so["amplifying faster: keeps time / does not"], so["braking faster: keeps time / does not"]
    put(
        "g_transit",
        f"{ka}/{ka + na_} groups against {kb}/{kb + nb_}",
        f"data_audit.json 'grouped recounts'.speed order.{ONE}",
    )
    put(
        "g_transit_plain",
        f"{ka}/{ka + na_} vs {kb}/{kb + nb_}",
        f"data_audit.json 'grouped recounts'.speed order.{ONE}",
    )
    put("g_mixed", pc["speed order"]["mixed two-loop models"][PG], f"{dj}.speed order.mixed two-loop models.{PG}")
    cell = pc["table cells"]["r31"]["(2, 1, 0)"]
    assert cell["models"] == v["ro_models"]
    put("g_ro", cell[PG], f"{dj}.table cells.r31['(2, 1, 0)'].{PG} (Ro, the legend's sample)")
    # the text pass (2026-12-02) writes some counts as shares; each phrase is computed and asserted here
    def share(n: int, d: int) -> str:
        r = n / d
        for lo, hi, w in ((0.36, 0.44, "about two in five"), (0.30, 0.50, "fewer than half"), (0.70, 0.80, "three in four")):
            if lo <= r < hi:
                return w
        return f"{n}/{d}"

    put("dup_share", share(v["dup_models"], v["usable"]), "dup_models / usable, as a share")
    assert v["dial_strict"] / v["squares"] < 0.5
    put("strict_share", "fewer than half", "audit.json dial.strict.filled / 29 squares, asserted below one half")
    put("loose_share", share(v["dial_tenth"], v["squares"]), "audit.json dial.sweep['0.1'].filled / 29 squares")
    lo_, on_ = cf.sw_thresholds()
    put("sw_half", "below half" if lo_ / on_ < 0.5 else "NOT below half", "circuit_figures.sw_thresholds: lets go / commits")
    put("g_span_lc", word(v["g_auto"] + v["g_ho_n"] - v["g_both"]), "groups with behaviour-labelled models in both sets, in words")
    r31_share = round(5 * float(str(v["g_r31_follows"]).rstrip("%")) / 100)
    put("g_r31_follows_word", "two in five" if r31_share == 2 else str(v["g_r31_follows"]), "release 31 follows share, in fifths")
    over = v["ho_follows"] - v["ho_filed"] // 2
    put("ho_past_half", "one model past half" if over == 1 else f"{over} models past half", "holdout follows - floor(filed / 2)")
    return v, src


# ------------------------------------------------------------------ the facts


@dataclass
class Fact:
    section: str
    text: str  # a format string over values()
    keys: tuple[str, ...]


def F(section: str, text: str) -> Fact:
    return Fact(section, text, tuple(re.findall(r"{(\w+)", text)))


FACTS = [
    # masthead lead
    F("top", "census of {g_both} groups of published cell models, every switch has a loop that feeds itself"),
    F("top", "{nort}/{nort_total} found with no integral loop (top rows)"),
    F("top", "{rt}/{rt_total} found with one or more"),
    F("top", "{read_min} min read"),
    # 01
    F("close", "No exception in {g_auto} groups of published models (chapter 04)"),
    # 02, the model figures
    F("circuits", "On at {sw_on} going up, off at {sw_off} coming down."),
    F("models", "In the lac model of Figure 3, the push must fall {sw_half} the level that flipped it."),
    F("table", "{g_span_lc} span both sets, so together they make {g_both}."),
    F("table", "Its 2017 release holds {census} curated models"),
    F("table", "Another {ho_listed}, curated since, stayed sealed"),
    F("table", "{g_single} in the 2017 release and {g_ho_rings} newer ones"),
    F("hidden", "strictly, {strict_share} the squares of rows one to three fill; within a tenth, {loose_share} do."),
    F("atlas", "Six answers file {g_fp_filed} groups of models"),
    F("circuits", "In the model, {ck_delay} hours of delay make a {ck_period}-hour rhythm"),
    F("circuits", "which is {secant}"),
    F("circuits", "it needs {secant6}, has {rep_gain}"),
    F("circuits", "activity {ad_set} at set point"),
    # 03
    F(
        "table",
        "In {g_auto} groups with a readable behaviour every switch has a self-feeding loop and every clock a brake, and {g_ho_n} newer groups broke neither rule",
    ),
    F("table", "Five models of one fly clock land at four addresses and all of them tick"),
    F("top", "Ro{g_ro}({ro_models}) element number"),
    # Figure 8, the pipeline's steps (svg#pf) and their cards
    F("table", "{census} curated models"),
    F("table", "{usable} read as equations {excluded} unusable"),
    F("table", "{complete} every loop listed {not_listed} hit step limit"),
    F("table", "{small} one to three loops"),
    F("table", "{run_alone} run on their own {not_own} not on their own"),
    F("table", "{auto} behaviour labelled {unlabelled} no label"),
    F("table", "{ho_listed} curated since 2017"),
    F("table", "{ho_read} read as equations {ho_unusable} unusable"),
    F("table", "{ho_run_alone} run on their own {ho_not_own} not on their own"),
    F("table", "the table {g_small} ({small}) {g_ho_small} ({ho_small})"),
    F("table", "sign rules {g_auto} ({auto}) {g_ho_n} ({ho_n})"),
    F("table", "atlas {g_fp_filed} ({fp_filed}) {g_ho_filed} ({ho_filed})"),
    F("table", "address {g_ap_n} ({ap_n}) {g_hap_n} ({hap_n})"),
    F(
        "table",
        "{census} curated models. BioModels release 31, the curated models of June 2017, checked against its fingerprint.",
    ),
    F("table", "{usable} read as equations. {excluded} could not be used"),
    F("table", "Those {usable} fall into {g_usable} groups of related models"),
    F("table", "And {dup_share} files share a paper, equations or a named family"),
    F("table", "{complete} every loop listed. Read each arrow’s sign"),
    F("table", "{small} one to three loops. Kept these, and marked their running totals three ways"),
    F("table", "{run_alone} run on their own. Simulated each from twelve starting states, setting aside {forced} driven by an outside schedule."),
    F("table", "{auto} behaviour labelled. Labelled what each run did"),
    F("table", "Another {unlabelled} never settled."),
    F("table", "{ho_listed} curated since 2017. Listed and fetched"),
    F("table", "{ho_read} read as equations. Read with release 31’s pipeline"),
    F("table", "{ho_run_alone} run on their own. Ran each from twelve starting states"),
    F(
        "table",
        "Test: the table, {g_small} groups in release 31 and {g_ho_small} held out ({small} and {ho_small} models).",
    ),
    F("table", "Test: sign rules, {g_auto} groups in release 31 and {g_ho_n} held out ({auto} and {ho_n} models)."),
    F(
        "table",
        "Test: atlas, {g_fp_filed} groups in release 31 and {g_ho_filed} held out ({fp_filed} and {ho_filed} models).",
    ),
    F(
        "table",
        "Of {g_fp_read} groups with a readable answer, {g_fp_flat} hold a model that barely moved, {g_fp_flat_filed_word} of them beside a filed one.",
    ),
    F("table", "Test: address, {g_ap_n} groups in release 31 and {g_hap_n} held out ({ap_n} and {hap_n} models)."),
    F("table", "{unfinished} searches hit their step limit."),
    # 03, what a clean record is worth (PR #1)
    F("supplement", "So when all {g_auto} groups ({au_auto} models) stay inside both fences"),
    F(
        "supplement",
        "after {g_cl_tails_word} in a row you start to believe them, because luck manages that about once in {g_tails_odds} tries",
    ),
    F(
        "supplement",
        "Of the {g_auto}, {g_sw_without} have no self-feeding loop, and if loops meant nothing, luck would hand those {g_sw_without} just {g_sw_expected} switches between them, with none at all {g_sw_none}.",
    ),
    F(
        "supplement",
        "{g_cl_without} have no brake, and luck would make them tick {g_cl_expected} times; none did, at odds of {g_cl_odds}, about {g_cl_tails} tails in a row.",
    ),
    F(
        "supplement",
        "{sw_without} have no self-feeding loop, for {sw_expected} switches expected, and {cl_without} have no brake, which luck would make them tick {cl_expected} times, at odds of {cl_odds}, about {cl_tails} tails in a row.",
    ),
    F(
        "supplement",
        "{g_sw_with} of the {g_auto} groups carry a self-feeding loop and {g_sw_beh} switch, 1 in {g_sw_one_in}, while {g_cl_with} carry a brake and {g_cl_beh} tick, {g_cl_in_ten} in 10 (over every model, {sw_with} of the {au_auto} carry a self-feeding loop and {sw_beh} switch; {cl_with} carry a brake and {cl_beh} tick).",
    ),
    F(
        "supplement",
        "a self-feeding loop has {sw_recall} recall for switches and about {g_sw_prec} precision, and a brake has {cl_recall} recall for clocks and about {g_cl_prec}.",
    ),
    F(
        "supplement",
        "chapter 06’s atlas files each model by one answer and counts {g_fp_remembers} groups that remember and {g_fp_ticks} that tick ({fp_remembers} and {fp_ticks} models)",
    ),
    # 04
    F("hidden", "{rt_blank_word} of the {rt_total_word} running-total elements"),
    F("hidden", "and not read in any model by the census"),
    F("hidden", "These three the census did find, four models between them"),
    F("hidden", "rows one and two filled completely"),
    F(
        "hidden",
        "{robust} came back to within half a percent, {band} of them small circuits nobody had read as running totals",
    ),
    F("hidden", "A trace by hand split the four in half. {four_exact} come back exactly"),
    F("hidden", "Why would seventeen hide?"),
    F(
        "hidden",
        "Row three is the open question, since {loose_blank3} of its 16 stay blank even read loosely, and the {ho_listed} models curated since 2017 filled none of them",
    ),
    # 04, auditing the loose reading (PR #1)
    F("supplement", "Strictly, rows one to three hold {dial_strict}/{squares} elements."),
    F(
        "supplement",
        "Count every leak that reads as zero and the count reaches {dial_zero}, and still {dial_hundredth} with the dial at a hundredth; at a tenth, the cut used above, it is {dial_tenth}, and at one, {dial_one}.",
    ),
    F(
        "supplement",
        "Most of the new arrivals, {new_cells} of the {dial_added} elements that loosening adds, come in at zero leak",
    ),
    F(
        "supplement",
        "Those {new_cells} elements rest on {models_zero} models, {volt_word} of them membrane voltages in pancreatic and nerve cells, and {volt_alone} of the {new_cells} rest on voltages alone.",
    ),
    F("supplement", "{volt_all_osc}"),
    F("supplement", "all {readings_below} readings below one thin out smoothly toward zero"),
    F("supplement", "Off to one side sits a pile of {readings_zero} that read as zero"),
    # 05
    F("atlas", "oscillates {g_fp_ticks} ({fp_ticks}) {wire_ticks} {atlas_rules_hold} has negative feedback"),
    F(
        "atlas",
        "bistable {g_fp_remembers} ({fp_remembers}) {wire_remembers} {atlas_rules_hold} has positive feedback",
    ),
    F("atlas", "perfect adaptation {g_fp_returns_exactly} ({fp_returns_exactly}) {wire_returns_exactly}"),
    F("atlas", "partial adaptation {g_fp_returns_partly} ({fp_returns_partly}) {wire_returns_partly}"),
    F("atlas", "resonance {g_fp_rings} ({fp_rings}) {wire_rings}"),
    F("atlas", "graded response {g_fp_follows} ({fp_follows}) {wire_follows}"),
    F("atlas", "the ticks row alone holds {wire_ticks} loop addresses"),
    F("atlas", "lands in {tyson_row}"),
    F(
        "atlas",
        "its solver fails {yeast_min} minutes after the salt step, with Hog1 still {yeast_fold} times its starting level",
    ),
    F(
        "atlas",
        "Every newer model found a row, but half landed in graded response, against {g_r31_follows_word} in the 2017 release",
    ),
    # 05, other numbers a table could use (PR #1)
    F("supplement", "chapter 04 found that what a circuit does survives redrawing in {fams_does}/{fams} families"),
    F("supplement", "{fams_moved_word} family in {fams_word} did change what it does when redrawn"),
    F("supplement", "Deficiency could be computed today for the {rep_n} census models that have reactions."),
    # 07
    F("question", "2026This census reads {usable} published cell models"),
    F("question", "test{g_auto} groups ({auto} models); {g_ho_n} ({ho_n}) held out."),
    F(
        "question",
        "resultheldNo exception in {g_mem} switches and {g_clk} clocks ({mem} and {clk} models); {ho_cands} held-out candidates fell to a hand check",
    ),
    F("question", "test{g_single} single rings ({single} models); {g_ho_rings} ({ho_rings}) held out."),
    F(
        "question",
        "resultheld{g_single}/{g_single} ({single}/{single} models); {g_ho_rings}/{g_ho_rings} ({ho_rings}/{ho_rings}).",
    ),
    F("question", "surpriseA {miss_year} fly clock ticks below its floor"),
    F("question", "test{g_ap_n} groups ({ap_n} models); {g_hap_n} ({hap_n}) held out."),
    F(
        "question",
        "resultfailed{g_ap_address}% against the sign rules’ {g_ap_sign}% (models: {ap_address}% against {ap_sign}%); held out, {g_hap_address}% against {g_hap_sign}% ({hap_address}% against {hap_sign}%).",
    ),
    F("question", "test{small} small models; {ho_small} held out."),
    F("question", "Over half the new models land in graded response ({r31_follows} in release 31)"),
    F("question", "test{g_fp_filed} groups ({fp_filed} models); {g_ho_filed} ({ho_filed}) held out."),
    F(
        "question",
        "resultfailedModel by model, as the line was written, {ho_follows}/{ho_filed} follow: {ho_follows_pct}%. One per group, {g_ho_follows}/{g_ho_filed}: {g_ho_follows_pct}%.",
    ),
    F(
        "question",
        "that recount came after the result and {follows_still_fail} recounts still fail it (per lineage group, {lin_ho_follows} is {lin_half})",
    ),
    F("question", "fail lineRows other than {electrons}."),
    F("question", "testThe count; {toy_draws} toy circuits; {g_mixed} groups ({mixed_models} models)."),
    F("supplement", "lockThe {ho_listed} held-out models never reach the model."),
    F("supplement", "A model could read the {blind_n} follows traces blind"),
    F("question", "resultrejectedOrdering gives {ordered}."),
    F(
        "question",
        "surpriseAll {toy_clocks} toy clocks run the self-feeding loop fast; real models only lean that way, {g_transit} (models: {transit}).",
    ),
    F(
        "supplement",
        "{squares} squares and an element zero.A census of {usable} curated models from BioModels, one 2017 release",
    ),
    F("supplement", "In {g_auto} groups ({auto} models) every switch has a self-feeding loop and every clock a brake."),
    F("supplement", "{rt_blank}/{squares} squares blank"),
    # the essential-loops plan (Supplement F): the two numbers it starts from; its thresholds are hand notes below
    F("supplement", "where the raw address agrees in {fams_sits}/{fams}"),
    F("supplement", "Among the {fp_ticks} ticking models"),
    F("supplement", "Reduced addresses agree in {el_f1}/{el_f1_of} hand-picked families"),
    F("supplement", "and in {el_f3}/{el_f3_of} families found by the rule"),
    F("supplement", "{el_fly_big}-loop drawing does reduce to the square of its {el_fly_small}-loop drawing"),
    F("supplement", "agree as often as real ones (p = {el_rand_p})"),
    F("supplement", "held on {el_n} labelled models: {el_tick} reduced ticking models take {el_vals} addresses"),
    F("supplement", "calls held-out answers at {el_acc}% against {el_sign}% for the sign rules"),
    F("supplement", "the pool (release 31 and the {ho_listed} newer models)"),
    F(
        "supplement",
        "reduced addresses agree in {el_f1}/{el_f1_of} hand-picked families and {el_f3}/{el_f3_of} found by rule",
    ),
    F("supplement", "Five drawings of one fly clock land at four addresses"),
    F(
        "supplement",
        "six answers over {g_fp_filed} groups ({fp_filed} models), is the more plausible table; {g_fp_follows} sit in a catch-all row ({fp_follows} models)",
    ),
    F("question", "five models of one fly clock land at four addresses"),
    F("question", "in {g_auto} groups ({auto} models) every switch has a self-feeding loop"),
    F(
        "question",
        "in {g_ap_n} groups ({ap_n} models), and {g_hap_n} newer ones ({hap_n}), the square called the answer no better than the two sign rules",
    ),
    F("question", "{rt_blank} of the {rt_total} running-total squares are blank"),
    F("question", "{ho_listed} newer models filled none"),
    F("question", "keep their square in {fams_sits}/{fams} families"),
    F("question", "No blank squares: {g_fp_filed} groups ({fp_filed} models) fill six rows"),
    F("question", "which took half of {g_ho_filed} newer groups ({ho_filed} models)"),
    F("question", "Redrawn models keep what they do in {fams_does}/{fams} families"),
    F("question", "Redrawn models keep what they do in {fams_does}/{fams} families."),
    # 08 and the ledger
    F("line", "ordering the loops would make rows of {ordered}, not {electrons}"),
    F(
        "line",
        "In {toy_draws} random circuits with one self-feeding loop and one brake, all {toy_clocks} that tick run the self-feeding loop fast",
    ),
    F("line", "{g_transit} (models: {transit}), too close to rule out chance"),
    F("supplement", "two loops show {kinds2} kinds of behaviour against 9 elements, three loops {kinds3} against 16"),
    F("supplement", "one loop shows {kinds1} against its 4, or {coarse1} once behaviours are merged"),
    F(
        "supplement",
        "the same count ran on {ho_listed} newer models: {ho_kinds2} kinds against 9, {ho_kinds3} against 16",
    ),
    F("supplement", "as all {toy_clocks} toy clocks did"),
    F("supplement", "the census already holds {brake_fast_clocks} such models"),
    F("supplement", "remove the brakes of {dep_clocks} clocks"),
    F(
        "supplement",
        "It misses loops written as formulas ({no_arrows} models), and {unfinished} of its searches hit their step limit.",
    ),
    F("supplement", "all {close_patterns} arrow patterns checked"),
    F(
        "supplement",
        "no exception in {g_auto} groups of census models ({auto} models), nor in {g_ho_n} newer ones ({ho_n}), where {ho_cands_word} candidates fell to a hand check",
    ),
    F(
        "supplement",
        "One per group, the census agrees in {g_single}/{g_single} rings single as drawn ({single}/{single} models) and {g_rings_hit}/{g_rings} counting rings the filters leave ({rings_hit}/{rings}); no miss among {g_ho_rings} single rings in newer models ({ho_rings})",
    ),
    F(
        "supplement",
        "Redrawn models keep what they do in {fams_does}/{fams} families and their place in {fams_sits}/{fams}",
    ),
    F(
        "supplement",
        "{g_ap_address}% against {g_ap_sign}% in {g_ap_n} groups ({ap_address}% against {ap_sign}% in {ap_n} models), {g_hap_address}% against {g_hap_sign}% in {g_hap_n} newer groups ({hap_address}% against {hap_sign}% in {hap_n} models); {ho_listed} newer models",
    ),
    F("supplement", "The atlas: {g_fp_read}/{g_auto} groups read ({fp_read}/{fp_models} models)"),
    F("supplement", "up to {wire_max} wirings per answer"),
    F(
        "supplement",
        "of {g_ho_filed} newer groups filed, {g_ho_follows} land in the catch-all ({ho_follows}/{ho_filed} models, over half, so the fail line fell as written; per group it would pass, a recount made after the result; per lineage group, {lin_ho_follows})",
    ),
    F(
        "supplement",
        "{robust} returns within 0.5% that survive redrawn rates, {robust_exact} of them exact to one part in a million",
    ),
    F("supplement", "Of the {band} in rows one to three, traced by hand, 2 are exact"),
    F("supplement", "(all {toy_clocks} clocks)"),
    F(
        "supplement",
        "a strong check for clocks ({g_cl_expected} expected by chance among those with no brake, none seen; {cl_expected} over every model) and a weak one for switches ({g_sw_expected} expected; {sw_expected}); run backwards, {g_sw_beh}/{g_sw_with} self-feeding groups switch and {g_cl_beh}/{g_cl_with} with a brake tick (models: {sw_beh}/{sw_with} and {cl_beh}/{cl_with})",
    ),
    F(
        "supplement",
        "Against it: the loose reading’s fill at zero rests on {models_zero} models, {volt_half} of them oscillating voltages read at one moment",
    ),
    F("supplement", "{g_transit} (models: {transit}), not significant"),
    # supplements
    F("supplement", "{rep_species} molecules (three RNAs and three proteins) and {rep_reactions} reactions."),
    F("supplement", "It ticks from all {rep_ticks_all} starts."),
    F(
        "supplement",
        "Baudier, Fages and Soliman found no brake in {r24_nobrake} of models; this census finds none in {rep_nobrake}.",
    ),
    F(
        "supplement",
        "{le3}/{usable} have three loops or fewer; for {unfinished} the search stopped at its step limit.",
    ),
    F("supplement", "The only models inside them are the {dep_clocks} dashed clocks"),
    F(
        "supplement",
        "one loop gives {kinds1} kinds, two loops {kinds2} and three loops {kinds3}; merged into four behaviours, {coarse1}, {coarse2} and {coarse3}.",
    ),
    F("supplement", "The paired running-total reading finds six models with a total kept by two molecules"),
    F(
        "supplement",
        "{usable} models could be read this way. Of the other {excluded}, {delays} use built-in delays, {onoff} use on-off rules, {unset} have values the solver cannot set and {no_arrows} gave no arrows at the states read",
    ),
    F("supplement", "It gives {random2}/9 elements at two loops and {random3}/16 at three"),
    F("supplement", "{loops_counted}"),
    F("supplement", "It differs from c in {nu_differs} of the {small} small models."),
    F("supplement", "it differs from k in {kpf_differs} of the {small}."),
    F("supplement", "{pair_unchecked} candidates whose rate laws use conditional formulas could not be confirmed"),
    F("supplement", "yeast osmoregulation, has one (Schaber 2012) {schaber_loops}"),
    F("supplement", "yeast osmoadaptation, has one (Petelenz-Kurdziel 2013) {petelenz_loops}"),
    F("supplement", "set aside ({forced} models)"),
    F("supplement", "{run_alone} models run on their own; {unsettled} small models never settle under these rules."),
    F("supplement", "of which the models fill {types4_2} at two loops and {types4_3} at three"),
    F("supplement", "three types give 3, 6 and 10 elements, of which they fill {types3_2} and {types3_3}"),
    F("supplement", "moves {split_moved} models to another cell"),
    F("supplement", "This census: {rep_n} models with reactions"),
    F(
        "supplement",
        "No brake {r24_nobrake} {rep_nobrake} No self-feeding loop {r24_nopos} {rep_nopos} No self-feeding loop after the filters {r24_norefined} {rep_norefined}",
    ),
    F("supplement", "{erk_loops} loops survive the filters, all braking"),
    F(
        "supplement",
        "Of the {run_alone} models that run on their own, the {auto} that match a behaviour label were checked against both rules",
    ),
    F(
        "supplement",
        "They fall into {g_auto} groups of related models (one paper, one set of equations or one named family), and a count of evidence takes one model per group. No model breaks either rule: every one that holds two states has a self-feeding loop ({g_mem} groups; {mem} models) and every one that ticks has a brake ({g_clk} groups; {clk} models).",
    ),
    F(
        "supplement",
        "On the rings that are single before and after, the floor calls {g_single}/{g_single} counted one per group, all {single} of the {single} models",
    ),
    F(
        "supplement",
        "Gardner’s toggle has gain {toggle_tip} at its tipping point and {toggle_rest} at its two stable states.",
    ),
    F("supplement", "Counted one per group, {g_exact}/{g_settling} show one ({exact}/{settling} models)."),
    F(
        "supplement",
        "{robust} models are robust, from {g_robust} groups, {band} of them in rows one to three: {band_list}.",
    ),
]

# Known slips: a number that is right next to a label that is wrong. Each pattern must never match again.
SLIPS = [
    (
        "atlas",
        r"Of (the )?392 models that run on their own(?! and match a behaviour label)",
        "392 is the models that run on their own AND match a behaviour label (fingerprints.json scans 392); 432 run on their own (Supplement B, D, E)",
        "Of the 392 models that run on their own and match a behaviour label, 302 gave an answer that could be read.",
    ),
    (
        "atlas",
        r"built from every published model that runs on its own(?! and matches a behaviour label)",
        "the atlas pushes the 392 labelled models, not all 432 that run on their own",
        "The atlas, built from every published model that runs on its own and matches a behaviour label:",
    ),
]

# Numbers on the page that the checker does not recompute, with where each comes from.
TRACED_ELSEWHERE = [
    (
        "top, the hook table's tiles",
        "element counts per square (Sw 45, Tk 22, Me 14, Ro 39, Cp 9, Mm 4, Wm 9, Mx 20, Ps 9, Ro∫ 2, Ro∫² 1, Mx∫ 1)",
        "build_post.fig_table from tables_traj.json rows.essay.cells; folded by fold_census.py (gen:ptable)",
    ),
    (
        "table, Figure 8 explorer",
        "per-model rows of the search box",
        "build_post.build from r31_structure_traj.jsonl and r31_dynamics.jsonl (gen:data)",
    ),
    ("hidden, Figure 10", "the blank band grids", "circuit_figures.fig_band from tables_traj.json (gen:band)"),
    (
        "circuits, Figures 2 to 4",
        "readouts lactose in 2.32, LacY 4.65, PER:CRY 0.05, methyl 2.0; sliders 0.50, 9.0 h, 5.0",
        "circuit_figures.fig_switch / fig_clock / fig_adapter (model run or settings SW, CK, AD; PER:CRY 0.05 and methyl 2.0 are literals at circuit_figures.py fig_clock, fig_adapter)",
    ),
    (
        "supplement, Figure S12",
        "answer key: five of seven",
        "build_post.fig_answer_key from r31_structure_traj.jsonl (TEXTBOOK)",
    ),
    (
        "supplement C",
        "the fly clock's loop counts (one, two, two each, 14)",
        "build_post.build fly_txt from r31_structure_traj.jsonl (asserted)",
    ),
    (
        "supplement C",
        "the 10 dashed clocks: seven calcium, two sugar-burning, one enzyme",
        "build_post.DEPLETION_KIND, asserted against tables_traj.json",
    ),
    (
        "supplement D",
        "running-total check table: Tyson 1991 2, Tyson 2003 0, Bray thousands",
        "build_post.build ctl_rows from tables_traj.json controls",
    ),
    (
        "supplement D",
        "settings: h 0.1%, 1e-13, t = 0, 1, 10, 100, 1000, 1e-6, x1000, rank 1e-4, ratio 12, 1e-9, CVODE 1e-8 / 1e-12, horizons, thresholds",
        "constants in analysis/loops.py, integrators.py, dynamics.py; quoted in build_post.py prose",
    ),
    (
        "supplement D",
        "5,000,000 steps, 20,000 loops, 300,000 arcs; solver work budgets; 6-hour safety net",
        "loops.py and elim.py budgets; WORK_BUDGET in dynamics.py, truth_tests.py, fingerprints.py, robust_return.py; "
        "budget.SAFETY_NET_S",
    ),
    (
        "supplement D",
        "SHA-256 b6fba03e…0532; Python 3.9.6 and package versions",
        "analysis/get_biomodels.sh SHA; requirements.txt",
    ),
    (
        "supplement D",
        "about two hours with 8 jobs on a 10-core laptop",
        "build_post.build runtime literal; measured runs in README (Reproduce)",
    ),
    (
        "supplement E",
        "gain table, families table, the three single-after-filter rings",
        "fold_census.truth_supp from truth_tests.json (gen:truth)",
    ),
    (
        "supplement B",
        "42/106 rate-rule models, 179 to 175",
        "history: the audit of the first full run (git log), not recomputed",
    ),
    ("line, ledger", "73 scored squares of 75", "counts of Figure 14's own squares"),
]


PAGE_TEXT = [""]  # the page's HTML, set in main() for values that read the page itself


def fill(fact: Fact, v: dict[str, object]) -> str:
    return fact.text.format(**{k: v[k] for k in fact.keys})


def page_says(expected: str, text: str) -> str:
    """The page's version of a phrase whose numbers differ: the phrase with each number made a wildcard."""
    pattern = re.escape(expected)
    pattern = re.sub(r"\d[\d,.]*", r"[\\w,.%]+?", pattern)
    m = re.search(pattern, text)
    return m.group(0) if m else "phrase not found"


SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z“(])")
CITE = re.compile(r"\[[\d,–\s]+\]")
NOISE = re.compile(
    r"\[[\d,–\s]+\]|Figure S?\d+|chapters? \d+(?: to \d+)?|Supplement [A-E]|\b0[1-9](?=[a-z\s]|$)|\b1[0-3](?=[a-z])|ref(?:erence)?s? \d+|p53|Hog1|release 31|\bk = \d|elements? \d+(?:, \d+)*(?: and \d+)?"
)
NUMBER = re.compile(r"\d")

# Sentences with a number that is neither computed nor cited in the same paragraph, each read by hand.
HAND = {
    "slightly worse on the 2017 models, far worse on the newer batch": "the address test's grouped accuracies, pinned as facts in Figure 13's row 3 (address against sign rules, release 31 and held out)",
    "any two counts that each run from 0 to n": "arithmetic: (n + 1)^2 pairs of counts in 0..n",
    "1999 model has two, one of each kind": "r31_structure_traj.jsonl through build_post.build fly_txt (asserted there; Supplement C states the same five models: one loop, two (+ −), two (− −) twice, 14)",
    "a pulse of height 0.2 needs a little over four hours": "arithmetic on gen:hypo: dose = 0.2 × T passes circuit_figures.sw_thresholds()[1] = 0.80 at T = 4 h, and at twice the height in half the time; check_hypo asserts equal doses flip alike",
    "the three rows fill 2/4, 5/9 and 5/16": "gen:band (circuit_figures.py from the census tables): filled squares per row under the strict reading",
    "they fill 4/4, 9/9 and 9/16": "gen:band (circuit_figures.py from the census tables): filled squares per row under the loose reading, within a tenth",
    "more than 3,500 tested links": "cited [157] in the same sentence (abstract read 2026-11-29: more than 3,500 potential connections for 30 genes)",
    "left to right1proved": "label: Figure 13's evidence key, its four steps numbered 1 to 4",
    "from its first idea to 2026": "date: the timeline of Figure S4 ends in the year of writing",
    "Mendeleev left blank squares": "history: Mendeleev 1869 and gallium 1875, cited [38] in the next sentence",
    "density about 6": "history: eka-aluminium density 6.0, gallium 4.7 then 5.9 (HANDOFF, LibreTexts and Wikipedia, secondary)",
    "Gallium's discoverer weighed it": "history: as above",
    "Guessed by René Thomas in 1981": "history: the rule box cites [4, 58, 59] and [3] in the next sentences",
    "Primo Levi named all 21 chapters": "history: Levi's The Periodic Table has 21 element chapters (HANDOFF, Wikipedia and EBSCO, secondary)",
    "One loop gives 2 × 2 = 4 elements": "definition: (n + 1)^2 elements in row n",
    "row sizes, 4, 9 and 16": "definition and arithmetic: (n + 1)^2 = sum of 2l + 1",
    "layers of 1, 3, 5 and 7": "arithmetic",
    "4, 9 and 16 elements": "definition",
    "hold 4, 9 and 16 squares": "definition: (n + 1)^2 squares in the row of n loops",
    "the rows grow to 4, 10 and 20": "arithmetic: multisets of n loops from four loop types (Supplement D)",
    "The one miss is a 1995 fly clock": "fact: Goldbeter 1995, the gain table's miss (gen:truth)",
    "A p53 model totals all of its Mdm2": "trace_four.json BIOMD0000000159 (the total found by hand)",
    "up 20% and hold": "setting: fingerprints.json settings.step 0.2",
    "raised by 20%": "setting: truth_tests.json settings.step 0.2",
    "follow it 12%": "slider readout (Figure S6)",
    "release 31 from 2017": "BioModels release 31, 26 June 2017 (get_biomodels.sh)",
    "73 scored squares of 75": "count of Figure 14's squares",
    "every source opened on 10 November 2026": "date of the reading (HANDOFF section 4, the question chapter)",
    "Every row was opened on 10 November 2026": "date of the reading",
    "secant condition": "theorem statement, cited in Supplement E [70, 71]",
    "(n+1)² elements": "definition",
    "every 9 to 11 years": "cited in Figure S3's caption [76]",
    "in element 3": "definition: element 3 is Ad",
    "Atom2Vec recovered": "cited [118] in chapter 07",
    "p53 restoration reversed": "cited [18, 19] in chapter 06",
    "p53 pulses, slower amyloid": "cited [63 to 66, 147, 148] in chapter 06",
    "a tenth of a percent": "setting: loops.py central difference h = 1e-3 x",
    "st > 0": "code line (loops.py)",
    "spread_starts": "code line (dynamics.py)",
    "a0_tr + a_tr": "rate law of BIOMD0000000012",
    "must agree in at least 2/3": "fail line: a threshold fixed in the essential-loops plan before any run, not a result",
    "42/106 rate-rule models": "history: the first full run's audit, not recomputed (git log of analysis/loops.py)",
    "(6/16)": "tables_traj.json rows[3].distinct_autonomous_behaviours = 6",
    "One loop shows more than its 4": "tables_traj.json rows[1]: 6 kinds, 4 coarse",
    "Goldbeter’s 1995 model has one loop": "build_post.build fly_txt from r31_structure_traj.jsonl (asserted)",
    "could be read this way": "fact: usable 613 (see Supplement D row)",
    "Of the other 27": "fact: see Supplement D row",
    "10−13": "setting: loops.py",
    "t = 0, 1, 10, 100 and 1000": "setting: loops.py sign states",
    "10−6 of the median": "setting: loops.py",
    "to t = 1000": "setting: loops.py random states",
    "pTN = 0": "definition",
    "5,000,000 steps": "setting: loops.py step budget",
    "scores exactly 1": "definition: first-order decay",
    "10−4 of the largest": "setting: integrators.py",
    "has one (Tyson 1991)": "control label (build_post.build ctl_rows)",
    "has none (Tyson 2003)": "control label",
    "has none (Bray 1995)": "control label",
    "has none (Bray 1993)": "control label",
    "ten times the largest": "setting: dynamics.py",
    "horizons of 102": "setting: dynamics.py horizons 1e2 to 1e5, 2001 samples",
    "10−5 of its level": "setting: dynamics.py",
    "10−3 of it": "setting: dynamics.py",
    "relative swing above 10−3": "setting: dynamics.py",
    "more than 1% apart": "setting: dynamics.py",
    "106 times its starting": "setting: dynamics.py",
    "row ν has (ν + 1)2": "definition",
    "layers of 2l + 1": "definition",
    "Table 1: 506 models": "cited [24], asserted in build_post.build (r24 models == 506)",
    "160/506": "cited [24]",
    "193 MB, SHA-256": "get_biomodels.sh SHA; size from data/r31.tar.bz2 (see the 193 MB fact)",
    "Python 3.9.6": "requirements.txt and the run's interpreter",
    "per model; elimination capped": "settings: loops.py and elim.py budgets",
    "counted in derivative evaluations": "settings: WORK_BUDGET in dynamics.py, truth_tests.py, fingerprints.py and "
    "robust_return.py; budget.SAFETY_NET_S",
    "OMP_NUM_THREADS=1": "setting: run_all.sh",
    "about two hours with 8 jobs": "runtime: see README Reproduce for measured runs",
    "with five loops before filtering": "r31_structure_traj.jsonl McClean2007 defs.thomas.c (literal in fold_census.truth_supp)",
    "Tyson 1991 cell cycle, 6 and 2 variables": "family label (truth_tests.json families)",
    "Borghans 1997 calcium": "family label",
    "Singh 2006 TCA": "family label",
    "2 are exact": "trace_four.json (see the ledger fact)",
    "BioModels release 31 (26 June 2017)": "get_biomodels.sh",
    "November 2026": "masthead date",
    "p is 0.05 or more, the lead over the sign rules is under 5 points": "fail line frozen 2026-11-16 in analysis/address_predicts.py (PROTOCOL; fails keys a_p_at_least_0.05, b_lead_over_sign_under_5_points)",
    "double to 2n²": "arithmetic: chemistry's rows 2, 8, 18, 32",
    "Every fail line was written before the held-out models": "process: fail lines frozen 2026-11-16 in proto/tests.html and the docstrings of holdout_score.py and address_predicts.py, before the hold-out census ran (proto/PROGRESS.md)",
    "release 31only after 01 and 02": "stage label of the search plan (Figure S5)",
    "fragment 103": "the epigraph: Heraclitus, fragment B103 (HANDOFF voice pass, translations)",
    "CC0": "licence of the open-data source (its own terms page, linked in the table)",
    "CC BY 4.0": "licence of the open-data source",
    "GSE92742": "GEO accession of the open-data source",
    "crystals230 space groups": "row label of Figure 14; cited [93] in its cards",
}


def classify(sentence: str, block: Block, expected: list[str], row_cites: set[int]) -> str:
    """fact, generated, cited, label, a hand note, or unclassified."""
    if any(
        e in sentence or sentence in e or (len(sentence) > 40 and sentence[:40] in e) or e[:40] in sentence
        for e in expected
    ):
        return "fact"
    note = next((n for k, n in HAND.items() if k in sentence), None)
    if note:
        return "read by hand: " + note
    if block.gen:
        return f"generated ({block.gen})"
    if block.label:
        return "label"
    if CITE.search(sentence) or CITE.search(block.text):
        return "cited"
    if block.row in row_cites:
        return "cited (same table row)"
    return "unclassified"


def inventory(blocks: list[Block], expected: list[str]) -> list[tuple[str, str, str]]:
    """Every sentence with a number, outside the references, as (section/kind, class, sentence)."""
    row_cites = {b.row for b in blocks if b.row and CITE.search(b.text)}
    out = []
    for b in blocks:
        if b.section == "refs":
            continue
        for s in SENT.split(b.text):
            if NUMBER.search(NOISE.sub("", s)):
                out.append((f"{b.section}/{b.kind}", classify(s, b, expected, row_cites), s))
    return out


def read_budget_rows(read_min: int) -> list[str]:
    """One trace row per read budget: words, minutes, target and how far off; the first must equal the masthead."""
    import read_budgets

    names = ("main read, folds closed", "chapters, folds open", "all, supplement open")
    rows = []
    for k, ((words, mins), name, target) in enumerate(
        zip(read_budgets.tiers(PAGE_TEXT[0]), names, read_budgets.TARGETS)
    ):
        off = "within" if mins <= target else f"{mins - target} min over"
        agrees = "" if k else (f"yes, {read_min} min" if mins == read_min else f"**NO** masthead {read_min} min")
        rows.append(f"| {name} | {words:,} | {mins} | {target} | {off} | {agrees} |")
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--page", type=pathlib.Path, default=ROOT / "every-line-is-a-loop.html")
    ap.add_argument("--out", type=pathlib.Path, default=RESULTS / "fact_trace.md")
    args = ap.parse_args()
    PAGE_TEXT[0] = args.page.read_text(encoding="utf-8")
    blocks = page_blocks(args.page)
    section_text: dict[str, str] = {}
    for b in blocks:
        section_text[b.section] = section_text.get(b.section, "") + " " + b.text
    v, src = values()

    rows, bad, expected = [], 0, []
    for fact in FACTS:
        text = fill(fact, v)
        expected.append(text)
        hay = section_text.get(fact.section, "")
        ok = text in hay
        kind = next((b.kind for b in blocks if b.section == fact.section and text[:30] in b.text), "?")
        sources = "; ".join(dict.fromkeys(src[k] for k in fact.keys)) or "words on the page (no computed value)"
        note = "" if ok else f"page says: “{page_says(text, hay)}”"
        bad += not ok
        rows.append(
            f"| {text.replace('|', '/')} | {fact.section}/{kind} | {sources.replace('|', '/')} | {'yes' if ok else '**NO** ' + note} |"
        )

    slips = []
    for section, pattern, why, fix in SLIPS:
        if re.search(pattern, section_text.get(section, "")):
            bad += 1
            slips.append(f"| {section} | “{pattern}” | {why} | {fix} |")

    budgets = read_budget_rows(v["read_min"])
    bad += sum(1 for r in budgets if "**NO**" in r)

    inv = inventory(blocks, expected)
    counts = Counter(c.split(":")[0].split(" (")[0] for _, c, _ in inv)
    lines = [
        "# Fact trace: every-line-is-a-loop.html",
        "",
        f"Generated by `tools/check_facts.py` from `{args.page.name}` and `results/`. {len(FACTS)} facts, {len(FACTS) - (bad - len(slips))} match; {len(slips)} known slips present.",
        "",
        "## Facts computed from results",
        "",
        "| the page should say | where (section/kind) | source | match |",
        "|---|---|---|---|",
        *rows,
        "",
        "## Known slips (a right number with a wrong label)",
        "",
        "| where | pattern | why it is wrong | fix |",
        "|---|---|---|---|",
        *(slips or ["| none | | | |"]),
        "",
        "## Read time",
        "",
        "Counted by `analysis/read_budgets.py` (fold_census.count_words at fold_census.WPM words a minute), the three "
        "budgets Kat set: the main read with folds closed, the chapters with folds open, and everything but the "
        "references. Over a target is reported here, not failed; the masthead must show the first.",
        "",
        "| read | words | minutes | target | against target | masthead agrees |",
        "|---|---|---|---|---|---|",
        *budgets,
        "",
        "## Numbers traced to code, not recomputed here",
        "",
        "| where | numbers | source |",
        "|---|---|---|",
        *(f"| {a} | {b} | {c} |" for a, b, c in TRACED_ELSEWHERE),
        "",
        "## Every sentence with a number, outside the references",
        "",
        "Classes: " + ", ".join(f"{n} {c}" for c, n in counts.most_common()) + ".",
        "",
        "fact: one of the facts above. read by hand: the note says where the number comes from. generated: written by the named gen: block from results (build_post.py, fold_census.py, circuit_figures.py), each with its own asserts. label: a heading, control or readout. cited: the paragraph carries a reference marker; checked against its source when it was cited (HANDOFF.md section 5), not reopened here. unclassified: none of these; each is a gap to close.",
        "",
        "| where | class | sentence |",
        "|---|---|---|",
        *(f"| {w} | {c} | {s.replace('|', '/')} |" for w, c, s in inv),
        "",
    ]
    args.out.write_text("\n".join(lines), encoding="utf-8")
    print(
        f"{len(FACTS)} facts, {bad - len(slips)} missing; {len(slips)} known slips; {counts['unclassified']} unclassified sentences -> {args.out}"
    )
    for r in rows:
        if "**NO**" in r:
            print(r)
    for s in slips:
        print(s)
    for r in budgets:
        print(r)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
