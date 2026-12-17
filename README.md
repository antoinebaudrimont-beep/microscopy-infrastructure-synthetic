# Synthetic microscopy infrastructure analytics

How reliably can software reconstruct a microscopy inventory from public descriptions when one instrument appears in several listings, some specifications are missing and sites use different wording?

This project follows 246 listings across eight fictional facilities from HTML acquisition to a verified inventory and a comparison of five extraction methods. Synthetic data make the underlying instrument identities, documented omissions and expected answers known in advance. This lets us measure linkage and extraction errors without disclosing real facility records. Product names and city locations provide context. Equipment assignments, capabilities and reporting patterns are simulated.

**The experimental phase is complete.** The owner approved the Apple PCC experiment and the final Qwen4 comparison. No further model runs are planned.

[All seven figures and 27 tables](docs/results/README.md) · [Comparative review](docs/stage_6c_review.md) · [Reproduction](#reproduce-the-analysis)

## From websites to instruments

1. **Generate the reference inventory.** A seeded [generator](synthetic/generate_inventory.py) assigns equipment and technical attributes using a [product catalogue](config/equipment_catalogue.json). The [data specification](docs/synthetic_data_specification.md) defines the relationships and assumptions.
2. **Publish synthetic listings locally.** Eight [website fixtures](websites/) present the descriptions through tables, cards, detail pages, pagination and other layouts. The acquisition pipeline serves only this tree on loopback. Ground truth stays outside it.
3. **Normalize and link.** The [pipeline](run_pipeline.py) preserves source paths, page anchors and raw descriptions. It normalizes product labels, units and technical values, then links listings by facility and station label. Multiple listings may describe one instrument. Category membership comes from visible listings.
4. **Validate independently.** The evaluator uses [listing locations](data/website_truth/) and [reference tables](data/ground_truth/) to check coverage, duplicate resolution, field statuses, values and evidence. The AI prediction worker receives the frozen prompt and individual descriptions. It cannot read gold or earlier predictions. Hybrid routing uses Python acceptance alone.

## Inventory findings

| Measure | Result |
|---|---:|
| Synthetic HTML pages collected | 66 |
| Listings linked to distinct instruments | 246 → 216 |
| Cross-listings and duplicate listings resolved | 20 and 10 |
| Visible instrument–technology associations | 236 |
| Listing fields matching ground truth | 1,230/1,230 |
| Integrated instrument fields matching ground truth | 1,080/1,080 |
| Documented applicable instrument fields | 731/996 (73.39%) |

Confocal and widefield microscopy accounted for 47 and 40 visible associations respectively. An instrument can contribute to multiple categories. The inventory includes 585 reported values and 146 explicit statements of absence. A further 265 applicable fields lacked documentation. The remaining 84 fields were explicitly inapplicable and excluded from the completeness denominator.

An extractor can correctly recognize an omission. That is why complete agreement with synthetic ground truth can coexist with 73.39% documentation coverage. **Publicly available metadata completeness does not measure the completeness of internal institutional documentation.**

Manufacturer counts describe labels in this simulated inventory. They do not measure endorsement or purchasing preference. Historical labels may require normalization, particularly Olympus and Evident. The approved analysis preserves the original labels separately, with 57 Olympus and 13 Evident instruments. No historical reassignment was made.

[Inventory tables](docs/results/README.md#inventory-and-analytical-tables) · [Figures 1–5](docs/results/README.md#figures) · [Map and font notices](assets/NOTICES.md)

## Extraction benchmark

The challenge contains 20 underlying examples, each expressed as a control, a formatting variant and an unseen paraphrase, plus ten invalid descriptions. Every valid case has five fields and one designated target. A joint match requires correct status and value. Coverage requires all five fields. Exact cases require five joint matches with no extras. A missing prediction loses all five fields.

![Figure 7. Field accuracy, valid-case coverage and invalid dispositions for five extraction methods](docs/results/stage6/comparison/figures/figure7_benchmark_comparison.png)

| Method | Joint fields | Target | Exact cases | Covered | Correct invalid dispositions |
|---|---:|---:|---:|---:|---:|
| Deterministic Python | 200/300 (66.7%) | 40/60 | 40/60 | 40/60 | 10/10 |
| Apple Private Cloud Compute | 244/300 (81.3%) | 50/60 | 47/60 | 50/60 | 5/10 |
| Local Qwen4 via oMLX | 210/300 (70.0%) | 42/60 | 42/60 | 42/60 | 9/10 |
| Python + PCC | 283/300 (94.3%) | 57/60 | 55/60 | 57/60 | 5/10 |
| Python + Qwen4 | 265/300 (88.3%) | 53/60 | 53/60 | 53/60 | 9/10 |

Python handled all controls and formatting variants, then rejected all 20 unseen paraphrases. PCC recovered 15 exact paraphrases and Qwen4 recovered 13. Python + PCC achieved the highest coverage. Python + Qwen4 matched every returned field (265/265) and correctly handled nine invalid inputs.

No method accepted an invalid input. Only an explicit rejection or valid review earns disposition credit. Five PCC responses to invalid inputs failed validation. One Qwen4 response included prose and fenced JSON, which prevented review credit. Qwen4 also requested review on 16 valid inputs. These were withheld predictions, with no human corrections.

### Computational trade-offs

| Request set | Calls | Reported tokens | Summed request time | Median request time |
|---|---:|---:|---:|---:|
| Apple PCC live | 70 | 51,146 | 105.978 s | 1.475 s |
| Local Qwen4 live | 70 | 48,543 | 542.622 s | 7.549 s |
| PCC fallback subset | 30 | 21,702 | 43.921 s | 1.475 s |
| Qwen4 fallback subset | 30 | 20,526 | 218.568 s | 7.449 s |

Each hybrid retained 40 Python results and reused cached responses for the remaining 30 cases. The fallback rows overlap the live totals. They estimate model demand from recorded calls and exclude parsing and routing. No end-to-end hybrid timing was measured. Python alone required no model requests. Its [local parsing times](docs/results/stage5/tables/timing_summary.csv) have a different measurement boundary.

The 246-listing baseline was evaluated with Python only. The 60 valid challenge cases share 20 underlying examples and 240 of 300 expected fields are Not reported. One run per model, different deployments and provider-reported identifiers limit interpretation. These results cannot establish real-world performance, inference repeatability, cost savings or a general ranking of models.

[Stage 5 benchmark](docs/results/README.md#python-benchmark) · [PCC review and Figure 6](docs/stage_6_review.md) · [Qwen4 and PCC comparison](docs/stage_6c_review.md) · [Figure 7 PDF](docs/results/stage6/comparison/figures/figure7_benchmark_comparison.pdf)

## Reproduce the analysis

The [results index](docs/results/README.md) works in a fresh clone without starting a server or supplying credentials. Verify the 41 preserved files from the repository root with `shasum -a 256 -c docs/results/SHA256SUMS`.

For the full local rebuild, use Python 3.11 or newer in a virtual environment with the [runtime](requirements.txt) and [plotting](requirements-visualization.txt) dependencies. Verification used Python 3.15.2 on macOS ARM64. Native isolation tests require macOS sandbox support. Website tests need temporary loopback ports. Exact figure hashes can depend on the rendering environment.

### Stage 3 reconstruction

Start from a fresh clone with the tracked websites and no Stage 3–5 output directories. The commands below use the ignored `build/` directory. If you set `MPLCONFIGDIR` manually, keep the font cache outside the checkout and its parent directory so the isolation test can access it.

```sh
python -m pip install -r requirements.txt -r requirements-visualization.txt
python run_pipeline.py --config config/extraction.json --build-dir build/stage3
```

### Figures, benchmark and tests

After reconstruction, run the following in order. Stage 6 prepares the input bundle offline and uses mocked HTTP in tests.

```sh
python create_figures.py --config config/visualization.json --input-dir build/stage3 --build-dir build/stage4
python run_benchmark.py --config config/benchmark.json --build-dir build/stage5
python run_ai_benchmark.py --config config/ai_benchmark.json --build-dir build/stage6 --prepare-only
python -m unittest discover -s tests -v
```

The benchmark verifies its dependencies against frozen hashes. Use a fresh checkout for repeat builds. Earlier reviews link to these local output paths. The index maps them to tracked copies and identifies the intermediate files produced only during reconstruction. See [Stage 1](docs/stage_1_review.md) and [Stage 2](docs/stage_2_review.md) for optional regeneration of the fixtures in separate destinations.

With Ruff and Pyright available, run the development checks from the same environment.

```sh
ruff check .
ruff format --check .
pyright --pythonpath "$(which python)" *.py ai_benchmark benchmark src synthetic tests tools
```

### AI experiment record

The [Stage 6 specification](docs/stage_6_specification.md), [offline setup](docs/stage_6_setup.md) and [Qwen4 preparation record](docs/stage_6c_qwen4.md) describe the frozen contract and isolation boundary. The owner approved Stage 6A on 2026-12-16 after independent reviews of FAIL, FAIL and PASS. Corrections covered credential handling, worker isolation, model identity, diagnostic limits, HTTP framing and cache integrity. All 67 tests at that checkpoint passed.

The [PCC figure script](create_benchmark_figure.py) and [comparison script](compare_stage6.py) verify archived responses and regenerate analytical outputs offline. Each experiment reproduced all 15 scoring tables byte for byte from its cache. This verifies cached analysis only. Raw logs and complete execution copies remain private. A clone contains the approved aggregates and figures, but full replay requires those separate archives. The [Qwen4 profile](config/qwen4_omlx.json) and [base configuration](config/ai_benchmark.json) both disable live requests.

[Stage 3 dictionary](docs/stage_3_dictionary.md) · [Reconstruction review](docs/stage_3_review.md) · [Visualization review](docs/stage_4_review.md) · [Rule benchmark review](docs/stage_5_review.md)
