"""Recover one bounded integer field from checked row and column evidence."""

from dataclasses import dataclass
from enum import Enum
from typing import Literal


class Gap(Enum):
    ERASED = "erased"
    DAMAGED = "damaged"


type Point = tuple[int, int]
type Group = tuple[Literal["row", "column"], int]
type Cell = int | None | Gap
type Pair = tuple[int, int]


@dataclass(frozen=True, slots=True)
class Finding:
    state: Literal["direct", "recovered", "unresolved", "inconsistent"]
    value: Cell
    controls: tuple[Group, ...] = ()
    step: int = 0
    reason: str = ""


def _axes(point: Point) -> tuple[Group, Group]:
    return ("row", point[0]), ("column", point[1])


def _imbalance(pending, residuals):
    """In a closed component of gaps both axes must have the same totals."""
    unseen = {point for points in pending.values() for point in points}
    while unseen:
        todo = [min(unseen)]
        connected = set()
        while todo:
            point = todo.pop()
            if point in unseen:
                unseen.remove(point)
                for key in _axes(point):
                    if key not in connected:
                        connected.add(key)
                        todo.extend(pending.get(key, ()))
        if connected <= residuals.keys():
            for i in (0, 1):
                if sum(
                    residuals[key][i] * (1 if key[0] == "row" else -1)
                    for key in connected
                ):
                    return connected
    return set()


def recover(
    cells: dict[Point, Cell], controls: dict[Group, Pair], bounds: Pair
) -> dict[Point, Finding]:
    """Solve singleton residuals to a fixed point, rolling back on conflict.

    Omit structural padding and unavailable controls. None is a known source
    null. A damaged cell counts as unknown but is ineligible for repair.
    """
    low, high = bounds
    if type(low) is not int or type(high) is not int or low > high:
        raise ValueError("invalid bounds")
    groups = {}
    results = {}
    holes = set()
    for p, v in cells.items():
        if isinstance(v, Gap):
            holes.add(p)
        else:
            if v is not None and (type(v) is not int or not low <= v <= high):
                raise ValueError(f"invalid direct value at {p}")
            results[p] = Finding("direct", v)
        for key in _axes(p):
            groups.setdefault(key, []).append(p)
    if not controls.keys() <= groups.keys():
        raise ValueError("control without an addressed group")

    def conflict(keys, reason):
        # Never publish a tentative deduction from a contradictory field.
        # Preserve independently observed cells outside a direct-only conflict.
        affected = holes.copy()
        for key in keys:
            if holes.isdisjoint(groups[key]):
                affected.update(groups[key])
        return results | {
            p: Finding("inconsistent", cells[p], tuple(sorted(keys)), reason=reason)
            for p in affected
        }

    step = 0
    while True:
        step += 1
        pending = {}
        residuals = {}
        proposals = {}
        for key, (total, count) in controls.items():
            if type(total) is not int or type(count) is not int:
                return conflict({key}, "non-integer control")
            missing = []
            support = {key}
            for p in groups[key]:
                if p not in results:
                    missing.append(p)
                    continue
                known = results[p]
                support.update(known.controls)
                if known.value is not None:
                    total -= known.value
                    count -= 1
            if not (
                0 <= count <= len(missing) and low * count <= total <= high * count
            ):
                return conflict(support, "impossible residual sum or count")
            if not missing:
                continue
            pending[key] = missing
            residuals[key] = (total, count)
            if len(missing) == 1 and cells[missing[0]] is Gap.ERASED:
                p = missing[0]
                value = total if count == 1 else None
                if p in proposals:
                    previous = proposals[p]
                    support.update(previous.controls)
                    if previous.value != value:
                        return conflict(support, "row and column deductions disagree")
                proposals[p] = Finding("recovered", value, tuple(sorted(support)), step)
        if not proposals:
            break
        # Apply the entire round together so iteration order cannot break ties.
        results.update(proposals)

    bad = _imbalance(pending, residuals)
    if bad:
        return conflict(bad, "row and column residual totals disagree")
    for p in holes - results.keys():
        available = tuple(k for k in _axes(p) if k in controls)
        reason = (
            "damaged evidence" if cells[p] is Gap.DAMAGED else "no singleton control"
        )
        results[p] = Finding("unresolved", cells[p], available, reason=reason)
    return results
