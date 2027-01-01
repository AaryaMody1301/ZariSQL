"""Disposable PNGs for the browser SQL tests. Never serve the reference data."""

import argparse
from datetime import date, timedelta
from pathlib import Path

from PIL import Image

from zarisql.contract import FACTORY, WEATHER
from zarisql.weave import render

from .damage import ART, HOLES, TARGET, erase


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    region = (1280, 1728, 1408, 1856)
    with (
        Image.open(ART / "surat-2025.png") as source,
        erase(source, [TARGET]) as panel,
        Image.open(ART / "day04/four-a.png") as donor,
    ):
        panel.paste(donor.crop(region), region)
        panel.save(out / "conflict.png")
    with Image.open(ART / "factory-2025.png") as source, erase(source, HOLES) as panel:
        panel.save(out / "masked.png")
        panel.paste((20, 20, 20), (4096, 960, 4224, 1088))
        panel.paste((20, 20, 20), region)
        panel.save(out / "lost.png")

    # The two June counts agree, but their non-null masks need not coincide.
    rows = dict.fromkeys(
        (date(2025, 1, 1) + timedelta(days=i) for i in range(365)), (20, 10, 2, 0)
    )
    rows[HOLES[0]] = (20, None, 1, 0)
    rows[HOLES[1]] = (20, 9, None, 0)
    with (
        render(
            FACTORY, 2025, rows.items(), "lac", series="synthetic-factory"
        ) as source,
        erase(source, HOLES) as panel,
    ):
        panel.save(out / "overlap.png")

    # Ties, a source-null interruption, a calendar gap and an empty comparison month.
    year = {}
    for i in range(366):
        d = date(2024, 1, 1) + timedelta(days=i)
        ref = 340 if i < 8 else 300
        year[d] = (
            ref + 10,
            None if d.month == 2 else ref - 10,
            ref + 5,
            None if i == 2 else ref,
        )
    with render(
        WEATHER, 2024, year.items(), "lagoon", series="synthetic-weather"
    ) as source:
        source.save(out / "ties.png")
        hidden = [date(2024, m, d) for m in (1, 3) for d in (6, 7)]
        with erase(source, hidden) as damaged:
            damaged.save(out / "gaps.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    build(parser.parse_args().out)
