"""Build the dataset in ./data from the cached captures.

    python scripts/parse.py            # reads ./cache, writes ./data

Per make page it uses the newest capture the parser accepts as complete ("ok",
or "ok-empty" when the guide itself said it listed nothing). It does NOT pick
the capture with the most rows: older captures list kits the guide later
removed (for example Laurin, which announced it would stop making ROPS in
2019). Those rows go to data/removed.csv and data/CHANGES.md instead, so
nothing is dropped silently.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import OrderedDict
from pathlib import Path

from . import HOTLINE, HOTLINE_URL, SOURCE_NAME, __version__
from .parse import (
    model_key,
    parse_home_page,
    parse_make_page,
    parse_suppliers_page,
    slugify,
)
from .wayback import ts_to_iso, utc_now

GOOD = ("ok", "ok-empty")
USABLE = ("ok", "ok-empty", "partial", "check-empty")

ROW_COLUMNS = [
    "row_id", "make_slug", "make", "model", "model_key", "supplier", "supplier_id", "supplier_kind",
    "rops_type", "channel", "variant_notes", "notes_cleaned", "listed_count", "ceased_notice",
    "capture_date", "capture_timestamp", "capture_url", "original_url", "page_sha256", "retrieved_at",
    "source_template",
]
SUPPLIER_COLUMNS = [
    "supplier_id", "name", "kind", "channel", "standards_as_stated", "phones", "emails", "urls",
    "personal_emails_omitted", "personal_phones_omitted", "ceased_notice", "gray_market_note", "dealers_named",
    "supplier_caveats", "website_status", "website_checked_at", "status_note", "website_evidence", "context_notes", "as_of", "capture_url",
    "page_sha256", "retrieved_at", "row_count", "makes",
]
MAKE_COLUMNS = [
    "make_slug", "make_name", "status", "row_count", "model_count", "suppliers", "capture_date",
    "capture_url", "original_url", "page_sha256", "retrieved_at", "listed_on_home_page", "note",
]
CAPTURE_COLUMNS = [
    "page_key", "kind", "timestamp", "capture_url", "status", "rows", "chosen", "sha256", "bytes",
    "retrieved_at", "error",
]
REMOVED_COLUMNS = [
    "make_slug", "model", "model_key", "supplier", "supplier_id", "rops_type", "first_seen", "last_seen",
    "last_seen_capture_url", "ceased_notice", "status",
]


def natural_key(s: str):
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", (s or "").upper())]


def _read_capture(cache: Path, meta: dict) -> str | None:
    path = cache / meta["file"]
    if not path.exists():
        return None
    body = path.read_bytes()
    if meta.get("sha256") and hashlib.sha256(body).hexdigest() != meta["sha256"]:
        return None
    return body.decode("utf-8", errors="replace")


def load_manifest(cache: Path) -> dict:
    """cache/manifest.json if fetch.py finished; otherwise every capture found in the cache."""
    manifest_path = cache / "manifest.json"
    if manifest_path.exists():
        return json.loads(manifest_path.read_text(encoding="utf-8"))
    from .fetch import page_kind

    caps = []
    for p in sorted((cache / "captures").glob("*/*.json")):
        meta = json.loads(p.read_text(encoding="utf-8"))
        kind = page_kind(meta["page_key"])
        if kind:
            caps.append(meta | {"kind": kind})
    if not caps:
        raise SystemExit(f"No captures in {cache}. Run scripts/fetch.py first.")
    print(f"note: {manifest_path} not found; using the {len(caps)} captures found in {cache / 'captures'}", file=sys.stderr)
    return {"captures": caps}


def load_links(data_dir: Path) -> dict:
    p = data_dir / "links.csv"
    if not p.exists():
        return {}
    with p.open(encoding="utf-8", newline="") as f:
        return {r["url"]: r for r in csv.DictReader(f)}


# Results that make a supplier read "may be out of business" (UNKNOWN on the page).
GONE_RESULTS = ("parked", "moved", "dead")
EVIDENCE_COLUMNS = ["url", "result", "detail", "evidence_urls", "archived_url", "archived_date", "checked_at"]


def load_evidence(data_dir: Path) -> dict:
    """data/link_evidence.csv: hand-checked web-archive evidence about a URL the guide listed.

    A row can set `result` to parked, moved or dead (never to answered or check), so it can only
    make a supplier read less certain. A row with an empty result only adds an archived copy to
    link instead of the dead address."""
    p = data_dir / "link_evidence.csv"
    if not p.exists():
        return {}
    out = {}
    with p.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != EVIDENCE_COLUMNS:
            raise SystemExit(f"{p}: columns must be {EVIDENCE_COLUMNS}, got {reader.fieldnames}")
        for r in reader:
            if r["result"] not in ("",) + GONE_RESULTS:
                raise SystemExit(f"{p}: {r['url']}: result {r['result']!r} is not one of parked, moved, dead or empty")
            if not r["detail"].strip() or not r["evidence_urls"].strip():
                raise SystemExit(f"{p}: {r['url']}: every row needs a detail and at least one evidence URL")
            out[r["url"]] = r
    return out


SUPPLIER_NOTE_COLUMNS = ["supplier_id", "note", "evidence_urls", "checked_at"]
FIND_MY_TRACTOR_COLUMNS = ["brand", "make_slug", "supplier", "contact", "source_url", "checked_on"]
NIOSH_CROSSOVER_COLUMNS = ["design", "table_url", "max_gvw_lb", "test_weight_lb", "test_tractor", "test_report_url",
                           "make_slug", "model", "years", "operating_lb", "ballasted_lb", "tested", "in_test_report",
                           "checked_on"]
NIOSH_TABLE_PREFIX = "https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/pdfs/"


def load_supplier_notes(data_dir: Path) -> dict[str, list[dict]]:
    """data/supplier_notes.csv: hand-checked context about a supplier, each with public evidence.

    These notes are shown on the page as context only. Nothing reads them to decide a verdict,
    so they can never turn an UNKNOWN card into a listed one."""
    p = data_dir / "supplier_notes.csv"
    if not p.exists():
        return {}
    out: dict[str, list[dict]] = {}
    with p.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != SUPPLIER_NOTE_COLUMNS:
            raise SystemExit(f"{p}: columns must be {SUPPLIER_NOTE_COLUMNS}, got {reader.fieldnames}")
        for r in reader:
            ev = [x.strip() for x in r["evidence_urls"].split(" | ") if x.strip()]
            if not r["note"].strip() or not ev or not all(u.startswith("https://") for u in ev):
                raise SystemExit(f"{p}: {r['supplier_id']}: every note needs text and https evidence URLs")
            out.setdefault(r["supplier_id"], []).append({"note": r["note"].strip(), "evidence_urls": ev, "checked_at": r["checked_at"]})
    return out


def load_find_my_tractor(data_dir: Path) -> list[dict]:
    """data/find_my_tractor.csv: suppliers the National ROPS Rebate Program's Find My Tractor page
    named per tractor brand, copied by hand with the date checked. Shown as a pointer, never as a listing."""
    p = data_dir / "find_my_tractor.csv"
    if not p.exists():
        return []
    with p.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIND_MY_TRACTOR_COLUMNS:
            raise SystemExit(f"{p}: columns must be {FIND_MY_TRACTOR_COLUMNS}, got {reader.fieldnames}")
        return [dict(r) for r in reader]


def load_niosh_crossover(data_dir: Path) -> list[dict]:
    """data/niosh_crossover.csv: NIOSH's crossover table for each CROPS design, copied by hand from the PDFs on
    CDC's archived CROPS page. Each table "shows the crossover tractor models that the ... CROPS will fit" and
    "The maximum gross vehicle weight (GVW) of the tractor is also shown"; it also prints the design's Test
    Weight. NIOSH's 2021 testing report for each design gives that test weight as the reference mass of the
    tractor it was tested on, and names the models the test extends to (`in_test_report`). Shown next to the
    guide's NIOSH entries as what NIOSH published, never as a listing and never as our own fit limit."""
    p = data_dir / "niosh_crossover.csv"
    if not p.exists():
        return []
    out = []
    with p.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != NIOSH_CROSSOVER_COLUMNS:
            raise SystemExit(f"{p}: columns must be {NIOSH_CROSSOVER_COLUMNS}, got {reader.fieldnames}")
        for r in reader:
            if not r["table_url"].startswith(NIOSH_TABLE_PREFIX) or not r["max_gvw_lb"].isdigit():
                raise SystemExit(f"{p}: {r['design']} {r['model']}: needs a CDC table URL and a MAX GVW figure")
            if (not r["test_report_url"].startswith(NIOSH_TABLE_PREFIX) or "_Testing_Report_" not in r["test_report_url"]
                    or not r["test_weight_lb"].isdigit() or not r["test_tractor"].strip()
                    or r["in_test_report"] not in ("yes", "no")):
                raise SystemExit(f"{p}: {r['design']} {r['model']}: needs the test weight, test tractor, CDC testing "
                                 "report URL and in_test_report yes/no")
            out.append({
                "design": r["design"], "table_url": r["table_url"], "max_gvw_lb": int(r["max_gvw_lb"]),
                "test_weight_lb": int(r["test_weight_lb"]), "test_tractor": r["test_tractor"].strip(),
                "test_report_url": r["test_report_url"],
                "make_slug": r["make_slug"], "model": r["model"], "model_key": model_key(r["model"]),
                "years": r["years"],
                "operating_lb": int(r["operating_lb"]) if r["operating_lb"] else None,
                "ballasted_lb": int(r["ballasted_lb"]) if r["ballasted_lb"] else None,
                "tested": r["tested"] == "yes", "in_test_report": r["in_test_report"] == "yes",
                "checked_on": r["checked_on"],
            })
    return out


