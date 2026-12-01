// Tests for js/lookup.js (run: node --test tests/js/).
// Synthetic data covers every false-reassurance path; the real dataset checks aliases and consistency.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const L = require("../../js/lookup.js");

const ROOT = path.resolve(__dirname, "..", "..");
const REAL = JSON.parse(fs.readFileSync(path.join(ROOT, "data", "rops.json"), "utf8"));
const NOW = "2026-11-30T00:00:00Z";
const SHA = "a".repeat(64);

function cap(slug, date) {
  const ts = (date || "2025-08-13").replace(/-/g, "") + "021021";
  return `https://web.archive.org/web/${ts}/https://rops.ca.uky.edu/rops/${slug}`;
}
function row(over) {
  const r = Object.assign({
    row_id: Math.random().toString(16).slice(2, 14), make_slug: "ford-new-holland", make: "Ford or New Holland",
    model: "8N", supplier: "Hercules", supplier_id: "hercules", supplier_kind: "commercial", rops_type: "",
    channel: "dealers only", variant_notes: "", notes_cleaned: "", listed_count: 1, ceased_notice: "",
    capture_date: "2025-08-13", capture_timestamp: "2025-08-13T02:10:21Z", capture_url: cap("ford-new-holland"),
    original_url: "https://rops.ca.uky.edu/rops/ford-new-holland", page_sha256: SHA, retrieved_at: "2026-11-30T23:00:00Z",
    source_template: "d9",
  }, over || {});
  r.model_key = L.modelKey(r.model);
  return r;
}
function make(slug, name, over) {
  return Object.assign({ make_slug: slug, make_name: name, status: "ok", row_count: 1, model_count: 1, suppliers: "",
    capture_date: "2025-08-13", capture_url: cap(slug), original_url: "", page_sha256: SHA, retrieved_at: "2026-11-30T23:00:00Z",
    listed_on_home_page: "yes", note: "", history: [] }, over || {});
}
function sup(id, over) {
  return Object.assign({ supplier_id: id, name: id, kind: "commercial", channel: "dealers only", standards_as_stated: "",
    phones: [], emails: [], urls: [], personal_emails_omitted: 0, ceased_notice: "", website_status: "no website listed",
    website_checked_at: "", status_note: "", as_of: "2025-08-13", capture_url: cap("x"), page_sha256: SHA,
    retrieved_at: "2026-11-30T23:00:00Z", source: "", row_count: 1, makes: "" }, over || {});
}
function data(over) {
  return Object.assign({
    dataset: { capture_dates: ["2025-08-13"], counts: {} },
    makes: [make("ford-new-holland", "Ford or New Holland"), make("international-farmall", "International or Farmall"),
      make("allis-chalmers", "Allis-Chalmers", { status: "ok-empty", row_count: 0, model_count: 0 }),
      make("massey-ferguson-ferguson", "Massey Ferguson or Ferguson")],
    suppliers: [sup("hercules"), sup("niosh-design-plans", { kind: "plans", channel: "design plans (not a kit)" }), sup("laurin")],
    rows: [row()],
    removed: [],
    rebate_states: [],
    aliases: JSON.parse(fs.readFileSync(path.join(ROOT, "data", "aliases.json"), "utf8")),
  }, over || {});
}
function run(d, text, makeSlug) {
  const idx = L.buildIndex(d, NOW);
  const res = L.lookup(idx, text, makeSlug);
  return { idx, res, html: L.render(idx, res) };
}
function assertUnknown(html, reason) {
  assert.match(html, /data-state="unknown"/);
  if (reason) assert.match(html, new RegExp(`data-reason="${reason}"`));
  assert.doesNotMatch(html, /state-listed|badge-listed/);
  assert.match(html, /\(877\) 767-7748/);
  assert.match(html, /ropsr4u\.org/);
  assert.match(html, /UNKNOWN/);
  assert.doesNotMatch(html, /(?<!not mean )no kit exists/i);
}
function listedCards(html) { return (html.match(/data-state="listed"/g) || []).length; }

/* ---------- normalisation and aliases ---------- */

test("modelKey normalises spacing, case and punctuation", () => {
  assert.equal(L.modelKey("8 n"), "8N");
  assert.equal(L.modelKey("8-N"), "8N");
  assert.equal(L.modelKey("TW-10"), "TW10");
  assert.equal(L.modelKey("Ｆ２０"), "F20");
  assert.equal(L.modelKey(""), "");
  assert.equal(L.modelKey(null), "");
});

test("JS modelKey agrees with the Python model_key on every row of the real dataset", () => {
  assert.ok(REAL.rows.length > 0);
  for (const r of REAL.rows) assert.equal(L.modelKey(r.model), r.model_key, r.model);
});

for (const [typed, slug, key] of [
  ["Ford 8N", "ford-new-holland", "8N"],
  ["ford 8-n", "ford-new-holland", "8N"],
  ["FORD   8 N", "ford-new-holland", "8N"],
  ["8N Ford", "ford-new-holland", "8N"],
  ["New Holland TC30", "ford-new-holland", "TC30"],
  ["Fordson Super Major", "ford-new-holland", "SUPERMAJOR"],
  ["Farmall 140", "international-farmall", "140"],
  ["IH 1066", "international-farmall", "1066"],
  ["International Harvester 1066", "international-farmall", "1066"],
  ["Case IH 885", "case-case-ih", "885"],
  ["JD 2040", "john-deere", "2040"],
  ["John Deere 2040", "john-deere", "2040"],
  ["MF 135", "massey-ferguson-ferguson", "135"],
  ["Massey Ferguson 135", "massey-ferguson-ferguson", "135"],
  ["Massey-Ferguson 135", "massey-ferguson-ferguson", "135"],
  ["Allis Chalmers 185", "allis-chalmers", "185"],
  ["Valmet 665", "valtra-valmet", "665"],
  ["MF135", "massey-ferguson-ferguson", "135"],
  ["jd4020", "john-deere", "4020"],
  ["Ford8N", "ford-new-holland", "8N"],
]) {
  test(`alias: "${typed}" -> ${slug} / ${key}`, () => {
    const idx = L.buildIndex(REAL, NOW);
    const q = L.parseQuery(idx, typed, "");
    assert.ok(q.makes && q.makes.includes(slug), JSON.stringify(q));
    assert.equal(q.key, key);
  });
}

test("alias: Iseki searches both Iseki pages", () => {
  const idx = L.buildIndex(REAL, NOW);
  const q = L.parseQuery(idx, "Iseki TX1500", "");
  assert.deepEqual(q.makes.slice().sort(), ["bolens-iseki", "iseki"]);
});

test("a different make typed than the one picked is searched only under the picked make, with a warning", () => {
  const { html, res } = run(REAL, "Ford 8N", "kubota");
  assert.equal(res.cards.length, 1);
  assert.equal(res.cards[0].make.make_slug, "kubota");
  assert.equal(listedCards(html), 0);
  assert.match(html, /You picked Kubota in the Make box/);
});

test("related make (Case / David Brown) is offered as a button, never as a listing", () => {
  const d = data({
    makes: [make("case-case-ih", "Case or Case IH"), make("david-brown", "David Brown")],
    rows: [row({ make_slug: "david-brown", make: "David Brown", model: "1490", capture_url: cap("david-brown") })],
  });
  const { html, res } = run(d, "Case 1490");
  assert.equal(res.cards[0].state, "unknown");
  assertUnknown(html, "not-listed");
  assert.match(html, /data-make="david-brown" data-model="1490"/);
  assert.match(html, /Case bought David Brown/);
});

test("a make chosen in the dropdown strips the same make typed in the box", () => {
  const idx = L.buildIndex(REAL, NOW);
  const q = L.parseQuery(idx, "Ford 8N", "ford-new-holland");
  assert.equal(q.key, "8N");
});

/* ---------- listed ---------- */

test("exact match with a live commercial supplier is LISTED, with the caveats", () => {
  const { html, res } = run(data(), "Ford 8N");
  assert.equal(res.cards[0].state, "listed");
  assert.equal(listedCards(html), 1);
  assert.match(html, /archived 13 Aug 2025/);
  assert.match(html, /not when the guide last checked it/);
  assert.match(html, /years out of date then, so confirm before buying/);
  assert.doesNotMatch(html, /Information as of/);
  assert.match(html, /knows exactly what tractor you have/);
  assert.match(html, /not proof that a kit fits/);
  assert.match(html, /web\.archive\.org\/web\/20250813021021/);
});

