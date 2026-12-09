"""`one_of` runs through pytest-digline as every other check does.

A `suite.toml` reaches the plugin through `host.loader.load_suite`, the
loader the command line uses, so the token and a case's list in `expect`
need nothing of the plugin's own. A real pytest in a subprocess, as the
plugin's other end-to-end tests run it; the run is not promoted, so what is
read is the run file it wrote. (ADR 0069 §2, as amended 2026-12-06)
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

SUITE = """\
from digline.core import OneOf
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="staging",
    name="router",
    assertions=[OneOf(choices_from="labels", field="label")],
    cases=[
        Case(id="t-01", expect={"labels": ["refund", "shipping"]}),
        Case(id="t-02", expect={"labels": "other"}),
    ],
)


def target(case):
    return Response(output={"label": "refund"})
"""


def test_a_suite_with_one_of_runs_and_records_its_verdicts(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    (tmp_path / "suite.py").write_text(SUITE, encoding="utf-8")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            os.devnull,
            "--rootdir",
            str(tmp_path),
            "--digline-suite",
            "suite.py",
            "--digline-run",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    [document] = (tmp_path / ".digline" / "acme" / "runs" / "router").glob("*.json")
    run = json.loads(document.read_text(encoding="utf-8"))
    statuses = {
        result["case_id"]: [verdict["status"] for verdict in result["verdicts"]]
        for result in run["results"]
    }
    assert statuses == {"t-01": ["pass"], "t-02": ["fail"]}
    [verdict] = run["results"][0]["verdicts"]
    # Recorded since schema 26, which added the word; at 25 it was held out,
    # so a 1.5 reader read the run. (ADR 0069 §2, as amended 2026-12-06; ADR
    # 0080 §1)
    assert verdict["check_type"] == "one_of"
