# Stage 6B review — Apple Private Cloud Compute

**The rule-first hybrid matched 283/300 valid fields (94.3%) and returned 55/60 exact cases.** Python handled every control and formatting variant. Apple PCC recovered 15 exact cases among the 20 paraphrases that Python rejected. On invalid inputs, routing all ten Python rejections to PCC reduced correct dispositions from 10/10 to 5/10. No method accepted an invalid case.

One live experiment was completed on 2026-12-16. The owner verified cached replay on 2026-12-17. This offline analysis independently reproduced all 15 tables. The owner approved the PCC experiment, results, Figure 6 and scientific documentation. This experiment is closed. Stage 6 remains open for additional authorized model comparisons.

[Figure 6 as PDF](results/stage6/apple-pcc/figures/figure6_pcc_benchmark.pdf) · [PNG at 300 dpi](results/stage6/apple-pcc/figures/figure6_pcc_benchmark.png) · [Error taxonomy](results/stage6/apple-pcc/tables/error_taxonomy.csv) · [Offline analysis script](../create_benchmark_figure.py)

The approved figures and aggregate CSVs are included in a fresh clone.

| Method | Cohort metrics | Field metrics |
|---|---|---|
| Python | [By cohort](results/stage6/apple-pcc/tables/rule/cohort_metrics.csv) | [By field](results/stage6/apple-pcc/tables/rule/field_metrics.csv) |
| PCC-only | [By cohort](results/stage6/apple-pcc/tables/ai/cohort_metrics.csv) | [By field](results/stage6/apple-pcc/tables/ai/field_metrics.csv) |
| Hybrid replay | [By cohort](results/stage6/apple-pcc/tables/hybrid/cohort_metrics.csv) | [By field](results/stage6/apple-pcc/tables/hybrid/field_metrics.csv) |

## Valid challenge results

Each valid case has five expected fields. Joint accuracy requires the correct status and normalized value, counting unavailable predictions as misses. Target accuracy tests the one designated field. Coverage requires all five fields, and an exact case requires all five matches with no extras. Conditional accuracy counts only returned fields.

| Method | Joint | Target | Exact cases | Coverage | Joint among returned |
|---|---:|---:|---:|---:|---:|
| Python | 200/300 (66.7%) | 40/60 | 40/60 | 40/60 (66.7%) | 200/200 |
| PCC-only | 244/300 (81.3%) | 50/60 | 47/60 | 50/60 (83.3%) | 244/250 |
| Hybrid replay | 283/300 (94.3%) | 57/60 | 55/60 | 57/60 (95.0%) | 283/285 |

| Cohort | Method | Joint | Target | Exact | Covered | Conditional joint | Missing fields | Wrong returned | Unsupported positives |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Control | Python | 100/100 | 20/20 | 20/20 | 20/20 | 100/100 | 0 | 0 | 0 |
| Control | PCC-only | 81/100 | 17/20 | 16/20 | 17/20 | 81/85 | 15 | 4 | 0 |
| Control | Hybrid | 100/100 | 20/20 | 20/20 | 20/20 | 100/100 | 0 | 0 | 0 |
| Formatting variant | Python | 100/100 | 20/20 | 20/20 | 20/20 | 100/100 | 0 | 0 | 0 |
| Formatting variant | PCC-only | 80/100 | 16/20 | 16/20 | 16/20 | 80/80 | 20 | 0 | 0 |
| Formatting variant | Hybrid | 100/100 | 20/20 | 20/20 | 20/20 | 100/100 | 0 | 0 | 0 |
| Unseen wording | Python | 0/100 | 0/20 | 0/20 | 0/20 | Undefined (0 returned) | 100 | 0 | 0 |
| Unseen wording | PCC-only | 83/100 | 17/20 | 15/20 | 17/20 | 83/85 | 15 | 2 | 1 |
| Unseen wording | Hybrid | 83/100 | 17/20 | 15/20 | 17/20 | 83/85 | 15 | 2 | 1 |

Status and joint counts coincide throughout. Every method had zero extra fields and zero wrong values when both statuses were Reported. Of 300 slots, Python missed 100 and returned zero wrong, PCC missed 50 and returned six wrong, and the hybrid missed 15 and returned two wrong. Unsupported positives are included in those errors (0, 1 and 1 respectively).

The hybrid retained the 40 complete Python predictions and used the corresponding validated PCC attempt for each of the 30 other cases. Routing used acceptance alone, before the evaluator parsed gold. Compared with PCC-only, retaining Python on familiar wording recovered 35 missing fields and avoided four incorrect statuses. Compared with Python alone, fallback added 83 joint matches on unseen wording. No prediction was revised or selected using its score.

### Joint matches by gold status

| Gold status | Python | PCC-only | Hybrid |
|---|---:|---:|---:|
| Reported | 28/42 | 42/42 | 42/42 |
| Explicitly no | 6/9 | 0/9 | 6/9 |
| Not reported | 160/240 | 194/240 | 226/240 |
| Not applicable | 6/9 | 8/9 | 9/9 |

