"""One stateless Chat Completions exchange. No redirects, SDK retries or proxies."""

import http.client
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from .predict import ExchangeFailure, Reply
from .validation import invalid_number, unique_keys

MAX_BODY = 1024 * 1024
FINISHES = {"stop", "length", "content_filter", "tool_calls", "function_call"}
ESCAPE = re.compile(
    r'\\(?:u[dD][89aAbB][0-9a-fA-F]{2}\\u[dD][c-fC-F][0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|["\\/bfnrt])'
)


class ProtocolError(ExchangeFailure):
    """Only predefined failure categories are persisted."""


def protect(text: str, token: str) -> None:
    """Inspect wire, envelope and model JSON escapes, including malformed JSON.

    This scan never supplies text to the validator or changes the stored reply.
    """
    if not token:
        return
    for _ in range(3):
        if token in text:
            raise ProtocolError("credential_exposure")
        if "\\" not in text:
            return
        text = ESCAPE.sub(lambda m: json.loads('"' + m[0] + '"'), text)


@dataclass(frozen=True)
class ChatHTTP:
    endpoint: str = field(repr=False)
    model: str
    timeout: int
    hosted: bool
    token: str = field(default="", repr=False)
    aliases: tuple[str, ...] = ()
    transport: Callable[[bytes], tuple[int, str]] | None = field(
        default=None, repr=False
    )
    generation: dict | None = None

    def __post_init__(self) -> None:
        url = urlsplit(self.endpoint)
        local = url.hostname in ("127.0.0.1", "::1")
        if (
            not url.hostname
            or url.username is not None
            or url.query
            or url.fragment
            or not url.path.endswith("/chat/completions")
            or url.scheme not in ("http", "https")
            or local == self.hosted
            or (self.hosted and url.scheme != "https")
            or url.port == 0
            or not all(
                isinstance(s, str) and s.strip() for s in (self.model, *self.aliases)
            )
        ):
            raise ValueError("invalid Chat Completions endpoint, deployment or model")
        # Only the qualified sampling controls may extend the fixed request.
        options = self.generation
        if options is not None and (
            not isinstance(options, dict)
            or set(options)
            != {"temperature", "top_p", "top_k", "max_tokens", "chat_template_kwargs"}
            or type(options["temperature"]) not in (int, float)
            or not 0 <= options["temperature"] <= 2
            or type(options["top_p"]) not in (int, float)
            or not 0 < options["top_p"] <= 1
            or any(
                type(options[k]) is not int or options[k] <= 0
                for k in ("top_k", "max_tokens")
            )
            or options["chat_template_kwargs"] != {"enable_thinking": False}
            or options["chat_template_kwargs"]["enable_thinking"] is not False
        ):
            raise ValueError("invalid generation settings")

    def body(self, prompt: str, description: str) -> bytes:
        return json.dumps(
            {
                **(self.generation or {}),
                "model": self.model,
                "stream": False,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": description},
                ],
            }
        ).encode("utf-8")

    def exchange(self, body: bytes) -> tuple[int, str]:
        url = urlsplit(self.endpoint)
        connection = (
            http.client.HTTPSConnection
            if url.scheme == "https"
            else http.client.HTTPConnection
        )
        client = connection(url.netloc, timeout=self.timeout)
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        try:
            client.request("POST", url.path, body, headers)
            response = client.getresponse()
            if response.status != 200:
                return response.status, ""
            # A bounded HTTPResponse.read can return a complete JSON prefix at EOF.
            length = response.getheader("Content-Length")
            if length is not None:
                length = length.strip(" \t")
                if not re.fullmatch(r"[0-9]+", length):
                    raise ProtocolError
                if response.getheader("Transfer-Encoding") is not None:
                    raise ProtocolError
                length = length.lstrip("0") or "0"
            try:
                raw = response.read(MAX_BODY + 1)
            except http.client.IncompleteRead:
                raise ProtocolError from None
            if len(raw) > MAX_BODY:
                raise ProtocolError("response_too_large")
            if length is not None and length != str(len(raw)):
                raise ProtocolError
            try:
                return 200, raw.decode("utf-8")
            except UnicodeError:
                raise ProtocolError from None
        finally:
            client.close()

    def generate(self, prompt: str, description: str) -> Reply:
        status, data = (self.transport or self.exchange)(self.body(prompt, description))
        if status != 200:
            raise ProtocolError(f"http_{status}")
        protect(data, self.token)
        try:
            envelope = json.loads(
                data, object_pairs_hook=unique_keys, parse_constant=invalid_number
            )
            reported = envelope.get("model")
            if (
                not isinstance(reported, str)
                or not reported.strip()
                or reported not in (self.model, *self.aliases)
            ):
                raise ProtocolError("model_mismatch")
            (choice,) = envelope["choices"]
            message = choice["message"]
            reason = choice["finish_reason"]
            if self.generation is not None:
                details = (envelope.get("usage") or {}).get(
                    "completion_tokens_details"
                ) or {}
                if message.get("reasoning_content") or details.get("reasoning_tokens"):
                    raise ProtocolError
            if (
                message["role"] != "assistant"
                or not isinstance(reason, str)
                or not reason
            ):
                raise ProtocolError
            usage = {
                k: v
                for k, v in (envelope.get("usage") or {}).items()
                if k in ("prompt_tokens", "completion_tokens", "total_tokens")
                and type(v) is int
                and v >= 0
            }
            if (
                message.get("tool_calls")
                or message.get("function_call")
                or reason not in {"stop", "length", "content_filter"}
            ):
                return Reply(
                    "",
                    reported,
                    usage,
                    finish=reason if reason in FINISHES else "unknown",
                    unsupported=True,
                )
            refusal = message.get("refusal")
            if refusal is not None and not isinstance(refusal, str):
                raise ProtocolError
            if reason == "content_filter" and not refusal:
                refusal = "content_filter"
            text = message.get("content")
            if text is None and refusal:
                text = ""
            if not isinstance(text, str):
                raise ProtocolError
            protect(text, self.token)
            protect(refusal or "", self.token)
            return Reply(text, reported, usage, refusal or None, reason)
        except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
            raise ProtocolError from None
