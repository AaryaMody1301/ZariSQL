"""Reversible, in-memory format comparison on the four exact Day 1 calendars."""

import csv
from datetime import date
from functools import partial
from io import BytesIO, StringIO
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from zarisql.contract import FIELDS, WEATHER
from zarisql.datasets import read_records
from zarisql.decode import read_panel
from zarisql.textile import cloth
from zarisql.weave import render

DATA = Path(__file__).resolve().parents[1] / "data"


def _csv(columns, records):
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(columns)
    for day, values in records:
        writer.writerow((day, *values))
    return output.getvalue().encode("utf-8")


def _parse_csv(columns, raw):
    reader = csv.reader(StringIO(raw.decode("utf-8")), strict=True)
    if next(reader) != columns:
        raise ValueError("CSV columns changed")
    return [
        (date.fromisoformat(day), tuple(int(v) if v else None for v in row))
        for day, *row in reader
    ]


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


def _parquet(columns, records):
    import pyarrow as pa
    import pyarrow.parquet as pq

    def encode():
        arrays = [pa.array([d for d, _ in records], type=pa.date32())]
        for col in zip(*(row for _, row in records), strict=True):
            arrays.append(pa.array(col, type=pa.int16()))
        table = pa.Table.from_arrays(arrays, names=columns)
        output = BytesIO()
        pq.write_table(
            table,
            output,
            compression="zstd",
            compression_level=3,
            use_dictionary=False,
            row_group_size=len(records),
        )
        return output.getvalue()

    def decode(raw):
        table = pq.read_table(BytesIO(raw), use_threads=False)
        if table.column_names != columns:
            raise ValueError("Parquet columns changed")
        return [
            (day, tuple(row))
            for day, *row in zip(*(c.to_pylist() for c in table.columns), strict=True)
        ]

    return encode, decode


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
        if _csv(columns, records) != path.read_bytes():
            raise ValueError(f"{path} changed in CSV comparison")
        formats = [
            _time_format(
                "csv",
                records,
                partial(_csv, columns, records),
                partial(_parse_csv, columns),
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
                _time_format("parquet", records, *_parquet(columns, records), repeats)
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
