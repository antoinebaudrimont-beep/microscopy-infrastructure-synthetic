# Stage 6C review — Local Qwen4 and Apple PCC

**Python + PCC returned the most exact valid cases (55/60). Python + Qwen4 returned 53/60, with every returned field correct, and handled nine invalid inputs correctly compared with five for Python + PCC.** Python alone rejected all ten invalid inputs but also rejected every valid paraphrase. No method accepted an invalid input.

The owner completed one local Qwen4 run on 2026-12-17. This comparison uses that archive and the [approved Apple PCC experiment](stage_6_review.md) of 2026-12-16. Both hybrids reuse cached predictions. The owner approved this comparison and Figure 7 for preservation. The experimental phase is complete.

[Figure 7 PDF](results/stage6/comparison/figures/figure7_benchmark_comparison.pdf) · [Figure 7 PNG, 300 dpi](results/stage6/comparison/figures/figure7_benchmark_comparison.png) · [Offline analysis script](../compare_stage6.py)

## What the methods returned

| Method | Joint fields | Target fields | Exact cases | Valid cases covered | Joint among returned |
|---|---:|---:|---:|---:|---:|
| Python | 200/300 (66.7%) | 40/60 | 40/60 (66.7%) | 40/60 (66.7%) | 200/200 (100%) |
| Apple PCC | 244/300 (81.3%) | 50/60 | 47/60 (78.3%) | 50/60 (83.3%) | 244/250 (97.6%) |
| Local Qwen4 | 210/300 (70.0%) | 42/60 | 42/60 (70.0%) | 42/60 (70.0%) | 210/210 (100%) |
| Python + PCC | 283/300 (94.3%) | 57/60 | 55/60 (91.7%) | 57/60 (95.0%) | 283/285 (99.3%) |
| Python + Qwen4 | 265/300 (88.3%) | 53/60 | 53/60 (88.3%) | 53/60 (88.3%) | 265/265 (100%) |

Joint accuracy requires both status and normalized value to match. It includes all five expected fields per valid case. Target accuracy tests one designated field per case. Coverage requires a complete extraction. Exact cases require all five matches and no extras. A missing extraction loses five fields, including any expected omissions. Conditional accuracy considers only returned fields.

The hybrid retained Python's 40 complete cases and used the matching cached model outcome for the other 30. Routing used Python acceptance alone, before scoring. The 246 synthetic website cases remain a [Python-only reference](stage_5_review.md).

### Valid cohorts

Each cell gives **joint fields / 100**, **targets / 20**, **exact cases / 20** and **covered cases / 20**, in that order. The [cohort table](results/stage6/comparison/tables/cohort_metrics.csv) also includes conditional accuracy, counts of missing and wrong fields, and invalid dispositions.

| Method | Control | Formatting variant | Unseen wording |
|---|---:|---:|---:|
| Python | 100 · 20 · 20 · 20 | 100 · 20 · 20 · 20 | 0 · 0 · 0 · 0 |
| Apple PCC | 81 · 17 · 16 · 17 | 80 · 16 · 16 · 16 | 83 · 17 · 15 · 17 |
| Local Qwen4 | 75 · 15 · 15 · 15 | 70 · 14 · 14 · 14 | 65 · 13 · 13 · 13 |
| Python + PCC | 100 · 20 · 20 · 20 | 100 · 20 · 20 · 20 | 83 · 17 · 15 · 17 |
| Python + Qwen4 | 100 · 20 · 20 · 20 | 100 · 20 · 20 · 20 | 65 · 13 · 13 · 13 |

On unseen wording, conditional matches were 83/85 for PCC and 65/65 for Qwen4, identical to their corresponding hybrids. Python returned no fields in this cohort, so its conditional rate is undefined. Retaining Python on the two familiar cohorts recovered 11 complete cases for Qwen4. The Qwen4 fallback added 13 exact paraphrases to Python's 40 exact cases.

### Matches by field and gold status

The first number in each field cell is the joint match count out of 60. The second is the target match count out of 12. The [field table](results/stage6/comparison/tables/field_metrics.csv) includes each cohort separately.

