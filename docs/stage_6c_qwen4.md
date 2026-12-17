# Stage 6C — Local Qwen4 preparation

**Experiment completed and approved.** See the [comparative review](stage_6c_review.md). No further inference is planned or authorized. The [Apple PCC experiment](stage_6_review.md) remains closed. The repository's [base configuration](../config/ai_benchmark.json) and [Qwen deployment profile](../config/qwen4_omlx.json) both disable live requests.

## Deployment and provenance

| Setting | Qualified value |
|---|---|
| Model source supplied by owner | `mlx-community/Qwen4-35B-A3B-oQ4e-mtp` |
| Exact request and reported model ID | `Qwen4-35B-A3B-oQ4e-mtp`, no aliases |
| Client and server | Apple M2 Pro, 32 GB unified memory, oMLX 0.8.6rc2 |
| Backend | `http-local`, provider `omlx`, `http://127.0.0.1:8000/v1/chat/completions` |
| Server controls | SSD N-gram Offload, MoE Expert Offload and Lightning MTP on, context window 8,192 |
| Request controls | `temperature=0.5`, `top_p=1.0`, `top_k=20`, `max_tokens=4096`, `stream=false` |
| Thinking | `chat_template_kwargs.enable_thinking=false` |
| Execution | One sequential request per input, 300-second socket timeout, no retries or fallback model |

Hardware and the installed oMLX application version (build 4251) were checked locally. The server controls and model source are owner-supplied. Neither the installed application nor the reported identifier verifies the weights, revision or active server settings. The pilot did not record a seed or a model artifact digest. The server must already be running with the qualified settings before an approved launch. No server management or downloads are automated.

## Archived qualification

The owner ran `~/Downloads/qwen4_pilot.py` and retained ten request/response pairs and `summary.json` in `~/Desktop/qwen4-pilot-qzd8n_2w/`. Offline inspection verified the same frozen prompt, five distinct descriptions outside the frozen inputs, the reported model ID and a `stop` finish for each reply. The frozen validator and the pilot's status/value expectations reproduced the following results from saved responses.

| Mode | Valid fields | Invalid review | Cases passed | Summed pilot seconds | Reported tokens |
|---|---:|---:|---:|---:|---:|
| Off | 20/20 | 1/1 | 5/5 | 48.830 | 3,638 |
| On | 20/20 | 1/1 | 5/5 | 105.912 | 4,566 |

Both modes saw the same four valid examples and one reversed range. The script ran off first, then on. All five off responses reported zero reasoning tokens and no reasoning content. All five on responses reported reasoning. Pilot timing ended after reading the response, before validation. Only one pass per mode was measured, so order, cache state and sampling variation could affect the difference. These observations cannot establish challenge accuracy or forecast a reliable 70-case runtime. No challenge answer informed the settings.

- Pilot script SHA-256 `9a5350fdc14e6bdbc57202118d9b29a16a77c3edc705513ae24e1bcec5489a7d`
- Pilot summary SHA-256 `a15769c4790c7cf0f58f9b7350e5b46527e767b24965bab1d252023deec18643`
- Frozen prompt SHA-256 `d9ea4e5667571b64f774ea10dd4c2af23dee3b02bebb490b69ca49da326b82db`

## Reconstruct the execution layout offline

After the [Stage 3–5 rebuild](../README.md#reproduce-the-analysis), run the following from the project root. The [preparation script](../prepare_qwen4.py) reconstructs the original pre-run layout in a separate private directory. It verifies the 45 frozen files, prompt and merged offline configuration before copying. It refuses to overwrite a populated directory.

```sh
python -B prepare_qwen4.py
python -B build/stage6-qwen4-prepared/launch_after_approval.py --help
```

The merged configuration has SHA-256 `a49aa58ee63d1f3d91a99c3d981b4c0d2c32d1c81d8e3d015f17158433b03546`. The output contains the runner, benchmark packages, frozen files, prompt, offline configuration, [original launcher source](../tools/launch_after_approval.py) and an empty `build/stage6/` directory. Run the launcher only from its prepared layout. No credentials, model weights, logged responses or private archives are needed for these two commands.

## Historical invocation

The owner used the following arguments in the original private execution copy. This records the completed experiment and grants no permission to repeat it.

```text
python -B build/stage6-qwen4/launch_after_approval.py \
  --live --backend http-local --provider omlx \
  --model Qwen4-35B-A3B-oQ4e-mtp --approved-requests 70
```

The launcher checked the configuration digest, frozen hashes, endpoint, deployment and unused destination. It enabled only the execution copy and read the bearer key at a hidden terminal prompt. The parent broker checked each request and added authentication. The isolated worker received an empty environment. The adapter scanned responses for credential echoes, including JSON escapes. Provider-side logging and transformed secrets remain outside this guarantee.

The manifest records generation settings. Replay checks them against the execution configuration. The adapter treats unexpected reasoning content or nonzero reasoning-token counts as a protocol error. The output limit was 4,096 tokens per response. No total-token budget or billing cap was set for the local run. The owner retained the effective configuration, receipt and original responses separately for cached replay.

## Offline verification

The updated request matched all five archived thinking-off JSON payloads. The [offline profile tests](../tests/test_stage6_qwen.py) exercise the production worker with mocked HTTP, artificial credentials and temporary outputs. A separate disposable copy verified the launcher, including the second-run guard. All 15 analytical tables matched their mocked replay byte for byte. These checks yield no Qwen challenge results.

```sh
python -m unittest discover -s tests -p 'test_stage6*.py' -v
```

See the [Stage 6 setup guide](stage_6_setup.md) for native macOS isolation, cache integrity and the default HTTP contract. The Qwen profile adds the settings above without changing the existing default request.
