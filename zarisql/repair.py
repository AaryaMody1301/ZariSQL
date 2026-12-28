"""Normalize typed tables and checked reader reports at the calendar boundary."""

from calendar import isleap
from dataclasses import dataclass, replace
from datetime import date, timedelta

from .contract import FIELDS, WEATHER, field_bounds, validate_values
from .core import Cell, Domain, Finding, Gap, Grid, Padding, Pair, solve

_AXES = {"month": "row", "day": "column"}
type Blocks = dict[tuple[str, int], tuple[Pair, ...]]
type Rows = dict[date, tuple[Cell, ...]]


@dataclass(frozen=True, slots=True)
class CalendarEvidence:
    profile: str
    year: int
    fields: tuple[Grid, ...]

    def recover(self) -> dict[date, tuple[Finding, ...]]:
        """Apply profile constraints after independent numeric deductions."""
        results = [solve(grid) for grid in self.fields]
        rows = {date(self.year, *p): tuple(r[p] for r in results) for p in results[0]}
        for day, row in rows.items():
            known = tuple(
                f.value if f.state in ("direct", "recovered") else None for f in row
            )
            try:
                validate_values(self.profile, day, known)
            except ValueError as exc:
                # Withdraw all deductions that could depend on this impossible row.
                return {
                    d: tuple(
                        replace(
                            f,
                            state="inconsistent",
                            value=grid.cells[d.month, d.day],
                            reason=str(exc),
                        )
                        if f.state == "recovered" or d == day
                        else f
                        for grid, f in zip(self.fields, values, strict=True)
                    )
                    for d, values in rows.items()
                }
        return rows


def table_evidence(
    profile: str, cells: Rows, groups: Blocks, *, weighted: Blocks | None = None
) -> CalendarEvidence:
    """Adapt a masked table. Only supplied dates and surviving controls count."""
    if profile not in FIELDS:
        raise ValueError("unknown profile")
    if not all(type(d) is date for d in cells) or len({d.year for d in cells}) != 1:
        raise ValueError("expected one calendar year")
    fields = FIELDS[profile]
    if any(isinstance(v, Padding) for row in cells.values() for v in row):
        raise ValueError("real dates cannot be padding")
    if any(
        len(row) != len(fields)
        for block in (cells, groups, weighted or {})
        for row in block.values()
    ):
        raise ValueError("unexpected field width")

    def controls_for(blocks, i):
        controls = {}
        for (axis, index), block in blocks.items():
            if axis not in _AXES:
                raise ValueError("unknown calendar control axis")
            controls[_AXES[axis], index] = block[i]
        return controls

    grids = tuple(
        Grid(
            Domain(name, *field_bounds(profile, name), scale=int(profile == WEATHER)),
            {(d.month, d.day): row[i] for d, row in cells.items()},
            controls_for(groups, i),
            "basic" if weighted is None else "W1",
            controls_for(weighted or {}, i),
        )
        for i, name in enumerate(fields)
    )
    return CalendarEvidence(profile, next(iter(cells)).year, grids)


def _blocks(axis, entries):
    for key, block in entries.items():
        if not isinstance(key, str) or not key.isdecimal() or str(int(key)) != key:
            raise ValueError("invalid calendar control index")
        yield (axis, int(key)), tuple(tuple(pair) for pair in block)


def report_evidence(report: dict, *, version="basic") -> CalendarEvidence:
    """Adapt a checked Day 3 report, or explicitly opt into the W1 reader."""
    header = report["header"]
    profile, year = header["profile"], header["year"]
    if profile not in FIELDS or type(year) is not int or not 1 <= year <= 9999:
        raise ValueError("invalid calendar header")
    if "version" in header and (
        type(header["version"]) is not int or header["version"] != 1
    ):
        raise ValueError("unsupported reader header version")
    if "fields" in header:
        names = FIELDS[profile]
        descriptors = header["fields"]
        if len(descriptors) != len(names) or any(
            f["name"] != name
            or type(f["scale"]) is not int
            or f["scale"] != int(profile == WEATHER)
            for f, name in zip(descriptors, names, strict=True)
        ):
            raise ValueError("reader field order or scale disagrees with profile")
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
    if report["controls"].keys() != _AXES.keys():
        raise ValueError("invalid calendar control axes")
    groups = {
        key: block
        for axis in _AXES
        for key, block in _blocks(axis, report["controls"][axis])
    }
    if version not in ("basic", "W1") or ("weighted" in report) != (version == "W1"):
        raise ValueError("control version does not match reader")
    weighted = dict(_blocks("month", report["weighted"])) if version == "W1" else None
    return table_evidence(profile, cells, groups, weighted=weighted)


def recover_fields(
    profile: str, cells: Rows, groups: Blocks
) -> dict[date, tuple[Finding, ...]]:
    return table_evidence(profile, cells, groups).recover()


def recover_report(report: dict, *, version="basic") -> dict[date, tuple[Finding, ...]]:
    return report_evidence(report, version=version).recover()
