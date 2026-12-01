"""Build tests: a small fake cache made from the real fixtures, run through build()."""

import csv
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from rops_finder.build import build
from rops_finder.validate import validate

FIX = Path(__file__).parent / "fixtures"
REPO = Path(__file__).resolve().parents[1]


def add_capture(cache: Path, manifest: list, original: str, ts: str, fixture: str, kind: str, bad_hash=False):
    key = original.split("://", 1)[1].rstrip("/").lower()
    key = key if "/" in key else key + "/"
    folder = cache / "captures" / key.replace("/", "__")
    folder.mkdir(parents=True, exist_ok=True)
    body = (FIX / fixture).read_bytes()
    (folder / f"{ts}.html").write_bytes(body)
    meta = {
        "page_key": key,
        "original": original,
        "requested_timestamp": ts,
        "timestamp": ts,
        "capture_url": f"https://web.archive.org/web/{ts}/{original}",
        "raw_url": f"https://web.archive.org/web/{ts}id_/{original}",
        "file": f"captures/{key.replace('/', '__')}/{ts}.html",
        "retrieved_at": "2026-11-30T12:00:00Z",
        "http_status": 200,
        "sha256": ("0" * 64) if bad_hash else hashlib.sha256(body).hexdigest(),
        "bytes": len(body),
        "error": None,
        "kind": kind,
    }
    (folder / f"{ts}.json").write_text(json.dumps(meta))
    manifest.append(meta)


