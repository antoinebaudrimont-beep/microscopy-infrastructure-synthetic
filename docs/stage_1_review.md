# Stage 1 review checkpoint

**All mandatory checks passed.** The default run produced 8 facilities, 216 physical instruments, 246 listings and 1,230 reporting rows. Both seeds covered all 11 primary technologies. No conflicts or changes to the agreed inputs were needed. No optional fields, later stages, commits or publication.

## Default run by facility

Seed 20261216. Pairs count disjoint same-manufacturer/model pairs within each facility, including incidental repeats. Each instrument has one primary listing. Status counts are listing-field rows.

| Facility | Instruments | Pairs | Cross | Duplicate | Listings | Reported | Explicitly no | Not reported | Not applicable |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S01 | 32 | 13 | 2 | 1 | 35 | 74 | 29 | 72 | 0 |
| S02 | 24 | 9 | 3 | 1 | 28 | 100 | 26 | 14 | 0 |
| S03 | 41 | 16 | 6 | 1 | 48 | 162 | 38 | 28 | 12 |
| S04 | 19 | 8 | 1 | 1 | 21 | 58 | 11 | 36 | 0 |
| S05 | 28 | 12 | 4 | 1 | 33 | 104 | 23 | 38 | 0 |
| S06 | 15 | 6 | 0 | 1 | 16 | 9 | 0 | 7 | 64 |
| S07 | 22 | 10 | 1 | 2 | 25 | 56 | 9 | 60 | 0 |
| S08 | 35 | 13 | 3 | 2 | 40 | 88 | 25 | 71 | 16 |
| Total | 216 | 87 | 20 | 10 | 246 | 651 | 161 | 326 | 92 |

See [facility names and locations](../data/ground_truth/facilities.csv). The 35 Aurora listings omit objectives in every case. The 16 S06 listings each have four non-applicable groups. Across all facilities 21 electron instruments account for 23 listings and all 92 non-applicable rows.

## Physical inventory

The S01–S08 columns use the default seed. The last column gives the global total under test seed 20261217. Each instrument counts once regardless of secondary tags.

| Primary technology | S01 | S02 | S03 | S04 | S05 | S06 | S07 | S08 | Default | Test |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Widefield | 12 | 4 | 3 | 5 | 3 | 0 | 7 | 6 | 40 | 41 |
| Confocal | 7 | 6 | 9 | 0 | 8 | 0 | 2 | 2 | 34 | 37 |
| Super-resolution | 2 | 7 | 7 | 4 | 4 | 0 | 0 | 9 | 33 | 40 |
| Electron microscopy | 0 | 0 | 3 | 0 | 0 | 15 | 0 | 3 | 21 | 23 |
| Spinning disk | 6 | 5 | 8 | 9 | 1 | 0 | 2 | 4 | 35 | 31 |
| Light sheet | 1 | 0 | 4 | 1 | 2 | 0 | 0 | 0 | 8 | 5 |
| Multiphoton | 0 | 0 | 0 | 0 | 9 | 0 | 0 | 5 | 14 | 9 |
| Slide scanning | 1 | 0 | 3 | 0 | 0 | 0 | 8 | 1 | 13 | 13 |
| Macroscopy | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 2 | 3 | 7 |
| Spatial imaging | 0 | 2 | 3 | 0 | 0 | 0 | 3 | 2 | 10 | 6 |
| Stereomicroscopy | 2 | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 5 | 4 |
| Total | 32 | 24 | 41 | 19 | 28 | 15 | 22 | 35 | 216 | 216 |

| Manufacturer | Default | Test |
|---|---:|---:|
| Zeiss | 66 | 65 |
| Olympus | 57 | 62 |
| Leica | 33 | 40 |
| FEI | 15 | 16 |
| Femtonics | 14 | 9 |
| Evident | 13 | 13 |
| Akoya Biosciences | 10 | 6 |
| Miltenyi Biotec | 8 | 5 |
| Total | 216 | 216 |

## Reporting outcomes

| Group | Reported | Explicitly no | Not reported | Not applicable |
|---|---:|---:|---:|---:|
| illumination | 186 | 0 | 37 | 23 |
| wavelengths | 154 | 4 | 65 | 23 |
| camera | 100 | 67 | 56 | 23 |
| other_detector | 85 | 90 | 71 | 0 |
| objectives | 126 | 0 | 97 | 23 |
| Default total | 651 | 161 | 326 | 92 |
| Test total | 676 | 144 | 314 | 96 |

In the default run, 812 of 1,138 applicable groups are documented, counting both present and explicitly absent components. Physical truth includes 176 instruments with discrete excitation, 14 with a continuous tuning interval and 33 with separate STED depletion. These counts overlap.

## Representative default records

