/* ROPS Finder lookup logic. Pure functions: no DOM, no network, no storage.
 * Used by the page (window.RopsLookup) and by the Node tests (require).
 *
 * Safety rules this file enforces:
 * - Only an exact model match on a recognised make can show a LISTED card.
 *   Partial matches, typos and model-only searches become suggestions or a
 *   "pick your make" step, never a listing.
 * - A make word that can also mean a make the guide did not cover ("Massey" can be
 *   Massey-Harris) never gives a card on its own: the finder asks which make it is.
 *   A make the guide did not cover reads UNKNOWN.
 * - A model that is not listed, a make with no listings, a supplier the guide
 *   says stopped, whose website is now a parked domain or goes to another site,
 *   or whose websites are all dead, a NIOSH-plans-only entry and missing data
 *   all read UNKNOWN with the rebate hotline. Never "no kit exists".
 * - Every note the guide put on any entry for a model is shown at the top of the
 *   card, because a note on one supplier's entry ("not the two-cylinder 830") can
 *   apply to the whole model.
 * - A parked, moved or dead supplier address is never a clickable link.
 * - A row without provenance (archive capture URL, date, page hash, retrieval
 *   time) is never shown as a listing.
 * - There is no green state anywhere.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.RopsLookup = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var HOTLINE = "(877) 767-7748";
  var HOTLINE_TEL = "+18777677748";
  var HOTLINE_URL = "https://www.ropsr4u.org/";
  var FIND_MY_TRACTOR_URL = "https://www.ropsr4u.org/rops-program/find-my-tractor/";
  var NIOSH_SOURCE_URL = "https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/default.html";
  // The guide's "Important information about ROPS" page (archived 13 Aug 2025): weight range and ISO 5700 seat-belt sentences.
  var GUIDE_INFO_URL = "https://web.archive.org/web/20250813020649/https://rops.ca.uky.edu/content/important-information-about-rops";
  var WEIGHT_RANGE_QUOTE = "Each ROPS is designed for a certain tractor weight range.";
  var ISO5700_QUOTE = "the ISO standard for ROPS, ISO 5700, does not require seat belts. Thus a ROPS certified to ISO 5700 would not require a seat belt and would not require any seat belt supplied with the ROPS to be mounted to a suspended seat. Not having a seat belt attached to a suspended seat would not meet OSHA requirements.";
  // The rebate program's own rules (https://www.ropsr4u.org/rops-program/, read 2026-12-01): enroll and be
  // pre-approved before ordering, or the kit may not be eligible for a rebate.
  var REBATE_RULES_URL = "https://www.ropsr4u.org/rops-program/";
  var REBATE_RULES_READ = "2026-12-01";
  var REBATE_ENROLL_QUOTE = "ROPS kits purchased or installed prior to enrolling in the National ROPS Rebate Program are not eligible for a rebate.";
  var REBATE_PREAPPROVAL_QUOTE = "without pre-approval from us, your ROPS purchase may not be eligible for a rebate.";
  // NIOSH's contact line as printed in its 2021 CROPS testing reports ("1-800-CDC-INFO (1-800-232-4636)").
  var NIOSH_PHONE = "1-800-232-4636";
  var NIOSH_NOTE =
    "This is not a commercial kit. The guide pointed to NIOSH's CROPS (cost-effective ROPS) design plans. " +
    "NIOSH's own CROPS page sets conditions: all welded parts must be welded by a professional welder; some parts " +
    "must be made by a facility that can bend 0.5-inch-thick A572 Grade 50 steel plate; the plans must be followed " +
    "exactly, with no changes; NIOSH offers no guarantee of any kind; and any user of the designs agrees to indemnify " +
    "and hold harmless the United States government from claims arising from their use. NIOSH publishes a crossover " +
    "table for each CROPS design that names the tractor models it says the design will fit, with a maximum gross " +
    "vehicle weight (GVW) and the weight the design was tested at; what that table says for this entry is below. " +
    "NIOSH tested the designs against SAE J2194, " +
    "the industry standard when they were developed. The same page says they have not been tested to ISO 5700, which " +
    "replaced SAE J2194 in 2016. A ROPS is a life-safety structure: building and fitting one is work for a professional " +
    "welder and fabricator, not a home project. The rebate program does not accept custom-fabricated or homemade ROPS, " +
    "so ask the National ROPS Rebate Program whether a CROPS qualifies before you buy or build anything. This page shows " +
    "no drawings or dimensions. Not engineering advice.";
  // What the OSHA sections that suppliers cite actually cover (29 CFR, read on Cornell LII, 2026-12-01).
  var OSHA_GLOSS = [
    [/1928\.51\s*\(c\)/, "29 CFR 1928.51(c) is OSHA's labeling paragraph for ROPS (what the label must say), not a test procedure; 1928.51(b)(1) points to the test and performance requirements in 1928.52, 1928.53 or 1926.1002"],
    [/1928\.52/, "29 CFR 1928.52 is OSHA's test procedure and performance requirement for protective frames on wheel-type farm tractors"],
  ];
  var OLD_DATA_DAYS = 3 * 365;
  // Supplier states that mean "may be gone": the card reads UNKNOWN if every commercial supplier is one of these.
  var GONE = { ceased: true, dead: true, parked: true, moved: true };

  function has(obj, key) { return obj != null && Object.prototype.hasOwnProperty.call(obj, key); }
  function dict() { return Object.create(null); }
  function isGone(state) { return has(GONE, state); }

  function normText(s) {
    return String(s == null ? "" : s)
      .normalize("NFKC")
      .toLowerCase()
      .replace(/[^0-9a-z]+/g, " ")
      .trim();
  }

  // Must match rops_finder.parse.model_key (tests check both on every row).
  function modelKey(s) {
    return String(s == null ? "" : s)
      .normalize("NFKC")
      .toUpperCase()
      .replace(/[^0-9A-Z]/g, "");
  }

  var CAPTURE_RE = /^https:\/\/web\.archive\.org\/web\/\d{14}\/\S+$/;
  var DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
  var SHA_RE = /^[0-9a-f]{64}$/;

  function hasProvenance(row) {
    return !!(
      row &&
      typeof row.capture_url === "string" && CAPTURE_RE.test(row.capture_url) &&
      typeof row.capture_date === "string" && DATE_RE.test(row.capture_date) &&
      typeof row.page_sha256 === "string" && SHA_RE.test(row.page_sha256) &&
      typeof row.retrieved_at === "string" && row.retrieved_at.length >= 10 &&
      row.make_slug && row.model && row.supplier
    );
  }

  function naturalCompare(a, b) {
    var ax = String(a).toUpperCase().match(/(\d+|\D+)/g) || [];
    var bx = String(b).toUpperCase().match(/(\d+|\D+)/g) || [];
    for (var i = 0; i < Math.min(ax.length, bx.length); i++) {
      var an = /^\d/.test(ax[i]), bn = /^\d/.test(bx[i]);
      if (an && bn) { var d = parseInt(ax[i], 10) - parseInt(bx[i], 10); if (d) return d; }
      else if (ax[i] !== bx[i]) return ax[i] < bx[i] ? -1 : 1;
    }
    return ax.length - bx.length;
  }

  function daysBetween(isoA, isoB) {
    var a = Date.parse(isoA), b = Date.parse(isoB);
    if (isNaN(a) || isNaN(b)) return null;
    return Math.round((b - a) / 86400000);
  }

  /* ---------- index ---------- */

  function buildIndex(data, now) {
    if (!data || !Array.isArray(data.rows) || !Array.isArray(data.makes)) {
      return { error: "The data file did not load, so nothing can be looked up." };
    }
    var idx = {
      data: data,
      now: now || new Date().toISOString(),
      makes: dict(),
      makeOrder: [],
      suppliers: dict(),
      byMake: dict(),
      removedByMake: dict(),
      aliases: [],
      uncovered: dict(),
      makeNotes: dict(),
      findMyTractor: dict(),
      invalidRows: 0,
      validRows: 0,
    };
    data.makes.forEach(function (m) {
      idx.makes[m.make_slug] = m;
      idx.makeOrder.push(m.make_slug);
      idx.byMake[m.make_slug] = dict();
      idx.removedByMake[m.make_slug] = dict();
    });
    (data.suppliers || []).forEach(function (s) { idx.suppliers[s.supplier_id] = s; });
    (data.find_my_tractor || []).forEach(function (f) {
      if (!f || !idx.makes[f.make_slug]) return;
      (idx.findMyTractor[f.make_slug] = idx.findMyTractor[f.make_slug] || []).push(f);
    });
    var al = data.aliases || {};
    var notes = al.make_notes || {};
    Object.keys(notes).forEach(function (s) { if (idx.makes[s] && notes[s]) idx.makeNotes[s] = String(notes[s]); });
    // hand-made notes for one model number that names more than one tractor (aliases.json model_notes)
    idx.modelNotes = dict();
    (al.model_notes || []).forEach(function (n) {
      if (!n || !idx.makes[n.make_slug] || !n.note) return;
      var k = n.make_slug + "|" + modelKey(n.model);
      (idx.modelNotes[k] = idx.modelNotes[k] || []).push(n);
    });
    idx.nioshCrossover = (data.niosh_crossover || []).filter(function (n) { return n && n.design && n.table_url; });

    // aliases: every make page's own name, then the hand-made list (which wins on conflict),
    // then makes the guide did not cover (which win over everything: they can only make a result less certain)
    var aliasMap = dict();
    data.makes.forEach(function (m) {
      var names = [m.make_name, m.make_slug.replace(/-/g, " ")];
      String(m.make_name || "").split(/\s+or\s+|\//i).forEach(function (p) { names.push(p); });
      names.forEach(function (n) {
        var a = normText(n);
        if (!a) return;
        if (!aliasMap[a]) aliasMap[a] = { alias: a, makes: [], note: "", ask: [] };
        if (aliasMap[a].makes.indexOf(m.make_slug) === -1) aliasMap[a].makes.push(m.make_slug);
      });
    });
    (al.uncovered_makes || []).forEach(function (u) {
      var a = normText(u && u.alias);
      if (!a) return;
      idx.uncovered[a] = { alias: a, name: String(u.name || u.alias), button: String(u.button || u.name || u.alias), note: String(u.note || "") };
    });
    (al.make_aliases || []).forEach(function (e) {
      var a = normText(e.alias);
      if (!a) return;
      var makes = (e.makes || []).filter(function (s) { return idx.makes[s]; });
      if (!makes.length) return;
      var ask = (e.ask_uncovered || []).map(normText).filter(function (x) { return idx.uncovered[x]; });
      aliasMap[a] = { alias: a, makes: makes, note: e.note || "", ask: ask };
    });
    Object.keys(idx.uncovered).forEach(function (a) {
      aliasMap[a] = { alias: a, makes: [], note: "", ask: [], uncovered: idx.uncovered[a] };
    });
    idx.aliases = Object.keys(aliasMap).map(function (k) { return aliasMap[k]; })
      .sort(function (x, y) { return y.alias.length - x.alias.length || (x.alias < y.alias ? -1 : 1); });
    idx.aliasesByMake = dict();
    idx.aliases.forEach(function (a) {
      a.makes.forEach(function (s) { (idx.aliasesByMake[s] = idx.aliasesByMake[s] || []).push(a.alias); });
    });

    function keysFor(slug, model) {
      var keys = [modelKey(model)];
      var t = normText(model);
      (idx.aliasesByMake[slug] || []).forEach(function (a) {
        if (t.indexOf(a + " ") === 0) {
          var k = modelKey(t.slice(a.length));
          if (k && keys.indexOf(k) === -1) keys.push(k);
        }
      });
      return keys;
    }

    data.rows.forEach(function (r) {
      if (!hasProvenance(r) || !idx.byMake[r.make_slug]) { idx.invalidRows++; return; }
      idx.validRows++;
      keysFor(r.make_slug, r.model).forEach(function (k) {
        var bucket = idx.byMake[r.make_slug];
        var list = bucket[k] || (bucket[k] = []);
        if (list.indexOf(r) === -1) list.push(r);
      });
    });
    (data.removed || []).forEach(function (r) {
      if (!idx.removedByMake[r.make_slug]) return;
      keysFor(r.make_slug, r.model).forEach(function (k) {
        var bucket = idx.removedByMake[r.make_slug];
        (bucket[k] || (bucket[k] = [])).push(r);
      });
    });
    return idx;
  }

  /* ---------- query parsing ---------- */

  function startsWithWord(t, a) { return t === a || t.indexOf(a + " ") === 0; }

  function parseQuery(idx, text, makeSlug) {
    var t = normText(text);
    var out = { text: t, makes: null, alias: "", aliasNote: "", modelText: t, ask: [], uncovered: null };
    // A make the guide did not cover, typed at the start or the end of the box, always wins:
    // it can only make the answer less certain.
    var unc = null, uncWhere = "";
    idx.aliases.some(function (a) {
      if (!a.uncovered) return false;
      if (startsWithWord(t, a.alias) || (t.indexOf(a.alias) === 0 && /^[0-9]/.test(t.slice(a.alias.length)))) { unc = a; uncWhere = "start"; return true; }
      if (t.length > a.alias.length && t.slice(-(a.alias.length + 1)) === " " + a.alias) { unc = a; uncWhere = "end"; return true; }
      return false;
    });
    if (unc) {
      out.uncovered = unc.uncovered;
      out.alias = unc.alias;
      out.modelText = uncWhere === "start" ? t.slice(unc.alias.length).trim() : t.slice(0, t.length - unc.alias.length).trim();
      out.key = modelKey(out.modelText);
      if (makeSlug && has(idx.makes, makeSlug)) {
        out.conflict = "You picked " + idx.makes[makeSlug].make_name + " in the Make box but typed “" + unc.alias +
          "”, a make the guide did not cover. Set the Make box to “Any make” if your tractor is a " + idx.makes[makeSlug].make_name + ".";
      }
      return out;
    }
    if (makeSlug && has(idx.makes, makeSlug)) {
      out.makes = [makeSlug];
      (idx.aliasesByMake[makeSlug] || []).slice().sort(function (a, b) { return b.length - a.length; }).some(function (a) {
        if (startsWithWord(t, a)) { out.alias = a; out.modelText = t.slice(a.length).trim(); return true; }
        return false;
      });
      if (!out.alias) {
        // The box names a different make than the one picked: search only the picked make, but say so.
        idx.aliases.some(function (a) {
          if (startsWithWord(t, a.alias) && a.makes.indexOf(makeSlug) === -1) {
            out.conflict = "You picked " + idx.makes[makeSlug].make_name + " in the Make box but typed “" + a.alias +
              "”. Only " + idx.makes[makeSlug].make_name + " was searched; set the Make box to “Any make” to search by what you typed.";
            return true;
          }
          return false;
        });
      }
    } else {
      var hit = null, where = "";
      idx.aliases.some(function (a) {
        if (startsWithWord(t, a.alias)) { hit = a; where = "start"; return true; }
        return false;
      });
      if (!hit) {
        idx.aliases.some(function (a) {
          if (t.length > a.alias.length && t.slice(-(a.alias.length + 1)) === " " + a.alias) { hit = a; where = "end"; return true; }
          return false;
        });
      }
      if (!hit) {
        // run-together make and number: "mf135", "jd4020", "ford8n"
        idx.aliases.some(function (a) {
          if (t.indexOf(a.alias) === 0 && /^[0-9]/.test(t.slice(a.alias.length))) { hit = a; where = "start"; return true; }
          return false;
        });
      }
      if (hit) {
        out.makes = hit.makes.slice();
        out.alias = hit.alias;
        out.aliasNote = hit.note || "";
        out.ask = (hit.ask || []).map(function (u) { return idx.uncovered[u]; }).filter(Boolean);
        out.modelText = where === "start" ? t.slice(hit.alias.length).trim() : t.slice(0, t.length - hit.alias.length).trim();
      }
    }
    out.key = modelKey(out.modelText);
    return out;
  }

  /* ---------- verdicts ---------- */

  function supplierState(idx, row) {
    var s = has(idx.suppliers, row.supplier_id) ? idx.suppliers[row.supplier_id] : null;
    if (row.ceased_notice || (s && s.ceased_notice)) return "ceased";
    if (!s) return "no-record";
    return s.website_status || "not checked";
  }

  // A way to reach the supplier: a phone, an e-mail, or a website that is not parked, moved, dead or removed.
  // A page that is gone (Kubota's gray-market page now returns 404) is not a contact.
  function workingUrls(s) {
    return ((s && s.urls) || []).filter(function (u) {
      var c = urlCheck(s, u);
      return !(c && (c.result === "parked" || c.result === "moved" || c.result === "dead" || c.archived_url));
    });
  }
  function hasContact(s) {
    return !!(s && ((s.phones || []).length || (s.emails || []).length || workingUrls(s).length));
  }

  function verdictForRows(idx, rows) {
    var commercial = rows.filter(function (r) { return r.supplier_kind !== "plans"; });
    var plans = rows.filter(function (r) { return r.supplier_kind === "plans"; });
    var live = commercial.filter(function (r) { return !isGone(supplierState(idx, r)); });
    if (live.length) return { state: "listed", reason: "listed" };
    if (commercial.length) return { state: "unknown", reason: "supplier-gone" };
    if (plans.length) return { state: "unknown", reason: "plans-only" };
    return { state: "unknown", reason: "not-listed" };
  }

  function makeWarnings(idx, make) {
    var w = [];
    if (!make) return w;
    if (make.status === "partial") w.push("Some rows on this make's archived page could not be read, so this list may be incomplete. Check the archive capture.");
    var age = daysBetween(make.capture_date, idx.now);
    if (age !== null && age > OLD_DATA_DAYS) w.push("This make's archived page is more than three years old. Treat every listing as likely out of date.");
    return w;
  }

  // "longer" starts with "shorter" and the next character switches between digit and letter:
  // "6610" -> "6610S", "4100" -> "4100LCG", "TW" -> "TW10". "960" -> "9600" and "H" -> "HYDRO70" do not count:
  // a digit after a number makes a different number, and letters after letters make a different word.
  function boundaryExtends(longer, shorter) {
    if (!shorter || longer.length <= shorter.length || longer.indexOf(shorter) !== 0) return false;
    var a = shorter.charAt(shorter.length - 1), b = longer.charAt(shorter.length);
    return (/[0-9]/.test(a) && /[A-Z]/.test(b)) || (/[A-Z]/.test(a) && /[0-9]/.test(b));
  }
  function digitThenLetter(longer, shorter) {
    return boundaryExtends(longer, shorter) && /[0-9]/.test(shorter.charAt(shorter.length - 1));
  }
  // whole words: "super" starts "Super Major"; "8n loader" starts with the model "8N"
  function wordPrefix(longText, shortText) { return !!shortText && longText.length > shortText.length && longText.indexOf(shortText + " ") === 0; }
  function wordsInside(longText, shortText) {
    return !!shortText && /[a-z]/.test(shortText) && shortText.length >= 3 && longText !== shortText &&
      (" " + longText + " ").indexOf(" " + shortText + " ") !== -1;
  }

  // mode "broad": for UNKNOWN cards. mode "variants": for LISTED cards, only lettered variants of the same
  // number ("4100" <-> "4100 LCG"), which the guide lists separately because they can need a different ROPS.
  function suggestionsFor(idx, slug, key, mode, typedText) {
    var out = [];
    if (!key) return out;
    var bucket = (has(idx.byMake, slug) && idx.byMake[slug]) || dict();
    var typed = normText(typedText);
    var seen = dict();
    // "TO-35" and "35", "YM2000" and "2000": the same number with a short letter prefix.
    function prefixOf(longer, shorter) {
      if (longer.length <= shorter.length || shorter.length < 2 || !/[0-9]/.test(shorter)) return false;
      return longer.slice(-shorter.length) === shorter && /^[A-Z]{1,4}$/.test(longer.slice(0, longer.length - shorter.length));
    }
    function add(r, why) {
      if (seen[r.model]) return;
      seen[r.model] = 1;
      out.push({ make_slug: slug, model: r.model, why: why });
    }
    Object.keys(bucket).forEach(function (k) {
      if (k === key) return;
      var prefixed = prefixOf(k, key), unprefixed = prefixOf(key, k);
      bucket[k].forEach(function (r) {
        var m = normText(r.model);
        var longer = boundaryExtends(k, key) || wordPrefix(m, typed);
        var shorter = k.length >= 2 && (boundaryExtends(key, k) || wordPrefix(typed, m));
        var ok = false, why = "";
        if (prefixed || unprefixed) { ok = true; why = "same number, different letters"; }
        else if (mode === "variants") {
          if (digitThenLetter(k, key) || (longer && wordPrefix(m, typed))) { ok = true; why = "variant"; }
          else if (digitThenLetter(key, k) || (shorter && wordPrefix(typed, m))) { ok = true; why = "base model"; }
        } else if (shorter) { ok = true; why = "base model"; }
        else if (longer) { ok = true; why = digitThenLetter(k, key) ? "lettered version" : "starts with what you typed"; }
        else if (wordsInside(m, typed)) { ok = true; why = "contains what you typed"; }
        if (ok) add(r, why);
      });
    });
    if (mode !== "variants" && key.length >= 3) {
      Object.keys(bucket).forEach(function (k) {
        bucket[k].forEach(function (r) {
          if (!r.variant_notes) return;
          var tokens = String(r.variant_notes).split(/[\s,;()]+/).map(modelKey);
          if (tokens.indexOf(key) !== -1) add(r, "mentioned in this model's notes");
        });
      });
    }
    out.sort(function (a, b) { return naturalCompare(a.model, b.model); });
    return out.slice(0, 24);
  }

  function lookup(idx, text, makeSlug) {
    if (!idx || idx.error) return { state: "no-data", message: (idx && idx.error) || "The data file did not load." };
    var q = parseQuery(idx, text, makeSlug);
    if (q.uncovered) return { state: "unknown", reason: "make-not-covered", query: q, uncovered: q.uncovered };
    if (!q.makes && !q.key) return { state: "empty", query: q };
    if (q.ask && q.ask.length) {
      // "Massey 30", or "Massey" / "McCormick" alone: a covered make, or one the guide never covered
      // (Massey-Harris, post-2000 McCormick)? Ask before any card or model list; never guess.
      return {
        state: "ask-make", query: q,
        choices: q.makes.map(function (s) { return { make_slug: s, make_name: idx.makes[s].make_name }; }),
        uncovered: q.ask,
      };
    }
    if (q.makes && !q.key) {
      return { state: "need-model", query: q, makes: q.makes.map(function (s) { return browseMake(idx, s); }) };
    }
    if (!q.makes) {
      var found = idx.makeOrder.filter(function (s) { return (idx.byMake[s][q.key] || []).length; });
      if (!found.length) {
        return { state: "unknown", reason: "no-make", query: q, cards: [] };
      }
      return { state: "pick-make", query: q, candidates: found.map(function (s) { return { make_slug: s, make_name: idx.makes[s].make_name }; }) };
    }
    var cards = q.makes.map(function (slug) {
      var make = idx.makes[slug];
      var rows = (has(idx.byMake, slug) && idx.byMake[slug][q.key]) || [];
      var removed = (has(idx.removedByMake, slug) && idx.removedByMake[slug][q.key]) || [];
      var card = { make: make, key: q.key, typed: q.modelText, rows: rows.slice(), removed: removed.slice(), warnings: makeWarnings(idx, make) };
      if (!make) { card.state = "unknown"; card.reason = "make-missing"; return card; }
      card.otherMakes = relatedMakeHits(idx, slug, q.key, q.makes);
      if (make.status === "no capture" || make.status === "no complete capture") { card.state = "unknown"; card.reason = "make-no-capture"; return card; }
      if (make.status === "check-empty") { card.state = "unknown"; card.reason = "make-check-empty"; return card; }
      if (!rows.length) {
        card.state = "unknown";
        card.reason = make.row_count ? "not-listed" : "make-empty";
        card.suggestions = suggestionsFor(idx, slug, q.key, "broad", q.modelText);
        return card;
      }
      var v = verdictForRows(idx, rows);
      card.state = v.state;
      card.reason = v.reason;
      card.models = uniq(rows.map(function (r) { return r.model; }));
      card.as_of = rows.map(function (r) { return r.capture_date; }).sort()[0];
      card.related = suggestionsFor(idx, slug, q.key, "variants", q.modelText).filter(function (s) { return card.models.indexOf(s.model) === -1; });
      return card;
    });
    return { state: "cards", query: q, cards: cards };
  }

  // Make pages that can hold the same tractor under another badge (data/aliases.json related_makes).
  function relatedMakeHits(idx, slug, key, searched) {
    var out = [];
    var groups = (idx.data.aliases && idx.data.aliases.related_makes) || [];
    groups.forEach(function (g) {
      if (!g.makes || g.makes.indexOf(slug) === -1) return;
      g.makes.forEach(function (other) {
        if (other === slug || searched.indexOf(other) !== -1 || !idx.makes[other]) return;
        if (out.some(function (o) { return o.make_slug === other; })) return;
        if ((idx.byMake[other][key] || []).length) out.push({ make_slug: other, make_name: idx.makes[other].make_name, note: g.note || "" });
      });
    });
    return out;
  }

  // Every model button a make's browse list shows, and how many of those buttons open an UNKNOWN card.
  // Both counts are over the same set (the model spellings shown as buttons), each judged exactly as a click on
  // that button is, so the headline adds up: "YM1500-1500D" and "YM1500/1500D" are two buttons, counted twice.
  function browseMake(idx, slug) {
    var make = idx.makes[slug];
    var models = dict();
    Object.keys(idx.byMake[slug] || dict()).forEach(function (k) {
      idx.byMake[slug][k].forEach(function (r) { models[r.model] = 1; });
    });
    var list = Object.keys(models).sort(naturalCompare);
    var unknown = 0;
    list.forEach(function (m) {
      // exactly what a click on the button does (lookup with this make picked); anything but all-listed cards counts.
      // A spelling with no model left after the make word would browse again, so it counts as UNKNOWN without recursing.
      if (!parseQuery(idx, m, slug).key) { unknown++; return; }
      var res = lookup(idx, m, slug);
      if (res.state !== "cards" || res.cards.some(function (c) { return c.state !== "listed"; })) unknown++;
    });
    return { make: make, models: list, unknownModels: unknown, modelCount: list.length };
  }

  function uniq(a) { return a.filter(function (x, i) { return a.indexOf(x) === i; }); }

  /* ---------- rendering (HTML strings) ---------- */

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function safeUrl(u) { return /^https?:\/\/[^\s"'<>]+$/i.test(String(u || "")) ? String(u) : ""; }
  function link(u, text) {
    var s = safeUrl(u);
    return s ? '<a href="' + esc(s) + '" target="_blank" rel="noopener noreferrer">' + esc(text || s) + "</a>" : esc(text || u || "");
  }
  function fmtDate(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ""));
    if (!m) return "an unknown date";
    var months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    return parseInt(m[3], 10) + " " + months[parseInt(m[2], 10) - 1] + " " + m[1];
  }

  function hotlineBlock(lead) {
    return (
      '<div class="hotline">' +
      "<p><strong>" + esc(lead || "Call the National ROPS Rebate Program:") + "</strong> " +
      '<a class="tel" href="tel:' + HOTLINE_TEL + '">' + HOTLINE + "</a> or " + link(HOTLINE_URL, "ropsr4u.org") + ".</p>" +
      "<p>The program helps farmers in every state find a certified ROPS for their tractor, even where no rebate is funded. " +
      "Its " + link(FIND_MY_TRACTOR_URL, "Find My Tractor page") + " names the suppliers it points to today, by tractor brand.</p>" +
      "</div>"
    );
  }

  // Suppliers the rebate program's Find My Tractor page named for this make (a dated copy). A pointer, never a listing.
  function findMyTractorBlock(idx, slug) {
    var list = (slug && idx.findMyTractor[slug]) || [];
    if (!list.length) return "";
    var brands = [];
    list.forEach(function (f) { if (brands.indexOf(f.brand) === -1) brands.push(f.brand); });
    var cav = [];
    list.forEach(function (f) {
      var s = supplierByName(idx, f.supplier);
      if (s && s.supplier_caveats && cav.indexOf(s) === -1) cav.push(s);
    });
    return (
      '<div class="fmt" data-find-my-tractor="' + esc(slug) + '"><p><strong>Suppliers the rebate program named on ' + esc(fmtDate(list[0].checked_on)) +
      "</strong> on its " + link(FIND_MY_TRACTOR_URL, "Find My Tractor page") + " (our copy; the program may have changed it since):</p><ul>" +
      brands.map(function (b) {
        return "<li>" + esc(b) + ": " + list.filter(function (f) { return f.brand === b; })
          .map(function (f) { return esc(f.supplier) + (f.contact ? " (" + esc(f.contact) + ")" : ""); }).join("; ") + "</li>";
      }).join("") +
      "</ul>" +
      cav.map(function (s) { return '<p class="warn" data-supplier-caveat="fmt">' + caveatText(s) + "</p>"; }).join("") +
      "<p>The program says not every supplier it names makes a ROPS for every model of a brand. This is not a listing for your model: call " +
      '<a class="tel" href="tel:' + HOTLINE_TEL + '">' + HOTLINE + "</a> to check yours.</p></div>"
    );
  }

  var REASON_TEXT = {
    "not-listed": "The archived guide has no listing for this model as typed. That does not mean no kit exists.",
    "make-empty": "The archived guide listed no kits at all for this make. That does not mean no kit exists.",
    "make-no-capture": "No complete archived copy of this make's page was found, so we cannot say anything about it.",
    "make-missing": "This make is not in the data file.",
    "make-check-empty": "The newest archived copy of this make's page shows no listings and does not say why, so we cannot tell whether kits were removed or the page failed. That does not mean no kit exists.",
    "supplier-gone": "The guide listed a kit for this model, but no supplier it listed can be reached the way the guide said: the guide says the supplier stopped, the website the guide gave is now a parked domain or goes to a different site, or every website it gave failed our link check. That does not mean no kit exists: call the rebate program, which knows current suppliers.",
    "plans-only": "The guide listed no commercial kit for this model, only NIOSH design plans. That does not mean no kit exists.",
    "no-make": "We could not match a make the guide covered, and no make page lists this model. The guide covered only the makes listed under “Makes the guide covered” on this page. A tractor it did not cover reads UNKNOWN: that does not mean no kit exists.",
    "make-not-covered": "The guide did not cover this make, so it says nothing about any model of it. That does not mean no kit exists.",
  };

  function badge(state) {
    if (state === "listed") return '<span class="badge badge-listed">Listed in the guide</span>';
    return '<span class="badge badge-unknown">UNKNOWN</span>';
  }

  function hostOf(u) {
    var m = /^https?:\/\/([^\/?#:]+)/i.exec(String(u || ""));
    return m ? m[1].toLowerCase().replace(/\.$/, "") : "";
  }
  function siteOf(host) { return String(host || "").split(".").filter(Boolean).slice(-2).join("."); }

  function urlCheck(s, u) {
    var list = (s && s.url_checks) || [];
    for (var i = 0; i < list.length; i++) if (list[i] && list[i].url === u) return list[i];
    return null;
  }

  function archivedLink(c, lead) {
    if (!c || !c.archived_url) return "";
    var who = hostOf(c.archived_url) === "archive.cdc.gov" ? "CDC's archived copy" : "archived copy";
    return link(c.archived_url, (lead ? who + " " + lead : who) + (c.archived_date ? ", " + fmtDate(c.archived_date) : ""));
  }

  function evidenceLabel(u) {
    var m = /^https:\/\/web\.archive\.org\/web\/(\d{4})(\d{2})(\d{2})\d{6}\//.exec(u);
    if (m) return "archive capture " + fmtDate(m[1] + "-" + m[2] + "-" + m[3]);
    if (/^https:\/\/web\.archive\.org\/cdx\//.test(u)) return "list of archive captures";
    return hostOf(u) || u;
  }

  // A supplier address as the guide published it. Parked, moved and dead addresses are shown as
  // text, never as links; an archived copy is linked instead when one is known.
  function urlHtml(s, u) {
    var c = urlCheck(s, u);
    var r = c ? c.result : "";
    if (r === "parked" || r === "moved" || r === "dead") {
      var why = r === "parked" ? "now a parked domain" : r === "moved" ? "now goes to a different site" : "no longer answers";
      var arch = archivedLink(c, "of the old site");
      return '<span class="deadlink">' + esc(u) + "</span> (" + why + ", not linked" + (arch ? "; " + arch : "") + ")";
    }
    if (c && c.archived_url) return '<span class="deadlink">' + esc(u) + "</span> (this page is gone; " + archivedLink(c) + ")";
    return link(u);
  }

  function goneAddresses(s) {
    return ((s && s.url_checks) || []).filter(function (c) { return c && (c.result === "parked" || c.result === "moved"); });
  }

  // The guide's ISO 5700 seat-belt warning, for any entry that names ISO 5700 (a supplier citing it, or NIOSH's note).
  function iso5700Html(ask) {
    return ' <span data-iso5700="seatbelt">The guide also warned that ' + esc(ISO5700_QUOTE) + " (" + link(GUIDE_INFO_URL, "the guide's Important information page") + ") " + esc(ask) + "</span>";
  }

  function standardsHtml(text) {
    var gloss = OSHA_GLOSS.filter(function (g) { return g[0].test(text); }).map(function (g) { return g[1]; });
    var iso = /ISO\s*-?\s*5700/i.test(text) ? iso5700Html("Ask the supplier whether a seat belt comes with the kit and how it mounts.") : "";
    return '<p class="note">The guide says the supplier states its ROPS comply with: ' + esc(text) + "." +
      (gloss.length ? " (" + esc(gloss.join("; ")) + ".)" : "") + iso + "</p>";
  }

  function supplierByName(idx, name) {
    var n = normText(name);
    var found = null;
    Object.keys(idx.suppliers).some(function (id) {
      var s = idx.suppliers[id];
      if (normText(s.name) === n || normText(id.replace(/-/g, " ")) === n) { found = s; return true; }
      return false;
    });
    return found;
  }

  // The guide's warning that a supplier also sells products that are not ROPS (Iron Bull's canopy supports).
  function caveatText(s) {
    return "<strong>Make sure you order a ROPS:</strong> the Kentucky ROPS Guide warned: &ldquo;" + esc(s.supplier_caveats) + "&rdquo; " +
      "When you order from " + esc(s.name) + ", ask for the certified ROPS for your exact tractor, and have the supplier confirm that what " +
      "they send is a certified ROPS" + (/canop/i.test(s.supplier_caveats) ? ", not a canopy support" : "") + ".";
  }
  function caveatsFirstHtml(idx, rows) {
    var seen = [];
    rows.forEach(function (r) {
      var s = has(idx.suppliers, r.supplier_id) ? idx.suppliers[r.supplier_id] : null;
      if (s && s.supplier_caveats && seen.indexOf(s) === -1) seen.push(s);
    });
    return seen.map(function (s) { return '<p class="warn" data-supplier-caveats="' + esc(s.supplier_id) + '">' + caveatText(s) + "</p>"; }).join("");
  }

  // Hand-made notes for a model number that names more than one tractor (data/aliases.json model_notes), with sources.
  function modelNotesHtml(idx, slug, key) {
    var list = (slug && key && idx.modelNotes[slug + "|" + key]) || [];
    return list.map(function (n) {
      return '<p class="warn" data-model-note="1">' + esc(n.note) +
        ((n.sources || []).length ? " Sources: " + n.sources.map(function (u) {
          var last = String(u).replace(/[?#].*$/, "").replace(/\/+$/, "").split("/").pop().replace(/\.html?$/i, "");
          return link(u, (hostOf(u) || u).replace(/^www\./, "") + (last ? " (" + last + ")" : ""));
        }).join(", ") + "." : "") + "</p>";
    }).join("");
  }

  function fmtLb(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ",") + " lb"; }

  function andList(a) { return a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1]; }

  // "Ford 8N series" + "NAA" -> "Ford NAA"
  function nioshModelName(n) { return n.design.split(" ").slice(0, -2).concat([n.model]).join(" "); }

  // What the design's crossover table and NIOSH's 2021 testing report say about weight, in NIOSH's own terms.
  // NIOSH does not say what MAX GVW means for a heavier tractor, so this never calls it a fit limit.
  function nioshDesignWeights(n) {
    var hasTest = n.test_weight_lb && safeUrl(n.test_report_url);
    return "In NIOSH's words, &ldquo;The table below shows the crossover tractor models that the " + esc(n.design) +
      " CROPS will fit. The maximum gross vehicle weight (GVW) of the tractor is also shown.&rdquo; For the design the table gives " +
      "MAX GVW " + esc(fmtLb(n.max_gvw_lb)) +
      (hasTest ? " and a Test Weight of " + esc(fmtLb(n.test_weight_lb)) + "; " +
        link(n.test_report_url, "NIOSH's 2021 testing report for the " + n.design) + " gives " + esc(fmtLb(n.test_weight_lb)) +
        " as the reference mass of the " + esc(n.test_tractor) + " it tested the design on." : ".") +
      " NIOSH does not state whether a tractor heavier than the MAX GVW figure is covered by this design. Before going further, give NIOSH " +
      "(its CDC-INFO line, " + esc(NIOSH_PHONE) + ") or the National ROPS Rebate Program (" + HOTLINE + ") your tractor's weight as you run it, " +
      "with any wheel weights, loaded tires, loader or other ballast, and ask.";
  }

  // NIOSH's crossover table for the CROPS design behind a guide NIOSH entry: the models and years it names and the
  // weights it prints, quoted, plus any model the design's testing report does not name. It never makes the entry read as a kit.
  function crossoverHtml(idx, r) {
    var tables = idx.nioshCrossover || [];
    var designs = [];
    tables.forEach(function (n) { if (!designs.some(function (d) { return d.design === n.design; })) designs.push(n); });
    var exact = tables.filter(function (n) { return n.make_slug === r.make_slug && n.model_key === r.model_key; });
    var m = /look under (.+?) Crossover Models/i.exec(String(r.variant_notes || ""));
    var pointed = m ? designs.filter(function (d) { return normText(d.design) === normText(m[1] + " series"); })[0] : null;
    var out = [];
    exact.forEach(function (n) {
      var name = esc(nioshModelName(n));
      var s = "NIOSH's " + link(n.table_url, n.design + " crossover table") + " lists the " + name +
        (n.years ? " built " + esc(n.years) + "; a tractor with this model number from other years is not in the table" : ", with no years given") + ". ";
      var w = [];
      if (n.operating_lb) w.push("an operating weight of " + esc(fmtLb(n.operating_lb)));
      if (n.ballasted_lb) w.push("a ballasted weight of " + esc(fmtLb(n.ballasted_lb)));
      s += (w.length ? "For this model it gives " + w.join(" and ") + "." : "It gives no operating or ballasted weight for this model.") +
        (n.tested ? " It marks this model as the tractor tested." : "") + " " + nioshDesignWeights(n);
      if (n.in_test_report === false) {
        var ext = tables.filter(function (x) { return x.design === n.design && x.in_test_report && !x.tested; }).map(nioshModelName);
        s += ' <span data-niosh="not-in-report">' + link(n.test_report_url, "NIOSH's 2021 testing report for this design") + " names the " + esc(n.test_tractor) +
          " as the tractor tested" + (ext.length ? " and, under &ldquo;Extension to Other Machines&rdquo;, the " + esc(andList(ext)) : "") +
          ". It does not name the " + name + ", although the crossover table lists it: ask NIOSH or the rebate program before treating this design as one for your " +
          esc(n.model) + ".</span>";
      }
      out.push(s);
    });
    if (!exact.length && pointed) {
      var similar = tables.filter(function (n) { return n.design === pointed.design && n.model_key.indexOf(r.model_key) === 0; })
        .map(function (n) { return n.model; });
      out.push("The guide pointed to NIOSH's " + link(pointed.table_url, pointed.design + " crossover table") + ", but that table does not list &ldquo;" +
        esc(r.model) + "&rdquo; as the guide wrote it" + (similar.length ? " (it lists " + esc(similar.join(", ")) + ")" : "") +
        ". NIOSH names only the models in that table as ones the design will fit, so do not treat this design as one for your tractor unless your exact model is in the table. " +
        nioshDesignWeights(pointed));
    }
    if (!out.length) {
      out.push(designs.length
        ? "We found this model in none of NIOSH's crossover tables (" + designs.map(function (d) { return link(d.table_url, d.design); }).join(", ") +
          "). NIOSH names only the models in those tables as ones a design will fit: if your exact model and year are not in a table, do not treat any CROPS design as one for your tractor."
        : "NIOSH's crossover tables did not load here. Find the table for this design on " + link(NIOSH_SOURCE_URL, "CDC's archived NIOSH CROPS page") +
          " before going further: if your exact model and year are not in it, do not treat the design as one for your tractor.");
    }
    return '<p class="warn" data-niosh="crossover"><strong>What NIOSH&#39;s crossover table says:</strong> ' + out.join(" ") +
      (designs.length ? " (Tables and testing reports copied from CDC's archive on " + esc(fmtDate(designs[0].checked_on)) + ".)" : "") + "</p>";
  }

  function kitHtml(idx, r) {
    var s = has(idx.suppliers, r.supplier_id) ? idx.suppliers[r.supplier_id] : {};
    var st = supplierState(idx, r);
    var gone = isGone(st);
    var parts = [];
    parts.push('<li class="kit' + (r.supplier_kind === "plans" ? " kit-plans" : "") + (gone ? " kit-gone" : "") + '" data-supplier-state="' + esc(st) + '">');
    parts.push('<p class="kit-name"><strong>' + esc(r.supplier) + "</strong>" + (r.rops_type ? " · " + esc(r.rops_type) : "") + "</p>");
    if (r.supplier_kind === "plans") {
      parts.push('<p class="warn" data-niosh="conditions">' + esc(NIOSH_NOTE) + " Source of the conditions: " +
        link(NIOSH_SOURCE_URL, "CDC's archived NIOSH CROPS page (last reviewed 12 May 2022)") + "." +
        iso5700Html("The rebate program says the kits it accepts must include seat belts; ask NIOSH or the program about the seat belt and how it mounts.") + "</p>");
      parts.push(crossoverHtml(idx, r));
      (s.urls || []).forEach(function (u) {
        var c = urlCheck(s, u);
        parts.push("<p>NIOSH page as listed in the guide: " + urlHtml(s, u) + (c && c.archived_url ? "" : " (it may have moved)") + ".</p>");
      });
    } else {
      var known = has(CHANNELS, r.channel);
      parts.push("<p>How it was sold: <strong>" + esc(channelText(r.channel)) + "</strong>" + (known ? " (as the guide stated)" : "") + ".</p>");
      if (s.supplier_caveats) parts.push('<p class="warn" data-supplier-caveat="kit">' + caveatText(s) + "</p>");
      var goneSites = goneAddresses(s).map(function (c) { return siteOf(hostOf(c.url)); });
      var contacts = [];
      (s.phones || []).forEach(function (p) { contacts.push(esc(p) + (gone ? " (may no longer work)" : "")); });
      (s.emails || []).forEach(function (e) {
        var dom = siteOf(String(e).split("@")[1] || "");
        contacts.push(esc(e) + (goneSites.indexOf(dom) !== -1 ? " (on the same domain, which is no longer the supplier's site; it may not work)" : gone ? " (may no longer work)" : ""));
      });
      (s.urls || []).forEach(function (u) { contacts.push(urlHtml(s, u)); });
      var none = "<strong>none published</strong>" + (s.dealers_named ? "" : "; ask an equipment dealer");
      parts.push("<p>Contact details as the guide published them (archived " + esc(fmtDate(s.as_of)) + "; they may be years older)" +
        (gone && contacts.length ? ". They were published with an ordering route that is now gone, so they may not work" : "") + ": " +
        (contacts.length ? contacts.join(" · ") : none) + "." +
        (s.dealers_named ? " The guide said to order through " + esc(s.dealers_named) + (contacts.length ? "." : "; ask one of those dealers.") : "") + "</p>");
      if (st === "ceased") parts.push('<p class="warn"><strong>UNKNOWN:</strong> the guide says: "' + esc(r.ceased_notice || s.ceased_notice) + '"</p>');
      else if (st === "parked" || st === "moved") {
        var g = goneAddresses(s);
        var lead = st === "parked"
          ? "the website the guide listed for ordering this supplier's ROPS is now a parked domain, so the ordering route the guide gave is gone and contacts on that domain may not work. That alone does not show whether the maker still sells ROPS."
          : "the front page the guide listed for this supplier now goes to a different site, so the ordering route the guide gave may be gone.";
        var ev = [];
        g.forEach(function (c) {
          if (c.detail) ev.push(esc(c.detail));
          if ((c.evidence_urls || []).length) ev.push("Evidence: " + c.evidence_urls.map(function (u) { return link(u, evidenceLabel(u)); }).join(", ") + ".");
        });
        parts.push('<p class="warn"><strong>UNKNOWN:</strong> ' + esc(lead) + (ev.length ? " " + ev.join(" ") : "") + "</p>");
      }
      else if (st === "dead") parts.push('<p class="warn"><strong>UNKNOWN:</strong> every website the guide listed for this supplier failed our link check' + (s.website_checked_at ? " on " + esc(fmtDate(s.website_checked_at)) : "") + ". It may be out of business.</p>");
      else if (st === "check" || st === "not checked") parts.push('<p class="note">Website not confirmed by our link check; details may be out of date.</p>');
      else if (st === "answered") parts.push('<p class="note">A website listed in the guide answered our link check' + (s.website_checked_at ? " on " + esc(fmtDate(s.website_checked_at)) : "") + ". That does not confirm this kit is still sold.</p>");
      (s.context_notes || []).forEach(function (n) {
        if (!n || !n.note) return;
        parts.push('<p class="note" data-context-note="1"><strong>What else we found' + (n.checked_at ? " (" + esc(fmtDate(n.checked_at)) + ")" : "") + ":</strong> " + esc(n.note) +
          ((n.evidence_urls || []).length ? " Evidence: " + n.evidence_urls.map(function (u) { return link(u, evidenceLabel(u)); }).join(", ") + "." : "") + "</p>");
      });
      if (s.gray_market_note) parts.push('<p class="note"><strong>Gray-market tractors:</strong> the guide noted: &ldquo;' + esc(s.gray_market_note) + "&rdquo;</p>");
      if (s.standards_as_stated) parts.push(standardsHtml(s.standards_as_stated));
    }
    if (r.variant_notes) parts.push('<p class="variant"><strong>Guide\'s note on this entry:</strong> ' + esc(r.variant_notes) + "</p>");
    if (r.listed_count > 1) parts.push('<p class="note">Listed ' + esc(r.listed_count) + " times for this model on the guide page. There may be more than one kit (for example foldable and rigid); ask which one fits your tractor.</p>");
    parts.push('<p class="prov">Source: ' + link(r.capture_url, "archived guide page, " + fmtDate(r.capture_date)) + ' · page SHA-256 <code title="' + esc(r.page_sha256) + '">' + esc(String(r.page_sha256).slice(0, 12)) + "…</code></p>");
    parts.push("</li>");
    return parts.join("");
  }

  // Every note the guide put on any entry for this model, at the top of the card, with the entries it was on.
  // A note on one supplier's entry ("This is the utility tractor, not the large two-cylinder 830") can apply to
  // the whole model, and the guide did not say which version the other entries fit.
  function notesFirstHtml(rows) {
    var order = [], by = dict();
    rows.forEach(function (r) {
      var n = String(r.variant_notes || "").trim();
      if (!n) return;
      if (!by[n]) { by[n] = []; order.push(n); }
      if (by[n].indexOf(r.supplier) === -1) by[n].push(r.supplier);
    });
    if (!order.length) return "";
    var partial = rows.some(function (r) { return !String(r.variant_notes || "").trim(); });
    return (
      '<div class="notes-first" data-notes="' + order.length + '"><p><strong>Read this first: the guide\'s notes for this model.</strong> ' +
      "Some notes are choices or instructions. A note that names a version, axle, fenders or another model means this model number can cover more than one tractor, and yours may need a different ROPS or none of these kits.</p><ul>" +
      order.map(function (n) {
        var sups = by[n];
        return "<li>&ldquo;" + esc(n) + "&rdquo; <span class=\"why\">(on the " + esc(sups.join(", ")) + " entr" + (sups.length === 1 ? "y" : "ies") + ")</span></li>";
      }).join("") + "</ul>" +
      (partial ? "<p>The guide put these notes on some entries only. Where a note names a version, the guide did not say which version the other entries fit: ask every supplier which version of this model their kit is for.</p>" : "") +
      "</div>"
    );
  }

  var CHANNELS = {
    "dealers only": "through dealers only",
    "through dealers": "through dealers",
    "through distributors (dealers)": "through distributors (dealers)",
    "direct sales": "directly to customers",
    "direct or through dealers": "directly to customers or through dealers",
  };
  function channelText(c) {
    return has(CHANNELS, c) ? CHANNELS[c] : "not clear from the guide (check)";
  }

  function suggestionButtons(list, label) {
    if (!list || !list.length) return "";
    return (
      '<div class="suggest"><p>' + esc(label) + "</p><ul>" +
      list.map(function (s) {
        return '<li><button type="button" class="chip" data-make="' + esc(s.make_slug) + '" data-model="' + esc(s.model) + '">' + esc(s.model) + "</button>" + (s.why ? ' <span class="why">' + esc(s.why) + "</span>" : "") + "</li>";
      }).join("") + "</ul></div>"
    );
  }

  function removedHtml(removed) {
    if (!removed || !removed.length) return "";
    return (
      '<div class="removed"><p><strong>Listed in an older version of the guide, not in the newest archived copy:</strong></p><ul>' +
      removed.map(function (r) {
        var seen = r.first_seen === r.last_seen ? "in the " + fmtDate(r.first_seen) + " capture" : fmtDate(r.first_seen) + " to " + fmtDate(r.last_seen);
        return "<li>" + esc(r.supplier) + (r.rops_type ? " (" + esc(r.rops_type) + ")" : "") + ", seen " + esc(seen) + " · " + link(r.last_seen_capture_url, "capture") +
          (r.ceased_notice ? '. The guide said: "' + esc(r.ceased_notice) + '"' : "") + "</li>";
      }).join("") + "</ul><p>These are history, not a current listing. The guide dropped them, but that alone does not say whether the supplier still sells a kit for this model. " +
      "Check the rebate program's " + link(FIND_MY_TRACTOR_URL, "Find My Tractor page") + ", call it, or ask a dealer.</p></div>"
    );
  }

  // The rebate program's enroll-first rule. A kit ordered before enrolling and pre-approval can lose a rebate worth
  // hundreds of dollars, so this comes first on every card that names a supplier, ahead of any supplier contact.
  function rebateFirstHtml() {
    return '<span data-rebate="enroll-first"><strong>If you want a rebate, call the National ROPS Rebate Program first</strong> (' +
      '<a class="tel" href="tel:' + HOTLINE_TEL + '">' + HOTLINE + "</a>) and wait for its pre-approval before you order. Its " +
      link(REBATE_RULES_URL, "program page") + " (read " + esc(fmtDate(REBATE_RULES_READ)) + ") says &ldquo;" + esc(REBATE_ENROLL_QUOTE) +
      "&rdquo; and &ldquo;" + esc(REBATE_PREAPPROVAL_QUOTE) + "&rdquo; Once you are pre-approved, it says, you have ten days to order. " +
      "It names rebates for some states only (see the rebate table on this page); in other states you can still enroll and join its waitlist.</span>";
  }

  // "Before you buy" steps for every card that names a supplier: a listed card, or an UNKNOWN card that still shows
  // kits or the rebate program's Find My Tractor suppliers (people phone those next).
  function beforeYouBuyHtml(kind) {
    return '<div class="caveat" data-before-you-buy="' + esc(kind) + '"><p><strong>' +
      (kind === "listed" ? "Before you buy:" : "Before you buy from any supplier named on this card:") + "</strong> " + rebateFirstHtml() + "</p>" +
      "<p>The guide's own advice is to make sure your dealer &ldquo;knows exactly what tractor you have&rdquo;. Give the supplier your tractor's exact version " +
      "(serial number, axle, fenders, seat, platform, loader) and ask about the seat belt. " +
      '<span data-weight="range">Also give its weight as you run it (wheel weights, loaded tires, a loader or other ballast): the guide warned that &ldquo;' +
      esc(WEIGHT_RANGE_QUOTE) + "&rdquo; (" + link(GUIDE_INFO_URL, "the guide's Important information page") + "). The guide published no supplier's weight range, " +
      "so this page cannot tell whether your tractor is inside it; ask the supplier to confirm.</span> " +
      "Fit and installation are for the supplier or dealer to confirm; this page cannot.</p></div>";
  }

  function cardHtml(idx, card) {
    var make = card.make || {};
    var title = esc(make.make_name || "Unknown make") + " · " + esc(card.models ? card.models.join(" / ") : card.typed || "");
    var h = ['<article class="card state-' + (card.state === "listed" ? "listed" : "unknown") + '" data-state="' + esc(card.state) + '" data-reason="' + esc(card.reason) + '">'];
    h.push('<header class="card-head">' + badge(card.state) + "<h3>" + title + "</h3></header>");
    card.warnings.forEach(function (w) { h.push('<p class="warn">' + esc(w) + "</p>"); });
    if (make.make_slug && idx.makeNotes[make.make_slug]) h.push('<p class="warn" data-make-note="1">' + esc(idx.makeNotes[make.make_slug]) + "</p>");
    h.push(modelNotesHtml(idx, make.make_slug, card.key));
    var noContactHotline = false, goneSups = [];
    var fmtUnknown = card.state !== "listed" ? findMyTractorBlock(idx, make.make_slug) : "";
    if (card.state === "listed") {
      var commercial = card.rows.filter(function (r) { return r.supplier_kind !== "plans"; });
      var sups = uniq(commercial.map(function (r) { return r.supplier; }));
      var entries = commercial.reduce(function (a, r) { return a + (parseInt(r.listed_count, 10) || 1); }, 0);
      goneSups = uniq(commercial.filter(function (r) { return isGone(supplierState(idx, r)); }).map(function (r) { return r.supplier; }));
      var liveRows = commercial.filter(function (r) { return !isGone(supplierState(idx, r)); });
      h.push("<p>The Kentucky ROPS Guide's archived copy of " + esc(fmtDate(card.as_of)) + " listed retrofit ROPS for this model from " +
        sups.length + " commercial supplier" + (sups.length === 1 ? "" : "s") + " (" + esc(sups.join(", ")) + ")" +
        (entries > sups.length ? ", in " + entries + " entries (a supplier listed more than once can mean different versions, or a repeated entry)" : "") + "." +
        (goneSups.length ? " For " + goneSups.length + " of them the ordering route the guide gave may be gone (" + esc(goneSups.join(", ")) + "; marked UNKNOWN below)." : "") +
        " That is not proof that a kit fits your tractor or is still sold.</p>");
      h.push(notesFirstHtml(card.rows));
      h.push(caveatsFirstHtml(idx, commercial));
      // "30" and "TO-30" listed separately on one page: the same number with other letters can be another tractor
      var lettered = (card.related || []).filter(function (x) { return x.why === "same number, different letters"; }).map(function (x) { return x.model; });
      if (lettered.length) {
        h.push('<p class="warn" data-same-number="' + esc(lettered.join("|")) + '">The guide also lists ' + esc(lettered.join(", ")) +
          " separately on this page. The same number with different letters can be a different tractor, with a different ROPS: check the badge and serial number on yours, and tell the supplier exactly which one it is.</p>");
      }
      var liveNoContact = liveRows.filter(function (r) { return !hasContact(idx.suppliers[r.supplier_id]); });
      if (liveRows.length && liveNoContact.length === liveRows.length) {
        noContactHotline = true;
        var liveSups = uniq(liveRows.map(function (r) { return r.supplier; }));
        var dealers = uniq(liveRows.map(function (r) { var s = idx.suppliers[r.supplier_id]; return s && s.dealers_named ? r.supplier + " ROPS through " + s.dealers_named : ""; }).filter(Boolean));
        h.push('<p class="warn" data-contact="none"><strong>No way to reach ' + (goneSups.length ? "the remaining " : "the ") + "supplier" + (liveSups.length === 1 ? "" : "s") +
          ' from here:</strong> the guide published no phone, e-mail or working website for ' + esc(liveSups.join(" or ")) + "." +
          (dealers.length ? " It said to order " + esc(dealers.join("; ")) + ". Ask such a dealer, or call the National ROPS Rebate Program first."
            : " Ask an equipment dealer, or call the National ROPS Rebate Program first.") + "</p>");
        h.push(hotlineBlock());
      }
      if (/\s+or\s+|\//i.test(make.make_name || "")) {
        h.push('<p class="note">The guide\'s &ldquo;' + esc(make.make_name) + "&rdquo; page covered more than one badge, and the same model number can mean a different tractor under each. Check the guide's notes and the badge on your tractor.</p>");
      }
      h.push(beforeYouBuyHtml("listed"));
    } else {
      h.push('<p class="reason">' + esc(REASON_TEXT[card.reason] || REASON_TEXT["not-listed"]) + "</p>");
      h.push(notesFirstHtml(card.rows));
      h.push(caveatsFirstHtml(idx, card.rows));
      if (card.rows.length || fmtUnknown) h.push(beforeYouBuyHtml("unknown"));
    }
    if (card.rows.length) h.push('<ul class="kits">' + card.rows.map(function (r) { return kitHtml(idx, r); }).join("") + "</ul>");
    if (card.state !== "listed") h.push(hotlineBlock());
    if (card.state !== "listed") h.push(fmtUnknown);
    else if (noContactHotline || goneSups.length) h.push(findMyTractorBlock(idx, make.make_slug));
    h.push(removedHtml(card.removed));
    (card.otherMakes || []).forEach(function (o) {
      h.push('<div class="suggest" data-other-make="' + esc(o.make_slug) + '"><p>The same model number is also listed on the guide\'s ' + esc(o.make_name) + " page. " + esc(o.note) +
        '</p><ul><li><button type="button" class="chip" data-make="' + esc(o.make_slug) + '" data-model="' + esc(card.typed) + '">' +
        esc(o.make_name) + " " + esc(card.typed) + '</button> <span class="why">listed on the ' + esc(o.make_name) + " page</span></li></ul></div>");
    });
    if (card.suggestions && card.suggestions.length) h.push(suggestionButtons(card.suggestions, "Similar models on this make's page (check yours is really one of these):"));
    if (card.related && card.related.length) h.push(suggestionButtons(card.related, "Related models listed separately (variants can need a different ROPS):"));
    h.push('<p class="asof">From the guide\'s page as archived ' + esc(card.as_of ? fmtDate(card.as_of) : make.capture_date ? fmtDate(make.capture_date) : "on an unknown date") +
      ". That is when the web archive copied the page, not when the guide last checked it: some listings were already years out of date then, so confirm before buying." +
      (make.capture_url ? " " + link(make.capture_url, "Archived make page") + "." : "") + "</p>");
    if (card.state === "listed" && !noContactHotline) h.push(hotlineBlock("Questions, or a rebate (enroll before you order):"));
    h.push("</article>");
    return h.join("");
  }

  function render(idx, result) {
    if (!result) return "";
    if (result.state === "no-data") {
      return '<article class="card state-unknown" data-state="unknown" data-reason="no-data"><header class="card-head">' + badge("unknown") +
        "<h3>No data</h3></header><p>" + esc(result.message) + "</p>" + hotlineBlock() + "</article>";
    }
    if (result.state === "empty") return '<p class="hint">Type a tractor make and model, for example <em>Ford 8N</em> or <em>JD 2040</em>.</p>';
    var parts = [];
    if (result.query && result.query.aliasNote) parts.push('<p class="note" data-alias-note="1">' + esc(result.query.aliasNote) + "</p>");
    if (result.query && result.query.conflict) parts.push('<p class="warn">' + esc(result.query.conflict) + "</p>");
    if (result.state === "need-model") {
      result.makes.forEach(function (b) {
        var name = b.make ? b.make.make_name : "";
        if (!b.models.length) {
          parts.push('<article class="card state-unknown" data-state="unknown" data-reason="make-empty"><header class="card-head">' + badge("unknown") +
            "<h3>" + esc(name) + "</h3></header><p>" + esc(REASON_TEXT["make-empty"]) + "</p>" + hotlineBlock() + "</article>");
        } else {
          var allGone = b.modelCount && b.unknownModels === b.modelCount;
          parts.push('<section class="browse" data-state="browse"><h3>' + esc(name) + ": " + b.models.length + " models listed in the guide</h3>" +
            (b.make && idx.makeNotes[b.make.make_slug] ? '<p class="warn" data-make-note="1">' + esc(idx.makeNotes[b.make.make_slug]) + "</p>" : "") +
            (b.unknownModels ? '<p class="warn" data-unknown-models="' + b.unknownModels + '">' + (allGone ? "For every one of these models" : "For " + b.unknownModels + " of these models") +
              ", no supplier the guide listed can be reached the way the guide said, or it listed only NIOSH plans, so " + (allGone ? "they all read" : "they read") + " UNKNOWN. Call the National ROPS Rebate Program: " +
              '<a class="tel" href="tel:' + HOTLINE_TEL + '">' + HOTLINE + "</a>.</p>" : "") +
            "<p>Pick your exact model:</p><ul>" +
            b.models.map(function (m) { return '<li><button type="button" class="chip" data-make="' + esc(b.make.make_slug) + '" data-model="' + esc(m) + '">' + esc(m) + "</button></li>"; }).join("") +
            "</ul></section>");
        }
      });
      return parts.join("");
    }
    if (result.state === "ask-make") {
      var mt = result.query.modelText;
      parts.push('<section class="pick" data-state="ask-make"><h3>Which make is your tractor?</h3><p>&ldquo;' + esc(result.query.alias) +
        "&rdquo; can mean more than one make, and the same model number can be a different tractor under each. Pick the make on your tractor's badge:</p><ul>" +
        result.choices.map(function (c) { return '<li><button type="button" class="chip" data-make="' + esc(c.make_slug) + '" data-model="' + esc(mt) + '">' + esc(c.make_name) + "</button></li>"; }).join("") +
        result.uncovered.map(function (u) { return '<li><button type="button" class="chip" data-make="" data-model="' + esc(u.alias + " " + mt) + '">' + esc(u.button) + '</button> <span class="why">not covered by the guide</span></li>'; }).join("") +
        "</ul><p class=\"note\">Not sure which make it is? The National ROPS Rebate Program can help: " +
        '<a class="tel" href="tel:' + HOTLINE_TEL + '">' + HOTLINE + "</a>.</p></section>");
      return parts.join("");
    }
    if (result.state === "pick-make") {
      parts.push('<section class="pick" data-state="pick-make"><h3>Which make is your tractor?</h3><p>Model &ldquo;' + esc(result.query.modelText) +
        "&rdquo; appears on these make pages. Pick the make on your tractor; the same number can mean a different tractor on another make.</p><ul>" +
        result.candidates.map(function (c) { return '<li><button type="button" class="chip" data-make="' + esc(c.make_slug) + '" data-model="' + esc(result.query.modelText) + '">' + esc(c.make_name) + "</button></li>"; }).join("") +
        "</ul><p class=\"note\">Not sure which make it is? The National ROPS Rebate Program can help: " +
        '<a class="tel" href="tel:' + HOTLINE_TEL + '">' + HOTLINE + "</a>.</p></section>");
      return parts.join("");
    }
    if (result.state === "unknown") {
      var u = result.uncovered;
      var heading = u ? u.name + (result.query && result.query.modelText ? " · " + result.query.modelText : "") : (result.query ? result.query.text : "");
      parts.push('<article class="card state-unknown" data-state="unknown" data-reason="' + esc(result.reason) + '"><header class="card-head">' + badge("unknown") +
        "<h3>" + esc(heading) + "</h3></header><p class=\"reason\">" + esc(REASON_TEXT[result.reason] || REASON_TEXT["not-listed"]) + "</p>" +
        (u && u.note ? '<p class="note">' + esc(u.note) + "</p>" : "") + hotlineBlock() + "</article>");
      return parts.join("");
    }
    result.cards.forEach(function (c) { parts.push(cardHtml(idx, c)); });
    return parts.join("");
  }

  return {
    HOTLINE: HOTLINE,
    HOTLINE_URL: HOTLINE_URL,
    normText: normText,
    modelKey: modelKey,
    hasProvenance: hasProvenance,
    buildIndex: buildIndex,
    parseQuery: parseQuery,
    lookup: lookup,
    verdictForRows: verdictForRows,
    browseMake: browseMake,
    render: render,
    esc: esc,
    safeUrl: safeUrl,
    fmtDate: fmtDate,
    naturalCompare: naturalCompare,
  };
});
