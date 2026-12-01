// End-to-end check of index.html in headless Chrome (skipped when no Chrome is found).
// Set CHROME_BIN to point at a Chrome/Chromium binary; CI uses /usr/bin/google-chrome.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { spawnSync } = require("node:child_process");

const ROOT = path.resolve(__dirname, "..", "..");
const CANDIDATES = [
  process.env.CHROME_BIN,
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
  "/usr/bin/chromium-browser",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
].filter(Boolean);
const CHROME = CANDIDATES.find((p) => fs.existsSync(p));
// In CI REQUIRE_BROWSER=1 turns a missing Chrome into a failure instead of a skip.
const SKIP = !CHROME && !process.env.REQUIRE_BROWSER ? "no Chrome found" : false;

test("page: a Chrome binary is available when REQUIRE_BROWSER is set", () => {
  if (process.env.REQUIRE_BROWSER) assert.ok(CHROME, "REQUIRE_BROWSER is set but no Chrome was found");
});

function dump(file, hash) {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "rops-finder-chrome-"));
  const r = spawnSync(CHROME, [
    "--headless=new", "--disable-gpu", "--no-sandbox", "--no-first-run", "--no-default-browser-check",
    `--user-data-dir=${profile}`, "--virtual-time-budget=3000", "--dump-dom", `file://${file}${hash || ""}`,
  ], { encoding: "utf8", timeout: 60000 });
  fs.rmSync(profile, { recursive: true, force: true });
  return r.stdout || "";
}

test("page: Ford 8N renders a listed card with caveats", { skip: SKIP }, () => {
  const html = dump(path.join(ROOT, "index.html"), "#q=Ford%208N");
  assert.match(html, /data-state="listed"/);
  assert.match(html, /confirm before buying/);
  assert.match(html, /Hercules/);
});

test("page: an unlisted model renders UNKNOWN with the hotline", { skip: SKIP }, () => {
  const html = dump(path.join(ROOT, "index.html"), "#q=Ford%2099999");
  const result = html.split('id="result"')[1] || "";
  assert.match(result, /data-state="unknown"/);
  assert.doesNotMatch(result, /data-state="listed"/);
  assert.match(result, /\(877\) 767-7748/);
});

test("page: a missing data file renders UNKNOWN, not a blank or a listing", { skip: SKIP }, () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "rops-finder-nodata-"));
  fs.cpSync(path.join(ROOT, "css"), path.join(dir, "css"), { recursive: true });
  fs.cpSync(path.join(ROOT, "js"), path.join(dir, "js"), { recursive: true });
  fs.copyFileSync(path.join(ROOT, "index.html"), path.join(dir, "index.html"));
  const html = dump(path.join(dir, "index.html"), "#q=Ford%208N");
  fs.rmSync(dir, { recursive: true, force: true });
  const result = html.split('id="result"')[1] || "";
  assert.match(result, /data-reason="no-data"/);
  assert.doesNotMatch(result, /data-state="listed"/);
});

test("page: a Hercules-only model renders UNKNOWN and never links the parked distributor site", { skip: SKIP }, () => {
  const html = dump(path.join(ROOT, "index.html"), "#q=Satoh%20S650G");
  const result = html.split('id="result"')[1] || "";
  assert.match(result, /data-state="unknown"/);
  assert.doesNotMatch(result, /data-state="listed"/);
  assert.doesNotMatch(result, /href="http:\/\/justtractorparts\.com/);
  assert.match(result, /parked domain/);
});

test("page: banner says the capture date is not when the guide last checked", { skip: SKIP }, () => {
  const html = dump(path.join(ROOT, "index.html"), "");
  assert.match(html, /not when the guide last checked them/);
  assert.doesNotMatch(html, /Reviewed by an independent agent/);
});

test("page (gate repro): 'Massey 30' asks which make instead of listing the Massey Ferguson 30", { skip: SKIP }, () => {
  const html = dump(path.join(ROOT, "index.html"), "#q=Massey%2030");
  const result = html.split('id="result"')[1] || "";
  assert.match(result, /data-state="ask-make"/);
  assert.doesNotMatch(result, /data-state="listed"/);
  assert.match(result, /Massey-Harris/);
});

test("page (gate repro): John Deere 830 shows the guide's version note above every kit", { skip: SKIP }, () => {
  const html = dump(path.join(ROOT, "index.html"), "#q=John%20Deere%20830");
  const result = html.split('id="result"')[1] || "";
  const box = result.indexOf('class="notes-first"'), kits = result.indexOf('class="kits"');
  assert.ok(box !== -1 && box < kits);
  assert.match(result.slice(box, kits), /two-cyl/);
});

test("page (gate repro): an Iron Bull-only model shows the guide's canopy warning above the kit", { skip: SKIP }, () => {
  const html = dump(path.join(ROOT, "index.html"), "#q=Oliver%201550");
  const result = html.split('id="result"')[1] || "";
  const box = result.indexOf('data-supplier-caveats="iron-bull"'), kits = result.indexOf('class="kits"');
  assert.ok(box !== -1 && box < kits);
  assert.match(result, /canopy supports that are not certified ROPS/);
});

test("page (gate 3 repro): a NIOSH entry quotes the table, shows MAX GVW and the Test Weight, and claims no limit", { skip: SKIP }, () => {
  const html = dump(path.join(ROOT, "index.html"), "#q=Ford%202000");
  const result = html.split('id="result"')[1] || "";
  assert.match(result, /data-niosh="crossover"/);
  assert.match(result, /built 1965-1975/);
  assert.match(result, /MAX GVW 5,077 lb and a Test Weight of 7,000 lb/);
  assert.match(result, /Ford_3000_Testing_Report_March-11-2021-508\.pdf/);
  assert.match(result, /NIOSH does not state whether a tractor heavier than the MAX GVW figure is covered/);
  assert.doesNotMatch(result, /fit limit|treat a heavier tractor as outside|above that maximum|fits only/i);
});

test("page (gate 3 repro): a listed card says to enroll for a rebate and wait for pre-approval before the kits", { skip: SKIP }, () => {
  const html = dump(path.join(ROOT, "index.html"), "#q=Oliver%201550");
  const result = html.split('id="result"')[1] || "";
  const rb = result.indexOf('data-rebate="enroll-first"'), kits = result.indexOf('class="kits"');
  assert.ok(rb !== -1 && rb < kits);
  assert.match(result, /are not eligible for a rebate/);
});

test("page (gate 3): the makes list and browse header count the same models, and the footer disclaims NIOSH", { skip: SKIP }, () => {
  const html = dump(path.join(ROOT, "index.html"), "#make=yanmar");
  assert.match(html, /data-make="yanmar" data-model="">Yanmar<\/button> <span class="why">149 models, 32 UNKNOWN now<\/span>/);
  assert.match(html, /Yanmar: 149 models listed in the guide/);
  assert.match(html, /data-unknown-models="32"/);
  assert.match(html, /Not affiliated with the University of Kentucky, NIOSH or the National ROPS Rebate Program/);
  assert.doesNotMatch(html, /certified by their makers/);
  const reb = html.split('id="rebates"')[1] || "";
  assert.ok(reb.indexOf('data-rebate="enroll-first"') !== -1 && reb.indexOf('data-rebate="enroll-first"') < reb.indexOf("<table"));
});
