"""Parser tests against invented skeleton pages that keep the markup of the two archived site templates
(tests/fixtures, written by scripts/make_fixtures.py; see SOURCES.json)."""

from pathlib import Path

import pytest

from rops_finder import parse

FIX = Path(__file__).parent / "fixtures"


def load(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


def test_d9_rows_parse_with_all_fields():
    pp = parse.parse_make_page(load("d9_ford_rows.html"))
    assert pp.template == "d9"
    assert pp.status == "ok"
    assert pp.unparsed == []
    models = {r["model"] for r in pp.rows}
    assert {"2000", "8N", "4100", "4100 LCG", "6610"} <= models
    for r in pp.rows:
        assert r["make"] == "Ford or New Holland"
        assert r["supplier"]
        assert r["channel"] != "unknown", r
    by = {(r["model"], r["supplier"]) for r in pp.rows}
    assert ("2000", "Saf-T-Cab") in by and ("2000", "Hercules") in by and ("2000", "BARE-Co") in by


def test_d9_duplicate_rows_are_kept_for_counting():
    pp = parse.parse_make_page(load("d9_ford_rows.html"))
    saf_2000 = [r for r in pp.rows if r["model"] == "2000" and r["supplier"] == "Saf-T-Cab"]
    assert len(saf_2000) == 2  # the guide lists it twice; the build turns this into listed_count=2


def test_channels_follow_the_guide_wording():
    pp = parse.parse_make_page(load("d9_ford_rows.html"))
    ch = {r["supplier"]: r["channel"] for r in pp.rows}
    assert ch["Saf-T-Cab"] == "dealers only"
    assert ch["Hercules"] == "dealers only"
    assert ch["BARE-Co"] == "through distributors (dealers)"
    assert ch["NIOSH Design Plans"] == "design plans (not a kit)"


def test_variant_notes_are_kept_and_artifact_removed():
    pp = parse.parse_make_page(load("d9_ford_rows.html"))
    notes_6610 = [r["variant_notes"] for r in pp.rows if r["model"] == "6610" and r["variant_notes"]]
    assert notes_6610 and all("square fenders" in n for n in notes_6610)
    hoop = [r for r in pp.rows if r["variant_notes"].startswith("Invented note: bolted crossbar")]
    assert hoop
    cleaned = [r for r in pp.rows if r["notes_cleaned"]]
    assert [(r["model"], r["supplier"]) for r in cleaned] == [("6610", "Saf-T-Cab")]
    for r in pp.rows:
        assert '"nvented' not in r["variant_notes"]


def test_hercules_row_contacts_are_role_addresses_only():
    pp = parse.parse_make_page(load("d9_ford_rows.html"))
    herc = next(r for r in pp.rows if r["supplier"] == "Hercules")
    assert "760-240-3336" in herc["contacts"]["phones"]
    assert herc["contacts"]["emails"] == ["sales@justtractorparts.com"]
    assert any("justtractorparts.com" in u for u in herc["contacts"]["urls"])


def test_d9_no_results_is_ok_empty_not_truncated():
    pp = parse.parse_make_page(load("d9_allis_chalmers_no_results.html"))
    assert pp.template == "d9"
    assert pp.no_results_marker is True
    assert pp.rows == []
    assert pp.status == "ok-empty"


def test_d7_rows_carry_rops_type_and_ceased_notice():
    pp = parse.parse_make_page(load("d7_allis_chalmers_rows.html"))
    assert pp.template == "d7"
    assert pp.status == "ok"
    assert len(pp.rows) == 2
    r = pp.rows[0]
    assert r["make"] == "Allis-Chalmers"
    assert r["supplier"] == "Laurin"
    assert r["rops_type"].startswith("2-Post")
    assert "cease manufacturing ROPS" in r["ceased_notice"]
    assert r["channel"] == "dealers only"


def test_personal_email_and_name_never_extracted():
    pp = parse.parse_make_page(load("d7_allis_chalmers_rows.html"))
    c = pp.rows[0]["contacts"]
    assert c["emails"] == []
    assert c["personal_emails_omitted"] == 1
    assert "555-555-0142, ext. 216" in c["phones"]


def test_d7_empty_view_without_marker_is_check_empty():
    pp = parse.parse_make_page(load("d7_allis_chalmers_empty.html"))
    assert pp.template == "d7"
    assert pp.rows == []
    assert pp.status == "check-empty"  # never counted as a complete "nothing listed" page


def test_truncated_capture_is_flagged():
    pp = parse.parse_make_page(load("d9_ford_truncated.html"))
    assert pp.status == "truncated"


def test_under_construction_is_unrecognized():
    pp = parse.parse_make_page(load("under_construction.html"))
    assert pp.template is None
    assert pp.status == "unrecognized"
    assert pp.rows == []


@pytest.mark.parametrize("html", ["", "<html></html>", "<html><body>Error 503</body></html>"])
def test_empty_or_error_pages_are_unrecognized(html):
    assert parse.parse_make_page(html).status == "unrecognized"


def test_rows_without_footer_marker_never_ok():
    full = load("d9_ford_rows.html")
    no_footer = full.replace("Equal Opportunity", "Equal-Opp").replace("Equal\n", "Eq\n")
    assert parse.parse_make_page(no_footer).status == "truncated"


def test_row_with_no_supplier_makes_page_partial():
    full = load("d9_ford_rows.html")
    broken = full.replace("<strong>Supplier Name</strong>: Hercules", "<strong>Vendor</strong>: Hercules", 1)
    pp = parse.parse_make_page(broken)
    assert pp.status == "partial"
    assert pp.unparsed


def test_suppliers_page():
    sp = parse.parse_suppliers_page(load("d9_suppliers.html"))
    assert sp["status"] == "ok"
    names = [s["name"] for s in sp["suppliers"]]
    assert names == ["BARE-Co", "Case IH", "Fredricks Equipment Inc.", "Hercules", "Iron Bull", "John Deere", "Kubota", "Saf-T-Cab"]
    by = {s["name"]: s for s in sp["suppliers"]}
    assert by["Iron Bull"]["channel"] == "direct sales"
    assert by["Fredricks Equipment Inc."]["channel"] == "direct or through dealers"
    assert by["Iron Bull"]["contacts"]["emails"] == []
    assert by["Iron Bull"]["contacts"]["personal_emails_omitted"] >= 2
    assert "800-529-4015" in by["Iron Bull"]["contacts"]["phones"]
    # the technical line is given with a person's webmail address: a personal line, left out
    assert by["Iron Bull"]["contacts"]["phones"] == ["800-529-4015"]
    assert by["Iron Bull"]["contacts"]["personal_phones_omitted"] == 1
    assert by["Kubota"]["contacts"]["urls"] == ["http://www.kubota.com/priorproduct/GrayMarketFindOut.aspx"]
    assert by["BARE-Co"]["standards_as_stated"] == "AS/1636, ISO5700, SAE J2194"


def test_dealers_named_from_supplier_list():
    """Gate repro: Saf-T-Cab has no published contact, but the guide named the dealers that sell it."""
    sp = parse.parse_suppliers_page(load("d9_suppliers.html"))
    by = {s["name"]: s for s in sp["suppliers"]}
    assert by["Saf-T-Cab"]["dealers_named"] == "dealers such as AGCO, Case, and New Holland"
    assert by["John Deere"]["dealers_named"] == "authorized John Deere dealers"
    assert by["Hercules"]["dealers_named"] == ""  # "authorized dealers" names no brand
    assert by["Iron Bull"]["dealers_named"] == ""


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Saf-T-Cab only sells through dealers such as AGCO, Case, and New Holland.", "dealers such as AGCO, Case, and New Holland"),
        ("Kubota only sells ROPS through authorized Kubota dealers.", "authorized Kubota dealers"),
        ("Hercules only sells through authorized dealers.", ""),
        ("Laurin only sells through equipment dealers.", ""),
        ("", ""),
    ],
)
def test_dealers_named(text, expected):
    assert parse.dealers_named(text) == expected


