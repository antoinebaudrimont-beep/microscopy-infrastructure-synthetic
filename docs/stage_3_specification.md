# Stage 3: acquisition, normalization and rule-based extraction

## Scope

Reconstruct the synthetic inventory from the eight frozen websites. Reuse the analytical separation and generic methods of the original project: acquisition -> raw records -> normalization -> deduplication and linkage -> technical evidence extraction -> integrated equipment-level tables. Do not copy the original facility-specific code or data. No plots, AI, timing comparison or new synthetic generation in this stage. Stage 4 will consume the reconstructed data; Stage 5 will present a formal benchmark. The acceptance reconciliation here is a prerequisite, not a measured generalization claim.

## Boundaries

- Freeze all previous stages. Check the 67 served file SHA-256 values against config/extraction.json before and after the acceptance run; check the frozen Stage 1 truth hashes against config/websites.json in evaluation only. Snapshot the other previously approved files before and after work. No changes to their contents.
- Production receives only a local website root or an explicitly configured loopback base URL and extraction configuration. Serve just websites/ on 127.0.0.1 using an ephemeral port by default. Start and stop the server safely inside the runner; if an external server option is implemented, do not stop a server the runner did not start. Never follow external URLs, redirects outside the allowed origin, paths escaping the root, or symlinks. No live institutional requests. Check HTTP status, set timeouts, use a visited-page set and report failed requests. Use requests and BeautifulSoup (or justify an equivalent library). Preserve evidence from fetched pages, not generator output.
- The production pipeline must not import or read synthetic generation modules, tests/website_oracle.py, data/ground_truth/, data/website_truth/, or the original private CSVs. Do not transfer the test oracle into production. Build parsers from HTML inspection and ordinary extraction rules. Do not use page order or anchor ordinal as instrument identity. Anchor IDs are valid provenance locators only.
- The configured checksums are for input integrity, not a mapping from a page to expected extracted values. Keep expected counts in tests/docs only, not production output logic. No fixed row-position lookups or per-station corrections. Model names are not evidence of undocumented capabilities or components.

## Acquisition

Discover the eight facilities from the root index. Read names and city/country from visible text, using the public site slug as the local facility key. Build small adapters for these visible structures:

| Site | Layout | Acquisition approach |
|---|---|---|
| Aurora | Grouped equipment table | Read body rows and their technical detail cells |
| Meridian | Cards linking to detail pages | Follow detail links; previews are not listings |
| Helix | Linked category pages | Follow categories; keep the listed category and station |
| Nova | Prose sections | Retain complete visible prose for later parsing |
| Atlas | Definition lists and nested technical tables | Separate identity and category from nested technical rows |
| Horizon | Index and instrument pages | Follow details; keep explicit EM applicability statements |
| Prism | Paginated catalogue | Follow pagination until exhausted; avoid repeated pages |
| Spectrum | Mixed tables, cards and prose | Detect record structures; dispatch to reusable parsers |

Use source-relative page path and anchor for stable provenance. Do not count links or previews as new equipment. Preserve raw names, category text, station evidence and technical text/HTML (the original visible content). Save a crawl log and identify each authoritative record once. Failure or ambiguity must be explicit, not silently dropped.

## Output contract

Use CSV (UTF-8 without BOM, LF, explicit headers, stable deterministic sort). JSON arrays/objects inside cells for multiple values. The exact column names below are required minimum; useful extra provenance fields may be documented. Blank value_json is meaningful only with a status. Use independent IDs such as RAW-0001 and INST-0001, not E/L/S ground-truth IDs. IDs derive deterministically from source locators or normalized keys, not hidden truth or row positions in truth. Document all output schemas.

| Output under build/stage3/ | Minimum columns / grain |
|---|---|
| facilities.csv | facility_slug, name, city, country; one row per site |
| crawl_log.csv | source_path, http_status, sha256; one row per fetched HTML page; no time-dependent fields in reproducibility outputs |
| raw_listings.csv | raw_id, facility_slug, source_path, anchor, display_name_raw, category_raw, station_raw, technical_text_raw, technical_html_raw; one row per authoritative listing |
| normalized_listings.csv | raw_id, facility_slug, station_label, manufacturer, model, technology_category; one row per raw listing |
| equipment_mapping.csv | raw_id, equipment_id; one row per listing |
| equipment.csv | equipment_id, facility_slug, station_label, manufacturer, model, technology_tags; one row per distinct instrument |
| technology_associations.csv | equipment_id, technology; one row per distinct visible pair |
| listing_metadata.csv | raw_id, field, status, value_json, evidence_text; exactly five field rows per listing |
| equipment_metadata.csv | equipment_id, field, status, value_json, evidence_raw_ids; exactly five field rows per instrument |

Do not create a primary technology field when it cannot be identified from the visible website. Do not infer hidden techniques, workflows, power, camera or optical components. Preserve the visible technology set only. No imputation. Parse both standard name order and duplicate reordered names; use explicit, small reversible alias rules grounded in visible HTML (e.g. ZEISS, EVID., Akoya Bio., s-CMOS). Preserve actual displayed text in the raw table. Do not use the generator catalogue as a lookup table. A documented generic manufacturer vocabulary used for splitting names is allowed; it must not assign unreported metadata. Record any unknown manufacturer/model or parse failure rather than guessing.

## Identity and technical normalization

