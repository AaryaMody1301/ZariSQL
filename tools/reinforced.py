"""Compare the two basic witnesses with separately woven W1 controls."""

from binascii import crc_hqx
from datetime import date
from io import BytesIO

from PIL import Image

from zarisql.contract import FIELDS, WEATHER, field_bounds
from zarisql.pairs import solve_pair
from zarisql.stitches import header
from zarisql.weave import MEDALLION, _sew, render

from .damage import HOLES, _witness, completions, erase, require
from .day03 import isolated_read


def _weighted(records, month):
    rows = [(d.day, row) for d, row in records.items() if d.month == month]
    pairs = []
    for i in range(4):
        known = [(j, row[i]) for j, row in rows if row[i] is not None]
        pairs.append([sum(j * v for j, v in known), sum(j for j, _ in known)])
    return pairs


def _reinforce(panel, records):
    # Replace only the decorative right rail before damage. The W1
    # medallions have their own month tags and checks bound to the header.
    prefix = header(WEATHER, 2025)[:-2]
    for m in range(1, 13):
        word = 0
        for total, validity in _weighted(records, m):
            require(
                -(1 << 21) <= total < 1 << 21 and 0 <= validity < 512, "W1 overflow"
            )
            word = (word << 31) | ((total & 0x3FFFFF) << 9) | validity
        payload = b"W1" + bytes([m]) + (word << 4).to_bytes(16)
        packet = payload + crc_hqx(prefix + payload, 65535).to_bytes(2)
        _sew(panel, 5056, 256 + 128 * (m - 1), MEDALLION, packet)


def _repair(report):
    """Use the observed rows, ordinary controls and W1 controls alone."""
    profile = report["header"]["profile"]
    visible = {date.fromisoformat(k): tuple(v) for k, v in report["rows"].items()}
    gaps = {}
    for issue in report["issues"]:
        require(issue["code"] == "erased", "W1 trial requires addressable erasures")
        day = date.fromisoformat(issue["at"])
        gaps.setdefault(day.month, []).append(day)
    repairs = {}
    for m, days in gaps.items():
        days.sort()
        positions = tuple(d.day for d in days)
        fields = []
        for i, name in enumerate(FIELDS[profile]):
            total, count = report["controls"]["month"][str(m)][i]
            weighted, validity = report["weighted"][str(m)][i]
            for day, row in visible.items():
                if day.month == m and row[i] is not None:
                    total -= row[i]
                    count -= 1
                    weighted -= day.day * row[i]
                    validity -= day.day
            fields.append(
                solve_pair(
                    positions,
                    (total, count),
                    (weighted, validity),
                    field_bounds(profile, name),
                )
            )
        repairs.update(zip(days, zip(*fields, strict=True), strict=True))
    complete = visible | repairs
    _witness(report, profile, report["header"]["year"], complete, repairs)
    for m in range(1, 13):
        require(_weighted(complete, m) == report["weighted"][str(m)], "W1 check failed")
    return repairs


def _size(panel):
    stream = BytesIO()
    panel.save(stream, format="PNG", compress_level=6)
    return stream.tell()


def reinforced_trials(out):
    results = []
    for label, truth in zip(("a", "b"), completions(), strict=True):
        path = out / f"weighted-{label}.png"
        with render(WEATHER, 2025, truth.items(), "lagoon") as panel:
            basic_size = _size(panel)
            _reinforce(panel, truth)
            reinforced_size = _size(panel)
            with erase(panel, HOLES) as damaged:
                damaged.save(path)
        with Image.open(path) as image:
            report = isolated_read(image, weighted=True)
        repairs = _repair(report)
        require(set(repairs) == set(HOLES), "unexpected repaired coordinates")
        wrong = sum(
            value != truth[d][i]
            for d, row in repairs.items()
            for i, value in enumerate(row)
        )
        require(wrong == 0, "weighted result differs from withheld truth")
        results.append(
            {
                "file": path.name,
                "control_bytes": 12 * 21,
                "intact_basic_bytes": basic_size,
                "intact_weighted_bytes": reinforced_size,
                "extra_png_bytes": reinforced_size - basic_size,
                "damaged_bytes": path.stat().st_size,
                "recovered": sum(map(len, repairs.values())),
                "silent_wrong": wrong,
                "values_tenths": [repairs[d][0] for d in HOLES],
            }
        )
    return results
