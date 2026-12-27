"""Algebra tests on plain integer cells. These cases need no calendar or PNG."""

from itertools import product

import pytest

from zarisql.recovery import Finding, Gap, recover

X = Gap.ERASED
R1, R2 = ("row", 1), ("row", 2)
C1, C2 = ("column", 1), ("column", 2)
A, B, C, D = (1, 1), (1, 2), (2, 1), (2, 2)
LIMITS = (-10, 10)


@pytest.mark.parametrize("missing", [None, 0, -10, 10, 6])
def test_count_and_sum_residuals_distinguish_value_zero_and_null(missing):
    cells = {A: X, B: None, C: -2, D: 0}
    saved = cells.copy()
    n = int(missing is not None)
    total = 0 if missing is None else missing
    result = recover(cells, {R1: (total, n), C1: (total - 2, n + 1)}, LIMITS)
    assert result[A].state == "recovered"
    assert result[A].value == missing
    assert set(result[A].controls) == {R1, C1}
    assert result[B] == Finding("direct", None)
    assert result[C] == Finding("direct", -2)
    assert result[D] == Finding("direct", 0)
    assert cells == saved


def test_chain_requires_three_rounds_and_traces_earlier_support():
    # C1 gives A, R1 then gives B, and C2 finally gives D.
    result = recover(
        {A: X, B: X, C: -1, D: X}, {R1: (4, 2), C1: (-1, 2), C2: (4, 1)}, LIMITS
    )
    assert [result[key].value for key in (A, B, D)] == [0, 4, None]
    assert [result[key].step for key in (A, B, D)] == [1, 2, 3]
    assert set(result[D].controls) == {C1, R1, C2}


def test_missing_controls_never_imply_zero_or_null():
    result = recover({A: X, B: X, C: None}, {C1: (0, 1)}, LIMITS)
    assert result[A].value == 0
    assert result[A].controls == (C1,)
    assert result[B].state == "unresolved"
    assert result[B].value is X
    assert result[B].controls == ()


def test_failed_check_is_an_obstacle_not_an_erasure_or_a_known_null():
    result = recover({A: Gap.DAMAGED, B: X}, {R1: (5, 2), C1: (3, 1)}, LIMITS)
    assert result[A].value is Gap.DAMAGED
    assert result[B].value is X
    assert {f.state for f in result.values()} == {"unresolved"}


@pytest.mark.parametrize(
    "pair", [(5, 0), (0, -1), (11, 1), (-11, 1), (0, 2), (True, 1), (1, True)]
)
def test_impossible_singleton_or_malformed_control_suppresses_recovery(pair):
    result = recover({A: X}, {R1: pair}, LIMITS)
    assert result[A].state == "inconsistent"
    assert R1 in result[A].controls
    assert result[A].value is X


@pytest.mark.parametrize("other", [(0, 0), (3, 1)])
def test_controls_must_agree_on_both_nullness_and_value(other):
    result = recover({A: X}, {R1: (0, 1), C1: other}, LIMITS)
    assert result[A].state == "inconsistent"
    assert result[A].value is X
    assert set(result[A].controls) == {C1, R1}


def test_late_contradiction_rolls_back_provisional_repairs():
    result = recover(
        {A: X, B: X, C: 0, D: X},
        {C1: (4, 2), R1: (9, 2), R2: (2, 2), C2: (6, 2)},
        LIMITS,
    )
    for key in (A, B, D):
        assert result[key].state == "inconsistent" and result[key].value is X
        assert result[key].controls
    assert result[C] == Finding("direct", 0)


def test_contradictions_are_checked_even_without_singletons():
    assert recover({A: 2}, {R1: (2, 0)}, LIMITS)[A].state == "inconsistent"
    assert recover({A: X, B: X}, {R1: (11, 1)}, LIMITS)[A].state == "inconsistent"
    controls = {R1: (4, 2), R2: (4, 2), C1: (3, 2), C2: (3, 2)}
    assert all(
        f.state == "inconsistent"
        for f in recover(dict.fromkeys([A, B, C, D], X), controls, LIMITS).values()
    )


def test_stalled_rectangle_is_unresolved_even_if_bounds_would_force_an_answer():
    for total in (4, 20):
        controls = dict.fromkeys([R1, R2, C1, C2], (total, 2))
        result = recover(dict.fromkeys([A, B, C, D], X), controls, LIMITS)
        assert all(f.state == "unresolved" and f.value is X for f in result.values())


def test_four_holes_in_different_columns_are_addressable():
    points = [(1, 1), (1, 2), (2, 3), (2, 4)]
    controls = {("column", col): (col, 1) for _, col in points}
    result = recover(dict.fromkeys(points, X), controls, LIMITS)
    assert [result[p].value for p in points] == [1, 2, 3, 4]


def test_small_grid_repairs_are_sound_against_every_matching_completion():
    # Enumerate all possible answers over a tiny signed domain with nulls.
    groups = {R1: (A, B), R2: (C, D), C1: (A, C), C2: (B, D)}
    observed = {}
    for values in product((None, -1, 0, 1), repeat=4):
        truth = dict(zip((A, B, C, D), values, strict=True))
        totals = {}
        for key, points in groups.items():
            known = [truth[p] for p in points if truth[p] is not None]
            totals[key] = (sum(known), len(known))
        for erased in ((A,), (A, B, D), (A, B, C, D)):
            cells = truth | dict.fromkeys(erased, X)
            signature = tuple(cells.values()), tuple(totals.values())
            if signature not in observed:
                observed[signature] = recover(cells, totals, (-1, 1))
            for p, finding in observed[signature].items():
                assert finding.state != "inconsistent"
                if finding.state != "unresolved":
                    assert finding.value == truth[p]
                if len(erased) < 4:
                    assert finding.state == ("recovered" if p in erased else "direct")
