"""One owner-triggered run in this private execution copy only."""

import getpass
import json
import os
import re
import sys
import warnings

import run_ai_benchmark as runner

PREPARED = "a49aa58ee63d1f3d91a99c3d981b4c0d2c32d1c81d8e3d015f17158433b03546"


def main() -> int:
    os.umask(0o077)
    args = runner.parser().parse_args()
    if not args.live or args.approved_requests != 70:
        raise SystemExit("Explicit approval of one 70-request run is required.")
    path = runner.ROOT / runner.CONFIG
    if runner.digest(path) != PREPARED or any((runner.ROOT / runner.BUILD).iterdir()):
        raise SystemExit("Changed or already used execution copy. Stop for review.")
    config = json.loads(path.read_bytes())
    runner.verify(config)
    config["allow_live_requests"] = True
    os.environ["STAGE6_ENDPOINT"] = "http://127.0.0.1:8000/v1/chat/completions"
    runner.authorize(config, args)
    if not sys.stdin.isatty():
        raise SystemExit("A private terminal is required.")
    warnings.simplefilter("error", getpass.GetPassWarning)
    key = getpass.getpass("oMLX API key (hidden): ")
    if not re.fullmatch(r"[!-~]+", key):
        raise SystemExit("No valid key supplied. No run started.")
    # Keep the effective deployment configuration for receipt-bound replay.
    path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    os.environ["STAGE6_API_KEY"] = key
    try:
        return runner.main()
    finally:
        os.environ.pop("STAGE6_API_KEY", None)


if __name__ == "__main__":
    sys.exit(main())
