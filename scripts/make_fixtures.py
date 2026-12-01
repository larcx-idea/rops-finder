#!/usr/bin/env python3
"""Write the parser test fixtures in tests/fixtures/ as invented skeleton pages.

The fixtures are NOT copies of the guide's pages. Each one keeps only the markup the
parser depends on (the tags, class names, field labels and page markers of the two
archived site templates, listed in SOURCES.json) and fills it with invented, minimal
text. Supplier names and company contacts that appear are the same facts the dataset
in data/ already republishes; every sentence around them is made up for the tests.
People are fictional (Pat Doe, Lee Roe), their numbers use the 555 range, and their e-mail addresses
are on reserved example domains (RFC 2606: example.net, .test), so no real mailbox is named.

    python scripts/make_fixtures.py          # rewrites tests/fixtures/*.html and SOURCES.json
    python scripts/make_fixtures.py --check  # exit 1 if the committed fixtures differ

It needs no cache and no network.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tests" / "fixtures"

# The archived captures whose templates these skeletons imitate (markup only).
TEMPLATE_OF = {
    "d9_ford_rows.html": "https://web.archive.org/web/20250813021021/https://rops.ca.uky.edu/rops/ford-new-holland",
    "d9_ford_truncated.html": "https://web.archive.org/web/20250813021021/https://rops.ca.uky.edu/rops/ford-new-holland",
    "d9_allis_chalmers_no_results.html": "https://web.archive.org/web/20250813020847/https://rops.ca.uky.edu/rops/allis-chalmers",
    "d7_allis_chalmers_rows.html": "https://web.archive.org/web/20191105142027/http://rops.ca.uky.edu/rops/allis-chalmers",
    "d7_allis_chalmers_empty.html": "https://web.archive.org/web/20221208235437/http://rops.ca.uky.edu/rops/allis-chalmers",
    "d9_suppliers.html": "https://web.archive.org/web/20250813020718/https://rops.ca.uky.edu/content/list-rops-suppliers",
    "d9_home.html": "https://web.archive.org/web/20250813020500/https://rops.ca.uky.edu/",
    "under_construction.html": "https://web.archive.org/web/20260313134331/http://rops.ca.uky.edu/",
}
NOTICE = "Invented skeleton for parser tests: the markup imitates an archived template; all text is made up."

# A marker the parser uses to tell a make page whose listing block is absent (see parse.DISCLAIMER_RE).
DISCLAIMER = "<p>AVAILABILITY IS SUBJECT TO CHANGE. Skeleton disclaimer.</p>"
# Footer markers the parser uses to tell a complete page from a cut-off one (see parse.FOOTER_RE).
D9_FOOTER = ('<footer class="l-footer"><ul><li><a href="#eo">An Equal Opportunity\n          University</a></li></ul>'
             "<p>Skeleton footer.</p></footer>")
D7_FOOTER = ('<footer id="page-footer"><ul><li><a href="#eo">An Equal Opportunity University</a></li></ul>'
             "<p>Skeleton footer.</p></footer>")


def d9_page(title: str, body: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
<meta charset="utf-8" />
<!-- {NOTICE} -->
<title>{title} | Skeleton Guide</title>
</head>
<body class="path-node">
<main>
<div class="l-content">
<div class="l-constrain">
{body}
</div>
</div>
</main>
{D9_FOOTER}
</body>
</html>
"""


