"""Checks on the committed dataset in data/ (what the page and downloads actually ship)."""

import csv
import json
import re
from pathlib import Path

import pytest

from rops_finder.parse import known_person_names, model_key
from rops_finder.validate import validate

DATA = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="module")
def ds():
    return json.loads((DATA / "rops.json").read_text(encoding="utf-8"))


def test_schema_and_cross_checks_pass():
    assert validate(DATA) == []


def test_no_row_without_provenance(ds):
    assert ds["rows"]
    for r in ds["rows"]:
        assert re.fullmatch(r"https://web\.archive\.org/web/\d{14}/https?://rops\.(ca|mgcafe)\.uky\.edu/rops/[a-z0-9-]+", r["capture_url"]), r
        assert re.fullmatch(r"[0-9a-f]{64}", r["page_sha256"])
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["capture_date"])
        assert r["retrieved_at"].endswith("Z")
        # the capture date in the URL is the row's capture date
        assert r["capture_url"].split("/web/")[1][:8] == r["capture_date"].replace("-", "")


def test_csv_rows_have_provenance_too():
    with (DATA / "rops.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows
    for r in rows:
        for k in ("capture_url", "capture_date", "page_sha256", "retrieved_at", "original_url"):
            assert r[k], (k, r["row_id"])


def test_model_keys(ds):
    for r in ds["rows"]:
        assert r["model_key"] == model_key(r["model"])


def test_no_personal_contacts(ds):
    for s in ds["suppliers"]:
        for e in s["emails"]:
            assert e.split("@")[0].lower() in {"sales", "info", "parts", "service", "orders", "support", "contact"}, e
    text = (DATA / "rops.csv").read_text(encoding="utf-8") + (DATA / "suppliers.csv").read_text(encoding="utf-8")
    assert "gmail.com" not in text and "cebridge.net" not in text
    # personal names are checked by hash, so this test does not republish them either
    assert known_person_names(text) == set()
    iron = next(s for s in ds["suppliers"] if s["supplier_id"] == "iron-bull")
    assert iron["phones"] == ["800-529-4015"] and iron["personal_phones_omitted"] >= 1


def test_no_personal_names_anywhere_in_the_repository():
    root = DATA.parent
    files = [p for p in root.rglob("*") if p.is_file() and p.suffix in (".py", ".js", ".csv", ".json", ".md", ".html")
             and not any(part in ("cache", "node_modules", ".git", ".venv", "venv") for part in p.relative_to(root).parts)]
    assert len(files) > 20
    for p in files:
        assert known_person_names(p.read_text(encoding="utf-8", errors="replace")) == set(), p


def test_hercules_distributor_site_is_parked_and_says_why(ds):
    """Reviewer repro: justtractorparts.com, the guide's only Hercules contact, has been a parked
    domain since Dec 2022 (web archive). It must never read 'answered' or be shown as current."""
    herc = next(s for s in ds["suppliers"] if s["supplier_id"] == "hercules")
    assert herc["website_status"] == "parked"
    assert "parked domain" in herc["status_note"]
    chk = next(c for c in herc["url_checks"] if c["url"] == "http://justtractorparts.com/")
    assert chk["result"] == "parked"
    assert chk["archived_url"] == "https://web.archive.org/web/20221006045057/http://justtractorparts.com/"
    assert "https://web.archive.org/web/20221208172257/http://justtractorparts.com/" in chk["evidence_urls"]
    assert "Dec 2022" in chk["detail"]


def test_link_evidence_file_only_adds_caution():
    with (DATA / "link_evidence.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows
    for r in rows:
        assert r["result"] in ("", "parked", "moved", "dead"), r
        assert r["detail"] and r["evidence_urls"]
        for u in r["evidence_urls"].split(" | "):
            assert u.startswith("https://"), u
        if r["archived_url"]:
            assert re.match(r"https://(web\.archive\.org/web/\d{14}/|archive\.cdc\.gov/)", r["archived_url"]), r


def test_every_make_on_the_guide_home_page_is_present(ds):
    on_home = [m for m in ds["makes"] if m["listed_on_home_page"] == "yes"]
    assert len(on_home) == 30


def test_no_kit_claims_from_removed_rows(ds):
    current = {(r["make_slug"], r["model_key"], r["supplier_id"]) for r in ds["rows"]}
    for r in ds["removed"]:
        assert (r["make_slug"], r["model_key"], r["supplier_id"]) not in current


def test_rebate_states_never_claim_funding(ds):
    assert ds["rebate_states"]
    for r in ds["rebate_states"]:
        assert r["funding_now"].startswith("unknown")
        assert r["source_url"].startswith("https://www.ropsr4u.org/")


def test_niosh_rows_are_plans_not_kits(ds):
    niosh = [r for r in ds["rows"] if "NIOSH" in r["supplier"]]
    assert niosh
    assert all(r["supplier_kind"] == "plans" and r["channel"] == "design plans (not a kit)" for r in niosh)


# ---- gate repros, 2026-12-01 ----

def test_saf_t_cab_names_the_dealers_the_guide_named(ds):
    s = next(s for s in ds["suppliers"] if s["supplier_id"] == "saf-t-cab")
    assert s["phones"] == [] and s["emails"] == [] and s["urls"] == []
    assert s["dealers_named"] == "dealers such as AGCO, Case, and New Holland"


def test_hercules_context_separates_distributor_from_maker(ds):
    herc = next(s for s in ds["suppliers"] if s["supplier_id"] == "hercules")
    assert herc["website_status"] == "parked"  # still UNKNOWN: context never changes the verdict
    assert "does not show whether the maker still sells" in herc["status_note"]
    assert "out of business" not in herc["status_note"]
    notes = herc["context_notes"]
    assert notes and "Australian company" in notes[0]["note"] and "distributor" in notes[0]["note"]
    assert all(u.startswith("https://web.archive.org/web/") for u in notes[0]["evidence_urls"])


def test_supplier_notes_file_points_at_real_suppliers(ds):
    ids = {s["supplier_id"] for s in ds["suppliers"]}
    with (DATA / "supplier_notes.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows
    for r in rows:
        assert r["supplier_id"] in ids
        assert r["note"] and all(u.startswith("https://") for u in r["evidence_urls"].split(" | "))


def test_find_my_tractor_copy_is_dated_and_points_at_make_pages(ds):
    fmt = ds["find_my_tractor"]
    assert len(fmt) >= 15
    slugs = {m["make_slug"] for m in ds["makes"]}
    for f in fmt:
        assert f["make_slug"] in slugs
        assert f["source_url"] == "https://www.ropsr4u.org/rops-program/find-my-tractor/"
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", f["checked_on"])
    assert {"Sierra Tractor", "Iron Bull", "Hoye Tractor"} <= {f["supplier"] for f in fmt}
    # the program's page names neither Hercules nor Saf-T-Cab
    assert not any(f["supplier"] in ("Hercules", "Saf-T-Cab") for f in fmt)


def test_supplier_counts_say_which_suppliers_have_listings(ds):
    c = ds["dataset"]["counts"]
    assert c["suppliers_with_listings"] == sum(1 for s in ds["suppliers"] if s["row_count"])
    assert c["commercial_suppliers_with_listings"] == sum(1 for s in ds["suppliers"] if s["row_count"] and s["kind"] == "commercial")
    assert c["suppliers"] > c["suppliers_with_listings"]  # Case IH is on the supplier list with no listings


def test_aliases_ask_before_an_uncovered_make(ds):
    al = ds["aliases"]
    unc = {u["alias"] for u in al["uncovered_makes"]}
    massey = next(a for a in al["make_aliases"] if a["alias"] == "massey")
    assert massey["ask_uncovered"] == ["massey harris"] and "massey harris" in unc
    assert "Massey-Harris" in al["make_notes"]["massey-ferguson-ferguson"]
    covered = {m["make_name"].lower() for m in ds["makes"]}
    for u in al["uncovered_makes"]:
        assert u["name"].lower() not in covered


def test_every_supplier_channel_in_the_built_data(ds):
    """The fixtures are invented skeletons, so the real wording is checked here, on the committed build."""
    ch = {s["supplier_id"]: s["channel"] for s in ds["suppliers"]}
    assert ch == {
        "bare-co": "through distributors (dealers)", "case-ih": "dealers only", "fredricks-equipment": "direct or through dealers",
        "hercules": "dealers only", "iron-bull": "direct sales", "john-deere": "dealers only", "kubota": "dealers only",
        "saf-t-cab": "dealers only", "niosh-design-plans": "design plans (not a kit)", "zetor-north-america": "unknown",
    }


# ---- gate repros, 2026-12-01 (round 2) ----

def test_iron_bull_carries_the_guides_canopy_warning(ds):
    """High: the guide's supplier list says Iron Bull 'also makes canopy supports that are not certified ROPS'."""
    iron = next(s for s in ds["suppliers"] if s["supplier_id"] == "iron-bull")
    assert iron["supplier_caveats"] == ("Iron Bull also makes canopy supports that are not certified ROPS; potential customers "
                                        "should be certain to specify the appropriate product.")
    assert iron["row_count"] >= 79


def test_niosh_crossover_matches_the_cdc_tables(ds):
    """Each CROPS design's models, years and weights, as NIOSH's crossover table prints them.
    Numbers from the four '-Crossover-models-508.pdf' tables on CDC's archived CROPS page (read 2026-12-01)."""
    designs = {}
    for n in ds["niosh_crossover"]:
        designs.setdefault(n["design"], set()).add(n["max_gvw_lb"])
    assert designs == {"Ford 8N series": {4649}, "Ford 3000 series": {5077}, "Ford 4000 series": {5750},
                       "Massey Ferguson 135 series": {5526}}
    by = {(n["design"], n["model"]): n for n in ds["niosh_crossover"]}
    assert by[("Ford 3000 series", "2000")]["years"] == "1965-1975"
    assert by[("Ford 4000 series", "4000")]["ballasted_lb"] == 8215
    assert by[("Massey Ferguson 135 series", "150")]["ballasted_lb"] == 6605
    assert by[("Ford 8N series", "8N")]["ballasted_lb"] == 4718


def test_niosh_test_weights_come_from_the_tables_and_testing_reports(ds):
    """Gate 3 (high): each table prints a Test Weight above its MAX GVW, and NIOSH's 2021 testing reports give it as the
    reference mass (mt) of the tractor the design was tested on (pdftotext of the four
    '_Testing_Report_March-11-2021-508.pdf' files, read 2026-12-01). The 'Extension to Other Machines' line of the 8N
    report names the Ford 2N and 9N, not the NAA that the table also lists."""
    base = "https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/pdfs/"
    want = {
        "Ford 8N series": (4649, 4718, "Ford 8N", base + "ford-8n/Ford_8N_Testing_Report_March-11-2021-508.pdf"),
        "Ford 3000 series": (5077, 7000, "Ford 3000", base + "ford-3000/Ford_3000_Testing_Report_March-11-2021-508.pdf"),
        "Ford 4000 series": (5750, 8400, "Ford 4600", base + "ford-4000/Ford_4000_Testing_Report_March-11-2021-508.pdf"),
        "Massey Ferguson 135 series": (5526, 6000, "Massey Ferguson 135", base + "mf-135/MF_135_Testing_Report_March-11-2021-508.pdf"),
    }
    got = {n["design"]: (n["max_gvw_lb"], n["test_weight_lb"], n["test_tractor"], n["test_report_url"]) for n in ds["niosh_crossover"]}
    assert got == want
    for design, (gvw, test_weight, _, _) in want.items():
        assert test_weight > gvw, design  # the tested configuration is above MAX GVW: MAX GVW is not a tested ceiling
    # the "Tractor tested" row of each table
    assert {(n["design"], n["model"]) for n in ds["niosh_crossover"] if n["tested"]} == {
        ("Ford 8N series", "8N"), ("Ford 3000 series", "3000"), ("Ford 4000 series", "4600"), ("Massey Ferguson 135 series", "135")}
    assert [n["model"] for n in ds["niosh_crossover"] if not n["in_test_report"]] == ["NAA"]


def test_readme_and_sources_do_not_state_a_niosh_weight_limit():
    """Gate 3 (high): README step 1 called MAX GVW "NIOSH's own fit limit" for "a tractor of at most 4,649 lb", and the
    Safety section said each design "fits only ... up to a maximum tractor weight". NIOSH's documents do not say that."""
    root = DATA.parent
    for name in ("README.md", "docs/SOURCES.md", "docs/SCHEMA.md", "index.html", "js/lookup.js"):
        text = re.sub(r"\s+", " ", (root / name).read_text(encoding="utf-8"))
        for claim in ("own fit limit", "at most 4,649", "fits only", "only up to the maximum", "up to a maximum tractor weight",
                      "treat a heavier tractor as outside", "above that maximum", "weight limits)", "maximum tractor weight"):
            assert claim not in text, f"{name}: {claim!r}"
    readme = re.sub(r"\s+", " ", (root / "README.md").read_text(encoding="utf-8"))
    assert "The maximum gross vehicle weight (GVW) of the tractor is also shown." in readme
    assert "Test Weight" in readme and "reference mass" in readme
    assert "does not state whether a tractor heavier" in readme
    sources = (root / "docs" / "SOURCES.md").read_text(encoding="utf-8")
    for url in ("ford-8n/Ford_8N_Testing_Report_March-11-2021-508.pdf", "ford-3000/Ford_3000_Testing_Report_March-11-2021-508.pdf",
                "ford-4000/Ford_4000_Testing_Report_March-11-2021-508.pdf", "mf-135/MF_135_Testing_Report_March-11-2021-508.pdf"):
        assert url in sources
    assert "indemnify" in sources  # gate 3 nonblocking: the NIOSH conditions list carries the indemnity term too


def test_readme_says_to_enroll_for_a_rebate_before_ordering():
    """Gate 3 (high): the rebate program says kits bought before enrolling are not eligible."""
    readme = re.sub(r"\s+", " ", (DATA.parent / "README.md").read_text(encoding="utf-8"))
    assert "are not eligible for a rebate" in readme
    assert "pre-approval" in readme


def test_page_wording_matches_the_guide_and_disclaims_niosh():
    """Gate 3 (nonblocking): the meta description said 'as certified by their makers' (the guide's word is
    'self-certify'), the README said 'commercial certified kits', and the footer did not disclaim NIOSH."""
    root = DATA.parent
    page = (root / "index.html").read_text(encoding="utf-8")
    readme = re.sub(r"\s+", " ", (root / "README.md").read_text(encoding="utf-8"))
    assert "certified by their makers" not in page and "commercial certified kits" not in readme
    assert "Not affiliated with the University of Kentucky, NIOSH or the National ROPS Rebate Program" in page


def test_every_niosh_entry_resolves_to_a_crossover_table(ds):
    tables = {(n["make_slug"], n["model_key"]) for n in ds["niosh_crossover"]}
    designs = {n["design"] for n in ds["niosh_crossover"]}
    plans = [r for r in ds["rows"] if r["supplier_kind"] == "plans"]
    assert len(plans) >= 26
    for r in plans:
        m = re.search(r"look under (.+?) Crossover Models", r["variant_notes"])
        assert (r["make_slug"], r["model_key"]) in tables or (m and m.group(1) + " series" in designs), r["model"]
