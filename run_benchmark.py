"""Benchmark the frozen Stage 3 extractor in a fresh build directory."""

import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"


def snapshot() -> dict[str, str]:
    """Cover existing project files, including untracked frozen build products."""
    files = [p for p in ROOT.iterdir() if p.is_file()] + [BUILD / ".gitignore"]
    for folder in (
        "assets",
        "config",
        "data",
        "docs",
        "src",
        "synthetic",
        "tests",
        "websites",
        "benchmark",
        "benchmark_fixtures",
        "build/stage3",
        "build/stage4",
    ):
        base = ROOT / folder
        if base.is_symlink():
            raise ValueError(f"unsafe source: {base}")
        files.extend(base.rglob("*"))
    hashes = {}
    for path in sorted(files):
        if path.is_symlink():
            raise ValueError(f"unsafe source: {path}")
        if (
            path.is_file()
            and "__pycache__" not in path.parts
            and path.name != ".DS_Store"
        ):
            hashes[path.relative_to(ROOT).as_posix()] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    return hashes


def verify(config: dict, hashes: dict[str, str]) -> None:
    extraction = json.loads(
        (ROOT / "config/extraction.json").read_text(encoding="utf-8")
    )
    websites = json.loads((ROOT / "config/websites.json").read_text(encoding="utf-8"))
    if (
        config["schema_version"] != 1
        or config["timing_repetitions"] != 5
        or config["fields"] != extraction["fields"]
        or config["statuses"] != extraction["statuses"]
        or config["baseline_input_dir"] != "build/stage3"
        or config["fixture_inputs"] != "benchmark_fixtures/metadata_inputs.csv"
        or config["fixture_gold"] != "benchmark_fixtures/metadata_gold.csv"
        or set(config["fixture_sha256"]) != {"metadata_inputs.csv", "metadata_gold.csv"}
        or len(config["frozen_sha256"]) != 33
    ):
        raise ValueError("unexpected benchmark settings or incomplete manifest")
    for folder, expected in (
        ("", config["frozen_sha256"]),
        ("benchmark_fixtures/", config["fixture_sha256"]),
        ("websites/", extraction["frozen_websites_sha256"]),
        ("data/ground_truth/", websites["ground_truth_sha256"]),
    ):
        for name, digest in expected.items():
            if hashes.get(folder + name) != digest:
                raise ValueError(f"missing file or hash mismatch: {folder}{name}")


def run(config_path: Path, destination: Path | None) -> None:
    if config_path != ROOT / "config/benchmark.json" or BUILD.is_symlink():
        raise ValueError("use the supplied benchmark config and local build directory")
    before = snapshot()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    verify(config, before)
    output = ROOT / (destination or Path(config["output_dir"]))
    if (
        output.parent != BUILD
        or not re.fullmatch(r"[\w-]+", output.name)
        or output.is_symlink()
        or output.exists()
    ):
        raise ValueError(f"select a fresh direct child of build/: {output}")

    from benchmark.predict import predict

    with TemporaryDirectory(dir=BUILD) as tmp:
        staging = Path(tmp)
        try:
            predict(
                ROOT / config["baseline_input_dir"] / "raw_listings.csv",
                ROOT / config["fixture_inputs"],
                config["fields"],
                config["timing_repetitions"],
                staging,
            )
            from benchmark.evaluate import evaluate

            evaluate(ROOT, config, staging)
        finally:
            after = snapshot()
            if before != after:
                changed = sorted(
                    k
                    for k in before.keys() | after.keys()
                    if before.get(k) != after.get(k)
                )
                raise ValueError(f"project changed during benchmark: {changed}")
        if output.exists() or output.is_symlink():
            raise ValueError(f"occupied destination: {output}")
        staging.rename(output)
    print(f"Verified {len(before)} files before and after. Wrote {output}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/benchmark.json"))
    parser.add_argument("--build-dir", type=Path)
    args = parser.parse_args()
    try:
        run(ROOT / args.config, args.build_dir)
    except (ValueError, KeyError, TypeError, OSError, csv.Error) as exc:
        print(f"Stage 5 failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
