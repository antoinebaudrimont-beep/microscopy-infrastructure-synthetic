"""Prepare the Stage 6 input bundle offline. Live execution requires owner approval."""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import NoReturn
from uuid import uuid4

from ai_benchmark.http_adapter import ChatHTTP, ProtocolError, protect
from ai_benchmark.validation import FIELDS, STATUSES, unique_keys
from benchmark.tables import read

ROOT = Path(__file__).resolve().parent
CONFIG = Path("config/ai_benchmark.json")
BUILD = Path("build/stage6")
MODULES = ("__init__.py", "validation.py", "predict.py", "http_adapter.py")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(config: dict) -> None:
    previous = json.loads((ROOT / "config/benchmark.json").read_text(encoding="utf-8"))
    frozen = config["frozen_sha256"]
    if (
        config["schema_version"] != 1
        or config["output_dir"] != str(BUILD)
        or config["input_csv"] != previous["fixture_inputs"]
        or config["gold_csv"] != previous["fixture_gold"]
        or config["rule_predictions"] != "build/stage5/predictions.csv"
        or config["prompt_file"] != "benchmark_fixtures/ai_extraction_prompt.txt"
        or config["fields"] != previous["fields"]
        or set(config["fields"]) != FIELDS
        or config["statuses"] != previous["statuses"]
        or set(config["statuses"]) != STATUSES
        or config["cohort_counts"] != previous["cohort_counts"]
        or config["max_live_requests"] != 70
        or config["concurrency"] != 1
        or config["max_retries"] != 0
        or type(config["request_timeout_seconds"]) is not int
        or config["request_timeout_seconds"] <= 0
        or len(frozen) != 45
        or not {config["input_csv"], config["gold_csv"], config["rule_predictions"]}
        <= frozen.keys()
    ):
        raise ValueError("unexpected settings or incomplete frozen manifest")
    # Integrity reads are bytes only. No labels or old results enter prediction.
    for name, expected in (
        frozen | {config["prompt_file"]: config["prompt_sha256"]}
    ).items():
        path = ROOT / name
        if (
            not path.resolve().is_relative_to(ROOT)
            or path.is_symlink()
            or digest(path) != expected
        ):
            raise ValueError(f"frozen checksum mismatch: {name}")