@pytest.fixture()
def built(tmp_path):
    cache, data = tmp_path / "cache", tmp_path / "data"
    data.mkdir()
    shutil.copy(REPO / "data" / "aliases.json", data / "aliases.json")
    shutil.copy(REPO / "data" / "rebate_states.csv", data / "rebate_states.csv")
    m = []
    ford = "https://rops.ca.uky.edu/rops/ford-new-holland"
    add_capture(cache, m, ford, "20250813021021", "d9_ford_truncated.html", "make")  # newest, but cut short
    add_capture(cache, m, ford, "20250512234408", "d9_ford_rows.html", "make")  # older, complete
    ac = "https://rops.ca.uky.edu/rops/allis-chalmers"
    add_capture(cache, m, ac, "20250813020847", "d9_allis_chalmers_no_results.html", "make")
    add_capture(cache, m, ac, "20221208235437", "d7_allis_chalmers_empty.html", "make")
    add_capture(cache, m, ac, "20191105142027", "d7_allis_chalmers_rows.html", "make")
    add_capture(cache, m, "https://rops.ca.uky.edu/rops/belarus", "20250813020854", "d9_ford_rows.html", "make", bad_hash=True)
    add_capture(cache, m, "https://rops.ca.uky.edu/content/list-rops-suppliers", "20250813020718", "d9_suppliers.html", "suppliers")
    add_capture(cache, m, "https://rops.ca.uky.edu/", "20250813020500", "d9_home.html", "home")
    add_capture(cache, m, "http://rops.ca.uky.edu/", "20260313134331", "under_construction.html", "home")
    (cache / "manifest.json").write_text(json.dumps({"captures": m}))
    with (data / "links.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["url", "result", "http_status", "final_url", "error", "checked_at"])
        w.writeheader()
        w.writerow({"url": "http://justtractorparts.com/", "result": "dead", "http_status": "", "final_url": "", "error": "gaierror", "checked_at": "2026-11-30T12:00:00Z"})
        w.writerow({"url": "https://www.bare-co.com/home.aspx", "result": "answered", "http_status": "200", "final_url": "", "error": "", "checked_at": "2026-11-30T12:00:00Z"})
    ds = build(cache, data, verbose=False)
    return ds, data


def test_truncated_newest_capture_is_skipped_for_older_complete_one(built):
    ds, _ = built
    ford = next(x for x in ds["makes"] if x["make_slug"] == "ford-new-holland")
    assert ford["status"] == "ok"
    assert "20250512234408" in ford["capture_url"]
    assert all("20250512234408" in r["capture_url"] for r in ds["rows"] if r["make_slug"] == "ford-new-holland")


def test_every_row_has_provenance(built):
    ds, _ = built
    assert ds["rows"]
    for r in ds["rows"]:
        assert r["capture_url"].startswith("https://web.archive.org/web/")
        assert len(r["page_sha256"]) == 64
        assert r["retrieved_at"] and r["capture_date"] and r["original_url"]


def test_duplicate_rows_become_listed_count(built):
    ds, _ = built
    saf = [r for r in ds["rows"] if r["model"] == "2000" and r["supplier"] == "Saf-T-Cab"]
    assert len(saf) == 1 and saf[0]["listed_count"] == 2


def test_newest_complete_capture_wins_over_most_rows(built):
    """Allis-Chalmers: 2019 listed Laurin kits; 2025 says 'No Results Found'. The dataset must not resurrect them."""
    ds, _ = built
    ac = next(x for x in ds["makes"] if x["make_slug"] == "allis-chalmers")
    assert ac["status"] == "ok-empty"
    assert ac["row_count"] == 0
    assert not [r for r in ds["rows"] if r["make_slug"] == "allis-chalmers"]
    removed = [r for r in ds["removed"] if r["make_slug"] == "allis-chalmers"]
    assert removed and all(r["supplier"] == "Laurin" for r in removed)
    assert all("cease manufacturing" in r["ceased_notice"] for r in removed)


def test_unexplained_empty_newest_capture_beats_older_rows(tmp_path):
    """A newer complete page with no rows and no 'No Results' marker must not let older rows through."""
    cache, data = tmp_path / "cache", tmp_path / "data"
    data.mkdir()
    shutil.copy(REPO / "data" / "aliases.json", data / "aliases.json")
    m = []
    ac = "https://rops.ca.uky.edu/rops/allis-chalmers"
    add_capture(cache, m, ac, "20221208235437", "d7_allis_chalmers_empty.html", "make")
    add_capture(cache, m, ac, "20191105142027", "d7_allis_chalmers_rows.html", "make")
    (cache / "manifest.json").write_text(json.dumps({"captures": m}))
    ds = build(cache, data, verbose=False)
    mk = next(x for x in ds["makes"] if x["make_slug"] == "allis-chalmers")
    assert mk["status"] == "check-empty" and mk["row_count"] == 0
    assert ds["rows"] == []
    assert ds["removed"] and ds["removed"][0]["supplier"] == "Laurin"


def test_hash_mismatch_capture_is_not_used(built):
    ds, _ = built
    be = next(x for x in ds["makes"] if x["make_slug"] == "belarus")
    assert be["status"] == "no complete capture"
    assert be["row_count"] == 0 and be["capture_url"] == ""


def test_makes_from_home_page_without_capture_are_listed_as_no_capture(built):
    ds, _ = built
    assert len(ds["makes"]) == 30
    zetor = next(x for x in ds["makes"] if x["make_slug"] == "zetor")
    assert zetor["status"] == "no capture"


def test_offline_evidence_recorded(built):
    ds, _ = built
    ev = ds["dataset"]["offline_evidence"]
    assert ev and ev[0]["title"] == "Under Construction"


def test_supplier_link_status_and_niosh_kind(built):
    ds, _ = built
    sup = {s["supplier_id"]: s for s in ds["suppliers"]}
    assert sup["hercules"]["website_status"] == "dead"
    assert "may be out of business" in sup["hercules"]["status_note"]
    assert sup["bare-co"]["website_status"] == "answered"
    assert sup["saf-t-cab"]["website_status"] == "no website listed"
    assert sup["niosh-design-plans"]["kind"] == "plans"
    for s in ds["suppliers"]:
        for e in s["emails"]:
            assert e.split("@")[0] in {"sales", "parts", "info"}, e


def test_outputs_validate_and_agree(built):
    _, data = built
    assert validate(data) == []
    changes = (data / "CHANGES.md").read_text()
    assert "Laurin" in changes and "(used)" in changes


def test_validate_catches_a_row_without_provenance(built):
    _, data = built
    d = json.loads((data / "rops.json").read_text())
    d["rows"][0]["capture_url"] = ""
    (data / "rops.json").write_text(json.dumps(d))
    errs = validate(data)
    assert any("capture_url" in e for e in errs)


def test_validate_refuses_an_empty_dataset(built):
    """A fetch that silently got nothing must not pass validation as 'OK'."""
    _, data = built
    d = json.loads((data / "rops.json").read_text())
    d["rows"] = []
    for m in d["makes"]:
        m["row_count"] = 0
    d["dataset"]["counts"]["rows"] = 0
    (data / "rops.json").write_text(json.dumps(d))
    errs = validate(data)
    assert any("no rows" in e for e in errs)


# ---- link evidence and website status (reviewer repro: justtractorparts.com, 2026-12-01) ----

from rops_finder.build import load_evidence, website_status  # noqa: E402

LINK_COLS = ["url", "result", "http_status", "final_url", "error", "checked_at"]


def link(url, result, **kw):
    return url, {"url": url, "result": result, "http_status": kw.get("status", ""), "final_url": kw.get("final", ""),
                 "error": kw.get("error", ""), "checked_at": "2026-12-01T00:00:00Z"}


def test_parked_or_moved_address_outweighs_another_that_answers():
    links = dict([link("http://own.example/", "parked"), link("https://www.facebook.com/own/", "answered")])
    assert website_status(["http://own.example/", "https://www.facebook.com/own/"], links)[0] == "parked"
    links = dict([link("http://own.example/", "moved"), link("https://www.facebook.com/own/", "answered")])
    assert website_status(["http://own.example/", "https://www.facebook.com/own/"], links)[0] == "moved"
    # unchanged: one dead deep link among answering ones still reads answered; all dead reads dead
    links = dict([link("http://a.example/x.aspx", "check"), link("http://a.example/", "answered")])
    assert website_status(["http://a.example/x.aspx", "http://a.example/"], links)[0] == "answered"
    links = dict([link("http://a.example/", "dead")])
    assert website_status(["http://a.example/"], links)[0] == "dead"


def test_timeout_alone_is_check_but_evidence_makes_it_parked(tmp_path):
    links = dict([link("http://justtractorparts.com/", "check", error="TimeoutError: timed out")])
    assert website_status(["http://justtractorparts.com/"], links)[0] == "check"
    ev = load_evidence(REPO / "data")
    assert ev["http://justtractorparts.com/"]["result"] == "parked"
    assert website_status(["http://justtractorparts.com/"], links, ev)[0] == "parked"


def test_evidence_can_never_make_a_supplier_read_answered(tmp_path):
    (tmp_path / "link_evidence.csv").write_text(
        "url,result,detail,evidence_urls,archived_url,archived_date,checked_at\n"
        "http://x.example/,answered,looks fine,https://web.archive.org/web/20250101000000/http://x.example/,,,2026-12-01T00:00:00Z\n")
    with pytest.raises(SystemExit):
        load_evidence(tmp_path)
    (tmp_path / "link_evidence.csv").write_text(
        "url,result,detail,evidence_urls,archived_url,archived_date,checked_at\n"
        "http://x.example/,parked,,,,,2026-12-01T00:00:00Z\n")
    with pytest.raises(SystemExit):  # evidence rows need a detail and an evidence URL
        load_evidence(tmp_path)


def test_build_applies_evidence_even_when_linkcheck_said_answered(built, tmp_path):
    """If a parking page ever fooled the live check, the hand-checked archive evidence still wins."""
    _, data = built
    shutil.copy(REPO / "data" / "link_evidence.csv", data / "link_evidence.csv")
    with (data / "links.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LINK_COLS)
        w.writeheader()
        w.writerow(link("http://justtractorparts.com/", "answered", status="200")[1])
    cache = data.parent / "cache"
    ds = build(cache, data, verbose=False)
    herc = next(s for s in ds["suppliers"] if s["supplier_id"] == "hercules")
    assert herc["website_status"] == "parked"
    assert "parked domain" in herc["status_note"]
    chk = herc["url_checks"][0]
    assert chk["linkcheck_result"] == "answered" and chk["result"] == "parked"
    assert chk["archived_url"].startswith("https://web.archive.org/web/2022")
    assert any("20221208" in u for u in chk["evidence_urls"])
    assert validate(data) == []


def test_validate_catches_a_parked_supplier_that_reads_answered(built):
    _, data = built
    d = json.loads((data / "rops.json").read_text())
    s = next(s for s in d["suppliers"] if s["supplier_id"] == "hercules")
    s["url_checks"][0]["result"] = "parked"
    s["website_status"] = "answered"
    (data / "rops.json").write_text(json.dumps(d))
    assert any("parked" in e for e in validate(data))


# ---- gate repros, 2026-12-01 ----

def test_build_carries_dealers_named_and_context_notes(built, tmp_path):
    ds, data = built
    sup = {s["supplier_id"]: s for s in ds["suppliers"]}
    assert sup["saf-t-cab"]["dealers_named"] == "dealers such as AGCO, Case, and New Holland"
    assert sup["hercules"]["context_notes"] == []  # no supplier_notes.csv in this build
    with (data / "suppliers.csv").open(encoding="utf-8", newline="") as f:
        row = next(r for r in csv.DictReader(f) if r["supplier_id"] == "saf-t-cab")
    assert row["dealers_named"] == "dealers such as AGCO, Case, and New Holland"


def test_supplier_notes_and_find_my_tractor_are_loaded_but_never_change_a_verdict(built):
    _, data = built
    shutil.copy(REPO / "data" / "supplier_notes.csv", data / "supplier_notes.csv")
    shutil.copy(REPO / "data" / "find_my_tractor.csv", data / "find_my_tractor.csv")
    ds = build(data.parent / "cache", data, verbose=False)
    herc = next(s for s in ds["suppliers"] if s["supplier_id"] == "hercules")
    assert herc["context_notes"] and herc["website_status"] == "dead"  # from links.csv in this fixture build
    assert ds["find_my_tractor"] and all(f["source_url"].startswith("https://www.ropsr4u.org/") for f in ds["find_my_tractor"])
    assert validate(data) == []


def test_supplier_notes_need_evidence(tmp_path):
    from rops_finder.build import load_supplier_notes

    (tmp_path / "supplier_notes.csv").write_text("supplier_id,note,evidence_urls,checked_at\nhercules,Some note,,2026-12-01T00:00:00Z\n")
    with pytest.raises(SystemExit):
        load_supplier_notes(tmp_path)


def test_validate_compares_csv_and_json_field_by_field(built):
    """Gate: validate.py checked only row_id order, while SCHEMA.md says the files hold the same rows."""
    _, data = built
    with (data / "rops.csv").open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        cols, rows = reader.fieldnames, list(reader)
    rows[0]["channel"] = "direct sales" if rows[0]["channel"] != "direct sales" else "dealers only"
    with (data / "rops.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    errs = validate(data)
    assert any("differs from rops.json in channel" in e for e in errs), errs


# ---- gate repros, 2026-12-01 (round 2) ----

def test_build_carries_the_not_a_rops_warning(built):
    """High: the guide's Iron Bull warning ("also makes canopy supports that are not certified ROPS") was dropped."""
    ds, data = built
    sup = {s["supplier_id"]: s for s in ds["suppliers"]}
    assert "canopy frames that are not certified ROPS" in sup["iron-bull"]["supplier_caveats"]
    assert all(s["supplier_caveats"] == "" for k, s in sup.items() if k != "iron-bull")
    with (data / "suppliers.csv").open(encoding="utf-8", newline="") as f:
        row = next(r for r in csv.DictReader(f) if r["supplier_id"] == "iron-bull")
    assert "not certified ROPS" in row["supplier_caveats"]


def test_niosh_crossover_tables_are_loaded_and_checked(built):
    """High: the NIOSH note left out NIOSH's model, year and maximum-weight limits for each CROPS design."""
    _, data = built
    shutil.copy(REPO / "data" / "niosh_crossover.csv", data / "niosh_crossover.csv")
    ds = build(data.parent / "cache", data, verbose=False)
    by = {(n["design"], n["model"]): n for n in ds["niosh_crossover"]}
    assert by[("Ford 3000 series", "2000")]["years"] == "1965-1975"
    assert by[("Ford 3000 series", "2000")]["max_gvw_lb"] == 5077 and by[("Ford 3000 series", "2000")]["ballasted_lb"] == 6015
    assert by[("Ford 8N series", "8N")]["max_gvw_lb"] == 4649 and by[("Ford 8N series", "8N")]["ballasted_lb"] == 4718
    assert by[("Ford 8N series", "8N")]["test_weight_lb"] == 4718 and by[("Ford 8N series", "NAA")]["in_test_report"] is False
    assert validate(data) == []
    # gate 3: one test weight per design; a second one is a validation error
    d = json.loads((data / "rops.json").read_text(encoding="utf-8"))
    next(n for n in d["niosh_crossover"] if n["model"] == "9N")["test_weight_lb"] = 4649
    (data / "rops.json").write_text(json.dumps(d))
    assert any("test weight" in e for e in validate(data))
    shutil.copy(REPO / "data" / "niosh_crossover.csv", data / "niosh_crossover.csv")
    build(data.parent / "cache", data, verbose=False)
    # a guide NIOSH entry that points to a table we do not have is a validation error
    d = json.loads((data / "rops.json").read_text(encoding="utf-8"))
    r = next(r for r in d["rows"] if r["supplier_kind"] == "plans")
    r["variant_notes"] = "Go to the NIOSH website and look under Ford 9999 Crossover Models."
    (data / "rops.json").write_text(json.dumps(d))
    assert any("Ford 9999" in e for e in validate(data))


def test_niosh_crossover_needs_a_cdc_table_and_a_maximum_weight(tmp_path):
    from rops_finder.build import NIOSH_CROSSOVER_COLUMNS, load_niosh_crossover

    report = ("https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/pdfs/ford-8n/"
              "Ford_8N_Testing_Report_March-11-2021-508.pdf")
    table = "https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/pdfs/ford-8n/Ford-8N-Crossover-models-508.pdf"
    head = ",".join(NIOSH_CROSSOVER_COLUMNS) + "\n"
    good = f"Ford 8N series,{table},4649,4718,Ford 8N,{report},ford-new-holland,8N,1947-1952,4043,4718,yes,yes,2026-12-01\n"
    (tmp_path / "niosh_crossover.csv").write_text(head + good)
    assert load_niosh_crossover(tmp_path)[0]["test_weight_lb"] == 4718
    bad = [
        good.replace(table, "https://example.com/table.pdf"),                     # not CDC's table
        good.replace(",4649,", ",,"),                                             # no MAX GVW
        good.replace(",4718,Ford 8N,", ",,Ford 8N,"),                             # gate 3: no Test Weight
        good.replace(report, table),                                              # gate 3: not a testing report
        good.replace(",Ford 8N,", ",,"),                                          # gate 3: no test tractor
        good.replace(",yes,yes,", ",yes,,"),                                      # gate 3: in_test_report not yes/no
    ]
    for line in bad:
        assert line != good
        (tmp_path / "niosh_crossover.csv").write_text(head + line)
        with pytest.raises(SystemExit):
            load_niosh_crossover(tmp_path)