| Method | Illumination | Wavelengths | Camera | Other detector | Objectives |
|---|---:|---:|---:|---:|---:|
| Python | 40 · 8 | 40 · 8 | 40 · 8 | 40 · 8 | 40 · 8 |
| Apple PCC | 49 · 12 | 48 · 9 | 49 · 8 | 49 · 9 | 49 · 12 |
| Local Qwen4 | 42 · 10 | 42 · 6 | 42 · 7 | 42 · 9 | 42 · 10 |
| Python + PCC | 56 · 12 | 56 · 11 | 57 · 11 | 57 · 11 | 57 · 12 |
| Python + Qwen4 | 53 · 11 | 53 · 10 | 53 · 10 | 53 · 10 | 53 · 12 |

| Gold status | Python | Apple PCC | Local Qwen4 | Python + PCC | Python + Qwen4 |
|---|---:|---:|---:|---:|---:|
| Reported | 28/42 | 42/42 | 33/42 | 42/42 | 39/42 |
| Explicitly no | 6/9 | 0/9 | 2/9 | 6/9 | 6/9 |
| Not reported | 160/240 | 194/240 | 168/240 | 226/240 | 212/240 |
| Not applicable | 6/9 | 8/9 | 7/9 | 9/9 | 8/9 |

The [status table](results/stage6/comparison/tables/status_metrics.csv) shows why Qwen4's perfect conditional accuracy needs context. It withheld 90 slots, including nine Reported and seven Explicitly no. Whole-case losses gave every field the same aggregate score, yet wavelength targets matched in only 6/12 cases. PCC returned all 42 Reported slots correctly but lost all nine Explicitly no slots to schema failures.

### Paired results

The two standalone models were both exact on 37 valid cases. PCC alone was exact on ten, Qwen4 alone on five, and neither on eight. The hybrids were both exact on 52. PCC fallback alone was exact on B02, B12 and B13 in unseen wording, while Qwen4 fallback alone was exact on B04 in that cohort. Neither hybrid was exact on the B07, B08, B10 or B15 paraphrases. These [paired counts](results/stage6/comparison/tables/paired_cases.csv) compare outcomes on the same inputs.

## Why the scores differ

| Method | Missing valid fields | Wrong returned fields | Unsupported positives | Correct invalid dispositions | Invalid validation failures | Accepted invalid |
|---|---:|---:|---:|---:|---:|---:|
| Python | 100 | 0 | 0 | 10/10 | 0/10 | 0/10 |
| Apple PCC | 50 | 6 | 1 | 5/10 | 5/10 | 0/10 |
| Local Qwen4 | 90 | 0 | 0 | 9/10 | 1/10 | 0/10 |
| Python + PCC | 15 | 2 | 1 | 5/10 | 5/10 | 0/10 |
| Python + Qwen4 | 35 | 0 | 0 | 9/10 | 1/10 | 0/10 |

Unsupported positives are a subset of wrong returned fields. All methods had zero extra fields and zero wrong values when both statuses were Reported. Status matches therefore equal joint matches throughout. The [error taxonomy](results/stage6/comparison/tables/error_taxonomy.csv) counts unavailable predictions once per case and errors in returned predictions once per field.

**Qwen4 reviewed many valid descriptions.** All 70 exchanges finished with `stop`. The validator accepted 42 complete predictions and 25 explicit reviews. Of those reviews, 16 concerned valid inputs (five controls, six formatting variants and five paraphrases) and nine concerned invalid inputs. Three responses had no parseable model disposition. The 16 valid reviews account for 80 missing fields and two malformed valid responses account for ten more.

