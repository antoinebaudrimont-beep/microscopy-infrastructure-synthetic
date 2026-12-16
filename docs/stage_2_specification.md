# Stage 2 implementation contract: synthetic HTML inventories

## Scope and frozen baseline

Generate eight local, static, heterogeneous websites from the approved Stage 1 truth CSVs. Do not modify the four CSVs, Stage 1 generator, catalogue, configuration or Stage 1 specification/tests. Verify their hashes against config/websites.json before and after generation. No external website requests, no private repository access, no real institution branding or external resources. No production scraper, analysis, figures or AI in this stage. All generated content must be clearly fictional.

Read docs/synthetic_data_specification.md for existing schemas. config/websites.json fixes Stage 2 layouts, counts and visibility rules. Use the actual facility names and city/country labels from facilities.csv; do not generate additional inventories. The seed 20261218 controls only presentation choices. Do not resample equipment or reporting outcomes.

## Visibility contract

For each listing in listing_truth.csv render its display name (or a reversible presentation alias), local station label, manufacturer/model as evidenced by the name or visible text, and assigned technology_category. Do not expose the equipment_id, listing_id, facility_id, listing_kind, configuration_label or hidden technology/technique/workflow tags as answer keys. The local station label plus fictional facility is the only intended cross-listing identity evidence. Two stations sharing a model must remain distinguishable. The same station in different categories may disclose different fields.

Only the assigned listing category is visible: the 246 listings represent 216 instruments, 20 extra cross-listings, 10 duplicate listings, and 236 distinct visible equipment/category associations. The 342 supported equipment/technology associations in physical truth are not a target for recovering unstated capabilities. Do not infer extra tags from the model. This convention is a Stage 2 design choice, not a change to the Stage 1 data.

Render each of the five reporting groups exclusively from reporting_truth.csv:
- Reported: expose all values in value_json; use readable notation, not raw JSON.
- Explicitly no: make absence explicit, e.g. "No optical camera installed", "No additional detectors", "No discrete or tunable fluorescence excitation or STED depletion wavelengths". Do not confuse an empty applicable group with omission.
- Not reported: omit the entire group. No value, placeholder, status label or tooltip.
- Not applicable: explicitly indicate that the optical field is not applicable to the modeled modality; do not output invented values or a zero. EM detectors remain separate from optical cameras.

For reported wavelength objects distinguish discrete excitation, continuous tuning intervals and STED depletion with explicit visible labels. Omit empty subarrays or express them without inventing values. Preserve units and numerical values. Never expose laser_power_mw: it is not disclosed in Stage 1. Do not add a specification or status that is not supported by the truth. A field reported on one listing must not leak into another listing where it is omitted.

Vary punctuation, case, spacing, separators, list/table structure, and reversible representations of units (e.g. 0.488 um versus 488 nm only when exact conversion is used). Include readable objective magnification, NA and immersion for each tuple. Format wavelengths and objective groups differently across sites, without introducing false numerical values, ambiguity, or lossy rounding. For Prism, implement a small documented alias dictionary for selected manufacturer labels and detector abbreviations; aliases must be reversible, collision-free and readable. Do not create fictitious product claims. Use independently authored text templates and no copied private descriptions. Keep the template/alias documentation in the generator or docs, not as answer keys in the sites.

## Website structure

Create websites/index.html linking to eight sites. Every HTML page, including detail and pagination pages, must contain a conspicuous synthetic notice from config/websites.json. Use simple semantic HTML and local CSS only; no JavaScript required, no external assets, no tracking, forms or contact information. Sites should be readable on a desktop browser. Distinguish their markup, not just colors.

Follow the eight template definitions in config/websites.json. For detail-page layouts, index/card preview links may repeat a short display name and station but must not be counted as authoritative equipment listings or expose extra specifications. Each listing has exactly one authoritative visible record. Pagination must contain real navigable relative links. Category pages should be discoverable through navigation and preserve the assigned category. Use distinct deterministic relative paths or anchors based on public slugs and presentation ordinals, not E/L/S truth keys, not listing_kind and not hidden configuration values. Any semantic class names or DOM anchors must serve presentation/navigation, not reveal answers. No hidden truth in attributes, comments, scripts, filenames, downloadable files, HTML metadata or embedded JSON. No duplicate/primary/cross-listing marker.

