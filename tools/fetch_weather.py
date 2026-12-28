"""Explicit, non-commercial Open-Meteo download. Never run by the offline build."""

import argparse
import gzip
import json
import time
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .surat import SOURCES, parse, read_month, requests

MAX_MONTH = 128_000


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as folder:
        temp = Path(folder) / "pending"
        temp.write_bytes(data)
        temp.replace(path)


def download(spec):
    request = Request(
        spec.url,
        headers={"User-Agent": "ZariSQL/1.0 (non-commercial educational analysis)"},
    )
    for attempt in range(3):
        try:
            with urlopen(request, timeout=25) as response:
                if response.status != 200 or response.url != spec.url:
                    raise ValueError("unexpected HTTP status or redirect")
                raw = response.read(MAX_MONTH + 1)
                if len(raw) > MAX_MONTH:
                    raise ValueError("monthly response too large")
                meta = {
                    "url": spec.url,
                    "retrieved": datetime.now(UTC).isoformat(timespec="seconds"),
                    "status": response.status,
                }
                # Keep original number tokens intact for decimal normalization.
                return (
                    b'{"meta":'
                    + json.dumps(meta).encode()
                    + b',"response":'
                    + raw
                    + b"}"
                )
        except HTTPError as exc:
            exc.close()
            if exc.code not in (500, 502, 503, 504) or attempt == 2:
                raise
        except (URLError, TimeoutError, ConnectionError):
            if attempt == 2:
                raise
        time.sleep(2**attempt)


def acquire(cache, snapshot):
    chunks, grids, gaps = [], {}, 0
    for spec in requests():
        path = cache / f"{spec.model}-{spec.first:%Y-%m}.json"
        cached = path.exists()
        if cached and path.stat().st_size > MAX_MONTH + 1024:
            raise ValueError(f"oversized cache entry {path}")
        chunk = path.read_bytes() if cached else download(spec)
        targets, _ = read_month(spec, parse(chunk), grids=grids)
        expected = spec.days * len(SOURCES[spec.model][1])
        gaps += expected - sum(v is not None for row in targets.values() for v in row)
        if not cached:
            atomic_write(path, chunk)
        chunks.append(chunk)

    data = b"[\n" + b",\n".join(chunks) + b"\n]\n"
    output = BytesIO()
    with gzip.GzipFile(fileobj=output, mode="wb", mtime=0) as archive:
        archive.write(data)
    atomic_write(snapshot, output.getvalue())
    return len(chunks), gaps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache", type=Path, default=Path.home() / ".cache/zarisql/surat"
    )
    parser.add_argument("--snapshot", required=True, type=Path)
    args = parser.parse_args()
    try:
        count, gaps = acquire(args.cache, args.snapshot)
    except (OSError, ValueError) as exc:
        parser.error(
            f"acquisition incomplete ({exc}). Retain valid cached months and retry later."
        )
    print(f"{count} checked monthly responses, {gaps} missing target measurements")


if __name__ == "__main__":
    main()
