"""Parse archived pages of the Kentucky ROPS Guide.

Two page templates exist in the archive:
- "d7": the Drupal 7 site, captures from 2017 to 2022 (rows are `div.rops-entry`,
  with a "ROPS Type" field);
- "d9": the Drupal 9/10 site, captures from 2023 to 2025 (rows are
  `div.rops__view-result-wrapper`, no "ROPS Type" field).

Every capture is classified before its rows are trusted:
- ok          rows found, page complete (footer present), every row parsed
- ok-empty    page complete and the guide itself says it lists nothing
              ("No Results Found" on d9, an empty view on d7)
- partial     page complete but at least one row block could not be parsed
- truncated   the page ends early (no footer / no closing </html>)
- check-empty page complete, no rows, and no explicit "nothing listed" marker
- unrecognized not a guide page at all (e.g. "Under Construction", an error page)
"""

from __future__ import annotations

import html as htmlmod
import re
import unicodedata
import urllib.parse
from dataclasses import dataclass, field

from .linkcheck import registrable_domain

LABELS = (
    "Supplier Name",
    "ROPS Supplier",
    "ROPS Type",
    "Ordering Information",
    "Additional Information",
    "Additional Comments",
)
LABEL_RE = re.compile(
    r"<strong>\s*(" + "|".join(re.escape(lbl) for lbl in LABELS) + r")\s*:?\s*</strong>\s*(?:</label>)?\s*:?",
    re.I,
)
TITLE_RE = re.compile(r"Tractor Make:\s*(?P<make>.+?)\s+-\s+Tractor Model:\s*(?P<model>.*)\s*$", re.S)
HEADING_RE = re.compile(r"<h([1-6])[^>]*>(.*?)</h\1>", re.S | re.I)
ROW_START = {
    "d9": re.compile(r'<div[^>]*class="[^"]*\brops__view-result-wrapper\b[^"]*"', re.I),
    "d7": re.compile(r'<div[^>]*class="[^"]*\brops-entry\b[^"]*"', re.I),
}
FOOTER_RE = re.compile(r'Equal\s+Opportunity\s+University|id="page-footer"', re.I)
DISCLAIMER_RE = re.compile(r"AVAILABILITY\s+IS\s+SUBJECT\s+TO\s+CHANGE", re.I)

PHONE_RE = re.compile(
    r"(?<![\d-])(?:\+?1[-. ]?)?(?:\(\d{3}\)\s?|\d{3}[-. ])\d{3}[-. ]\d{4}(?:,?\s*ext\.?\s*\d+)?(?![\d-])"
)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\"']+", re.I)
HREF_RE = re.compile(r'href="([^"]+)"', re.I)
# Role addresses are kept. Anything else (a person's name, a personal webmail
# address) is left out of the dataset; the capture link still shows it.
ROLE_LOCAL_PARTS = {
    "sales", "info", "parts", "service", "orders", "order", "support", "contact",
    "office", "customerservice", "customer.service", "help", "rops", "admin",
}
# A phone number given in the same sentence as a personal e-mail address (for
# example "contact <name>, 765-..., or <name>@gmail.com") is treated as a
# person's own line and left out too. An address is personal when it is not a
# role address and is on a webmail or home-ISP domain, or on a domain other than
# the supplier's own website. Toll-free numbers are business lines and kept.
WEBMAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "ymail.com", "hotmail.com", "outlook.com", "live.com", "msn.com",
    "aol.com", "icloud.com", "me.com", "mac.com", "comcast.net", "att.net", "sbcglobal.net", "verizon.net",
    "bellsouth.net", "charter.net", "frontier.com", "frontiernet.net", "windstream.net", "centurylink.net",
    "embarqmail.com", "earthlink.net", "juno.com", "netzero.net", "cox.net", "protonmail.com", "proton.me",
    "cebridge.net", "suddenlink.net", "mchsi.com", "roadrunner.com", "rr.com", "q.com", "tds.net", "mediacombb.net",
}
# SHA-256 of the lower-cased full names of the individuals the guide named as
# contacts, so the tests can check that no file names them without the
# repository itself containing the names. `python -c "import hashlib;
# print(hashlib.sha256('first last'.encode()).hexdigest())"` adds one.
PERSON_NAME_SHA256 = {
    "1d156d8d6618f05b04a245655bfa093c5af12395659f37874ba2ccfb20c00d8b",
    "2e1156f4ce15998325e2daba990d0f566ffb1630cddaf381bd26b9480d12d20d",
    "ac88cf69119b98e8932ccc5fdaff17ad120c36b1fd0f2d33bf942e76b09455dd",
    "968dc1a7cb58ab139a4c3fcf6827211b72996d546bc7cebda097b7405139e142",
}
# overlapping matches, so "Contact Pat Doe" yields "Contact Pat" and "Pat Doe"
NAME_CANDIDATE_RE = re.compile(r"(?=\b([A-Z][a-z]+(?:\s[A-Z]\.)?\s[A-Z][a-z]+)\b)")


