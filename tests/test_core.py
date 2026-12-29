"""Boundary validation and small exhaustive checks on the portable solver."""

from itertools import combinations, product

import pytest

from zarisql.core import Domain, Gap, Grid, Padding, Residual, solve

D = Domain("delta", -2, 2, scale=1)
R = ("row", 0)
A, B, C = (0, 0), (0, 2), (0, 5)
X = Gap.ERASED


@pytest.mark.parametrize(
    "args",
    [
        ("", 0, 1),
        ("x", 2, -1),
        ("x", False, 0),
        ("x", 0, 1.0),
        ("x", 0, 1, -1),
        ("x", 0, 1, True),
    ],
)
def test_invalid_domains(args):
    with pytest.raises(ValueError):
        Domain(*args)


@pytest.mark.parametrize(
    "grid",
    [
        Grid(D, {(True, 1): X}, {}),
        Grid(D, {(-1, 0): 0}, {}),
        Grid(D, {(0,): None}, {}),
        Grid(D, {A: True}, {}),
        Grid(D, {A: -3}, {}),
        Grid(D, {A: 0.0}, {}),
        Grid(D, {A: "erased"}, {}),
        Grid(D, {A: Padding.STRUCTURAL}, {R: (0, 0)}),
        Grid(D, {A: X}, {("month", 0): (0, 1)}),
        Grid(D, {A: X}, {("column", False): (0, 1)}),
        Grid(D, {A: X}, {R: (0,)}),
        Grid(D, {A: X}, {}, "W2"),
        Grid(D, {A: X}, {R: (0, 0)}, "basic", {R: (0, 0)}),
        Grid(D, {A: X}, {}, "W1", {R: (0, 0)}),
    ],
)
def test_invalid_evidence_is_rejected_before_deduction(grid):
    with pytest.raises(ValueError):
        solve(grid)


@pytest.mark.parametrize("axis", ["row", "column"])
def test_exhaustive_w1_signed_sparse_positions_and_every_mask(axis):
    # A zero weight is legal. The validity equation still separates 0 from null.
    points = [A, B, C] if axis == "row" else [(0, 0), (2, 0), (5, 0)]
    key = (axis, 0)
    for values in product((None, -2, 0, 2), repeat=3):
        observed = [
            (i, n) for i, n in zip((0, 2, 5), values, strict=True) if n is not None
        ]
        ordinary = (sum(n for _, n in observed), len(observed))
        weights = (sum(i * n for i, n in observed), sum(i for i, _ in observed))
        for size in range(4):
            for mask in combinations(points, size):
                cells = {
                    p: X if p in mask else n
                    for p, n in zip(points, values, strict=True)
                }
                result = solve(Grid(D, cells, {key: ordinary}, "W1", {key: weights}))
                for p, n in zip(points, values, strict=True):
                    f = result[p]
                    if size > 2:
                        assert f.state == "unresolved" and f.source_null is None
                    else:
                        assert f.state == ("recovered" if p in mask else "direct")
                        assert f.value == n and f.source_null is (n is None)


@pytest.mark.parametrize(
    ("cells", "ordinary", "weights"),
    [
        ({B: 1}, (1, 1), (0, 2)),  # no holes
        ({B: X}, (1, 1), (3, 2)),  # singleton
        ({B: X}, (0, 0), (0, True)),
        ({B: X, C: X}, (1, 2), (3, 7)),  # fractional amount
        ({B: X, C: X}, (1, 1), (5, 4)),  # fractional validity
        ({A: X, B: X, C: X}, (2, 2), (14, 8)),  # impossible validity
    ],
)
def test_bad_w1_never_falls_back_to_an_ordinary_answer(cells, ordinary, weights):
    results = solve(Grid(D, cells, {R: ordinary}, "W1", {R: weights}))
    for point, f in results.items():
        assert f.state == "inconsistent" and f.source_null is None
        assert f.value == cells[point] and f.controls == (R,) and f.reason


def test_failed_check_blocks_weighted_pair_and_padding_has_no_weight():
    grid = Grid(
        D, {A: Padding.STRUCTURAL, B: Gap.DAMAGED, C: X}, {R: (1, 1)}, "W1", {R: (2, 2)}
    )
    findings = solve(grid)
    assert list(findings) == [B, C]
    assert all(f.state == "unresolved" for f in findings.values())
    assert findings[B].trace == (Residual(R, (1, 1), (2, 2)),)


def test_conflicting_singleton_and_weighted_pair_withdraw_both_proposals():
    controls = {R: (1, 1), ("column", 2): (1, 1)}
    grid = Grid(D, {B: X, C: X}, controls, "W1", {R: (5, 5)})
    result = solve(grid)
    assert all(f.state == "inconsistent" and f.value is X for f in result.values())
    assert result[B].trace == (
        Residual(("column", 2), (1, 1)),
        Residual(R, (1, 1), (5, 5)),
    )


def test_w1_checks_stalled_groups_without_claiming_a_repair():
    cells = {A: X, B: X, C: X}
    # A singleton count cannot place one value at non-member position 3.
    # Two values at their common upper bound must also match that moment.
    for ordinary, weight in [((1, 1), (3, 3)), ((4, 2), (0, 7))]:
        results = solve(Grid(D, cells, {R: ordinary}, "W1", {R: weight}))
        assert all(f.state == "inconsistent" for f in results.values())


def test_late_conflict_preserves_the_weighted_deduction_that_closed_a_column():
    # W1 gives 1 and null on row 0. Row 1 gives 1. Column 2 allows only 1 in total.
    controls = {R: (1, 1), ("row", 1): (1, 1), ("column", 2): (1, 2)}
    grid = Grid(D, {B: X, C: X, (1, 2): X}, controls, "W1", {R: (2, 2)})
    for f in solve(grid).values():
        assert f.state == "inconsistent" and f.value is X and f.source_null is None
        assert f.trace == (
            Residual(("column", 2), (-1, 0)),
            Residual(R, (1, 1), (2, 2)),
            Residual(("row", 1), (1, 1)),
        )


def test_stalled_component_conflict_includes_the_control_used_before_stalling():
    # Removing the 2 proved by column 5 leaves rows summing to -1 and columns to 0.
    cells = dict.fromkeys([A, B, C, (1, 0), (1, 2)], X)
    controls = {
        R: (1, 3),
        ("row", 1): (0, 2),
        ("column", 0): (0, 2),
        ("column", 2): (0, 2),
        ("column", 5): (2, 1),
    }
    for f in solve(Grid(D, cells, controls)).values():
        assert f.state == "inconsistent" and f.value is X
        assert f.controls == tuple(sorted(controls))
        assert tuple(t.group for t in f.trace) == f.controls
        assert Residual(("column", 5), (2, 1)) in f.trace
        assert Residual(R, (-1, 2)) in f.trace
