"""Deterministic peeling of intact controls over the remaining unknown cells."""

from .model import Finding, Gap, Grid, Padding, Point, Residual, axes, validate
from .pairs import solve_pair


def _imbalance(pending, residuals):
    """In a closed component of gaps both axes must have the same totals."""
    unseen = {point for points in pending.values() for point in points}
    for start in sorted(unseen):
        if start not in unseen:
            continue
        todo = [start]
        connected = set()
        while todo:
            point = todo.pop()
            if point in unseen:
                unseen.remove(point)
                for key in axes(point):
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


def _position(key, point):
    return point[1] if key[0] == "row" else point[0]


def _residual(grid, key, members, results):
    total, count = grid.controls[key]
    weighted = grid.weighted.get(key)
    if type(total) is not int or type(count) is not int:
        raise ValueError("non-integer control")
    if weighted is not None:
        moment, validity = weighted
        if type(moment) is not int or type(validity) is not int:
            raise ValueError("non-integer weighted control")

    missing = []
    support = {key}
    for p in members:
        known = results.get(p)
        if known is None:
            missing.append(p)
            continue
        support.update(known.controls)
        if known.value is not None:
            total -= known.value
            count -= 1
            if weighted is not None:
                weight = _position(key, p)
                moment -= weight * known.value
                validity -= weight
    if weighted is not None:
        weighted = moment, validity
    return Residual(key, (total, count), weighted), missing, support


def _check_moments(positions, ordinary, weighted, bounds):
    """Check necessary W1 constraints without guessing a larger completion."""
    total, count = ordinary
    moment, validity = weighted
    # Members are sorted. Only valid entries contribute their positions.
    if not (
        sum(positions[:count]) <= validity <= sum(positions[len(positions) - count :])
    ):
        raise ValueError("impossible weighted validity")
    # Extrema alone miss gaps such as selecting two of days 1, 3, 5
    # with a claimed position sum of 5. Bound subset work for sparse grids.
    if 1 < count < len(positions) and len(positions) <= 31 and positions[-1] <= 31:
        possible = [1] + [0] * count
        for position in positions:
            for k in range(count, 0, -1):
                possible[k] |= possible[k - 1] << position
        if not (possible[count] >> validity) & 1:
            raise ValueError("impossible weighted validity")
    if count == 1 and (validity not in positions or moment != validity * total):
        raise ValueError("impossible weighted singleton")
    # Deviations from each bound all have the same sign. Their weighted
    # mean position must lie between the first and last unknown position.
    first, last = (positions[0], positions[-1]) if positions else (0, 0)
    for bound in bounds:
        difference = total - bound * count
        weighted_difference = moment - bound * validity
        a, b = first * difference, last * difference
        if not min(a, b) <= weighted_difference <= max(a, b):
            raise ValueError("impossible weighted sum")


def _deduce(residual, missing, bounds):
    total, count = residual.ordinary
    low, high = bounds
    if not (0 <= count <= len(missing) and low * count <= total <= high * count):
        raise ValueError("impossible residual sum or count")
    if residual.weighted is not None:
        positions = tuple(_position(residual.group, p) for p in missing)
        if len(positions) == 2:
            return solve_pair(positions, residual.ordinary, residual.weighted, bounds)
        _check_moments(positions, residual.ordinary, residual.weighted, bounds)
    if len(missing) == 1:
        return (total if count == 1 else None,)
    return ()


def solve(grid: Grid) -> dict[Point, Finding]:
    """Solve a single field to a fixed point. Never use or return padding."""
    groups = validate(grid)
    cells = {
        p: grid.cells[p]
        for p in sorted(grid.cells)
        if grid.cells[p] is not Padding.STRUCTURAL
    }
    bounds = grid.domain.minimum, grid.domain.maximum
    holes = {p for p, v in cells.items() if isinstance(v, Gap)}
    results = {p: Finding("direct", v) for p, v in cells.items() if p not in holes}
    controls = sorted(grid.controls)

    def conflict(keys, reason):
        # Withdraw even earlier deductions. Preserve observations outside
        # a direct-only conflict, and report the original evidence at gaps.
        affected = holes.copy()
        for key in keys:
            if holes.isdisjoint(groups[key]):
                affected.update(groups[key])
        support = tuple(sorted(keys))
        # A control that proved a value in an earlier round may now have
        # zero remainder or may not have been visited again before failure.
        evidence = traces | {r.group: r for f in results.values() for r in f.trace}
        trace = tuple(evidence[k] for k in support if k in evidence)
        return {
            p: Finding("inconsistent", cells[p], support, reason=reason, trace=trace)
            if p in affected
            else results[p]
            for p in cells
        }

    step = 0
    while True:
        step += 1
        pending = {}
        dependencies = {}
        traces = {}
        proposals = {}
        for key in controls:
            try:
                residual, missing, support = _residual(grid, key, groups[key], results)
            except ValueError as exc:
                return conflict({key}, str(exc))
            traces[key] = residual
            try:
                values = _deduce(residual, missing, bounds)
            except ValueError as exc:
                return conflict(support, str(exc))
            if missing:
                pending[key] = missing
                dependencies[key] = support
            # A failed integrity check obstructs this group, even with W1.
            if not values or any(cells[p] is Gap.DAMAGED for p in missing):
                continue
            for p, value in zip(missing, values, strict=True):
                parents = support
                trace = (residual,)
                if p in proposals:
                    previous = proposals[p]
                    parents = support.union(previous.controls)
                    if previous.value != value:
                        return conflict(parents, "row and column deductions disagree")
                    trace = previous.trace + trace
                proposals[p] = Finding(
                    "recovered", value, tuple(sorted(parents)), step, trace=trace
                )
        if not proposals:
            break
        results.update(proposals)

    bad = _imbalance(pending, {key: trace.ordinary for key, trace in traces.items()})
    if bad:
        support = {parent for key in bad for parent in dependencies[key]}
        return conflict(support, "row and column residual totals disagree")
    for p in holes - results.keys():
        available = tuple(k for k in axes(p) if k in traces)
        reason = (
            "damaged evidence" if cells[p] is Gap.DAMAGED else "no singleton control"
        )
        results[p] = Finding(
            "unresolved",
            cells[p],
            available,
            reason=reason,
            trace=tuple(traces[k] for k in available),
        )
    return {p: results[p] for p in cells}