def d7_page(title: str, body: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
<meta charset="utf-8" />
<!-- {NOTICE} -->
<title>{title} | Skeleton Guide</title>
</head>
<body class="html not-front">
<div id="page">
<h1 class="title">{title}</h1>
<div class="field field-name-field-basic-text-text"><div class="field-items"><div class="field-item even">{DISCLAIMER}</div></div></div>
{body}
</div>
{D7_FOOTER}
</body>
</html>
"""


# ---- d9 make page (2023 to 2025 site) ----

ORDER = {
    "Saf-T-Cab": "<p>Skeleton text. Saf-T-Cab only sells through dealers such as AGCO, Case, and New Holland.</p>",
    "BARE-Co": ("<p>Skeleton text. BARE-Co sells through numerous distributors (dealers). "
                "Website: https://www.bare-co.com/home.aspx.</p>"),
    "Hercules": ('<p>Skeleton text. Hercules only sells through authorized dealers. Distributor phone 760-240-3336, '
                 'e-mail <a href="mailto:sales@justtractorparts.com">sales@justtractorparts.com</a>, website '
                 '<a href="http://justtractorparts.com/" target="_blank">http://justtractorparts.com</a></p>'),
    "NIOSH Design Plans": ('<p>Skeleton text about NIOSH CROPS design plans. Website: '
                           '<a href="http://www.cdc.gov/niosh/topics/aginjury/crops/" target="_blank">'
                           "http://www.cdc.gov/niosh/topics/aginjury/crops/</a>.</p>"),
}
# (model, supplier, note); the 2000/Saf-T-Cab entry is listed twice on purpose (listed_count = 2).
FORD_ROWS = [
    ("2000", "Saf-T-Cab", ""),
    ("2000", "BARE-Co", "Invented note: bolted crossbar or hoop frame."),
    ("2000", "Hercules", ""),
    ("2000", "Saf-T-Cab", ""),
    ("2000", "NIOSH Design Plans", ""),
    ("4100", "BARE-Co", ""),
    ("4100", "Hercules", ""),
    ("4100", "Saf-T-Cab", ""),
    ("4100", "NIOSH Design Plans", ""),
    ("4100 LCG", "NIOSH Design Plans", ""),
    ("6610", "BARE-Co", "Invented note: ask about square fenders."),
    ("6610", "Hercules", ""),
    # the repeated-fragment artifact some archived notes carry (see parse.clean_note)
    ("6610", "Saf-T-Cab", 'Invented note: ask about square fenders."nvented note: ask'),
    ("8N", "BARE-Co", ""),
    ("8N", "Hercules", ""),
    ("8N", "Saf-T-Cab", ""),
    ("8N", "NIOSH Design Plans", "Invented note: follow the plans exactly."),
]


def d9_row(make: str, model: str, supplier: str, note: str) -> str:
    extra = ""
    if note:
        extra = ('<div class="views-field views-field-body"><div class="field-content"><strong>Additional Information</strong>: '
                 f"<p>{note}</p>\n</div></div>")
    return ('    <div class="rops__view-result-wrapper views-row"><div class="views-field views-field-title"><span class="field-content">'
            f"<h3>Tractor Make: {make} - Tractor Model: {model}</h3></span></div>"
            '<div class="views-field views-field-name"><span class="field-content">'
            f"<strong>Supplier Name</strong>: {supplier}</span></div>"
            '<div class="views-field views-field-description__value"><span class="field-content">'
            f"<strong>Ordering Information</strong>: {ORDER[supplier]}\n</span></div>{extra}</div>")


def d9_view(inner: str) -> str:
    return f"""<article class="node node--type-landing-page">
<div class="formatted-text-wrap">{DISCLAIMER}</div>
<div class="views-element-container block block--provider-views block--id-views-blockrops-block-rops-supplier-by-make">
<div class="block__content">
<div>
<div class="js-view-dom-id-skeleton">
    <div class="l-sidebar">
        <div class="l-sidebar__main">
        <div class="row">
            <div class="col-xs-12">
{inner}
            </div>
        </div>
        </div>
    </div>
</div>
</div>
</div>
</div>
</article>"""


def ford_rows() -> str:
    rows = "\n".join(d9_row("Ford or New Holland", m, s, n) for m, s, n in FORD_ROWS)
    return d9_page("Ford or New Holland", d9_view(rows))


def ford_truncated(full: str) -> str:
    return full[: full.find("Tractor Model: 8N<") + 40]


def allis_no_results() -> str:
    return d9_page("Allis Chalmers", d9_view("                <h3>No Results Found</h3>"))


# ---- d7 make page (2017 to 2022 site) ----

LAURIN_ORDER = ('<div class="field-content"><p><strong>Invented notice: Laurin will cease manufacturing ROPS (skeleton).</strong></p>'
                "<p>Skeleton text. Laurin only sells through equipment dealers. Company line 555-555-0142, ext. 216, or "
                '<a href="mailto:pat.doe@laurin-skeleton.test">pat.doe@laurin-skeleton.test</a>. Website: '
                '<a href="http://www.laurin-skeleton.test/">www.laurin-skeleton.test</a>.</p></div>')


def d7_field(label: str, value: str, red: bool = False) -> str:
    cls = " red-text" if red else ""
    return f"""      <div class="row">
      <div class="col-md-3{cls}">
        <label><strong>{label}:</strong></label>
      </div>
      <div class="col-md-9{cls}">
        {value}      </div>
    </div>"""


def d7_row(n: int, make: str, model: str, supplier: str, rops_type: str) -> str:
    return f"""  <div class="views-row views-row-{n} rops-row">
    <div class="rops-entry" id="{model}-{n}">
  <div class="row">
    <div class="col-md-12">
      <h4><span class="field-content">Tractor Make: {make} - Tractor Model: {model}</span></h4>
    </div>
  </div>
{d7_field("ROPS Supplier", supplier)}
{d7_field("ROPS Type", rops_type)}
{d7_field("Ordering Information", LAURIN_ORDER)}
{d7_field("Additional Comments", '<span class="field-content"></span>', red=True)}
  </div>
  </div>"""


def allis_d7_rows() -> str:
    rows = "\n".join([
        d7_row(1, "Allis-Chalmers", "185", "Laurin", "2-Post \n                  Foldable"),
        d7_row(2, "Allis-Chalmers", "185", "Laurin", "2-Post \n                  Rigid"),
    ])
    body = f"""<div class="panel-pane pane-views-panes pane-k-rops-rops-pane-list">
  <div class="pane-content">
    <div class="view view-k-rops view-id-k_rops view-display-id-rops_pane_list">
      <div class="view-content">
{rows}
      </div>
    </div>
  </div>
</div>"""
    return d7_page("Allis Chalmers", body)


def allis_d7_empty() -> str:
    # a complete page whose listing block is simply absent: no rows and no "nothing listed" marker
    return d7_page("Allis Chalmers", "<p>Skeleton page body with no listing block.</p>")


# ---- d9 list of suppliers ----

SUPPLIERS = [
    ("BARE-Co", '<p>Skeleton text. BARE-Co sells through numerous distributors (dealers). Website: '
                '<a href="https://www.bare-co.com/home.aspx">https://www.bare-co.com/home.aspx</a>.</p>'
                "<p>Skeleton note. BARE-Co states its ROPS are tested and approved to the following standards: "
                "AS/1636, ISO5700, SAE J2194.</p>"),
    ("Case IH", "<p>Skeleton text. Case IH only sells ROPS through authorized Case IH dealers.</p>"
                "<p>Skeleton note. Case IH states its ROPS comply with applicable OSHA, SAE, ASABE, and CSA standards "
                "when properly installed with seat belts.</p>"),
    ("Fredricks Equipment Inc.", "<p>Skeleton text. Fredricks sells directly to customers or through select dealers. Phone "
                                 '256-773-9951, e-mail <a href="mailto:parts@fredricksequipment.com">parts@fredricksequipment.com</a>, '
                                 'website <a href="http://www.fredricksequipment.com/">http://www.fredricksequipment.com</a>.</p>'
                                 "<p>Skeleton note. Fredricks states its ROPS comply with OSHA standard 1928.52 when properly "
                                 "installed with seat belt.</p>"),
    ("Hercules", "<p>Skeleton text. Hercules is an Australian company that only sells through authorized dealers. Distributor "
                 'phone 760-240-3336, e-mail <a href="mailto:sales@justtractorparts.com">sales@justtractorparts.com</a>, '
                 'website <a href="http://justtractorparts.com/" target="_blank">http://justtractorparts.com</a>.</p>'
                 "<p>Skeleton note. Hercules states its ROPS comply with ISO5700.</p>"),
    # The canopy sentence mirrors the guide's warning that Iron Bull also sells canopy supports that are not
    # ROPS (parse.supplier_caveats). People and their addresses are invented, on reserved domains (RFC 2606).
    ("Iron Bull", "<p>Skeleton text. Iron Bull sells directly to customers. Iron Bull states its certified ROPS comply with "
                  "OSHA 1928.51(c). Skeleton caution: Iron Bull also makes canopy frames that are not certified ROPS; buyers "
                  "should specify the appropriate product.</p>"
                  "<p>Technical questions, contact Pat Doe, 555-555-0100 or "
                  '<a href="mailto:pat.doe@example.net">pat.doe@example.net</a>. Sales, contact Lee Roe, 800-529-4015 or '
                  '<a href="mailto:lee.roe@ironbull-skeleton.test">lee.roe@ironbull-skeleton.test</a>. Website: '
                  '<a href="http://www.ironbull-skeleton.test/">www.ironbull-skeleton.test</a>.</p>'),
    ("John Deere", "<p>Skeleton text. John Deere only sells ROPS through authorized John Deere dealers.</p>"),
    ("Kubota", "<p>Skeleton text. Kubota only sells ROPS through authorized Kubota dealers.</p>"
               "<p>Skeleton note. Kubota may not supply ROPS for gray-market tractors. For more information, see"
               '<a href="http://www.kubota.com/priorproduct/GrayMarketFindOut.aspx" target="_blank">'
               "http://www.kubota.com/priorproduct/GrayMarketFindOut.aspx</a>b (2) Skeleton.</p>"),
    ("Saf-T-Cab", "<p>Skeleton text. Saf-T-Cab only sells through dealers such as AGCO, Case, and New Holland.</p>"),
]


def suppliers_page() -> str:
    entries = "\n".join(f"<h3><strong>{name}</strong></h3>\n{text}" for name, text in SUPPLIERS)
    body = f"""<nav class="menu"><a href="/content/list-rops-suppliers">List of ROPS Suppliers</a></nav>
<article class="node node--type-basic-page">
<div class="l-constrain"><h1 class="page-title"><span>List of ROPS Suppliers</span></h1></div>
<div class="field field--name-body">
<div class="field__item"><p>Skeleton intro: an alphabetical list of ROPS suppliers.</p>
{entries}
</div>
</div>
</article>
<aside class="l-sidebar__sidebar"><a href="/content/important-information-about-rops">Important ROPS Information</a></aside>"""
    return d9_page("List of ROPS Suppliers", body)


# ---- d9 home page: the 30 make pages the guide linked to ----

HOME_MAKES = [
    ("allis-chalmers", "Allis-Chalmers"), ("belarus", "Belarus"), ("bolens-iseki", "Bolens-Iseki"),
    ("case-case-ih", "Case or Case IH"), ("david-brown", "David Brown"), ("ebro", "Ebro"),
    ("fiat-fiat-hesston", "Fiat or Fiat-Hesston"), ("ford-new-holland", "Ford or New Holland"), ("hinomoto", "Hinomoto"),
    ("international-farmall", "International or Farmall"), ("iseki", "Iseki"), ("john-deere", "John Deere"),
    ("kubota", "Kubota"), ("landini", "Landini"), ("leyland", "Leyland"),
    ("massey-ferguson-ferguson", "Massey Ferguson or Ferguson"), ("mitsubishi", "Mitsubishi"), ("nuffield", "Nuffield"),
    ("oliver", "Oliver"), ("renault", "Renault"), ("same", "SAME"), ("satoh", "Satoh"), ("shibaura", "Shibaura"),
    ("suzue", "Suzue"), ("universal", "Universal"), ("valtra-valmet", "Valtra/Valmet"), ("white", "White"),
    ("yanmar", "Yanmar"), ("zen-noh", "Zen-Noh"), ("zetor", "Zetor"),
]


def home_page() -> str:
    links = "\n".join(f'<li><a href="/rops/{slug}">{label}</a></li>' for slug, label in HOME_MAKES)
    return d9_page("Home", f"<p>Skeleton home page.</p>\n<ul class=\"makes\">\n{links}\n</ul>")


def under_construction() -> str:
    return ("<html>\n<head>\n<title>Under Construction</title>\n</head>\n<body>\n"
            f"<!-- {NOTICE} -->\n<p>Under Construction</p>\n</body>\n</html>\n")


def fixtures() -> dict[str, str]:
    full = ford_rows()
    return {
        "d9_ford_rows.html": full,
        "d9_ford_truncated.html": ford_truncated(full),
        "d9_allis_chalmers_no_results.html": allis_no_results(),
        "d7_allis_chalmers_rows.html": allis_d7_rows(),
        "d7_allis_chalmers_empty.html": allis_d7_empty(),
        "d9_suppliers.html": suppliers_page(),
        "d9_home.html": home_page(),
        "under_construction.html": under_construction(),
    }


def sources() -> dict[str, str]:
    out = {name: f"invented skeleton; markup imitates the template of {url}" for name, url in TEMPLATE_OF.items()}
    out["d9_ford_truncated.html"] += " (the skeleton cut short on purpose)"
    out["parked_frameset.html"] = (
        "https://web.archive.org/web/20221208172257/http://justtractorparts.com/ (the domain-parking page the Hercules "
        "distributor's address served from Dec 2022; script and tracking tokens trimmed)")
    return out


def main(argv: list[str]) -> int:
    check = "--check" in argv
    want = fixtures()
    want_sources = json.dumps(sources(), indent=1) + "\n"
    bad = []
    for name, text in want.items():
        p = OUT / name
        if check:
            if not p.exists() or p.read_text(encoding="utf-8") != text:
                bad.append(name)
        else:
            OUT.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
            print(f"{name}: {len(text)} bytes")
    sp = OUT / "SOURCES.json"
    if check:
        if not sp.exists() or sp.read_text(encoding="utf-8") != want_sources:
            bad.append("SOURCES.json")
        if bad:
            print("fixtures differ from scripts/make_fixtures.py: " + ", ".join(bad), file=sys.stderr)
            return 1
        print("fixtures match scripts/make_fixtures.py")
        return 0
    sp.write_text(want_sources, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
