# Preserved results

[Project overview and reproduction](../../README.md) · [SHA-256 manifest](SHA256SUMS)

These 41 files are byte-for-byte copies of the approved outputs. The seven figures each have a vector PDF and a 300 dpi PNG. All results concern fictional facilities. The references to `build/` in earlier reviews describe local run directories. Use the links below in a fresh clone.

## Figures

| Figure | Subject | PDF | PNG | Supporting tables |
|---|---|---|---|---|
| 1 | Facilities and equipment counts | [PDF](stage4/figures/figure1_europe_facilities.pdf) | [PNG](stage4/figures/figure1_europe_facilities.png) | [Facility counts](stage4/tables/facility_counts.csv) |
| 2 | Visible technology categories | [PDF](stage4/figures/figure2_technologies_by_facility.pdf) | [PNG](stage4/figures/figure2_technologies_by_facility.png) | [Technology counts](stage4/tables/technology_by_facility.csv) |
| 3 | Technology shares within facilities | [PDF](stage4/figures/figure3_technologies_percentage_by_facility.pdf) | [PNG](stage4/figures/figure3_technologies_percentage_by_facility.png) | [Technology shares](stage4/tables/technology_by_facility.csv) |
| 4 | Manufacturer labels | [PDF](stage4/figures/figure4_manufacturer_distribution.pdf) | [PNG](stage4/figures/figure4_manufacturer_distribution.png) | [Manufacturer counts and shares](stage4/tables/manufacturer_by_facility.csv) |
| 5 | Documentation of applicable fields | [PDF](stage4/figures/figure5_metadata_completeness.pdf) | [PNG](stage4/figures/figure5_metadata_completeness.png) | [Field counts and percentages](stage4/tables/metadata_by_facility.csv) |
| 6 | Apple PCC experiment | [PDF](stage6/apple-pcc/figures/figure6_pcc_benchmark.pdf) | [PNG](stage6/apple-pcc/figures/figure6_pcc_benchmark.png) | [PCC tables](#apple-pcc) |
| 7 | Five extraction methods | [PDF](stage6/comparison/figures/figure7_benchmark_comparison.pdf) | [PNG](stage6/comparison/figures/figure7_benchmark_comparison.png) | [Comparison tables](#five-method-comparison) |

## Inventory and analytical tables

The [Stage 3 review](../stage_3_review.md) links to `build/stage3/`. The four integrated tables used for analysis are [facilities](stage3/tables/facilities.csv), [distinct equipment](stage3/tables/equipment.csv), [visible technology associations](stage3/tables/technology_associations.csv) and [instrument metadata](stage3/tables/equipment_metadata.csv). See the [data dictionary](../stage_3_dictionary.md) for units of observation. The acquisition command rebuilds all nine Stage 3 tables, including the crawl log, raw and normalized listings, listing metadata and equipment mapping.

For the [Stage 4 review](../stage_4_review.md), use [figures](stage4/figures/) and [tables](stage4/tables/) in place of `build/stage4/figures/` and `build/stage4/tables/`. File names are unchanged. See the [map and font notices](../../assets/NOTICES.md).

## Python benchmark

The [Stage 5 review](../stage_5_review.md) uses local paths under `build/stage5/`.

| Result | Preserved CSV |
|---|---|
| Reconciliation against inventory truth | [Inventory reconciliation](stage5/tables/inventory_reconciliation.csv) |
| Accuracy and coverage | [Cohort metrics](stage5/tables/cohort_metrics.csv) · [Field metrics](stage5/tables/field_metrics.csv) |
| Failure counts | [Error taxonomy](stage5/tables/error_taxonomy.csv) |
| Local parser timings | [Measured repetitions](stage5/tables/timing_runs.csv) · [Medians](stage5/tables/timing_summary.csv) |

For the review's per-record links to `predictions.csv`, `case_scores.csv` and `field_scores.csv`, follow the [offline rebuild](../../README.md#reproduce-the-analysis). These deterministic files are produced locally. New timing measurements will vary. Completing the rebuild restores the historical local links in the Stage 3–5 reviews.

## Apple PCC

[Approved experiment](../stage_6_review.md) · [Error taxonomy](stage6/apple-pcc/tables/error_taxonomy.csv)

| Method | Cohorts | Fields |
|---|---|---|
| Python | [Cohorts](stage6/apple-pcc/tables/rule/cohort_metrics.csv) | [Fields](stage6/apple-pcc/tables/rule/field_metrics.csv) |
| Apple PCC | [Cohorts](stage6/apple-pcc/tables/ai/cohort_metrics.csv) | [Fields](stage6/apple-pcc/tables/ai/field_metrics.csv) |
| Python + PCC | [Cohorts](stage6/apple-pcc/tables/hybrid/cohort_metrics.csv) | [Fields](stage6/apple-pcc/tables/hybrid/field_metrics.csv) |

## Five-method comparison

[Approved comparison](../stage_6c_review.md) · [Qwen4 deployment record](../stage_6c_qwen4.md)

- [Cohort accuracy, coverage and dispositions](stage6/comparison/tables/cohort_metrics.csv)
- [Field accuracy](stage6/comparison/tables/field_metrics.csv)
- [Accuracy by gold status](stage6/comparison/tables/status_metrics.csv)
- [Error taxonomy](stage6/comparison/tables/error_taxonomy.csv)
- [Paired case outcomes](stage6/comparison/tables/paired_cases.csv)
- [Request timings, token counts and fallback subsets](stage6/comparison/tables/request_resources.csv)

The two Stage 6 reviews describe offline replay with separately retained execution archives. The repository includes no raw model responses, private execution bundles or credentials.
