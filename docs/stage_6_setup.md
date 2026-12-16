# Stage 6A setup and review boundary

Stage 6A is offline. The supplied configuration has no backend or model and disables live requests. No credentials, model downloads, inference server or new Python packages are needed. Use Python 3.11 or newer. Verification used Python 3.15.2. The earlier tests still need the packages in both existing requirements files and temporary loopback ports for their website tests.

## Prepare and verify

Run from the repository root in the project environment.

```sh
python run_ai_benchmark.py --config config/ai_benchmark.json --build-dir build/stage6 --prepare-only
python run_ai_benchmark.py --help
python -m unittest discover -s tests -p 'test_stage6*.py' -v
python -m unittest discover -s tests -v
ruff check .
ruff format --check .
pyright --pythonpath "$(which python)" run_pipeline.py create_figures.py run_benchmark.py run_ai_benchmark.py benchmark ai_benchmark src tests synthetic
```

Preparation is the default. The CLI verifies 45 file hashes and the prompt hash before and after the run. Each invocation creates a private, fresh directory under the ignored `build/stage6/` tree. It writes `run.json` and an input-only `bundle/`. Preparation produces no predictions or scores. Keep runtime files local.

The bundle holds the exact prompt, an ordered JSON array of 70 descriptions and the Python files for prediction, transport and validation. Each request uses only the system prompt and one user description. Repeated descriptions still have separate attempts. The worker runs in a fresh isolated Python interpreter. The parent hashes gold and historical files as bytes for integrity checks. Only the evaluator parses gold, after the raw log and all three prediction tables have been saved.

## Production isolation on macOS

The trusted bootstrap preloads the standard library, then installs a deny-by-default macOS sandbox before importing the bundle. Only the bundle is readable. Only the new run's `requests.jsonl` is writable. The worker must receive a permission denial when probing the sibling manifest before prediction. It inherits an empty environment and no direct network permission. Unsupported platforms, unavailable sandbox initialization and failed probes stop the run. There is no unrestricted fallback. Some outer sandboxes block nested sandbox initialization. Run the native isolation tests in a normal macOS session.

The trusted parent handles authorization, integrity checks, network transport and subsequent scoring. It accepts only the expected request bytes for each description in order, and sends them only to the pinned endpoint. The worker uses pipes for this exchange. The parent keeps the bearer token and rejects credential echoes before forwarding responses, scanning the wire text and both JSON escape layers. A blocked exchange records only a failure code. This check covers the configured credential and JSON escaping. It cannot recognize every transformation or unrelated secret. Never put secrets in identifiers, URLs or input text.

Regression tests use temporary project copies and mock HTTP connections. They exercise the production launcher, check denied reads and writes with operating-system calls, inspect all request bodies, and compare the 15 tables from repeated replay. Artificial outputs and timings provide no model performance evidence.

## Design and scoring

A model implements `generate(prompt, description) -> Reply`. An adapter owns transport, authentication and response decoding. A future subprocess adapter can implement this interface and be registered at worker startup without changing prediction, validation, routing or evaluation. Only a Chat Completions HTTP adapter is included.

- Each successful exchange retains the raw text, authorized provider-reported model identifier, finish reason, refusal and available token counts. Each attempted call has an ordinal, UTC start, elapsed seconds through validation, separate model and validator dispositions, and a diagnostic. Failures retain a controlled code, HTTP status or exception class. Empty refusal strings are treated as absent. Nonempty refusals and filtering remain unavailable. Unsupported tool replies keep only safe finish and usage metadata plus the authorized identifier. The log excludes headers and endpoint details.
- A declared HTTP body length must match the bytes received. Incomplete transfers and nonfinite JSON constants in the response envelope are protocol errors. They earn no credit and trigger no retry.
- Validation checks the frozen JSON contract, including duplicate keys, positive integers for discrete nanometres and magnification, increasing numeric ranges and complete objective tuples. It preserves decimals for the frozen scorer. The scorer represents non-Reported nulls as empty CSV values. Evidence checks establish substring traceability only. Repeated explicit field headings flag ambiguity. No second extractor interprets prose, verifies unit conversions or fills omitted fields.
- Review reasons are limited to 512 characters with no carriage returns. Longer reasons fail schema validation. The raw text is kept within the 1 MiB HTTP body limit. Larger bodies are discarded as unavailable. Arrays are limited to 1,024 entries and serialized field values to 65,536 characters. No value is truncated to pass validation.
- The prompt specifies `review` for explicit rejection. Only a well-formed review earns model rejection credit. An unsupported disposition, malformed output, validator-only ambiguity, refusal, truncation or transport failure leaves every field unavailable and earns no invalid-case credit. The frozen scorer groups errors under its existing categories. Use `error_class` and the request log for the specific failure.
- Offline replay joins attempts by frozen input order. It retains complete Stage 5 acceptances (40) and uses the corresponding cached AI attempt for the remaining 30 cases. There is no second request or comparison against correctness. Stage 5 fixture checks, case scoring and metric functions operate on the 70 challenges only. The 246 website cases remain a rule-only reference.
- Interpret target and exact-case results alongside aggregate accuracy. The 60 valid variants come from 20 paired examples, with 240 of 300 slots marked Not reported. Some paraphrases can blur explicit absence and missing documentation. Preserve the supplied labels and report this ambiguity at review. Review flags do not imply human correction.

