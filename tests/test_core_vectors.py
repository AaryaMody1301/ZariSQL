"""Port these same small JSON cases to an independent browser implementation."""

import json
from copy import deepcopy
from pathlib import Path

from zarisql.core import Domain, Gap, Grid, Padding, solve

VECTORS = Path(__file__).parent / "vectors"


def run(case, reverse):
    def controls(key):
        return {(axis, n): (s, c) for axis, n, s, c in case.get(key, [])[::reverse]}

    marks = {v.value: v for v in (*Gap, *Padding)}
    grid = Grid(
        Domain(**case["domain"]),
        {(r, c): marks.get(v, v) for r, c, v in case["cells"][::reverse]},
        controls("controls"),
        case["version"],
        controls("weighted"),
    )
    original = deepcopy(grid)
    actual = solve(grid)
    assert original == grid
    return [
        [
            r,
            c,
            f.state,
            f.value.value if isinstance(f.value, Gap) else f.value,
            f.source_null,
            f.step,
            f.controls,
            [[*t.group, *t.ordinary, *(t.weighted or ())] for t in f.trace],
            f.reason,
        ]
        for (r, c), f in actual.items()
    ]


def test_portable_vectors_and_permutation_invariance():
    inputs = json.loads((VECTORS / "inputs.json").read_text())
    assert inputs["format"] == "zarisql-grid-v1"
    runs = [
        {k: run(case, order) for k, case in inputs["cases"].items()}
        for order in (1, -1)
    ]
    expected = json.loads((VECTORS / "expected.json").read_text())
    assert expected["format"] == "zarisql-results-v1"
    # Serialized comparison distinguishes the JSON scalars false, 0 and null.
    for results in runs:
        assert json.dumps(results, sort_keys=True) == json.dumps(
            expected["cases"], sort_keys=True
        )
