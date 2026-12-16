"""A command that calls no model reads no credential, for each plugin. (#1176)

Loading a suite builds its target: the core's TOML loader constructs it, and a
`suite.py` builds it when it is imported. Every command loads the suite, a
read-only tool of `digline-mcp` included (ADR 0052). So whatever a plugin's
constructor reads, every command reads. Measured at `35f70bcf`: the Anthropic
and OpenAI targets read nothing when built, and the Bedrock one opened the
shared credentials file, `~/.aws/credentials`, because botocore parses it while
resolving the region. It reads the region now with that file pointed at
nothing (`digline_bedrock.client.configured_region`).

Each test runs, **in a process of its own**, every command that calls no
model on a suite with a promoted reference: `run --check`, `where`,
`reference`, and every tool of `digline-mcp` annotated read-only. That process
watches `os.environ` for the credential variables and the audit hook for an
`open` of the credentials file, so a read is seen however deep it is. A
separate process, because a read made by an import in this one, earlier, would
not be made again. The control is the same process building the client: it
reads one, for each plugin, which is what says the watch can see a read.

What this does not cover: the config file `~/.aws/config` is still opened by a
Bedrock suite where no variable names the region, because that is where the
profile's region is written. It is configuration, and it is not watched here.
A key written in it, which AWS allows, is read with it.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import boto3  # pyright: ignore[reportMissingTypeStubs]
import pytest

import digline_anthropic.target
import digline_openai.client
from digline.cli.main import main

#: What a credential is here: a variable that holds a key or says where one is,
#: for any of the three plugins.
CREDENTIAL_VARIABLES = (
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_SESSION_TOKEN",
    "AWS_SHARED_CREDENTIALS_FILE",
    "AWS_WEB_IDENTITY_TOKEN_FILE",
    "AWS_CONTAINER_CREDENTIALS_RELATIVE_URI",
    "AWS_CONTAINER_CREDENTIALS_FULL_URI",
    "AWS_CONTAINER_AUTHORIZATION_TOKEN",
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "OPENAI_API_KEY",
)

MODELS = {
    "anthropic": "claude-haiku-4-5",
    "openai": "gpt-4o-mini",
    "bedrock": "eu.anthropic.claude-haiku-4-5-20251001-v1:0",
}

TARGETS = {
    "anthropic": ("digline_anthropic", "AnthropicTarget"),
    "openai": ("digline_openai", "OpenAITarget"),
    "bedrock": ("digline_bedrock", "BedrockTarget"),
}


def suite_toml(plugin: str) -> str:
    return f"""\
[suite]
tenant = "acme"
environment = "dev"
name = "qa"
cases = "cases.json"

[target]
type = "provider"
provider = "{plugin}/{MODELS[plugin]}"
prompt_file = "prompt.md"
max_tokens = 64

  [target.pricing]
  input_per_mtok = 0.25
  output_per_mtok = 1.25

[[assertions]]
type = "contains"
needle = "Rome"
"""


def suite_py(plugin: str) -> str:
    module, name = TARGETS[plugin]
    return f"""\
from pathlib import Path

from digline.core import Contains
from digline.run import Case, Suite
from {module} import {name}

target = {name}(
    Path(__file__).parent / "prompt.md", model="{MODELS[plugin]}", max_tokens=64
)
suite = Suite(
    tenant="acme",
    environment="dev",
    name="qa",
    assertions=[Contains(needle="Rome")],
    cases=[Case(id="one")],
)
"""


#: Run in the child: watch, run every command that calls no model, report.
#: With `--build`, build the target's client after them: the control.
CHILD = r"""
import json, os, sys

CREDENTIALS = frozenset(json.loads(sys.argv[1]))
suite, build = sys.argv[2], sys.argv[3] == "build"
aws = os.path.realpath(os.environ["DIGLINE_TEST_AWS"])
read, opened = [], []


class Watched(dict):
    def __getitem__(self, key):
        if key in CREDENTIALS:
            read.append(key)
        return super().__getitem__(key)

    def get(self, key, default=None):
        if key in CREDENTIALS:
            read.append(key)
        return super().get(key, default)

    def __contains__(self, key):
        if key in CREDENTIALS:
            read.append(key)
        return super().__contains__(key)


def hook(event, args):
    if event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
        path = os.path.realpath(os.fsdecode(args[0]))
        if path.startswith(aws) and os.path.basename(path) == "credentials":
            opened.append(path)


os.environ = Watched(os.environ)
sys.addaudithook(hook)

import contextlib, io
import anyio
from digline.cli.main import main
from digline_mcp.server import build_server

