"""Check whether supplier websites listed in the guide still look like the supplier's site.

    python scripts/linkcheck.py      # reads data/suppliers.csv, writes data/links.csv, then rebuilds data/

Per URL it sends HEAD requests and follows redirects itself, one hop at a time
(at most 5). It never follows a redirect to another site. When a page answers
2xx it sends one GET for the first 64 KB of that page, only to look for
domain-parking text. Nothing else is fetched.

Result per URL:
- answered  the site's own page answered 2xx, with no sign of domain parking
- parked    a domain-parking page ("Click here to proceed", a "domain for sale" page,
            parking-service markup), or a redirect to a parking address (ww25.example.com/?subid1=...)
- moved     the site's front page now redirects to a different site (another registrable domain)
- dead      the host name no longer resolves, or the site's front page is 404 / 410
- check     anything else: a deep link that is 404 or redirects to another site (the page
            moved; the company may not have), timeouts, 403, 405 (some servers refuse HEAD),
            429, 5xx, TLS errors, too many redirects

"parked", "moved" and "dead" make the supplier read UNKNOWN, never "gone for
sure". The page keeps two things apart: a parked or moved address means the
ordering route the guide gave (often a distributor's site) may be gone, which
alone does not show whether the maker still sells ROPS; only "dead" (every address
fails) says the supplier "may be out of business". "answered" proves nothing
about whether the kit is still sold. A domain can be parked in ways this check
cannot see, so data/link_evidence.csv also records hand-checked web-archive
evidence (see rops_finder/build.py); that file can only make a supplier read
less certain, never more.
"""

from __future__ import annotations

import argparse
import csv
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import USER_AGENT
from .wayback import utc_now

COLUMNS = ["url", "result", "http_status", "final_url", "error", "checked_at"]
RESULTS = ("answered", "parked", "moved", "dead", "check")
MAX_HOPS = 5
BODY_BYTES = 65536
REDIRECT_CODES = (301, 302, 303, 307, 308)

# Two-label public suffixes common enough to matter here. Without a full Public
# Suffix List, a redirect counts as "same site" only when the registrable
# domain (last two labels, or three for these) matches exactly.
MULTI_LABEL_SUFFIXES = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "me.uk", "com.au", "net.au", "org.au", "co.nz", "org.nz",
    "co.jp", "ne.jp", "com.br", "com.mx", "co.za", "com.cn", "com.ar", "co.in", "com.tr",
}

# Parking services send visitors to numbered subdomains of the parked name
# ("ww25.example.com", "ww547.example.com") with a tracking token.
PARKING_HOST_RE = re.compile(r"^ww\d+\.", re.I)
PARKING_QUERY_RE = re.compile(r"(?:^|&)(?:tkn|subid1|_opnslfp)=", re.I)
# Text and markup seen on domain-parking pages. "data-adblockkey" and
# "Click here to proceed" are what justtractorparts.com served from Dec 2022
# (tests/fixtures/parked_frameset.html).
PARKING_BODY_RE = re.compile(
    r"data-adblockkey"
    r"|click\s+here\s+to\s+proceed"
    r"|this\s+domain\s+(?:name\s+)?(?:is|may\s+be)\s+for\s+sale"
    r"|(?:buy|make\s+an\s+offer\s+on)\s+this\s+domain"
    r"|this\s+domain\s+(?:has\s+expired|is\s+parked)"
    r"|domain\s+(?:is\s+)?parked\s+(?:free|by)"
    r"|sedoparking|parkingcrew|bodis\.com|parklogic|hugedomains\.com|afternic\.com|dan\.com/buy-domain",
    re.I,
)


def is_site_root(url: str) -> bool:
    """True for a site's front page (``/``, ``/index.html``, ``/home.aspx``...), false for a deep link."""
    path = urllib.parse.urlsplit(url).path
    return path in ("", "/") or bool(re.fullmatch(r"/(home|index|default)\.(aspx?|html?|php)", path, re.I))


def host_of(url: str) -> str:
    return (urllib.parse.urlsplit(url).hostname or "").lower().rstrip(".")


