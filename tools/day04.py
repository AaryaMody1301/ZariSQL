"""Run the Day 4 synthetic recovery experiments locally and print JSON evidence."""

import argparse
import json
from pathlib import Path

from zarisql.contract import FIELDS

from .damage import damage_trials, require
from .grids import grid_trials
from .reinforced import reinforced_trials


def run(out):
    grids = [grid_trials(profile, year) for profile in FIELDS for year in (2024, 2025)]
    for group in grids:
        for mask in ("months", "dates"):
            counts = group[mask]
            require(
                counts["recovered"] == (366 if group["year"] == 2024 else 365) * 4
                and not counts["silent_wrong"],
                "numeric grid failed",
            )
    basic = damage_trials(out)
    return {"grids": grids, "basic": basic, "weighted": reinforced_trials(out)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("artwork/day04"))
    args = parser.parse_args()
    print(json.dumps(run(args.out), indent=2))


if __name__ == "__main__":
    main()