- Identify physical instruments using (facility_slug, normalized visible station label), not manufacturer/model alone. Two stations sharing a model remain separate. Verify all names for a station normalize consistently; fail on conflicts. Deduplicate categories, not evidence. All 246 listings remain traceable.
- Extract five fields independently from visible text. Use the four exact status labels from configuration. Missing field -> Not reported; explicit absence -> Explicitly no; explicit modality exclusion -> Not applicable; actual disclosed values -> Reported. Parse explicit negatives before positive labels. A field that cannot be parsed must raise a diagnostic; do not quietly convert it to missing. For every non-omitted field preserve a source text span. For omitted fields evidence is blank. Keep raw and normalized representations separate.
- For illumination, camera and other detector use JSON arrays of normalized component strings. For wavelengths use object with excitation_nm, excitation_ranges_nm and sted_depletion_nm; preserve empty subarrays. Distinguish discrete lines, tunable intervals and depletion lines. Use exact decimal unit conversion (µm to nm) and preserve endpoints, never mistake laser power for wavelength. No unreported source power is emitted.
- For objectives keep each magnification, numerical_aperture and immersion_medium together in a JSON object; preserve multiple tuples. Do not independently sort fields or drop tuple associations. Preserve explicit non-applicability for optical EM groups; electron detector data remain other_detector, not optical camera.
- Merge listing metadata at the physical instrument level by union of visible evidence. An omission does not override reported evidence or explicit absence. All non-omitted outcomes for a field must be compatible; identical positive values from multiple listings are deduplicated. Conflicting positive values, explicit absence versus presence, or mixed applicability must be diagnosed and fail the run rather than silently choose one. Keep source raw IDs for non-omitted evidence, including explicit non-applicability. If no listing documents an applicable group, retain Not reported. Keep values empty for all three non-Reported statuses. Preserve evidence and never fill missing information from ground truth.

## Execution

Provide a single root CLI, suggested `python run_pipeline.py --config config/extraction.json --build-dir build/stage3`. Internally organize modules in src/acquisition/, src/cleaning/, src/standardization/, src/metadata/ or a comparably small documented structure. Do not create a complex framework. Include requirements.txt for runtime dependencies, use the existing Python environment if available, and document the tested versions. Write outputs only to a safe build directory; do not overwrite unrelated files, input trees, symlinks, or prior-stage material. Ensure generated build outputs are ignored. Provide useful nonzero exit status on errors. Keep production runner independent of evaluation; provide a separate evaluation command or test entry point.

## Mandatory acceptance checks (evaluation only)

1. Execute real local HTTP acquisition. Recover 8 facilities, 66 HTML pages including the root index, and 246 authoritative listings (Aurora 35, Meridian 28, Helix 48, Nova 21, Atlas 33, Horizon 16, Prism 25, Spectrum 40). A stylesheet is not an authoritative HTML page. Verify every expected source locator and exactly one corresponding raw row by joining with the evaluation manifest. No missing or extra records. Verify full reachability, alias normalization, category preservation, raw evidence and error diagnostics.
2. Reconcile all 216 instrument identities against the manifest and listing truth via source locators, not generated ID equality. All 20 additional cross-listings and 10 duplicates link to the correct station; all distinct stations remain distinct. Recover exactly 236 visible equipment/category associations, not the 342 supported associations. Compare sets, not just totals.
3. Evaluate all 1,230 listing-field outcomes against reporting_truth.csv; 651 Reported, 161 Explicitly no, 326 Not reported, 92 Not applicable. Compare complete normalized values, including all excitation/depletion arrays and objective tuples. Verify positive, negative, omitted and inapplicable evidence independently. Compare all 1,080 instrument-level groups against expected unions derived by the evaluator. Expect 996 applicable, 84 not applicable and 731 documented applicable groups (reported or explicit absence), 265 applicable but not reported. Check all Aurora objectives are omitted and all Horizon optical groups are not applicable. Do not expect values that the websites intentionally omit.
4. Unit-test parsing and normalization on small independently authored examples with different order, spacing and units, including a same-model different-station pair, duplicate names, complementary fields, absence versus omission, conflicting evidence, STED, ranges, and objective tuples. Exercise malformed or unsupported input and local HTTP navigation failures. Demonstrate that altered visible input is reflected in extracted output or rejected; do not merely assert a known result from unchanged fixtures. No production imports from test helpers. Tests should not require private files.
5. Run the production pipeline on a temporary standalone copy with only runtime files and websites, without truth, manifest, generator or test oracle. Confirm the results match the full checkout. Run twice in fresh output directories and verify deterministic CSV bytes; exclude ephemeral port numbers/timestamps from reproducibility outputs. Verify checksums of the frozen inputs before and after. Run all old tests plus new Stage 3 tests, Ruff lint and formatting and Pyright. Document commands, versions and actual results; flag unavailable tests. Do not claim checks not executed.
6. Review code and output for accidental private content, hardcoded answer keys or original facility text. Check provenance and relational integrity for every output. Confirm no internet access or server left running.

## Stop and report

Add docs/stage_3_review.md and a concise output data dictionary (or append to an appropriate existing non-frozen README/document). Report actual page and listing counts, recovered equipment and associations, field status totals, comparison results, conflicts, failed/unknown fields, and example lineage from source record to integrated row. List generic methods reused from the original project, if any, without reproducing private content. Report what cannot be independently checked. Include exact run/test commands and the files needed for Antoine's review. Stop at Stage 3. No plots, formal performance or AI comparison, commits, pushes or publication.
