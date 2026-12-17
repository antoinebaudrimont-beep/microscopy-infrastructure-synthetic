# Synthetic Microscopy Infrastructure Analytics

Stage 6A is closed. Antoine approved the implemented and independently validated offline AI benchmark on 2026-12-16. The three independent reviews returned FAIL, FAIL, PASS. See README.md for verification results and limitations.

The Stage 6B Apple PCC experiment is approved and closed. Python, PCC-only and hybrid replay matched 200, 244 and 283 of 300 valid fields respectively. Correct invalid dispositions were 10/10, 5/10 and 5/10, with zero invalid acceptances. On 2026-12-17 the owner and an independent offline replay reproduced all 15 analytical tables byte for byte. Preserve Figure 6 and the aggregate tables in docs/results/stage6/apple-pcc/ and the record in docs/stage_6_review.md.

Stage 6 remains open for additional authorized model comparisons. Each new live experiment requires Antoine's explicit approval of execution, backend, provider, single model, endpoint and applicable request and token budget. Do not start inference, access credentials, download models, make external requests or incur charges without that approval. No private project access. No pushes or publication.

Preserve approved Stages 1–5 and the reviewed Stage 6A files. Read docs/stage_6_specification.md, docs/stage_6_setup.md, config/ai_benchmark.json and benchmark_fixtures/ai_extraction_prompt.txt before future work. Keep the approved configuration offline. Keep credentials, raw runtime artifacts and cached responses out of Git.

Use only input descriptions and the frozen prompt for prediction. Keep the frozen evaluator separate. Never tune on challenge answers or use challenge cases for model selection. Use a fresh output directory for each approved model run. Report mock checks separately from measured results, including failures, limitations and deviations.

Use readable Python, pathlib, explicit typing, UTF-8 without BOM and no invisible formatting characters.
