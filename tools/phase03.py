"""Create disposable, independent browser inputs and parent-side comparisons."""

import argparse
import json
from binascii import crc_hqx
from calendar import isleap
from dataclasses import asdict
from datetime import date, timedelta
from enum import Enum
from io import BytesIO
from pathlib import Path
from random import Random

from PIL import Image, ImageOps

from zarisql.contract import COLUMNS, FACTORY, WEATHER, series_metadata
from zarisql.decode import DecodeError, read_panel
from zarisql.pixels import BORDER, FLOWER, bit, checked
from zarisql.repair import report_evidence
from zarisql.stitches import header
from zarisql.weave import MEDALLION, MOTIF, STITCHES, _sew, render

from .day03 import ROOT, compare, expected, holdout
from .tabular import csv_bytes, parse_csv


def stripped(panel):
    """Use only RGB bytes and lose all source objects and ancillary chunks."""
    stream = BytesIO()
    with Image.frombytes("RGB", panel.size, panel.tobytes()) as pixels:
        pixels.save(stream, format="PNG", compress_level=1)
    return stream.getvalue()


def vectors(profile, year):
    name = "weather" if profile == WEATHER else "factory"
    raw = (ROOT / f"tests/vectors/visible/{name}.csv").read_bytes()
    selected = parse_csv(["date", *COLUMNS[profile]], raw)
    dates = (date(year, 1, 1) + timedelta(days=i) for i in range(365 + isleap(year)))
    rows = dict.fromkeys(dates, selected[0][1])
    rows.update(selected)
    return list(rows.items())


def packet(body, context=b""):
    return body + crc_hqx(context + body, 65535).to_bytes(2)


def damage(panel, body):
    """Different errors affect different units. Keep other controls usable."""
    panel.paste((20, 20, 20), (384, 448, 512, 576))  # March 3
    panel.putpixel((576, 463), (0, 0, 0))
    panel.paste(ImageOps.mirror(panel.crop((701, 460, 708, 467))), (701, 460))
    invalid = bytes.fromhex("0000000005a1")  # 1441 minutes, with valid CRC
    _sew(panel, 832, 512, MOTIF, packet(invalid, body + b"D\x03\x06"))
    for m, y in ((2, 384), (4, 640)):
        context = body + bytes((77, m))
        data = bytearray(checked(panel.load(), 4160, y, BORDER, context))
        if m == 2:
            data[4] |= 0xF8  # February cannot contain 31 contributions.
        else:
            data[3] ^= 1  # Bounded disagreement with an intact month.
        _sew(panel, 4160, y, MEDALLION, packet(data, context))
    panel.putpixel((558, 1746), (0, 0, 0))
    panel.paste(ImageOps.mirror(panel.crop((683, 1743, 690, 1750))), (683, 1743))


def enrich(report, panel):
    """Translate Python's checked report and grids into portable JSON vectors."""
    year = report["header"]["year"]
    faults = {issue["at"]: issue["code"] for issue in report["issues"]}
    tiles, borders = [], []
    for m in range(1, 13):
        for d in range(1, 32):
            x, y = 192 + 128 * (d - 1), 256 + 128 * (m - 1)
            stamp = f"{year:04}-{m:02}-{d:02}"
            state = faults.get(
                stamp, "direct" if stamp in report["rows"] else "padding"
            )
            tile = {
                "date": stamp,
                "month": m,
                "day": d,
                "center": [x, y],
                "state": state,
                "tips": [],
            }
            if state != "padding":
                tile["tips"] = [[x, y - 49], [x + 49, y], [x, y + 49], [x - 49, y]]
            if state in ("direct", "invalid_value", "bad_check"):
                # Also retain raw, untrusted codes for failed packet checks.
                bits = "".join(
                    str(bit(panel.load(), x + u, y + v)) for u, v in FLOWER[:48]
                )
                tile["codes"] = [int(bits[i : i + 12], 2) for i in range(0, 48, 12)]
            tiles.append(tile)
    groups = []
    for axis, direction, n in [("month", "row", 12), ("day", "column", 31)]:
        for idx in range(1, n + 1):
            center = (
                [4160, 128 + 128 * idx] if axis == "month" else [64 + 128 * idx, 1792]
            )
            state = faults.get(f"{axis}/{idx}", "checked")
            borders.append(
                {"axis": axis, "index": idx, "center": center, "state": state}
            )
            groups.append((direction, idx))
    grids = []
    for grid in report_evidence(report).fields:
        cells = []
        for tile in tiles:
            point = tile["month"], tile["day"]
            value = grid.cells.get(point, "padding")
            cells.append([*point, value.value if isinstance(value, Enum) else value])
        controls = [[*k, *grid.controls[k]] for k in groups if k in grid.controls]
        grids.append(
            {
                "domain": asdict(grid.domain),
                "version": grid.version,
                "cells": cells,
                "controls": controls,
            }
        )
    return dict(**report, tiles=tiles, borders=borders, grids=grids)


