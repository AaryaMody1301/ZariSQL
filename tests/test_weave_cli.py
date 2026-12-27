"""Exercise the actual file output, including the presentation copies."""

import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageChops


@pytest.fixture(scope="module")
def output(tmp_path_factory):
    out = tmp_path_factory.mktemp("weaves")
    result = subprocess.run(
        [sys.executable, "-B", "-m", "zarisql.weave", "--out", str(out)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return out, result.stdout


@pytest.mark.parametrize(
    ("name", "size"),
    [
        ("surat-2025", (5120, 1920)),
        ("factory-2025", (5120, 1920)),
        ("surat-2024", (5120, 1920)),
        ("preview-lagoon", (1600, 600)),
        ("preview-lac", (1600, 600)),
        ("motif", (1024, 1024)),
    ],
)
def test_clean_opaque_png_and_byte_count(output, name, size):
    out, report = output
    path = out / f"{name}.png"
    raw = path.read_bytes()
    assert f"{path.name}  {size[0]}x{size[1]}  {len(raw)} bytes" in report
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    chunks = []
    while pos < len(raw):
        length = int.from_bytes(raw[pos : pos + 4])
        chunks.append(raw[pos + 4 : pos + 8])
        pos += length + 12
    assert pos == len(raw)
    assert chunks[0] == b"IHDR" and chunks[-1] == b"IEND"
    assert set(chunks[1:-1]) == {b"IDAT"}
    with Image.open(path) as image:
        assert image.size == size
        assert image.mode == "RGB"
        image.verify()


def test_closeup_is_a_nearest_neighbor_copy_of_one_complete_tile(output):
    out, _ = output
    with (
        Image.open(out / "surat-2025.png") as source,
        Image.open(out / "motif.png") as zoom,
    ):
        crop = source.crop((128, 192, 256, 320)).resize(
            (1024, 1024), Image.Resampling.NEAREST
        )
        assert ImageChops.difference(zoom, crop).getbbox() is None


def test_all_artwork_matches_new_renders(output):
    out, _ = output
    saved = Path(__file__).resolve().parents[1] / "artwork"
    for path in out.glob("*.png"):
        with Image.open(path) as new, Image.open(saved / path.name) as old:
            assert new.size == old.size
            assert ImageChops.difference(new, old).getbbox() is None, path.name
