"""Offline SQL baselines on normalized sources. No recovery or image logic."""

import sqlite3
from contextlib import closing
from decimal import Decimal

# Integer differences are in tenths. Restrict cross-lead comparisons to dates
# with a reference and all three forecasts, even if an individual pair exists.
WEATHER_SQL = """
WITH periods AS (
    SELECT 'year' AS period, * FROM weather
    UNION ALL SELECT substr(day, 1, 7), * FROM weather
), errors AS (
    SELECT *, 24 AS hours, forecast_24h - reference AS error FROM periods
    UNION ALL SELECT *, 72, forecast_72h - reference FROM periods
    UNION ALL SELECT *, 168, forecast_168h - reference FROM periods
), samples AS (
    SELECT period, hours, 'paired' AS cohort, error FROM errors
    UNION ALL
    SELECT period, hours, 'common',
           CASE WHEN forecast_24h IS NOT NULL AND forecast_72h IS NOT NULL
                 AND forecast_168h IS NOT NULL THEN error END
    FROM errors
)
SELECT period, cohort, hours, count(error), sum(abs(error)),
       sum(error * error), sum(error), max(abs(error))
FROM samples GROUP BY period, cohort, hours
ORDER BY period = 'year' DESC, period, cohort, hours
"""

WINS_SQL = """
SELECT day, forecast_24h, forecast_72h, forecast_168h, reference FROM weather
WHERE abs(forecast_168h - reference) < abs(forecast_24h - reference)
  AND abs(forecast_168h - reference) < abs(forecast_72h - reference)
ORDER BY day
"""

FACTORY_SQL = """
WITH periods AS (
    SELECT 'year' AS period, * FROM plant
    UNION ALL SELECT substr(day, 1, 7), * FROM plant
), cohort AS (
    SELECT *, inspected IS NOT NULL AND rejected IS NOT NULL AS eligible
    FROM periods
)
SELECT period, count(*), sum(eligible),
       sum(rejected) FILTER (WHERE eligible),
       sum(inspected) FILTER (WHERE eligible),
       count(*) FILTER (WHERE eligible AND inspected > 0),
       avg(100.0 * rejected / nullif(inspected, 0)) FILTER (WHERE eligible)
FROM cohort GROUP BY period ORDER BY period = 'year' DESC, period
"""


def _load(db, table, records):
    db.executemany(
        f"INSERT INTO {table} VALUES (?, ?, ?, ?, ?)",
        ((day.isoformat(), *row) for day, row in records),
    )


def _display(value):
    return float(round(value, 4)) if value is not None else None


def weather_metrics(records):
    metrics, base = [], {}
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("""CREATE TABLE weather(day TEXT PRIMARY KEY, forecast_24h INTEGER,
                   forecast_72h INTEGER, forecast_168h INTEGER, reference INTEGER)""")
        _load(db, "weather", records)
        for period, cohort, hours, n, absolute, squared, signed, peak in db.execute(
            WEATHER_SQL
        ):
            mae = rmse = bias = maximum = change = None
            if n:
                mae = Decimal(absolute) / (10 * n)
                rmse = (Decimal(squared) / n).sqrt() / 10
                bias = Decimal(signed) / (10 * n)
                maximum = Decimal(peak) / 10
                if cohort == "common":
                    if hours == 24:
                        base[period] = mae
                    else:
                        change = mae - base[period]
            metrics.append(
                {
                    "period": period,
                    "cohort": cohort,
                    "lead_hours": hours,
                    "pairs": n,
                    "status": "available" if n else "unavailable_no_pairs",
                    "mae_c": _display(mae),
                    "rmse_c": _display(rmse),
                    "bias_c": _display(bias),
                    "max_abs_c": _display(maximum),
                    "mae_change_vs_24h_c": _display(change),
                }
            )
        wins = list(db.execute(WINS_SQL))
    return metrics, {
        "strict_168h_wins": len(wins),
        "examples_tenths_c": [list(row) for row in wins[:3]],
    }


def factory_metrics(records):
    result = []
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("""CREATE TABLE plant(day TEXT PRIMARY KEY, produced INTEGER,
                   inspected INTEGER, rejected INTEGER, downtime INTEGER)""")
        _load(db, "plant", records)
        for period, days, pairs, rejected, inspected, nonzero, mean in db.execute(
            FACTORY_SQL
        ):
            rate = _display(Decimal(100 * rejected) / inspected) if inspected else None
            if not pairs:
                matched = "unavailable_no_pairs"
            elif not inspected:
                matched = "unavailable_zero_inspections"
            else:
                matched = "available"
            status = matched if days == pairs else "unknown_incomplete_cohort"
            result.append(
                {
                    "period": period,
                    "days": days,
                    "matched_days": pairs,
                    "matched_rejected": rejected,
                    "matched_inspected": inspected,
                    "matched_rate_pct": rate,
                    "matched_status": matched,
                    "full_rate_pct": rate if status == "available" else None,
                    "full_status": status,
                    "positive_inspection_days": nonzero,
                    "unweighted_daily_mean_pct": _display(mean),
                }
            )
    return result
