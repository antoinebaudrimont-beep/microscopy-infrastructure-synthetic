"""Artificial transport and cache regressions. Never invoke a provider."""

import http.client
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from test_stage6_offline import CONFIG, MARKER, URL, mock_run
from test_stage6_validation import REVIEW, TEXT, example

import run_ai_benchmark as runner
from ai_benchmark.evaluation import replay
from ai_benchmark.http_adapter import MAX_BODY, ChatHTTP, ProtocolError
from ai_benchmark.validation import FIELDS, MAX_DIAGNOSTIC, validate
from benchmark.tables import read

EMPTY = json.dumps(
    {
        "disposition": "accepted",
        "reason": "",
        "fields": [
            {"field": field, "status": "Not reported", "value": None, "evidence": ""}
            for field in sorted(FIELDS)
        ],
    }
)
ENCODED = "".join(f"\\u{ord(c):04x}" for c in MARKER)


def wire(
    content: str, model: str = "mock", finish: str = "stop", **extra: object
) -> bytes:
    message = {"role": "assistant", "content": content, **extra}
    return json.dumps(
        {
            "model": model,
            "choices": [{"message": message, "finish_reason": finish}],
            "usage": {"total_tokens": 8},
        }
    ).encode()


def mixed(i: int) -> tuple[int, bytes]:
    if i == 0:
        return 200, wire(EMPTY, refusal="")
    if i == 1:
        return 200, wire(REVIEW, model="mock-alias")
    if i == 2:
        return 200, wire("bad json")
    if i == 3:
        return 200, wire(REVIEW.replace("test ambiguity", "x" * 131073))
    if i == 4:
        return 200, wire(REVIEW, refusal="mock refusal")
    if i == 5:
        return 200, wire(REVIEW, finish="length")
    if i == 6:
        return 200, wire(
            "discard this tool content",
            finish="tool_calls",
            tool_calls=[{"id": "test"}],
        )
    if i == 7:
        return 200, wire(REVIEW, model="other")
    if i == 8:
        return 200, wire(REVIEW, finish="content_filter")
    if i == 9:
        return 200, b"x" * (MAX_BODY + 1)
    if i == 10:
        return 200, b"malformed envelope"
    if i == 11:
        return 200, b"\xff"
    if i in (12, 13, 14):
        return (302, 429, 503)[i - 12], b"discard error body"
    if i == 15:
        raise TimeoutError(MARKER)
    if i == 16:
        return 200, wire(REVIEW.replace("test ambiguity", MARKER))
    if i == 17:
        return 200, wire(REVIEW.replace("test ambiguity", "marker")).replace(
            b"marker", ENCODED.encode()
        )
    if i == 18:
        return 200, wire(REVIEW.replace("test ambiguity", ENCODED))
    if i == 19:
        return 200, wire(ENCODED + " malformed")
    if i == 20:
        return 200, wire(EMPTY, refusal=ENCODED)
    if i == 21:
        return 200, wire(REVIEW.replace("test ambiguity", r"bad\rrow"))
    if i % 2:
        return 200, wire(REVIEW)
    return 200, wire(EMPTY)


