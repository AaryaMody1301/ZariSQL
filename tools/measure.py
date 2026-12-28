"""Reversible, in-memory format comparison on the four exact Day 1 calendars."""

from datetime import date
from functools import partial
from io import BytesIO
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from zarisql.contract import FIELDS, WEATHER
from zarisql.datasets import read_records
from zarisql.decode import read_panel
from zarisql.textile import cloth
from zarisql.weave import render

from .tabular import csv_bytes, parquet_codec, parse_csv

DATA = Path(__file__).resolve().parents[1] / "data"


def _palette(profile, year):
    return "lagoon" if profile == WEATHER and year == 2025 else "lac"


def _png(profile, year, records):
    output = BytesIO()
    with render(profile, year, records, _palette(profile, year)) as panel:
        panel.save(output, format="PNG", compress_level=6)
    return output.getvalue()


def _border_cost(profile, year, records, full_bytes):
    """Size-only comparison. Restore the ornament under all 43 control blocks."""
    palette = _palette(profile, year)
    output = BytesIO()
    with (
        render(profile, year, records, palette) as panel,
        cloth(palette, set()) as plain,
    ):
        # Neither strip includes the checked header at their intersection.
        for strip in ((4096, 192, 4224, 1728), (128, 1728, 4096, 1856)):
            panel.paste(plain.crop(strip), strip)
        panel.save(output, format="PNG", compress_level=6)
    size = output.tell()
    output.seek(0)
    report = read_panel(output)
    if (
        report["rows"] != {d.isoformat(): list(row) for d, row in records}
        or any(report["controls"].values())
        or len(report["issues"]) != 43
    ):
        raise ValueError(
            "comparison must omit exactly the controls and preserve every row"
        )
    return {"without_controls_bytes": size, "additional_png_bytes": full_bytes - size}


def _parse_png(raw):
    result = read_panel(BytesIO(raw))
    if result["status"] != "ok":
        raise ValueError(result["issues"])
    return [
        (date.fromisoformat(day), tuple(row)) for day, row in result["rows"].items()
    ]


def _time_format(name, records, encode, decode, repeats):
    enc, dec = [], []
    mismatches = 0
    for _ in range(repeats + 1):
        start = perf_counter_ns()
        raw = encode()
        middle = perf_counter_ns()
        observed = decode(raw)
        end = perf_counter_ns()
        mismatches += abs(len(observed) - len(records))
        mismatches += sum(a != b for a, b in zip(observed, records, strict=False))
        enc.append(middle - start)
        dec.append(end - middle)
    return {
        "format": name,
        "bytes": len(raw),
        "encode_ms": round(median(enc[1:]) / 1e6, 3),
        "decode_ms": round(median(dec[1:]) / 1e6, 3),
        "mismatches": mismatches,
    }


def measurements(repeats=3, cases=None, *, measure_borders=False):
    if cases is None:
        cases = [(p, y) for p in FIELDS for y in (2024, 2025)]
    results = []
    for profile, year in cases:
        path = DATA / f"synthetic_{profile}_{year}.csv"
        records = list(read_records(path, profile))
        columns = ["date", *FIELDS[profile]]
        if csv_bytes(columns, records) != path.read_bytes():
            raise ValueError(f"{path} changed in CSV comparison")
        formats = [
            _time_format(
                "csv",
                records,
                partial(csv_bytes, columns, records),
                partial(parse_csv, columns),
                repeats,
            ),
            _time_format(
                "png",
                records,
                partial(_png, profile, year, records),
                _parse_png,
                repeats,
            ),
        ]
        try:
            import pyarrow
        except ModuleNotFoundError:
            parquet = "unavailable (PyArrow not installed)"
        else:
            parquet = pyarrow.__version__
            formats.append(
                _time_format(
                    "parquet", records, *parquet_codec(columns, records), repeats
                )
            )
        case = {
            "profile": profile,
            "year": year,
            "rows": len(records),
            "repeats": repeats,
            "parquet": parquet,
            "formats": formats,
        }
        if measure_borders:
            full = next(f["bytes"] for f in formats if f["format"] == "png")
            case["gold"] = _border_cost(profile, year, records, full)
        results.append(case)
    return results
