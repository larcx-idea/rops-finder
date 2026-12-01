# Sources and license notes

## Primary source: the Kentucky ROPS Guide

- Publisher: University of Kentucky, Southeast Center for Agricultural Health and Injury
  Prevention (SCAHIP), Martin-Gatton College of Agriculture, Food and Environment.
  The guide's footer credits CDC/NIOSH Cooperative Agreement 3 U50OH007547-07S1.
- Addresses: `http://rops.ca.uky.edu/` (until 2025), then `rops.mgcafe.uky.edu`.
- Status: by 2026 the address showed only "Under Construction" (Wayback capture of
  2026-03-13, and this project's one live status check, recorded in `data/live_status.json`).
- What we read: Internet Archive (Wayback Machine) captures only, listed by the public CDX
  API and downloaded in raw form (`id_`) at one request every 5 seconds or slower, with
  backoff, and cached so a rebuild does not ask again. `data/captures.csv` lists every
  capture read, with its hash.

### What is republished, and what is not

- **Republished:** facts from each listing (make, model, supplier name, the sales channel
  as a short category, the short per-model variant note, the ROPS type where the old site
  gave it), supplier contact details that the guide published for ordering (company phone
  numbers, role e-mail addresses such as `sales@`, websites), the short phrase naming which
  dealers sell a supplier's ROPS ("dealers such as AGCO, Case, and New Holland"), the
  standards each supplier was said to claim, and the guide's one-sentence notices (a
  supplier stopping ROPS production; Kubota's note on gray-market tractors; Iron Bull's
  warning that it "also makes canopy supports that are not certified ROPS; potential
  customers should be certain to specify the appropriate product", kept in
  `supplier_caveats` and shown on every Iron Bull kit).
- **Not republished:** the guide's longer "Ordering Information" prose, its information
  pages, its site text (navigation, footer, notices), personal names, personal e-mail
  addresses, and phone numbers the guide gave in the same sentence as a person's webmail
  address or an address on a domain other than the supplier's website (a personal line).
  Toll-free numbers are kept as business lines; the one given next to a named person,
  Iron Bull's 800-529-4015, is also published by the rebate program's Find My Tractor page. Every row links to the archived page, where the full text can be
  read. The tests look for the individuals' names by SHA-256 hash
  (`rops_finder/parse.py: PERSON_NAME_SHA256`), so the names are not written into this
  repository either.
- **Test fixtures:** `tests/fixtures/` holds invented skeleton pages written by
  `scripts/make_fixtures.py`, not copies of the guide. Each keeps only the markup the parser
  depends on (tags, class names, field labels and page markers of the guide's two site
  templates; `SOURCES.json` names the capture whose template each imitates) and fills it with
  made-up text. Supplier names and company contacts in them are the same facts `data/`
  already republishes; people in them are fictional, with 555 numbers and e-mail addresses on
  reserved example domains (RFC 2606), so no test names a mailbox a real person could own. A test fails if a
  fixture differs from what the script writes or contains the guide's site text.
- The guide's text remains the University of Kentucky's. This project claims no rights in
  it. We think the factual listings and short notes are fine to share for safety purposes,
  but we will gladly change or remove anything UK SCAHIP asks us to, and we offer the
  dataset and scripts back to them as a way to restore the guide. Open an issue or write to
  the maintainers.

## National ROPS Rebate Program (NRRP)

- https://www.ropsr4u.org/ and https://www.ropsr4u.org/rops-program/, read on 2026-11-30.
- https://www.ropsr4u.org/rops-program/find-my-tractor/, read on 2026-12-01: the suppliers it
  names per tractor brand, copied with their contacts into `data/find_my_tractor.csv` and
  shown on cards as a dated pointer (with the page's own caveat that not every supplier makes
  a ROPS for every model), never as a listing.
- Used for: the hotline number (877) 767-7748, the list of states named in the rebate
  scheme and their terms (`data/rebate_states.csv`), and the rules quoted on the page
  (no homemade or custom-fabricated ROPS, certified kits with seat belts, no rebate for a
  kit bought before enrolling, cabs not eligible, professional installation required in
  Wisconsin and Illinois).