## Cached response integrity

The parent hashes the original `run.json`. Every attempt records this digest, its ordinal and the SHA-256 of the UTF-8 description. Only after the worker finishes does the parent write `cache.json` with the manifest and complete ordered log digests. Replay checks these against the actual bytes, run directory name, approved configuration, model settings, bundle, prompt, source inputs, rule predictions, per-case order and returned identities before writing predictions. Standalone replay verifies the frozen gold SHA-256 before creating any output. The evaluator parses labels only after all three prediction tables exist. Reuse the original run directory as the source and an empty destination for replay.

Replay cannot reconstruct HTTP framing or discarded envelope fields from earlier logs. It detects changes relative to the stored receipt, including swapping replies without changing ordinals. It does not authenticate the provider or protect against an actor who can rewrite the log and recompute the receipt. Retain the receipt digest independently if that threat matters. A change before the initial receipt is written is outside this guarantee. Interrupted runs without receipts and earlier unbound logs cannot be replayed as verified runs.

## Future authorization requirements

Stop before live execution. Antoine must explicitly approve the backend, one model, provider, endpoint and any hosted budget. Use examples outside the frozen challenges for any selection pilot. Confirm the deployment's model identity, revision if available, request defaults, supported roles, response format, usage reporting and absence of automatic downloads or retries before the experiment.

After approval, the configuration must enable `allow_live_requests` and name the approved `backend`, `model` and `provider`. Pin `endpoint_sha256` to the SHA-256 of the exact UTF-8 endpoint string without a newline. An optional `model_aliases` list names additional exact response identifiers authorized for the same deployment. Missing, empty or unexpected response identifiers fail the exchange. The identifiers `system` and `pcc` can each be approved individually for fm serve. Neither automatically authorizes the other. The recorded `reported_model` is a provider assertion. Independent revision verification requires separate evidence during qualification. Live mode requires `--live`, matching `--backend` and `--model`, and a public `--provider` identifier. Use one fresh run per model. Keep the fixture and prompt hashes fixed.

| Setting | Contract |
|---|---|
| `http-local` | HTTP or HTTPS on literal loopback 127.0.0.1 or ::1 |
| `http-hosted` | HTTPS, with `--approved-requests 70` and a positive `--approved-tokens` estimate approved in advance. This records the estimate and does not enforce a billing cap. |
| `STAGE6_ENDPOINT` | Full endpoint ending in `/chat/completions`, without credentials, query or fragment |
| `STAGE6_API_KEY` | Optional bearer credential supplied securely through the environment only. Leave unset for an unauthenticated endpoint. Never place secrets in commands, configuration, URLs, identifiers or files. |

The HTTP adapter sends `model`, `messages` and `"stream": false` on every request. Apple `fm serve` can return Server-Sent Events (SSE) when `stream` is omitted. The adapter requires one JSON response with a single assistant choice and does not parse SSE. Other generation settings use endpoint defaults. It uses a 120-second socket timeout, one sequential attempt per case and no redirects, retries or fallback model. Preserve partial logs after interruption and stop for review. Do not retry challenge cases.

Stage 6B still requires actual endpoint qualification, model and deployment details, measured results, timing and usage analysis, error taxonomy, comparison figure, cached replay verification and the owner review report described in the [specification](stage_6_specification.md).
