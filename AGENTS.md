# Synthetic Microscopy Infrastructure Analytics

Active task: Stage 2 only, after Antoine approves the Stage 1 review. Read docs/stage_2_specification.md and config/websites.json before editing. The Stage 1 specification, generation configuration, catalogue, generator, tests and ground-truth CSVs are frozen. Report conflicts instead of changing them.

The original private microscopy projects are not Stage 2 inputs. Never copy their institution names, records, source text, URLs, statistics, HTML or visual identities. The eight fictional sites are local test fixtures, not real institutional websites. Do not publish, commit or push.

Use small Python modules, pathlib, explicit types, UTF-8 without BOM or invisible formatting characters. Prefer the standard library and deterministic rendering. Read ground truth only in generation and evaluation/test code; future acquisition code must never access it. Keep answer keys outside the served root. Serve only on loopback. Do not implement Stage 3 acquisition, analysis, figures or AI yet. Report actual executed tests and limitations. Stop at Stage 2 review.