## Output and separation

Suggested minimal implementation:
- synthetic/generate_websites.py (CLI and rendering orchestration)
- synthetic/html_templates.py (layout-specific rendering and formatting; split only if justified)
- websites/ (generated root index, eight site trees and local assets)
- data/website_truth/listing_locations.csv (evaluation-only manifest: listing_id, equipment_id, relative_path, anchor or equivalent unique record locator)
- tests/test_websites.py (Stage 2 tests)
- docs/stage_2_review.md (actual results, examples and commands)
- README.md (append local generation and serving instructions; preserve Stage 1 content)

Use `python3 -m synthetic.generate_websites --config config/websites.json --truth-dir data/ground_truth --output-dir websites --evaluation-dir data/website_truth` or document an equivalent CLI with these configurable paths. Resolve paths safely; refuse output locations that overlap input truth, existing unrelated files or symlinks. Avoid overwriting non-generated content. Reproducible runs in fresh directories must produce byte-identical HTML/CSS and manifest. Serve only websites/, never repository root:
`python3 -m http.server 8000 --bind 127.0.0.1 --directory websites`
This command is a local example, not a public deployment. Do not leave a server running after automated testing.

## Acceptance checks

1. Reconcile all 8 sites and 246 authoritative listings to the frozen inputs; per-site quotas 35,28,48,21,33,16,25,40. Every listing is mapped exactly once in the evaluation-only manifest; relative paths and anchors resolve; 216 station identities within facilities, 20 cross-listings, 10 duplicates; no hidden IDs or answers in served files. Same-model distinct instruments and cross-listed station identities remain distinguishable.
2. Independently inspect actual rendered HTML, not just generator output counters or manifest. Write test-only checks using HTML parsing, layout fixtures and visible-text/semantic normalization as appropriate. Reconcile all 1,230 listing-field outcomes with reporting truth: 651 Reported, 161 Explicitly no, 326 Not reported, 92 Not applicable. Test complete disclosed values, explicit absence, omissions, EM applicability, STED separation, ranges, units, objective tuples and complementary cross-listings. A test must fail if a hidden value leaks or a reported value is changed; exercise representative mutation/negative cases. Do not reuse the production formatting functions as the sole oracle. If some content can only be checked manually, specify exactly what is not covered; do not claim a full automated semantic check unless executed.
3. Confirm Aurora's 35 listings omit objectives, Horizon's 16 listings have four non-applicable optical groups each, and 812 listing-field groups are documented. At instrument level, using the union of visible evidence, 731 groups are documented out of 996 applicable groups. Expected values are validation references, not embedded website totals. Confirm 236 visible category associations and that unstated capabilities are not emitted.
4. Crawl relative navigation within the served root (including details, categories and all five Prism pages); detect missing files, duplicate record locators, escaping paths and external requests. Verify every page carries the synthetic notice. Test all eight distinct markup layouts. Smoke-test real HTTP locally on loopback if environment permits; report any restriction.
5. Regenerate in two clean directories and compare all files byte for byte, including manifest. Verify the four input hashes before/after; confirm no Stage 1 code, config or data changes. Run existing Stage 1 tests and Stage 2 tests, Ruff lint/format and Pyright. Record commands, versions and actual results; flag unavailable checks. Visually inspect representative pages if a browser is available, otherwise state that visual rendering has not been inspected.
6. Review for accidental private content, identifiers/answer keys, external URLs, unexpected files and encoding issues. The served root contains only static public synthetic material. No truth, evaluator, private paths or source snapshots in the served root.

## Review and stop

Provide a concise Stage 2 report with directory tree, actual HTML page counts, per-site listing counts, reconciliation and test outcomes, examples of each layout, known limitations and the exact local serving command. Give a list of the minimum files for Antoine's independent review (report, sample pages or ZIP of websites/, evaluation manifest and tests if necessary). Stop before Stage 3. No commit, push or publication.
