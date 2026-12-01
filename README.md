# ROPS Finder

Type a tractor make and model to see which retrofit rollover protective structures (ROPS)
the Kentucky ROPS Guide listed for it, who sold them and through which channel. In the
guide's words, its suppliers "self-certify" their ROPS as meeting national or international
ROPS standards; it also notes that OSHA does not certify ROPS. The guide went offline in
2026; this repository rebuilds its listings from Internet Archive captures, and every row
links to the capture it came from.

A model with no listing reads **UNKNOWN: call the National ROPS Rebate Program,
(877) 767-7748**. It never reads "no kit exists".

**Page:** https://larcx-idea.github.io/rops-finder/ (served by GitHub Pages from this
repository; the address works once the repository's Settings > Pages > Source is set to
"GitHub Actions" and the Pages workflow has run), or open `index.html` from a download: it
works offline with no server.
**Data:** [`data/rops.csv`](data/rops.csv), [`data/rops.json`](data/rops.json),
[schema](docs/SCHEMA.md), [what changed in the guide over time](data/CHANGES.md).

> Listings come from the newest complete archived copy of each guide page (13 Aug 2025). That
> is when the web archive copied the page, not when the guide last checked it: the guide's
> content may be years older. In Aug 2025 it still named, as Hercules' primary US distributor
> and the only Hercules contact, a shop whose website had been a parked domain since Dec 2022. Listings can be wrong or out of
> date. Confirm the exact tractor version with the supplier before buying. This is a finder,
> not engineering advice: fit, mounting and installation must be confirmed by the ROPS
> supplier or an equipment dealer.

## The problem, and who this is for