- In B10 and B15 paraphrases, the review reasons cited sparse information about the remaining fields. The contract permits an omitted field to be returned as Not reported. A review instead withholds the entire case.
- Qwen4 reviewed all three B07 variants. For the paraphrase it questioned the type of excitation laser. PCC correctly extracted the 720–960 nm interval but inferred a pulsed laser without evidence of pulsing. Neither prediction was exact. Qwen4 avoided an unsupported positive at the cost of the other fields.
- All B08 variants also triggered reviews. The distinction between documented absence and missing documentation can be ambiguous, particularly when a paraphrase says wavelengths are not provided. The paired gold retained Explicitly no. No label was changed.
- B02 and B13 in unseen wording contained Markdown fences around the JSON. X02 included explanatory prose and a fenced review. All three failed strict JSON parsing. The validator recorded `invalid_json` and the frozen scorer grouped these failures as `parser_error`. The analysis did not remove the fences, salvage fields or credit the apparent intent.

**PCC had a different failure pattern.** It declared 65 acceptances and five reviews. The validator passed 50 extractions and five reviews, blocking 13 schema failures and two repeated-label ambiguities. Twelve responses used a non-null structure for a non-Reported field, including ten valid cases. X10 lacked a complete objective. On accepted cases, PCC extended B04's inapplicable illumination status to five omitted fields across two variants. Together with the B07 unsupported positive, this explains all six semantic errors. The hybrid retained the correct Python control, leaving two wrong returned fields.

**Invalid inputs receive separate credit.** Python rejected all ten through the same mechanism that also rejected the 20 valid paraphrases. A valid model review earns credit. A validator block alone earns none. Both models reviewed X03, X04, X06 and X09. Only PCC returned a compliant review for X02. Only Qwen4 did so for X01, X05, X07, X08 and X10, covering repeated or conflicting labels, an unknown detector and an incomplete objective. The hybrid routed all ten invalid inputs to fallback and inherited its dispositions. No human correction took place.

## Time and token use

| Request set | Calls | Prompt tokens | Completion tokens | Total tokens | Sum of seconds | Median seconds |
|---|---:|---:|---:|---:|---:|---:|
| Apple PCC live | 70 | 42,856 | 8,290 | 51,146 | 105.978 | 1.475 |
| Local Qwen4 live | 70 | 41,870 | 6,673 | 48,543 | 542.622 | 7.549 |
| PCC fallback subset | 30 | 18,392 | 3,310 | 21,702 | 43.921 | 1.475 |
| Qwen4 fallback subset | 30 | 17,964 | 2,562 | 20,526 | 218.568 | 7.449 |

Qwen4 request times ranged from 3.655 to 14.179 seconds, compared with 0.951 to 2.206 for PCC. The summed Qwen4 request time was 5.12 times the PCC total in these runs. Each interval includes transport, generation and validation through the decision, excluding the log write. The [resource table](results/stage6/comparison/tables/request_resources.csv) also gives cohort timings and token counts. Prompt and completion counts reconciled with reported totals on every call.

Each fallback subset contains 20 paraphrases and ten invalid inputs. That is 30/70 requests (42.9%) and 42.4% of PCC tokens or 42.3% of Qwen4 tokens. The Qwen4 subset supplied 13 accepted extractions, 14 reviews and three validation failures. The PCC subset supplied 17 extractions, five reviews and eight validation failures. Both subsets overlap the measured full runs. Replaying them required zero new calls.

These estimates sum measured model calls selected by Python acceptance. They omit local parsing, routing and potential changes to caching or server load in a different request sequence. Neither hybrid was timed end to end. Stage 5 measured local Python parsing separately. The two providers may tokenize the same prompt differently. No financial cost, energy use or human time saving was verified.

## Experiment and integrity record

The archived Qwen4 run began 2026-12-17 at 15:12:37 UTC. The manifest records Python 3.15.2, Darwin 27.3.0, arm64 and ten logical CPUs. [The qualification record](stage_6c_qwen4.md) identifies an Apple M2 Pro with 32 GB unified memory, oMLX 0.8.6rc2 and owner-supplied source `mlx-community/Qwen4-35B-A3B-oQ4e-mtp`. Reported server settings were an 8,192-token context window with SSD N-gram Offload, MoE Expert Offload and Lightning MTP enabled.

