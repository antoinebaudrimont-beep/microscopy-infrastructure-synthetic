"""Offline plumbing only. All synthetic attempts and scores stay in temporary storage."""

import hashlib
import http.client
import json
import os
import shutil
import unittest
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import run_ai_benchmark as runner
from ai_benchmark.evaluation import replay, route
from ai_benchmark.http_adapter import ChatHTTP, ProtocolError
from ai_benchmark.predict import Reply, predict
from benchmark.reference import fixtures
from benchmark.tables import index, read

ROOT = runner.ROOT
CONFIG = json.loads((ROOT / runner.CONFIG).read_text(encoding="utf-8"))
URL = "http://127.0.0.1:1/v1/chat/completions"
MARKER = "ARTIFICIAL-KEY/0006"
PROBE = """
import os,sys
def guard(event,args):
    if event.startswith("socket."):
        raise SystemExit(event)
sys.addaudithook(guard)
assert not os.environ.get("STAGE6_API_KEY")
for path in PROTECTED:
    assert not os.access(path, os.R_OK)
    try:
        os.open(path, os.O_RDONLY)
    except PermissionError:
        pass
    else:
        raise SystemExit("forbidden read")
for path in ("blocked-file", "../blocked-file"):
    try:
        os.open(path, os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except PermissionError:
        pass
    else:
        raise SystemExit("forbidden write")
"""


def mock_run(
    root: Path,
    response: Callable[[int], tuple[int, bytes] | http.client.HTTPResponse],
    token: str = "",
) -> tuple[Path, dict]:
    """Exercise the production launcher in a temporary project. No real transport."""
    config = CONFIG | {
        "allow_live_requests": True,
        "model": "mock",
        "model_aliases": ["mock-alias"],
        "provider": "mock",
        "backend": "http-local",
        "endpoint_sha256": hashlib.sha256(URL.encode()).hexdigest(),
    }
    for name in (*CONFIG["frozen_sha256"], CONFIG["prompt_file"]):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, root / name)
    shutil.copytree(ROOT / "ai_benchmark", root / "ai_benchmark")
    (root / runner.CONFIG).write_text(json.dumps(config), encoding="utf-8")
    protected = [
        str(base / name)
        for base in (ROOT, root)
        for name in (
            CONFIG["gold_csv"],
            CONFIG["rule_predictions"],
            "config/ai_benchmark.json",
        )
    ]
    protected.extend(
        [str(ROOT / "data/ground_truth/reporting_truth.csv"), str(ROOT / "AGENTS.md")]
    )
    assert all(Path(path).is_file() for path in protected)
    (root / "ai_benchmark/__init__.py").write_text(
        "PROTECTED=" + repr(protected) + "\n" + PROBE, encoding="utf-8"
    )
    calls = []
    prompt = (ROOT / CONFIG["prompt_file"]).read_text(encoding="utf-8")
    descriptions = [r["technical_text_raw"] for r in read(ROOT / CONFIG["input_csv"])]

    def request(method: str, path: str, body: bytes, headers: dict) -> None:
        calls.append((method, path, json.loads(body), set(headers)))

    def getresponse() -> Mock | http.client.HTTPResponse:
        reply = response(len(calls) - 1)
        if isinstance(reply, http.client.HTTPResponse):
            return reply
        status, body = reply
        return Mock(
            status=status,
            read=Mock(return_value=body),
            getheader=Mock(return_value=None),
        )

    args = runner.parser().parse_args(
        ["--live", "--backend", "http-local", "--model", "mock", "--provider", "mock"]
    )
    with (
        patch.object(runner, "ROOT", root),
        patch.dict(os.environ, {"STAGE6_ENDPOINT": URL, "STAGE6_API_KEY": token}),
        patch("http.client.HTTPConnection") as client,
    ):
        client.return_value.request.side_effect = request
        client.return_value.getresponse.side_effect = getresponse
        output = runner.run(args)
        assert client.call_count == 70
        client.assert_called_with("127.0.0.1:1", timeout=120)
    assert len(calls) == len(descriptions) == 70
    for call, text in zip(calls, descriptions, strict=True):
        assert call == (
            "POST",
            "/v1/chat/completions",
            {
                "model": "mock",
                "stream": False,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": text},
                ],
            },
            {"Content-Type", "Authorization"} if token else {"Content-Type"},
        )
    return output, config


