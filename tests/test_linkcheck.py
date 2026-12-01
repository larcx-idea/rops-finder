"""Link check classification without the network. Only strong evidence may say 'dead', and a
parked or moved domain must never read 'answered'.

The justtractorparts.com cases are the reviewer's repro (2026-12-01): the Hercules distributor's
address the guide listed. curl -I got a 302 to an unrelated site; another client got a 302 to a
numbered parking subdomain with a token; from Dec 2022 to 2023 the address answered 200 with a
domain-parking frameset ("Click here to proceed").
"""

import io
import socket
import urllib.error
from pathlib import Path

import pytest

from rops_finder import linkcheck

FIX = Path(__file__).parent / "fixtures"
PARKED_BODY = (FIX / "parked_frameset.html").read_bytes()
SHOP_BODY = b"<html><head><title>Just Tractor Parts</title></head><body>Hercules ROPS ... shopping cart</body></html>"


def fake(routes, calls=None):
    """routes: {(method, url): (status, headers, body) | Exception}. A missing route fails the test,
    so nothing outside the table can be fetched."""

    def _request(url, method, timeout, max_bytes=0):
        if calls is not None:
            calls.append((method, url))
        assert method in ("HEAD", "GET")
        key = (method, url)
        if key not in routes:
            raise AssertionError(f"unexpected request {key}")
        r = routes[key]
        if isinstance(r, BaseException):
            raise r
        status, headers, body = r
        return status, headers, body[:max_bytes] if (method == "GET" and max_bytes) else b""

    return _request


def check(monkeypatch, url, routes, calls=None):
    monkeypatch.setattr(linkcheck, "_request", fake(routes, calls))
    return linkcheck.check_url(url, timeout=1)


JTP = "http://justtractorparts.com/"


def test_jtp_redirect_to_unrelated_site_is_moved_and_target_never_fetched(monkeypatch):
    calls = []
    res = check(monkeypatch, JTP, {("HEAD", JTP): (302, {"Location": "http://surveymrs.com"}, b"")}, calls)
    assert res["result"] == "moved"
    assert "another site" in res["error"]
    assert calls == [("HEAD", JTP)]  # the unrelated site is not contacted


def test_jtp_redirect_to_parking_subdomain_is_parked(monkeypatch):
    res = check(monkeypatch, JTP, {("HEAD", JTP): (302, {"Location": "http://ww547.justtractorparts.com/?tkn=19vnMT3S"}, b"")})
    assert res["result"] == "parked"


def test_jtp_wayback_2024_redirect_is_parked(monkeypatch):
    loc = "http://ww25.justtractorparts.com/?subid1=20240329-2037-3064-9841-8d186f442f4b"
    res = check(monkeypatch, JTP, {("HEAD", JTP): (302, {"Location": loc}, b"")})
    assert res["result"] == "parked"


def test_jtp_2022_parking_page_answering_200_is_parked_not_answered(monkeypatch):
    res = check(monkeypatch, JTP, {("HEAD", JTP): (200, {}, b""), ("GET", JTP): (200, {}, PARKED_BODY)})
    assert res["result"] == "parked"


def test_jtp_2022_shop_page_answered(monkeypatch):
    res = check(monkeypatch, JTP, {("HEAD", JTP): (200, {}, b""), ("GET", JTP): (200, {}, SHOP_BODY)})
    assert res["result"] == "answered"


def test_jtp_timeout_reads_check_not_answered(monkeypatch):
    res = check(monkeypatch, JTP, {("HEAD", JTP): TimeoutError("timed out")})
    assert res["result"] == "check"


@pytest.mark.parametrize(
    "url,hops,result",
    [
        # same site: scheme and www changes are followed
        ("http://www.fredricksequipment.com/", [("http://www.fredricksequipment.com/", "https://www.fredricksequipment.com/")], "answered"),
        ("http://www.ibullmfg.com/", [("http://www.ibullmfg.com/", "https://ibullmfg.com/")], "answered"),
        ("http://example.co.uk/", [("http://example.co.uk/", "https://shop.example.co.uk/")], "answered"),
        # another registrable domain: front page -> moved, deep link -> check
        ("http://example.com/", [("http://example.com/", "https://other-company.com/")], "moved"),
        ("http://example.co.uk/", [("http://example.co.uk/", "https://another.co.uk/")], "moved"),
        ("http://example.com/products/rops.html", [("http://example.com/products/rops.html", "https://other-company.com/")], "check"),
        # a parking address anywhere in the chain
        ("http://example.com/", [("http://example.com/", "https://www.example.com/"), ("https://www.example.com/", "http://ww12.example.com/?tkn=abc")], "parked"),
    ],
)
def test_redirect_chains(monkeypatch, url, hops, result):
    routes = {("HEAD", a): (301, {"Location": b}, b"") for a, b in hops}
    final = hops[-1][1]
    routes[("HEAD", final)] = (200, {}, b"")
    routes[("GET", final)] = (200, {}, b"<html><body>Welcome to our tractor parts store</body></html>")
    assert check(monkeypatch, url, routes)["result"] == result


