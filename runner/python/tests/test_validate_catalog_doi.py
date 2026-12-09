"""DOI check in tools/validate_catalog.py: retries on rate limits, caches, and only a
definite 404 fails. No network: urllib.request.urlopen is replaced."""
from __future__ import annotations

import importlib.util
import io
import sys
import urllib.error
from email.message import Message
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture()
def vc(monkeypatch):
    spec = importlib.util.spec_from_file_location("validate_catalog_under_test",
                                                  ROOT / "tools" / "validate_catalog.py")
    mod = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, mod)   # dataclasses need the module registered
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "_sleep", lambda s: None)
    return mod


class _Resp(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _http_error(url, code, retry_after=None):
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = str(retry_after)
    return urllib.error.HTTPError(url, code, "x", headers, None)


def _script(monkeypatch, mod, answers):
    calls = []

    def fake(req, timeout=None):
        url = req.full_url
        calls.append(url)
        ans = answers(url, len(calls))
        if isinstance(ans, int):
            raise _http_error(url, ans, retry_after=1 if ans == 429 else None)
        return _Resp(b"{}")
    monkeypatch.setattr(mod.urllib.request, "urlopen", fake)
    return calls


def test_retries_through_rate_limit(vc, monkeypatch):
    calls = _script(monkeypatch, vc, lambda url, n: 429 if n <= 2 else "ok")
    ok, msg = vc.check_doi("10.1000/abc", strict=True)
    assert ok and msg.startswith("DOI OK")
    assert len(calls) == 3


def test_persistent_rate_limit_is_unverified_not_failed(vc, monkeypatch):
    calls = _script(monkeypatch, vc, lambda url, n: 429)
    ok, msg = vc.check_doi("10.1000/slow", strict=True)
    assert ok and "not verified" in msg
    assert len(calls) == vc._MAX_TRIES


def test_404_on_both_registries_fails(vc, monkeypatch):
    _script(monkeypatch, vc, lambda url, n: 404)
    ok, msg = vc.check_doi("10.1000/missing", strict=True)
    assert not ok and "HTTP 404" in msg


def test_datacite_fallback(vc, monkeypatch):
    _script(monkeypatch, vc, lambda url, n: 404 if "crossref" in url else "ok")
    ok, msg = vc.check_doi("10.5281/zenodo.1", strict=True)
    assert ok and "DataCite" in msg


def test_same_doi_checked_once(vc, monkeypatch):
    calls = _script(monkeypatch, vc, lambda url, n: "ok")
    for _ in range(3):
        assert vc.check_doi("https://doi.org/10.1016/j.x.2017.06.024", strict=True)[0]
    assert len(calls) == 1
