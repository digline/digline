"""A command that calls nothing builds no Bedrock client. (#1174, #1176)

Building a `bedrock-runtime` client resolves the AWS credentials (botocore
1.44.19, `Session.create_client`), and `digline-bedrock` built one in every
constructor, so every command that loaded a Bedrock suite resolved them: a
read-only tool of `digline-mcp` among them. The plugin builds it on first use
now, and here two commands that call nothing are run on a `suite.toml` whose
target is Bedrock's, with no credential anywhere and a `boto3.client` that
fails if it is asked for a client: `get_baseline` over MCP, and `digline run
--check`.

The reference they read is made first, by a run whose client answers. And the
control: with the client failing, `digline run` does fail, because a run is
what builds one.

What this does not cover: the core's TOML loader still constructs the target
while the suite is loaded, and a `suite.py` builds it at import. With the
plugin's client built on first use, that construction resolves the region and
nothing else, without opening the credentials file, and
`test_loading_reads_no_credential.py` holds that for both forms and for the
three plugins, in a process of its own. (#1176)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import anyio
import boto3  # pyright: ignore[reportMissingTypeStubs]
import pytest
from mcp.types import CallToolResult

from digline.cli.main import main
from digline_mcp.server import build_server

SUITE_TOML = """\
[suite]
tenant = "acme"
environment = "staging"
name = "qa"
cases = "cases.json"

[target]
type = "provider"
provider = "bedrock/anthropic.claude-3-haiku-20240307-v1:0"
prompt_file = "prompt.md"
max_tokens = 64

  [target.pricing]
  input_per_mtok = 0.25
  output_per_mtok = 1.25

[[assertions]]
type = "contains"
needle = "Rome"
"""


class Answering:
    """A `bedrock-runtime` client that answers "Rome." in the region asked."""

    def __init__(self, region: str | None) -> None:
        self.meta = type("Meta", (), {"region_name": region})()

    def converse(self, **request: Any) -> dict[str, Any]:
        return {
            "output": {
                "message": {"role": "assistant", "content": [{"text": "Rome."}]}
            },
            "stopReason": "end_turn",
            "usage": {"inputTokens": 10, "outputTokens": 2, "totalTokens": 12},
        }


def answering(service: str, region_name: str | None = None) -> Answering:
    return Answering(region_name)


def refuse(*args: Any, **kwargs: Any) -> Any:
    raise AssertionError("a Bedrock client was built by a command that calls nothing")


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A Bedrock suite with a promoted reference, and an environment with a
    region and no credential, no profile, no files under `~/.aws` and no
    instance metadata. Then `boto3.client` refuses."""
    for name in (
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
        "AWS_PROFILE",
        "AWS_REGION",
        "AWS_ROLE_ARN",
        "AWS_WEB_IDENTITY_TOKEN_FILE",
        "AWS_CONTAINER_CREDENTIALS_RELATIVE_URI",
        "AWS_CONTAINER_CREDENTIALS_FULL_URI",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-west-1")
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "no-config"))
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(tmp_path / "no-credentials"))
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    monkeypatch.setattr(boto3, "DEFAULT_SESSION", None)
    (tmp_path / "suite.toml").write_text(SUITE_TOML, encoding="utf-8")
    (tmp_path / "prompt.md").write_text("Capital of Italy?\n", encoding="utf-8")
    (tmp_path / "cases.json").write_text('[{"id": "one"}]', encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    monkeypatch.setattr(boto3, "client", answering)
    assert main(["run", "--suite", "suite.toml"]) == 0
    promoted = ["promote", "--suite", "suite.toml", "--run", "latest"]
    assert main([*promoted, "--replacing", "none"]) == 0
    monkeypatch.setattr(boto3, "client", refuse)
    return tmp_path


def test_get_baseline_over_mcp_builds_no_client(root: Path) -> None:
    async def go() -> object:
        server = build_server(str(root), None, None, names="clear", table=None)
        return await server.call_tool(
            "get_baseline", {"suite": str(root / "suite.toml")}
        )

    result = anyio.run(go)
    assert isinstance(result, CallToolResult)
    assert not result.is_error, result.content
    assert result.structured_content is not None
    # The reference is the one run made, promoted: its key is that run's.
    (promoted,) = (root / ".digline").glob("acme/runs/qa/*.json")
    assert result.structured_content["suite"] == "qa"
    assert result.structured_content["key"] == promoted.stem


def test_run_check_builds_no_client(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    assert main(["run", "--suite", "suite.toml", "--check"]) == 0
    err = capsys.readouterr().err
    assert "1 case × 1 sample = 1 call to the target" in err
    assert "this was run --check" in err


def test_the_control_a_run_builds_one(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The same environment, and `run`: its preflight builds the client, and
    the refusing `boto3.client` stops it before the first call."""
    capsys.readouterr()
    assert main(["run", "--suite", "suite.toml"]) == 70
    assert "a Bedrock client was built" in capsys.readouterr().err