def url_checks(urls: list[str], links: dict, evidence: dict) -> list[dict]:
    """What is known about each URL: the link check, then any hand-checked evidence on top."""
    out = []
    for u in urls:
        lk = links.get(u) or {}
        ev = evidence.get(u) or {}
        result = lk.get("result") or "not checked"
        detail = lk.get("error") or ""
        checked_at = lk.get("checked_at") or ""
        if ev.get("result"):
            result, detail, checked_at = ev["result"], ev["detail"], ev["checked_at"]
        elif ev:
            detail = ev["detail"]
        out.append({
            "url": u,
            "result": result,
            "linkcheck_result": lk.get("result") or "not checked",
            "http_status": str(lk.get("http_status") or ""),
            "final_url": lk.get("final_url") or "",
            "detail": detail,
            "checked_at": checked_at,
            "evidence_urls": [x.strip() for x in (ev.get("evidence_urls") or "").split(" | ") if x.strip()],
            "archived_url": ev.get("archived_url") or "",
            "archived_date": ev.get("archived_date") or "",
        })
    return out


def website_status(urls: list[str], links: dict, evidence: dict | None = None) -> tuple[str, str]:
    """('parked'|'moved'|'dead'|'answered'|'check'|'not checked'|'no website listed', checked_at).

    Most cautious first: any listed address that is now a parked domain, or a front page that
    now goes to another site, outweighs another address that answers."""
    if not urls:
        return "no website listed", ""
    checks = url_checks(urls, links, evidence or {})
    checked = [c for c in checks if c["result"] != "not checked"]
    when = max((c["checked_at"] for c in checked), default="")
    if not checked:
        return "not checked", ""
    results = [c["result"] for c in checked]
    if "parked" in results:
        return "parked", when
    if "moved" in results:
        return "moved", when
    if len(checked) == len(urls) and all(r == "dead" for r in results):
        return "dead", when
    if "answered" in results:
        return "answered", when
    return "check", when


