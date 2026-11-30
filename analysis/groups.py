"""Groups of related models: one paper, one set of equations, a version in the name or a hand-named family.

Reads   results/data_audit.json (models[].group, written by analysis/data_audit.py).
Used by build_post.py, circuit_figures.py, fold_census.py and tools/check_facts.py, so every grouped count on the page
is computed from one set of labels. data_audit.py imports members() and one_per_group() and writes the labels.

A count that stands for independent evidence (a rate, a share, a test, the n behind "no exception") is taken one model
per publication group, the lowest BioModels id of each. A count that only needs one case (a square is filled, a rule has
an exception, one system lands at several addresses) keeps every model.
"""

from __future__ import annotations

import collections
import functools
import json
import pathlib
from collections.abc import Iterable

ROOT = pathlib.Path(__file__).resolve().parent.parent
AUDIT = ROOT / 'results' / 'data_audit.json'
LEVEL = 'publication'  # the page's grouping; 'lineage' adds declared derivation


def members(label: dict[str, str], scope: Iterable[str]) -> dict[str, list[str]]:
    """Group id -> its models inside the scope, sorted."""
    out: dict[str, list[str]] = collections.defaultdict(list)
    for m in sorted(scope):
        out[label[m]].append(m)
    return dict(out)


def one_per_group(label: dict[str, str], scope: Iterable[str]) -> list[str]:
    """The lowest model id of each group inside the scope."""
    return sorted(v[0] for v in members(label, scope).values())


@functools.cache
def labels(level: str = LEVEL) -> dict[str, str]:
    """Model id -> group id (the lowest id in its group), for every model of both sets."""
    models = json.loads(AUDIT.read_text())['models']
    assert all('group' in r for r in models.values()), 'rerun analysis/data_audit.py: models[].group is missing'
    return {m: r['group'][level] for m, r in models.items()}


def mid(model: str | int) -> str:
    """A BioModels id from its number or short form: 12 -> BIOMD0000000012."""
    s = str(model)
    return s if s.startswith('BIOMD') else f'BIOMD{int(s):010d}'


def firsts(models: Iterable[str | int], level: str = LEVEL) -> list[str]:
    """One model per group: the lowest id of each group among the models given."""
    return one_per_group(labels(level), [mid(m) for m in models])


def count(models: Iterable[str | int], level: str = LEVEL) -> int:
    """How many groups the models given fall into."""
    return len(firsts(models, level))
