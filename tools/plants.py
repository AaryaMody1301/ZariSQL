"""Two invented same-day cohorts. Recovery never receives the recipe."""

import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path
from random import Random

from zarisql.contract import FACTORY, build_grid, controls


def generate(recipe):
    if (
        not isinstance(recipe, dict)
        or recipe.get("origin") != "synthetic"
        or recipe.get("generator") != "paired-plants-v1"
        or type(recipe.get("year")) is not int
        or recipe["year"] != 2025
        or recipe.get("plants") != ["synthetic_factory_a", "synthetic_factory_b"]
        or type(recipe.get("seed")) is not int
        or not isinstance(recipe.get("cohort"), str)
        or not recipe["cohort"].strip()
    ):
        raise ValueError("expected a supported synthetic 2025 recipe and cohort")
    rng = Random(recipe["seed"])
    a, b = [], []
    for i in range(365):
        day = date(2025, 1, 1) + timedelta(days=i)
        if day.month == 1:
            produced, inspected, downtime = {
                1: (120, 100, 24),
                2: (950, 900, 33),
                31: (60, 0, 120),
            }.get(day.day, (1040, 1000, 40))
        elif day.month == 2:
            produced, inspected, downtime = 0, 0, 1440
        else:
            inspected = 100 * rng.randint(3, 20)
            produced = inspected + rng.randint(0, 80)
            downtime = rng.randint(0, 120)

        rejected = inspected // 100
        # Deliberately unpaired nulls cannot be matched using marginal counts.
        match (day.month, day.day):
            case (3, 15):
                inspected = None
            case (3, 18):
                rejected = None
            case (5, 18):
                produced = None
            case (11, 24):
                downtime = None
        b.append((day, (produced, inspected, rejected, downtime)))
        # At A, concentrate the first two days' rejections on the first day.
        # These are alternative daily summaries, with no unit-level history.
        if day.day == 2:
            previous, (p, n, r, minutes) = a.pop()
            a.append((previous, (p, n, r + rejected, minutes)))
            rejected = 0
        a.append((day, (produced, inspected, rejected, downtime)))
    return dict(zip(recipe["plants"], (a, b), strict=True))


def erasure_demo(records):
    """Form controls before loss. Compare with withheld values only after recovery."""
    groups = controls(build_grid(FACTORY, 2025, records))
    del groups["year", 0]
    hidden = (date(2025, 1, 2), date(2025, 3, 15))
    # A null row means erasure. Source nulls stay inside a four-element row.
    payload = [
        {str(d): None if d in hidden else row for d, row in records},
        [[axis, i, pairs] for (axis, i), pairs in groups.items()],
    ]
    worker = Path(__file__).resolve().with_name("plant_worker.py")
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(worker)],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            check=True,
            timeout=15,
        )
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"factory recovery failed: {exc.stderr.strip()}") from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError("factory recovery timed out") from exc

    evidence = json.loads(result.stdout)
    truth = {str(d): row for d, row in records if d in hidden}
    if evidence.keys() != truth.keys():
        raise ValueError("factory repair dates differ from erased dates")
    for day, proof in evidence.items():
        proof["recovered"] = tuple(proof["recovered"])
        if proof["recovered"] != truth[day]:
            raise ValueError("factory repair differs from withheld day")
        for key, pairs in proof["residuals"].items():
            proof["residuals"][key] = list(map(tuple, pairs))
    return evidence
