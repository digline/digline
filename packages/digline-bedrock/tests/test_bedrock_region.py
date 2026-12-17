"""The sentence for a missing region names the variable botocore reads. (#688)

botocore reads the region from `AWS_DEFAULT_REGION`, not from `AWS_REGION`:
set on its own, `AWS_REGION` gives no region, and a user who followed a
sentence naming it got the same sentence back. Measured on 2026-10-24 with no
profile and no instance metadata, at boto3/botocore 1.35.0 — the oldest this
plugin admits — and at 1.43.114, the locked one: `AWS_DEFAULT_REGION` gave a
region at both, `AWS_REGION` alone at neither.

No network and no AWS here: `boto3.client` is replaced by one that raises
`NoRegionError`, which is what botocore raises at construction when the chain
gives no region. And since the client is built on first use (#1176), the
region a target is priced by is read from boto3's session without building
one, so the fixture also takes the chain's region away: no
`AWS_DEFAULT_REGION`, no profile, and a configuration file that does not exist.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from botocore.exceptions import (  # pyright: ignore[reportMissingTypeStubs]
    NoRegionError,
)

from digline_bedrock import BedrockTarget
from digline_bedrock.client import NO_REGION, build_client, configured_region

#: `AWS_REGION` as a variable of its own, not as the tail of AWS_DEFAULT_REGION.
AWS_REGION = re.compile(r"(?<![A-Z_])AWS_REGION\b")

SUITE = """\
[suite]
tenant = "acme"
environment = "dev"
name = "region"
cases = "cases.json"

[target]
type = "provider"
provider = "bedrock/anthropic.claude-3-haiku-20240307-v1:0"
prompt_file = "answer.md"
max_tokens = 50

[[assertions]]
type = "contains"
needle = "yes"
"""


@pytest.fixture
def no_region(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise NoRegionError()

    monkeypatch.setattr("boto3.client", refuse)
    for name in ("AWS_DEFAULT_REGION", "AWS_REGION", "AWS_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "no-config"))
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(tmp_path / "no-credentials"))
    monkeypatch.setattr("boto3.DEFAULT_SESSION", None)


def _sentence() -> str:
    with pytest.raises(ValueError) as raised:
        build_client(None)
    return str(raised.value)


@pytest.mark.usefixtures("no_region")
def test_the_sentence_names_aws_default_region() -> None:
    said = _sentence()
    assert "set AWS_DEFAULT_REGION" in said
    assert not AWS_REGION.search(said), said


@pytest.mark.usefixtures("no_region")
def test_the_sentence_still_names_the_argument_and_the_client() -> None:
    said = _sentence()
    assert "Pass `region=` to the target" in said
    assert "pass a `client=` that already has one" in said


@pytest.mark.usefixtures("no_region")
def test_a_target_with_no_region_says_it_at_construction(tmp_path: Path) -> None:
    prompt = tmp_path / "answer.md"
    prompt.write_text("Answer this: {question}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="set AWS_DEFAULT_REGION"):
        BedrockTarget(prompt, "anthropic.claude-3-haiku-20240307-v1:0", 64)


@pytest.fixture
def profile_in_credentials(
    no_region: None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A profile the credentials file holds and the config file does not. The
    keys in it are made up."""
    (tmp_path / "credentials").write_text(
        "[only-here]\naws_access_key_id = made-up\naws_secret_access_key = made-up\n",
        encoding="utf-8",
    )
    (tmp_path / "config").write_text(
        "[profile other]\nregion = eu-west-1\n", encoding="utf-8"
    )
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(tmp_path / "credentials"))
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "config"))
    monkeypatch.setenv("AWS_PROFILE", "only-here")


@pytest.mark.usefixtures("profile_in_credentials")
def test_a_profile_only_in_the_credentials_file_is_a_region_nobody_gave() -> None:
    """The credentials file is not opened for a region, so botocore does not
    find the profile. The sentence is the one that says what fixes it."""
    with pytest.raises(ValueError) as raised:
        configured_region(None)
    assert str(raised.value) == NO_REGION


@pytest.mark.usefixtures("profile_in_credentials")
def test_the_same_profile_with_a_region_in_the_variable_is_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-central-1")
    assert configured_region(None) == "eu-central-1"


@pytest.mark.usefixtures("profile_in_credentials")
def test_a_suite_with_that_profile_is_refused_and_not_a_crash(tmp_path: Path) -> None:
    (tmp_path / "answer.md").write_text("Answer: {question}\n", encoding="utf-8")
    (tmp_path / "cases.json").write_text('[{"id": "one"}]', encoding="utf-8")
    (tmp_path / "suite.toml").write_text(SUITE, encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-m", "digline.cli", "run", "--check"]
        + ["--suite", "suite.toml"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 64, done.stderr
    assert "no AWS region" in done.stderr and "Traceback" not in done.stderr


def test_the_docstring_names_the_variable_the_chain_reads() -> None:
    doc = build_client.__doc__ or ""
    assert "AWS_DEFAULT_REGION" in doc
    assert not AWS_REGION.search(doc), doc


def test_the_pattern_tells_the_two_variables_apart() -> None:
    """The control for the two tests that refuse `AWS_REGION`: it is found on
    its own and not inside `AWS_DEFAULT_REGION`."""
    assert AWS_REGION.search("set AWS_REGION, or")
    assert not AWS_REGION.search("set AWS_DEFAULT_REGION, or")
