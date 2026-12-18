# Microscopy Infrastructure Data Analytics

*End-to-end data engineering, web scraping and AI-assisted metadata extraction.*

## Project overview

How many distinct microscopes do 246 web listings describe? How much can we learn about them when specifications are missing or phrased differently?

I built a Python pipeline that scraped **66 HTML pages** across **8 fictional research facilities** and resolved the listings into **216 unique instruments**. The sites documented 73.4% of applicable specifications. In a separate benchmark of **5 extraction approaches**, Python with Apple Private Cloud Compute (PCC) achieved the highest joint field accuracy at **94.3%**.

[7 analytical figures and 27 tables](docs/results/README.md) · [Benchmark review](docs/stage_6c_review.md) · [Reproduce the analysis](#reproduce-the-analysis)

## Dataset and workflow

A [seeded generator](synthetic/generate_inventory.py) created the inventory independently of real facility records. Product names and cities provide context. Equipment assignments, capabilities and omissions are simulated. Generating the [reference data](data/ground_truth/) first made it possible to measure extraction errors separately from gaps in documentation.

1. **Acquire.** Crawl eight [local websites](websites/) with tables, cards, pagination and detail pages. Keep the source page, anchor and original description for each listing.
2. **Normalize and deduplicate.** Standardize manufacturer and model names, units and technical values. Match station labels within each facility to resolve 20 cross-listings and 10 duplicates while retaining visible technology categories.
3. **Validate.** Compare listing links, field statuses, values and evidence against withheld ground truth. All [1,080 integrated fields](docs/results/stage5/tables/inventory_reconciliation.csv) matched, including correctly identified omissions.

## Key findings

### Figure 2 — Technology distribution

![Technology counts by fictional facility, with confocal and widefield the two largest categories](docs/results/stage4/figures/figure2_technologies_by_facility.png)

Confocal (47) and widefield (40) led the 236 visible technology associations. One instrument can appear in several categories, so adding category counts would overstate inventory size.

### Figure 5 — Metadata completeness

![Documentation rates by facility and technical field, distinguishing missing specifications from fields that do not apply](docs/results/stage4/figures/figure5_metadata_completeness.png)

Of 996 applicable fields, 585 contained values and 146 explicitly stated that a feature was absent. The remaining 265 were undocumented. Excluding 84 inapplicable fields kept them from lowering the completeness rate. These rates describe website reporting only.

### Figure 7 — Comparative AI extraction benchmark

![Joint accuracy, valid-case coverage and invalid-input handling for Python, cloud PCC, local Qwen4 and two hybrids](docs/results/stage6/comparison/figures/figure7_benchmark_comparison.png)

Python handled all controls and formatting changes but rejected every unseen paraphrase. Using PCC for cases Python declined increased coverage from 40 to 57 of 60 valid descriptions.

| Extraction approach | Joint field accuracy | Valid cases covered | Invalid inputs correctly handled |
|---|---:|---:|---:|
| Rule-based Python | 66.7% | 40/60 | 10/10 |
| Local Qwen4 | 70.0% | 42/60 | 9/10 |
| Apple Private Cloud Compute | 81.3% | 50/60 | 5/10 |
| Python + Qwen4 | 88.3% | 53/60 | 9/10 |
| Python + Apple PCC | **94.3%** | **57/60** | 5/10 |

**Joint accuracy** counts correct status and value across all 300 expected fields, including missing predictions in the denominator. **Conditional accuracy** counts only returned fields. Python + Qwen4 got all 265 returned fields right but left 35 unanswered. Coverage requires all five fields. No method accepted an invalid input. Only explicit rejection or a valid review request earned credit.

Python alone needed no model calls. Across 70 live requests each, summed request time was 106 seconds for cloud PCC and 543 seconds for local Qwen4 via oMLX. Each hybrid reused 30 cached responses. Its [resource estimates](docs/results/stage6/comparison/tables/request_resources.csv) exclude routing and parsing time.

## Limitations

The synthetic benchmark used frozen inputs, three versions of 20 examples and ten invalid descriptions. Of 300 expected fields, 240 were undocumented. Each model ran once on a different deployment. No predictions were manually corrected. The results do not establish generalization to real inventories or a hardware-independent speed ranking.

The complete raw AI execution archives are retained privately. Cached replay reproduced all 15 evaluation CSVs per experiment byte for byte. This verifies scoring from saved responses. It does not establish inference repeatability. A public clone alone cannot perform full cached replay.

## Reproduce the analysis

**Technical stack** — Python 3.11+, Requests, Beautiful Soup, CSV, JSON, Matplotlib and unittest. The suite contains **71 automated tests**. Native isolation checks require macOS sandbox support. Website tests use temporary loopback ports.

Verify the preserved results from the repository root with `shasum -a 256 -c docs/results/SHA256SUMS`.

<details>
<summary>Rebuild the inventory, exploratory figures and Python benchmark</summary>

Use a fresh clone and virtual environment. The benchmark checks frozen dependency hashes. Rendering may vary by environment. The reference environment used Python 3.15.2 on macOS ARM64.

```sh
python -m pip install -r requirements.txt -r requirements-visualization.txt
python run_pipeline.py --config config/extraction.json --build-dir build/stage3
python create_figures.py --config config/visualization.json --input-dir build/stage3 --build-dir build/stage4
python run_benchmark.py --config config/benchmark.json --build-dir build/stage5
python run_ai_benchmark.py --config config/ai_benchmark.json --build-dir build/stage6 --prepare-only
python -m unittest discover -s tests -v
```

The AI step prepares inputs offline. Tests use mock responses. Figures 6 and 7 and their approved tables are included in the [results index](docs/results/README.md).

</details>

## Technical documentation

[Dataset design](docs/synthetic_data_specification.md) · [Data dictionary](docs/stage_3_dictionary.md) · [Validation](docs/stage_3_review.md) · [Exploratory analysis](docs/stage_4_review.md) · [Python benchmark](docs/stage_5_review.md) · [AI scoring protocol](docs/stage_6_specification.md) · [PCC results](docs/stage_6_review.md) · [Five-method comparison](docs/stage_6c_review.md)

## License

Copyright (c) 2026 Antoine Baudrimont. The [MIT License](LICENSE) covers the author's original project materials. Third-party software, geographical data, fonts, manufacturer trademarks and model weights remain subject to their respective rights and terms. See the [map, font and palette notices](assets/NOTICES.md) and [DejaVu license](assets/DejaVu.txt).