class Offline(unittest.TestCase):
    def test_request_explicitly_disables_streaming(self) -> None:
        adapter = ChatHTTP(URL, "mock", 120, False)
        payload = json.loads(adapter.body("test prompt", "test description"))
        self.assertIs(payload.get("stream"), False)

    def test_isolation_and_replay(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            bundle = runner.prepare(CONFIG, root)
            self.assertEqual(
                {str(p.relative_to(bundle)) for p in bundle.rglob("*") if p.is_file()},
                {
                    "descriptions.json",
                    "prompt.txt",
                    "ai_benchmark/__init__.py",
                    "ai_benchmark/predict.py",
                    "ai_benchmark/validation.py",
                    "ai_benchmark/http_adapter.py",
                },
            )
            self.assertEqual(
                runner.digest(bundle / "prompt.txt"), CONFIG["prompt_sha256"]
            )
            self.assertEqual(
                json.loads((bundle / "descriptions.json").read_text(encoding="utf-8")),
                [r["technical_text_raw"] for r in read(ROOT / CONFIG["input_csv"])],
            )

            def timeout(_: int) -> tuple[int, bytes]:
                raise TimeoutError("do not log this")

            project = root / "mock-project"
            output, config = mock_run(project, timeout)
            raw = output / "requests.jsonl"
            log = raw.read_text(encoding="utf-8")
            self.assertNotIn("do not log this", log)
            entries = [json.loads(line) for line in log.splitlines()]
            self.assertEqual([r["index"] for r in entries], list(range(70)))
            for row in entries:
                self.assertEqual(row["failure"], "TimeoutError")
                self.assertEqual(row["validator_disposition"], "transport_error")
                self.assertGreaterEqual(row["seconds"], 0)

            def checked_labels(
                path: Path, config: dict
            ) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
                for method in ("ai", "hybrid", "rule"):
                    self.assertTrue((out / method / "predictions.csv").is_file())
                return fixtures(path, config)

            for name in ("mock1", "mock2"):
                out = root / name
                out.mkdir()
                with patch(
                    "ai_benchmark.evaluation.fixtures", side_effect=checked_labels
                ):
                    replay(project, config, raw, out)
                rules = index(read(out / "rule/cohort_metrics.csv"), "cohort")
                previous = index(
                    read(ROOT / "build/stage5/cohort_metrics.csv"), "cohort"
                )
                self.assertEqual(
                    rules, {k: v for k, v in previous.items() if k != "baseline"}
                )
                self.assertEqual(rules["valid_fixtures"]["joint_matches"], "200")
                self.assertEqual(rules["valid_fixtures"]["exact_cases"], "40")
                self.assertEqual(rules["invalid"]["disposition_matches"], "10")
                hybrid = read(out / "hybrid/case_scores.csv")
                self.assertEqual(
                    sum(r["error_class"] == "transport_error" for r in hybrid), 30
                )
                self.assertEqual(
                    sum(r["disposition"] == "accepted" for r in hybrid), 40
                )
                self.assertFalse(any(r["disposition_match"] == "1" for r in hybrid))
            for path in (root / "mock1").rglob("*.csv"):
                self.assertEqual(
                    path.read_bytes(),
                    (root / "mock2" / path.relative_to(root / "mock1")).read_bytes(),
                )
            truncated = root / "truncated.jsonl"
            truncated.write_text(log.splitlines()[0] + "\n", encoding="utf-8")
            with (
                patch("ai_benchmark.evaluation.fixtures") as labels,
                self.assertRaises(ValueError),
            ):
                replay(project, config, truncated, root)
            labels.assert_not_called()

    def test_non_http_and_no_overwrite(self) -> None:
        class Fake:
            def generate(self, prompt: str, description: str) -> Reply:
                return Reply(
                    "malformed mock text",
                    reported_model="mock",
                    usage={"total_tokens": 1},
                )

        with TemporaryDirectory() as tmp:
            bundle = runner.prepare(CONFIG, Path(tmp))
            raw = Path(tmp) / "mock.jsonl"
            predict(bundle, Fake(), raw, manifest_sha256="mock")
            first = json.loads(raw.read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(first["reply"]["text"], "malformed mock text")
            self.assertEqual(first["validator_disposition"], "invalid_json")
            with self.assertRaises(FileExistsError):
                predict(bundle, Fake(), raw, manifest_sha256="mock")

    def test_routing_is_independent_of_correctness(self) -> None:
        rules = [
            {"disposition": "accepted", "field": f, "status": "Not reported"}
            for f in CONFIG["fields"]
        ]
        cached = [{"disposition": "review"}]
        self.assertIs(route(rules, cached), rules)
        self.assertIs(route(rules[:-1], cached), cached)
        self.assertIs(route([{"disposition": "rejected"}], cached), cached)

    def test_configuration_and_fresh_runs(self) -> None:
        runner.verify(CONFIG)
        for override in (
            {"prompt_sha256": "bad"},
            {"max_live_requests": 71},
            {"max_retries": 1},
            {"concurrency": 2},
            {"frozen_sha256": {}},
            {"input_csv": CONFIG["gold_csv"]},
        ):
            with self.assertRaises(ValueError):
                runner.verify(CONFIG | override)
        with (
            TemporaryDirectory() as tmp,
            patch.object(runner, "BUILD", Path(tmp) / "stage6"),
            patch.object(runner, "verify"),
            patch.object(runner.subprocess, "Popen") as worker,
        ):
            cli = runner.parser()
            first = runner.run(cli.parse_args([]))
            second = runner.run(cli.parse_args(["--prepare-only"]))
            self.assertNotEqual(first, second)
            for path in (first, second):
                self.assertEqual(
                    {p.name for p in path.iterdir()}, {"run.json", "bundle"}
                )
                self.assertEqual(
                    json.loads((path / "run.json").read_text(encoding="utf-8"))["mode"],
                    "prepare-only",
                )
            with self.assertRaises(ValueError):
                runner.run(
                    cli.parse_args(
                        [
                            "--live",
                            "--backend",
                            "http-local",
                            "--provider",
                            "mock",
                            "--model",
                            "mock",
                        ]
                    )
                )
            worker.assert_not_called()

    def test_hosted_gate_and_endpoint_validation(self) -> None:
        args = runner.parser().parse_args(
            [
                "--live",
                "--backend",
                "http-hosted",
                "--provider",
                "mock",
                "--model",
                "mock",
            ]
        )
        enabled = CONFIG | {
            "backend": "http-hosted",
            "model": "mock",
            "allow_live_requests": True,
            "provider": "mock",
            "endpoint_sha256": hashlib.sha256(
                b"https://mock.invalid/v1/chat/completions"
            ).hexdigest(),
        }
        with patch.dict(
            os.environ, {"STAGE6_ENDPOINT": "https://mock.invalid/v1/chat/completions"}
        ):
            for requests, tokens in ((None, None), (70, None), (69, 1), (70, -1)):
                args.approved_requests, args.approved_tokens = requests, tokens
                with self.assertRaises(ValueError):
                    runner.authorize(enabled, args)
            args.approved_tokens = 1
            self.assertTrue(runner.authorize(enabled, args)["hosted"])
            for change in (
                {"provider": "another"},
                {"endpoint_sha256": "other"},
                {"model_aliases": [""]},
            ):
                with self.assertRaises(ValueError):
                    runner.authorize(enabled | change, args)
            with self.assertRaises(ValueError):
                runner.authorize(enabled | {"model": "other"}, args)
        for endpoint, hosted in [
            (URL, True),
            (URL + "?key=bad", False),
            (URL + "/other", False),
            ("http://mock.invalid/chat/completions", True),
            ("https://mock.invalid/chat/completions", False),
            ("https://user:pass@mock.invalid/chat/completions", True),
        ]:
            with self.assertRaises(ValueError):
                ChatHTTP(endpoint, "mock", 120, hosted)

    @patch("http.client.HTTPConnection")
    def test_http_envelope_no_redirect_or_retry(self, connection: Mock) -> None:
        adapter = ChatHTTP(
            URL, "mock", 120, False, "dummy-test-token", ("mock-revision",)
        )
        response = connection.return_value.getresponse.return_value
        response.getheader.return_value = None
        response.status = 302
        with self.assertRaises(ProtocolError):
            adapter.generate("test", "text")
        connection.return_value.request.assert_called_once()
        response.status = 200
        message = {"role": "assistant", "content": None, "refusal": "test refusal"}
        data = {
            "model": "mock-revision",
            "choices": [{"message": message, "finish_reason": "stop"}],
            "usage": {"total_tokens": 4, "unknown": "ignored"},
        }
        response.read.return_value = json.dumps(data).encode()
        reply = adapter.generate("test", "text")
        self.assertEqual(
            reply,
            Reply("", "mock-revision", {"total_tokens": 4}, "test refusal", "stop"),
        )
        self.assertNotIn("dummy-test-token", repr(adapter))
        message.update(content="mock text", refusal=None)
        response.read.return_value = json.dumps(data).encode()
        self.assertEqual(adapter.generate("test", "text").text, "mock text")
        message["content"] = "dummy-test-token"
        response.read.return_value = json.dumps(data).encode()
        with self.assertRaises(ProtocolError):
            adapter.generate("test", "text")