The National ROPS Rebate Program calls tractor rollovers the leading cause of injury and
death on farms ([ropsr4u.org](https://www.ropsr4u.org/)) and says nearly 50% of tractors
still operating have no rollover protection
([ropsr4u.org/rops-program](https://www.ropsr4u.org/rops-program/)). Retrofit kits exist
for many older tractors, and the main public reference for whether one was made for *your*
make and model was the Kentucky ROPS Guide from the University of Kentucky's
Southeast Center for Agricultural Health and Injury Prevention
([archived Ford/New Holland page, Aug 2025](https://web.archive.org/web/20250813021021/https://rops.ca.uky.edu/rops/ford-new-holland)).
That address now shows only "Under Construction"
([archived capture, Mar 2026](https://web.archive.org/web/20260313134331/http://rops.ca.uky.edu/)).
The rebate program's own "Find My Tractor" page lists suppliers by brand only and sends
people to its hotline for model-level answers
([ropsr4u.org/rops-program/find-my-tractor](https://www.ropsr4u.org/rops-program/find-my-tractor/)),
and its rebates are named for only eight states.

It is for:

- small, part-time and older farmers and hobby-farm owners with pre-1985 tractors,
  especially in the states with no rebate program, who first need to know whether a kit
  was ever listed for their tractor;
- National ROPS Rebate Program staff, state agricultural-safety centers and extension
  safety educators, who answer "is there a ROPS for my tractor?" calls;
- equipment dealers looking up which supplier to order from;
- University of Kentucky SCAHIP, as a restore kit: the scripts and data are offered back
  to them, not as a rival.

## What it does, in 60 seconds

1. Open the page and type `Ford 8N`. You get a blue **Listed in the guide** card: the
   guide listed BARE-Co, Hercules and Saf-T-Cab kits for the 8N (plus a pointer to NIOSH
   design plans, shown as "not a commercial kit"), with how each was sold, the contacts
   the guide published, the guide's variant note, and a link to the archived page. Above the
   kits, **Before you buy** starts with the rebate program's own rule: if you want a rebate,
   enroll and wait for pre-approval before you order, because it says "ROPS kits purchased or
   installed prior to enrolling in the National ROPS Rebate Program are not eligible for a
   rebate" ([ropsr4u.org/rops-program](https://www.ropsr4u.org/rops-program/), read 1 Dec 2026).
   The NIOSH entry quotes NIOSH's crossover table for its 8N-series design (it lists the 2N,
   8N, 9N and NAA, and "The maximum gross vehicle weight (GVW) of the tractor is also shown":
   4,649 lb) and the table's Test Weight of 4,718 lb, which NIOSH's 2021 testing report gives
   as the reference mass of the Ford 8N it tested the design on. NIOSH does not state whether a
   tractor heavier than MAX GVW is covered, so the card says that and to ask NIOSH or the
   rebate program, rather than calling either number a limit. The
   Hercules entry is marked UNKNOWN: the only contact the guide gave for it, Just Tractor
   Parts, has been a parked domain since Dec 2022, so that address is shown as text, not a
   link, next to an archived copy of the old shop and the archive evidence. Every card says
   when the page was archived, that this is not when the guide last checked it, and to
   confirm before buying; every card that names a supplier also repeats the guide's advice to
   make sure the dealer "knows exactly what tractor you have".
2. Type `Satoh S650G` (or `Farmall 350`). **UNKNOWN**: the guide listed only Hercules, and
   the only way it gave to order Hercules ROPS, its US distributor Just Tractor Parts, is
   gone. The card keeps the two apart: the guide called Hercules an Australian company, and
   the Hercules ROPS website has pointed since Dec 2021 to an Australian dealer that called
   itself the Australasian distributor in 2025, so who sells Hercules ROPS in the US now (if
   anyone) is unknown. The same goes for all 277 models where Hercules is the only
   commercial supplier listed, including every listed Hinomoto, Iseki, Mitsubishi, Satoh,
   Shibaura, Suzue and Zen-Noh model. Where the rebate program's Find My Tractor page names
   suppliers for the brand (Ford, International/Farmall, John Deere, Kubota, Massey Ferguson,
   Oliver, Yanmar), the card lists them, dated, as a pointer and not as a listing.
3. Type `Allis-Chalmers 185`. You get an amber **UNKNOWN** card: the newest archived guide
   lists no kits for Allis-Chalmers. It shows the hotline, and as history only, that a 2019
   capture listed Laurin kits with the guide's notice that Laurin would stop making ROPS
   in 2019.
4. Type `8N` with no make. You are asked which make your tractor is; a bare number never
   gives a listing, because the same number means different tractors under different makes.
   Type `Massey 30`: you are asked whether it is a Massey Ferguson or a Massey-Harris, because
   "Massey" alone can mean either and the guide never covered Massey-Harris (built before
   1958). `Massey-Harris 30` and `MH 30` read UNKNOWN; `Massey Ferguson 30` lists. `Massey`,
   `McCormick` or `McCormick W6` also asks which make before showing any model list or card
   (old McCormick-Deering tractors were International Harvester's; the McCormick tractors built
   from about 2000 were not covered).
5. Type `Ford 6610S`. **UNKNOWN** as typed, with a button for `6610`, whose guide note says
   the 6610 came in 6610S and other versions: a variant is never silently matched to its base model.
   `Ferguson 35` lists the guide's "35" row and offers `TO-35`, which the guide listed
   separately; `Yanmar 2000` reads UNKNOWN and offers `YM2000`.
6. Type `Ford 5640` or `Zetor 4340`. Listed, but the guide published no phone, e-mail or
   website for the only supplier left, so the card says so and puts the rebate hotline first.
   For Saf-T-Cab it also repeats which dealers the guide said to order through (AGCO, Case
   and New Holland dealers). Kubota-only models (`Kubota B5200`) read the same way: the only
   Kubota web address the guide gave, a gray-market page, now returns 404, so the card repeats
   the guide's "authorized Kubota dealers" and puts the hotline first.
7. Type `Oliver 1550`. Listed, with Iron Bull as the only supplier, and above the kit is the
   guide's warning that Iron Bull "also makes canopy supports that are not certified ROPS;
   potential customers should be certain to specify the appropriate product". Every card with
   an Iron Bull kit shows it, and so does the Find My Tractor block wherever it names Iron Bull.
8. Type `John Deere 830`. Listed, and the first thing under the summary is the guide's note
   "This is the utility tractor, not the large two-cylnder 830" (the guide's spelling). The
   guide put it on the John Deere entry only, so the card says it did not state which 830
   the Iron Bull entry fits. Every note on any entry for a model is raised to the top this way.
9. Type `Ford 2000`. Above the kits: Ford used the 2000 number for a four-cylinder tractor
   from 1962 and a different three-cylinder one from 1965, and NIOSH's CROPS table covers
   only the 1965-1975 2000 (sources linked). `Ferguson 30` lists the guide's "30" row but
   first says the guide also lists TEA 30 and TO-30 separately.
10. Pick a make with an empty model box to browse every model the guide listed for it. The
   list says how many of those model buttons now open an UNKNOWN card (for Satoh, all of
   them; for Yanmar, 32 of 149), and the makes list gives the same two numbers.

The page also shows a dated table of the states named in the rebate program's rebate
scheme. Funding status there is always "unknown: call", because the program does not
publish whether money is available right now.

## Run it

Use the page: open `index.html` in a browser. No install, no server, no network needed.

Rebuild the data from the archive (Python 3.12; the first three scripts use the standard
library only, `validate.py` needs `jsonschema`):

```sh
python scripts/fetch.py --live-check   # Wayback CDX + captures into ./cache, about 20 min at 5 s per request
python scripts/parse.py                # cache -> data/ (rops.csv, rops.json, rops-data.js, CHANGES.md ...)
python scripts/linkcheck.py            # check supplier websites -> data/links.csv, then rebuild data/
python -m pip install jsonschema       # needed by the next line only
python scripts/validate.py             # schema + cross-file checks; fails loudly without jsonschema
```

Run the tests:

```sh
python -m pip install pytest jsonschema
python scripts/validate.py
python -m pytest -q                    # parser (invented skeleton pages), build, fetch politeness, dataset
python scripts/make_fixtures.py --check  # the test fixtures are exactly the invented skeletons (pytest runs this too)
node --test 'tests/js/*.test.js'       # Node 22: lookup logic, aliases, every UNKNOWN path, no green;
                                       # plus headless-Chrome page checks when Chrome is installed
```

How the archive is used:

- `fetch.py` lists captures with the Internet Archive's CDX API and downloads raw captures
  one request every 5 seconds (configurable, minimum 3), backing off on errors, and caches
  everything so a rebuild asks for nothing twice. The live guide gets exactly one status
  request (`--live-check`), with no redirects followed and no retries.
- For each make page it takes **the newest capture that is a complete page** (footer and
  closing tag present). It does **not** take the capture with the most rows. Older captures
  list kits the guide later removed (Laurin rows from 2019, for example), and resurrecting
  those would show a discontinued kit as current. Rows that older captures had and the
  chosen one does not go to `data/removed.csv` and `data/CHANGES.md`, and the page shows
  them only as history under an UNKNOWN card. If the newest complete copy shows no rows
  and does not say "No Results Found", the make reads UNKNOWN rather than falling back to
  older rows.
- Truncated captures, "Under Construction" pages, error pages and cached files whose hash
  no longer matches are never used. `data/captures.csv` lists every capture read and why
  it was or was not used.
- `linkcheck.py` follows redirects itself, one hop at a time, and never into another site.
  A front page that now redirects to a different site reads `moved`; a parking address
  (`ww25.example.com/?subid1=...`) or a page with domain-parking text ("Click here to
  proceed", "this domain is for sale", parking-service markup, checked with one GET of the
  first 64 KB) reads `parked`. Both make the supplier UNKNOWN. A domain can be parked in ways
  a live check cannot see, so `data/link_evidence.csv` records hand-checked web-archive
  evidence per address (today: the Hercules distributor's parked domain, and archived copies
  for the NIOSH and Kubota pages that were moved or removed). That file can only make a
  supplier read less certain: its `result` can be `parked`, `moved` or `dead`, never `answered`.
- More hand-made files add context and limits and never turn UNKNOWN into a listing:
  `data/supplier_notes.csv` (hand-checked facts about a supplier, each with archive evidence;
  so far, what we found about Hercules itself), `data/find_my_tractor.csv` (a dated copy of
  the suppliers the rebate program's Find My Tractor page named per brand),
  `data/niosh_crossover.csv` (NIOSH's crossover table for each CROPS design: models, years,
  the operating, ballasted, MAX GVW and Test Weight figures it prints, and whether the design's
  2021 testing report names the model, copied from the four tables and four testing reports
  on CDC's archived CROPS page) and
  `model_notes` in `data/aliases.json` (a sourced note for a model number that named two
  different tractors; so far Ford 2000 and 4000).

## The data

`data/rops.csv` has one row per distinct listing: identical entries on a guide page are
merged into one row and counted in `listed_count`, so its 1,203 rows hold 1,246 listings,
covering 872 models across 18 of the guide's 30 make pages. Eight commercial suppliers have
listings, plus the guide's NIOSH design-plan entries; the guide's supplier list also names
Case IH, which has no listings. Each row carries `capture_url`, `capture_date`,
`page_sha256` and `retrieved_at`. If you open the CSV in Excel, import `row_id` as text: six
ids look like numbers (for example `89e588316065`) and Excel would change them. Columns, statuses
and checks are in [docs/SCHEMA.md](docs/SCHEMA.md); sources and license notes are in
[docs/SOURCES.md](docs/SOURCES.md).

What is republished: make, model, supplier, sales channel (as a short category), the
guide's short per-model variant notes, the company contacts the guide published for
ordering, the short phrase naming which dealers sell a supplier's ROPS (for example
"dealers such as AGCO, Case, and New Holland"), and the guide's own sentence when it warned
that a supplier also sells something that is not a ROPS (Iron Bull's canopy supports). Not
republished: the guide's longer ordering prose, its site text, any personal names or
personal e-mail addresses, and phone numbers the guide gave in the same sentence as a
person's webmail address or an address on a domain other than the supplier's website (a
personal line). Toll-free numbers are kept as business lines even when a person is named
next to them; the one this affects, Iron Bull's 800-529-4015, is also published by the
rebate program's Find My Tractor page. The archived page behind
each row has the full text. The parser tests run on invented skeleton pages
(`tests/fixtures/`, written by `scripts/make_fixtures.py`) that keep the markup and class
names of the guide's two site templates with made-up text; they are not copies of the guide.

## Safety

- Every card that names a supplier (a listed card, or an UNKNOWN card that still shows kits or
  the rebate program's Find My Tractor suppliers) has a "Before you buy" box above the kits and
  supplier contacts. It starts with the rebate program's rule: to get a rebate, enroll and wait
  for pre-approval before ordering. The program's page says "ROPS kits purchased or installed
  prior to enrolling in the National ROPS Rebate Program are not eligible for a rebate" and
  "without pre-approval from us, your ROPS purchase may not be eligible for a rebate"; once
  pre-approved, a farmer has ten days to order
  ([ropsr4u.org/rops-program](https://www.ropsr4u.org/rops-program/), read 1 Dec 2026). The page's
  rebate section says the same above the state table.
- The same box asks for the tractor's weight as it is run (wheel weights, loaded tires,
  loader) and quotes the guide's warning that each ROPS is designed for a certain tractor
  weight range, because no supplier's range is in the data. Where a supplier cites ISO 5700,
  and on every NIOSH entry (whose designs were not tested to ISO 5700), the card adds the
  guide's warning that ISO 5700 does not require seat belts and that a belt not attached to a
  suspended seat would not meet OSHA requirements.

- A finder only. It shows which commercial kits the guide listed (in the guide's words, its
  suppliers "self-certify" them to national or international standards). It never shows
  a ROPS design, drawing or dimension and never suggests a homemade or modified ROPS (the
  rebate program does not accept custom-fabricated or homemade ROPS).
- The guide's "NIOSH Design Plans" rows are shown as a pointer, not a kit, with NIOSH's own
  conditions from CDC's archived CROPS page (last reviewed 12 May 2022): all welded parts
  must be welded by a professional welder, some parts need a facility that can bend 0.5-inch
  A572 Grade 50 plate, the plans must be followed with no changes, NIOSH offers no guarantee,
  users of the plans agree to indemnify and hold harmless the US government,
  and the designs were tested to SAE J2194 but not to ISO 5700, which replaced it in 2016.
  Each entry also shows what NIOSH's crossover table for that design says, in NIOSH's terms.
  Each table says it "shows the crossover tractor models that the ... CROPS will fit" and
  "The maximum gross vehicle weight (GVW) of the tractor is also shown." It also prints a Test
  Weight above that MAX GVW, which NIOSH's 2021 testing report for the design gives as the
  reference mass of the tractor it was tested on (8N series: MAX GVW 4,649 lb, Test Weight
  4,718 lb on a Ford 8N; Ford 3000 series: 5,077 and 7,000 lb on a Ford 3000; Ford 4000 series:
  5,750 and 8,400 lb on a Ford 4600; Massey Ferguson 135 series: 5,526 and 6,000 lb on an
  MF 135). NIOSH does not state whether a tractor heavier than MAX GVW is covered, so the card
  calls neither figure a limit: it says NIOSH does not state it, and to give NIOSH or the rebate
  program the tractor's weight as it is run and ask. Each NIOSH entry shows its model's row of
  the table (years, operating and ballasted weight) with links to the table and the testing
  report, or says the table does not list the model as the guide wrote it (the guide's
  `4100 LCG` and `420`, for example). The Ford NAA entry adds that the 8N testing report names
  only the 2N and 9N under "Extension to Other Machines", not the NAA the table lists.
  The card says a ROPS is a life-safety structure whose building and fitting is work for a
  professional welder and fabricator, and to ask the rebate program whether a CROPS
  qualifies. Not engineering advice.
- The guide warned that Iron Bull "also makes canopy supports that are not certified ROPS;
  potential customers should be certain to specify the appropriate product". That sentence is
  shown above the kits on every card with an Iron Bull kit (79 models, for 22 of them the only
  reachable supplier, including every Oliver), on the kit itself, and wherever the Find My
  Tractor block names Iron Bull, with the advice to have the supplier confirm that what it
  sends is a certified ROPS, not a canopy support.
- Fit and mounting go to the supplier or dealer. Every note the guide put on any entry for a
  model (axle, fenders, orchard or industrial versions, "not the two-cylinder 830") is shown
  at the top of the card, above every kit, with the entries it was on.
- These all read **UNKNOWN** with the hotline, never "none": a model not listed, a make with
  no listings, a make page with no complete archived copy, a supplier the guide says
  stopped, a supplier whose website is now a parked domain or whose front page goes to a
  different site, a supplier whose every website fails the link check, NIOSH plans only, a
  row without provenance, and a data file that failed to load.
- A parked, moved or dead supplier address is never a clickable link; an archived copy is
  linked instead, labelled as archived.
- There is no green state anywhere on the page. "Listed in the guide" is blue and always
  says it is not proof that a kit fits or is still sold.

Outputs that could reassure someone, and what keeps each honest (each has a test):

| Output | Inputs that could make it wrong | What happens instead |
|---|---|---|
| "Listed in the guide" card | partial number (`Ford 8`), variant (`6610S`), extra words (`8N loader`), bare number with no make, a different make typed than picked | only an exact model on a recognised make lists; the rest read UNKNOWN or ask for the make, with suggestion buttons |
| "Listed in the guide" card | a make word that can also mean a make the guide did not cover (`Massey 30`: Massey-Harris; `McCormick W6`; `Massey` or `McCormick` alone) | never a card or model list on its own: the page asks which make; the uncovered make reads UNKNOWN, and every Massey Ferguson card says Massey-Harris was not covered |
| "Listed in the guide" card | a note on one supplier's entry that names a different version (`John Deere 830`, `Case 885`) | every note on any entry is shown above every kit, with which entries it was on and that the guide did not say which version the others fit |
| Suggestion buttons | a longer number read as a version (`Ford 960` offering 9600, `JD 40` offering 4020, `Farmall H` offering Hydro 70) | suggestions only extend a number with letters, a letter series with a number, or whole words; never digits onto a number or letters onto a word |
| "Listed in the guide" card | supplier the guide says stopped; supplier whose site is now parked or goes to another site (Hercules); supplier whose every site is dead; NIOSH plans only | UNKNOWN with the hotline; the dead address is not linked, and every contact published with it is marked "may no longer work" |
| "Listed in the guide" card | the only supplier left has no published contact (Saf-T-Cab, Zetor North America), or its only published web page is gone (Kubota's gray-market page) | stays listed, says so, names the dealers the guide said to use, and puts the hotline first |
| "Listed in the guide" card | the supplier also sells a look-alike product that is not a ROPS (Iron Bull canopy supports) | the guide's warning is shown above the kits, on the kit and in the Find My Tractor block |
| "Listed in the guide" card | one model number that named two tractors (Ford 2000 and 4000 before and after 1965); a bare number with a lettered sibling (`Ferguson 30` and `TO-30`) | a sourced model note, or a "the guide also lists TO-30 separately" warning, above the kits |
| NIOSH CROPS pointer | a model or year outside NIOSH's crossover table; a tractor heavier than MAX GVW; a model the table lists but the testing report does not name (NAA) | the table row and NIOSH's own sentence, MAX GVW and the Test Weight with the testing report, "NIOSH does not state whether a tractor heavier than the MAX GVW figure is covered" and to ask; or "the table does not list this model as the guide wrote it"; the NAA gap is stated |
| "Before you buy" | a farmer in a rebate state orders from a listed or Find My Tractor supplier before enrolling | every card that names a supplier says first to enroll and wait for pre-approval, quoting the program, above the kits and contacts |
| Browse list and makes list | three spellings of one model (`YM1500-1500D`, `YM1500/1500D`) counted once in the UNKNOWN count but three times in the header | both counts are over the model buttons, each judged as a click on it, so they add up (Yanmar: 32 of 149) |
| "Listed in the guide" card | the date read as "valid then" | "archived 13 Aug 2025 ... not when the guide last checked it ... confirm before buying" |
| "Listed in the guide" card | stale or partial archived page; row without archive provenance; missing data file | every card is dated; old or partial pages add a warning; rows without provenance are hidden; no data reads UNKNOWN |
| Current listings for a make | an older capture with more rows (kits later removed); a truncated or "Under Construction" capture; a changed cache file | the newest complete capture wins; removed kits show only as history; bad captures are never used |
| Rebate table | the program's funding changes | "Funding now" is always "unknown: call" (the schema enforces it) |
| Website "answered" | a parked domain, or a redirect to an unrelated site | redirects are checked hop by hop and parking pages are detected (`parked`/`moved`, both UNKNOWN); hand-checked archive evidence overrides the live check; "answered" still says it "does not confirm this kit is still sold" |
| `validate.py` "OK" | a fetch that got nothing | fails when there are no rows |

## Limitations (honest)

- **No supplier weight ranges.** The guide warned that "Each ROPS is designed for a certain
  tractor weight range" ([Important information page, archived 13 Aug 2025](https://web.archive.org/web/20250813020649/https://rops.ca.uky.edu/content/important-information-about-rops)),
  but it published no commercial supplier's range, so the data has none. Every listed card
  asks you to give the supplier your tractor's weight as you run it (wheel weights, loaded
  tires, a loader or other ballast) and to have the supplier confirm it is inside the kit's
  range. Only the NIOSH CROPS entries show weight figures (from NIOSH's crossover tables and
  testing reports), and NIOSH does not say whether a heavier tractor is covered.

- **The data is older than its date.** The newest complete captures are from 13 Aug 2025,
  but that is when the web archive copied the pages, not when the guide last checked its
  listings, and the guide was evidently not kept up to date: in Aug 2025 it still named
  Just Tractor Parts as Hercules' primary US distributor, although that shop's address had been a
  domain-parking page since Dec 2022 (web archive captures of 6 Oct 2022 and 8 Dec 2022).
  Any listing, contact or channel may be years old.
- **Two suppliers carry most listings.** Of the 868 models with a commercial listing, 277
  list only Hercules (now UNKNOWN, see above), and 523 list only Hercules and/or Saf-T-Cab.
  The guide gave no phone, e-mail or website for Saf-T-Cab, and the rebate program's Find My
  Tractor page (read 1 Dec 2026) does not name it. We could not confirm whether Saf-T-Cab
  still sells retrofit ROPS, so those cards stay "Listed" with a no-contact warning and the
  hotline first. Treat this as a risk to check, not a fact either way.
- **Only what the guide listed.** 12 of the guide's 30 make pages listed no kits in its
  last version (Allis-Chalmers, Belarus, Ebro, Fiat, Landini, Leyland, Nuffield, Renault,
  SAME, Universal, Valtra/Valmet and White); those all read UNKNOWN. Makes the guide never
  covered (for example Minneapolis-Moline, Cockshutt or Massey-Harris) read UNKNOWN too.
- **Some spellings still miss** (they read UNKNOWN or ask for the make, never a wrong
  listing): a model typed with no make plus extra words (`NAA Jubilee`), nicknames, and
  model names the guide spelled differently. Add aliases in `data/aliases.json`.
- **No part numbers, prices, installation, fit checks or used-ROPS sourcing.**
- **The 2023+ site dropped the "ROPS type" field.** Rows from those captures do not say
  foldable or rigid; `listed_count` shows when the guide listed the same supplier more than
  once for a model, which can mean more than one kit.
- **Channel is a category derived from the guide's wording** (`rops_finder/parse.py`; tests
  check the wording patterns it relies on and the channel of every supplier in the built data). Unrecognised wording
  reads "not clear from the guide (check)"; one Zetor row with no ordering text does.
- **The link check is weak evidence.** A front page that is gone, a domain that no longer
  resolves, a front page that now redirects to a different site, or a domain-parking page
  makes a supplier read UNKNOWN (the ordering route the guide gave may be gone). A website
  that answers proves nothing about the kit, and a timeout, 403 or 5xx only reads "not confirmed". Parking
  detection is a list of known signs, so a new kind of parking page can still read
  "answered"; that is why `data/link_evidence.csv` exists. On 2026-12-01 the Hercules
  distributor's address (justtractorparts.com) answered with a 302 redirect to an unrelated
  site (`moved`), and the archive evidence marks it `parked`. The NIOSH CROPS link and
  Kubota's gray-market page returned 404 (the pages were moved or removed; archived copies
  are linked).
- **The rebate table is a copy** of what ropsr4u.org published on 2026-11-30, not live status.
  The Find My Tractor supplier list is a copy made on 2026-12-01 and is labelled with that
  date; the program may change it. The NIOSH crossover tables and testing reports were copied
  on 2026-12-01.
- **NIOSH plans are only what the guide pointed to.** NIOSH's Ford 4000-series table lists
  the 1965-1975 Ford 4000 itself, but the guide gave no NIOSH entry for the Ford 4000, so its
  card shows none; we copy the guide's gaps rather than fill them. The guide's model names do
  not always match NIOSH's (`420` against NIOSH's `420 T`, `4100 LCG` against NIOSH's
  `4110 LCG`); the card says so instead of guessing. NIOSH's own documents do not always agree
  either: the 8N table lists the NAA (with no years or weights), but the 8N testing report's
  "Extension to Other Machines" names only the 2N and 9N; the NAA card says so.
- **Model notes are hand-made and few.** Only Ford 2000 and 4000 have one so far. Other model
  numbers can also have named more than one tractor; the generic "give the supplier your
  exact version" advice on every card is the only guard for those.
- **Not covered yet:** the 2006 Canadian aftermarket-ROPS guidebook (CASA) as a second
  source; OEM parts-system lookups for 1985+ tractors (the guide said to ask the dealer).

## Feedback wanted

If you work with tractors, ROPS or farm safety (rebate program staff, extension
educators, dealers, farmers who have retrofitted a tractor), please
[open an issue](https://github.com/larcx-idea/rops-finder/issues):

- a model you know has a certified kit but reads UNKNOWN here;
- a listing that is wrong, a supplier that has closed or moved, or a contact that is out of date
  (especially: who sells Hercules ROPS in the US now, and whether Saf-T-Cab still sells retrofit ROPS);
- anything on the page that could be read as "safe" when it should not be;
- if you are at the University of Kentucky SCAHIP: whether you would like this data, the
  scripts, or changes to what is republished.

If you use it in the field, we would especially like to hear what happened.

Built with AI agents (Claude Code) as part of the larcx-idea open-source factory, and reviewed by independent agents before release.
Nobody from the University of Kentucky, NIOSH, the rebate program or a ROPS supplier has
reviewed it, and it has not been used in the field yet. Please report anything wrong.

Not affiliated with the University of Kentucky, NIOSH or the National ROPS Rebate Program.
License: MIT for the code, scripts and our own text (see [LICENSE](LICENSE)). The guide's own sentences quoted in `data/` (notes, supplier details and the warnings shown on cards) are the University of Kentucky's and are not under MIT; see [docs/SOURCES.md](docs/SOURCES.md).
