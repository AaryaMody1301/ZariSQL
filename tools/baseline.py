"""Measure a committed ZariSQL tree in a temporary directory, offline."""

import csv
import json
import os
import platform
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from xml.etree import ElementTree
from zipfile import ZipFile


def inventory(root):
    sizes = {}
    for name in ("zarisql", "tools", "tests"):
        files = [p.read_bytes() for p in (root / name).rglob("*.py")]
        sizes[name] = {
            "files": len(files),
            "lines": sum(len(f.splitlines()) for f in files),
            "bytes": sum(map(len, files)),
        }
    fixtures = {}
    for path in sorted((root / "data").glob("*.csv")):
        with path.open(encoding="utf-8", newline="") as stream:
            reader = csv.reader(stream)
            columns = next(reader)
            rows = list(reader)
        fixtures[path.name] = {
            "columns": columns,
            "rows": len(rows),
            "empty_fields": sum(r.count("") for r in rows),
            "bytes": path.stat().st_size,
        }
    return {"python_source": sizes, "fixtures": fixtures}


def measure(root, work):
    def run(module, *args):
        subprocess.run(
            [sys.executable, "-B", "-m", module, *args],
            cwd=root,
            env=dict(
                os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONHASHSEED="0"
            ),
            check=True,
            stdout=sys.stderr,
        )

    # The historical tree has no wheel. Time its actual fixture build,
    # including three process starts and writes, excluding comparisons.
    elapsed = []
    for i in range(3):
        output = work / f"build{i}"
        data, images = output / "data", output / "artwork"
        start = perf_counter_ns()
        run("zarisql", "generate", data)
        run("zarisql", "validate", data)
        run("zarisql.weave", "--data", data, "--out", images)
        elapsed.append(round((perf_counter_ns() - start) / 1e6, 3))
        for folder, pattern in [(data, "*.csv"), (images, "*.png")]:
            expected = {
                f.name: f.read_bytes() for f in (root / folder.name).glob(pattern)
            }
            if (
                not expected
                or {f.name: f.read_bytes() for f in folder.glob(pattern)} != expected
            ):
                raise ValueError(f"{folder.name} differs from the selected revision")

    run(
        "coverage",
        "run",
        "--branch",
        "--source=zarisql",
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        "-W",
        "error",
        "--junitxml=tests.xml",
    )
    run("coverage", "json", "-o", "coverage.json")
    suite = ElementTree.parse(root / "tests.xml").getroot().find("testsuite")
    counts = {k: int(suite.get(k)) for k in ("tests", "errors", "failures", "skipped")}
    counts["passed"] = (
        counts["tests"] - counts["errors"] - counts["failures"] - counts["skipped"]
    )
    totals = json.loads((root / "coverage.json").read_text())["totals"]
    return {
        "build_ms": elapsed,
        "median_build_ms": median(elapsed),
        "pytest": counts,
        "coverage_zarisql_parent_only": {
            k: totals[k]
            for k in (
                "covered_lines",
                "num_statements",
                "covered_branches",
                "num_branches",
            )
        },
    }


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m tools.baseline REVISION")
    revision = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", sys.argv[1] + "^{commit}"],
        text=True,
    ).strip()
    packages = ("Pillow", "pytest", "coverage", "DuckDB", "pyarrow")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        root = work / "source"
        archive = work / "tree.zip"
        subprocess.run(
            ["git", "archive", "--format=zip", "-o", archive, revision], check=True
        )
        with ZipFile(archive) as z:
            z.extractall(root)
        report = {
            "commit": revision,
            "host": [platform.system(), platform.machine(), platform.python_version()],
            "packages": {key: version(key) for key in packages},
            **inventory(root),
            **measure(root, work),
        }
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