def test_relative_redirect_is_resolved(monkeypatch):
    routes = {("HEAD", "http://example.com/"): (302, {"location": "/home"}, b""),
              ("HEAD", "http://example.com/home"): (200, {}, b""),
              ("GET", "http://example.com/home"): (200, {}, b"<p>ROPS</p>")}
    assert check(monkeypatch, "http://example.com/", routes)["result"] == "answered"


def test_redirect_loop_is_check(monkeypatch):
    routes = {("HEAD", "http://example.com/"): (302, {"Location": "http://example.com/a"}, b""),
              ("HEAD", "http://example.com/a"): (302, {"Location": "http://example.com/"}, b"")}
    res = check(monkeypatch, "http://example.com/", routes)
    assert res["result"] == "check"
    assert "redirects" in res["error"]


def test_get_that_goes_elsewhere_is_not_answered(monkeypatch):
    routes = {("HEAD", "http://example.com/"): (200, {}, b""),
              ("GET", "http://example.com/"): (302, {"Location": "http://surveymrs.com"}, b"")}
    assert check(monkeypatch, "http://example.com/", routes)["result"] == "moved"


@pytest.mark.parametrize(
    "body",
    [
        PARKED_BODY,
        b"<html><body><h1>This domain is for sale!</h1></body></html>",
        b"<html><body>Buy this domain. Contact us.</body></html>",
        b"<html><script src='//www.sedoparking.com/frmpark/x.js'></script></html>",
        b"<html><body>This domain has expired. Renew now.</body></html>",
    ],
)
def test_parking_bodies(monkeypatch, body):
    routes = {("HEAD", "http://example.com/"): (200, {}, b""), ("GET", "http://example.com/"): (200, {}, body)}
    assert check(monkeypatch, "http://example.com/", routes)["result"] == "parked"


def dns_error():
    return urllib.error.URLError(socket.gaierror(8, "nodename nor servname provided"))


@pytest.mark.parametrize(
    "url,status_or_exc,result",
    [
        ("http://example.com/", "dns", "dead"),
        ("http://example.com/deep/page.aspx", "dns", "dead"),
        ("http://example.com/", 404, "dead"),
        ("https://www.example.com/home.aspx", 410, "dead"),
        ("http://www.kubota.com/priorproduct/GrayMarketFindOut.aspx", 404, "check"),  # page moved, company did not
        ("http://example.com/", 405, "check"),  # server refuses HEAD
        ("http://example.com/", 403, "check"),
        ("http://example.com/", 503, "check"),
        ("http://example.com/", "timeout", "check"),
        ("http://example.com/", "refused", "check"),
    ],
)
def test_status_classification(monkeypatch, url, status_or_exc, result):
    if status_or_exc == "dns":
        r = dns_error()
    elif status_or_exc == "timeout":
        r = TimeoutError("timed out")
    elif status_or_exc == "refused":
        r = ConnectionRefusedError("refused")
    else:
        r = (status_or_exc, {}, b"")
    assert check(monkeypatch, url, {("HEAD", url): r})["result"] == result


def test_dns_failure_on_a_redirect_target_is_not_dead(monkeypatch):
    routes = {("HEAD", "http://example.com/"): (301, {"Location": "http://shop.example.com/"}, b""),
              ("HEAD", "http://shop.example.com/"): dns_error()}
    assert check(monkeypatch, "http://example.com/", routes)["result"] == "check"


def test_registrable_domain():
    assert linkcheck.registrable_domain("www.bare-co.com") == "bare-co.com"
    assert linkcheck.registrable_domain("ww547.justtractorparts.com") == "justtractorparts.com"
    assert linkcheck.registrable_domain("shop.example.co.uk") == "example.co.uk"
    assert linkcheck.registrable_domain("surveymrs.com") != linkcheck.registrable_domain("justtractorparts.com")


def test_real_request_function_never_follows_redirects(monkeypatch):
    """_request uses an opener whose redirect handler refuses to follow, so a 302 comes back as a status."""

    class FakeOpener:
        def open(self, req, timeout):
            assert req.get_method() == "HEAD"
            raise urllib.error.HTTPError(req.full_url, 302, "Found", {"Location": "http://surveymrs.com"}, io.BytesIO(b""))

    seen = []
    monkeypatch.setattr(linkcheck.urllib.request, "build_opener", lambda h: seen.append(h) or FakeOpener())
    status, headers, _ = linkcheck._request(JTP, "HEAD", 1)
    assert status == 302 and headers["Location"] == "http://surveymrs.com"
    assert seen == [linkcheck._NoRedirect]
    assert linkcheck._NoRedirect().redirect_request(None, None, 302, "", {}, "http://x") is None
