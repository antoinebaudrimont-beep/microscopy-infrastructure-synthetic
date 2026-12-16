# Stage 5 review — frozen rule-based extraction

**The extractor returned all five fields correctly for 40 of 60 valid challenge cases (66.7%).** It handled every control and formatting variant, then rejected all 20 unseen paraphrases. Every field it returned matched the gold. Conditional accuracy alone would hide the loss of coverage.

## Results

| Cohort | Status | Joint status and value | Target joint | Cases covered | Exact cases | Joint among returned |
|---|---:|---:|---:|---:|---:|---:|
| Synthetic website baseline | 1,230/1,230 | 1,230/1,230 | — | 246/246 | 246/246 | 1,230/1,230 |
| Control | 100/100 | 100/100 | 20/20 | 20/20 | 20/20 | 100/100 |
| Formatting variant | 100/100 | 100/100 | 20/20 | 20/20 | 20/20 | 100/100 |
| Unseen wording | 0/100 | 0/100 | 0/20 | 0/20 | 0/20 | Undefined (0 returned) |
| **Valid fixtures** | **200/300** | **200/300** | **40/60** | **40/60** | **40/60** | **200/200** |

Across the valid fixtures, 20 case failures account for all 100 missing fields. Each of the five fields had 40/60 joint matches, 8/12 target matches and 20 unavailable predictions. Baseline and valid fixtures had zero wrong returned fields, extra predictions, unsupported positives or wrong reported values. No baseline field was missing.

The [inventory reconciliation](../build/stage5/inventory_reconciliation.csv) linked 246 raw listings by source path and anchor to the website manifest, then by listing ID to reporting truth. The mapping agreed on 216 instruments and 236 distinct visible instrument–technology pairs. All 1,080 frozen integrated fields matched the union of documented listing outcomes and their evidence IDs. Separately, the new baseline predictions reproduced all 1,230 Stage 3 listing statuses, values and evidence spans.

### Where extraction failed

- **Formatting succeeded.** In B06 the variant used 0.640 µm for excitation and 0.775 µm for STED depletion. The extractor returned 640 and 775 nm in separate arrays. B17 retained the 20× air, NA 0.75 and 63× oil, NA 1.4 objective tuples.
- **Unseen wording failed.** Nineteen cases raised `ValueError` for an unknown statement, including B05, “Three excitation lines are available at 405, 488 and 561 nm.” B11 began with “Illumination” and raised an unsupported illumination error on “is supplied by a fixed laser”. That rejection also lost the deliberately omitted camera target. Each rejection lost all five predictions.
- **Invalid inputs were scored separately.** All 10/10 were rejected via `ValueError`, with zero reviewed and zero accepted. The extractor has no built-in review status. Three repeated fields (X01, X05, X07), two incomplete labels (X02, X06), a reversed interval (X03), a power unit (X04), an unknown detector (X08) and two invalid objectives (X09, X10) triggered exceptions. No normalized values were assigned. The same exception mechanism also rejected valid paraphrases.

[Predictions and diagnostics](../build/stage5/predictions.csv) preserve 1,430 returned fields and 30 fieldless rejection records. [Case scores](../build/stage5/case_scores.csv) cover 316 attempts. [Field scores](../build/stage5/field_scores.csv) cover 1,530 expected outcomes. See [cohort metrics](../build/stage5/cohort_metrics.csv), [field metrics](../build/stage5/field_metrics.csv) and [error counts](../build/stage5/error_taxonomy.csv). Case counts group by target and field counts by scored field. These count the same failures at two levels.

## Interpretation and scoring

The 60 valid cases are three paired forms of 20 independently authored examples, four per target field. Formatting changes stay within familiar conventions. Unseen wording tests paraphrases. The baseline uses generated descriptions from the original synthetic websites. These fixed cases cannot establish accuracy on real websites or new layouts.

Each valid cohort has 14 Reported, 3 Explicitly no, 80 Not reported and 3 Not applicable gold fields. Four of its 20 targets are deliberate omissions. For example, B03 and B09 use the same control text with different targets. Both report the camera and omit illumination. This overlap and the high omission count limit the interpretation of aggregate scores. No inconsistent gold labels were identified.

- Status and joint accuracy use all five expected slots per valid case. Target accuracy uses one designated slot per valid fixture. The baseline has no target. A rejection contributes one failed case and five missing slots, including any expected `Not reported` slots. A returned `Not reported` is a domain status.
- Coverage requires all five expected fields. Exact cases require all five joint matches and no extras. Conditional joint accuracy uses only returned expected slots. Empty rate cells mark undefined or inapplicable ratios. Invalid cases contribute only to disposition accuracy.
- The [scorer](../benchmark/scoring.py) compares JSON numbers numerically. Unordered arrays retain whole interval pairs and objective tuples. Duplicate members fail comparison. Discrete excitation, excitation ranges and depletion remain distinct. All non-Reported statuses require empty values. Predicting Reported against any other status counts as an unsupported positive.

## Parsing time

Medians from the delivered run, with throughput rounded to the nearest attempted record per second.

| Cohort | Records per pass | Median ms per pass | Records/s |
|---|---:|---:|---:|
| Baseline | 246 | 5.383958 | 45,691 |
| Control | 20 | 0.130875 | 152,818 |
| Formatting variant | 20 | 0.130666 | 153,062 |
| Unseen wording | 20 | 0.098750 | 202,532 |
| Invalid | 10 | 0.063292 | 157,998 |

The [prediction pass](../benchmark/predict.py) prepared input rows in memory, ran one untimed warm-up per cohort and retained those outputs for scoring. Five further passes per cohort used `time.perf_counter()` around the complete loop of frozen `src.metadata.extract` calls, including result collection and exception handling. The timer excluded imports, generation, server startup, input preparation, file I/O, hashing, formatting captured exceptions for CSV, logging, gold loading and scoring. Predictions were written before the evaluator loaded labels. No text was revised or retried for scoring.

[Raw durations](../build/stage5/timing_runs.csv) and [medians](../build/stage5/timing_summary.csv) are in seconds. Throughput divides records per pass by the median duration. These short runs are sensitive to machine load. The last two cohorts measure early rejection throughput. They produced no extracted fields.

## Reproduction and acceptance

Tested on macOS 27.2.1 arm64 with Python 3.15.2, requests 2.34.2 and beautifulsoup4 4.15.0. Earlier tests used Matplotlib 3.11.2, NumPy 2.5.4 and Pillow 13.0.0. Stage 5 adds no runtime dependencies. The delivered Stage 3 and Stage 4 directories were present. The benchmark needed no server. Earlier HTTP tests require temporary loopback ports on 127.0.0.1.

Commands run from the project root, with the temporary cache path expressed using the original directory template. Choose unused names when repeating.

```sh
export PATH="$HOME/venvs/course/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR="$(mktemp -d /private/tmp/stage5.XXXXXXXX)/mpl"
python run_benchmark.py --config config/benchmark.json --build-dir build/stage5-check
python run_benchmark.py --config config/benchmark.json --build-dir build/stage5
diff -qr -x 'timing_*.csv' build/stage5-check build/stage5
python -m unittest discover -s tests -v
ruff check .
ruff format --check .
pyright --pythonpath "$(which python)" run_pipeline.py create_figures.py run_benchmark.py benchmark src tests synthetic
```

- **46 tests passed** in 13.397 s, with no failures, errors or skips. This includes 36 earlier tests and 10 new [scoring](../tests/test_stage5_scoring.py) and [acceptance](../tests/test_stage5_acceptance.py) tests. The initial restricted run had three errors and one skip from blocked loopback binds. The full rerun with loopback access passed. Ruff 0.17.5 lint and formatting passed. The final formatting check covered 50 files. Pyright 1.1.414 reported zero errors, warnings or information messages.
- **Isolation.** An isolated interpreter with only the required modules, raw listings and input fixtures ran all 1,896 calls (316 records × 6). An audit hook blocked socket events, original project reads and gold file access. The extractor received only the ID and technical text row plus the configured field list. The [runner](../run_benchmark.py) hashes files as bytes for integrity before parsing. Only the evaluator loads expected outcomes.
- **Reproduction.** Both fresh CLI runs produced byte-identical copies of all seven non-timing CSVs. The suite also compared a fresh temporary run with the delivery. An attempted reuse of the occupied destination exited 1. All delivered CSVs use UTF-8 without BOM and LF endings.
- **Preservation.** The initial SHA-256 snapshot covered 124 tracked files, 23 generated Stage 3 and 4 products and four supplied Stage 5 files. All 150 files other than the appended README matched after testing. The original README bytes remain an intact prefix. Both fixture hashes and all 33 frozen hashes in the [benchmark configuration](../config/benchmark.json) matched. The existing AGENTS.md changes were preserved.

Stopped at Stage 5 review. No parser changes, AI calls, external requests, private project access, commits, pushes or publication.