def generate(out, seed):
    rng = Random(seed)
    index = {}
    for key, profile, series, year in [
        ("weather", WEATHER, "synthetic-weather", 2072),
        ("factory", FACTORY, "custom-factory", 2099),
        ("pilot", WEATHER, None, 2100),
        ("limits", FACTORY, "synthetic-factory", 2031),
        ("signed", WEATHER, "synthetic-weather", 2032),
        ("damage", FACTORY, "synthetic-factory", 2067),
    ]:
        rows = (
            vectors(profile, year)
            if key in ("limits", "signed")
            else holdout(profile, year, rng.getrandbits(64))
        )
        body = header(profile, year, series=series)[:19]
        with render(
            profile, year, rows, rng.choice(["lac", "lagoon"]), series=series
        ) as panel:
            if key == "damage":
                damage(panel, body)
            raw = stripped(panel)
            report = read_panel(BytesIO(raw))
            if key == "damage":
                assert [i["code"] for i in report["issues"]] == [
                    "erased",
                    "invalid_symbol",
                    "bad_check",
                    "invalid_value",
                    "invalid_control",
                    "control_mismatch",
                    "invalid_symbol",
                    "bad_check",
                ]
            else:
                truth = expected(profile, year, rows)
                if series:
                    truth["header"].update(version=2, **series_metadata(series))
                assert not compare(truth, report), key
            columns = report["header"].get("columns") or [
                "date",
                *[f["name"] for f in report["header"]["fields"]],
            ]
            verified = [
                (date.fromisoformat(d), row) for d, row in report["rows"].items()
            ]
            (out / f"{key}.csv").write_bytes(csv_bytes(columns, verified))
            with panel.crop((128, 192, 256, 320)).convert("RGBA") as tile:
                (out / f"{key}.rgba").write_bytes(tile.tobytes())
            (out / f"{key}.json").write_text(
                json.dumps(enrich(report, panel)), encoding="utf-8"
            )
            opposite = "weather" if profile == FACTORY else "factory"
            name = f"{opposite}-1900-{rng.getrandbits(64):016x}.png"
            (out / name).write_bytes(raw)
            index[key] = name
            if key == "weather":
                for bad, invalid in rejections(panel, body):
                    try:
                        read_panel(BytesIO(invalid))
                    except DecodeError:
                        (out / f"{bad}.png").write_bytes(invalid)
                    else:
                        raise AssertionError(f"reference accepted {bad}")
    (out / "index.json").write_text(json.dumps(index), encoding="utf-8")


def rejections(panel, body):
    for label, offset, value in [
        ("version", 4, 8),
        ("profile", 5, 9),
        ("mode", 9, 2),
        ("target", 16, 0),
    ]:
        changed = bytearray(body)
        changed[offset] = value
        with panel.copy() as copy:
            _sew(copy, 4160, 1792, MEDALLION, packet(changed))
            yield label, stripped(copy)
    for label, x, y, slope in [
        ("compass", 64, 88, 0),
        ("marker", 192, 256, 1),
        ("padding", 3904, 384, 0),
    ]:
        with panel.copy() as copy:
            copy.paste(STITCHES[slope], (x - 3, y - 3))
            yield label, stripped(copy)
    for angle in (90, 180):
        with panel.rotate(angle, expand=True) as copy:
            yield f"turn{angle}", stripped(copy)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    args.out.mkdir()
    generate(args.out, args.seed)
