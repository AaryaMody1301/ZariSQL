"""Exercise the source and the installable artifact without optional packages."""

import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]

# -I removes the checkout and user paths. -S disables all site packages.
# Audit attempted imports as well as modules left loaded at the end.
PROBE = """
import sys
sys.path.insert(0, ".")
blocked = {"PIL", "cv2", "numpy", "sqlite3", "_sqlite3", "duckdb", "pyarrow",
           "tkinter", "socket", "_socket", "urllib", "http", "requests"}
allowed = {"zarisql", "zarisql.contract", "zarisql.repair", "tools", "tools.smoke"}
def check(name):
    root = name.partition(".")[0]
    if root in blocked or (root in ("zarisql", "tools") and name not in allowed
                           and name != "zarisql.core" and not name.startswith("zarisql.core.")):
        raise AssertionError(name)
def audit(event, args):
    if event == "import":
        check(args[0])
sys.addaudithook(audit)
from zarisql.core import Domain, Gap, Grid, solve
result = solve(Grid(Domain("delta", -5, 5), {(0, 2): Gap.ERASED}, {("row", 0): (-4, 1)}))
assert result[0, 2].value == -4
assert "zarisql.repair" not in sys.modules and "zarisql.contract" not in sys.modules
if len(sys.argv) > 1:
    from tools.smoke import balance, factory
    assert balance().value == 375
    row = factory()
    assert all(f.state == "recovered" for f in row)
    assert tuple(f.value for f in row) == (51, 50, 3, None)
    assert row[-1].source_null is True
for name in sys.modules:
    check(name)
"""


def probe(directory, *args):
    subprocess.run(
        [sys.executable, "-I", "-S", "-B", "-c", PROBE, *args],
        cwd=directory,
        check=True,
        timeout=20,
    )


def test_examples_in_empty_directory_with_only_the_numeric_sources(tmp_path):
    package = tmp_path / "zarisql"
    shutil.copytree(
        ROOT / "zarisql/core",
        package / "core",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    for name in ("__init__", "contract", "repair"):
        shutil.copyfile(ROOT / f"zarisql/{name}.py", package / f"{name}.py")
    (tmp_path / "tools").mkdir()
    shutil.copyfile(ROOT / "tools/smoke.py", tmp_path / "tools/smoke.py")
    probe(tmp_path, "examples")


def test_offline_wheel_contains_only_the_neutral_engine(tmp_path):
    # Build from a clean copy, even if a developer built another version locally.
    work, install = tmp_path / "build", tmp_path / "install"
    shutil.copytree(
        ROOT / "zarisql", work / "zarisql", ignore=shutil.ignore_patterns("__pycache__")
    )
    shutil.copyfile(ROOT / "pyproject.toml", work / "pyproject.toml")
    subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            "from setuptools.build_meta import build_wheel; build_wheel('.')",
        ],
        cwd=work,
        check=True,
        timeout=60,
    )
    (wheel,) = work.glob("*.whl")
    with ZipFile(wheel) as archive:
        expected = {
            f"zarisql/core/{name}.py"
            for name in ("__init__", "model", "pairs", "solver")
        }
        for name in archive.namelist():
            if ".dist-info/" in name:
                assert name.split("/")[-1] in {
                    "METADATA",
                    "WHEEL",
                    "RECORD",
                    "top_level.txt",
                }
                if name.endswith("METADATA"):
                    assert b"Requires-Dist:" not in archive.read(name)
            else:
                expected.remove(name)
        assert not expected
        archive.extractall(install)
    probe(install)
