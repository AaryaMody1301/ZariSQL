"""The live adapter is tested with local response doubles only."""

import json
from io import BytesIO
from urllib.error import HTTPError

import pytest

from tools import fetch_weather as fetch
from tools.surat import SOURCES, load_snapshot, requests


def fake_month(spec):
    fields = SOURCES[spec.model][1]
    return json.dumps(
        {
            "latitude": 21.17,
            "longitude": 72.83,
            "elevation": 17,
            "utc_offset_seconds": 0,
            "timezone": "GMT",
            "hourly_units": {"time": "iso8601", **dict.fromkeys(fields, "°C")},
            "hourly": {
                "time": [f"{spec.first}T09:00"],
                **{key: [-0.15] for key in fields},
            },
        }
    ).encode()


def reply(url, raw, status=200):
    stream = BytesIO(raw)
    stream.url = url
    stream.status = status
    return stream


def test_monthly_fetch_is_resumable_validated_and_byte_stable(tmp_path, monkeypatch):
    cache, dest = tmp_path / "outside", tmp_path / "snapshot.gz"
    payloads = {s.url: fake_month(s) for s in requests()}
    calls = []

    def read(request, timeout):
        assert 0 < timeout <= 30
        calls.append(request.full_url)
        data = b"{}" if len(calls) == 3 else payloads[request.full_url]
        return reply(request.full_url, data)

    monkeypatch.setattr(fetch, "urlopen", read)
    with pytest.raises(ValueError):
        fetch.acquire(cache, dest)
    assert not dest.exists()
    assert len(list(cache.glob("*.json"))) == 2
    assert fetch.acquire(cache, dest) == (24, (365 - 12) * 4)
    assert len(calls) == 25
    assert set(calls) == payloads.keys()
    raw = dest.read_bytes()
    assert load_snapshot(dest)[0][0][1] == (-2,) * 4
    monkeypatch.setattr(fetch, "urlopen", lambda *a, **k: pytest.fail("cache miss"))
    fetch.acquire(cache, dest)
    assert dest.read_bytes() == raw
    next(cache.glob("*.json")).write_bytes(b"{}")
    with pytest.raises(ValueError):
        fetch.acquire(cache, dest)
    assert dest.read_bytes() == raw


@pytest.mark.parametrize(
    ("code", "attempts"), [(429, 1), (404, 1), (503, 3), (None, 3)]
)
def test_status_and_timeout_retries_are_bounded(monkeypatch, code, attempts):
    sleeps, calls = [], []

    def fail(request, timeout):
        calls.append(request.full_url)
        if code is None:
            raise TimeoutError
        raise HTTPError(request.full_url, code, "test", {}, None)

    monkeypatch.setattr(fetch, "urlopen", fail)
    monkeypatch.setattr(fetch.time, "sleep", sleeps.append)
    with pytest.raises(OSError):
        fetch.download(requests()[0])
    assert len(calls) == attempts
    assert sleeps == [1, 2][: attempts - 1]


@pytest.mark.parametrize("fault", ["redirect", "error", "oversize"])
def test_bad_responses_never_reach_cache(tmp_path, monkeypatch, fault):
    def read(request, timeout):
        url = request.full_url if fault != "redirect" else "https://example.invalid/"
        raw = b"x" * (fetch.MAX_MONTH + 1) if fault == "oversize" else b"{}"
        return reply(url, raw, 403 if fault == "error" else 200)

    monkeypatch.setattr(fetch, "urlopen", read)
    with pytest.raises(ValueError):
        fetch.acquire(tmp_path, tmp_path / "snapshot.gz")
    assert not list(tmp_path.iterdir())
