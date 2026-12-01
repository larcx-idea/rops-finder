"""Download the archived Kentucky ROPS Guide pages from the Wayback Machine.

    python scripts/fetch.py                # CDX listings + captures, into ./cache
    python scripts/fetch.py --live-check   # also one status request to the live guide

What it fetches, per page of the guide:
- make pages (/rops/<make>): the newest capture the parser accepts as complete
  (walking back past truncated or unrecognised captures), plus the newest
  capture of each earlier year, so the build can log what the guide added and
  removed over time;
- the supplier list and the three information pages: the newest complete capture;
- the two home pages (rops.ca.uky.edu and rops.mgcafe.uky.edu): the newest
  capture the parser recognises, plus any newer capture it does not (such as
  "Under Construction"), as evidence of when the guide went offline.

Nothing here touches the live guide except `--live-check`, which sends exactly
one GET to http://rops.mgcafe.uky.edu/ and does not follow redirects.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

from . import USER_AGENT
from .parse import parse_home_page, parse_make_page, parse_suppliers_page, has_footer, page_title
from .wayback import Fetcher, cdx_query, download_capture, page_key, utc_now

CDX_QUERIES = [
    ("make_pages", "rops.ca.uky.edu/rops/*"),
    ("content_pages", "rops.ca.uky.edu/content/*"),
    ("home_ca", "rops.ca.uky.edu/"),
    ("mgcafe", "rops.mgcafe.uky.edu/*"),
]
INFO_PAGES = {
    "important-information-about-rops",
    "instructions-using-guide",
    "information-about-gray-market-tractors",
}
GOOD = {"ok", "ok-empty"}
MAX_FALLBACKS = 8
LIVE_URL = "http://rops.mgcafe.uky.edu/"


def page_kind(key: str) -> str | None:
    if re.fullmatch(r"rops\.(?:ca|mgcafe)\.uky\.edu/rops/[a-z0-9-]+", key):
        return "make"
    m = re.fullmatch(r"rops\.(?:ca|mgcafe)\.uky\.edu/content/([a-z0-9-]+)", key)
    if m and m.group(1) == "list-rops-suppliers":
        return "suppliers"
    if m and m.group(1) in INFO_PAGES:
        return "info"
    if key in ("rops.ca.uky.edu/", "rops.mgcafe.uky.edu/", "rops.ca.uky.edu/home", "rops.mgcafe.uky.edu/home"):
        return "home"
    return None


def classify(kind: str, html: str) -> str:
    if kind == "make":
        return parse_make_page(html).status
    if kind == "suppliers":
        return parse_suppliers_page(html)["status"]
    if kind == "home":
        return parse_home_page(html)["status"]
    # info pages: complete if the footer is there and the title is not a placeholder
    if not has_footer(html):
        return "truncated"
    return "ok" if page_title(html) and "Under Construction" not in html[:5000] else "unrecognized"


def candidates_by_page(cdx_sets: list[dict], until: str) -> dict[str, list[dict]]:
    pages: dict[str, dict[str, dict]] = {}
    for cdx in cdx_sets:
        for r in cdx["rows"]:
            if r.get("statuscode") != "200" or "html" not in (r.get("mimetype") or ""):
                continue
            if r["timestamp"][:8] > until:
                continue
            key = page_key(r["original"])
            if page_kind(key) is None:
                continue
            pages.setdefault(key, {})[r["timestamp"]] = r
    return {k: sorted(v.values(), key=lambda r: r["timestamp"], reverse=True) for k, v in pages.items()}


def live_status_check(out_path: Path, timeout: float = 20.0) -> dict:
    """Exactly one GET to the live guide address. No redirects followed, no retries."""

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    result = {"checked_at": utc_now(), "url": LIVE_URL, "http_status": None, "last_modified": None,
              "location": None, "under_construction": None, "bytes": None, "error": None}
    try:
        req = urllib.request.Request(LIVE_URL, headers={"User-Agent": USER_AGENT})
        with opener.open(req, timeout=timeout) as resp:
            body = resp.read(200_000)
            result.update(http_status=resp.status, last_modified=resp.headers.get("Last-Modified"),
                          bytes=len(body), under_construction="Under Construction" in body.decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        result.update(http_status=e.code, location=e.headers.get("Location"), last_modified=e.headers.get("Last-Modified"))
    except Exception as e:  # noqa: BLE001 - any failure is recorded, never retried
        result["error"] = f"{type(e).__name__}: {e}"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    return result


def run(cache: Path, delay: float, until: str, history: str, refresh_cdx: bool, live_check: bool, data_dir: Path) -> int:
    fetcher = Fetcher(delay=delay)
    cdx_dir = cache / "cdx"
    cap_dir = cache / "captures"
    cdx_sets = []
    for name, pattern in CDX_QUERIES:
        print(f"CDX {pattern}", file=sys.stderr, flush=True)
        cdx_sets.append(cdx_query(fetcher, pattern, cdx_dir, name, refresh=refresh_cdx))
    pages = candidates_by_page(cdx_sets, until)
    manifest = []
    consecutive_failures = 0
    for key in sorted(pages):
        kind = page_kind(key)
        caps = pages[key]
        chosen = None
        tried = 0
        for c in caps:
            if tried >= MAX_FALLBACKS:
                break
            tried += 1
            meta = download_capture(fetcher, c["timestamp"], c["original"], cap_dir)
            if meta.get("error"):
                meta["status"] = "error"
                manifest.append(meta | {"kind": kind})
                continue
            html = (cache / meta["file"]).read_text(encoding="utf-8", errors="replace")
            meta["status"] = classify(kind, html)
            manifest.append(meta | {"kind": kind})
            print(f"{key} {meta['timestamp']} {meta['status']}", file=sys.stderr, flush=True)
            if meta["status"] in GOOD:
                chosen = meta
                break
        if chosen is None:
            consecutive_failures += 1
            print(f"  no complete capture found for {key}", file=sys.stderr, flush=True)
        else:
            consecutive_failures = 0
        if consecutive_failures >= 4:
            print("Four pages in a row failed; the archive may be refusing requests. Stopping (cache kept).", file=sys.stderr)
            break
        if kind == "make" and history == "yearly":
            done = {m["requested_timestamp"] for m in manifest if m["page_key"] == key}
            newest_per_year: dict[str, dict] = {}
            for c in caps:  # newest first, so the first seen per year is that year's newest
                newest_per_year.setdefault(c["timestamp"][:4], c)
            for year, c in sorted(newest_per_year.items(), reverse=True):
                if c["timestamp"] in done:
                    continue
                meta = download_capture(fetcher, c["timestamp"], c["original"], cap_dir)
                if meta.get("error"):
                    meta["status"] = "error"
                else:
                    html = (cache / meta["file"]).read_text(encoding="utf-8", errors="replace")
                    meta["status"] = classify(kind, html)
                manifest.append(meta | {"kind": kind, "history": True})
                print(f"{key} {meta['timestamp']} {meta['status']} (history)", file=sys.stderr, flush=True)
    out = {
        "built_at": utc_now(),
        "until": until,
        "history": history,
        "cdx": [{k: v for k, v in c.items() if k != "rows"} | {"rows": len(c["rows"])} for c in cdx_sets],
        "captures": manifest,
        "requests_made": fetcher.requests_made,
    }
    (cache / "manifest.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"Wrote {cache / 'manifest.json'}: {len(manifest)} captures, {fetcher.requests_made} network requests.", file=sys.stderr)
    if live_check:
        res = live_status_check(data_dir / "live_status.json")
        print(f"Live status check: {res}", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, default=Path("cache"), help="cache folder (default ./cache)")
    ap.add_argument("--data", type=Path, default=Path("data"), help="data folder for live_status.json")
    ap.add_argument("--delay", type=float, default=5.0, help="seconds to wait before each request (minimum 3)")
    ap.add_argument("--until", default="20991231", help="ignore captures after this date, YYYYMMDD")
    ap.add_argument("--history", choices=["yearly", "none"], default="yearly")
    ap.add_argument("--refresh-cdx", action="store_true", help="re-query the CDX index instead of using the cache")
    ap.add_argument("--live-check", action="store_true", help="send one status request to the live guide")
    a = ap.parse_args(argv)
    if a.delay < 3:
        ap.error("--delay must be at least 3 seconds (be polite to the Internet Archive)")
    if not re.fullmatch(r"\d{8}", a.until):
        ap.error("--until must be YYYYMMDD")
    return run(a.cache, a.delay, a.until, a.history, a.refresh_cdx, a.live_check, a.data)
