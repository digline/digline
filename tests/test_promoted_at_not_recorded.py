"""An empty `promoted_at` is *not recorded* where the document names no writer,
and a refusal where it names one (ADR 0084 §1).

`promoted_at` and `digline_version` arrived together, at schema 10, so a
reference written before them carries neither. The six example references
committed before that are such references, and `project` refused them as
*not promoted*. The two guards the field stood for stay: a run of a digline
that stamps every promotion, with no stamp, is not projected to commit, and a
served projection of one is not read where a reference belongs.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from tests.test_project_served import stored_as_baseline, unpromoted
from tests.test_projection import Table, promoted

from digline.core import ProjectionRefusedError, project, project_served
from digline.core.run import Run, SystemConfig, run_from_json
from digline.report.log import sighting
from digline.store import NotAReferenceError

ROOT = Path(__file__).resolve().parent.parent

#: The example references written before schema 10, measured on 2026-12-11:
#: no `promoted_at` and no `digline_version`. Named, so that one gaining a
#: writer, or a seventh losing it, is a change somebody sees.
UNSTAMPED = (
    "examples/external-app/.digline/helpdesk/baselines/routing.json",
    "examples/langchain/.digline/riverbend/baselines/handbook.json",
    "examples/langchain4j/.digline/northwind/baselines/support.json",
    "examples/llamaindex/.digline/kestrel/baselines/hire.json",
    "examples/operator/.digline/northwind/baselines/support.json",
    "examples/quickstart-toml/.digline/northwind/baselines/support.json",
)


def example(path: str) -> Run:
    return run_from_json((ROOT / path).read_text(encoding="utf-8"))


def test_the_examples_without_a_writer_are_the_six_named() -> None:
    """The guard on the guard: the parametrized test below runs over a list,
    and an empty or stale list would pass over nothing."""
    found = sorted(
        str(path.relative_to(ROOT))
        for path in ROOT.glob("examples/*/.digline/*/baselines/*.json")
        if not example(str(path.relative_to(ROOT))).digline_version
    )
    assert found == sorted(UNSTAMPED)
    for path in UNSTAMPED:
        assert not example(path).promoted_at, path


@pytest.mark.parametrize("path", UNSTAMPED)
def test_a_reference_from_before_the_stamp_is_projected(
    path: str, tmp_path: Path
) -> None:
    reference = example(path)
    projected = project(reference, Table())
    assert projected.projected
    # Not recorded, and nothing writes a date in.
    assert projected.promoted_at == ""
    store = stored_as_baseline(tmp_path, projected)
    assert store.read_baseline(reference.tenant, reference.suite) == projected


def test_a_run_whose_writer_stamps_and_has_no_stamp_is_not_projected() -> None:
    """The first guard: a run of this version, never promoted and with no
    answers, is refused, and the sentence no longer says *not promoted*."""
    run = promoted(promoted_at="", digline_version="1.7.1")
    assert not any(case.responses for case in run.results)
    with pytest.raises(ProjectionRefusedError) as refused:
        project(run, Table())
    message = str(refused.value)
    assert "written by digline 1.7.1, which stamps every promotion" in message
    assert "not promoted" not in message


def test_a_served_projection_among_the_baselines_is_refused(tmp_path: Path) -> None:
    """The second guard: a served projection of a run of this version, with no
    answers, stands where a reference belongs and is refused."""
    bare = replace(unpromoted(), results=promoted().results)
    assert not any(case.responses for case in bare.results)
    store = stored_as_baseline(tmp_path, project_served(bare, Table()))
    with pytest.raises(NotAReferenceError) as refused:
        store.read_baseline("acme", "support")
    assert "not promoted" not in str(refused.value)


def test_a_reference_without_a_writer_still_carries_no_answers() -> None:
    """Accepting the missing stamp did not accept the answers."""
    reference = example(UNSTAMPED[0])
    answered = promoted(promoted_at="", results=unpromoted().results)
    assert not answered.digline_version and not reference.digline_version
    with pytest.raises(ProjectionRefusedError, match="recorded answers"):
        project(answered, Table())


# --------------------------------------------------------------------------- #
# The same shape in `sighting`: the writer before *declared nothing*
# (ADR 0084 §3.2)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "path", [path for path in UNSTAMPED if not example(path).target_config.values]
)
def test_an_old_reference_with_an_empty_configuration_is_not_recorded(
    path: str,
) -> None:
    """These references crossed the step that wrote `{}` for a configuration
    nobody recorded, and name no writer: `log` said they *declared no
    configuration*."""
    reference = example(path)
    found = sighting(reference.target_config, writer=reference.digline_version)
    assert found.absence == "not_recorded"


def test_an_empty_configuration_a_writer_names_is_declared() -> None:
    """The control: from schema 10 a writer recorded what the target declared,
    and `{}` is a declaration."""
    found = sighting(SystemConfig(), writer="1.7.1")
    assert found.absence == "declared_nothing"


def test_three_of_the_six_carry_an_empty_target_configuration() -> None:
    """The guard on the parametrization above."""
    assert (
        len([path for path in UNSTAMPED if not example(path).target_config.values]) == 3
    )
