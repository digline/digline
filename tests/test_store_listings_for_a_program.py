"""Two readings for a program that reads a store. (ADR 0087)

- `digline.host.run_keys`: a suite's stored runs by key and day, in
  `suite_runs`'s order and with its exclusions, without building a run.
- `digline.host.record_status`: what `digline record status` reads, the
  calls not recorded counted by reason and the recordings that arrived since
  the last import. The command calls it.

The runs are written by a real `digline run`, with a target that is a
function. The recordings and their counts are written by digline's recorder,
in a process of their own, wrapping an Anthropic client whose transport
answers locally: no provider and no model is called.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from digline.core.run import SCHEMA_VERSION
from digline.host import load_suite, record_status, run_keys, suite_runs
from digline.store import FileResultStore
from digline.wire import recorder_status_json

SUITE_PY = """\
from digline.core import Contains
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="staging",
    name="listed",
    assertions=[Contains(needle="yes")],
    cases=[Case(id="c1")],
)


def target(case):
    return Response(output="yes", cost_usd=0.01)
"""

CAPTURING_SUITE_PY = """\
from digline.core import JudgeReply, LlmRubric
from digline.run import Case, CaptureSource, Suite


def judge(prompt):
    return JudgeReply(score=1.0, reason="r")


suite = Suite(
    tenant="acme", environment="dev", name="triage",
    assertions=[LlmRubric(rubric="right?", judge=judge, threshold=0.7,
                          tolerance=0.05)],
    cases=[Case(id="by-hand")],
    capture=CaptureSource(cases_file="captured.json", repository="private",
                          check="llm_rubric"),
)
"""

#: An application's process: three calls through digline's recorder, with a
#: ceiling of one byte, so the first is recorded and the next two are not.
APP_PY = """\
import importlib
import sys
from pathlib import Path

from digline.recorder import wrap

httpx2 = importlib.import_module("httpx2")
ANSWER = {
    "id": "msg_1", "type": "message", "role": "assistant",
    "model": "claude-test", "content": [{"type": "text", "text": "Paris"}],
    "stop_reason": "end_turn", "usage": {"input_tokens": 12, "output_tokens": 3},
}


def handle(request):
    return httpx2.Response(200, json=ANSWER)


client = wrap(
    importlib.import_module("anthropic").Anthropic(
        api_key="test",
        http_client=httpx2.Client(transport=httpx2.MockTransport(handle)),
        max_retries=0,
    ),
    app="support",
    tenant="acme",
    root=Path(sys.argv[1]),
)
for _ in range(3):
    client.messages.create(
        model="claude-test", max_tokens=10,
        messages=[{"role": "user", "content": "Capital of France?"}],
        suite="triage",
    )