ran = {}
quiet = contextlib.redirect_stdout(io.StringIO())
with quiet, contextlib.redirect_stderr(io.StringIO()):
    ran["run --check"] = main(["run", "--suite", suite, "--check"])
    ran["where"] = main(["where", "--tenant", "acme", "--suite", suite])
    ran["reference"] = main(["reference", "--suite", suite])

    async def tools():
        server = build_server(".", None, None, names="clear", table=None)
        answered = {}
        for tool in await server.list_tools():
            if tool.annotations is None or not tool.annotations.read_only_hint:
                continue
            arguments = {"suite": suite}
            if tool.name == "diff":
                arguments |= {"run1": "latest", "run2": "latest"}
            if tool.name in ("record_status", "suggest"):
                arguments = {"tenant": "acme"}
            if tool.name == "where":
                arguments = {"tenant": "acme", "suite": suite}
            try:
                result = await server.call_tool(tool.name, arguments)
            except Exception as exc:
                answered[tool.name] = type(exc).__name__
            else:
                answered[tool.name] = "error" if result.is_error else "answered"
        return answered

    ran["mcp"] = anyio.run(tools)

    if build:
        from digline.host import load_suite, load_target

        _, loaded = load_suite(suite)
        target = load_target(None, loaded, suite)
        chat = getattr(target, "chat", None)
        try:
            if chat is not None and hasattr(chat, "build"):
                chat.build()
            elif chat is not None:
                chat.client()
            else:
                target._client()
        except Exception as exc:
            ran["built"] = type(exc).__name__
        else:
            ran["built"] = "built"

