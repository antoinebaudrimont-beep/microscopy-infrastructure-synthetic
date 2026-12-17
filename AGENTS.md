# Synthetic Microscopy Infrastructure Analytics

The experimental phase is complete. The owner approved the Stage 6C comparison, Figure 7 and scientific review for preservation. No further model qualification, tuning or inference is planned or authorized. Do not access credentials or private facility data, download models, make external requests, push or publish without explicit owner approval.

Stage 6A passed its third independent review after two failures and was approved on 2026-12-16. The Apple PCC and local Qwen4 experiments are closed. Each cached replay reproduced 15/15 analytical CSVs byte for byte. Python, PCC, Qwen4, Python + PCC and Python + Qwen4 matched 200, 244, 210, 283 and 265 of 300 valid fields respectively. Correct invalid dispositions were 10, 5, 9, 5 and 9 of 10. No method accepted an invalid input.

## Preservation

- Start with README.md and docs/results/README.md. Preserve the approved figures, tables, checksums and historical reviews. Earlier reviews retain local build links. Use the results index for tracked copies.
- Keep frozen websites, inputs, ground truth, prompts, parser, validator, scoring and benchmark configuration unchanged. Preserve historical manufacturer labels and synthetic assignments.
- Before benchmark maintenance read docs/stage_6_specification.md, docs/stage_6_setup.md, docs/stage_6c_qwen4.md, config/ai_benchmark.json and benchmark_fixtures/ai_extraction_prompt.txt. Keep both deployment configurations offline.
- Keep raw AI logs, execution copies, secrets and cached responses outside Git. Only the frozen prompt and individual input descriptions enter prediction. Keep evaluation separate. Never select or tune models on challenge cases. Use fresh output directories for reproduction.
- Distinguish measured live results, cached hybrid estimates and mocked checks. Report failures, limitations and deviations. Never identify or quote facility representatives.

Use readable Python, pathlib, explicit typing, UTF-8 without BOM and no invisible formatting characters.