def test_gray_market_note_from_supplier_list():
    sp = parse.parse_suppliers_page(load("d9_suppliers.html"))
    by = {s["name"]: s for s in sp["suppliers"]}
    assert "gray-market" in by["Kubota"]["gray_market_note"]
    assert by["Hercules"]["gray_market_note"] == ""


def test_home_page_lists_30_makes():
    hp = parse.parse_home_page(load("d9_home.html"))
    assert hp["status"] == "ok"
    slugs = [s for s, _ in hp["makes"]]
    assert len(slugs) == 30
    assert "ford-new-holland" in slugs and "zetor" in slugs


@pytest.mark.parametrize(
    "model,key",
    [("8N", "8N"), ("8 N", "8N"), ("8-n", "8N"), ("TW-10", "TW10"), ("4100 LCG", "4100LCG"),
     ("Super Major", "SUPERMAJOR"), ("  ", ""), ("Ｆ２０", "F20")],
)
def test_model_key(model, key):
    assert parse.model_key(model) == key


@pytest.mark.parametrize(
    "text,channel",
    [
        ("Hercules only sells through authorized dealers.", "dealers only"),
        ("Kubota only sells ROPS through authorized Kubota dealers.", "dealers only"),
        ("Iron Bull Mfg., LLC, is located in Marshall, Indiana, and sells directly to customers.", "direct sales"),
        ("Fredricks ... sells directly to customers or through select dealers.", "direct or through dealers"),
        ("BARE-Co ... sells through numerous distributors (dealers) across the country.", "through distributors (dealers)"),
        ("Ordering Information: Contact a John Deere dealer. NOTE: (1) Always be sure", "through dealers"),
        ("Contact a Kubota dealer.", "through dealers"),
        ("Call them.", "unknown"),
        ("", "unknown"),
    ],
)
def test_channel_from_text(text, channel):
    assert parse.channel_from_text(text)[0] == channel


