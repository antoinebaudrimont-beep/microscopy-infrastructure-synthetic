"""One independent call per input, in order. Persist failures as attempts."""

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Protocol

from .validation import Outcome, validate


@dataclass(frozen=True)
class Reply:
    text: str
    reported_model: str | None = None
    usage: dict[str, int] = field(default_factory=dict)
    refusal: str | None = None
    finish: str | None = None
    unsupported: bool = False


class ExchangeFailure(Exception):
    """Safe diagnostic supplied by a transport adapter."""

    def __init__(self, code: str = "protocol_error") -> None:
        self.code = code
        super().__init__(code)


class Model(Protocol):
    def generate(self, prompt: str, description: str) -> Reply:
        """Return one reply or raise on failure. Never retry."""
        ...


def assess(reply: Reply, description: str, failure: str) -> Outcome:
    if failure:
        category = (
            failure
            if failure
            in {
                "model_mismatch",
                "credential_exposure",
                "protocol_error",
                "response_too_large",
            }
            else "transport_error"
        )
        return Outcome("unavailable", category, failure)
    if reply.unsupported:
        return Outcome("unknown", "unsupported_response", "unsupported generation")
    if reply.refusal:
        return Outcome("refusal", "refusal", "provider refusal")
    if reply.finish not in (None, "stop"):
        return Outcome("unknown", "incomplete", "incomplete generation")
    return validate(reply.text, description)


def predict(
    bundle: Path, model: Model, destination: Path, *, manifest_sha256: str
) -> None:
    prompt = (bundle / "prompt.txt").read_bytes().decode("utf-8")
    inputs = json.loads((bundle / "descriptions.json").read_text(encoding="utf-8"))
    if (
        not isinstance(inputs, list)
        or len(inputs) != 70
        or not all(isinstance(s, str) for s in inputs)
    ):
        raise ValueError("expected 70 descriptions")
    with destination.open("x", encoding="utf-8", newline="") as stream:
        for index, description in enumerate(inputs):
            started = datetime.now(UTC).isoformat()
            start = perf_counter()
            failure = ""
            try:
                reply = model.generate(prompt, description)
            except Exception as exc:  # noqa: BLE001 - record each failed attempt
                # Messages, tracebacks and response headers can contain credentials.
                failure = (
                    exc.code if isinstance(exc, ExchangeFailure) else type(exc).__name__
                )
                reply = Reply("")
            outcome = assess(reply, description, failure)
            record = {
                "index": index,
                "manifest_sha256": manifest_sha256,
                "description_sha256": hashlib.sha256(
                    description.encode("utf-8")
                ).hexdigest(),
                "started_utc": started,
                "seconds": perf_counter() - start,
                "reply": asdict(reply),
                "failure": failure,
                "model_disposition": outcome.model,
                "validator_disposition": outcome.validator,
                "diagnostic": outcome.diagnostic,
            }
            stream.write(json.dumps(record) + "\n")
            stream.flush()
