# Stage 3 review

**Ready for Antoine's review.** On 16 December 2026 the full suite passed. All nine [output tables](../build/stage3/) reproduced byte for byte. There were no missing or extra locators, linkage errors, conflicting observations, unknown names, unparsed fields or failed production requests.

## Acquisition and identity

| Facility | HTML pages | Listings | Instruments |
| --- | ---: | ---: | ---: |
| Atlas | 1 | 33 | 28 |
| Aurora | 1 | 35 | 32 |
| Helix | 10 | 48 | 41 |
| Horizon | 17 | 16 | 15 |
| Meridian | 29 | 28 | 24 |
| Nova | 1 | 21 | 19 |
| Prism | 5 | 25 | 22 |
| Spectrum | 1 | 40 | 35 |
| Shared index | 1 | 0 | 0 |
| **Total** | **66** | **246** | **216** |

All 66 pages returned HTTP 200 with matching hashes. The stylesheet was included in the 67-file integrity check. Each manifest path and anchor matched exactly one raw row. Visible names, station labels, categories, complete record text and serialized technical fragments were checked against the HTML. All normalized manufacturer/model pairs and facility assignments matched the references.

The evaluator joined the manifest to listing truth and verified both directions of the instrument mapping. All 20 cross-listings and 10 duplicates linked correctly. The recovered set contains exactly the 236 published instrument/category pairs. The other 106 of 342 supported pairs had no listing category and were excluded.

## Technical evidence

| Grain | Reported | Explicitly no | Not reported | Not applicable | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Listing | 651 | 161 | 326 | 92 | 1,230 |
| Instrument | 585 | 146 | 265 | 84 | 1,080 |

Every listing status and complete normalized value matched reporting truth. Every integrated group matched the evaluator's independent union, including the list of contributing raw IDs. Of 996 applicable instrument groups, 731 were documented and 265 were unreported. All 35 Aurora listings omitted objectives. All 16 Horizon listings explicitly excluded the four optical fields. Electron detectors retained their separate field.

### Trace one instrument

[Meridian record 1](../websites/meridian/instrument-01.html#item-01) and [record 4](../websites/meridian/instrument-04.html#item-04) became `RAW-0133` and `RAW-0136`. Both display Leica STED 3X FALCON at Station 03. The mapping links them to `INST-0119`, with Confocal and Super-resolution tags.

Only `RAW-0133` supplies wavelength evidence. The integrated value is `{"excitation_nm":[640],"excitation_ranges_nm":[],"sted_depletion_nm":[775]}`. The other listing's omission leaves this unchanged. Both records explicitly exclude an optical camera, so both IDs support that absence.

## Implementation and boundaries

Review the [specification](stage_3_specification.md), [configuration](../config/extraction.json), [CLI](../run_pipeline.py), [output dictionary](stage_3_dictionary.md) and [requirements](../requirements.txt). The production components are [loopback transport](../src/transport.py), [HTML acquisition](../src/acquisition.py), [normalization and linkage](../src/inventory.py) and [technical rules](../src/metadata.py). The server exposes a checked snapshot of the website tree. Extraction receives only HTTP responses. The crawler follows relative catalogue links, rejects redirects, ignores proxy settings and visits each page once.

Generic Project_1 methods reviewed read-only and reused here include keeping raw and normalized tables separate, grouping facility-scoped keys, rejecting inconsistent identities, deduplicating associations and linking technical observations through a mapping table. The new implementation uses visible station labels. No private inputs, facility rules or code were imported. Review of production code, names, headers and output content found no private records, external URLs, truth identifiers or answer tables. No private dataset comparison was performed.

These checks cover the frozen synthetic sites. The parser recognizes their layouts and vocabulary and rejects unsupported statements. Undisclosed capabilities and real instrument configurations cannot be independently established from these pages. Reconciliation gives no estimate of performance on unseen sites.

## Executed verification

From the repository root, using the existing course environment with Python 3.15.2, requests 2.34.2, beautifulsoup4 4.15.0, Ruff 0.17.5 and Pyright 1.1.414, the commands were

```sh
export PATH="$HOME/venvs/course/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
python run_pipeline.py --config config/extraction.json --build-dir build/stage3
python -m unittest discover -s tests -v
ruff check .
ruff format --check .
pyright --pythonpath "$(which python)" run_pipeline.py src tests synthetic
```

The first CLI invocation used a fresh destination. A deliberate repeat at the occupied path returned exit 1 and preserved the files. Use a fresh direct child of `build/` to repeat acquisition. The sandbox initially denied socket binding. Authorized loopback runs completed with no remaining blockers.

- **24 tests passed, zero skips** across 13 frozen tests, seven [rule and navigation tests](../tests/test_stage3_rules.py) and four [acceptance tests](../tests/test_stage3_acceptance.py). Ruff lint and formatting passed for the repository. Pyright reported zero errors, warnings or information messages.
- Independent examples covered name order, distinct stations, aliases, complementary observations, explicit negatives, mixed applicability, conflicting names and values, STED, ranges, units and intact objective tuples. Tests changed a served wavelength from 511 to 523 nm and checked both outputs. They also exercised malformed input, unsafe links, cyclic navigation, HTTP 404, simulated timeout and redirect, symlinks and protected outputs.
- The evaluator ran the CLI in a fresh checkout-local output directory, then twice in separate fresh destinations in a temporary standalone tree containing only the runner, runtime modules, requirements, extraction configuration and websites. All nine CSVs matched the delivered files in all three runs. Python audit hooks guarded socket destinations and prohibited project reads during production. Only loopback HTTP was used. The listening port was closed after successful runs and the HTTP failure test.
- All 67 website SHA-256 values matched before and after acceptance. Evaluation verified all four Stage 1 truth hashes against [websites.json](../config/websites.json). Before/after snapshots and Git comparisons against `bfcaf12cc9afc6ca5e2e7dd60d2295defc62588b` confirmed the frozen files and manifest were unchanged. The earlier README is an intact prefix. [Build ignore rules](../build/.gitignore) keep the generated CSVs local.

Work stops at Stage 3. No figures, formal benchmark, AI extraction, commits, pushes or publication were performed.