test("real data: Ford 8N is listed and shows variant/fit caveats", () => {
  const { res, html } = run(REAL, "Ford 8N");
  assert.equal(res.state, "cards");
  assert.equal(res.cards[0].state, "listed");
  assert.match(html, /confirm before buying/);
});

/* ---------- every way to be UNKNOWN ---------- */

test("model not listed -> UNKNOWN, never 'no kit exists'", () => {
  const { html } = run(data(), "Ford 99999");
  assertUnknown(html, "not-listed");
  assert.match(html, /does not mean no kit exists/);
});

test("make page with no listings -> UNKNOWN make-empty", () => {
  const { html } = run(data(), "Allis-Chalmers 185");
  assertUnknown(html, "make-empty");
});

test("real data: Allis-Chalmers 185 is UNKNOWN and shows the dropped Laurin listing as history", () => {
  const { html } = run(REAL, "Allis-Chalmers 185");
  assertUnknown(html);
  assert.match(html, /Laurin/);
  assert.match(html, /history, not a current listing/);
  assert.match(html, /guide dropped them/);
});

test("real data: Farmall 140 is not in the archived guide -> UNKNOWN", () => {
  const { html, res } = run(REAL, "Farmall 140");
  assert.equal(res.cards[0].state, "unknown");
  assertUnknown(html);
});

test("make page never captured -> UNKNOWN make-no-capture", () => {
  const d = data();
  d.makes.push(make("zetor", "Zetor", { status: "no capture", row_count: 0, capture_url: "", capture_date: "", page_sha256: "" }));
  const { html } = run(d, "Zetor 5011");
  assertUnknown(html, "make-no-capture");
});

test("make page whose newest copy is empty without explanation -> UNKNOWN make-check-empty", () => {
  const d = data();
  d.makes.push(make("oliver", "Oliver", { status: "check-empty", row_count: 0, model_count: 0 }));
  const { html } = run(d, "Oliver 1550");
  assertUnknown(html, "make-check-empty");
});

test("supplier the guide says stopped -> UNKNOWN supplier-gone", () => {
  const d = data({ rows: [row({ supplier: "Laurin", supplier_id: "laurin", ceased_notice: "Laurin has announced it will cease manufacturing ROPS in Spring 2019." })] });
  const { html } = run(d, "Ford 8N");
  assertUnknown(html, "supplier-gone");
  assert.match(html, /cease manufacturing/);
});

test("supplier whose every website is dead -> UNKNOWN supplier-gone", () => {
  const d = data();
  d.suppliers[0].website_status = "dead";
  d.suppliers[0].urls = ["http://example.invalid/"];
  const { html } = run(d, "Ford 8N");
  assertUnknown(html, "supplier-gone");
  assert.match(html, /may be out of business/);
});

test("one dead supplier among live ones stays LISTED but flags the dead one", () => {
  const d = data({ rows: [row(), row({ supplier: "Laurin", supplier_id: "laurin" })] });
  d.suppliers.find((s) => s.supplier_id === "laurin").website_status = "dead";
  const { html, res } = run(d, "Ford 8N");
  assert.equal(res.cards[0].state, "listed");
  assert.match(html, /kit-gone/);
  assert.match(html, /may be out of business/);
});

test("supplier missing from the supplier table is not treated as gone, but never hides the caveats", () => {
  const d = data({ suppliers: [] });
  const { html, res } = run(d, "Ford 8N");
  assert.equal(res.cards[0].state, "listed");
  assert.match(html, /confirm before buying/);
});

test("NIOSH plans only -> UNKNOWN plans-only, a pointer with no drawings", () => {
  const d = data({ rows: [row({ supplier: "NIOSH Design Plans", supplier_id: "niosh-design-plans", supplier_kind: "plans", channel: "design plans (not a kit)" })] });
  const { html } = run(d, "Ford 8N");
  assertUnknown(html, "plans-only");
  assert.match(html, /not a commercial kit/);
  assert.match(html, /plans must be followed exactly, with no changes/);
  assert.match(html, /homemade/);
  assert.match(html, /no drawings or dimensions/);
});

test("rows without provenance are never shown as listings", () => {
  for (const bad of [{ capture_url: "" }, { capture_url: "https://example.com/x" }, { page_sha256: "" }, { capture_date: "" },
    { retrieved_at: "" }, { capture_url: undefined }]) {
    const d = data({ rows: [row(bad)] });
    const { html, idx } = run(d, "Ford 8N");
    assert.equal(idx.invalidRows, 1, JSON.stringify(bad));
    assertUnknown(html, "not-listed");
  }
});

test("missing or broken data file -> UNKNOWN no-data", () => {
  for (const d of [undefined, null, {}, { rows: [] }, { makes: [] }, "oops"]) {
    const idx = L.buildIndex(d, NOW);
    const html = L.render(idx, L.lookup(idx, "Ford 8N", ""));
    assertUnknown(html, "no-data");
  }
});

test("model typed without a make -> pick your make, never a listing", () => {
  const { html, res } = run(data(), "8N");
  assert.equal(res.state, "pick-make");
  assert.equal(listedCards(html), 0);
  assert.match(html, /Which make is your tractor/);
});

test("real data: a bare model number shared by several makes asks for the make", () => {
  const { res, html } = run(REAL, "885");
  assert.equal(res.state, "pick-make");
  assert.ok(res.candidates.length >= 2);
  assert.equal(listedCards(html), 0);
});

test("unrecognised make and model -> UNKNOWN no-make", () => {
  const { html } = run(data(), "Minneapolis Moline U");
  assertUnknown(html, "no-make");
});

test("partial or extended model numbers never match: suggestions only", () => {
  for (const q of ["Ford 8", "Ford 8NX", "Ford 8N loader", "Ford N8"]) {
    const { html } = run(data(), q);
    assertUnknown(html);
  }
  const { html } = run(data(), "Ford 8N loader");
  assert.match(html, /data-model="8N"/); // offered as a suggestion button
});

test("real data: a variant named in a note is suggested, not listed", () => {
  const { html, res } = run(REAL, "Ford 6610S");
  assert.equal(res.cards[0].state, "unknown");
  assertUnknown(html);
  assert.match(html, /data-model="6610"/);
  assert.doesNotMatch(html, /data-model="661"/); // "661" is a different tractor, not a base of 6610S
});

test("empty input shows a hint and no result card", () => {
  for (const q of ["", "   ", "---", "!!!"]) {
    const { html, res } = run(data(), q);
    assert.equal(res.state, "empty");
    assert.equal(listedCards(html), 0);
    assert.doesNotMatch(html, /data-state="listed"/);
  }
});

test("make with empty model box browses models without any verdict", () => {
  const { html, res } = run(data(), "", "ford-new-holland");
  assert.equal(res.state, "need-model");
  assert.equal(listedCards(html), 0);
  assert.match(html, /Pick your exact model/);
});

test("old capture and partial page add warnings", () => {
  const d = data();
  d.makes[0].capture_date = "2019-01-01";
  d.makes[0].status = "partial";
  const { html } = run(d, "Ford 8N");
  assert.match(html, /more than three years old/);
  assert.match(html, /could not be read/);
});

