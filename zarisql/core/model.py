"""The numeric contract. No calendar, storage, renderer or query semantics."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Literal


class Gap(Enum):
    ERASED = "erased"
    DAMAGED = "damaged"


class Padding(Enum):
    STRUCTURAL = "padding"


type Point = tuple[int, int]
type Group = tuple[Literal["row", "column"], int]
type Cell = int | None | Gap
type Pair = tuple[int, int]


@dataclass(frozen=True, slots=True)
class Domain:
    """Bounds use stored integers. The display unit is 10 ** -scale."""

    name: str
    minimum: int
    maximum: int
    scale: int = 0

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("expected a field name")
        if (
            type(self.minimum) is not int
            or type(self.maximum) is not int
            or self.minimum > self.maximum
        ):
            raise ValueError("invalid bounds")
        if type(self.scale) is not int or self.scale < 0:
            raise ValueError("expected nonnegative decimal places")


@dataclass(frozen=True, slots=True)
class Grid:
    """One field with surviving (sum, valid count) controls and optional W1."""

    domain: Domain
    cells: Mapping[Point, Cell | Padding]
    controls: Mapping[Group, Pair]
    version: Literal["basic", "W1"] = "basic"
    weighted: Mapping[Group, Pair] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Residual:
    group: Group
    ordinary: Pair
    weighted: Pair | None = None


@dataclass(frozen=True, slots=True)
class Finding:
    state: Literal["direct", "recovered", "unresolved", "inconsistent"]
    value: Cell
    controls: tuple[Group, ...] = ()
    step: int = 0
    reason: str = ""
    trace: tuple[Residual, ...] = ()

    @property
    def source_null(self) -> bool | None:
        """Unknown is distinct from a proven non-null and a proven null."""
        if self.state in ("direct", "recovered"):
            return self.value is None
        return None


def axes(point: Point) -> tuple[Group, Group]:
    return ("row", point[0]), ("column", point[1])


def _pair(value):
    return isinstance(value, tuple) and len(value) == 2


def _index(value):
    return type(value) is int and value >= 0


def validate(grid: Grid) -> dict[Group, list[Point]]:
    """Check shape and direct evidence. Index only real, addressed positions."""
    if not isinstance(grid.domain, Domain) or not all(
        isinstance(items, Mapping)
        for items in (grid.cells, grid.controls, grid.weighted)
    ):
        raise ValueError("expected a domain and evidence mappings")
    if grid.version not in ("basic", "W1") or (grid.weighted and grid.version != "W1"):
        raise ValueError("unsupported or missing control version")
    for point, value in grid.cells.items():
        if not _pair(point) or not all(map(_index, point)):
            raise ValueError(f"invalid coordinate {point!r}")
        if value is None or isinstance(value, (Gap, Padding)):
            continue
        if (
            type(value) is not int
            or not grid.domain.minimum <= value <= grid.domain.maximum
        ):
            raise ValueError(f"invalid direct value at {point}")
    groups = {}
    for point in sorted(grid.cells):
        if grid.cells[point] is not Padding.STRUCTURAL:
            for key in axes(point):
                groups.setdefault(key, []).append(point)
    for items in (grid.controls, grid.weighted):
        for key, pair in items.items():
            if not _pair(key) or not _index(key[1]) or key not in groups:
                raise ValueError("control without an addressed group")
            if not _pair(pair):
                raise ValueError("expected a control pair")
    if not grid.weighted.keys() <= grid.controls.keys():
        raise ValueError("W1 requires an ordinary control for the same group")
    return groups
