"""Serve a checked, immutable snapshot. The crawler receives only an HTTP origin."""

import hashlib
import re
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler
from pathlib import Path, PurePosixPath
from socketserver import TCPServer
from threading import Thread

import requests
from bs4 import BeautifulSoup


def snapshot(root: Path, expected: dict[str, str]) -> dict[str, bytes]:
    if any(p.is_symlink() for p in (root, *root.parents)) or not root.is_dir():
        raise ValueError(f"unsafe website root: {root}")
    files = {}
    for file in sorted(root.rglob("*")):
        if file.is_symlink():
            raise ValueError(f"symlink in website: {file}")
        if file.is_dir():
            continue
        path = file.relative_to(root).as_posix()
        if (
            path not in expected
            or file.suffix not in {".html", ".css"}
            or not file.is_file()
        ):
            raise ValueError(f"unexpected website file: {path}")
        data = file.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected[path]:
            raise ValueError(f"website checksum mismatch: {path}")
        files[path] = data
    if missing := expected.keys() - files.keys():
        raise ValueError(f"missing website files: {sorted(missing)}")
    return files


@contextmanager
def serve(files: dict[str, bytes], settings: dict) -> Iterator[str]:
    host = settings["bind_host"]
    if host != "127.0.0.1" or settings["transport"] != "loopback_http":
        raise ValueError("only loopback HTTP is allowed")

    class Handler(BaseHTTPRequestHandler):
        timeout = settings["timeout_seconds"]

        def log_message(self, format: str, *args: object) -> None:
            pass

        def do_GET(self) -> None:
            data = files.get(self.path.removeprefix("/"))
            if data is None:
                self.send_error(404)
                return
            self.send_response(200)
            mime = "text/html" if self.path.endswith(".html") else "text/css"
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    with TCPServer((host, settings["port"]), Handler) as server:
        worker = Thread(target=server.serve_forever, args=(0.05,))
        worker.start()
        try:
            yield f"http://{host}:{server.server_address[1]}"
        finally:
            server.shutdown()
            worker.join()


def target(source: str, href: str) -> str:
    # The public catalogue uses only simple relative links in its main content.
    if not re.fullmatch(r"(?:[\w-]+/)*[\w-]+\.html", href):
        raise ValueError(f"{source}: unsafe navigation {href!r}")
    return str(PurePosixPath(source).parent / href)


def fetch(
    session: requests.Session, origin: str, path: str, timeout: float
) -> tuple[BeautifulSoup, dict[str, str]]:
    if not re.fullmatch(r"http://127\.0\.0\.1:\d+", origin):
        raise ValueError("invalid origin")
    target("", path)
    session.trust_env = False
    try:
        response = session.get(
            f"{origin}/{path}", timeout=timeout, allow_redirects=False
        )
    except requests.RequestException as exc:
        raise ValueError(f"{path}: HTTP acquisition failed: {exc}") from exc
    if response.status_code != 200:
        raise ValueError(f"{path}: HTTP {response.status_code}")
    data = response.content
    page = BeautifulSoup(data.decode("utf-8"), "html.parser")
    for tag in page.select("script, style, template, [hidden], [aria-hidden=true]"):
        tag.decompose()
    return page, {
        "source_path": path,
        "http_status": str(response.status_code),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