test("HTML in the data is escaped and non-http links are dropped", () => {
  const d = data({ rows: [row({ model: "8N", variant_notes: "<img src=x onerror=alert(1)>", supplier: "<b>X</b>" })] });
  d.suppliers[0].urls = ["javascript:alert(1)", "https://ok.example/"];
  const { html } = run(d, "Ford 8N");
  assert.doesNotMatch(html, /<img/);
  assert.doesNotMatch(html, /<b>X<\/b>/);
  assert.doesNotMatch(html, /href="javascript:/);
  assert.match(html, /href="https:\/\/ok\.example\/"/);
});

/* ---------- whole-dataset sweeps ---------- */

test("real data: every listed model renders a card with date, caveat and capture link", () => {
  const idx = L.buildIndex(REAL, NOW);
  assert.equal(idx.invalidRows, 0);
  let listed = 0;
  for (const slug of idx.makeOrder) {
    const models = new Set(REAL.rows.filter((r) => r.make_slug === slug).map((r) => r.model));
    for (const m of models) {
      const res = L.lookup(idx, m, slug);
      const html = L.render(idx, res);
      assert.equal(res.state, "cards", `${slug} ${m}`);
      for (const c of res.cards) {
        if (c.state === "listed") {
          listed++;
          assert.match(html, /confirm before buying/);
          assert.match(html, /knows exactly what tractor you have/);
          // Gate 3 (2026-12-01, high): enroll and get pre-approved before ordering, or the rebate can be lost.
          // It sits in "Before you buy", above every kit and every supplier contact.
          const rb = html.indexOf('data-rebate="enroll-first"'), kits = html.indexOf('class="kits"');
          assert.ok(rb !== -1 && rb < kits, `${slug} ${m}: rebate rule missing or below the kits`);
          assert.match(html, /ROPS kits purchased or installed prior to enrolling in the National ROPS Rebate Program are not eligible for a rebate\./, `${slug} ${m}`);
          assert.match(html, /without pre-approval from us, your ROPS purchase may not be eligible for a rebate\./, `${slug} ${m}`);
          assert.match(html, /href="https:\/\/www\.ropsr4u\.org\/rops-program\/"[^>]*>program page<\/a> \(read 1 Dec 2026\)/, `${slug} ${m}`);
          // Gate 2 (2026-12-01): every listed card asks for the tractor's working weight, with the guide's sentence.
          assert.match(html, /data-weight="range"/, `${slug} ${m}`);
          assert.match(html, /Each ROPS is designed for a certain tractor weight range\./, `${slug} ${m}`);
          assert.match(html, /wheel weights, loaded tires, a loader or other ballast/, `${slug} ${m}`);
        } else {
          assertUnknown(html);
        }
      }
      assert.match(html, /web\.archive\.org\/web\/\d{14}\//);
    }
  }
  assert.ok(listed > 100, `only ${listed} listed`);
});

test("real data: random junk never produces a listing", () => {
  const idx = L.buildIndex(REAL, NOW);
  const junk = ["zzzz", "Ford", "Ford ford", "tractor", "8", "0", "N", "<script>", "Ford 8N8N", "John Deere 99999", "Kubota B", "Farmall"];
  for (const q of junk) {
    const html = L.render(idx, L.lookup(idx, q, ""));
    assert.equal(listedCards(html), 0, q);
  }
});

/* ---------- parked / moved supplier sites (reviewer repro: justtractorparts.com) ---------- */

const JTP = "http://justtractorparts.com/";
function parkedHercules(over) {
  return sup("hercules", Object.assign({
    phones: ["760-240-3336"], emails: ["sales@justtractorparts.com"], urls: [JTP], website_status: "parked",
    url_checks: [{ url: JTP, result: "parked", linkcheck_result: "moved", http_status: "302", final_url: "http://surveymrs.com",
      detail: "From 8 Dec 2022 the address served a domain-parking page.",
      evidence_urls: ["https://web.archive.org/web/20221208172257/http://justtractorparts.com/"],
      archived_url: "https://web.archive.org/web/20221006045057/http://justtractorparts.com/", archived_date: "2022-10-06", checked_at: "2026-12-01T00:00:00Z" }],
  }, over || {}));
}

test("supplier whose website is now a parked domain -> UNKNOWN supplier-gone, address not linked", () => {
  const d = data({ suppliers: [parkedHercules()] });
  const { html, res } = run(d, "Ford 8N");
  assert.equal(res.cards[0].state, "unknown");
  assertUnknown(html, "supplier-gone");
  assert.doesNotMatch(html, /href="http:\/\/justtractorparts\.com/);
  assert.match(html, /now a parked domain, not linked/);
  assert.match(html, /href="https:\/\/web\.archive\.org\/web\/20221006045057\/http:\/\/justtractorparts\.com\/"/);
  assert.match(html, /archived copy of the old site, 6 Oct 2022/);
  assert.match(html, /archive capture 8 Dec 2022/);
  assert.match(html, /sales@justtractorparts\.com \(on the same domain/);
  assert.match(html, /data-supplier-state="parked"/);
});

test("supplier whose front page now goes to a different site -> UNKNOWN supplier-gone", () => {
  const d = data({ suppliers: [parkedHercules({ website_status: "moved", url_checks: [{ url: JTP, result: "moved", linkcheck_result: "moved",
    http_status: "302", final_url: "http://unrelated.example", detail: "redirects to another site", evidence_urls: [], archived_url: "", archived_date: "", checked_at: "" }] })] });
  const { html } = run(d, "Ford 8N");
  assertUnknown(html, "supplier-gone");
  assert.doesNotMatch(html, /href="http:\/\/justtractorparts\.com/);
  assert.doesNotMatch(html, /unrelated\.example/); // the site it now goes to is never named or linked
  assert.match(html, /goes to a different site/);
});

test("a parked supplier next to a live one: LISTED, with the parked one marked and counted", () => {
  const d = data({
    suppliers: [parkedHercules(), sup("bare-co", { urls: ["https://www.bare-co.com/home.aspx"], website_status: "answered" })],
    rows: [row(), row({ supplier: "BARE-Co", supplier_id: "bare-co" })],
  });
  const { html, res } = run(d, "Ford 8N");
  assert.equal(res.cards[0].state, "listed");
  assert.match(html, /from 2 commercial suppliers \(Hercules, BARE-Co\)/);
  assert.match(html, /For 1 of them the ordering route the guide gave may be gone \(Hercules; marked UNKNOWN below\)/);
  assert.match(html, /kit-gone/);
});

test("a timeout alone ('check') does not hide a listing but never says 'answered'", () => {
  const d = data({ suppliers: [sup("hercules", { urls: [JTP], website_status: "check" })] });
  const { html, res } = run(d, "Ford 8N");
  assert.equal(res.cards[0].state, "listed");
  assert.match(html, /Website not confirmed by our link check/);
  assert.doesNotMatch(html, /answered our link check/);
});

test("real data: every model whose only commercial supplier is Hercules reads UNKNOWN", () => {
  const idx = L.buildIndex(REAL, NOW);
  const bySupplier = new Map();
  for (const r of REAL.rows) {
    if (r.supplier_kind !== "commercial") continue;
    // group by search key: "YM1500/D" and "YM1500D" are one lookup
    const k = r.make_slug + "\u0000" + r.model_key;
    if (!bySupplier.has(k)) bySupplier.set(k, { sups: new Set(), model: r.model });
    bySupplier.get(k).sups.add(r.supplier_id);
  }
  const hercOnly = [...bySupplier].filter(([, v]) => v.sups.size === 1 && v.sups.has("hercules")).map(([k, v]) => [k.split("\u0000")[0], v.model]);
  assert.ok(hercOnly.length > 250, `only ${hercOnly.length}`);
  for (const [slug, model] of hercOnly) {
    const res = L.lookup(idx, model, slug);
    const html = L.render(idx, res);
    for (const c of res.cards) assert.equal(c.state, "unknown", `${slug} ${model}`);
    assert.doesNotMatch(html, /data-state="listed"/, `${slug} ${model}`);
  }
});

test("real data: no rendered card ever links the parked justtractorparts.com address", () => {
  const idx = L.buildIndex(REAL, NOW);
  const seen = new Set();
  for (const r of REAL.rows) {
    const key = r.make_slug + "|" + r.model;
    if (seen.has(key)) continue;
    seen.add(key);
    const html = L.render(idx, L.lookup(idx, r.model, r.make_slug));
    assert.doesNotMatch(html, /href="https?:\/\/(www\.)?justtractorparts\.com/, key);
    assert.doesNotMatch(html, /href="http:\/\/www\.cdc\.gov\/niosh\/topics\/aginjury\/crops/, key);
    assert.doesNotMatch(html, /href="http:\/\/www\.kubota\.com\/priorproduct\/GrayMarketFindOut/, key);
  }
});

test("real data: Satoh S650G (Hercules only) is UNKNOWN with the archive evidence", () => {
  const { html, res } = run(REAL, "Satoh S650G");
  assert.equal(res.cards[0].state, "unknown");
  assertUnknown(html, "supplier-gone");
  assert.match(html, /parked domain/);
  assert.match(html, /web\.archive\.org\/web\/20221208172257/);
});

test("real data: Ford 8N stays listed (BARE-Co) and marks Hercules as possibly gone", () => {
  const { html, res } = run(REAL, "Ford 8N");
  assert.equal(res.cards[0].state, "listed");
  assert.match(html, /may be gone \(Hercules/);
});

test("real data: NIOSH and Kubota pages that moved link archived copies instead", () => {
  const { html } = run(REAL, "Ford 8N");
  assert.match(html, /href="https:\/\/archive\.cdc\.gov\/www_cdc_gov\/niosh\/topics\/aginjury\/crops\/default\.html"/);
  assert.match(html, /CDC&#39;s archived copy/);
  const k = run(REAL, "Kubota L245").html;
  assert.match(k, /href="https:\/\/web\.archive\.org\/web\/20171004233555\//);
});

test("real data: browsing a make whose every listing is Hercules-only warns that they all read UNKNOWN", () => {
  const { html, res } = run(REAL, "", "satoh");
  assert.equal(res.state, "need-model");
  assert.match(html, /For every one of these models, no supplier the guide listed can be reached the way the guide said/);
  assert.match(html, /data-unknown-models="8"/);
  const k = run(REAL, "", "kubota").html;
  assert.match(k, /For 56 of these models/);
  assert.doesNotMatch(run(REAL, "", "david-brown").html, /data-unknown-models/);
});

/* ---------- wording and counts ---------- */

test("real data: duplicate entries from one supplier are counted as one supplier (Ford 5640)", () => {
  const { html } = run(REAL, "Ford 5640");
  assert.match(html, /from 1 commercial supplier \(Saf-T-Cab\), in 2 entries/);
  assert.doesNotMatch(html, /2 commercial retrofit ROPS entries/);
});

test("real data: when no remaining supplier has any published contact, the hotline comes first (Ford 5640, Zetor 4340)", () => {
  for (const q of ["Ford 5640", "Zetor 4340"]) {
    const { html, res } = run(REAL, q);
    assert.equal(res.cards[0].state, "listed", q);
    assert.match(html, /data-contact="none"/, q);
    assert.match(html, /published no phone, e-mail or working website/, q);
    const hot = html.indexOf("(877) 767-7748"), kits = html.indexOf('class="kits"');
    assert.ok(hot !== -1 && hot < kits, q);
  }
  assert.doesNotMatch(run(REAL, "Ford 8N").html, /data-contact="none"/);
});

test("real data: an unrecognised channel is not presented as something the guide stated (Zetor 4340)", () => {
  const { html } = run(REAL, "Zetor 4340");
  assert.match(html, /not clear from the guide \(check\)<\/strong>\./);
  assert.doesNotMatch(html, /not clear from the guide \(check\)<\/strong> \(as the guide stated\)/);
});

test("a combined make page warns that the badge matters", () => {
  const { html } = run(REAL, "Ferguson 35");
  assert.match(html, /covered more than one badge/);
});

/* ---------- prefix variants ---------- */

test("real data: Ferguson 35 offers TO-35 (listed separately), and TO-35 offers 35", () => {
  let { html, res } = run(REAL, "Ferguson 35");
  assert.equal(res.cards[0].state, "listed");
  assert.match(html, /data-model="TO-35"/);
  ({ html } = run(REAL, "MF TO-35"));
  assert.match(html, /data-model="35"/);
});

test("real data: Yanmar 2000 and 1500 suggest YM2000 and YM1500, never list them", () => {
  for (const [q, m] of [["Yanmar 2000", "YM2000"], ["Yanmar 1500", "YM1500"]]) {
    const { html, res } = run(REAL, q);
    assert.equal(res.cards[0].state, "unknown", q);
    assert.match(html, new RegExp(`data-model="${m}"`), q);
  }
});

/* ---------- hostile input to the exported API ---------- */

test("prototype names as make or text never throw and never list", () => {
  const idx = L.buildIndex(REAL, NOW);
  for (const name of ["constructor", "__proto__", "toString", "hasOwnProperty", "valueOf", "prototype"]) {
    assert.doesNotThrow(() => L.parseQuery(idx, "8N", name), name);
    for (const [text, mk] of [["Ford 8N", name], [name, ""], [name + " 8N", ""], ["8N", name]]) {
      let res;
      assert.doesNotThrow(() => { res = L.lookup(idx, text, mk); }, `${text} / ${mk}`);
      if (mk === name) assert.notEqual(res.state === "cards" && res.cards[0].make && res.cards[0].make.make_slug, name);
      assert.doesNotThrow(() => L.render(idx, res));
    }
  }
});

/* ---------- no green anywhere ---------- */

function hexToHsl(hex) {
  let h = hex.replace("#", "");
  if (h.length === 3) h = h.split("").map((c) => c + c).join("");
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
  const max = Math.max(r, g, b), min = Math.min(r, g, b);
  const l = (max + min) / 2;
  if (max === min) return [0, 0, l];
  const d = max - min;
  const s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
  let hue;
  if (max === r) hue = ((g - b) / d) % 6;
  else if (max === g) hue = (b - r) / d + 2;
  else hue = (r - g) / d + 4;
  return [(hue * 60 + 360) % 360, s, l];
}

test("the stylesheet has no green colour, so nothing can look 'OK'", () => {
  const css = fs.readFileSync(path.join(ROOT, "css", "style.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  const hexes = css.match(/#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b/g) || [];
  assert.ok(hexes.length > 10);
  for (const hx of hexes) {
    const [h, s] = hexToHsl(hx);
    assert.ok(!(h >= 75 && h <= 170 && s > 0.15), `green-ish colour ${hx} (hue ${h.toFixed(0)})`);
  }
  assert.doesNotMatch(css, /\bgreen\b|\blime\b|\bseagreen\b|\bolive\b/i);
  const html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
  assert.doesNotMatch(html, /style="[^"]*(green|lime)/i);
});

/* ---------- gate repros, 2026-12-01 ---------- */

// Blocking: "Massey 30" (a common short form for a pre-1958 Massey-Harris) gave a blue listed card for the MF "30" row.
test("gate repro: a bare 'Massey' never gives a card on its own; it asks Massey Ferguson or Massey-Harris", () => {
  for (const q of ["Massey 30", "Massey 50", "massey30", "30 Massey", "MASSEY 44"]) {
    const { res, html } = run(REAL, q);
    assert.equal(res.state, "ask-make", q);
    assert.equal(listedCards(html), 0, q);
    assert.match(html, /data-state="ask-make"/, q);
    assert.match(html, /data-make="massey-ferguson-ferguson"/, q);
    assert.match(html, /Massey-Harris<\/button> <span class="why">not covered by the guide/, q);
    assert.match(html, /built before 1958/, q);
  }
});

test("gate repro: the Massey-Harris button and every Massey-Harris spelling read UNKNOWN 'not covered'", () => {
  const ask = run(REAL, "Massey 30").html;
  const m = /data-make="" data-model="([^"]+)">Massey-Harris</.exec(ask);
  assert.ok(m, "no Massey-Harris button");
  for (const q of [m[1], "Massey-Harris 30", "Massey Harris 30", "MH 30", "mh30", "M.H. 30", "30 Massey Harris", "Massey-Harris-Ferguson 50"]) {
    const { res, html } = run(REAL, q);
    assert.equal(res.state, "unknown", q);
    assertUnknown(html, "make-not-covered");
    assert.match(html, /did not cover this make/, q);
  }
  // even with Massey Ferguson picked in the Make box
  const { res, html } = run(REAL, "Massey-Harris 30", "massey-ferguson-ferguson");
  assert.equal(res.reason, "make-not-covered");
  assertUnknown(html, "make-not-covered");
  assert.match(html, /You picked Massey Ferguson or Ferguson in the Make box/);
});

test("gate repro: Massey Ferguson typed in full, or picked in the Make box, still lists, and says Massey-Harris is not covered", () => {
  for (const [q, mk] of [["Massey Ferguson 30", ""], ["MF 30", ""], ["Massey 30", "massey-ferguson-ferguson"], ["30", "massey-ferguson-ferguson"]]) {
    const { res, html } = run(REAL, q, mk);
    assert.equal(res.state, "cards", q);
    assert.equal(res.cards[0].state, "listed", q);
    assert.match(html, /data-make-note="1">The guide did not cover Massey-Harris tractors/, q);
  }
  // every Massey Ferguson card, listed or not, carries the note
  assert.match(run(REAL, "MF 99999").html, /did not cover Massey-Harris/);
});

// Gate 3 (2026-12-01, nonblocking): the README said bare "McCormick" asks, but it showed the IH model list, and a
// click there listed the IH card without asking about post-2000 McCormick. A bare ambiguous make now asks first.
test("gate 3 repro: 'Massey' or 'McCormick' with no model asks which make before showing any model list", () => {
  for (const [q, uncovered] of [["Massey", /Massey-Harris<\/button>/], ["McCormick", /McCormick tractors built from about 2000<\/button>/], ["mccormick", /built from about 2000/]]) {
    const { res, html } = run(REAL, q);
    assert.equal(res.state, "ask-make", q);
    assert.equal(listedCards(html), 0, q);
    assert.doesNotMatch(html, /data-state="browse"/, q);
    assert.match(html, uncovered, q);
    assert.match(html, /data-alias-note="1">/, q);
  }
  // picking the covered make from the question browses it; picking the uncovered one reads UNKNOWN
  const ask = run(REAL, "McCormick").html;
  const ih = /data-make="international-farmall" data-model="([^"]*)">/.exec(ask);
  assert.ok(ih, "no International button");
  assert.equal(run(REAL, ih[1], "international-farmall").res.state, "need-model");
  const unc = /data-make="" data-model="([^"]+)">McCormick tractors/.exec(ask);
  assert.ok(unc, "no post-2000 McCormick button");
  assertUnknown(run(REAL, unc[1]).html, "make-not-covered");
  // a Make box pick is the user's answer: no question then
  assert.equal(run(REAL, "", "international-farmall").res.state, "need-model");
});

test("structural: no alias that can also mean an uncovered make ever lists a model when typed alone", () => {
  const idx = L.buildIndex(REAL, NOW);
  const askers = REAL.aliases.make_aliases.filter((a) => (a.ask_uncovered || []).length);
  assert.ok(askers.length >= 2);
  for (const a of askers) {
    for (const slug of a.makes) {
      const models = new Set(REAL.rows.filter((r) => r.make_slug === slug).map((r) => r.model));
      for (const m of models) {
        for (const q of [`${a.alias} ${m}`, `${m} ${a.alias}`]) {
          const res = L.lookup(idx, q, "");
          assert.notEqual(res.state, "cards", q);
          assert.equal(listedCards(L.render(idx, res)), 0, q);
        }
      }
    }
  }
  const mc = run(REAL, "McCormick W6");
  assert.equal(mc.res.state, "ask-make");
  assert.match(mc.html, /McCormick tractors built from about 2000/);
});

// High: the NIOSH CROPS pointer left out NIOSH's own conditions and called the plans "a federally tested design".
test("gate repro: the NIOSH CROPS pointer states NIOSH's conditions and never says 'federally tested'", () => {
  for (const html of [run(REAL, "Ford 8N").html, run(REAL, "Ford 4100 LCG").html]) {
    assert.match(html, /data-niosh="conditions"/);
    assert.match(html, /all welded parts must be welded by a professional welder/);
    assert.match(html, /bend 0\.5-inch-thick A572 Grade 50 steel plate/);
    assert.match(html, /have not been tested to ISO 5700, which replaced SAE J2194 in 2016/);
    assert.match(html, /NIOSH offers no guarantee of any kind/);
    assert.match(html, /work for a professional welder and fabricator, not a home project/);
    assert.match(html, /Not engineering advice/);
    assert.match(html, /href="https:\/\/archive\.cdc\.gov\/www_cdc_gov\/niosh\/topics\/aginjury\/crops\/default\.html"[^>]*>CDC&#39;s archived NIOSH CROPS page \(last reviewed 12 May 2022\)/);
    assert.doesNotMatch(html, /federally tested/i);
  }
  assert.doesNotMatch(fs.readFileSync(path.join(ROOT, "js", "lookup.js"), "utf8"), /federally tested/i);
});

// High: John Deere 820/830 and Case 885 showed a calm summary while the version note sat under one kit.
test("gate repro: a note on any entry is raised above every kit (John Deere 820, 830; Case 885)", () => {
  for (const [q, note] of [["John Deere 830", /not the large two-cyl\w* 830/], ["John Deere 820", /not the/], ["Case 885", /Specify whether Case International 885/]]) {
    const { res, html } = run(REAL, q);
    assert.equal(res.cards[0].state, "listed", q);
    const box = html.indexOf('class="notes-first"'), kits = html.indexOf('class="kits"');
    assert.ok(box !== -1 && box < kits, q);
    assert.match(html.slice(box, kits), note, q);
  }
  const jd = run(REAL, "John Deere 830").html;
  assert.match(jd, /\(on the John Deere entry\)/);
  assert.match(jd, /did not say which version the other entries fit/);
});

test("structural: every note on every entry of every model shows in the top box, before the kits", () => {
  const idx = L.buildIndex(REAL, NOW);
  const byKey = new Map();
  for (const r of REAL.rows) {
    const k = r.make_slug + "|" + r.model_key;
    if (!byKey.has(k)) byKey.set(k, { slug: r.make_slug, model: r.model, notes: new Set() });
    if (r.variant_notes) byKey.get(k).notes.add(r.variant_notes);
  }
  let checked = 0;
  for (const { slug, model, notes } of byKey.values()) {
    if (!notes.size) continue;
    const html = L.render(idx, L.lookup(idx, model, slug));
    const box = html.indexOf('class="notes-first"'), kits = html.indexOf('class="kits"');
    assert.ok(box !== -1 && box < kits, `${slug} ${model}`);
    for (const n of notes) assert.ok(html.slice(box, kits).includes(L.esc(n)), `${slug} ${model}: ${n}`);
    checked++;
  }
  assert.ok(checked > 80, String(checked));
});

test("a note on one of two entries: the box says the other entry's version is not stated (synthetic)", () => {
  const d = data({
    suppliers: [sup("hercules", { phones: ["555-555-0101"], website_status: "answered", urls: ["https://h.example/"] }), sup("bare-co", { urls: ["https://b.example/"], website_status: "answered" })],
    rows: [row({ supplier: "BARE-Co", supplier_id: "bare-co", variant_notes: "This is the utility tractor, not the large one." }), row()],
  });
  const { html } = run(d, "Ford 8N");
  assert.match(html, /Read this first/);
  assert.match(html, /\(on the BARE-Co entry\)/);
  assert.match(html, /did not say which version the other entries fit/);
});

// Nonblocking: prefix suggestions offered different tractors as "starts with what you typed".
test("gate repro: suggestions never append digits to a number or letters to a word (Ford 960, JD 40, Ford 200, Farmall H)", () => {
  for (const [q, bad] of [["Ford 960", ["9600"]], ["JD 40", ["4000", "4010", "4020"]], ["Ford 200", ["2000"]], ["Farmall H", ["Hydro 70", "Hydro 84", "Hydro 86", "Hydro 100"]]]) {
    const { html } = run(REAL, q);
    assert.equal(listedCards(html), 0, q);
    for (const m of bad) assert.doesNotMatch(html, new RegExp(`data-model="${m}"`), `${q} offered ${m}`);
  }
  // still offered: lettered versions, base models, whole-word matches
  assert.match(run(REAL, "Ford 6610S").html, /data-model="6610"/);
  assert.match(run(data(), "Ford 8N loader").html, /data-model="8N"/);
  assert.match(run(REAL, "Ford Jubilee").html, /data-model="Golden Jubilee"/);
  assert.match(run(REAL, "Ford 4100").html, /data-model="4100 LCG"/);
});

// Nonblocking: "IH 585" read UNKNOWN without saying the Case/Case IH page lists a 585.
test("gate repro: a related make page is offered on every card, including supplier-gone ones (IH 585)", () => {
  const { res, html } = run(REAL, "IH 585");
  assert.equal(res.cards[0].state, "unknown");
  assertUnknown(html, "supplier-gone");
  assert.match(html, /data-other-make="case-case-ih"/);
  assert.match(html, /data-make="case-case-ih" data-model="585"/);
  // and on listed cards: Case 885 points to the David Brown 885
  assert.match(run(REAL, "Case 885").html, /data-other-make="david-brown"/);
});

// Nonblocking: Hercules wording, distributor vs maker, phone caveat, context.
test("gate repro: Hercules cards separate the gone distributor from the maker and caveat every contact", () => {
  const { html } = run(REAL, "Satoh S650G");
  assert.match(html, /760-240-3336 \(may no longer work\)/);
  assert.match(html, /published with an ordering route that is now gone/);
  assert.match(html, /That alone does not show whether the maker still sells ROPS/);
  assert.doesNotMatch(html, /supplier may be out of business/);
  assert.match(html, /data-context-note="1"/);
  assert.match(html, /Australasian distributor for Hercules ROPS/);
  assert.match(html, /href="https:\/\/web\.archive\.org\/web\/20211206073921\/http:\/\/herculesrops\.com\/"/);
  assert.doesNotMatch(html, /href="https?:\/\/(www\.)?(sotatractors|herculesrops)\.com/);
});

// Nonblocking: history rows said the dropped supplier "may have stopped"; point to current sources instead.
test("gate repro: history rows do not guess that a dropped supplier stopped, and point to Find My Tractor", () => {
  const { html } = run(REAL, "Allis-Chalmers 185");
  assert.doesNotMatch(html, /the supplier may have stopped/);
  assert.match(html, /does not say whether the supplier still sells a kit for this model/);
  assert.match(html, /href="https:\/\/www\.ropsr4u\.org\/rops-program\/find-my-tractor\/"/);
});

test("Find My Tractor suppliers show on UNKNOWN cards for that brand, as a pointer, never a listing", () => {
  const { res, html } = run(REAL, "IH 585");
  assert.equal(res.cards[0].state, "unknown");
  assert.match(html, /data-find-my-tractor="international-farmall"/);
  assert.match(html, /Sierra Tractor \(\(530\) 676-9920\)/);
  assert.match(html, /not every supplier it names makes a ROPS for every model/);
  assert.match(html, /This is not a listing for your model/);
  assert.doesNotMatch(run(REAL, "Satoh S650G").html, /data-find-my-tractor=/); // the program names no Satoh supplier
  // a calm listed card with live, reachable suppliers does not need it
  const d = data({ suppliers: [sup("hercules", { phones: ["555-555-0101"], website_status: "answered", urls: ["https://h.example/"] })] });
  assert.doesNotMatch(run(d, "Ford 8N").html, /data-find-my-tractor=/);
});

// Nonblocking: Saf-T-Cab "none published; ask an equipment dealer" dropped what the guide said.
test("gate repro: a supplier with no contacts says which dealers the guide named (Saf-T-Cab, John Deere)", () => {
  const f = run(REAL, "Ford 5640").html;
  assert.match(f, /The guide said to order through dealers such as AGCO, Case, and New Holland/);
  assert.match(f, /It said to order Saf-T-Cab ROPS through dealers such as AGCO, Case, and New Holland/);
  assert.match(run(REAL, "John Deere 830").html, /order through authorized John Deere dealers/);
});

// Nonblocking: "OSHA 1928.51(c)" read like a test standard.
test("gate repro: OSHA 1928.51(c) is glossed as the labeling paragraph, not a test", () => {
  const html = run(REAL, "John Deere 830").html;
  assert.match(html, /OSHA 1928\.51\(c\)\. \(29 CFR 1928\.51\(c\) is OSHA&#39;s labeling paragraph for ROPS/);
  assert.match(html, /not a test procedure/);
});

// Nonblocking: inputs that missed (they read UNKNOWN, the safe way) now match.
test("gate repro: J.D., M-F and Case International spellings find their make", () => {
  for (const [q, slug, key] of [["J.D. 4020", "john-deere", "4020"], ["M-F 135", "massey-ferguson-ferguson", "135"], ["Case International 885", "case-case-ih", "885"]]) {
    const q2 = L.parseQuery(L.buildIndex(REAL, NOW), q, "");
    assert.deepEqual(q2.makes, [slug], q);
    assert.equal(q2.key, key, q);
  }
});


/* ---------- gate repros, 2026-12-01 (round 2) ---------- */

// High: the guide's Iron Bull warning ("also makes canopy supports that are not certified ROPS") was dropped.
test("gate repro: every card with an Iron Bull kit carries the guide's canopy warning, above the kits and on the kit", () => {
  const idx = L.buildIndex(REAL, NOW);
  const keys = new Map();
  for (const r of REAL.rows) if (r.supplier_id === "iron-bull") keys.set(r.make_slug + "|" + r.model_key, r);
  assert.ok(keys.size >= 79, String(keys.size));
  for (const r of keys.values()) {
    const html = L.render(idx, L.lookup(idx, r.model, r.make_slug));
    const box = html.indexOf('data-supplier-caveats="iron-bull"'), kits = html.indexOf('class="kits"');
    assert.ok(box !== -1 && box < kits, `${r.make_slug} ${r.model}`);
    assert.match(html, /data-supplier-caveat="kit"/, `${r.make_slug} ${r.model}`);
    assert.match(html, /Iron Bull also makes canopy supports that are not certified ROPS; potential customers should be certain to specify the appropriate product\./);
    assert.match(html, /confirm that what they send is a certified ROPS, not a canopy support/);
  }
  // Oliver: Iron Bull is the only supplier left, and the Find My Tractor block names it too
  const ol = run(REAL, "Oliver 1550");
  assert.equal(ol.res.cards[0].state, "listed");
  assert.match(ol.html, /Make sure you order a ROPS/);
  const fmt = run(REAL, "IH 585").html;
  assert.match(fmt, /data-find-my-tractor="international-farmall"[\s\S]*data-supplier-caveat="fmt"[\s\S]*canopy supports that are not certified ROPS/);
});

test("a supplier with no caveat shows none (synthetic and real)", () => {
  assert.doesNotMatch(run(REAL, "Ford 8N").html, /data-supplier-caveat/);
  const d = data({ suppliers: [sup("hercules", { phones: ["555-555-0101"], website_status: "answered", urls: ["https://h.example/"],
    supplier_caveats: "Hercules also sells sunshade frames that are not ROPS." })] });
  const html = run(d, "Ford 8N").html;
  assert.match(html, /data-supplier-caveats="hercules"/);
  assert.match(html, /sunshade frames that are not ROPS/);
  assert.doesNotMatch(html, /not a canopy support/); // the canopy wording only when the guide said canopy
});

// High (cycle 1): the NIOSH note left out each design's model, year and weight figures.
// Gate 3 (2026-12-01, high): the card then called MAX GVW "NIOSH's own fit limit" ("fits only up to", "treat a heavier
// tractor as outside this design", "above that maximum"), but NIOSH only says the table "shows the crossover tractor
// models that the ... CROPS will fit. The maximum gross vehicle weight (GVW) of the tractor is also shown." Each table
// also prints a Test Weight above MAX GVW, which NIOSH's 2021 testing reports give as the reference mass the design was
// tested at (8N 4,718 lb, 3000 7,000 lb, 4000 8,400 lb, MF 135 6,000 lb): a ballasted 8N at 4,718 lb is the tested case.
const NIOSH_LIMIT_CLAIMS = /fit limit|Fit and weight limit|fits only|only up to|at most \d|treat a heavier tractor as outside|above that maximum|outside this design|over that limit/i;
test("gate 3 repro: NIOSH entries quote the table, give MAX GVW and the Test Weight with the testing report, and claim no limit", () => {
  const f2000 = run(REAL, "Ford 2000").html;
  assert.match(f2000, /data-niosh="crossover"/);
  assert.match(f2000, /href="https:\/\/archive\.cdc\.gov\/www_cdc_gov\/niosh\/topics\/aginjury\/crops\/pdfs\/ford-3000\/Ford-3000-Crossover-models-508\.pdf"/);
  assert.match(f2000, /lists the Ford 2000 built 1965-1975; a tractor with this model number from other years is not in the table/);
  assert.match(f2000, /In NIOSH's words, &ldquo;The table below shows the crossover tractor models that the Ford 3000 series CROPS will fit\. The maximum gross vehicle weight \(GVW\) of the tractor is also shown\.&rdquo;/);
  assert.match(f2000, /an operating weight of 3,770 lb and a ballasted weight of 6,015 lb/);
  assert.match(f2000, /MAX GVW 5,077 lb and a Test Weight of 7,000 lb/);
  assert.match(f2000, /href="https:\/\/archive\.cdc\.gov\/www_cdc_gov\/niosh\/topics\/aginjury\/crops\/pdfs\/ford-3000\/Ford_3000_Testing_Report_March-11-2021-508\.pdf"/);
  assert.match(f2000, /gives 7,000 lb as the reference mass of the Ford 3000 it tested the design on/);
  assert.match(f2000, /NIOSH does not state whether a tractor heavier than the MAX GVW figure is covered by this design/);
  assert.match(f2000, /ask NIOSH|or the National ROPS Rebate Program \(\(877\) 767-7748\)/);
  // the gate's concrete cases: the tested 8N at 4,718 lb and the tested Ford 3000 at 7,000 lb
  const f8n = run(REAL, "Ford 8N").html;
  assert.match(f8n, /MAX GVW 4,649 lb and a Test Weight of 4,718 lb/);
  assert.match(f8n, /a ballasted weight of 4,718 lb\. It marks this model as the tractor tested\./);
  assert.match(f8n, /4,718 lb as the reference mass of the Ford 8N it tested the design on/);
  assert.match(run(REAL, "MF 150").html, /MAX GVW 5,526 lb and a Test Weight of 6,000 lb[\s\S]*Massey Ferguson 135 it tested the design on/);
  for (const q of ["Ford 2000", "Ford 8N", "Ford 3000", "MF 150", "MF 135", "Ford 4100 LCG", "Ford NAA"]) {
    assert.doesNotMatch(run(REAL, q).html, NIOSH_LIMIT_CLAIMS, q);
  }
  // the guide's "4100 LCG" is not in NIOSH's 4000 table ("4110 LCG" is): said plainly, never matched
  const lcg = run(REAL, "Ford 4100 LCG").html;
  assert.match(lcg, /does not list &ldquo;4100 LCG&rdquo; as the guide wrote it/);
  assert.match(lcg, /do not treat this design as one for your tractor unless your exact model is in the table/);
  assert.match(lcg, /MAX GVW 5,750 lb and a Test Weight of 8,400 lb/);
  assert.match(run(REAL, "Ford 420").html, /does not list &ldquo;420&rdquo; as the guide wrote it \(it lists 420 T\)/);
});

// Gate 3 (nonblocking): NIOSH's 8N testing report extends the design to the Ford 2N and 9N only; the table also lists the NAA.
test("gate 3 repro: the NAA card says the 8N testing report does not name the NAA", () => {
  const naa = run(REAL, "Ford NAA").html;
  assert.match(naa, /data-niosh="not-in-report"/);
  assert.match(naa, /names the Ford 8N as the tractor tested and, under &ldquo;Extension to Other Machines&rdquo;, the Ford 2N and Ford 9N\. It does not name the Ford NAA/);
  assert.match(naa, /href="https:\/\/archive\.cdc\.gov\/www_cdc_gov\/niosh\/topics\/aginjury\/crops\/pdfs\/ford-8n\/Ford_8N_Testing_Report_March-11-2021-508\.pdf"/);
  assert.match(naa, /ask NIOSH or the rebate program before treating this design as one for your NAA/);
  for (const q of ["Ford 8N", "Ford 2000", "MF 150", "Ford 4610"]) assert.doesNotMatch(run(REAL, q).html, /data-niosh="not-in-report"/, q);
});

test("structural: every NIOSH entry in the data renders the crossover table, the test weight and the seat-belt warning, and no limit claim", () => {
  const idx = L.buildIndex(REAL, NOW);
  const plans = REAL.rows.filter((r) => r.supplier_kind === "plans");
  assert.ok(plans.length >= 26);
  for (const r of plans) {
    const html = L.render(idx, L.lookup(idx, r.model, r.make_slug));
    assert.match(html, /data-niosh="crossover"/, r.model);
    assert.match(html, /href="https:\/\/archive\.cdc\.gov\/www_cdc_gov\/niosh\/topics\/aginjury\/crops\/pdfs\/[^"]+-Crossover-models-508\.pdf"/, r.model);
    assert.match(html, /href="https:\/\/archive\.cdc\.gov\/www_cdc_gov\/niosh\/topics\/aginjury\/crops\/pdfs\/[^"]+_Testing_Report_March-11-2021-508\.pdf"/, r.model);
    assert.match(html, /MAX GVW \d,\d{3} lb and a Test Weight of \d,\d{3} lb/, r.model);
    assert.match(html, /NIOSH does not state whether a tractor heavier than the MAX GVW figure is covered/, r.model);
    assert.doesNotMatch(html, NIOSH_LIMIT_CLAIMS, r.model);
    // Gate 3 (nonblocking): plans-only cards show no supplier kit, so the ISO 5700 seat-belt warning rides on the NIOSH note
    assert.match(html, /data-iso5700="seatbelt"/, r.model);
  }
  // with no crossover data loaded, the NIOSH entry still says to find the table, never that it fits
  const d = data({ rows: [row({ supplier: "NIOSH Design Plans", supplier_id: "niosh-design-plans", supplier_kind: "plans", channel: "design plans (not a kit)" })] });
  const html = run(d, "Ford 8N").html;
  assert.match(html, /crossover tables did not load here/);
  assertUnknown(html, "plans-only");
});

// Nonblocking: model numbers that named two tractors (Ford 2000 and 4000, four- and three-cylinder).
test("gate repro: Ford 2000 and 4000 cards say the number named two different tractors, with sources", () => {
  for (const q of ["Ford 2000", "Ford 4000"]) {
    const html = run(REAL, q).html;
    const note = html.indexOf('data-model-note="1"'), kits = html.indexOf('class="kits"');
    assert.ok(note !== -1 && note < kits, q);
    assert.match(html, /four-cylinder/, q);
    assert.match(html, /covers only the Ford \d000 built 1965-1975/, q);
    assert.match(html, /href="https:\/\/www\.tractordata\.com\//, q);
  }
  assert.doesNotMatch(run(REAL, "Ford 8N").html, /data-model-note/);
  // Gate 3 (nonblocking): the 4000 note cited only the 1962-65 page, which does not itself say the 1965 4000 differed.
  // TractorData's 1965-75 page does ("entirely different from the old 801-based 4000 tractor").
  const f4000 = run(REAL, "Ford 4000").html;
  assert.match(f4000, /href="https:\/\/www\.tractordata\.com\/farm-tractors\/003\/7\/7\/3771-ford-4000\.html"/);
  assert.match(f4000, /three-cylinder 4000 from 1965, which TractorData calls entirely different/);
});

// Nonblocking: "Ferguson 30" listed the bare "30" row although the guide lists TO-30 separately.
test("gate repro: a listed number with a lettered sibling on the same page warns before the kits (Ferguson 30, 35)", () => {
  for (const [q, sib] of [["Ferguson 30", "TO-30"], ["Ferguson 35", "TO-35"]]) {
    const { html } = run(REAL, q);
    const w = html.indexOf("data-same-number="), kits = html.indexOf('class="kits"');
    assert.ok(w !== -1 && w < kits, q);
    assert.match(html, new RegExp(`The guide also lists [^<]*${sib}[^<]* separately on this page`), q);
    assert.match(html, /data-alias-note="1"[^>]*>The guide&#39;s instructions page warns/, q);
  }
  assert.doesNotMatch(run(REAL, "Ford 8N").html, /data-same-number=/);
});

// Nonblocking: dated copy said "today"; "Ask such a dealer" with no dealer named; Kubota's only "contact" was a 404 page.
test("gate repro: Find My Tractor copy is dated, not 'today'", () => {
  const html = run(REAL, "IH 585").html;
  assert.match(html, /Suppliers the rebate program named on 1 Dec 2026/);
  assert.doesNotMatch(html, /Suppliers the rebate program names today/);
});

test("gate repro: no dangling 'Ask such a dealer' when the guide named no dealer (Zetor 4340)", () => {
  const html = run(REAL, "Zetor 4340").html;
  assert.doesNotMatch(html, /Ask such a dealer/);
  assert.match(html, /Ask an equipment dealer, or call the National ROPS Rebate Program first/);
  assert.match(run(REAL, "Ford 5640").html, /Ask such a dealer/); // Saf-T-Cab: the guide named dealers
});

test("gate repro: a removed web page is not a contact, and the guide's dealers always show (Kubota)", () => {
  const { res, html } = run(REAL, "Kubota B5200");
  assert.equal(res.cards[0].state, "listed");
  assert.match(html, /data-contact="none"/);
  assert.match(html, /It said to order Kubota ROPS through authorized Kubota dealers/);
  assert.match(html, /The guide said to order through authorized Kubota dealers\./);
  const hot = html.indexOf("(877) 767-7748"), kits = html.indexOf('class="kits"');
  assert.ok(hot !== -1 && hot < kits);
});

// Nonblocking: the notes box said every note meant more than one tractor.
test("gate repro: the notes box does not say every note means a different version", () => {
  const html = run(REAL, "Ford 2000").html;
  assert.match(html, /Some notes are choices or instructions/);
  assert.match(html, /Where a note names a version, the guide did not say which version the other entries fit/);
  assert.doesNotMatch(html, /A note can mean this model number covers more than one tractor/);
});


/* ---------- ship gate 2 (2026-12-01) ---------- */

test("gate 2: a listed commercial kit carries the weight-range caution and the guide's capture link", () => {
  const { html, res } = run(data(), "Ford 8N");
  assert.equal(res.cards[0].state, "listed");
  assert.match(html, /data-weight="range"/);
  assert.match(html, /Each ROPS is designed for a certain tractor weight range\./);
  assert.match(html, /web\.archive\.org\/web\/20250813020649\/https:\/\/rops\.ca\.uky\.edu\/content\/important-information-about-rops/);
  assert.match(html, /cannot tell whether your tractor is inside it/);
});

test("gate 2: a supplier citing ISO 5700 gets the guide's seat-belt warning; others do not", () => {
  const iso = data({ suppliers: [sup("hercules", { standards_as_stated: "ISO5700" }), sup("niosh-design-plans", { kind: "plans", channel: "design plans (not a kit)" })] });
  const a = run(iso, "Ford 8N").html;
  assert.match(a, /data-iso5700="seatbelt"/);
  assert.match(a, /ISO 5700, does not require seat belts/);
  assert.match(a, /would not meet OSHA requirements/);
  const osha = data({ suppliers: [sup("hercules", { standards_as_stated: "OSHA 1928.52" }), sup("niosh-design-plans", { kind: "plans", channel: "design plans (not a kit)" })] });
  assert.doesNotMatch(run(osha, "Ford 8N").html, /data-iso5700/);
});

test("gate 2: OSHA 1928.51(c) gloss names all three test sections", () => {
  const d = data({ suppliers: [sup("hercules", { standards_as_stated: "OSHA 1928.51(c)" }), sup("niosh-design-plans", { kind: "plans", channel: "design plans (not a kit)" })] });
  assert.match(run(d, "Ford 8N").html, /1928\.52, 1928\.53 or 1926\.1002/);
});

test("gate 2: real data: NIOSH entries quote the GVW wording and carry the indemnity term", () => {
  const html = run(REAL, "Ford 8N", "ford-new-holland").html;
  assert.match(html, /The maximum gross vehicle weight \(GVW\) of the tractor is also shown\./);
  assert.doesNotMatch(html, /limits the design to a tractor weighing at most/);
  assert.match(html, /indemnify and hold harmless the United States government/);
});


/* ---------- ship gate 3 (2026-12-01) ---------- */

// High: a farmer in a rebate state who followed "Before you buy" and phoned BARE-Co or Iron Bull could lose a rebate
// worth hundreds of dollars: the program says kits bought before enrolling are not eligible, and to wait for pre-approval.
test("gate 3 repro: Before you buy says to enroll and wait for pre-approval first (Ford 8N, Oliver 1550)", () => {
  for (const q of ["Ford 8N", "Oliver 1550", "John Deere 830", "Ford 5640"]) {
    const { res, html } = run(REAL, q);
    assert.equal(res.cards[0].state, "listed", q);
    const box = html.indexOf('data-before-you-buy="listed"'), rb = html.indexOf('data-rebate="enroll-first"'), kits = html.indexOf('class="kits"');
    assert.ok(box !== -1 && box < rb && rb < kits, q);
    assert.match(html, /If you want a rebate, call the National ROPS Rebate Program first/, q);
    assert.match(html, /wait for its pre-approval before you order/, q);
    assert.match(html, /you have ten days to order/, q);
  }
});

// High + nonblocking: UNKNOWN cards that still show kits (Hercules-only, e.g. Farmall 450) or name the rebate program's
// Find My Tractor suppliers with phone numbers got no "Before you buy" at all.
test("gate 3 repro: an UNKNOWN card that names any supplier gets Before you buy, rebate rule first, above the suppliers", () => {
  for (const q of ["Farmall 450", "Satoh S650G", "IH 585", "Ford 99999", "Massey Ferguson 99999", "Yanmar 99999", "Ford 4100 LCG", "MF 245"]) {
    const { html } = run(REAL, q);
    assertUnknown(html);
    const box = html.indexOf('data-before-you-buy="unknown"'), rb = html.indexOf('data-rebate="enroll-first"');
    assert.ok(box !== -1 && rb > box, q);
    for (const later of ['class="kits"', "data-find-my-tractor="]) {
      const at = html.indexOf(later);
      if (at !== -1) assert.ok(rb < at, `${q}: rebate rule below ${later}`);
    }
    assert.match(html, /data-weight="range"/, q);
    assert.match(html, /knows exactly what tractor you have/, q);
  }
  // a card that names no supplier at all has nothing to buy from: no box
  assert.doesNotMatch(run(REAL, "Allis-Chalmers 185").html, /data-before-you-buy/);
});

test("structural: every card in the data that names a supplier carries the rebate rule above it", () => {
  const idx = L.buildIndex(REAL, NOW);
  const seen = new Set();
  let n = 0;
  for (const r of REAL.rows) {
    const k = r.make_slug + "|" + r.model;
    if (seen.has(k)) continue;
    seen.add(k);
    const html = L.render(idx, L.lookup(idx, r.model, r.make_slug));
    const rb = html.indexOf('data-rebate="enroll-first"');
    assert.ok(rb !== -1, k);
    for (const later of ['class="kits"', "data-find-my-tractor="]) {
      const at = html.indexOf(later);
      if (at !== -1) assert.ok(rb < at, `${k}: rebate rule below ${later}`);
    }
    n++;
  }
  // every make with a Find My Tractor list: an unlisted model still names those suppliers, so it gets the rule
  for (const f of REAL.find_my_tractor) {
    const html = L.render(idx, L.lookup(idx, "99999", f.make_slug));
    assert.match(html, /data-find-my-tractor=/, f.make_slug);
    assert.ok(html.indexOf('data-rebate="enroll-first"') < html.indexOf("data-find-my-tractor="), f.make_slug);
  }
  assert.ok(n > 800, `only ${n} models`);
});

// Nonblocking: the Yanmar browse header said "149 models" and "For 30 of these models ... UNKNOWN", but clicking all
// 149 buttons gave 32 UNKNOWN cards (three spellings of YM1500/1500D share one key). Both now count buttons.
test("gate 3 repro: every browse list's UNKNOWN count is the number of its buttons that open an UNKNOWN card", () => {
  const idx = L.buildIndex(REAL, NOW);
  for (const slug of idx.makeOrder) {
    const res = L.lookup(idx, "", slug);
    if (res.state !== "need-model") continue;
    const html = L.render(idx, res);
    if (!/data-state="browse"/.test(html)) continue;
    const buttons = [...html.matchAll(/<button type="button" class="chip" data-make="([^"]*)" data-model="([^"]*)">/g)];
    const head = /<h3>[^<]*: (\d+) models listed in the guide<\/h3>/.exec(html);
    assert.ok(head, slug);
    assert.equal(Number(head[1]), buttons.length, slug);
    let unknown = 0;
    for (const b of buttons) {
      const model = b[2].replace(/&amp;/g, "&").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">");
      const r = L.lookup(idx, model, b[1]);
      if (r.state !== "cards" || r.cards.some((c) => c.state !== "listed")) unknown++;
    }
    const tag = /data-unknown-models="(\d+)"/.exec(html);
    assert.equal(tag ? Number(tag[1]) : 0, unknown, slug);
    const b = L.browseMake(idx, slug);
    assert.equal(b.modelCount, buttons.length, slug);
    assert.equal(b.unknownModels, unknown, slug);
  }
  // a model spelled as just the make word ("Farmall" on the Farmall page) counts as UNKNOWN and does not recurse
  const d = data({ rows: [row(), row({ make_slug: "international-farmall", make: "International or Farmall", model: "Farmall", capture_url: cap("international-farmall") })] });
  const bi = L.browseMake(L.buildIndex(d, NOW), "international-farmall");
  assert.equal(bi.modelCount, 1);
  assert.equal(bi.unknownModels, 1);
  const y = run(REAL, "", "yanmar").html;
  assert.match(y, /Yanmar: 149 models listed in the guide/);
  assert.match(y, /data-unknown-models="32"/);
});