"""


def digline(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env.pop("DIGLINE_RECORD", None)
    return subprocess.run(
        [sys.executable, "-m", "digline.cli", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


# -- run_keys ----------------------------------------------------------------- #


@pytest.fixture
def runs(tmp_path: Path) -> Path:
    (tmp_path / "suite_listed.py").write_text(SUITE_PY, encoding="utf-8")
    for _ in range(3):
        done = digline(tmp_path, "run", "--suite", "suite_listed.py")
        assert done.returncode == 0, done.stderr
    return tmp_path


def test_the_keys_are_suite_runs_keys_in_its_order(runs: Path) -> None:
    store = FileResultStore(runs)
    listed = suite_runs(store, "acme", "listed", mint=None)
    keyed = run_keys(store, "acme", "listed")
    assert [k.key for k in keyed.keys] == [key for key, _ in listed.runs]
    assert len(keyed.keys) == 3
    assert [k.day for k in keyed.keys] == [
        run.created_at[:10] for _, run in listed.runs
    ]


def test_the_scan_s_exclusions_are_suite_runs_and_a_refused_read_is_not(
    runs: Path,
) -> None:
    """A file named otherwise and one that is not JSON are left out by both.
    A document the read refuses is listed by key here, because nothing is
    read, and is in `suite_runs`'s `refused`: the difference the reading
    says it does not cover."""
    directory = runs / ".digline" / "acme" / "runs" / "listed"
    first = sorted(directory.glob("*.json"))[0]
    shutil.copy(first, directory / "2026-01-01T00-00-00-0000000000000000.json")
    (directory / "torn.json").write_text("{", encoding="utf-8")
    refused_key = "2026-01-02T00-00-00-1111111111111111"
    (directory / f"{refused_key}.json").write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "created_at": "2026-01-02T00:00:00",
                "config_hash": "1111111111111111",
            }
        ),
        encoding="utf-8",
    )

    store = FileResultStore(runs)
    listed = suite_runs(store, "acme", "listed", mint=None)
    keyed = run_keys(store, "acme", "listed")
    assert (keyed.misfiled, keyed.unreadable_count, dict(keyed.skipped)) == (
        listed.misfiled,
        listed.unreadable_count,
        dict(listed.skipped),
    )
    assert (keyed.misfiled, keyed.unreadable_count) == (1, 1)
    assert refused_key in [k.key for k in keyed.keys]
    assert refused_key in [key for key, _ in listed.refused]
    assert refused_key not in [key for key, _ in listed.runs]
    assert next(k for k in keyed.keys if k.key == refused_key).day == "2026-01-02"


def test_the_advice_is_the_lists_in_each_direction(runs: Path) -> None:
    directory = runs / ".digline" / "acme" / "runs" / "listed"
    first, second, _ = sorted(directory.glob("*.json"))
    store = FileResultStore(runs)
    assert run_keys(store, "acme", "listed").advice() == ()

    def declare(path: Path, schema: int) -> tuple[str, ...]:
        document = json.loads(path.read_text(encoding="utf-8"))
        document["schema_version"] = schema
        path.write_text(json.dumps(document), encoding="utf-8")
        found = run_keys(store, "acme", "listed").advice()
        assert found == suite_runs(store, "acme", "listed", mint=None).advice()
        return found

    (older,) = declare(first, SCHEMA_VERSION - 1)
    assert "digline migrate" in older
    (newer,) = declare(first, SCHEMA_VERSION + 1)
    assert "upgrade digline" in newer and "migrate" not in newer
    assert declare(second, SCHEMA_VERSION - 1) == (older, newer)


# -- record_status ------------------------------------------------------------ #


@pytest.fixture
def recorded(tmp_path: Path) -> Path:
    switch = tmp_path / ".digline" / "acme" / "recorder.toml"
    switch.parent.mkdir(parents=True)
    switch.write_text("on = true\nceiling = 1\n", encoding="utf-8")
    (tmp_path / "app.py").write_text(APP_PY, encoding="utf-8")
    (tmp_path / "suite.py").write_text(CAPTURING_SUITE_PY, encoding="utf-8")
    env = dict(os.environ)
    env.pop("DIGLINE_RECORD", None)
    done = subprocess.run(
        [sys.executable, "app.py", str(tmp_path)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert done.returncode == 0, done.stderr
    return tmp_path


def test_the_reading_counts_by_reason_and_since_the_last_import(
    recorded: Path,
) -> None:
    _, loaded = load_suite(str(recorded / "suite.py"), root=recorded)
    (tenant,) = record_status(recorded, loaded=loaded)
    assert tenant.tenant == "acme"
    (triage,) = tenant.suites
    assert triage.suite == "triage"
    assert triage.calls == 1
    assert dict(triage.not_recorded) == {"ceiling": 2}
    # Never imported: `False`, and every recording of the suite since.
    assert (triage.imported, triage.since_last_import) == (False, 1)


def test_without_a_suite_the_import_is_not_read(recorded: Path) -> None:
    (tenant,) = record_status(recorded, tenant="acme")
    (triage,) = tenant.suites
    assert dict(triage.not_recorded) == {"ceiling": 2}
    assert (triage.imported, triage.since_last_import) == (None, None)
    assert triage.import_not_read == "not_named"


def test_a_suite_with_no_capture_source_is_answered_not_refused(
    recorded: Path,
) -> None:
    """`record status --suite` on a suite that declares no `[capture]`
    refused the whole status with 64. It answers now, as `view`'s page does:
    the import is not read, `imported` and `since_last_import` are `null`,
    and `import_not_read` says why. The counts beside it are read as ever.
    (P-1918)"""
    (recorded / "suite.py").write_text(
        # The same suite, up to its capture source, and closed there.
        CAPTURING_SUITE_PY.split("    capture=")[0] + ")\n",
        encoding="utf-8",
    )
    as_json = digline(recorded, "record", "status", "--suite", "suite.py", "--json")
    assert as_json.returncode == 0, as_json.stderr
    ((triage,),) = [
        tenant["recordings"]["suites"]
        for tenant in json.loads(as_json.stdout)["tenants"]
    ]
    assert triage["suite"] == "triage"
    assert (triage["imported"], triage["since_last_import"]) == (None, None)
    assert triage["import_not_read"] == "no_capture"
    assert triage["not_recorded"] == {"ceiling": 2}

    text = digline(recorded, "record", "status", "--suite", "suite.py")
    assert text.returncode == 0, text.stderr
    assert (
        "since the last import: not read, the suite declares no capture source"
        in text.stdout
    )


def test_an_invalid_switch_says_no_place_it_writes_to(recorded: Path) -> None:
    """An invalid switch file keeps the recorder from writing, so the status
    does not say where it writes: it said *writes to:* beside *refused:*.
    The control, the same tenant with a valid file, still says it. (P-1918)"""
    valid = digline(recorded, "record", "status", "--tenant", "acme")
    assert valid.returncode == 0, valid.stderr
    assert "  writes to:  " in valid.stdout

    switch = recorded / ".digline" / "acme" / "recorder.toml"
    switch.write_text("on = true\nsample = 7\n", encoding="utf-8")
    invalid = digline(recorded, "record", "status", "--tenant", "acme")
    assert invalid.returncode == 0, invalid.stderr
    assert "switch file invalid" in invalid.stdout
    assert "  refused:    " in invalid.stdout
    assert "writes to:" not in invalid.stdout


def test_the_command_prints_the_reading(recorded: Path) -> None:
    _, loaded = load_suite(str(recorded / "suite.py"), root=recorded)
    done = digline(recorded, "record", "status", "--suite", "suite.py", "--json")
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == json.loads(
        json.dumps(recorder_status_json(record_status(recorded, loaded=loaded)))
    )


def test_a_count_that_is_not_a_number_of_calls_is_left_out(recorded: Path) -> None:
    """A negative count in a process's counts file is not a number of calls:
    no recorder writes one, and summed it printed *"not recorded: … -7"*. It
    is left out, as a count that is not an integer already was, and the
    recorder's own count beside it stays. The file is the one the recorder
    wrote, edited as a writer of the store could."""
    (counts_file,) = (recorded / ".digline" / "acme").glob("recordings/*/.counts")
    document = json.loads(counts_file.read_text(encoding="utf-8"))
    document["suites"]["triage"]["not_recorded"]["sampled out"] = -7
    counts_file.write_text(json.dumps(document), encoding="utf-8")

    (tenant,) = record_status(recorded, tenant="acme")
    (triage,) = tenant.suites
    assert dict(triage.not_recorded) == {"ceiling": 2}
    done = digline(recorded, "record", "status", "--tenant", "acme")
    assert done.returncode == 0, done.stderr
    # The line, and not `"-7"` anywhere: the output also says where the recorder
    # writes, and a temporary directory's name can hold it.
    (line,) = [x for x in done.stdout.splitlines() if "not recorded" in x]
    assert "ceiling" in line and "sampled out" not in line, line
