"""Reconstruct the pre-run Qwen4 directory offline. Never launch inference."""

import hashlib
import json
import shutil

import run_ai_benchmark as runner
from tools.launch_after_approval import PREPARED


def main() -> None:
    root = runner.ROOT
    build = root / "build"
    destination = build / "stage6-qwen4-prepared"
    if build.is_symlink() or destination.exists() or destination.is_symlink():
        raise SystemExit("Expected a fresh build/stage6-qwen4-prepared directory.")
    base = json.loads((root / runner.CONFIG).read_bytes())
    profile = json.loads((root / "config/qwen4_omlx.json").read_bytes())
    config = base | profile
    data = (json.dumps(config, indent=2) + "\n").encode("utf-8")
    if (
        config["allow_live_requests"] is not False
        or hashlib.sha256(data).hexdigest() != PREPARED
    ):
        raise SystemExit("The approved offline configuration has changed.")
    runner.verify(config)
    destination.mkdir(mode=0o700)
    sources = [
        *(root / name for name in config["frozen_sha256"]),
        root / config["prompt_file"],
        root / "run_ai_benchmark.py",
        *(root / "ai_benchmark").glob("*.py"),
        *(root / "benchmark").glob("*.py"),
    ]
    for source in sources:
        target = destination / source.relative_to(root)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    shutil.copyfile(
        root / "tools/launch_after_approval.py",
        destination / "launch_after_approval.py",
    )
    (destination / runner.CONFIG).write_bytes(data)
    (destination / runner.BUILD).mkdir()
    print(f"Prepared {destination} offline. Live requests remain disabled.")


if __name__ == "__main__":
    main()