def prepare(config: dict, run: Path) -> Path:
    bundle = run / "bundle"
    package = bundle / "ai_benchmark"
    package.mkdir(parents=True)
    for name in MODULES:
        shutil.copyfile(ROOT / "ai_benchmark" / name, package / name)
    shutil.copyfile(ROOT / config["prompt_file"], bundle / "prompt.txt")
    if digest(bundle / "prompt.txt") != config["prompt_sha256"]:
        raise ValueError("prompt changed during preparation")
    descriptions = [
        row["technical_text_raw"] for row in read(ROOT / config["input_csv"])
    ]
    if len(descriptions) != config["max_live_requests"]:
        raise ValueError("unexpected input count")
    (bundle / "descriptions.json").write_text(
        json.dumps(descriptions, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return bundle


def identifier(value: str) -> bool:
    return bool(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/@+-]*", value))


def authorize(config: dict, args: argparse.Namespace) -> dict:
    if not args.live:
        if any(
            v is not None
            for v in (
                args.backend,
                args.model,
                args.provider,
                args.approved_requests,
                args.approved_tokens,
            )
        ):
            raise ValueError("backend, model, provider and budget require --live")
        return {}
    if (
        config["allow_live_requests"] is not True
        or not args.backend
        or not args.model
        or config["backend"] != args.backend
        or config["model"] != args.model
        or not args.provider
        or not identifier(args.provider)
        or not identifier(args.model)
    ):
        raise ValueError(
            "live mode requires enabled config, approved backend and model, and named provider"
        )
    hosted = args.backend == "http-hosted"
    if hosted and (
        args.approved_requests != config["max_live_requests"]
        or not args.approved_tokens
        or args.approved_tokens <= 0
    ):
        raise ValueError(
            "hosted mode requires approved 70 requests and a positive estimated token budget"
        )
    endpoint = os.environ.get("STAGE6_ENDPOINT", "")
    aliases = config.get("model_aliases", [])
    if (
        args.provider != config.get("provider")
        or hashlib.sha256(endpoint.encode()).hexdigest()
        != config.get("endpoint_sha256")
        or not isinstance(aliases, list)
        or not all(isinstance(a, str) and identifier(a) for a in aliases)
    ):
        raise ValueError("unapproved provider, endpoint or aliases")
    settings = {
        "aliases": aliases,
        "model": args.model,
        "hosted": hosted,
        "timeout": config["request_timeout_seconds"],
    }
    if "generation" in config:
        if not isinstance(config["generation"], dict):
            raise ValueError("invalid generation settings")
        settings["generation"] = config["generation"]
    try:
        ChatHTTP(endpoint, **settings)
    except ValueError:
        raise ValueError("invalid STAGE6_ENDPOINT for this deployment") from None
    return settings


def launch(
    bundle: Path, settings: dict, manifest: str, endpoint: str, token: str
) -> None:
    """Broker exactly the authorized requests. The sandbox has no socket authority."""
    adapter = ChatHTTP(endpoint, token=token, **settings)
    prompt = (bundle / "prompt.txt").read_bytes().decode("utf-8")
    inputs = json.loads((bundle / "descriptions.json").read_text(encoding="utf-8"))
    worker = ROOT / "ai_benchmark/worker.py"
    command = [sys.executable, "-I", "-S", "-B", str(worker)]
    with subprocess.Popen(
        command,
        cwd=bundle,
        env={},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as child:
        assert child.stdin is not None and child.stdout is not None
        try:
            child.stdin.write(
                json.dumps([manifest, settings | {"endpoint": endpoint}]).encode()
                + b"\n"
            )
            child.stdin.flush()
            for description in inputs:
                expected = adapter.body(prompt, description)
                if child.stdout.readline(len(expected) + 2) != expected + b"\n":
                    raise ValueError(
                        "isolated worker failed or requested unexpected input"
                    )
                try:
                    result = adapter.exchange(expected)
                    protect(result[1], token)
                except ProtocolError as exc:
                    result = (0, exc.code)
                except Exception as exc:  # noqa: BLE001 - never forward exception text
                    result = (0, type(exc).__name__)
                child.stdin.write(json.dumps(result).encode() + b"\n")
                child.stdin.flush()
            child.stdin.close()
            if child.wait() != 0:
                raise ValueError("isolated worker failed")
        finally:
            if child.poll() is None:
                child.kill()


def run(args: argparse.Namespace) -> Path:
    if ROOT / args.config != ROOT / CONFIG or ROOT / args.build_dir != ROOT / BUILD:
        raise ValueError(
            "use the supplied configuration and ignored build/stage6 directory"
        )
    base = ROOT / BUILD
    if base.parent.is_symlink() or base.is_symlink():
        raise ValueError("unsafe build path")
    config = json.loads(
        (ROOT / CONFIG).read_text(encoding="utf-8"), object_pairs_hook=unique_keys
    )
    verify(config)
    settings = authorize(config, args)
    endpoint = os.environ.get("STAGE6_ENDPOINT", "") if args.live else ""
    token = os.environ.get("STAGE6_API_KEY", "") if args.live else ""
    if (
        args.live
        and config.get("require_api_key")
        and not re.fullmatch(r"[!-~]+", token)
    ):
        raise ValueError("a valid STAGE6_API_KEY is required for this deployment")
    started = datetime.now(UTC)
    run_id = started.strftime("%Y%m%dT%H%M%SZ-") + uuid4().hex
    output = base / run_id
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        bundle = prepare(config, output)
        metadata = {
            "run_id": run_id,
            "started_utc": started.isoformat(),
            "mode": "live" if args.live else "prepare-only",
            "backend": args.backend,
            "provider": args.provider,
            "model": args.model,
            "endpoint_type": "chat/completions" if args.live else None,
            "parameters": settings,
            "endpoint_sha256": config.get("endpoint_sha256"),
            "config_sha256": digest(ROOT / CONFIG),
            "worker_sha256": digest(ROOT / "ai_benchmark/worker.py"),
            "approved_requests": args.approved_requests,
            "approved_estimated_tokens": args.approved_tokens,
            "prompt_sha256": config["prompt_sha256"],
            "input_sha256": config["frozen_sha256"][config["input_csv"]],
            "python": platform.python_version(),
            "os": platform.system(),
            "release": platform.release(),
            "architecture": platform.machine(),
            "cpu_count": os.cpu_count(),
            "bundle_sha256": {
                str(p.relative_to(bundle)): digest(p)
                for p in sorted(bundle.rglob("*"))
                if p.is_file()
            },
        }
        data = json.dumps(metadata, indent=2) + "\n"
        try:
            protect(data, token)
        except ProtocolError:
            raise ValueError("unsafe run metadata") from None
        (output / "run.json").write_text(data, encoding="utf-8")
        if args.live:
            manifest = digest(output / "run.json")
            launch(bundle, settings, manifest, endpoint, token)
            receipt = {
                "manifest_sha256": manifest,
                "requests_sha256": digest(output / "requests.jsonl"),
            }
            with (output / "cache.json").open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(receipt) + "\n")
            verify(config)
            from ai_benchmark.evaluation import replay

            replay(ROOT, config, output / "requests.jsonl", output)
    finally:
        verify(config)
    return output


class SafeParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # Never echo unrecognized options or their potentially sensitive values.
        super().error(
            "invalid arguments. See --help. Use the environment for credentials."
        )


def parser() -> argparse.ArgumentParser:
    cli = SafeParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--config", type=Path, default=CONFIG)
    cli.add_argument(
        "--build-dir",
        type=Path,
        default=BUILD,
        help="build/stage6 (fresh child per run)",
    )
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument(
        "--prepare-only",
        action="store_true",
        help="verify and prepare without network (default)",
    )
    modes.add_argument(
        "--live",
        action="store_true",
        help="requires explicitly enabled, matching config",
    )
    cli.add_argument(
        "--backend",
        choices=("http-local", "http-hosted"),
        help="Chat Completions via STAGE6_ENDPOINT",
    )
    cli.add_argument("--provider", help="public provider identifier")
    cli.add_argument("--model", help="single approved model identifier")
    cli.add_argument(
        "--approved-requests", type=int, help="owner-approved hosted request count"
    )
    cli.add_argument(
        "--approved-tokens", type=int, help="owner-approved hosted token estimate"
    )
    return cli


def main() -> int:
    try:
        output = run(parser().parse_args())
    except (
        ValueError,
        TypeError,
        KeyError,
        OSError,
        subprocess.CalledProcessError,
    ) as exc:
        print(
            f"Stage 6 failed: {exc}"
            if isinstance(exc, ValueError)
            else f"Stage 6 failed ({type(exc).__name__})",
            file=sys.stderr,
        )
        return 1
    print(f"Verified frozen inputs and prompt before and after. Wrote {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
