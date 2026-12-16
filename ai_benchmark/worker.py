"""Trusted macOS bootstrap. Restrict the interpreter before importing bundle code."""

import ctypes
import hashlib
import http.client
import json
import sys
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Protocol


def restrict(bundle: Path, destination: Path) -> None:
    if sys.platform != "darwin":
        raise RuntimeError("macOS sandbox required")
    profile = f"""(version 1)
    (deny default)
    (allow file-read* (subpath {json.dumps(str(bundle), ensure_ascii=False)}))
    (allow file-write* (literal {json.dumps(str(destination), ensure_ascii=False)}))
    """
    init = ctypes.CDLL("/usr/lib/libsandbox.dylib").sandbox_init
    init.argtypes = [ctypes.c_char_p, ctypes.c_uint64, ctypes.POINTER(ctypes.c_char_p)]
    error = ctypes.c_char_p()
    if init(profile.encode(), 0, ctypes.byref(error)):
        raise RuntimeError("macOS sandbox unavailable")
    try:
        (bundle.parent / "run.json").read_bytes()
    except PermissionError:
        return
    raise RuntimeError("sandbox did not deny sibling reads")


def exchange(body: bytes) -> tuple[int, str]:
    from ai_benchmark.predict import ExchangeFailure

    sys.stdout.buffer.write(body + b"\n")
    sys.stdout.buffer.flush()
    status, data = json.loads(sys.stdin.buffer.readline())
    if not status:
        raise ExchangeFailure(data)
    return status, data


def main() -> None:
    # Preload runtime dependencies while only trusted bootstrap code is running.
    _ = (hashlib.sha256, http.client, dataclass, datetime, Decimal, Protocol)
    bundle = Path.cwd().resolve()
    destination = bundle.parent / "requests.jsonl"
    restrict(bundle, destination)
    sys.path.insert(0, str(bundle))
    from ai_benchmark.http_adapter import ChatHTTP
    from ai_benchmark.predict import predict

    manifest, settings = json.loads(sys.stdin.buffer.readline())
    adapter = ChatHTTP(**settings, transport=exchange)
    predict(bundle, adapter, destination, manifest_sha256=manifest)


if __name__ == "__main__":
    main()
