"""The stand-in for Bedrock docs/walkthroughs/java-quarkus-bedrock.md runs against.

It answers the application, through the AWS SDK for Java v2, and the judge,
through digline-bedrock's boto3, on one port of 127.0.0.1, over HTTP/1.1:
what both clients speak to an `http://` endpoint. Nothing here calls a
provider, and every answer, score and token count is fixed:

- `converse`: the ticket's category as JSON, by a word in it, as
  `recorders/node/test/stand-in.mjs` reads it; a ticket that names an order
  asks for `lookup_order` once, then answers.
- `invoke` on an Anthropic model: the same category, as Anthropic's Messages.
- `invoke` on Titan: one Titan result.
- the judge, a `converse` whose system prompt asks for a score: 0 for an
  answer of "other", 1 for any other, with the Node stand-in's reasons.

21 tokens in and 6 out on every call.

    python recorders/java/walkthrough/stand_in.py 18790
"""

from __future__ import annotations

import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import unquote

TOKENS_IN = 21
TOKENS_OUT = 6


def category(text: str) -> str:
    """The ticket's category, by a word in it: "other" where none is found."""
    words = text.lower()
    if "refund" in words:
        return "refund"
    if "deliver" in words or "late" in words or "arrive" in words:
        return "delivery"
    return "other"


def first_text(content: Any) -> str:
    """The first text of a message's content, a string or a list of blocks."""
    if isinstance(content, str):
        return content
    for block in content:
        if isinstance(block, dict) and "text" in block:
            return str(block["text"])  # pyright: ignore[reportUnknownArgumentType]
    return ""


def judged(sent: dict[str, Any]) -> dict[str, Any]:
    """The judge's reply: the output follows the line 'Output to judge:'."""
    prompt = first_text(sent["messages"][-1]["content"])
    output = prompt.rsplit("Output to judge:", 1)[-1]
    low = '"other"' in output
    reason = (
        "The category does not fit the ticket."
        if low
        else "The category fits the ticket."
    )
    return {"score": 0.0 if low else 1.0, "reason": reason}


def converse(sent: dict[str, Any]) -> dict[str, Any]:
    usage = {
        "inputTokens": TOKENS_IN,
        "outputTokens": TOKENS_OUT,
        "totalTokens": TOKENS_IN + TOKENS_OUT,
    }
    system = " ".join(str(block.get("text", "")) for block in sent.get("system", []))
    if '"score"' in system:
        text = json.dumps(judged(sent))
        return {
            "output": {"message": {"role": "assistant", "content": [{"text": text}]}},
            "stopReason": "end_turn",
            "usage": usage,
            "metrics": {"latencyMs": 150},
        }
    messages = sent["messages"]
    first = first_text(messages[0]["content"])
    answered = any("toolResult" in block for block in messages[-1]["content"])
    order = re.search(r"order (\d+)", first)
    if order and not answered:
        use = {
            "toolUseId": "tooluse_1",
            "name": "lookup_order",
            "input": {"order": order.group(1)},
        }
        return {
            "output": {"message": {"role": "assistant", "content": [{"toolUse": use}]}},
            "stopReason": "tool_use",
            "usage": usage,
            "metrics": {"latencyMs": 210},
        }
    text = json.dumps({"category": category(first)})
    return {
        "output": {"message": {"role": "assistant", "content": [{"text": text}]}},
        "stopReason": "end_turn",
        "usage": usage,
        "metrics": {"latencyMs": 180},
    }


def invoke(model: str, sent: dict[str, Any]) -> dict[str, Any]:
    if "titan" in model:
        ticket = str(sent.get("inputText", ""))
        return {
            "inputTextTokenCount": TOKENS_IN,
            "results": [
                {
                    "tokenCount": TOKENS_OUT,
                    "outputText": json.dumps({"category": category(ticket)}),
                    "completionReason": "FINISH",
                }
            ],
        }
    ticket = first_text(sent["messages"][0]["content"])
    return {
        "id": "msg_stand_in",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": [
            {"type": "text", "text": json.dumps({"category": category(ticket)})}
        ],
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": TOKENS_IN, "output_tokens": TOKENS_OUT},
    }


class Bedrock(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _body(self) -> bytes:
        if "chunked" in self.headers.get("Transfer-Encoding", "").lower():
            chunks: list[bytes] = []
            while True:
                size = int(self.rfile.readline().split(b";")[0].strip(), 16)
                if size == 0:
                    self.rfile.readline()
                    return b"".join(chunks)
                chunks.append(self.rfile.read(size))
                self.rfile.readline()
        return self.rfile.read(int(self.headers.get("Content-Length", "0")))

    def do_POST(self) -> None:
        raw = self._body()
        sent: dict[str, Any] = json.loads(raw or b"{}")
        found = re.fullmatch(
            r"/model/([^/]+)/(converse|invoke)", self.path.split("?")[0]
        )
        if found is None:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        model = unquote(found.group(1))
        reply = converse(sent) if found.group(2) == "converse" else invoke(model, sent)
        data = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("x-amzn-RequestId", "stand-in")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: Any) -> None:
        return


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 18790
    server = ThreadingHTTPServer(("127.0.0.1", port), Bedrock)
    print(f"stand-in: Bedrock on http://127.0.0.1:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
