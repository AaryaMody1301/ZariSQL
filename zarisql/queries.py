"""Small, fixed SQL templates over one checked Day 3 report at a time."""

import sqlite3
from contextlib import closing, contextmanager
from datetime import date
from fractions import Fraction
from itertools import pairwise
from typing import NamedTuple

from .contract import FACTORY, FIELDS, WEATHER, field_bounds
from .recovery import Gap
from .rectangle import check_ordered, enumerate_block, interval
from .repair import recover_report

FORECAST = FIELDS[WEATHER][0]
INSPECTED, REJECTED = FIELDS[FACTORY][1:3]

# The observed contribution excludes *all* lost flowers, even if the
# singleton solver has since repaired them. Keep both counts visible.
RESIDUALS = """
WITH observed AS (
    SELECT m, d, field, state, CASE WHEN state = 'direct' THEN amount END AS v
    FROM cells
)
SELECT b.axis, b.idx, b.field, b.total, b.n,
       COALESCE(SUM(c.v), 0), COUNT(c.v),
       b.total - COALESCE(SUM(c.v), 0), b.n - COUNT(c.v),
       COUNT(*) FILTER (WHERE c.state <> 'direct')
FROM borders b JOIN observed c ON b.field = c.field AND
    ((b.axis = 'month' AND b.idx = c.m) OR (b.axis = 'day' AND b.idx = c.d))
GROUP BY b.axis, b.idx, b.field, b.total, b.n
"""

# Form one pair per calendar date before applying the eligibility predicate.
# An incomplete cohort can never return a partial numerator or denominator.
COHORT = """
WITH pairs AS (
    SELECT i.amount AS inspected, r.amount AS rejected,
           'recovered' IN (i.state, r.state) AS inferred,
           CASE WHEN 'inconsistent' IN (i.state, r.state) THEN 'inconsistent'
                WHEN 'unresolved' IN (i.state, r.state) THEN 'unresolved'
                WHEN i.amount IS NULL OR r.amount IS NULL THEN 'source_null'
                WHEN 'recovered' IN (i.state, r.state) THEN 'recovered'
                ELSE 'direct' END AS kind
    FROM cells i JOIN cells r ON i.m = r.m AND i.d = r.d
    WHERE i.field = 'units_inspected' AND r.field = 'units_rejected'
      AND i.m = ? AND (? = 0 OR i.d = ?)
), cohort AS (
    SELECT *, kind IN ('direct', 'recovered') AS eligible,
           kind IN ('inconsistent', 'unresolved') AS missing
    FROM pairs
)
SELECT COUNT(*), COUNT(*) FILTER (WHERE kind = 'direct'),
       COUNT(*) FILTER (WHERE kind = 'recovered'),
       COUNT(*) FILTER (WHERE kind = 'source_null'),
       COUNT(*) FILTER (WHERE kind = 'unresolved'),
       COUNT(*) FILTER (WHERE kind = 'inconsistent'),
       COUNT(*) FILTER (WHERE inferred),
       CASE WHEN COUNT(*) FILTER (WHERE missing) = 0
            THEN SUM(rejected) FILTER (WHERE eligible) END,
       CASE WHEN COUNT(*) FILTER (WHERE missing) = 0
            THEN SUM(inspected) FILTER (WHERE eligible) END
FROM cohort
"""


class Residual(NamedTuple):
    total: int
    count: int
    observed: int
    present: int
    remaining: int
    numeric: int
    gaps: int

    def trace(self):
        return {
            "border": [self.total, self.count],
            "known": [self.observed, self.present],
            "remaining": [self.remaining, self.numeric],
        }


def connect():
    """No extensions, file scans or remote queries are needed."""
    try:
        import duckdb
    except ModuleNotFoundError as exc:
        if exc.name != "duckdb":
            raise
        return sqlite3.connect(":memory:"), f"SQLite {sqlite3.sqlite_version}"
    db = duckdb.connect(
        ":memory:",
        config={
            "threads": 1,
            "enable_external_access": False,
            "autoinstall_known_extensions": False,
            "autoload_known_extensions": False,
        },
    )
    return db, f"DuckDB {duckdb.__version__}"


