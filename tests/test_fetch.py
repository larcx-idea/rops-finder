"""Fetch logic without the network: page selection, politeness, caching, one live check."""

import gzip
import hashlib
import io
import json
import urllib.error

import pytest

from rops_finder import fetch, wayback


def test_page_kind():
    assert fetch.page_kind("rops.ca.uky.edu/rops/ford-new-holland") == "make"
    assert fetch.page_kind("rops.mgcafe.uky.edu/rops/zetor") == "make"
    assert fetch.page_kind("rops.ca.uky.edu/content/list-rops-suppliers") == "suppliers"
    assert fetch.page_kind("rops.ca.uky.edu/content/instructions-using-guide") == "info"
    assert fetch.page_kind("rops.ca.uky.edu/") == "home"
    for junk in ("rops.ca.uky.edu/rops/gtm.js", "rops.ca.uky.edu/rops/node/10043", "rops.ca.uky.edu/rops/valtra/valmet",
                 "rops.ca.uky.edu/content/gtm.js", "example.com/rops/ford"):
        assert fetch.page_kind(junk) is None, junk


def test_page_key_normalises_scheme_port_and_case():
    assert wayback.page_key("http://rops.ca.uky.edu:80/rops/Ford-New-Holland/") == "rops.ca.uky.edu/rops/ford-new-holland"
    assert wayback.page_key("https://rops.ca.uky.edu/") == "rops.ca.uky.edu/"
    assert wayback.page_key("https://rops.ca.uky.edu") == "rops.ca.uky.edu/"


def test_candidates_keep_only_200_html_before_until_newest_first():
    cdx = {"rows": [
        {"timestamp": "20190630154819", "original": "http://rops.ca.uky.edu/rops/ford-new-holland", "statuscode": "200", "mimetype": "text/html"},
        {"timestamp": "20250813021021", "original": "https://rops.ca.uky.edu/rops/ford-new-holland", "statuscode": "200", "mimetype": "text/html"},
        {"timestamp": "20260101000000", "original": "https://rops.ca.uky.edu/rops/ford-new-holland", "statuscode": "200", "mimetype": "text/html"},
        {"timestamp": "20240101000000", "original": "https://rops.ca.uky.edu/rops/ford-new-holland", "statuscode": "404", "mimetype": "text/html"},
        {"timestamp": "20240101000001", "original": "https://rops.ca.uky.edu/rops/ford-new-holland", "statuscode": "-", "mimetype": "warc/revisit"},
        {"timestamp": "20240101000002", "original": "https://rops.ca.uky.edu/rops/gtm.js", "statuscode": "200", "mimetype": "text/html"},
    ]}
    pages = fetch.candidates_by_page([cdx], until="20251231")
    assert list(pages) == ["rops.ca.uky.edu/rops/ford-new-holland"]
    assert [c["timestamp"] for c in pages["rops.ca.uky.edu/rops/ford-new-holland"]] == ["20250813021021", "20190630154819"]


class FakeResp(io.BytesIO):
    def __init__(self, body, url, status=200, headers=None):
        super().__init__(body)
        self.status = status
        self._url = url
        self.headers = headers or {}

    def geturl(self):
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_fetcher_waits_before_every_request_and_backs_off(monkeypatch):
    sleeps, calls = [], []

    def fake_urlopen(req, timeout):
        calls.append(req.full_url)
        if len(calls) == 1:
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many", {"Retry-After": "120"}, io.BytesIO(b""))
        return FakeResp(b"ok", req.full_url)

    monkeypatch.setattr(wayback.urllib.request, "urlopen", fake_urlopen)
    f = wayback.Fetcher(delay=5, sleep=sleeps.append, log=lambda m: None)
    status, body, _, _ = f.get("https://web.archive.org/x")
    assert (status, body) == (200, b"ok")
    assert len(calls) == 2
    assert sleeps[0] == 5            # polite delay before the first request
    assert 120 in sleeps             # honoured Retry-After over the 30 s default
    assert sleeps.count(5) == 2      # and the polite delay before the retry


def test_fetcher_gives_up_after_retries(monkeypatch):
    def always_503(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 503, "busy", {}, io.BytesIO(b""))

    monkeypatch.setattr(wayback.urllib.request, "urlopen", always_503)
    f = wayback.Fetcher(delay=3, sleep=lambda s: None, log=lambda m: None)
    with pytest.raises(RuntimeError):
        f.get("https://web.archive.org/x")
    assert f.requests_made == len(wayback.BACKOFF_SECONDS) + 1


class FakeFetcher:
    def __init__(self, body, final_url=None, status=200):
        self.body, self.final_url, self.status, self.n = body, final_url, status, 0

    def get(self, url):
        self.n += 1
        return self.status, self.body, self.final_url or url, {}


def test_download_gunzips_hashes_caches_and_records_redirected_timestamp(tmp_path):
    html = b"<html>hello</html>"
    ff = FakeFetcher(gzip.compress(html), final_url="https://web.archive.org/web/20250813021022id_/https://rops.ca.uky.edu/rops/ford-new-holland")
    cap = tmp_path / "captures"
    m = wayback.download_capture(ff, "20250813021021", "https://rops.ca.uky.edu/rops/ford-new-holland", cap)
    assert m["sha256"] == hashlib.sha256(html).hexdigest()
    assert m["timestamp"] == "20250813021022" and m["requested_timestamp"] == "20250813021021"
    assert "20250813021022" in m["capture_url"]
    assert (tmp_path / m["file"]).read_bytes() == html
    again = wayback.download_capture(ff, "20250813021021", "https://rops.ca.uky.edu/rops/ford-new-holland", cap)
    assert ff.n == 1 and again == m  # cached: no second request


def test_download_records_http_errors_without_a_file(tmp_path):
    ff = FakeFetcher(b"", status=404)
    m = wayback.download_capture(ff, "20250813021021", "https://rops.ca.uky.edu/rops/x", tmp_path / "captures")
    assert m["error"] == "HTTP 404" and m["sha256"] is None
    wayback.download_capture(ff, "20250813021021", "https://rops.ca.uky.edu/rops/x", tmp_path / "captures")
    assert ff.n == 1  # a permanent miss is not asked for again


def test_live_check_sends_exactly_one_request(monkeypatch, tmp_path):
    opened = []

    class Opener:
        def open(self, req, timeout):
            opened.append(req.full_url)
            return FakeResp(b"<h1>Under Construction</h1>", req.full_url, headers={"Last-Modified": "Sat, 26 Sep 2026 00:00:00 GMT"})

    monkeypatch.setattr(fetch.urllib.request, "build_opener", lambda *a: Opener())
    res = fetch.live_status_check(tmp_path / "live_status.json")
    assert opened == [fetch.LIVE_URL]
    assert res["under_construction"] is True and res["http_status"] == 200
    assert json.loads((tmp_path / "live_status.json").read_text())["url"] == fetch.LIVE_URL


def test_delay_below_three_seconds_is_refused():
    with pytest.raises(SystemExit):
        fetch.main(["--delay", "1"])