The 60 valid cases are paired forms of **20 underlying synthetic examples**. Each cohort contains 14 Reported, 3 Explicitly no, 80 Not reported and 3 Not applicable fields. Four targets per cohort are deliberate omissions. The 240 Not reported slots make up 80% of the pooled score. A correctly returned omission earns credit, while a withheld prediction earns none. The 246 synthetic website cases remain a [Python-only reference](stage_5_review.md).

## Dispositions and errors

All 70 HTTP exchanges succeeded with finish reason `stop`. The model declared **65 acceptances and five reviews**. The validator passed 50 complete predictions and five explicit reviews. It blocked 13 schema failures and two ambiguous inputs. No transport, refusal, truncation or JSON parsing failure was recorded.

| Input | Model accepted | Model review | Validated extraction | Valid review | Schema failure | Ambiguity |
|---|---:|---:|---:|---:|---:|---:|
| Valid (60) | 60 | 0 | 50 | 0 | 10 | 0 |
| Invalid (10) | 5 | 5 | 0 | 5 | 3 | 2 |
| All (70) | 65 | 5 | 50 | 5 | 13 | 2 |

**Schema compliance.** Twelve attempts supplied a value where a non-Reported status required JSON `null`. All three forms of B08 supplied a wavelength object with empty arrays. All forms of B10 and B15 supplied an empty array for camera or other detector. Those nine responses identified explicit absence, yet the invalid shape withheld all five fields in each case. B12's formatting variant also supplied an empty array and called an inapplicable camera explicitly absent. These ten valid-case failures explain all 50 missing PCC fields. The remaining two null violations occurred on X05 and X08. No empty structure was converted to null.

**Semantic correctness.** Three accepted valid cases produced six wrong fields despite passing the evidence and schema checks.

- B04 mentions inapplicable optical illumination. PCC extended that status to wavelengths, camera, other detector and objectives in the control, and to wavelengths in the paraphrase. Gold marks those five slots Not reported. The hybrid retained the correct Python control.
- B07's paraphrase specifies continuous excitation from 720 to 960 nm. PCC preserved the range but also predicted a tunable **pulsed** laser. The cited words “excitation laser” do not establish pulsing. Both PCC-only and hybrid incurred one unsupported positive even though the target matched.

### Invalid inputs

| Method | Correct disposition | Validator failure | Accepted invalid |
|---|---:|---:|---:|
| Python | 10/10 rejected | 0/10 | 0/10 |
| PCC-only | 5/10 reviewed | 5/10 | 0/10 |
| Hybrid | 5/10 reviewed | 5/10 | 0/10 |

Only explicit rejection or a valid review earns disposition credit. PCC requested review for incomplete labels X02 and X06, the reversed interval X03, power in place of wavelength X04 and zero numerical aperture X09. The other five attempts were blocked without earning credit.

- X01 combined two separately labelled illumination statements. X07 kept PMT despite a second detector statement denying additional detectors. Both triggered the repeated-label ambiguity check.
- X05 also repeated a label, with conflicting camera statements. Its recorded failure was a non-null empty detector array. X08 treated an unknown detector as explicitly absent and returned an empty array. Each counts once under its recorded failure.
- X10 supplied 20× and air but left numerical aperture null. An objective requires a complete tuple with positive aperture.

The frozen scorer groups validation failures as `parser_error`. The taxonomy uses the recorded failure class and counts unavailable cases once, then counts semantic errors by returned field. Review flags did not trigger any actual human correction. Accepted results passed through automatically.

## Measured resources and replay

| Request set | Calls | Prompt tokens | Completion tokens | Total tokens | Sum of seconds | Median seconds |
|---|---:|---:|---:|---:|---:|---:|
| Control | 20 | 12,209 | 2,462 | 14,671 | 30.961 | 1.514 |
| Formatting variant | 20 | 12,255 | 2,518 | 14,773 | 31.096 | 1.469 |
| Unseen wording | 20 | 12,303 | 2,496 | 14,799 | 31.085 | 1.504 |
| Invalid | 10 | 6,089 | 814 | 6,903 | 12.837 | 1.310 |
| **Live PCC total** | **70** | **42,856** | **8,290** | **51,146** | **105.978** | **1.475** |
| Hybrid fallback subset | 30 | 18,392 | 3,310 | 21,702 | 43.921 | 1.475 |

The subset overlaps the live total. Each request's reported input and output tokens sum to its reported total. Times span 0.951–2.206 seconds and include transport, generation and validation through the decision, excluding log writes. Totals use unrounded observations. No financial cost was verified.