- The enroll-first rule, re-read on https://www.ropsr4u.org/rops-program/ on 2026-12-01 and
  quoted in every card's "Before you buy" box and above the page's rebate table: "ROPS kits
  purchased or installed prior to enrolling in the National ROPS Rebate Program are not
  eligible for a rebate"; farmers must "register for the Program and be pre-approved prior to
  ordering their kits"; once pre-approved they "will have ten days to order"; and "without
  pre-approval from us, your ROPS purchase may not be eligible for a rebate." The same page
  says farmers in states with no program can still register and join a waitlist.
- The program does not publish which states have money available right now, so the page
  never says a rebate is available: it says to call.

## Supplier websites

- `scripts/linkcheck.py` sends HEAD requests to each supplier website the guide listed,
  following redirects itself one hop at a time and never into another site, and one GET for
  the first 64 KB of a page that answers, only to look for domain-parking text. It flags
  sites that no longer resolve, return 404/410, redirect to a different site, or are parked.
  Nothing else is fetched from supplier sites.
- `data/link_evidence.csv` records what we checked by hand, with links:
  - `justtractorparts.com`, the only contact the guide gave for Hercules ROPS: the Wayback
    Machine CDX listing for the address shows the shop page (about 10 KB compressed, selling
    "Hercules ROPS") up to the capture of 2022-10-06, a 1.6 KB domain-parking frameset
    ("Click here to proceed") from 2022-12-08, and 302 redirects to parking subdomains from
    2024. One HEAD request on 2026-12-01 got a 302 to an unrelated site. The National ROPS
    Rebate Program's Find My Tractor page
    (https://www.ropsr4u.org/rops-program/find-my-tractor/, read 2026-12-01) names neither
    Hercules nor Just Tractor Parts, and does not name Saf-T-Cab.
  - NIOSH's CROPS page (404 since it moved): CDC's archived copy at
    https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/default.html.
  - Kubota's gray-market page (404): the Wayback Machine's last good copy, 2017-10-04.
- `tests/fixtures/parked_frameset.html` is a trimmed copy of the 2022-12-08 parking page,
  used to test parking detection.
- `data/supplier_notes.csv` records hand-checked context about a supplier. It is shown as
  context and never changes a verdict. So far it has one row, for Hercules: the guide called
  Hercules an Australian company; the Hercules ROPS website herculesrops.com (not listed in
  the guide) redirected from the capture of 2021-12-06 to the ROPS page of SOTA Tractors
  (Australia), and that page's capture of 2025-07-11 calls SOTA "the Australasian
  Distributor for Hercules Rollover Protective Structures". So the evidence shows the US
  distributor is gone, not that Hercules is; whether anyone sells Hercules ROPS in the US
  is unknown, and Hercules-only models still read UNKNOWN.

## NIOSH CROPS conditions

- CDC's archived copy of NIOSH's CROPS page,
  https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/default.html (last reviewed
  12 May 2022, read 2026-12-01). The NIOSH-plans card repeats its conditions: welded parts
  by a professional welder; some parts from a facility that can bend 0.5-inch A572 Grade 50
  plate; build exactly to the plans with no changes; tested to SAE J2194 but not to ISO 5700,
  which replaced it in 2016; no guarantee of any kind; and any user of the designs agrees to
  indemnify and hold harmless the United States government from claims arising from their
  use. Because the page names ISO 5700, the card also repeats the guide's warning that ISO 5700
  does not require seat belts.

## NIOSH CROPS crossover tables and testing reports (models and weights as NIOSH prints them)

- Each CROPS design has a one-page crossover table on CDC's archived CROPS page, fetched as
  PDFs on 2026-12-01 and read with `pdftotext` (column positions checked):
  - Ford 8N series: https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/pdfs/ford-8n/Ford-8N-Crossover-models-508.pdf
    (2N, 8N, 9N, NAA; maximum GVW 4,649 lb)
  - Ford 3000 series: https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/pdfs/ford-3000/Ford-3000-Crossover-models-508.pdf
    (2000 and 3000 for 1965-1975, 3600, 3610; maximum GVW 5,077 lb)
  - Ford 4000 series: https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/pdfs/ford-4000/Ford-4000-Crossover-models-508.pdf
    (4000, 4100, 4110, 4600, 4610, 4100 O, 4110 LCG, 4140 SU, 420 T, 4400 T, 4410 T,
    4410 WOODS; maximum GVW 5,750 lb)
  - Massey Ferguson 135 series: https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/pdfs/mf-135/MF-135-Crossover-models-508.pdf
    (135, 130, 150, 230, 235, 240, 245; maximum GVW 5,526 lb)
- Each table opens: "The table below shows the crossover tractor models that the [design]
  CROPS will fit. The maximum gross vehicle weight (GVW) of the tractor is also shown." It
  lists operating and ballasted weights per model, a "MAX GVW (lbs)" figure for the design, a
  "Tractor tested" note on one row, and a "Test Weight" for the design that is above its MAX
  GVW (8N series 4,718 lb, Ford 3000 series 7,000 lb, Ford 4000 series 8,400 lb, Massey
  Ferguson 135 series 6,000 lb). The tables do not say what MAX GVW means for a heavier
  tractor, and neither do the testing reports, so the card quotes the sentence, shows both
  figures, says NIOSH does not state whether a heavier tractor is covered, and says to ask
  NIOSH or the rebate program. It never calls MAX GVW a fit limit.
- NIOSH's 2021 testing reports (linked from the same CROPS page, fetched as PDFs on
  2026-12-01 and read with `pdftotext`) give the Test Weight as the "Reference Mass (mt)" of
  the tractor each design was tested on to SAE J2194 in 2008, and list "Extension to Other
  Machines":
  - Ford 8N series: https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/pdfs/ford-8n/Ford_8N_Testing_Report_March-11-2021-508.pdf
    (chassis Ford 8N, 4718 lbs; extension Ford 2N, Ford 9N; the table's NAA is not named)
  - Ford 3000 series: https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/pdfs/ford-3000/Ford_3000_Testing_Report_March-11-2021-508.pdf
    (chassis Ford 3000, 7000 lbs; extension Ford 2000, 3600, 3610)
  - Ford 4000 series: https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/pdfs/ford-4000/Ford_4000_Testing_Report_March-11-2021-508.pdf
    (chassis Ford 4600, 8400 lbs; extension names every model in the 4000-series table)
  - Massey Ferguson 135 series: https://archive.cdc.gov/www_cdc_gov/niosh/topics/aginjury/crops/pdfs/mf-135/MF_135_Testing_Report_March-11-2021-508.pdf
    (chassis Massey Ferguson 135, 6000 lbs; extension MF 130, 150, 230, 235, 240, 245)
- Every table row is copied into `data/niosh_crossover.csv` with its design's MAX GVW, Test
  Weight, test tractor and testing report, and `in_test_report` (whether the report names
  the model as the test chassis or under "Extension to Other Machines"). Each row is shown
  next to the guide's NIOSH entry for that model, or the table the guide pointed to. The
  reports also print NIOSH's information line, 1-800-CDC-INFO (1-800-232-4636), which the
  card gives for questions. These are US federal government works.

## Tractor model history (model notes)

- `model_notes` in `data/aliases.json` (shown as a warning on that model's card) cite:
  TractorData's four-cylinder Ford 2000 page
  (https://www.tractordata.com/farm-tractors/000/2/5/255-ford-2000.html, "entirely different
  than the later three-cylinder 2000 which replaced it") and three-cylinder Ford 2000 page
  (https://www.tractordata.com/farm-tractors/005/1/5/5150-ford-2000.html), TractorData's
  four-cylinder Ford 4000 page (https://www.tractordata.com/farm-tractors/000/2/6/262-ford-4000.html,
  2.8 L four-cylinder engine, 1962-1965) and three-cylinder Ford 4000 page
  (https://www.tractordata.com/farm-tractors/003/7/7/3771-ford-4000.html, "The three-cylinder
  Ford 4000 series tractors, which debuted in 1965, were entirely different from the old
  801-based 4000 tractor"), and NIOSH's crossover tables above,
  all read on 2026-12-01. TractorData is a hobbyist reference, not an official source; the
  notes only ever add a caution.

## OSHA sections cited by suppliers

- 29 CFR 1928.51 on Cornell LII, https://www.law.cornell.edu/cfr/text/29/1928.51 (read
  2026-12-01): paragraph (c) is "Labeling" (what the ROPS label must state); (b)(1) points to
  the test and performance requirements in 1928.52, 1928.53 or 1926.1002. The page adds that
  gloss when a supplier is said to comply with "1928.51(c)" or "1928.52".

## License of this repository

- Code, page and scripts: MIT (see `LICENSE`).
- Data in `data/`: compiled from the sources above. Our own compilation work (parsing,
  normalisation, provenance fields) is offered under the same MIT terms; the underlying
  facts and any quoted text belong to their publishers as described above, and the MIT
  license does not cover them.
