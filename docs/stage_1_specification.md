# Stage 1: Synthetic inventory generator

Status: proposed implementation contract for review. The eight facilities and 216 instruments were agreed in the conversation. The seed, weights, reporting probabilities, exact listing quotas and schemas below are proposed engineering defaults, not empirical estimates. Do not infer distributions from the original private inventory.

## Inputs and outputs

Read `config/generation.json`. Create `config/equipment_catalogue.json` with an independently curated set of real commercial manufacturer-model names, synthetic technology profiles and permitted technical component combinations. Inspect the original standardized inventory only for candidate product names and general field definitions. Verify exact spellings in that inventory; do not copy any record or institutional allocation. All technical configurations are simulations, not manufacturer specifications. Document catalogue assumptions; do not silently assert unverified product capabilities. Include all nonzero-weight primary technology categories, using a generic clearly fictional model if a plausible commercial model is uncertain.

Implement a CLI such as:

```sh
python -m synthetic.generate_inventory --config config/generation.json --output-dir data/ground_truth
```

Allow a `--seed` override. Use a single explicitly seeded RNG, stable iteration order, fixed CSV column order, UTF-8 and LF newlines. Write deterministic output without timestamps or absolute paths. Never write into the old repositories. The configuration is the source of truth for facility counts, weights, reporting rates and extra listings. Do not hardcode a second set of parameters.

## Required data contracts

Use JSON arrays encoded inside CSV cells for multi-valued fields (empty array for applicable empty list; blank/null for unknown or non-applicable as appropriate). Specify null semantics in a data dictionary. Numeric values use explicit units in column names. Do not conflate an absent component, an omitted statement and a non-applicable field.

1. `facilities.csv`: facility_id, name, city, country, focus, html_layout. Eight fictional facility assignments. Real city names are allowed; no institutional street addresses or source URLs from the original project.
2. `equipment_truth.csv`: equipment_id, facility_id, manufacturer, model, configuration_label, primary_technology, technology_tags, technique_tags, workflow_tags, illumination_sources, excitation_nm, excitation_ranges_nm, sted_depletion_nm, laser_power_mw, camera_types, other_detector_types, objectives. Objectives are structured objects with magnification, numerical_aperture and immersion_medium. Exactly 216 physical instruments. Include stable distinct IDs and unique visible local instrument labels or equivalent evidence for genuinely distinct same-model instruments.
3. `listing_truth.csv`: listing_id, equipment_id, facility_id, listing_kind (primary, cross_listing, duplicate), visible_instrument_label, display_name, technology_category. One primary listing per instrument. Exactly 20 additional cross-listings and 10 additional duplicate listings across the eight facilities, per config. Cross-listings must use a supported distinct secondary technology; duplicates repeat a category with a naming variation. Extra listings may be allocated to distinct instruments for simplicity. Same-model separate instruments must not be collapsed. Local visible evidence is allowed, but do not expose hidden truth IDs in future HTML.
4. `reporting_truth.csv`: listing_id, field, status, value_json. Five groups per listing: illumination, wavelengths, camera, other_detector, objectives. Values reflect the information to be rendered in Stage 2, not necessarily every component of the instrument. For wavelengths use structured discrete excitation, excitation range and depletion fields with distinct semantics. If reported, values must agree with equipment truth; no hidden specifications may leak through the reporting table. Other numeric specifications such as power may be carried in a separate optional listing-level field with the same status convention; document it.

Total target: 246 listings and 1230 rows for the five required reporting groups. Keep ground truth out of the later scraper inputs. A future benchmark must compare reconstructed reported fields against the union of visible evidence for each physical instrument, not against deliberately omitted truth. Ground-truth IDs are for the generator and evaluator only.

## Sampling and scientific rules

Choose primary technologies using the configured relative weights (normalize within facility, not across facilities). Sample compatible catalogue profiles, then compatible components. To meet explicit coverage or cross-listing quotas, reserve the required compatible slots first and document that constrained sampling modifies the unconstrained distribution. Ensure all eleven technology categories occur globally, and each facility has at least one pair of distinct instruments sharing a manufacturer/model. No cloning of a private record or matching real facility counts. Distinct instruments may have the same model but different local labels/configurations.

Electron microscopy: no optical excitation, fluorescence wavelengths, STED depletion or optical objectives; optical camera fields are non-applicable, not zero; electron imaging detectors can be represented separately. For optical instruments, only compatible modalities may use lasers, tunable ranges, STED depletion, cameras and detectors. For STED, depletion is separate from excitation. For ranges require lower < upper. Objective magnification/NA/immersion must come from plausible curated tuples, not independent random draws; use finite plausible values with NA compatible with immersion. Keep laser power and wavelengths separate. Do not invent capabilities by combining arbitrary component pools. Define the exact compatibility logic in the catalogue and accompanying documentation. The model names are real where used, but the simulated configurations are not product claims.

## Reporting model

For each listing and each group, first determine applicability from the equipment profile. Non-applicable always yields `Not applicable` and no value. For applicable groups, use the facility-specific probability in the JSON to decide if documented. If documented, use `Reported` for a present value or `Explicitly no` for an applicable but absent component, otherwise use `Not reported`. Both omission and explicit absence carry no invented value. Aurora never reports objectives. Electron instruments do not become optical merely because a reporting probability is nonzero. Record realized counts, not just configured probabilities. Reporting is independent across listings unless explicitly documented otherwise. Cross-listing reports may reveal complementary fields, but never contradict the underlying equipment truth.

## Acceptance tests (mandatory)

- Exactly 8 facilities, 216 distinct instruments and 246 listings; per-facility counts and extra listing quotas match JSON. 1230 required reporting rows, unique (listing_id, field). If optional reporting fields are added, count them separately.
- All IDs unique within their entity, all foreign keys resolve, and listing facility agrees with its equipment facility. One primary listing per instrument. Every configured same-model pair represents distinct equipment with distinct local labels.
- Every manufacturer/model/profile combination exists in the catalogue; primary technology is a member of its tags; tags are distinct. All 11 categories are represented. Cross-listings use supported secondary tags, duplicates reuse a valid category. Zero-weight primary categories are never selected in that facility.
- All technical compatibility and unit rules pass, including EM restrictions, objective tuples, range ordering, and STED-versus-excitation separation. At least one supported example of each of discrete excitation, continuous range, STED depletion, explicit absence, omitted applicable field, and non-applicable field exists globally.
- Every reported value is consistent with the physical truth, omitted and non-applicable fields do not reveal hidden values, and systematic Aurora objective omission is respected. No real institution identities, source text or original URLs in generated datasets.
- Run twice using the configured seed in separate output directories and compare every generated CSV byte for byte. Run the alternate seed, verify the same structural constraints and show at least one genuinely different stochastic output. Test that invalid parameters (e.g. negative weights, impossible quotas) fail explicitly.
- Use automated tests (standard library unittest or pytest, justify dependencies). Run Ruff and Pyright if available; otherwise state what was not run. Report results, including the actual realized distributions and any scientific assumptions that remain uncertain.

## Deliverables and stop condition

Create a minimal project with README.md, requirements.txt (if needed), .gitignore, synthetic/generate_inventory.py, config/equipment_catalogue.json, data/ground_truth/*.csv, tests/, and docs/synthetic_data_specification.md (implementation details and schema dictionary). Keep this contract and JSON as the agreed input. Do not change them without documenting and requesting approval for material deviations. Report the exact commands executed, directory tree, validation results, realized counts by facility and technology, manufacturer distribution, reporting-status counts, and representative records. Stop after the generator; no HTML, acquisition, plots, AI, commits or publication.
