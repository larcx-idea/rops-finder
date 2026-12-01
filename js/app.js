/* ROPS Finder page glue. All lookup logic lives in js/lookup.js.
 * No network requests, no cookies, no storage: the query lives only in the URL hash. */
(function () {
  "use strict";
  var L = window.RopsLookup;
  var data = window.ROPS_DATA;
  var idx = L.buildIndex(data);

  var form = document.getElementById("search");
  var q = document.getElementById("q");
  var makeSel = document.getElementById("make");
  var out = document.getElementById("result");

  function text(id, value) {
    var el = document.getElementById(id);
    if (el) el.textContent = value;
  }

  function noKitsLabel(m) {
    if (m.status === "no capture" || m.status === "no complete capture") return " (no archived copy: unknown)";
    if (m.status === "check-empty") return " (newest copy empty, reason unclear: unknown)";
    return " (no kits listed)";
  }

  function populate() {
    if (idx.error) {
      out.innerHTML = L.render(idx, { state: "no-data", message: idx.error });
      return;
    }
    var makes = data.makes.slice().sort(function (a, b) { return a.make_name.localeCompare(b.make_name); });
    makes.forEach(function (m) {
      var o = document.createElement("option");
      o.value = m.make_slug;
      o.textContent = m.make_name + (m.row_count ? "" : noKitsLabel(m));
      makeSel.appendChild(o);
    });
    var d = data.dataset || {};
    var dates = d.capture_dates || [];
    var asOf = dates.length ? L.fmtDate(dates[dates.length - 1]) : "an unknown date";
    var oldest = dates.length ? L.fmtDate(dates[0]) : "";
    text("asof", dates.length > 1 ? oldest + " to " + asOf : asOf);
    text("asof2", asOf);
    var c = d.counts || {};
    text("count-models", String(c.models || 0));
    text("count-makes", String(c.makes_with_listings || 0) + " of " + String(c.makes || 0));
    text("count-suppliers", String(c.commercial_suppliers_with_listings != null ? c.commercial_suppliers_with_listings : (c.suppliers || 0)));
    text("built", d.built_at ? L.fmtDate(d.built_at) : "unknown");
    if (idx.invalidRows) {
      var w = document.getElementById("invalid");
      if (w) {
        w.hidden = false;
        w.textContent = idx.invalidRows + " row(s) in the data file had no archive provenance and are not shown.";
      }
    }
    var makeList = document.getElementById("make-list");
    if (makeList) {
      makeList.innerHTML = makes.map(function (m) {
        var b = m.row_count ? L.browseMake(idx, m.make_slug) : null;
        // the same counts as the make's browse list (model buttons, and how many of them open UNKNOWN), so they add up
        var gone = b && b.modelCount && b.unknownModels === b.modelCount ? ", all UNKNOWN now (ordering route may be gone)" :
          b && b.unknownModels ? ", " + b.unknownModels + " UNKNOWN now" : "";
        var n = b ? b.modelCount : 0;
        return '<li><button type="button" class="chip" data-make="' + L.esc(m.make_slug) + '" data-model="">' +
          L.esc(m.make_name) + "</button> <span class=\"why\">" + (m.row_count ? n + (n === 1 ? " model" : " models") + L.esc(gone) : L.esc(noKitsLabel(m).replace(/^ \(|\)$/g, ""))) + "</span></li>";
      }).join("");
    }
    renderRebates();
    renderLive();
  }

  function renderRebates() {
    var tb = document.getElementById("rebate-rows");
    if (!tb) return;
    var rows = data.rebate_states || [];
    if (!rows.length) {
      tb.innerHTML = '<tr><td colspan="3">No rebate table in this data file. Call ' + L.esc(L.HOTLINE) + ".</td></tr>";
      return;
    }
    tb.innerHTML = rows.map(function (r) {
      return "<tr><th scope=\"row\">" + L.esc(r.state_name) + "</th><td>" + L.esc(r.rebate_terms_as_published) + "</td><td>" + L.esc(r.funding_now) + "</td></tr>";
    }).join("");
    text("rebate-checked", rows[0].checked_on ? L.fmtDate(rows[0].checked_on) : "unknown");
  }

  function renderLive() {
    var ls = (data.dataset || {}).live_status_check || {};
    var el = document.getElementById("live");
    if (!el) return;
    if (!ls.checked_at) { el.textContent = "not checked in this build"; return; }
    el.textContent = L.fmtDate(ls.checked_at) + ": " + (ls.under_construction ? "the guide's address showed only “Under Construction”" :
      ls.http_status ? "HTTP " + ls.http_status : "no answer (" + (ls.error || "error") + ")");
  }

  function run(updateHash) {
    var res = L.lookup(idx, q.value, makeSel.value);
    out.innerHTML = L.render(idx, res);
    if (updateHash) {
      var h = [];
      if (makeSel.value) h.push("make=" + encodeURIComponent(makeSel.value));
      if (q.value.trim()) h.push("q=" + encodeURIComponent(q.value.trim()));
      try { history.replaceState(null, "", h.length ? "#" + h.join("&") : location.pathname + location.search); } catch (e) { /* file:// */ }
    }
  }

  function fromHash() {
    var params = {};
    String(location.hash || "").replace(/^#/, "").split("&").forEach(function (kv) {
      var i = kv.indexOf("=");
      if (i > 0) {
        try { params[kv.slice(0, i)] = decodeURIComponent(kv.slice(i + 1)); } catch (e) { /* ignore bad escapes */ }
      }
    });
    if (params.make && idx.makes && idx.makes[params.make]) makeSel.value = params.make;
    if (params.q) q.value = params.q.slice(0, 200);
    if (params.make || params.q) run(false);
  }

  form.addEventListener("submit", function (e) { e.preventDefault(); run(true); });
  makeSel.addEventListener("change", function () { if (makeSel.value || q.value.trim()) run(true); });
  document.addEventListener("click", function (e) {
    var b = e.target.closest ? e.target.closest("button.chip") : null;
    if (!b) return;
    makeSel.value = b.getAttribute("data-make") || "";
    q.value = b.getAttribute("data-model") || "";
    run(true);
    out.scrollIntoView({ behavior: "smooth", block: "start" });
  });
  window.addEventListener("hashchange", fromHash);

  populate();
  fromHash();
})();
