"""Pilot API. New callers can pass a typed Grid to zarisql.core.solve."""

from .core import Cell, Domain, Finding, Gap, Grid, Group, Pair, Point, solve

__all__ = ["Cell", "Finding", "Gap", "Group", "Pair", "Point", "recover"]


def recover(
    cells: dict[Point, Cell], controls: dict[Group, Pair], bounds: Pair
) -> dict[Point, Finding]:
    low, high = bounds
    return solve(Grid(Domain("value", low, high), cells, controls))