def registrable_domain(host: str) -> str:
    """'www.bare-co.com' -> 'bare-co.com'; 'shop.example.co.uk' -> 'example.co.uk'."""
    labels = [x for x in (host or "").lower().rstrip(".").split(".") if x]
    if len(labels) >= 3 and ".".join(labels[-2:]) in MULTI_LABEL_SUFFIXES:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def is_parking_url(url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    return bool(PARKING_HOST_RE.match(parts.hostname or "")) or bool(PARKING_QUERY_RE.search(parts.query or ""))


def looks_parked(body: bytes) -> bool:
    return bool(PARKING_BODY_RE.search(body.decode("utf-8", errors="replace")))


def classify_error(exc: BaseException) -> str:
    reason = getattr(exc, "reason", exc)
    if isinstance(reason, socket.gaierror):
        return "dead"
    return "check"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _request(url: str, method: str, timeout: float, max_bytes: int = 0) -> tuple[int, dict, bytes]:
    """One request, no redirects followed. Returns (status, headers, body) for any HTTP status;
    raises only on network errors (DNS, timeout, TLS, refused)."""
    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
    try:
        with opener.open(req, timeout=timeout) as resp:
            body = resp.read(max_bytes) if (method == "GET" and max_bytes) else b""
            return resp.status, dict(resp.headers.items()), body
    except urllib.error.HTTPError as e:
        headers = dict(e.headers.items()) if e.headers else {}
        try:
            e.close()
        except Exception:  # pragma: no cover
            pass
        return e.code, headers, b""


NETWORK_ERRORS = (urllib.error.URLError, socket.timeout, TimeoutError, ssl.SSLError, ConnectionError, OSError)


def _walk(url: str, method: str, timeout: float, origin: str, root: bool, first: bool, max_bytes: int = 0) -> dict:
    """Follow same-site redirects one hop at a time. Returns {'stop': result, ...} when a hop
    decides the result (parked, moved, check, dead), else {'status', 'url', 'body'}."""
    current = url
    for hop in range(MAX_HOPS + 1):
        try:
            status, headers, body = _request(current, method, timeout, max_bytes)
        except NETWORK_ERRORS as e:
            # A name that does not resolve is "dead" only for the address the guide published,
            # not for a redirect target or a second request.
            res = classify_error(e) if (first and hop == 0) else "check"
            return {"stop": res, "status": "", "url": current if current != url else "",
                    "error": f"{type(e).__name__}: {getattr(e, 'reason', e)}"}
        loc = {k.lower(): v for k, v in headers.items()}.get("location")
        if status in REDIRECT_CODES and loc:
            nxt = urllib.parse.urljoin(current, loc.strip())
            if is_parking_url(nxt):
                return {"stop": "parked", "status": status, "url": nxt,
                        "error": f"redirects to a domain-parking address ({host_of(nxt)})"}
            if registrable_domain(host_of(nxt)) != origin:
                return {"stop": "moved" if root else "check", "status": status, "url": nxt,
                        "error": f"redirects to another site ({host_of(nxt) or nxt})"}
            current = nxt
            continue
        return {"status": status, "url": current, "body": body}
    return {"stop": "check", "status": "", "url": current, "error": f"more than {MAX_HOPS} redirects"}


def check_url(url: str, timeout: float) -> dict:
    out = {"url": url, "result": "check", "http_status": "", "final_url": "", "error": "", "checked_at": utc_now()}
    origin = registrable_domain(host_of(url))
    root = is_site_root(url)
    w = _walk(url, "HEAD", timeout, origin, root, first=True)
    if "stop" in w:
        out.update(result=w["stop"], http_status=w["status"], final_url=w["url"], error=w["error"])
        return out
    status, final = w["status"], w["url"]
    out.update(http_status=status, final_url=final)
    if 200 <= status < 300:
        g = _walk(final, "GET", timeout, origin, root, first=False, max_bytes=BODY_BYTES)
        if "stop" in g:
            # The page answered HEAD but its GET went somewhere else or failed.
            out.update(result=g["stop"], final_url=g["url"] or final, error=g["error"] + " (on GET)")
            return out
        if looks_parked(g.get("body") or b""):
            out.update(result="parked", final_url=g["url"], error="the page looks like a domain-parking page")
            return out
        out.update(result="answered")
        return out
    gone = status in (404, 410)
    # A missing deep link usually means the page moved, not that the company closed.
    result = "dead" if gone and root else "check"
    out.update(result=result, error=f"HTTP {status}" + (" (this page is gone; the site may still exist)" if gone and result == "check" else ""))
    return out


# Old name, kept for callers.
head = check_url


def run(data_dir: Path, timeout: float, delay: float, cache: Path) -> int:
    sup_path = data_dir / "suppliers.csv"
    if not sup_path.exists():
        raise SystemExit(f"{sup_path} not found. Run scripts/parse.py first.")
    urls: list[str] = []
    with sup_path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            for u in (r.get("urls") or "").split(" | "):
                u = u.strip()
                if u and u not in urls:
                    urls.append(u)
    results = []
    for i, u in enumerate(urls):
        if i:
            time.sleep(delay)
        res = check_url(u, timeout)
        print(f"{res['result']:9} {res['http_status'] or '-':>4} {u} {res['error']}", file=sys.stderr, flush=True)
        results.append(res)
    with (data_dir / "links.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(results)
    print(f"Wrote {data_dir / 'links.csv'} ({len(results)} URLs).", file=sys.stderr)
    if (cache / "manifest.json").exists():
        from .build import build

        build(cache, data_dir)
    else:
        print("No cache/manifest.json, so data/ was not rebuilt; run scripts/fetch.py and scripts/parse.py.", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--cache", type=Path, default=Path("cache"))
    ap.add_argument("--timeout", type=float, default=15.0)
    ap.add_argument("--delay", type=float, default=2.0)
    a = ap.parse_args(argv)
    return run(a.data, a.timeout, a.delay, a.cache)