@contextmanager
def open_panel(report, source):
    db, engine = connect()
    with closing(db):
        yield Queries(db, report, source, engine)


def _support(finding):
    return [
        f"controls/{'month' if axis == 'row' else 'day'}/{i}"
        for axis, i in finding.controls
    ]


def _axes(months, days):
    return [f"controls/month/{m}" for m in months] + [f"controls/day/{d}" for d in days]


class Queries:
    """Only findings and surviving controls enter SQL. Source is a display label."""

    def __init__(self, db, report, source, engine):
        self.db, self.source, self.engine = db, source, engine
        self.profile = report["header"]["profile"]
        self.year = report["header"]["year"]
        self.rows = recover_report(report)
        fields = FIELDS[self.profile]
        db.execute(
            "CREATE TABLE cells(m INT, d INT, field TEXT, state TEXT, amount INT)"
        )
        db.executemany(
            "INSERT INTO cells VALUES (?, ?, ?, ?, ?)",
            [
                (
                    day.month,
                    day.day,
                    name,
                    f.state,
                    f.value if f.state in ("direct", "recovered") else None,
                )
                for day, row in self.rows.items()
                for name, f in zip(fields, row, strict=True)
            ],
        )
        db.execute(
            "CREATE TABLE borders(axis TEXT, idx INT, field TEXT, total INT, n INT)"
        )
        borders = [
            (axis, int(index), name, *pair)
            for axis, groups in report["controls"].items()
            for index, block in groups.items()
            for name, pair in zip(fields, block, strict=True)
        ]
        if borders:
            db.executemany("INSERT INTO borders VALUES (?, ?, ?, ?, ?)", borders)

        self.groups = {}
        for axis, idx, field, *values in db.execute(RESIDUALS).fetchall():
            self.groups.setdefault(f"controls/{axis}/{idx}", {})[field] = Residual(
                *values
            )

        # The decoder omits a disagreeing intact control. Preserve its diagnostic.
        self.conflicts = {
            issue["at"]: issue["detail"]
            for issue in report["issues"]
            if issue["code"] == "control_mismatch"
        }
        for day, row in self.rows.items():
            for f in row:
                if f.state == "inconsistent":
                    self.conflicts[", ".join(_support(f)) or day.isoformat()] = f.reason

        if not self.conflicts:
            self._check_margins()

    def _check_margins(self):
        # The Day 4 solver checks each field independently. A feasible total
        # for each field can still contradict another field at the same holes.
        if self.profile == FACTORY:
            for ref, group in self.groups.items():
                known = [
                    r.remaining
                    for name in FIELDS[FACTORY][:3]
                    if (r := group[name]).numeric == r.gaps
                ]
                if any(a < b for a, b in pairwise(known)):
                    self.conflicts[ref] = "impossible order of residual counts"
        holes = [d for d, row in self.rows.items() if row[0].state == "unresolved"]
        months, days = sorted({d.month for d in holes}), sorted({d.day for d in holes})
        if (len(holes), len(months), len(days)) != (4, 2, 2):
            return
        refs = _axes(months, days)
        if not set(refs) <= self.groups.keys():
            return
        ordered = []
        try:
            for name in FIELDS[self.profile]:
                groups = [self.groups[ref][name] for ref in refs]
                if not all(r.numeric == r.gaps == 2 for r in groups):
                    continue
                totals = tuple(r.remaining for r in groups)
                interval(totals[:2], totals[2:], field_bounds(self.profile, name))
                if self.profile == FACTORY and name in FIELDS[FACTORY][:3]:
                    ordered.append(totals)
            if len(ordered) > 1:
                check_ordered(ordered, field_bounds(FACTORY, INSPECTED)[1])
        except ValueError as exc:
            self.conflicts[", ".join(refs)] = str(exc)

    def _answer(self, template, unit, coverage, refs, assumptions):
        answer = {
            "template": template,
            "status": "UNKNOWN",
            "result": None,
            "unit": unit,
            "coverage": coverage,
            "denominator": None,
            "assumptions": assumptions,
            "evidence": [self.source, *refs],
        }
        if self.conflicts:
            answer.update(status="INVALID", conflicts=self.conflicts)
        return answer

    def forecast(self, month, day):
        """One synthetic 24-hour forecast, including the source-null case."""
        if self.profile != WEATHER:
            raise ValueError("expected weather evidence")
        stamp = date(self.year, month, day)
        state, value = self.db.execute(
            "SELECT state, amount FROM cells WHERE field = ? AND m = ? AND d = ?",
            (FORECAST, month, day),
        ).fetchone()
        finding = self.rows[stamp][0]
        # A disputed intact control lives only in the reader's diagnostics.
        refs = [ref for ref in _support(finding) if ref in self.groups]
        known = state in ("direct", "recovered")
        base = self._answer(
            f"{FORECAST}({stamp})",
            "°C",
            {
                "dates": 1,
                "state": state,
                "source_null": value is None if known else None,
            },
            [f"evidence/{stamp}", *refs],
            ["Checked flower or unique Day 4 deduction, integer tenths of °C."],
        )
        if refs:
            base["residuals"] = {
                ref: self.groups[ref][FORECAST].trace() for ref in refs
            }
        if self.conflicts:
            return base
        if not known:
            return base | {"reason": finding.reason}
        return base | {
            "status": "VERIFIED" if state == "direct" else "RECOVERED",
            "result": "source_null"
            if value is None
            else format(Fraction(value, 10), ".1f"),
            "denominator": int(value is not None),
        }

    def four_holes(self, months=(6, 7), days=(10, 11), threshold=340):
        """The mean, first-cell range and any-hit predicate for a numeric rectangle."""
        if self.profile != WEATHER or not (
            len(months) == len(days) == len(set(months)) == len(set(days)) == 2
        ):
            raise ValueError("expected two distinct months and two distinct days")
        if type(threshold) is not int:
            raise ValueError("expected a threshold in integer tenths")
        months, days = sorted(months), sorted(days)
        dates = [date(self.year, m, d) for m in months for d in days]
        stamps = [d.isoformat() for d in dates]
        erased = sum(self.rows[d][0].value is Gap.ERASED for d in dates)
        coverage = {"dates": 4, "erased": erased}
        refs = _axes(months, days)
        bounds = field_bounds(WEATHER, FORECAST)
        assumptions = [
            f"{FORECAST} in integer tenths, inclusive domain [{bounds[0]}, {bounds[1]}].",
            "Only these four holes in the affected groups. Both axes must certify numeric values.",
        ]

        def answer(template, unit):
            return self._answer(
                template,
                unit,
                coverage,
                [r for r in refs if r in self.groups],
                assumptions,
            )

        answers = {
            "mean": answer(f"mean({FORECAST}, {stamps})", "°C"),
            "bounds": answer(f"range({FORECAST}, {stamps[0]})", "°C"),
            "threshold": answer(f"any({FORECAST} >= {threshold}, {stamps})", "boolean"),
        }

        def stop(status, reason):
            return {
                k: v | {"status": status, "reason": reason} for k, v in answers.items()
            }

        if self.conflicts:
            return answers
        groups = [self.groups[ref][FORECAST] for ref in refs if ref in self.groups]
        if len(groups) != 4:
            return stop("UNKNOWN", "missing row or column control")
        if erased != 4 or any(g.gaps != 2 for g in groups):
            return stop("UNSUPPORTED", "requires exactly two clean erasures per group")
        if any(g.numeric != 2 for g in groups):
            return stop("UNKNOWN", "controls do not certify four numeric values")

        # The month groups are disjoint. Columns constrain solutions but never
        # contribute a second time to the mean.
        rows = tuple(g.remaining for g in groups[:2])
        columns = tuple(g.remaining for g in groups[2:])
        try:
            (lo, hi), counts, witnesses = enumerate_block(
                rows, columns, bounds, threshold
            )
        except ValueError as exc:
            return stop("INVALID", str(exc))
        total = sum(rows)
        count = sum(g.numeric for g in groups[:2])
        coverage["certified_numeric"] = count
        answers["mean"].update(
            status="VERIFIED",
            result=format(Fraction(total, count * 10), ".3f"),
            denominator=count,
            sum_tenths=total,
            residuals={ref: r.trace() for ref, r in zip(refs, groups, strict=True)},
        )
        limits = [format(Fraction(v, 10), ".1f") for v in (lo, hi)]
        answers["bounds"].update(
            status="BOUNDED" if lo != hi else "RECOVERED",
            result=limits if lo != hi else limits[0],
            denominator=1,
            tested=bounds[1] - bounds[0] + 1,
            feasible=sum(counts.values()),
        )
        answers["threshold"].update(
            status="UNKNOWN" if len(counts) > 1 else "RECOVERED",
            result=None if len(counts) > 1 else next(iter(counts)),
            denominator=count,
            dates=stamps,
            witnesses=[
                {
                    "reached": outcome,
                    "values_tenths": list(values),
                    "feasible": counts[outcome],
                }
                for outcome, values in witnesses.items()
            ],
        )
        if len(counts) > 1:
            answers["threshold"]["reason"] = "valid completions disagree"
        return answers

    def reject_rate(self, month, day=None, *, shift=None):
        """Paired inspected and rejected counts for one month or one date."""
        if self.profile != FACTORY:
            raise ValueError("expected factory evidence")
        start = date(self.year, month, 1 if day is None else day)
        label = start.isoformat() if day is not None else start.strftime("%Y-%m")
        if shift is not None:
            return self._answer(
                f"reject_rate({label}, shift={shift})",
                "ratio",
                {"shifts": 0},
                ["header/fields"],
                ["Only daily summaries are encoded."],
            ) | {"status": "UNSUPPORTED", "reason": "only daily summaries are encoded"}
        *counts, inferred, rejected, inspected = self.db.execute(
            COHORT, (month, day or 0, day or 0)
        ).fetchone()
        names = (
            "dates",
            "direct",
            "recovered",
            "source_null",
            "unresolved",
            "inconsistent",
        )
        coverage = dict(zip(names, counts, strict=True))
        refs = [f"evidence/{label}", INSPECTED, REJECTED]
        base = self._answer(
            f"SUM(units_rejected) / SUM(units_inspected) over paired dates in {label}",
            "ratio",
            coverage,
            refs,
            [
                "Use only dates with both counts numeric. Include zeroes. Require a positive total inspected."
            ],
        )
        if self.conflicts:
            return base
        month_ref = f"controls/month/{month}"
        totals = self.groups.get(month_ref)
        if (
            day is None
            and (coverage["unresolved"] or inferred)
            and totals
            and totals[INSPECTED].count == totals[REJECTED].count == coverage["dates"]
        ):
            # Both controls cover every address. No individual inference is needed.
            rejected, inspected = totals[REJECTED].total, totals[INSPECTED].total
            base["evidence"].append(month_ref)
            base["controls"] = {
                name: totals[name].trace() for name in (INSPECTED, REJECTED)
            }
            coverage["eligible"] = coverage["dates"]
            status = "VERIFIED"
        elif coverage["unresolved"]:
            reason = (
                "no unique count pair for this date"
                if day is not None
                else "no proof that both controls cover the same full month"
            )
            return base | {"reason": reason}
        else:
            coverage["eligible"] = coverage["direct"] + coverage["recovered"]
            status = "RECOVERED" if inferred else "VERIFIED"
            if inferred:
                # A uniquely recovered null can also determine eligibility.
                support = {
                    ref
                    for d, row in self.rows.items()
                    if d.month == month and (day is None or d.day == day)
                    for f in row[1:3]
                    for ref in _support(f)
                }
                base["evidence"].extend(sorted(support))
        if not coverage["eligible"]:
            return base | {"reason": "no eligible pairs"}
        if rejected > inspected:
            return base | {
                "status": "INVALID",
                "reason": "rejections exceed inspections",
            }
        base.update(numerator=rejected, denominator=inspected)
        if inspected == 0:
            return base | {"reason": "zero inspections, rate undefined"}
        rate = Fraction(rejected, inspected)
        return base | {
            "status": status,
            "result": str(rate),
            "display": format(rate, ".4%"),
        }
