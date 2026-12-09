"""Starts app-quarkus and asks it one question, with a fake key and no provider.

A build says the service compiles; it says nothing about the configuration
the extension reads when the service starts, or about the answer the endpoint
gives. This says both, against a fake OpenAI on 127.0.0.1:

1. **The API is the declared one, not the URL's.** The service is started
   twice with the base URL left at OpenAI's own, and asked nothing: the one
   question this script sends goes to the fake, in step 2.
   - First with `chat-model.mode` emptied, the control: the extension then
     chooses from the URL, and its log has to say it chose the Responses API.
     This is what the declaration in `application.properties` is there to
     stop, and it shows the log is read.
   - Then as declared: the extension writes that line only when it chooses,
     so the log has to carry no choice at all.
2. **One answer, end to end.** The service is started again with its base URL
   on a fake Chat Completions server, and `/evaluate` is asked one question.
   `data`, `usage.tokens` and `config` have to be what the fake answered and
   what `application.properties` declares, and the fake has to have been
   asked once, on `/chat/completions`, for the model and the token limit
   declared there.

    mvn -B -f app-quarkus/pom.xml package -DskipTests
    python3 check_quarkus.py

Needs Java 21 and the jar `mvn package` builds. Standard library only, like
`stub.py`. The key it passes is `fake`, and nothing it starts listens anywhere
but 127.0.0.1, except the service itself, which binds where Quarkus binds.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
JAR = HERE / "app-quarkus" / "target" / "quarkus-app" / "quarkus-run.jar"

#: What the fake model says, and the counts it reports for it.
REPLY = "Order 4821 is due Thursday. — Northwind Support"
PROMPT_TOKENS = 12
COMPLETION_TOKENS = 7

#: What `application.properties` declares, as `/evaluate` reports it.
CONFIG = {
    "provider": "openai",
    "model": "gpt-4o-mini",
    "temperature": 0.0,
    "max_tokens": 512,
}

#: What the extension writes at startup when no mode is declared, and only
#: then: the API it chose from the base URL.
CHOSE = "no mode was configured, so it was selected from the base URL"
RESPONSES = "targets the Responses API"

#: The prices `SupportService` hardcodes, USD per million tokens.
INPUT_PER_MTOK = 0.15
OUTPUT_PER_MTOK = 0.60


class _Fake(BaseHTTPRequestHandler):
    """A Chat Completions endpoint that answers every request the same way,
    and keeps the bodies it was sent."""

    received: list[dict[str, Any]] = []

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length) or b"{}")
        _Fake.received.append({"path": self.path, "body": body})
        if not self.path.endswith("/chat/completions"):
            self.send_error(404, "only /chat/completions is faked")
            return
        answer = {
            "id": "chatcmpl-fake",
            "object": "chat.completion",
            "created": 0,
            "model": body.get("model", ""),
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": REPLY},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": PROMPT_TOKENS,
                "completion_tokens": COMPLETION_TOKENS,
                "total_tokens": PROMPT_TOKENS + COMPLETION_TOKENS,
            },
        }
        data = json.dumps(answer).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: Any) -> None:
        pass


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _start(port: int, log: Path, *properties: str) -> subprocess.Popen[bytes]:
    """The service on `port`, its key `fake`, its output in `log`. No
    provider key from the environment reaches it."""
    env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
    command = [
        "java",
        f"-Dquarkus.http.port={port}",
        "-Dquarkus.langchain4j.openai.api-key=fake",
        *properties,
        "-jar",
        str(JAR),
    ]
    with log.open("wb") as out:
        return subprocess.Popen(command, stdout=out, stderr=subprocess.STDOUT, env=env)


def _wait_up(port: int, app: subprocess.Popen[bytes], log: Path) -> None:
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if app.poll() is not None:
            sys.exit(f"the service exited ({app.returncode}):\n{log.read_text()}")
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.25)
    sys.exit(f"the service did not listen on {port} within 60s:\n{log.read_text()}")


def _stop(app: subprocess.Popen[bytes]) -> None:
    app.terminate()
    try:
        app.wait(timeout=20)
    except subprocess.TimeoutExpired:
        app.kill()
        app.wait()


def _startup_lines(log: Path) -> list[str]:
    return [
        line
        for line in log.read_text(errors="replace").splitlines()
        if "OpenAiRecorder" in line
        or "Deprecated configuration" in line
        or "Unrecognized configuration" in line
    ]


def main() -> int:
    if not JAR.is_file():
        sys.exit(f"no {JAR.relative_to(HERE)}: run `mvn package` in app-quarkus first")
    logs = HERE / "app-quarkus" / "target"
    failures: list[str] = []

    # 1. OpenAI's own base URL, asked nothing: the control, then as declared.
    for name, properties in (
        ("mode emptied", ("-Dquarkus.langchain4j.openai.chat-model.mode=",)),
        ("as declared", ()),
    ):
        port = _free_port()
        log = logs / f"check-{name.replace(' ', '-')}.log"
        app = _start(port, log, *properties)
        try:
            _wait_up(port, app, log)
        finally:
            _stop(app)
        lines = _startup_lines(log)
        print(f"with OpenAI's base URL, {name}, asked nothing:")
        for line in lines or ["(no line about the mode or the configuration)"]:
            print("  " + line)
        chose = [line for line in lines if CHOSE in line]
        if name == "mode emptied":
            if not any(RESPONSES in line for line in chose):
                failures.append(f"the control: the log does not say {RESPONSES!r}")
        else:
            if chose:
                failures.append("the extension chose the API, the mode is not read")
            if any("configuration" in line for line in lines):
                failures.append("a configuration property is deprecated or unknown")

    # 2. A fake Chat Completions server, asked one question.
    fake = ThreadingHTTPServer(("127.0.0.1", _free_port()), _Fake)
    threading.Thread(target=fake.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{fake.server_address[1]}/v1"
    port = _free_port()
    log = logs / "check-fake.log"
    app = _start(port, log, f"-Dquarkus.langchain4j.openai.base-url={base_url}")
    try:
        _wait_up(port, app, log)
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/evaluate",
            data=json.dumps({"question": "Where is order 4821?"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            answer: dict[str, Any] = json.loads(response.read())
    finally:
        _stop(app)
        fake.shutdown()

    print("against the fake, one question:")
    print("  data:", json.dumps(answer.get("data")))
    print("  usage:", json.dumps(answer.get("usage")))
    print("  config:", json.dumps(answer.get("config")))
    print("  the fake was asked on:", [r["path"] for r in _Fake.received])
    sent = [
        r["body"] for r in _Fake.received if r["path"].endswith("/chat/completions")
    ]
    print(
        "  the fake was asked:",
        json.dumps(
            [
                {k: b.get(k) for k in ("model", "temperature", "max_completion_tokens")}
                for b in sent
            ]
        ),
    )

    if answer.get("data") != REPLY:
        failures.append("data is not what the fake said")
    usage: dict[str, Any] = answer.get("usage") or {}
    tokens = {"input_tokens": PROMPT_TOKENS, "output_tokens": COMPLETION_TOKENS}
    if usage.get("tokens") != tokens:
        failures.append(f"usage.tokens is not {tokens}")
    cost = (PROMPT_TOKENS * INPUT_PER_MTOK + COMPLETION_TOKENS * OUTPUT_PER_MTOK) / 1e6
    if abs(float(usage.get("cost_usd", -1)) - cost) > 1e-12:
        failures.append(f"usage.cost_usd is not {cost}")
    if answer.get("config") != CONFIG:
        failures.append(f"config is not {CONFIG}")
    if len(sent) != 1 or len(_Fake.received) != 1:
        failures.append("the fake was not asked once, on /chat/completions")
    elif (sent[0].get("model"), sent[0].get("max_completion_tokens")) != (
        CONFIG["model"],
        CONFIG["max_tokens"],
    ):
        failures.append("the fake was not asked for the declared model and limit")

    for failure in failures:
        print("FAILED:", failure)
    print("ok" if not failures else f"{len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
