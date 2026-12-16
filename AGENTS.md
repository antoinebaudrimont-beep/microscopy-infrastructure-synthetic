# Synthetic Microscopy Infrastructure Analytics

Active task: Stage 3 only, after Antoine approves Stage 2. Read docs/stage_3_specification.md and config/extraction.json. Preserve all Stage 1 and 2 code, configuration, truth, tests, and generated websites. Report conflicts instead of changing the frozen baseline. Append to README; retain earlier documentation.

Implement acquisition, cleaning, standardization, linkage, and rule-based technical extraction. Use only visible content fetched from the synthetic websites through local HTTP. No production module may read truth tables, the evaluation manifest, generator internals, test oracles, or private source data. Evaluation code alone may read synthetic truth and the manifest after the production run. No external requests or AI. Generic programming methods from Project_1 may be examined read-only if useful; do not copy private records, source text, identifiers, URLs, facility-specific rules or statistics. Keep both old repositories unchanged.

Use small readable Python modules, pathlib, explicit types, deterministic ordering, UTF-8 without BOM or invisible formatting characters. Report actual executed tests and blockers. Do not hardcode expected counts or answers into production logic. Stop at Stage 3 review. Do not generate figures, benchmark AI, commit, push or publish.
