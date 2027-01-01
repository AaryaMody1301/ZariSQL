"""Normalize typed tables and checked reader reports at the calendar boundary."""

from calendar import isleap
from dataclasses import dataclass, replace
from datetime import date, timedelta

from .contract import (
    FIELDS,
    SERIES,
    WEATHER,
    field_bounds,
    series_metadata,
    validate_values,
)
from .core import Cell, Domain, Finding, Gap, Grid, Group, Padding, Pair, solve

_AXES = {"month": "row", "day": "column"}
type Blocks = dict[tuple[str, int], tuple[Pair, ...]]
type Rows = dict[date, tuple[Cell, ...]]


@dataclass(frozen=True, slots=True)
class CalendarEvidence:
    profile: str
    year: int
    fields: tuple[Grid, ...]
    legacy_conflicts: tuple[Group, ...] = ()

    # W1 without its ordinary partner can veto a proposed completion.
    unpaired: tuple[tuple[int, tuple[Pair, ...]], ...] = ()

    def recover(self) -> dict[date, tuple[Finding, ...]]:
        """Apply profile constraints after independent numeric deductions."""
        results = [solve(grid) for grid in self.fields]
        for month, pairs in self.unpaired:
            for grid, field, (total, valid) in zip(
                self.fields, results, pairs, strict=True
            ):
                possible = 1
                for (m, day), finding in field.items():
                    if m != month:
                        continue
                    if finding.state not in ("direct", "recovered"):
                        possible |= possible << day
                    elif finding.value is not None:
                        total -= day * finding.value
                        valid -= day
                if (
                    not 0 <= valid <= 496
                    or not (possible >> valid) & 1
                    or not grid.domain.minimum * valid
                    <= total
                    <= grid.domain.maximum * valid
                ):
                    for point, finding in field.items():
                        if point[0] == month or isinstance(grid.cells[point], Gap):
                            field[point] = Finding(
                                "inconsistent",
                                grid.cells[point],
                                (("row", month),),
                                reason="unpaired weighted control disagrees",
                            )
        if self.legacy_conflicts:
            # Older reports lack the pairs needed to identify which fields
            # disagree. Withhold the disputed groups and all inferences.
            for grid, field in zip(self.fields, results, strict=True):
                for r, c in field:
                    value = grid.cells[r, c]
                    if (
                        isinstance(value, Gap)
                        or ("row", r) in self.legacy_conflicts
                        or ("column", c) in self.legacy_conflicts
                    ):
                        field[r, c] = Finding(
                            "inconsistent",
                            value,
                            self.legacy_conflicts,
                            reason="control mismatch without checked pairs",
                        )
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


def _index(key):
    if not isinstance(key, str) or not key.isdecimal() or str(int(key)) != key:
        raise ValueError("invalid calendar control index")
    return int(key)


def _blocks(axis, entries):
    for key, block in entries.items():
        yield (axis, _index(key)), tuple(tuple(pair) for pair in block)


def _add_disputes(issues, cells: Rows, groups: Blocks) -> tuple[Group, ...]:
    """Replay a checked disagreement only against a completely visible group."""
    legacy = set()
    for issue in issues:
        if issue["code"] != "control_mismatch":
            continue
        axis, key = issue["at"].split("/")
        index = _index(key)
        if (
            axis not in _AXES
            or (axis, index) in groups
            or (_AXES[axis], index) in legacy
        ):
            raise ValueError("invalid or duplicate disputed control")
        members = [row for d, row in cells.items() if getattr(d, axis) == index]
        if not members or any(isinstance(v, Gap) for row in members for v in row):
            raise ValueError("a disputed control requires an intact group")
        if "pairs" in issue:
            pairs = tuple(tuple(pair) for pair in issue["pairs"])
            known = [
                [v for v in col if v is not None] for col in zip(*members, strict=True)
            ]
            if pairs == tuple((sum(col), len(col)) for col in known):
                raise ValueError("reported mismatch agrees with intact cells")
            groups[axis, index] = pairs
        else:
            legacy.add((_AXES[axis], index))
    return tuple(sorted(legacy))


def report_evidence(report: dict, *, version="basic") -> CalendarEvidence:
    """Adapt a checked Day 3 report, or explicitly opt into the W1 reader."""
    header = report["header"]
    profile, year = header["profile"], header["year"]
    if profile not in FIELDS or type(year) is not int or not 1 <= year <= 9999:
        raise ValueError("invalid calendar header")
    if "version" in header and (
        type(header["version"]) is not int or header["version"] not in (1, 2)
    ):
        raise ValueError("unsupported reader header version")
    if header.get("version") == 2:
        if header.get("protection") == "reinforced" and version == "basic":
            version = "W1"
        name = header.get("series")
        if (
            not isinstance(name, str)
            or name not in SERIES
            or SERIES[name].profile != profile
            or header.get("protection")
            != ("reinforced" if version == "W1" else "basic")
            or type(header.get("bits")) is not int
            or header["bits"] != 12
            or not isinstance(header.get("fields"), list)
            or any(
                k not in header or type(header[k]) is not type(v) or header[k] != v
                for k, v in series_metadata(name).items()
            )
        ):
            raise ValueError("unsupported layout 2 series or protection")
    if "fields" in header:
        names = FIELDS[profile]
        descriptors = header["fields"]
        if len(descriptors) != len(names) or any(
            not isinstance(f, dict)
            or f.get("name") != name
            or type(f.get("scale")) is not int
            or f["scale"] != int(profile == WEATHER)
            for f, name in zip(descriptors, names, strict=True)
        ):
            raise ValueError("reader field order or scale disagrees with profile")
        if header.get("version") == 2:
            units = ["°C"] * 4 if profile == WEATHER else ["units"] * 3 + ["minutes"]
            if [f.get("unit") for f in descriptors] != units:
                raise ValueError("reader units disagree with profile")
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
    legacy = _add_disputes(report.get("issues", ()), cells, groups)
    if version not in ("basic", "W1") or ("weighted" in report) != (version == "W1"):
        raise ValueError("control version does not match reader")
    weighted = dict(_blocks("month", report["weighted"])) if version == "W1" else None
    unpaired = ()
    if weighted is not None and header.get("version") == 2:
        unpaired = tuple(
            (m, v) for (axis, m), v in weighted.items() if (axis, m) not in groups
        )
        if any(not 1 <= m <= 12 or len(pairs) != 4 for m, pairs in unpaired):
            raise ValueError("invalid unpaired weighted control")
        weighted = {k: v for k, v in weighted.items() if k in groups}
    table = table_evidence(profile, cells, groups, weighted=weighted)
    return replace(table, legacy_conflicts=legacy, unpaired=unpaired)


def recover_fields(
    profile: str, cells: Rows, groups: Blocks
) -> dict[date, tuple[Finding, ...]]:
    return table_evidence(profile, cells, groups).recover()


def recover_report(report: dict, *, version="basic") -> dict[date, tuple[Finding, ...]]:
    return report_evidence(report, version=version).recover()
