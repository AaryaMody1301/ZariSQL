"""Build the two 2025 input collections offline from explicit sources."""

import argparse
import csv
import json
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from zarisql.contract import FACTORY, FIELDS, WEATHER, build_grid

from .input_metrics import factory_metrics, weather_metrics
from .plants import erasure_demo, generate
from .surat import COLUMNS, POINT, YEAR, load_snapshot, read_limited
from .surat import parse as parse_json
from .tabular import csv_bytes, parquet_codec, parse_csv

DATA = Path(__file__).resolve().parents[1] / "data"
RECIPE = DATA / "provenance/factory_2025.json"


def _json(obj):
    return (
        json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    ).encode()


def _metrics(rows):
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode()


def _export(files, profile, name, records):
    build_grid(profile, YEAR, records)
    rows = sorted(records)
    fields = COLUMNS if profile == WEATHER else FIELDS[FACTORY]
    columns = ["date", *fields]
    encode, decode = parquet_codec(columns, rows)
    text, parquet = csv_bytes(columns, rows), encode()
    if parse_csv(columns, text) != rows or decode(parquet) != rows:
        raise ValueError(f"{name} did not round-trip")
    files[f"tables/{name}.csv"] = text
    files[f"tables/{name}.parquet"] = parquet
    return {
        "days": len(rows),
        "csv_parquet_equal": True,
        "fields": {
            field: {
                "valid": len(rows) - values.count(None),
                "null": values.count(None),
                "sum": sum(x for x in values if x is not None),
            }
            for field, values in zip(
                fields, zip(*(v for _, v in rows), strict=True), strict=True
            )
        },
    }


def _weather(snapshot):
    if snapshot is None:
        path = DATA / "synthetic_surat_weather_2025.csv"
        raw = path.read_bytes()
        columns = ["date", *FIELDS[WEATHER]]
        records = parse_csv(columns, raw) if raw else []
        if csv_bytes(columns, records) != raw:
            raise ValueError("expected canonical synthetic weather CSV")
        gaps = [
            [day.isoformat(), col, "synthetic_null"]
            for day, row in records
            for col, value in zip(COLUMNS, row, strict=True)
            if value is None
        ]
        return (
            "synthetic_surat_2025",
            records,
            gaps,
            {
                "origin": "synthetic",
                "real_coverage": "pending",
                "source": path.name,
                "sha256": sha256(raw).hexdigest(),
            },
        )
    # A concurrent fetch can atomically replace the path during normalization.
    with snapshot.open("rb") as source:
        raw = read_limited(source)
    records, audit, gaps = load_snapshot(BytesIO(raw))
    return (
        "surat_gfs_era5_2025",
        records,
        gaps,
        {
            "origin": "Open-Meteo archived GFS forecasts and ERA5 reanalysis",
            "credit": "Weather data by https://open-meteo.com/ via NOAA NCEP and Copernicus C3S / ECMWF",
            "licence": "https://creativecommons.org/licenses/by/4.0/",
            "changes": "Selected 09:00 UTC, joined on calendar dates, converted to tenths and calculated errors.",
            "snapshot_sha256": sha256(raw).hexdigest(),
            "requested_point": POINT,
            "requests": audit,
        },
    )


def build(snapshot):
    """Validate every table and prepare all reports before publication."""
    files = {}
    name, records, gaps, source = _weather(snapshot)
    weather = _export(files, WEATHER, name, records)
    metrics, wins = weather_metrics(records)
    paired = {
        str(m["lead_hours"]): m["pairs"]
        for m in metrics
        if m["period"] == "year" and m["cohort"] == "paired"
    }
    weather.update(
        {
            "paired_days_by_lead_hours": paired,
            "common_days": sum(None not in row for _, row in records),
            "missing_date_field_reason": gaps,
            **wins,
        }
    )
    files["reports/weather_metrics.csv"] = _metrics(
        [{"series": name, **m} for m in metrics]
    )
    coverage = {name: weather}
    recipe_bytes = RECIPE.read_bytes()
    recipe = parse_json(recipe_bytes)
    plant_metrics, demo = [], {}
    for plant, rows in generate(recipe).items():
        series = f"{plant}_{YEAR}"
        coverage[series] = _export(files, FACTORY, series, rows)
        plant_metrics.extend({"series": series, **m} for m in factory_metrics(rows))
        demo[series] = erasure_demo(rows)
    files["reports/factory_metrics.csv"] = _metrics(plant_metrics)
    files["reports/erasure.json"] = _json(demo)
    files["reports/coverage.json"] = _json(coverage)
    files["manifest.json"] = _json(
        {
            "year": YEAR,
            "grain": "one Gregorian date per series, ascending",
            "weather": {
                "series": name,
                "columns": ["date", *COLUMNS],
                "unit": "integer tenths of Celsius, nearest tenth with ties away from zero",
                "valid_time": "09:00 UTC (14:30 IST)",
                **source,
            },
            "manufacturing": {
                "origin": "synthetic",
                "cohort": recipe["cohort"],
                "columns": ["date", *FIELDS[FACTORY]],
                "provenance": "data/provenance/factory_2025.json",
                "provenance_sha256": sha256(recipe_bytes).hexdigest(),
            },
            "sha256": {k: sha256(v).hexdigest() for k, v in files.items()},
        }
    )
    return files


def publish(files, out):
    """Publish a complete new directory or verify an identical existing build."""
    if out.exists():
        existing = {
            p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()
        }
        if existing != files.keys() or any(
            (out / key).read_bytes() != value for key, value in files.items()
        ):
            raise ValueError("different output already exists, choose a fresh --out")
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as temp:
        root = Path(temp) / "collection"
        for name, data in files.items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        root.rename(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--snapshot", type=Path, help="checked monthly Open-Meteo snapshot"
    )
    group.add_argument(
        "--synthetic", action="store_true", help="pilot weather only, no live claims"
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        files = build(args.snapshot)
        publish(files, args.out)
    except (ValueError, OSError, EOFError) as exc:
        parser.error(str(exc))
    print("Verified CSV and Parquet for", *json.loads(files["reports/coverage.json"]))


if __name__ == "__main__":
    main()
