"""The client is built on first use, and the region at construction. (#1176)

A target or a judge constructed by a command that calls nothing, a read-only
tool of `digline-mcp` or `digline run --check`, builds no client, and building
one is what resolves the AWS credentials. The region the price list is chosen
by is read without a client, from boto3's session, and the client is built in
that region: on the first call, or by `preflight`, which a run asks before the
first call so that a client that cannot be built fails there.

`boto3.client` is replaced here: by one that raises, where nothing may build a
client, and by one that records the region it was asked for, where something
must. No network, no AWS, and no credential in the environment.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import boto3  # pyright: ignore[reportMissingTypeStubs]
import pytest
from _bedrock_fakes import FakeClient

from digline.run import Case
from digline.targets import ModelPrice, Pricing
from digline_bedrock import BedrockJudge, BedrockTarget

MODEL = "anthropic.claude-3-haiku-20240307-v1:0"
PRICED = Pricing({MODEL: ModelPrice(0.25, 1.25)})


class Built:
    """The regions `boto3.client` was asked for, one per client built."""

    def __init__(self) -> None:
        self.regions: list[str | None] = []

    def __call__(self, service: str, region_name: str | None = None) -> FakeClient:
        assert service == "bedrock-runtime"
        self.regions.append(region_name)
        return FakeClient(region_name)


def refuse(*args: Any, **kwargs: Any) -> Any:
    raise AssertionError("a client was built")


@pytest.fixture(autouse=True)
def chain(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A region from the environment, and nothing else: no profile, no files
    under `~/.aws`, no credential, no instance metadata."""
    for name in (
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
        "AWS_PROFILE",
        "AWS_REGION",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-west-1")
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "no-config"))
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(tmp_path / "no-credentials"))
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    monkeypatch.setattr(boto3, "DEFAULT_SESSION", None)


@pytest.fixture
def built(monkeypatch: pytest.MonkeyPatch) -> Built:
    recorder = Built()
    monkeypatch.setattr(boto3, "client", recorder)
    return recorder


def test_constructing_a_target_and_a_judge_builds_no_client(
    prompt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(boto3, "client", refuse)
    target = BedrockTarget(prompt, MODEL, 64)
    judge = BedrockJudge(MODEL)
    # The region is known all the same, and so is what it prices.
    assert target.region == judge.region == "eu-west-1"
    assert target.config["region"] == "eu-west-1"
    assert repr(target) == f"BedrockTarget(model={MODEL!r}, region='eu-west-1')"


def test_the_region_comes_from_the_session_boto3_would_build_with(
    prompt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A suite that set up boto3's default session, for a profile or a region,
    is priced in that session's region, which is the one `boto3.client` uses."""
    monkeypatch.setattr(boto3, "client", refuse)
    boto3.setup_default_session(  # pyright: ignore[reportUnknownMemberType]
        region_name="eu-central-1"
    )
    assert BedrockTarget(prompt, MODEL, 64).region == "eu-central-1"


def test_the_target_preflight_builds_the_client_in_its_region(
    prompt: Path, built: Built
) -> None:
    target = BedrockTarget(prompt, MODEL, 64, pricing=PRICED)
    assert built.regions == []
    target.preflight([Case(id="one", vars={"country": "Italy"})])
    assert built.regions == ["eu-west-1"]


def test_the_judge_preflight_builds_the_client_in_its_region(built: Built) -> None:
    judge = BedrockJudge(MODEL, pricing=PRICED)
    assert built.regions == []
    judge.preflight()
    assert built.regions == ["eu-west-1"]


def test_the_first_call_builds_it_once_and_in_the_region_priced(
    prompt: Path, built: Built
) -> None:
    target = BedrockTarget(prompt, MODEL, 64, pricing=PRICED, region="eu-west-3")
    assert built.regions == []
    case = Case(id="one", vars={"country": "Italy"})
    target(case)
    target(case)
    assert built.regions == ["eu-west-3"]


def test_a_preflight_that_refuses_builds_nothing(prompt: Path, built: Built) -> None:
    """The checks every provider target makes come first: a model with no
    price is refused before a client is asked for."""
    target = BedrockTarget(prompt, MODEL, 64, pricing=Pricing({}))
    with pytest.raises(Exception, match="has no price"):
        target.preflight([])
    assert built.regions == []


def test_a_client_handed_in_is_the_one_used(
    prompt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(boto3, "client", refuse)
    client = FakeClient("us-east-1")
    target = BedrockTarget(prompt, MODEL, 64, pricing=PRICED, client=client)
    assert target.region == "us-east-1"
    target.preflight([])
    target(Case(id="one", vars={"country": "Italy"}))
    assert len(client.requests) == 1