@pytest.mark.parametrize(
    "note,expected,changed",
    [
        ('Choice of bolted crossbar or one-piece formed (hoop-type)."hoice of bol', "Choice of bolted crossbar or one-piece formed (hoop-type).", True),
        ('Ask about the "O" (orchard) version.', 'Ask about the "O" (orchard) version.', False),
        ("", "", False),
    ],
)
def test_clean_note(note, expected, changed):
    assert parse.clean_note(note) == (expected, changed)


def test_ceased_notice_detection():
    assert parse.ceased_notice("Important Notice: Laurin has announced it will cease manufacturing ROPS in Spring 2019. Laurin Inc. is located")
    assert parse.ceased_notice("The company is no longer in business.")
    assert parse.ceased_notice("Hercules only sells through authorized dealers.") == ""


# Invented people use reserved domains only (RFC 2606), so no test names a mailbox someone could own.
def test_phone_next_to_personal_address_is_left_out():
    frag = ('<p>Supplier Mfg. sells directly. Technical information, contact Pat Doe, 765-555-0101 or pat.doe@example.net '
            '(specify Attention: Pat Doe). Sales only, contact Lee Roe, 800-529-4015 or lee@supplier-skeleton.test. '
            'Website: <a href="http://www.supplier-skeleton.test/">www.supplier-skeleton.test</a>.</p>')
    c = parse.extract_contacts(frag)
    assert c["phones"] == ["800-529-4015"]  # toll-free and company-domain line kept
    assert c["personal_phones_omitted"] == 1
    assert c["emails"] == []


def test_phone_next_to_a_webmail_address_is_left_out_even_with_no_website(monkeypatch):
    # stands in for gmail.com and the like, without naming a real mailbox
    monkeypatch.setattr(parse, "WEBMAIL_DOMAINS", parse.WEBMAIL_DOMAINS | {"webmail.example"})
    c = parse.extract_contacts("<p>Call Pat Doe, 765-555-0101 or pat.doe@webmail.example.</p>")
    assert c["phones"] == [] and c["personal_phones_omitted"] == 1 and c["emails"] == []