def known_person_names(text: str) -> set[str]:
    """Two-word capitalised names in `text` whose hash is in PERSON_NAME_SHA256."""
    import hashlib

    return {m.group(1) for m in NAME_CANDIDATE_RE.finditer(text or "")
            if hashlib.sha256(m.group(1).lower().encode("utf-8")).hexdigest() in PERSON_NAME_SHA256}


TOLL_FREE_RE = re.compile(r"^(?:\+?1[-. ]?)?\(?8(?:00|33|44|55|66|77|88)\b")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\[])")

CEASED_RE = re.compile(
    r"(cease[ds]?\s+manufactur\w*|ceased\s+(?:production|operations)|no\s+longer\s+(?:make|makes|manufactur\w*|sell\w*|produc\w*|in\s+business)"
    r"|out\s+of\s+business|has\s+closed|went\s+out)",
    re.I,
)


def norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def html_to_text(fragment: str) -> str:
    """Strip tags and entities; collapse whitespace. Block ends become spaces."""
    s = re.sub(r"<(script|style)\b.*?</\1>", " ", fragment or "", flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>|</p>|</div>|</li>|</h[1-6]>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    return norm_ws(htmlmod.unescape(s).replace("\xa0", " "))


def extract_element(html: str, start: int) -> str:
    """Return the <div ...> element that starts at `start`, up to its matching </div>.

    If the document ends before the element closes (a truncated capture), the
    rest of the document is returned and the caller sees no closing tag.
    """
    depth = 0
    for m in re.finditer(r"<(/?)div\b[^>]*>", html[start:], re.I):
        depth += -1 if m.group(1) else 1
        if depth == 0:
            return html[start : start + m.end()]
    return html[start:]


def model_key(model: str) -> str:
    """Search key for a model string: NFKC, upper case, letters and digits only.

    'TW-10' -> 'TW10', '8 N' -> '8N', '4100 LCG' -> '4100LCG'. The web page uses
    the same rule (js/lookup.js modelKey); tests check that the two agree.
    """
    s = unicodedata.normalize("NFKC", model or "").upper()
    return re.sub(r"[^0-9A-Z]", "", s)


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(inc|llc|ltd|corp|corporation|mfg)\b\.?", "", s)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


def detect_template(html: str) -> str | None:
    """Which site template a make page uses, or None if it is not a make page."""
    if "rops__view-result-wrapper" in html or "views-blockrops" in html or "rops-block-rops-supplier-by-make" in html:
        return "d9"
    if "view-k-rops" in html or "rops-entry" in html:
        return "d7"
    if DISCLAIMER_RE.search(html):
        # A make page whose listing block is absent (the d7 site hid empty views).
        return "d9" if "theme=gesso" in html or "l-constrain" in html else "d7"
    return None


def has_footer(html: str) -> bool:
    return bool(FOOTER_RE.search(html)) and "</html>" in html.lower()


def page_title(html: str) -> str:
    m = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
    if not m:
        return ""
    t = html_to_text(m.group(1))
    return norm_ws(t.split("|")[0])


def clean_note(note: str) -> tuple[str, bool]:
    """Remove a repeated-fragment artifact some archived notes carry.

    Several notes on the d9 site end with a quote mark followed by the same note
    again minus its first letter(s), e.g. 'Choice of ... (hoop-type)."hoice of bol'.
    When the text after the first quote mark repeats the note's own opening
    (from its 2nd to 6th character), only the part before the quote is kept.
    Returns (note, changed).
    """
    note = norm_ws(note)
    i = note.find('"')
    if i <= 0:
        return note, False
    head, tail = note[:i], note[i + 1 :]
    for skip in range(1, 6):
        probe = head[skip : skip + 12]
        if len(probe) >= 6 and tail.startswith(probe):
            return head.strip(), True
    return note, False


def channel_from_text(text: str, supplier: str = "") -> tuple[str, str]:
    """Derive the sales channel from the guide's ordering text.

    Returns (channel, basis) where basis is the short phrase that decided it.
    Unknown wording returns ('unknown', '') so the page says "check".
    """
    t = norm_ws(text).lower()
    sup = (supplier or "").lower()
    if "niosh" in sup or ("niosh" in t and ("design" in t or "crops" in t) and "plans" in (sup + t)):
        return "design plans (not a kit)", "NIOSH design plans"
    m = re.search(r"sells? directly to (?:customers|the owner|owners)\s+or\s+through[^.]*", t)
    if m:
        return "direct or through dealers", m.group(0)
    m = re.search(r"only sells?(?: rops)? through[^.]*?dealers?", t)
    if m:
        return "dealers only", m.group(0)
    m = re.search(r"sells? through (?:numerous |select |local )?distributors[^.]*", t)
    if m:
        return "through distributors (dealers)", m.group(0)
    m = re.search(r"sells? directly to (?:customers|the owner|owners)", t)
    if m:
        return "direct sales", m.group(0)
    m = re.search(r"sells? (?:rops )?through[^.]*?dealers?", t)
    if m:
        return "through dealers", m.group(0)
    m = re.search(r"\bcontact (?:an? |your |the )?(?:local )?[a-z][a-z .&-]{0,30}?\bdealer", t)
    if m:
        return "through dealers", m.group(0)
    return "unknown", ""


def gray_market_note(text: str) -> str:
    """The guide's sentence about gray-market (imported used) tractors, if the text has one."""
    t = norm_ws(text)
    m = re.search(r"gr[ae]y[- ]market", t, re.I)
    if not m:
        return ""
    start = max(t.rfind(". ", 0, m.start()), t.rfind(") ", 0, m.start()))
    start = start + 2 if start != -1 else 0
    end = t.find(". ", m.end())
    sent = t[start : (end + 1) if end != -1 else len(t)]
    sent = re.sub(r"\s*For more information, see.*$", "", sent)
    sent = re.sub(r"\s*\(\d\)\s*$", "", sent)
    return norm_ws(sent)


# A sentence warning that a supplier also sells something that is NOT a ROPS (Iron Bull: "also makes
# canopy supports that are not certified ROPS; potential customers should be certain to specify the
# appropriate product"). Ordering the wrong product means no rollover protection, so the guide's own
# words are carried onto every kit from that supplier. Matching is deliberately broad: a false match
# only adds a caution.
NOT_ROPS_RE = re.compile(
    r"\bnot\s+(?:an?\s+|the\s+)?(?:certified\s+|approved\s+|tested\s+)?(?:ROPS|roll-?over\s+protective)"
    r"|\bcanop(?:y|ies)\b|\bsunshades?\b[^.]*\bnot\b|\bspecify\s+the\s+(?:appropriate|correct|right)\s+product",
    re.I,
)


def supplier_caveats(text: str) -> str:
    """The guide's own sentences warning that a supplier also sells products that are not ROPS.

    'Iron Bull also makes canopy supports that are not certified ROPS; potential customers should be
    certain to specify the appropriate product.' -> that sentence. Text with no such warning returns ''."""
    t = norm_ws(text)
    out: list[str] = []
    for sentence in SENTENCE_SPLIT_RE.split(t):
        s = norm_ws(sentence)
        if s and NOT_ROPS_RE.search(s) and s not in out:
            out.append(s)
    return " ".join(out)


DEALERS_SUCH_AS_RE = re.compile(r"\bdealers such as ([A-Z][^.;:()]{1,80}?)\s*(?:[.;:(]|$)")
DEALERS_BRAND_RE = re.compile(r"\bthrough (authorized|local|select) ([A-Z][A-Za-z&-]*(?: [A-Z][A-Za-z&-]*){0,3}) dealers\b")


def dealers_named(text: str) -> str:
    """The guide's own words for which dealers sell a supplier's ROPS, if it named any.

    'only sells through dealers such as AGCO, Case, and New Holland.' -> 'dealers such as AGCO, Case, and New Holland'
    'only sells ROPS through authorized John Deere dealers.' -> 'authorized John Deere dealers'
    Text that names no dealer brand returns ''."""
    t = norm_ws(text)
    m = DEALERS_SUCH_AS_RE.search(t)
    if m:
        return "dealers such as " + m.group(1).strip().rstrip(",")
    m = DEALERS_BRAND_RE.search(t)
    if m:
        return f"{m.group(1)} {m.group(2)} dealers"
    return ""


def ceased_notice(text: str) -> str:
    """Return the guide's own words if it says a supplier stopped making or selling ROPS."""
    t = norm_ws(text)
    m = CEASED_RE.search(t)
    if not m:
        return ""
    # Return the sentence that contains the match.
    start = t.rfind(".", 0, m.start()) + 1
    end = t.find(".", m.end())
    return norm_ws(t[start : (end + 1) if end != -1 else len(t)])


def _clean_url(u: str) -> str:
    u = htmlmod.unescape(u).strip().rstrip(".,;)")
    if u.lower().startswith("www."):
        u = "http://" + u
    return u


def _extract_urls(fragment_html: str, text: str) -> list[str]:
    urls: list[str] = []
    hrefs = [_clean_url(h) for h in HREF_RE.findall(fragment_html) if h.lower().startswith(("http://", "https://"))]
    for u in hrefs + [_clean_url(u) for u in URL_RE.findall(text)]:
        if "@" in u or "uky.edu" in u.lower():
            continue
        bare = u.rstrip("/")
        if any(bare == x.rstrip("/") for x in urls):
            continue
        # A link's visible text sometimes runs into a stray character ("...aspx</a>b");
        # the href is the published address, so skip text URLs that extend one.
        if u not in hrefs and any(bare.startswith(h.rstrip("/")) for h in hrefs):
            continue
        urls.append(u)
    return urls


def extract_contacts(fragment_html: str) -> dict:
    """Phones, role e-mail addresses and web links exactly as published in a fragment.

    Left out: e-mail addresses that are not role addresses (sales@, info@ ...), and phone
    numbers in the same sentence as a personal e-mail address (a person's own line)."""
    text = html_to_text(fragment_html)
    urls = _extract_urls(fragment_html, text)
    company_domains = {registrable_domain(urllib.parse.urlsplit(u).hostname or "") for u in urls} - {"facebook.com", ""}

    def personal_address(e: str) -> bool:
        local, _, dom = e.partition("@")
        dom = dom.lower().rstrip(".")
        if local.lower() in ROLE_LOCAL_PARTS:
            return False
        return dom in WEBMAIL_DOMAINS or bool(company_domains and registrable_domain(dom) not in company_domains)

    phones: list[str] = []
    personal_phones: set[str] = set()
    for sentence in SENTENCE_SPLIT_RE.split(text):
        personal = any(personal_address(e) for e in EMAIL_RE.findall(sentence))
        for m in PHONE_RE.finditer(sentence):
            p = norm_ws(m.group(0))
            if personal and not TOLL_FREE_RE.match(p):
                personal_phones.add(p)
            elif p not in phones:
                phones.append(p)
    # a number that is someone's own line in one sentence is left out everywhere
    phones = [p for p in phones if p not in personal_phones]
    emails: list[str] = []
    omitted: set[str] = set()
    for e in EMAIL_RE.findall(text) + [h[7:] for h in HREF_RE.findall(fragment_html) if h.lower().startswith("mailto:")]:
        e = e.split("?")[0].strip().rstrip(".")
        local = e.split("@")[0].lower()
        if local in ROLE_LOCAL_PARTS:
            if e not in emails:
                emails.append(e)
        else:
            omitted.add(e.lower())
    return {"phones": phones, "emails": emails, "personal_emails_omitted": len(omitted),
            "personal_phones_omitted": len(personal_phones), "urls": urls,
            # in memory only (for fixture redaction); build.py never writes this key out
            "personal_phones": sorted(personal_phones)}


@dataclass
class PageParse:
    template: str | None
    status: str
    title: str = ""
    rows: list = field(default_factory=list)
    unparsed: list = field(default_factory=list)
    no_results_marker: bool = False
    note: str = ""


def parse_row(row_html: str) -> tuple[dict | None, str]:
    """Parse one row block. Returns (row, '') or (None, reason)."""
    heading = None
    for m in HEADING_RE.finditer(row_html):
        txt = html_to_text(m.group(2))
        if "Tractor Make:" in txt:
            heading = txt
            break
    if heading is None:
        return None, "no 'Tractor Make' heading"
    tm = TITLE_RE.search(heading)
    if not tm:
        return None, f"heading not understood: {heading[:80]!r}"
    make, model = norm_ws(tm.group("make")), norm_ws(tm.group("model"))
    if not make or not model:
        return None, f"empty make or model in heading {heading[:80]!r}"

    fields: dict[str, str] = {}
    field_html: dict[str, str] = {}
    labels = list(LABEL_RE.finditer(row_html))
    for i, m in enumerate(labels):
        name = m.group(1).title().replace("Rops", "ROPS")
        end = labels[i + 1].start() if i + 1 < len(labels) else len(row_html)
        frag = row_html[m.end() : end]
        field_html[name] = frag
        fields[name] = html_to_text(frag)
    supplier = fields.get("Supplier Name") or fields.get("ROPS Supplier") or ""
    if not supplier:
        return None, f"no supplier for {make} {model}"
    ordering_html = field_html.get("Ordering Information", "")
    ordering = fields.get("Ordering Information", "")
    notes, notes_cleaned = clean_note(fields.get("Additional Information", fields.get("Additional Comments", "")))
    channel, basis = channel_from_text(ordering, supplier)
    row = {
        "make": make,
        "model": model,
        "supplier": supplier,
        "rops_type": fields.get("ROPS Type", ""),
        "channel": channel,
        "channel_basis": basis,
        "variant_notes": notes,
        "notes_cleaned": notes_cleaned,
        "ceased_notice": ceased_notice(ordering),
        "gray_market_note": gray_market_note(ordering),
        "dealers_named": dealers_named(ordering),
        "supplier_caveats": supplier_caveats(ordering),
        "contacts": extract_contacts(ordering_html),
    }
    return row, ""


def parse_make_page(html: str) -> PageParse:
    tmpl = detect_template(html)
    title = page_title(html)
    if tmpl is None:
        return PageParse(None, "unrecognized", title=title, note="no ROPS listing view found on the page")
    starts = [m.start() for m in ROW_START[tmpl].finditer(html)]
    rows, unparsed = [], []
    for st in starts:
        block = extract_element(html, st)
        row, why = parse_row(block)
        if row is None:
            unparsed.append(why)
        else:
            rows.append(row)
    no_results = "No Results Found" in html
    footer = has_footer(html)
    if tmpl == "d7" and not starts and "view-k-rops" in html and "view-content" not in html:
        no_results = True  # the d7 view renders no content block when it lists nothing
    if not footer:
        status = "truncated"
    elif unparsed:
        status = "partial"
    elif rows and no_results:
        status = "partial"
    elif rows:
        status = "ok"
    elif no_results:
        status = "ok-empty"
    else:
        status = "check-empty"
    return PageParse(tmpl, status, title=title, rows=rows, unparsed=unparsed, no_results_marker=no_results)


def parse_suppliers_page(html: str) -> dict:
    """Parse 'List of ROPS Suppliers': one <h3> per supplier, text until the next <h3>."""
    title = page_title(html)
    if "List of ROPS Suppliers" not in html:
        return {"status": "unrecognized", "title": title, "suppliers": []}
    footer = has_footer(html)
    body_start = html.find("alphabetical list of ROPS suppliers", html.lower().find("<body"))
    if body_start == -1:
        return {"status": "check-empty", "title": title, "suppliers": []}
    body = html[body_start:]
    # The supplier list ends where the page's own navigation or footer starts.
    stop = len(body)
    for marker in ("<footer", 'class="l-footer', 'id="page-footer"', "Important ROPS Information</a>"):
        i = body.find(marker)
        if i != -1:
            stop = min(stop, i)
    body = body[:stop]
    heads = list(re.finditer(r"<h[23][^>]*>(.*?)</h[23]>", body, re.S | re.I))
    suppliers = []
    for i, m in enumerate(heads):
        name = html_to_text(m.group(1))
        if not name:
            continue
        end = heads[i + 1].start() if i + 1 < len(heads) else len(body)
        frag = body[m.end() : end]
        text = html_to_text(frag)
        channel, basis = channel_from_text(text, name)
        std = re.search(r"(?:comply with|approved to the following standards:?)\s*([^.]*(?:\.\d+[^.]*)?)", text)
        suppliers.append(
            {
                "name": name,
                "channel": channel,
                "channel_basis": basis,
                "standards_as_stated": norm_ws(std.group(1)) if std else "",
                "ceased_notice": ceased_notice(text),
                "gray_market_note": gray_market_note(text),
                "dealers_named": dealers_named(text),
                "supplier_caveats": supplier_caveats(text),
                "contacts": extract_contacts(frag),
            }
        )
    status = "ok" if (suppliers and footer) else ("truncated" if not footer else "check-empty")
    return {"status": status, "title": title, "suppliers": suppliers}


def parse_home_page(html: str) -> dict:
    """List the make pages the guide's home page links to: [(slug, label)]."""
    makes = []
    for m in re.finditer(r'<a[^>]+href="([^"]*/rops/([a-z0-9-]+))"[^>]*>(.*?)</a>', html, re.S | re.I):
        slug, label = m.group(2).lower(), html_to_text(m.group(3))
        if label and slug not in [s for s, _ in makes]:
            makes.append((slug, label))
    status = "ok" if makes and has_footer(html) else ("unrecognized" if not makes else "truncated")
    return {"status": status, "title": page_title(html), "makes": makes}
