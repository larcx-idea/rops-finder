"""Polite, cached access to the Internet Archive's CDX index and raw captures.

Rules this module keeps:
- every network request waits `delay` seconds first (default 5 s; the screener saw
  Wayback cut off after about 20 rapid requests);
- 429 / 5xx / connection errors back off (30, 90, 180 s) and honour Retry-After;
- everything downloaded is cached on disk, so a re-run makes no repeat requests.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import USER_AGENT

CDX_ENDPOINT = "https://web.archive.org/cdx/search/cdx"
RETRY_STATUSES = {429, 500, 502, 503, 504}
BACKOFF_SECONDS = (30, 90, 180)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def ts_to_iso(ts: str) -> str:
    """'20250813021021' -> '2025-08-13T02:10:21Z'."""
    dt = datetime.strptime(ts[:14].ljust(14, "0"), "%Y%m%d%H%M%S")
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def capture_view_url(ts: str, original: str) -> str:
    """The human-viewable Wayback URL for a capture."""
    return f"https://web.archive.org/web/{ts}/{original}"


def capture_raw_url(ts: str, original: str) -> str:
    """The raw (unmodified, no Wayback toolbar) URL for a capture."""
    return f"https://web.archive.org/web/{ts}id_/{original}"


def page_key(original: str) -> str:
    """Normalise an archived URL to 'host/path' (no scheme, port, query or trailing slash)."""
    parsed = urllib.parse.urlsplit(original)
    host = (parsed.hostname or "").lower()
    path = parsed.path.rstrip("/").lower()
    return host + (path if path else "/")


def maybe_gunzip(body: bytes) -> bytes:
    if body[:2] == b"\x1f\x8b":
        try:
            return gzip.decompress(body)
        except OSError:
            return body
    return body


@dataclass
class Fetcher:
    """Rate-limited HTTP GET with retries. `log` receives progress lines."""

    delay: float = 5.0
    timeout: float = 60.0
    log: object = field(default=None)
    sleep: object = field(default=time.sleep)
    requests_made: int = 0

    def _log(self, msg: str) -> None:
        if self.log:
            self.log(msg)
        else:
            print(msg, file=sys.stderr, flush=True)

    def get(self, url: str) -> tuple[int, bytes, str, dict]:
        """Return (status, body, final_url, headers). Raises RuntimeError after retries."""
        last_err = None
        for attempt in range(len(BACKOFF_SECONDS) + 1):
            self.sleep(self.delay)
            self.requests_made += 1
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    body = resp.read()
                    if resp.headers.get("Content-Encoding", "").lower() == "gzip":
                        body = maybe_gunzip(body)
                    return resp.status, body, resp.geturl(), dict(resp.headers)
            except urllib.error.HTTPError as e:
                if e.code not in RETRY_STATUSES:
                    return e.code, e.read() or b"", url, dict(e.headers or {})
                last_err = f"HTTP {e.code}"
                retry_after = (e.headers or {}).get("Retry-After")
                wait = BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS) - 1)]
                if retry_after and retry_after.isdigit():
                    wait = max(wait, int(retry_after))
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                last_err = f"{type(e).__name__}: {e}"
                wait = BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS) - 1)]
            if attempt < len(BACKOFF_SECONDS):
                self._log(f"  {last_err}; waiting {wait}s before retry {attempt + 1}")
                self.sleep(wait)
        raise RuntimeError(f"gave up on {url}: {last_err}")


CDX_FIELDS = ["timestamp", "original", "statuscode", "mimetype", "length", "digest"]


def cdx_query(fetcher: Fetcher, url_pattern: str, cache_dir: Path, name: str, refresh: bool = False) -> dict:
    """Run (or load from cache) one CDX listing. Returns {'retrieved_at', 'query_url', 'rows': [dict]}."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{name}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))
    params = {"url": url_pattern, "output": "json", "fl": ",".join(CDX_FIELDS)}
    query_url = CDX_ENDPOINT + "?" + urllib.parse.urlencode(params)
    status, body, _final, _headers = fetcher.get(query_url)
    if status != 200:
        raise RuntimeError(f"CDX query {url_pattern} returned HTTP {status}")
    raw = json.loads(body.decode("utf-8") or "[]")
    rows = []
    if raw:
        header = raw[0]
        for r in raw[1:]:
            rows.append(dict(zip(header, r)))
    out = {"retrieved_at": utc_now(), "query_url": query_url, "url_pattern": url_pattern, "rows": rows}
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


TS_IN_URL = re.compile(r"/web/(\d{14})")


def download_capture(fetcher: Fetcher, ts: str, original: str, cache_dir: Path) -> dict:
    """Download one raw capture into the cache (or reuse it). Returns its metadata dict."""
    key = page_key(original)
    folder = cache_dir / key.replace("/", "__")
    folder.mkdir(parents=True, exist_ok=True)
    meta_path = folder / f"{ts}.json"
    html_path = folder / f"{ts}.html"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("error") is None and html_path.exists():
            return meta
        if meta.get("error") and meta.get("http_status") in (404, 403):
            return meta  # a permanent miss; do not ask again
    raw_url = capture_raw_url(ts, original)
    meta = {
        "page_key": key,
        "original": original,
        "requested_timestamp": ts,
        "timestamp": ts,
        "capture_url": capture_view_url(ts, original),
        "raw_url": raw_url,
        "file": str(html_path.relative_to(cache_dir.parent)),
        "retrieved_at": utc_now(),
        "http_status": None,
        "sha256": None,
        "bytes": 0,
        "error": None,
    }
    try:
        status, body, final_url, _headers = fetcher.get(raw_url)
    except RuntimeError as e:
        meta["error"] = str(e)
        meta_path.write_text(json.dumps(meta, indent=1), encoding="utf-8")
        return meta
    meta["http_status"] = status
    m = TS_IN_URL.search(final_url or "")
    if m and m.group(1) != ts:
        # Wayback redirected to a neighbouring capture; record what we really got.
        meta["timestamp"] = m.group(1)
        meta["capture_url"] = capture_view_url(m.group(1), original)
    if status != 200:
        meta["error"] = f"HTTP {status}"
        meta_path.write_text(json.dumps(meta, indent=1), encoding="utf-8")
        return meta
    body = maybe_gunzip(body)
    html_path.write_bytes(body)
    meta["sha256"] = hashlib.sha256(body).hexdigest()
    meta["bytes"] = len(body)
    meta_path.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta
