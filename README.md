# Synthetic microscopy inventories

Stage 1 simulates equipment, listings and documentation at eight fictional facilities. No facility represents an actual institution. Product labels are real. All installations, components, frequencies and reporting choices are synthetic.

Run from the project root with Python 3.10+ and the standard library. The generator replaces the four named CSVs in the selected directory. Use a separate directory for experiments.

```sh
python3 -m synthetic.generate_inventory --config config/generation.json --output-dir data/ground_truth
python3 -m unittest discover -s tests -v
```

Omit `--seed` to use the configured seed. An integer override applies to one run only. The tests use temporary directories and require no private files or network. Ruff and Pyright are optional development checks.

- [Input contract](docs/stage_1_specification.md) and [simulation parameters](config/generation.json)
- [Data dictionary and scientific assumptions](docs/synthetic_data_specification.md) and [catalogue](config/equipment_catalogue.json)
- [Stage 1 review, commands and realized distributions](docs/stage_1_review.md)
- [Generated ground truth](data/ground_truth/)

Keep these CSVs separate from any future acquisition inputs. Stage 1 ends at review. Further work requires Antoine's approval.

## Stage 2 local websites

Stage 1 is approved and frozen. Keep the existing CSVs unchanged. From the project root, generate the eight fixtures, run the acceptance suite and serve only the public directory on loopback.

```sh
python3 -m synthetic.generate_websites --config config/websites.json --truth-dir data/ground_truth --output-dir websites --evaluation-dir data/website_truth
python3 -m unittest discover -s tests -v
python3 -m http.server 8000 --bind 127.0.0.1 --directory websites
```

Open [the local index](http://127.0.0.1:8000/) and stop the server with Ctrl+C. The HTTP test uses its own temporary loopback port and closes it. Check for a skipped test if the environment restricts local sockets.

Generation verifies the four input hashes. Use separate, fresh output and evaluation directories for experiments. Identical runs can reuse their existing files. The generator rejects symlinks, overlapping roots, changed files and unrelated content. Keep `data/website_truth/` and `data/ground_truth/` outside the served tree and out of any future acquisition code.

See the [Stage 2 review](docs/stage_2_review.md) for examples and verification. Stage 2 ends at review.

## Stage 3 reconstruction

Use an environment with the [runtime dependencies](requirements.txt) installed. From the project root, run acquisition and then the separate evaluation suite. Both need ephemeral HTTP sockets on 127.0.0.1.

```sh
python run_pipeline.py --config config/extraction.json --build-dir build/stage3
python -m unittest discover -s tests -v
```

The runner accepts a new or empty directory directly under `build/`. For a repeat run, choose a fresh name such as `build/stage3-repeat`. Keep [build/.gitignore](build/.gitignore) in place. The evaluator runs production in fresh directories and checks the delivered `build/stage3/` if present.

See the [Stage 3 review](docs/stage_3_review.md), [output dictionary](docs/stage_3_dictionary.md) and [specification](docs/stage_3_specification.md). Stage 3 stops for Antoine's review.

## Stage 4 analytical figures

With the approved nine CSVs in `build/stage3/` and the [visualization dependency](requirements-visualization.txt) installed, run the following from the project root using a fresh destination.

```sh
python create_figures.py --config config/visualization.json --input-dir build/stage3 --build-dir build/stage4
```

The runner verifies all nine hashes before and after generation. It writes four plotting tables and five synthetic figures in PNG and PDF, using the [bundled map](assets/NOTICES.md) offline. Use a new direct child such as `build/stage4-repeat` for another run. See the [Stage 4 review](docs/stage_4_review.md) for the figures, denominators and acceptance checks. Work stops here for Antoine's review.

## Stage 5 rule-based benchmark

The [Stage 5 review](docs/stage_5_review.md) reports 1,230/1,230 exact baseline fields and 200/300 exact valid challenge fields. The frozen extractor rejected all 20 unseen paraphrases and all 10 invalid cases. Run the offline benchmark from the project root using a fresh direct child of `build/`.

```sh
python run_benchmark.py --config config/benchmark.json --build-dir build/stage5-repeat
```

See the [specification](docs/stage_5_specification.md) and [delivered metrics](build/stage5/cohort_metrics.csv). Work stops at Stage 5 review.

## Stage 6A offline AI benchmark

**Implemented, independently validated and approved by Antoine on 2026-12-16.** Stage 6A is closed. The [approved configuration](config/ai_benchmark.json) disables live requests and selects no backend or model.

The harness isolates prediction from gold and historical results, validates responses and uses the frozen Stage 5 scorer. It covers the 70 challenge cases. Hybrid replay retains 40 complete rule predictions and uses 30 cached fallback attempts. The 246 website cases remain a rule-only reference. All AI and hybrid checks used artificial responses. No model performance, latency or cost was measured.

| Independent review | Outcome | Finding |
|---|---|---|
| 1 | FAIL | Credential echoes, worker file access, deployment identity, oversized diagnostics, HTTP handling and cache integrity required corrections. |
| 2 | FAIL | Standalone replay accepted altered gold. Incomplete HTTP transfers and nonfinite JSON constants could earn scoring credit. |
| 3 | PASS | All six findings were resolved. Altered gold stopped replay before any output. Malformed exchanges earned zero credit, and complete reviews retained credit. |

### Final verification

- All 67 tests passed (46 earlier and 21 Stage 6), with no failures, errors or skips. Ruff lint and formatting passed for 62 source files. Pyright reported zero diagnostics. Git whitespace checks passed.
- All 45 frozen hashes and the separate [prompt](benchmark_fixtures/ai_extraction_prompt.txt) hash matched. All 182 original files were unchanged during implementation and validation. The third review preserved all 225 files in its entry snapshot.
- All seven deterministic Stage 5 tables and all 15 mock replay tables reproduced byte for byte. The rule benchmark reproduced 1,230/1,230 baseline field matches, 200/300 valid challenge field matches, 40/60 target matches, 40/60 exact valid cases and 10/10 correct invalid dispositions.

### Stage 6A limitations

Worker isolation was verified on macOS ARM64. Provider identifiers alone cannot establish a model revision. Replay cannot recover discarded HTTP framing or envelope fields. A receipt detects drift only while its hashes remain trustworthy. Replacing both the log and its receipt can defeat that check.

The 60 valid cases are paired variants of 20 examples. Of 300 field slots, 240 are marked Not reported. Evidence checks establish substring traceability only. Any future model-selection pilot must use separate examples. Live work requires explicit owner approval of the deployment and budget. See the [Stage 6 specification](docs/stage_6_specification.md) and [setup and authorization guide](docs/stage_6_setup.md).

## Stage 6B Apple Private Cloud Compute benchmark

**Antoine approved the Apple PCC experiment, Figure 6 and scientific review. This experiment is closed.** Stage 6 remains open for separately authorized model comparisons.

| Method | Joint fields | Target fields | Exact cases | Valid cases covered | Correct invalid dispositions |
|---|---:|---:|---:|---:|---:|
| Python | 200/300 | 40/60 | 40/60 | 40/60 | 10/10 |
| PCC-only | 244/300 | 50/60 | 47/60 | 50/60 | 5/10 |
| Hybrid replay | 283/300 | 57/60 | 55/60 | 57/60 | 5/10 |

Python handled all controls and formatting variants. PCC recovered 15 exact cases on the 20 unseen paraphrases. No method accepted an invalid input. Five invalid inputs triggered validator failures instead of explicit PCC reviews.

The single live run on 2026-12-16 completed 70 exchanges with 50 validated extractions, five reviews and 15 validator failures. The provider reported 51,146 tokens. Median request latency was 1.475 seconds. Hybrid replay reused 30 cached attempts without separate live timing.

On 2026-12-17 the owner verified all 15 analytical CSVs byte for byte. An independent offline replay matched both sets of tables. The request log remained unchanged. This verifies scoring from cached responses. A single run on paired synthetic examples cannot establish repeatability of inference or real-world performance.

[Scientific review and aggregate tables](docs/stage_6_review.md) · [Figure 6 PDF](docs/results/stage6/apple-pcc/figures/figure6_pcc_benchmark.pdf) · [Figure 6 PNG](docs/results/stage6/apple-pcc/figures/figure6_pcc_benchmark.png) · [Error taxonomy](docs/results/stage6/apple-pcc/tables/error_taxonomy.csv) · [Offline reproduction instructions](docs/stage_6_review.md#reproduce-the-analysis-offline)