class Corrections(unittest.TestCase):
    def test_returned_identity(self) -> None:
        for name in ("system", "pcc"):
            with self.subTest(name=name):

                def adapter_response(_: bytes, reported: str = name) -> tuple[int, str]:
                    return 200, wire(REVIEW, reported).decode()

                adapter = ChatHTTP(URL, name, 120, False, transport=adapter_response)
                self.assertEqual(
                    adapter.generate("prompt", "text").reported_model, name
                )
        for value in (None, "", " ", "unexpected", 123, False):
            envelope = json.loads(wire(REVIEW))
            if value is None:
                del envelope["model"]
            else:
                envelope["model"] = value
            with self.assertRaisesRegex(ProtocolError, "model_mismatch"):
                ChatHTTP(
                    URL,
                    "mock",
                    120,
                    False,
                    transport=lambda _, obj=envelope: (200, json.dumps(obj)),
                ).generate("prompt", "text")

    def test_review_bounds(self) -> None:
        for length, status in [
            (MAX_DIAGNOSTIC, "review"),
            (MAX_DIAGNOSTIC + 1, "schema_error"),
            (131073, "schema_error"),
        ]:
            result = validate(REVIEW.replace("test ambiguity", "z" * length), TEXT)
            self.assertEqual(result.validator, status)
            self.assertLessEqual(len(result.diagnostic), MAX_DIAGNOSTIC)

    def test_successful_all_reported_worker(self) -> None:
        with TemporaryDirectory() as tmp, patch("http.client.HTTPConnection") as client:
            root = Path(tmp).resolve()
            bundle = runner.prepare(CONFIG, root)
            (bundle / "descriptions.json").write_text(
                json.dumps([TEXT] * 70), encoding="utf-8"
            )
            (root / "run.json").write_text("{}", encoding="utf-8")
            raw = json.dumps(example())
            response = client.return_value.getresponse.return_value
            response.getheader.return_value = None
            response.status = 200
            response.read.return_value = wire(raw)
            runner.launch(
                bundle,
                {"model": "mock", "timeout": 120, "hosted": False},
                "mock",
                URL,
                "",
            )
            rows = [
                json.loads(line)
                for line in (root / "requests.jsonl").read_bytes().splitlines()
            ]
            self.assertEqual(len(rows), 70)
            self.assertEqual(client.call_count, 70)
            for record in rows:
                self.assertEqual(record["validator_disposition"], "accepted")
                self.assertEqual(record["reply"]["text"], raw)

    def test_mixed_worker_credentials_and_replay(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            run, config = mock_run(root, mixed, MARKER)
            raw = run / "requests.jsonl"
            rows = [json.loads(line) for line in raw.read_bytes().splitlines()]
            self.assertEqual(len(rows), 70)
            self.assertEqual(
                [r["validator_disposition"] for r in rows[:22]],
                [
                    "accepted",
                    "review",
                    "invalid_json",
                    "schema_error",
                    "refusal",
                    "incomplete",
                    "unsupported_response",
                    "model_mismatch",
                    "refusal",
                    "response_too_large",
                    "protocol_error",
                    "protocol_error",
                    *(["transport_error"] * 4),
                    *(["credential_exposure"] * 5),
                    "schema_error",
                ],
            )
            self.assertEqual(rows[1]["reply"]["reported_model"], "mock-alias")
            self.assertGreater(len(rows[3]["reply"]["text"]), 131072)
            self.assertTrue(all(len(r["diagnostic"]) <= MAX_DIAGNOSTIC for r in rows))
            self.assertEqual(rows[6]["reply"]["finish"], "tool_calls")
            self.assertEqual(rows[6]["reply"]["usage"], {"total_tokens": 8})
            self.assertEqual(
                [r["failure"] for r in rows[12:16]],
                ["http_302", "http_429", "http_503", "TimeoutError"],
            )
            for i in [6, 7, *range(16, 21)]:
                self.assertEqual(rows[i]["reply"]["text"], "")
            self.assertEqual(len(read(run / "ai/case_scores.csv")), 70)
            self.assertEqual(len(read(run / "ai/field_scores.csv")), 300)
            repeat = root / "replay"
            repeat.mkdir()
            replay(root, config, raw, repeat)
            tables = list(run.glob("*/*.csv"))
            self.assertEqual(len(tables), 15)
            for path in tables:
                self.assertEqual(
                    path.read_bytes(), (repeat / path.relative_to(run)).read_bytes()
                )
            for folder in (run, repeat):
                for path in folder.rglob("*"):
                    if path.is_file():
                        data = path.read_text(encoding="utf-8")
                        for marker in (
                            MARKER,
                            ENCODED,
                            ENCODED.replace("\\", "\\\\"),
                            "discard this tool content",
                            "discard error body",
                        ):
                            self.assertNotIn(marker, data, path)

    def test_malformed_exchanges_cannot_earn_credit(self) -> None:
        # Use the standard HTTP parser on in-memory bytes, including premature EOF.
        def response(i: int) -> http.client.HTTPResponse:
            content = EMPTY if i == 0 else REVIEW
            tokens = {
                0: b"NaN",
                65: b"Infinity",
                66: b"-Infinity",
                67: b"NaN",
                64: b'"unknown"',
            }
            body = wire(content).replace(
                b'"total_tokens": 8', b'"total_tokens": ' + tokens.get(i, b"8")
            )
            body = body.ljust(274)
            declared = len(body) + (20 if i == 68 else 0)
            header = f"HTTP/1.1 200 OK\r\nContent-Length: {declared}\r\n\r\n"
            sock = Mock()
            sock.makefile.return_value = io.BytesIO(header.encode() + body)
            reply = http.client.HTTPResponse(sock)
            self.addCleanup(reply.close)
            reply.begin()
            return reply

        with TemporaryDirectory() as tmp:
            run, _ = mock_run(Path(tmp).resolve(), response)
            log = [
                json.loads(line)
                for line in (run / "requests.jsonl").read_bytes().splitlines()
            ]
            self.assertEqual(len(log), 70)
            for i in (0, 65, 66, 67, 68):
                self.assertEqual(log[i]["validator_disposition"], "protocol_error")
                self.assertEqual(log[i]["reply"]["text"], "")
            self.assertEqual(log[69]["validator_disposition"], "review")
            self.assertEqual(log[69]["reply"]["usage"], {"total_tokens": 8})
            self.assertEqual(log[64]["validator_disposition"], "review")
            self.assertEqual(log[64]["reply"]["usage"], {})
            for method in ("ai", "hybrid"):
                cases = read(run / method / "case_scores.csv")
                self.assertEqual(len(cases), 70)
                for case in cases[65:69]:
                    self.assertEqual(case["error_class"], "protocol_error")
                    self.assertEqual(case["disposition_match"], "0")
                self.assertEqual(cases[69]["disposition_match"], "1")
            self.assertEqual(read(run / "ai/case_scores.csv")[0]["covered"], "0")

    def test_standalone_replay_rejects_changed_gold(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            run, config = mock_run(root, mixed)
            gold = root / config["gold_csv"]
            original = gold.read_bytes()
            # Change one reported value in the disposable copy, preserving the schema.
            changed = original.replace(b"Multichannel LED", b"White LED", 1)
            self.assertNotEqual(original, changed)
            gold.write_bytes(changed)
            out = root / "replay"
            out.mkdir()
            with (
                patch("ai_benchmark.evaluation.fixtures") as labels,
                self.assertRaisesRegex(ValueError, "metadata_gold"),
            ):
                replay(root, config, run / "requests.jsonl", out)
            labels.assert_not_called()
            self.assertEqual(list(out.iterdir()), [])
            gold.write_bytes(original)
            replay(root, config, run / "requests.jsonl", out)
            tables = list(out.glob("*/*.csv"))
            self.assertEqual(len(tables), 15)
            for path in tables:
                self.assertEqual(
                    path.read_bytes(), (run / path.relative_to(out)).read_bytes()
                )

    def test_tampering_before_scoring(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            run, config = mock_run(root, mixed, MARKER)
            log = run / "requests.jsonl"
            original = log.read_bytes()
            lines = original.splitlines(keepends=True)
            a, b = map(json.loads, lines[:2])
            a["reply"], b["reply"] = b["reply"], a["reply"]
            swapped = b"".join(
                [
                    json.dumps(a).encode() + b"\n",
                    json.dumps(b).encode() + b"\n",
                    *lines[2:],
                ]
            )
            changes = [
                (log, original.replace(b"test ambiguity", b"new reason")),
                (log, b"".join(lines[:-1])),
                (log, b"".join(lines[::-1])),
                (log, swapped),
                (run / "run.json", b"{}"),
                (run / "bundle/prompt.txt", b"other"),
                (run / "bundle/descriptions.json", b"[]"),
                (run / "cache.json", b"{}"),
                (root / runner.CONFIG, b"{}"),
            ]
            out = root / "clean"
            out.mkdir()
            with patch("ai_benchmark.evaluation.fixtures") as labels:
                for path, modified in changes:
                    with self.subTest(path=path):
                        saved = path.read_bytes()
                        self.assertNotEqual(saved, modified)
                        path.write_bytes(modified)
                        with self.assertRaises(ValueError):
                            replay(root, config, log, out)
                        path.write_bytes(saved)
                        self.assertEqual(list(out.iterdir()), [])
                labels.assert_not_called()
