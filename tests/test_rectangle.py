"""Exhaustive checks independent of the closed-form interval and PNGs."""

from collections import defaultdict
from itertools import product

import pytest

from zarisql.rectangle import enumerate_block, interval


def test_every_small_signed_rectangle_against_all_four_free_cells():
    truth = defaultdict(set)
    for a, b, c, d in product(range(-2, 3), repeat=4):
        truth[(a + b, c + d), (a + c, b + d)].add((a, b, c, d))
    for (rows, columns), valid in truth.items():
        limits, counts, witnesses = enumerate_block(rows, columns, (-2, 2), 1)
        assert limits == (min(valid)[0], max(valid)[0])
        assert counts == {
            reached: n
            for reached in (False, True)
            if (n := sum((max(v) >= 1) == reached for v in valid))
        }
        assert witnesses.keys() == counts.keys()
        for reached, values in witnesses.items():
            assert values in valid and (max(values) >= 1) is reached


@pytest.mark.parametrize(
    ("rows", "columns"),
    [((1, 2), (2, 2)), ((4, -4), (-4, 4))],
)
def test_disagreement_or_empty_intersection_is_not_an_interval(rows, columns):
    with pytest.raises(ValueError):
        interval(rows, columns, (-2, 2))


def test_ordered_fields_against_exhaustive_binary_completions():
    from zarisql.rectangle import check_ordered

    def margins(a, b, c, d):
        return (a + b, c + d, a + c, b + d)

    # Every way to assign three non-increasing binary values to each point.
    valid_columns = [(1, 1, 1), (1, 1, 0), (1, 0, 0), (0, 0, 0)]
    possible = {
        tuple(margins(*v) for v in zip(*points, strict=True))
        for points in product(valid_columns, repeat=4)
    }
    individual = {margins(*v) for v in product((0, 1), repeat=4)}
    for groups in product(individual, repeat=3):
        if groups in possible:
            check_ordered(groups, 1)
        else:
            with pytest.raises(ValueError):
                check_ordered(groups, 1)