said = {"read": sorted(set(read)), "opened": sorted(set(opened)), "ran": ran}
print(json.dumps(said))
"""


def anthropic_client() -> Any:
    reply = SimpleNamespace(
        content=[
            SimpleNamespace(
                type="text",
                text="Rome.",
                name="",
                id="",
                input=None,
                tool_use_id="",
                content=None,
            )
        ],
        usage=SimpleNamespace(
            input_tokens=10,
            output_tokens=2,
            cache_read_input_tokens=0,
            cache_creation_input_tokens=0,
            output_tokens_details=None,
            cache_creation=None,
            inference_geo=None,
        ),
        stop_reason="end_turn",
        model=MODELS["anthropic"],
    )

    def create(**_: object) -> object:
        return reply

    return SimpleNamespace(messages=SimpleNamespace(create=create))


def openai_client() -> Any:
    reply = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="Rome.", refusal=None, tool_calls=None),
                finish_reason="stop",
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=10,
            completion_tokens=2,
            prompt_tokens_details=SimpleNamespace(
                cached_tokens=0, cache_write_tokens=0
            ),
            completion_tokens_details=None,
        ),
        model=MODELS["openai"],
        system_fingerprint=None,
    )

    def create(**_: object) -> object:
        return reply

    return SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )


class BedrockClient:
    def __init__(self, region: str | None) -> None:
        self.meta = SimpleNamespace(region_name=region)

    def converse(self, **_: Any) -> dict[str, Any]:
        return {
            "output": {
                "message": {"role": "assistant", "content": [{"text": "Rome."}]}
            },
            "stopReason": "end_turn",
            "usage": {"inputTokens": 10, "outputTokens": 2, "totalTokens": 12},
        }


def openai_built(base_url: str | None, api_key: str | None) -> Any:
    return openai_client()


def bedrock_built(service: str, region_name: str | None = None) -> BedrockClient:
    return BedrockClient(region_name)


def environment(root: Path, region_from: str) -> dict[str, str]:
    """Every credential variable set, both AWS files present, and the region
    from the variable or from the profile in the config file."""
    aws = root / "aws"
    aws.mkdir()
    (aws / "config").write_text("[default]\nregion = eu-west-1\n", encoding="utf-8")
    (aws / "credentials").write_text(
        "[default]\naws_access_key_id = AKIAEXAMPLE\naws_secret_access_key = x\n",
        encoding="utf-8",
    )
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("AWS_", "ANTHROPIC_", "OPENAI_", "DIGLINE_"))
    }
    env |= {
        "HOME": str(root),
        "AWS_CONFIG_FILE": str(aws / "config"),
        "AWS_SHARED_CREDENTIALS_FILE": str(aws / "credentials"),
        "AWS_ACCESS_KEY_ID": "AKIAEXAMPLE",
        "AWS_SECRET_ACCESS_KEY": "x",
        "AWS_EC2_METADATA_DISABLED": "true",
        "ANTHROPIC_API_KEY": "sk-example",
        "OPENAI_API_KEY": "sk-example",
        "DIGLINE_TEST_AWS": str(aws),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if region_from == "variable":
        env["AWS_DEFAULT_REGION"] = "eu-west-1"
    return env


@pytest.fixture
def made(
    request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, str, dict[str, str]]:
    """A suite of the plugin's, in the form asked, with a promoted reference
    made by a run whose client is a fake."""
    plugin, form, region_from = request.param
    env = environment(tmp_path, region_from)
    for key in [key for key in os.environ if key.startswith("AWS_")]:
        monkeypatch.delenv(key)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(boto3, "DEFAULT_SESSION", None)
    suite = f"suite.{form}"
    (tmp_path / "suite.toml").write_text(suite_toml(plugin), encoding="utf-8")
    if form == "py":
        (tmp_path / "suite.py").write_text(suite_py(plugin), encoding="utf-8")
    (tmp_path / "prompt.md").write_text("Capital of Italy?\n", encoding="utf-8")
    (tmp_path / "cases.json").write_text('[{"id": "one"}]', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        digline_anthropic.target, "build_client", lambda: anthropic_client()
    )
    monkeypatch.setattr(digline_openai.client, "build_client", openai_built)
    monkeypatch.setattr(boto3, "client", bedrock_built)
    assert main(["run", "--suite", suite]) == 0
    promoted = ["promote", "--suite", suite, "--run", "latest", "--replacing", "none"]
    assert main(promoted) == 0
    return tmp_path, suite, env


def child(root: Path, suite: str, env: dict[str, str], *, build: bool) -> Any:
    done = subprocess.run(
        [
            sys.executable,
            "-c",
            CHILD,
            json.dumps(CREDENTIAL_VARIABLES),
            suite,
            "build" if build else "commands",
        ],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr[-3000:]
    return json.loads(done.stdout.strip().splitlines()[-1])


CASES = [
    pytest.param((plugin, form, region_from), id=f"{plugin}-{form}-{region_from}")
    for plugin in ("anthropic", "openai", "bedrock")
    for form in ("toml", "py")
    for region_from in ("variable", "profile")
    if plugin == "bedrock" or region_from == "variable"
]


@pytest.mark.parametrize("made", CASES, indirect=True)
def test_no_command_that_calls_no_model_reads_a_credential(
    made: tuple[Path, str, dict[str, str]],
) -> None:
    root, suite, env = made
    seen = child(root, suite, env, build=False)
    assert seen["read"] == [], seen
    assert seen["opened"] == [], seen
    ran = seen["ran"]
    assert ran["run --check"] == 0, ran
    assert ran["where"] == 0, ran
    assert ran["reference"] == 0, ran
    # Each reading tool loads the suite. These answer from the reference, so
    # an error among them would be one that stopped before reading it.
    for tool in ("list_runs", "get_run", "get_baseline", "compare", "explain"):
        assert ran["mcp"][tool] == "answered", (tool, ran["mcp"])


@pytest.mark.parametrize("made", CASES, indirect=True)
def test_the_control_building_the_client_reads_one(
    made: tuple[Path, str, dict[str, str]],
) -> None:
    """The same watch sees a read when the client is built: the SDK's key
    variable, or for Bedrock the credentials chain."""
    root, suite, env = made
    seen = child(root, suite, env, build=True)
    assert seen["ran"]["built"] == "built", seen
    assert seen["read"] or seen["opened"], seen


def test_run_check_still_says_no_region_before_spending(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Where nothing gives a region, `run --check` says so, as it did: the
    region is still read when the target is built. A region written only in
    the credentials file is no longer read, because that file is not opened,
    and the sentence says where to write it instead."""
    env = environment(tmp_path, "profile")
    (tmp_path / "aws" / "config").write_text("[default]\n", encoding="utf-8")
    (tmp_path / "aws" / "credentials").write_text(
        "[default]\nregion = eu-west-1\naws_access_key_id = AKIAEXAMPLE\n",
        encoding="utf-8",
    )
    for key in [key for key in os.environ if key.startswith("AWS_")]:
        monkeypatch.delenv(key)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(boto3, "DEFAULT_SESSION", None)
    monkeypatch.setattr(boto3, "client", bedrock_built)
    (tmp_path / "suite.toml").write_text(suite_toml("bedrock"), encoding="utf-8")
    (tmp_path / "prompt.md").write_text("Capital of Italy?\n", encoding="utf-8")
    (tmp_path / "cases.json").write_text('[{"id": "one"}]', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert main(["run", "--suite", "suite.toml", "--check"]) == 64
    err = capsys.readouterr().err
    assert "no AWS region" in err
    assert "write it in the config file" in err
    assert not (tmp_path / ".digline").exists()
