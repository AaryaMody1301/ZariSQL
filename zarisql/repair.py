"""Adapt calendar fields or decoded evidence to the same numeric solver."""

from calendar import isleap
from dataclasses import replace
from datetime import date, timedelta

from .contract import FIELDS, field_bounds, validate_values
from .recovery import Cell, Finding, Gap, Pair, recover

_AXES = {"month": "row", "day": "column"}


def recover_fields(
    profile: str,
    cells: dict[date, tuple[Cell, ...]],
    groups: dict[tuple[str, int], tuple[Pair, ...]],
) -> dict[date, tuple[Finding, ...]]:
    """Split by field, then check known values together under the profile."""
    fields = FIELDS[profile]
    if len({d.year for d in cells}) != 1:
        raise ValueError("expected one calendar year")
    if any(len(row) != len(fields) for row in (*cells.values(), *groups.values())):
        raise ValueError("unexpected field width")
    results = []
    for i, field in enumerate(fields):
        points = {(d.month, d.day): row[i] for d, row in cells.items()}
        controls = {
            (_AXES[axis], index): block[i] for (axis, index), block in groups.items()
        }
        results.append(recover(points, controls, field_bounds(profile, field)))
    rows = {d: tuple(r[d.month, d.day] for r in results) for d in cells}
    for day, row in rows.items():
        # Only compare known values. Keep every gap's actual state in rows.
        known = tuple(
            f.value if f.state in ("direct", "recovered") else None for f in row
        )
        try:
            validate_values(profile, day, known)
        except ValueError as exc:
            # No provisional value should survive an impossible reconstruction.
            # This also withdraws any downstream deductions that relied on it.
            return {
                d: tuple(
                    replace(f, state="inconsistent", value=cells[d][i], reason=str(exc))
                    if f.state == "recovered" or d == day
                    else f
                    for i, f in enumerate(values)
                )
                for d, values in rows.items()
            }
    return rows


def recover_report(report: dict) -> dict[date, tuple[Finding, ...]]:
    """Consume a Day 3 report. The caller supplies no raw data or lost controls."""
    profile, year = report["header"]["profile"], report["header"]["year"]
    evidence, rows = report["evidence"], report["rows"]
    if len(evidence) != 365 + isleap(year) or not rows.keys() <= evidence.keys():
        raise ValueError("incomplete calendar evidence")
    cells = {}
    for n in range(len(evidence)):
        day = date(year, 1, 1) + timedelta(days=n)
        key = day.isoformat()
        states = evidence.get(key)
        if key in rows:
            row = tuple(rows[key])
            if states != ["source_null" if v is None else "value" for v in row]:
                raise ValueError(f"{key}: row conflicts with evidence")
            validate_values(profile, day, row)
            cells[day] = row
        elif states == ["erased"] * 4:
            cells[day] = (Gap.ERASED,) * 4
        elif (
            states
            and len(states) == 4
            and len(set(states)) == 1
            and states[0] in ("bad_check", "invalid_symbol", "invalid_value")
        ):
            cells[day] = (Gap.DAMAGED,) * 4
        else:
            raise ValueError(f"{key}: invalid evidence")
    groups = {
        (axis, int(index)): tuple(tuple(pair) for pair in block)
        for axis in _AXES
        for index, block in report["controls"][axis].items()
    }
    return recover_fields(profile, cells, groups)