- S01 has two distinct Zeiss LSM 900 instruments with identical modeled components. E0002 appears as Station 29 and E0008 as Station 01. The latter has a primary L0008, “Zeiss LSM 900 (Station 01)”, and a duplicate L0009, “Station 01 - LSM 900 by Zeiss”. Only L0008 documents camera absence. Only L0009 reports the PMT.
- E0012, Station 25 at S01, appears under Spinning disk in L0013 and Super-resolution in L0014. The primary reports a camera and the cross-listing reports illumination. Both omit objectives.
- S02 E0034, Leica STED 3X FALCON, has 640 nm excitation and separate 775 nm depletion. L0037 reports both and explicitly states camera absence. Its source powers remain hidden.
- S05 E0117, Femtonics FEMTO3D-RC, reports a 750–1000 nm tuning interval via L0133. Illumination, camera and objectives are omitted.
- S03 E0066, FEI Tecnai 20, has no applicable optical fields. L0075 reports only the electron imaging sensor.

## Validation evidence

Six unittest methods passed. The CLI ran twice in independent temporary directories with the default seed and once with the alternate seed. The tests audited both seeds for counts, per-facility quotas and weights, unique keys, foreign keys, listing identity, catalogue membership, objective tuples, laser and wavelength semantics, EM exclusions, field applicability and exact disclosure. They also checked UTF-8, line endings, invisible format characters, URL patterns and the permitted templates and input values for generated text.

All four default CSVs matched byte for byte, including a separate comparison against the delivered files. With the alternate seed, facilities stayed identical and the three truth files changed. Comparing the same 216 row positions, 183 model assignments and 162 primary technologies changed.

Invalid weights, probabilities, excessive pair and listing quotas, inconsistent counts, unsupported cross-listings and impossible global coverage failed explicitly. The tests also exercised altered counts, zero and unit reporting probabilities, zero weights and output symlink protection. Ruff passed lint and formatting. Pyright returned zero errors, warnings or informational diagnostics. Early Ruff findings for import order and explicit subprocess exit handling were corrected before the final run.

| CSV | Default SHA-256 |
|---|---|
| facilities.csv | `f1118c74c2af505d7e36e9a060dc746c45d281d811cde5423de06e5099da12b1` |
| equipment_truth.csv | `fdbafa58a188f012017b48732718ae96cc36273f8adb4803014ee30afe0d1bb6` |
| listing_truth.csv | `99c018c46f281eb48b13c9320166dc5bafec03da0f28771d190e35b4d8fac554` |
| reporting_truth.csv | `095de7a66e5b3e21c0007ea252c84056b307e6eb933683cf69c30a71d3f1c348` |

### Commands executed from the project root

Python 3.15.2, Ruff 0.17.5, Pyright 1.1.414. The final generation, acceptance and verification commands follow. The temporary directory name was allocated by `mktemp`. Choose a fresh directory when repeating the additional comparison.

```sh
python3 -m synthetic.generate_inventory --config config/generation.json --output-dir data/ground_truth
python3 -m unittest discover -s tests -v
ruff check synthetic tests
ruff format --check synthetic tests
pyright synthetic tests
mktemp -d /private/tmp/microscopy-stage1.XXXXXXXX
review=/private/tmp/microscopy-stage1.Fdu7cbXK
python3 -m synthetic.generate_inventory --config config/generation.json --output-dir "$review/repeat"
python3 -m synthetic.generate_inventory --config config/generation.json --output-dir "$review/alternate" --seed 20261217
diff -qr data/ground_truth "$review/repeat"
shasum -a 256 data/ground_truth/*.csv "$review/alternate"/*.csv
shasum -a 256 AGENTS.md config/generation.json docs/stage_1_specification.md
```

All three original SHA-256 values matched the pre-implementation readings. The private file was used solely for header and name checks. The generator and tests never load it. Generated identities come only from the eight approved fictional assignments. This provenance check does not rule out an incidental name collision with an organization elsewhere.

### Directory tree

Tool caches and operating system metadata omitted.

```text
.
├── .gitignore
├── AGENTS.md
├── README.md
├── config
│   ├── equipment_catalogue.json
│   └── generation.json
├── data
│   └── ground_truth
│       ├── equipment_truth.csv
│       ├── facilities.csv
│       ├── listing_truth.csv
│       └── reporting_truth.csv
├── docs
│   ├── stage_1_review.md
│   ├── stage_1_specification.md
│   └── synthetic_data_specification.md
├── synthetic
│   ├── __init__.py
│   ├── generate_inventory.py
│   ├── sampling.py
│   └── schema.py
└── tests
    └── test_inventory.py
```

## Scientific review

The small catalogue and mandatory reservations influence frequencies, especially repeated models and technologies supporting cross-listings. All primary super-resolution instruments use STED. The spatial class uses a multiplex tissue workflow. White-light stereo instruments have an empty fluorescence group. Power, tuning limits, objectives and detector combinations are synthetic. Vendor-level compatibility remains unverified. See the [complete assumptions and dictionary](synthetic_data_specification.md).

Stage 1 stops here for Antoine's review.