def test_no_test_or_fixture_names_a_real_mailbox():
    """Gate repro (2026-12-01): fixtures used invented people at real webmail and supplier domains."""
    root = Path(__file__).resolve().parents[1]
    files = list((root / "tests").rglob("*.py")) + list((root / "tests").rglob("*.js")) + list(FIX.glob("*.html")) + [root / "scripts" / "make_fixtures.py"]
    role = set(parse.ROLE_LOCAL_PARTS)
    for p in files:
        for e in parse.EMAIL_RE.findall(p.read_text(encoding="utf-8")):
            local, dom = e.split("@")[0].lower(), e.split("@")[1].lower().rstrip(".")
            if local in role:
                continue  # company role addresses the dataset republishes (sales@, parts@ ...)
            assert dom.endswith((".test", ".example", ".invalid")) or dom in ("example.com", "example.net", "example.org"), (p.name, e)


# ---- the guide's "this product is not a ROPS" warning (gate repro, 2026-12-01: Iron Bull canopy supports) ----

def test_supplier_list_keeps_the_not_a_rops_warning():
    sp = parse.parse_suppliers_page(load("d9_suppliers.html"))
    by = {s["name"]: s for s in sp["suppliers"]}
    assert "canopy frames that are not certified ROPS" in by["Iron Bull"]["supplier_caveats"]
    assert "specify the appropriate product" in by["Iron Bull"]["supplier_caveats"]
    for name in ("BARE-Co", "Case IH", "Fredricks Equipment Inc.", "Hercules", "John Deere", "Kubota", "Saf-T-Cab"):
        assert by[name]["supplier_caveats"] == "", name


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Iron Bull Mfg., LLC, is located in Marshall, Indiana, and sells directly to customers. Iron Bull states its certified ROPS "
         "comply with OSHA 1928.51(c). Iron Bull also makes canopy supports that are not certified ROPS; potential customers "
         "should be certain to specify the appropriate product. Technical information, contact the office.",
         "Iron Bull also makes canopy supports that are not certified ROPS; potential customers should be certain to specify the appropriate product."),
        ("This frame is not a ROPS.", "This frame is not a ROPS."),
        ("Sunshades sold here are not rollover protection.", "Sunshades sold here are not rollover protection."),
        ("(5) Red or white sunshades may be available in some cases.", ""),  # Case IH: not a warning
        ("Kubota only sells ROPS through authorized Kubota dealers.", ""),
        ("", ""),
    ],
)
def test_supplier_caveats(text, expected):
    assert parse.supplier_caveats(text) == expected


def test_company_line_with_company_domain_address_is_kept():
    pp = parse.parse_make_page(load("d7_allis_chalmers_rows.html"))
    assert "555-555-0142, ext. 216" in pp.rows[0]["contacts"]["phones"]
    assert pp.rows[0]["contacts"]["personal_phones_omitted"] == 0


def test_known_person_names_found_by_hash_only():
    import hashlib

    name = "Pat Example"
    parse.PERSON_NAME_SHA256.add(hashlib.sha256(name.lower().encode()).hexdigest())
    try:
        assert parse.known_person_names("Contact Pat Example, Sales Manager.") == {name}
        assert parse.known_person_names("Iron Bull Mfg. in Marshall, Indiana") == set()
    finally:
        parse.PERSON_NAME_SHA256.discard(hashlib.sha256(name.lower().encode()).hexdigest())


# ---- the fixtures are invented skeletons, not copies of the guide (gate repro, 2026-12-01) ----

def test_fixtures_are_the_generated_skeletons():
    """Every fixture is exactly what scripts/make_fixtures.py writes, so nobody re-adds a real page by hand."""
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[1]
    r = subprocess.run([sys.executable, str(root / "scripts" / "make_fixtures.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("name", sorted(p.name for p in FIX.glob("*.html")))
def test_fixtures_carry_no_copied_guide_text(name):
    text = load(name)
    for banned in ("University of Kentucky", "\u00a9", "&copy;", "(c) 20", "Martin-Gatton", "Southeast Center",
                   "Society of Automobile Engineers", "Always be sure your dealer", "uky.edu", "Ordering Information</strong>: <p>The "):
        assert banned not in text, (name, banned)
    assert len(text) < 15000, name  # skeletons, not whole pages