def match_supplier(row_supplier: str, page_ids: list[str]) -> str:
    sid = slugify(row_supplier)
    if sid in page_ids:
        return sid
    for pid in page_ids:
        if pid.startswith(sid + "-") or sid.startswith(pid + "-"):
            return pid
    return sid


def build(cache: Path, data_dir: Path, verbose: bool = True) -> dict:
    manifest = load_manifest(cache)
    links = load_links(data_dir)
    evidence = load_evidence(data_dir)
    supplier_notes = load_supplier_notes(data_dir)
    find_my_tractor = load_find_my_tractor(data_dir)
    niosh_crossover = load_niosh_crossover(data_dir)

    # ---- re-parse every cached capture (never trust a stored status) ----
    parsed = []
    for meta in manifest["captures"]:
        rec = dict(meta)
        rec["rows_parsed"] = []
        if meta.get("error"):
            rec["status"] = "error"
            parsed.append(rec)
            continue
        html = _read_capture(cache, meta)
        if html is None:
            rec["status"] = "missing-or-changed-file"
            parsed.append(rec)
            continue
        kind = meta["kind"]
        if kind == "make":
            pp = parse_make_page(html)
            rec.update(status=pp.status, rows_parsed=pp.rows, title=pp.title, template=pp.template, unparsed=pp.unparsed)
        elif kind == "suppliers":
            sp = parse_suppliers_page(html)
            rec.update(status=sp["status"], suppliers=sp["suppliers"], title=sp["title"])
        elif kind == "home":
            hp = parse_home_page(html)
            rec.update(status=hp["status"], home_makes=hp["makes"], title=hp["title"])
        else:
            from .fetch import classify

            rec.update(status=classify(kind, html))
        parsed.append(rec)

    # de-duplicate by (page_key, timestamp): the same capture can appear twice in a manifest
    uniq: "OrderedDict[tuple, dict]" = OrderedDict()
    for rec in parsed:
        uniq[(rec["page_key"], rec["timestamp"])] = rec
    parsed = list(uniq.values())

    def newest_good(recs):
        """Newest capture that is a complete page. A complete page that lists nothing without
        saying why ("check-empty") still wins over older captures with rows: older rows may be
        kits the guide removed, so they go to history and the make reads UNKNOWN."""
        recs = sorted(recs, key=lambda r: r["timestamp"], reverse=True)
        for r in recs:
            if r["status"] in USABLE:
                return r
        return None

    # ---- home pages: which makes the guide itself listed ----
    home_recs = [r for r in parsed if r["kind"] == "home"]
    home = newest_good(home_recs)
    home_makes = OrderedDict((s, label) for s, label in (home or {}).get("home_makes", []))
    offline_evidence = [
        {"capture_url": r["capture_url"], "timestamp": r["timestamp"], "title": r.get("title", ""), "status": r["status"]}
        for r in sorted(home_recs, key=lambda r: r["timestamp"])
        if r["status"] == "unrecognized"
    ]

    # ---- supplier list page ----
    sup_rec = newest_good([r for r in parsed if r["kind"] == "suppliers"])
    page_suppliers = OrderedDict()
    if sup_rec:
        for s in sup_rec.get("suppliers", []):
            page_suppliers[slugify(s["name"])] = s
    page_ids = list(page_suppliers)

    # ---- make pages ----
    by_make: dict[str, list[dict]] = {}
    for r in parsed:
        if r["kind"] == "make":
            by_make.setdefault(r["page_key"].rsplit("/", 1)[-1], []).append(r)

    makes_out, rows_out, removed_out, changes = [], [], [], []
    all_slugs = sorted(set(by_make) | set(home_makes))
    for slug in all_slugs:
        recs = sorted(by_make.get(slug, []), key=lambda r: r["timestamp"], reverse=True)
        chosen = newest_good(recs)
        for r in recs:
            r["chosen"] = r is chosen
        make_name = home_makes.get(slug) or (chosen or {}).get("title") or slug
        note = ""
        if chosen is None:
            status = "no complete capture" if recs else "no capture"
            note = "No complete archived copy of this make page was found."
        else:
            status = chosen["status"]
            if status == "partial":
                note = f"{len(chosen.get('unparsed', []))} row(s) on this page could not be read; see the capture."
            elif status == "check-empty":
                note = "The newest complete copy of this page shows no listings and does not say why."
        rows_here = []
        if chosen:
            groups: "OrderedDict[tuple, dict]" = OrderedDict()
            for pr in chosen["rows_parsed"]:
                k = (pr["model"], pr["supplier"], pr["rops_type"], pr["channel"], pr["variant_notes"], pr["ceased_notice"])
                if k in groups:
                    groups[k]["listed_count"] += 1
                    continue
                sid = match_supplier(pr["supplier"], page_ids)
                groups[k] = {
                    "make_slug": slug,
                    "make": pr["make"],
                    "model": pr["model"],
                    "model_key": model_key(pr["model"]),
                    "supplier": pr["supplier"],
                    "supplier_id": sid,
                    "supplier_kind": "plans" if pr["channel"].startswith("design plans") else "commercial",
                    "rops_type": pr["rops_type"],
                    "channel": pr["channel"],
                    "variant_notes": pr["variant_notes"],
                    "notes_cleaned": "yes" if pr.get("notes_cleaned") else "",
                    "listed_count": 1,
                    "ceased_notice": pr["ceased_notice"],
                    "capture_date": ts_to_iso(chosen["timestamp"])[:10],
                    "capture_timestamp": ts_to_iso(chosen["timestamp"]),
                    "capture_url": chosen["capture_url"],
                    "original_url": chosen["original"],
                    "page_sha256": chosen["sha256"],
                    "retrieved_at": chosen["retrieved_at"],
                    "source_template": chosen.get("template") or "",
                    "_contacts": pr["contacts"] | {"_gray": pr.get("gray_market_note", ""), "_dealers": pr.get("dealers_named", ""),
                                                   "_caveats": pr.get("supplier_caveats", "")},
                }
            for g in groups.values():
                basis = "|".join([g["make_slug"], g["model"], g["supplier"], g["rops_type"], g["variant_notes"], g["channel"]])
                g["row_id"] = hashlib.sha1(basis.encode("utf-8")).hexdigest()[:12]
                rows_here.append(g)
        rows_out.extend(rows_here)

        # history: what earlier complete captures listed that the chosen one does not
        good_hist = sorted([r for r in recs if r["status"] in ("ok", "partial")], key=lambda r: r["timestamp"])
        current_pairs = {(r["model_key"], r["supplier_id"]) for r in rows_here}
        seen: "OrderedDict[tuple, dict]" = OrderedDict()
        for r in good_hist:
            if chosen and r["timestamp"] >= chosen["timestamp"]:
                continue
            for pr in r["rows_parsed"]:
                pair = (model_key(pr["model"]), match_supplier(pr["supplier"], page_ids))
                if pair in current_pairs:
                    continue
                e = seen.setdefault(pair, {
                    "make_slug": slug, "model": pr["model"], "model_key": pair[0], "supplier": pr["supplier"],
                    "supplier_id": pair[1], "rops_type": set(), "first_seen": ts_to_iso(r["timestamp"])[:10],
                    "last_seen": "", "last_seen_capture_url": "", "ceased_notice": pr["ceased_notice"],
                    "status": "not in the newest complete capture",
                })
                if pr["rops_type"]:
                    e["rops_type"].add(pr["rops_type"])
                e["last_seen"] = ts_to_iso(r["timestamp"])[:10]
                e["last_seen_capture_url"] = r["capture_url"]
                e["ceased_notice"] = e["ceased_notice"] or pr["ceased_notice"]
        for e in seen.values():
            e["rops_type"] = "; ".join(sorted(e["rops_type"]))
            removed_out.append(e)

        hist = [{"date": ts_to_iso(r["timestamp"])[:10], "status": r["status"], "rows": len(r["rows_parsed"]),
                 "capture_url": r["capture_url"]} for r in sorted(recs, key=lambda r: r["timestamp"])]
        changes.append({"slug": slug, "name": make_name, "history": hist, "removed": list(seen.values()),
                        "chosen": chosen["capture_url"] if chosen else None})
        makes_out.append({
            "make_slug": slug,
            "make_name": make_name,
            "status": status,
            "row_count": sum(r["listed_count"] for r in rows_here),
            "model_count": len({r["model_key"] for r in rows_here}),
            "suppliers": "; ".join(sorted({r["supplier"] for r in rows_here})),
            "capture_date": ts_to_iso(chosen["timestamp"])[:10] if chosen else "",
            "capture_url": chosen["capture_url"] if chosen else "",
            "original_url": chosen["original"] if chosen else "",
            "page_sha256": chosen["sha256"] if chosen else "",
            "retrieved_at": chosen["retrieved_at"] if chosen else "",
            "listed_on_home_page": "yes" if slug in home_makes else ("no" if home_makes else "unknown"),
            "note": note,
            "history": hist,
        })

    # ---- suppliers: the guide's supplier list plus any supplier named only in rows ----
    suppliers_out: "OrderedDict[str, dict]" = OrderedDict()
    for sid, s in page_suppliers.items():
        suppliers_out[sid] = {
            "supplier_id": sid, "name": s["name"],
            "kind": "plans" if s["channel"].startswith("design plans") else "commercial",
            "channel": s["channel"], "standards_as_stated": s["standards_as_stated"],
            "phones": list(s["contacts"]["phones"]), "emails": list(s["contacts"]["emails"]),
            "urls": list(s["contacts"]["urls"]),
            "personal_emails_omitted": s["contacts"]["personal_emails_omitted"],
            "personal_phones_omitted": s["contacts"].get("personal_phones_omitted", 0),
            "ceased_notice": s["ceased_notice"], "gray_market_note": s.get("gray_market_note", ""),
            "dealers_named": s.get("dealers_named", ""), "supplier_caveats": s.get("supplier_caveats", ""),
            "as_of": ts_to_iso(sup_rec["timestamp"])[:10], "capture_url": sup_rec["capture_url"],
            "page_sha256": sup_rec["sha256"], "retrieved_at": sup_rec["retrieved_at"],
            "source": "list of ROPS suppliers page",
        }
    for r in rows_out:
        c = r.pop("_contacts")
        s = suppliers_out.get(r["supplier_id"])
        if s is None:
            s = suppliers_out[r["supplier_id"]] = {
                "supplier_id": r["supplier_id"], "name": r["supplier"], "kind": r["supplier_kind"],
                "channel": r["channel"], "standards_as_stated": "", "phones": [], "emails": [], "urls": [],
                "personal_emails_omitted": 0, "personal_phones_omitted": 0, "ceased_notice": "", "gray_market_note": "",
                "dealers_named": "", "supplier_caveats": "", "as_of": r["capture_date"], "capture_url": r["capture_url"], "page_sha256": r["page_sha256"],
                "retrieved_at": r["retrieved_at"], "source": "make page rows (not on the supplier list page)",
            }
        for k in ("phones", "emails", "urls"):
            for v in c[k]:
                if v not in s[k] and v.rstrip("/") not in [x.rstrip("/") for x in s[k]]:
                    s[k].append(v)
        s["personal_emails_omitted"] = max(s["personal_emails_omitted"], c["personal_emails_omitted"])
        s["personal_phones_omitted"] = max(s["personal_phones_omitted"], c.get("personal_phones_omitted", 0))
        if r["ceased_notice"] and not s["ceased_notice"]:
            s["ceased_notice"] = r["ceased_notice"]
        if c.get("_gray") and not s["gray_market_note"]:
            s["gray_market_note"] = c["_gray"]
        if c.get("_dealers") and not s["dealers_named"]:
            s["dealers_named"] = c["_dealers"]
        # a "this product is not a ROPS" warning on any entry is kept, merged with the supplier list's own
        if c.get("_caveats") and c["_caveats"] not in s["supplier_caveats"]:
            s["supplier_caveats"] = (s["supplier_caveats"] + " " + c["_caveats"]).strip()
    for s in suppliers_out.values():
        rows_s = [r for r in rows_out if r["supplier_id"] == s["supplier_id"]]
        s["row_count"] = sum(r["listed_count"] for r in rows_s)
        s["makes"] = "; ".join(sorted({r["make_slug"] for r in rows_s}))
        ws, when = website_status(s["urls"], links, evidence)
        s["website_status"], s["website_checked_at"] = ws, when
        s["url_checks"] = url_checks(s["urls"], links, evidence)
        s["context_notes"] = supplier_notes.get(s["supplier_id"], [])
        s["website_evidence"] = " ; ".join(
            f"{c['url']}: {c['result']}" + (f" ({c['detail']})" if c["detail"] else "")
            + (f" archived copy: {c['archived_url']}" if c["archived_url"] else "")
            for c in s["url_checks"] if c["result"] != "answered" or c["archived_url"]
        )
        if s["ceased_notice"]:
            s["status_note"] = "The guide says this supplier stopped: treat as UNKNOWN and call the rebate hotline."
        elif ws == "parked":
            s["status_note"] = ("A website the guide listed for this supplier is now a parked domain: the ordering route the "
                                "guide gave is gone, and contacts on that domain may not work. That alone does not show "
                                "whether the maker still sells ROPS. Treat as UNKNOWN.")
        elif ws == "moved":
            s["status_note"] = ("The front page the guide listed for this supplier now goes to a different site: it may "
                                "have closed or been sold. Treat as UNKNOWN.")
        elif ws == "dead":
            s["status_note"] = "Every website the guide listed for this supplier failed a link check: it may be out of business."
        elif ws in ("check", "not checked"):
            s["status_note"] = "Website could not be confirmed by the link check; contact details may be out of date."
        elif ws == "no website listed":
            s["status_note"] = "The guide listed no website; ask an equipment dealer."
        else:
            s["status_note"] = "A website listed in the guide answered a link check. That does not confirm the kit is still sold."

    rows_out.sort(key=lambda r: (r["make_slug"], natural_key(r["model"]), r["supplier"].lower(), r["row_id"]))
    removed_out.sort(key=lambda r: (r["make_slug"], natural_key(r["model"]), r["supplier"].lower()))

    live = {}
    lp = data_dir / "live_status.json"
    if lp.exists():
        live = json.loads(lp.read_text(encoding="utf-8"))

    aliases = json.loads((data_dir / "aliases.json").read_text(encoding="utf-8")) if (data_dir / "aliases.json").exists() else {}
    rebate = []
    rp = data_dir / "rebate_states.csv"
    if rp.exists():
        with rp.open(encoding="utf-8", newline="") as f:
            rebate = list(csv.DictReader(f))

    capture_dates = sorted({m["capture_date"] for m in makes_out if m["capture_date"]})
    dataset = {
        "schema_version": "1.4",
        "dataset": {
            "name": "ROPS Finder: retrofit ROPS listings rescued from the Kentucky ROPS Guide",
            "builder_version": __version__,
            "built_at": utc_now(),
            "source_name": SOURCE_NAME,
            "source_home": "http://rops.ca.uky.edu/ (later http://rops.mgcafe.uky.edu/)",
            "source_archive": "Internet Archive Wayback Machine, https://web.archive.org/",
            "capture_dates": capture_dates,
            "suppliers_page_capture": sup_rec["capture_url"] if sup_rec else None,
            "home_page_capture": home["capture_url"] if home else None,
            "offline_evidence": offline_evidence,
            "live_status_check": live,
            "hotline": HOTLINE,
            "hotline_url": HOTLINE_URL,
            "counts": {
                "makes": len(makes_out),
                "makes_with_listings": sum(1 for m in makes_out if m["row_count"]),
                "rows": len(rows_out),
                "listings_including_repeats": sum(r["listed_count"] for r in rows_out),
                "models": len({(r["make_slug"], r["model_key"]) for r in rows_out}),
                "suppliers": len(suppliers_out),
                "suppliers_with_listings": sum(1 for s in suppliers_out.values() if s["row_count"]),
                "commercial_suppliers_with_listings": sum(1 for s in suppliers_out.values() if s["row_count"] and s["kind"] == "commercial"),
                "removed_pairs": len(removed_out),
            },
            "caveat": ("Listings are copied from archived pages of the Kentucky ROPS Guide. The capture date is when the web "
                       "archive copied a page, not when the guide last checked it: some listings were already years out of "
                       "date then. They can be wrong or out of date. "
                       "A missing model means UNKNOWN, not 'no kit exists'. Confirm the exact tractor version with the supplier "
                       "before buying, and call the National ROPS Rebate Program at " + HOTLINE + "."),
        },
        "makes": makes_out,
        "suppliers": list(suppliers_out.values()),
        "rows": rows_out,
        "removed": removed_out,
        "rebate_states": rebate,
        "find_my_tractor": find_my_tractor,
        "niosh_crossover": niosh_crossover,
        "aliases": aliases,
    }

    # ---- write ----
    data_dir.mkdir(parents=True, exist_ok=True)

    def write_csv(name, cols, items, fmt=None):
        with (data_dir / name).open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
            w.writeheader()
            for it in items:
                w.writerow(fmt(it) if fmt else it)

    write_csv("rops.csv", ROW_COLUMNS, rows_out)
    write_csv("suppliers.csv", SUPPLIER_COLUMNS, suppliers_out.values(),
              lambda s: s | {k: " | ".join(s[k]) for k in ("phones", "emails", "urls")}
              | {"context_notes": " ; ".join(n["note"] + " Evidence: " + ", ".join(n["evidence_urls"]) for n in s["context_notes"])})
    write_csv("makes.csv", MAKE_COLUMNS, makes_out)
    write_csv("removed.csv", REMOVED_COLUMNS, removed_out)
    cap_rows = [
        {"page_key": r["page_key"], "kind": r["kind"], "timestamp": ts_to_iso(r["timestamp"]), "capture_url": r["capture_url"],
         "status": r["status"], "rows": len(r.get("rows_parsed", [])), "chosen": "yes" if r.get("chosen") else "",
         "sha256": r.get("sha256") or "", "bytes": r.get("bytes") or 0, "retrieved_at": r.get("retrieved_at", ""),
         "error": r.get("error") or ""}
        for r in sorted(parsed, key=lambda r: (r["page_key"], r["timestamp"]))
    ]
    for c in cap_rows:
        if c["kind"] != "make":
            chosen_ids = {x["capture_url"] for x in (sup_rec, home) if x}
            c["chosen"] = "yes" if c["capture_url"] in chosen_ids else ""
    write_csv("captures.csv", CAPTURE_COLUMNS, cap_rows)
    js = json.dumps(dataset, ensure_ascii=False, separators=(",", ":"))
    (data_dir / "rops.json").write_text(json.dumps(dataset, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (data_dir / "rops-data.js").write_text(
        "/* Generated by scripts/parse.py from data/rops.json. Do not edit by hand. */\nwindow.ROPS_DATA = " + js + ";\n",
        encoding="utf-8",
    )
    (data_dir / "CHANGES.md").write_text(render_changes(dataset, changes), encoding="utf-8")
    if verbose:
        c = dataset["dataset"]["counts"]
        print(f"Built {c['rows']} rows ({c['listings_including_repeats']} listings) for {c['models']} models across "
              f"{c['makes_with_listings']}/{c['makes']} makes; {c['suppliers']} suppliers; {c['removed_pairs']} removed pairs.",
              file=sys.stderr)
    return dataset


def render_changes(dataset: dict, changes: list[dict]) -> str:
    d = dataset["dataset"]
    out = [
        "# CHANGES (generated)",
        "",
        "Generated by `scripts/parse.py`. Do not edit by hand.",
        "",
        f"Dataset built {d['built_at']} from Wayback captures dated {', '.join(d['capture_dates']) or 'none'}.",
        "",
        "## The guide over time",
        "",
        "For each make page: the archived captures this build read, what each held, and which one the dataset uses",
        "(the newest complete one). Rows that an older complete capture listed but the chosen capture does not are",
        "listed under it; they are kept in `data/removed.csv` and are never shown as current listings.",
        "",
    ]
    if d.get("offline_evidence"):
        out += ["### Home page captures that are not the guide", ""]
        for e in d["offline_evidence"]:
            out.append(f"- {e['timestamp'][:4]}-{e['timestamp'][4:6]}-{e['timestamp'][6:8]}: \"{e['title']}\" ({e['capture_url']})")
        out.append("")
    if d.get("live_status_check"):
        ls = d["live_status_check"]
        out += ["### Live status check", "",
                f"- {ls.get('checked_at')}: GET {ls.get('url')} -> HTTP {ls.get('http_status')}, "
                f"Last-Modified {ls.get('last_modified')}, 'Under Construction' in page: {ls.get('under_construction')}"
                + (f", error: {ls['error']}" if ls.get("error") else ""), ""]
    for ch in changes:
        out.append(f"### {ch['name']} (`{ch['slug']}`)")
        out.append("")
        if not ch["history"]:
            out.append("- No captures read.")
        for h in ch["history"]:
            mark = " **(used)**" if h["capture_url"] == ch["chosen"] else ""
            out.append(f"- {h['date']}: {h['status']}, {h['rows']} rows{mark}")
        if ch["removed"]:
            out.append("")
            out.append(f"Listed earlier but not in the capture used ({len(ch['removed'])} model/supplier pairs):")
            out.append("")
            by_sup: dict[str, list] = {}
            for r in ch["removed"]:
                by_sup.setdefault((r["supplier"], r["first_seen"], r["last_seen"], r["ceased_notice"]), []).append(r["model"])
            for (sup, first, last, notice), models in by_sup.items():
                models = sorted(set(models), key=natural_key)
                seen_txt = f"seen in the {first} capture" if first == last else f"seen {first} to {last}"
                line = f"- {sup}, {seen_txt}: {', '.join(models)}"
                if notice:
                    line += f". Guide notice: \"{notice}\""
                out.append(line)
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, default=Path("cache"))
    ap.add_argument("--data", type=Path, default=Path("data"))
    a = ap.parse_args(argv)
    build(a.cache, a.data)
    return 0