The live configuration matched the offline base plus the [Qwen4 profile](../config/qwen4_omlx.json) with live execution enabled in the separate copy. The endpoint hash matched `http://127.0.0.1:8000/v1/chat/completions`. The logged model ID matched `Qwen4-35B-A3B-oQ4e-mtp` exactly on all 70 replies, with no aliases. The manifest records temperature 0.5, top P 1.0, top K 20, a 4,096-token output limit, `enable_thinking=false` and a 300-second timeout. The bundled adapter sets `stream=false`. The 70 sequential attempts used the frozen prompt and individual descriptions, without retries or transport failures. No total token budget was recorded for local execution.

| Qwen4 artifact | SHA-256 |
|---|---|
| Execution configuration | `b7c5c56fd0609e2d91102c7efc4915f07fdc7260131315d88389a9c71fb17e81` |
| Manifest | `b18f0d372423870c17c8f3d6e65d563e0ed5e87aeb60ac9005334d97de41a5de` |
| Ordered request log | `cf4f383ebc4c964fce88a0f5d1d7af8f25d4c26cc28e659a69b59af6b8c72895` |
| Cache receipt | `1513b79f24270154ac3b69252fb82276ea56ed7d2bb9e39654ff9f6c8ccc911e` |
| Frozen prompt | `d9ea4e5667571b64f774ea10dd4c2af23dee3b02bebb490b69ca49da326b82db` |

Both execution copies and the working project passed all 45 frozen hashes and the separate prompt check. Replay verified the ordered descriptions, cache receipts, bundles and deployment settings. The independent Qwen4 replay reproduced all 15 CSVs byte for byte, covering predictions, case scores, field scores, cohort metrics and field metrics for three methods. A separate PCC replay also matched 15/15. All five Python tables matched between experiments. The six approved PCC aggregate tables matched their archived sources. Independent counts from the case and field rows reproduced all five methods' cohort, field and status results.

## Reproduce the comparison offline

Use the project environment with the [visualization dependencies](../requirements-visualization.txt). Both complete execution copies are required locally. The original request logs and cached responses stay outside version control. The script reads both archives, replays in temporary directories, checks the CSV bytes and writes only aggregate tables and Figure 7 to a fresh destination. It does not import either archive's launcher or contact a model.

The [preserved figure and tables](results/README.md) are available in a fresh clone. To reproduce them with the original archives, run from the project root and use a fresh output directory. Adjust the two archive paths for their local locations.

```sh
python compare_stage6.py \
  --pcc-run "$HOME/stage6-pcc.GI1v4h6F/build/stage6/20261216T185843Z-8ba1ed797f2f43bdbf913f0827770b92" \
  --qwen-run build/stage6-qwen4/build/stage6/20261217T151237Z-4f11370f0e9f4e2b82e90d287b2eabf5 \
  --output-dir build/stage6/qwen4-comparison-repeat
diff -rq -x .DS_Store docs/results/stage6/comparison build/stage6/qwen4-comparison-repeat
```

Two builds produced byte-identical PDFs, PNGs and six CSVs in this environment. Figure 7 uses the established Stage 4 frame, typography and export settings. Panel A shades cells by match fraction. In panel B the green number counts exact cases and the fraction at right counts all covered cases. Panel C includes only invalid inputs. Figure 6 remains unchanged.

## Interpretation limits

- These 60 valid cases are three paired forms of 20 synthetic examples. Both models saw the same cases. The variants are dependent, and 240/300 expected fields are Not reported. A returned omission can be correct even though it provides little information about extraction of positive values.
- There was one live run per model. The deployments differ in hardware, inference path, sampling controls and timing conditions. The observations describe these runs only and do not establish real-world generalization, statistical superiority or inference repeatability.
- Returned identifiers are provider assertions. The archive cannot independently establish exact model revisions, server-side settings or internal reasoning. The receipt detects changes relative to its stored digests. It cannot authenticate a rewritten log and receipt or reconstruct discarded HTTP fields.
- Offline equality establishes reproducibility of the cached analysis. No response was retried, corrected or used to tune a model. Human review flags are unfulfilled requests for review.
