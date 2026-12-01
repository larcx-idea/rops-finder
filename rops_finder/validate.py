"""Validate data/ against schema/rops.schema.json plus cross-file checks.

    python scripts/validate.py     # exit 1 and list problems if anything is wrong

Checks beyond the JSON Schema:
- every row has full provenance and came from the capture its make uses;
- row ids are unique and model keys match the model text;
- rops.csv, rops.json and rops-data.js hold the same rows, field for field;
- make row counts add up; removed pairs are not also current listings;
- a supplier with a parked or moved address never reads "answered";
- every Find My Tractor row points at a make page that exists;
- the NIOSH crossover tables are consistent (one table URL, MAX GVW, test weight, test tractor and
  testing report per design), point at
  make pages that exist, and cover every design the guide's NIOSH entries point to;
- every data file is under 10 MB.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

from .parse import model_key

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 10 * 1024 * 1024


def validate(data_dir: Path, schema_path: Path | None = None) -> list[str]:
    errors: list[str] = []
    schema_path = schema_path or ROOT / "schema" / "rops.schema.json"
    jp = data_dir / "rops.json"
    if not jp.exists():
        return [f"{jp} is missing"]
    data = json.loads(jp.read_text(encoding="utf-8"))
    try:
        import jsonschema
    except ImportError:  # pragma: no cover - CI installs it
        return ["jsonschema is not installed: run `python -m pip install jsonschema` (validate.py needs it; the other scripts do not)"]
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for e in sorted(v.iter_errors(data), key=lambda e: list(e.absolute_path))[:50]:
        errors.append(f"schema: {'/'.join(str(p) for p in e.absolute_path)}: {e.message[:200]}")

    makes = {m["make_slug"]: m for m in data.get("makes", [])}
    suppliers = {s["supplier_id"] for s in data.get("suppliers", [])}
    rows = data.get("rows", [])
    seen_ids = set()
    per_make: dict[str, int] = {}
    for r in rows:
        rid = r.get("row_id")
        if rid in seen_ids:
            errors.append(f"duplicate row_id {rid}")
        seen_ids.add(rid)
        if r.get("model_key") != model_key(r.get("model", "")):
            errors.append(f"row {rid}: model_key {r.get('model_key')!r} does not match model {r.get('model')!r}")
        m = makes.get(r.get("make_slug"))
        if m is None:
            errors.append(f"row {rid}: unknown make {r.get('make_slug')}")
            continue
        if r.get("capture_url") != m.get("capture_url") or r.get("page_sha256") != m.get("page_sha256"):
            errors.append(f"row {rid}: not from the capture its make uses ({m.get('capture_url')})")
        if m.get("status") not in ("ok", "partial"):
            errors.append(f"row {rid}: make {m['make_slug']} has status {m.get('status')} but has rows")
        for k in ("capture_url", "capture_date", "page_sha256", "retrieved_at", "original_url"):
            if not r.get(k):
                errors.append(f"row {rid}: missing provenance field {k}")
        if r.get("supplier_id") not in suppliers:
            errors.append(f"row {rid}: supplier {r.get('supplier_id')} not in suppliers")
        per_make[r["make_slug"]] = per_make.get(r["make_slug"], 0) + int(r.get("listed_count", 1))
    for slug, m in makes.items():
        if m.get("row_count") != per_make.get(slug, 0):
            errors.append(f"make {slug}: row_count {m.get('row_count')} but rows add up to {per_make.get(slug, 0)}")
        if m.get("status") in ("no capture", "no complete capture") and m.get("capture_url"):
            errors.append(f"make {slug}: status {m['status']} but has a capture_url")
    for s in data.get("suppliers", []):
        results = [c.get("result") for c in s.get("url_checks", [])]
        if [c.get("url") for c in s.get("url_checks", [])] != s.get("urls"):
            errors.append(f"supplier {s.get('supplier_id')}: url_checks do not cover its urls")
        for gone in ("parked", "moved"):
            if gone in results and s.get("website_status") not in ("parked", "moved"):
                errors.append(f"supplier {s.get('supplier_id')}: a listed address is {gone} but website_status is {s.get('website_status')}")
        if s.get("website_status") == "answered" and any(r in ("parked", "moved", "dead") for r in results):
            errors.append(f"supplier {s.get('supplier_id')}: reads 'answered' although an address is parked, moved or dead")
    current = {(r["make_slug"], r["model_key"], r["supplier_id"]) for r in rows}
    for r in data.get("removed", []):
        if (r["make_slug"], r["model_key"], r["supplier_id"]) in current:
            errors.append(f"removed pair {r['make_slug']} {r['model']} {r['supplier']} is also a current listing")
    if not rows:
        errors.append("the dataset has no rows (did the fetch fail?)")
    if not any(m.get("row_count") for m in makes.values()):
        errors.append("no make has any listing (did the fetch fail?)")
    c = data.get("dataset", {}).get("counts", {})
    if c.get("rows") != len(rows):
        errors.append(f"counts.rows {c.get('rows')} != {len(rows)}")

    for f in data.get("find_my_tractor", []):
        if f.get("make_slug") not in makes:
            errors.append(f"find_my_tractor: {f.get('brand')} points at unknown make {f.get('make_slug')}")

    designs: dict[str, tuple] = {}
    for n in data.get("niosh_crossover", []):
        if n.get("make_slug") not in makes:
            errors.append(f"niosh_crossover: {n.get('design')} {n.get('model')} points at unknown make {n.get('make_slug')}")
        if n.get("model_key") != model_key(n.get("model", "")):
            errors.append(f"niosh_crossover: {n.get('design')} {n.get('model')}: model_key does not match")
        k = (n.get("table_url"), n.get("max_gvw_lb"), n.get("test_weight_lb"), n.get("test_tractor"), n.get("test_report_url"))
        if designs.setdefault(n.get("design"), k) != k:
            errors.append(f"niosh_crossover: design {n.get('design')} has more than one table URL, MAX GVW, "
                          "test weight, test tractor or testing report")
    for r in rows:
        if r.get("supplier_kind") != "plans":
            continue
        m = re.search(r"look under (.+?) Crossover Models", r.get("variant_notes", ""), re.I)
        if m and (m.group(1).strip() + " series") not in designs:
            errors.append(f"row {r.get('row_id')}: the guide points to NIOSH's {m.group(1)!r} table, which niosh_crossover lacks")

    cp = data_dir / "rops.csv"
    if cp.exists():
        from .build import ROW_COLUMNS

        with cp.open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            csv_rows = list(reader)
            header = reader.fieldnames
        if header != ROW_COLUMNS:
            errors.append(f"rops.csv columns {header} are not {ROW_COLUMNS}")
        elif len(csv_rows) != len(rows):
            errors.append(f"rops.csv has {len(csv_rows)} rows but rops.json has {len(rows)}")
        else:
            for i, (c, j) in enumerate(zip(csv_rows, rows)):
                diff = [k for k in ROW_COLUMNS if c.get(k, "") != str(j.get(k, ""))]
                if diff:
                    errors.append(f"rops.csv row {i + 1} ({c.get('row_id')}) differs from rops.json in {', '.join(diff)}")
                    break
    else:
        errors.append("rops.csv is missing")
    jsp = data_dir / "rops-data.js"
    if jsp.exists():
        txt = jsp.read_text(encoding="utf-8")
        start = txt.find("window.ROPS_DATA = ")
        if start == -1:
            errors.append("rops-data.js does not assign window.ROPS_DATA")
        else:
            body = txt[start + len("window.ROPS_DATA = ") :].rstrip().rstrip(";")
            if json.loads(body) != data:
                errors.append("rops-data.js differs from rops.json (re-run scripts/parse.py)")
    else:
        errors.append("rops-data.js is missing")
    for p in data_dir.iterdir():
        if p.is_file() and p.stat().st_size > MAX_BYTES:
            errors.append(f"{p} is over 10 MB")
    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    a = ap.parse_args(argv)
    errs = validate(a.data)
    if errs:
        print(f"{len(errs)} problem(s):", file=sys.stderr)
        for e in errs:
            print("  " + e, file=sys.stderr)
        return 1
    data = json.loads((a.data / "rops.json").read_text(encoding="utf-8"))
    c = data["dataset"]["counts"]
    print(f"OK: {c['rows']} rows, {c['models']} models, {c['makes']} makes, {c['suppliers']} suppliers; schema and cross-checks pass.")
    return 0