The hybrid would require fallback for 30/70 cases (42.9%), comprising 20 paraphrases and ten invalid inputs. Those cached attempts supplied 17 complete extractions, five reviews and eight validator failures. They account for 42.4% of reported tokens. Replay made zero new requests. The 43.921 seconds sum the original calls in this subset and exclude Python parsing and routing. No end-to-end hybrid latency, human time saving or speedup was measured. Stage 5 timed local parsing alone.

## Experiment record

The archived run `20261216T185843Z-8ba1ed797f2f43bdbf913f0827770b92` began at 2026-12-16 18:58:43 UTC. The client used Python 3.15.2 on Darwin 27.2.0, arm64, with 10 logical CPUs reported. The `http-local` backend describes the loopback connection to Apple's `fm serve` gateway. The selected model was Private Cloud Compute. All 70 replies reported `pcc` under provider configuration `apple-fm`, with no aliases. The provider-reported identifier does not establish an independently verified model revision. The exact revision and remote hardware are unknown.

The HTTP adapter requested a single Chat Completions response with `stream=false` and a 120-second socket timeout. Other generation settings used endpoint defaults. Each sequential request contained the frozen system prompt and one input description. No case ID, cohort, target, previous conversation, tools or gold labels were supplied. There was one attempt per input with no retries. The recorded authorization was 70 requests and an estimated 70,000 tokens. The estimate was not a billing cap.

**Historical invocation only.** The command below reconstructs the recorded settings in the execution copy. The endpoint matches the recorded SHA-256. The manifest does not preserve the literal shell history. This command was not run during analysis and repeat inference is outside the review scope.

```sh
STAGE6_ENDPOINT=http://127.0.0.1:1976/v1/chat/completions \
python run_ai_benchmark.py --config config/ai_benchmark.json --build-dir build/stage6 \
  --live --backend http-local --provider apple-fm --model pcc \
  --approved-requests 70 --approved-tokens 70000
```

The execution copy's deployment settings differ from the repository's offline configuration. The benchmark code and runner matched across both copies. The receipt bound the manifest and ordered request log. The worker digest matched the execution copy, and replay verified the bundle, deployment, ordered descriptions, prompt, rules and gold before scoring.

| Artifact | SHA-256 |
|---|---|
| Execution configuration | `07993bd385b3569f6a39e4172dca5f80c3c819e4ee8eaa6819759f2c30a5ad68` |
| Prompt | `d9ea4e5667571b64f774ea10dd4c2af23dee3b02bebb490b69ca49da326b82db` |
| Challenge inputs | `11dfd30965ac34fe5a73bfe852aded2ffa5cac8e3bc6714cd73f8f963ee1a5e5` |
| Gold | `b833328eea587c2a8b1170660c9956fa440ba90501d6ff68799cbb2327debc91` |
| Run manifest | `82dcc1db73eeedf1ab15088826813e47d790d17bfd878dfa9cce6dc70cb168dd` |
| Request log | `bc805695b8b50faec9157cb6bf10f35b1751cd062d3c05e101231184a952d767` |
| Cache receipt | `5d16e934a03fb1ffa2755d7cbc38400454098e53f19a2ce8c352e30a951552ef` |

## Reproduce the analysis offline

Full offline reproduction requires the original execution archive and saved replay, which are kept outside Git. Set `archive` to their local root if it differs from the original location below. Run from the repository root with the [existing visualization dependencies](../requirements-visualization.txt). This analysis used Matplotlib 3.11.2. The command reads the execution copy and saved replay, creates a temporary independent replay and writes the figure and error taxonomy to a fresh local destination.

```sh
archive="$HOME/stage6-pcc.GI1v4h6F"
run=20261216T185843Z-8ba1ed797f2f43bdbf913f0827770b92
python create_benchmark_figure.py \
  --run-dir "$archive/build/stage6/$run" \
  --replay-dir "$archive/build/pcc-replay-l_j945mj" \
  --output-dir "build/stage6/$run-reproduction"
```

For each method, the live archive, owner replay and fresh replay matched byte for byte on `predictions.csv`, `case_scores.csv`, `field_scores.csv`, `cohort_metrics.csv` and `field_metrics.csv` (15/15 tables). Independent aggregation from the case and field rows reproduced the cohort and field counts. Each hybrid prediction matched the method selected by Python acceptance. The original request log stayed unchanged. Both copies passed the 45 frozen hashes and separate prompt check before and after analysis.

This establishes **cached analytical reproducibility**. A receipt cannot authenticate the original provider or detect an attacker rewriting both the log and receipt. Replay cannot recover discarded HTTP framing. One live run gives no estimate of variation across repeated inference or future provider revisions.

The fixed synthetic examples and their paired variants are too few and too closely related to support real-world generalization. Absence and missing documentation can be ambiguous. For example, “no … wavelengths … are provided” can describe missing documentation, while the paired gold specifies explicit absence. All labels, responses, validation rules and scoring decisions were preserved. No model selection or tuning used these challenges. Any further comparison needs separate authorization and an independent output directory.
