"""Offline checks for the qualified local request. Never contact oMLX."""

import hashlib
import json
import os
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from test_stage6_corrections import wire
from test_stage6_offline import CONFIG, MARKER, ROOT
from test_stage6_validation import REVIEW

import run_ai_benchmark as runner
from ai_benchmark.evaluation import replay
from ai_benchmark.http_adapter import ChatHTTP, ProtocolError

PROFILE = json.loads((ROOT / "config/qwen4_omlx.json").read_bytes())
MODEL = "Qwen4-35B-A3B-oQ4e-mtp"
URL = "http://127.0.0.1:8000/v1/chat/completions"
OPTIONS = {
    "temperature": 0.5,
    "top_p": 1.0,
    "top_k": 20,
    "max_tokens": 4096,
    "chat_template_kwargs": {"enable_thinking": False},
}


class LocalProfile(unittest.TestCase):
    def test_profile_and_fixed_request(self) -> None:
        self.assertIs(PROFILE["allow_live_requests"], False)
        self.assertIs(PROFILE["require_api_key"], True)
        self.assertEqual(PROFILE["model"], MODEL)
        self.assertEqual(PROFILE["model_aliases"], [])
        self.assertEqual(
            PROFILE["endpoint_sha256"], hashlib.sha256(URL.encode()).hexdigest()
        )
        self.assertEqual(PROFILE["generation"], OPTIONS)
        for override in (
            {"stream": True},
            {"messages": []},
            {"model": "other"},
            {"top_k": True},
            {"max_tokens": -1},
            {"top_p": 2},
            {"temperature": float("nan")},
            {"chat_template_kwargs": {"enable_thinking": True}},
            {"chat_template_kwargs": {"enable_thinking": 0}},
            {"chat_template_kwargs": {"enable_thinking": False, "extra": 1}},
        ):
            with self.subTest(override=override), self.assertRaises(ValueError):
                ChatHTTP(URL, MODEL, 300, False, generation=OPTIONS | override)

    def test_unexpected_reasoning(self) -> None:
        for content, count in (("unexpected", 0), (None, 1)):
            data = json.loads(wire(REVIEW, MODEL, reasoning_content=content))
            data["usage"]["completion_tokens_details"] = {"reasoning_tokens": count}
            response = json.dumps(data)
            adapter = ChatHTTP(
                URL,
                MODEL,
                300,
                False,
                generation=OPTIONS,
                transport=lambda _, raw=response: (200, raw),
            )
            with self.assertRaisesRegex(ProtocolError, "protocol_error"):
                adapter.generate("test", "example")

    def test_isolated_worker_and_replay(self) -> None:
        args = runner.parser().parse_args(
            [
                "--live",
                "--backend",
                "http-local",
                "--provider",
                "omlx",
                "--model",
                MODEL,
                "--approved-requests",
                "70",
            ]
        )
        with (
            TemporaryDirectory() as tmp,
            patch.object(runner, "ROOT", Path(tmp).resolve()),
            patch.dict(os.environ, {"STAGE6_ENDPOINT": URL, "STAGE6_API_KEY": ""}),
            patch("http.client.HTTPConnection") as client,
        ):
            root = runner.ROOT
            for name in (*CONFIG["frozen_sha256"], CONFIG["prompt_file"]):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, root / name)
            shutil.copytree(ROOT / "ai_benchmark", root / "ai_benchmark")
            config = CONFIG | PROFILE
            with self.assertRaises(ValueError):
                runner.authorize(config, args)
            config["allow_live_requests"] = True
            (root / runner.CONFIG).write_text(json.dumps(config), encoding="utf-8")
            for invalid in ("", " ", "bad\r\nheader"):
                os.environ["STAGE6_API_KEY"] = invalid
                with self.assertRaisesRegex(ValueError, "STAGE6_API_KEY"):
                    runner.run(args)
            client.assert_not_called()
            self.assertFalse((root / runner.BUILD).exists())

            os.environ["STAGE6_API_KEY"] = MARKER
            response = client.return_value.getresponse.return_value
            response.status = 200
            response.getheader.return_value = None
            response.read.side_effect = [
                wire(MARKER, MODEL),
                *([wire(REVIEW, MODEL)] * 69),
            ]
            run = runner.run(args)
            self.assertEqual(client.call_count, 70)
            client.assert_called_with("127.0.0.1:8000", timeout=300)
            manifest = json.loads((run / "run.json").read_bytes())
            self.assertEqual(manifest["parameters"]["generation"], OPTIONS)
            self.assertEqual(manifest["approved_requests"], 70)
            descriptions = json.loads((run / "bundle/descriptions.json").read_bytes())
            prompt = (run / "bundle/prompt.txt").read_text(encoding="utf-8")
            calls = client.return_value.request.call_args_list
            for call, text in zip(calls, descriptions, strict=True):
                method, path, body, headers = call.args
                self.assertEqual((method, path), ("POST", "/v1/chat/completions"))
                self.assertEqual(headers["Authorization"], "Bearer " + MARKER)
                self.assertEqual(
                    json.loads(body),
                    OPTIONS
                    | {
                        "model": MODEL,
                        "stream": False,
                        "messages": [
                            {"role": "system", "content": prompt},
                            {"role": "user", "content": text},
                        ],
                    },
                )
            log = run / "requests.jsonl"
            rows = list(map(json.loads, log.read_bytes().splitlines()))
            self.assertEqual(rows[0]["failure"], "credential_exposure")
            self.assertTrue(
                all(r["validator_disposition"] == "review" for r in rows[1:])
            )
            out = root / "replay"
            out.mkdir()
            replay(root, config, log, out)
            tables = list(out.glob("*/*.csv"))
            self.assertEqual(len(tables), 15)
            for table in tables:
                self.assertEqual(
                    table.read_bytes(), (run / table.relative_to(out)).read_bytes()
                )
            for directory in (run, out):
                for file in directory.rglob("*"):
                    if file.is_file():
                        self.assertNotIn(MARKER.encode(), file.read_bytes())
