"""What `digline promote --check` found, for a program and for the terminal.

The value is built in the host, which asks the store; here it is only held and
rendered, as `where` is (ADR 0011 §6). `promotion_check_json` is what
`promote --check --json` prints. Its keys, all but `would_write`, are the ones a
`promote --json` would carry: `promote` itself has none today.
"""

from __future__ import annotations

from dataclasses import dataclass

from digline.core.declared import NotPassing
from digline.wire.contract import OUTPUT_VERSION
from digline.wire.text import neutralised

__all__ = ["PromotionCheck", "not_passing_json", "promotion_check_json"]


@dataclass(frozen=True, slots=True)
class PromotionCheck:
    """What a promotion of `run` would write, or the refusal it would raise
    first, asked of the store without writing.

    - `replacing` is the reference the promotion would replace, as it was
      typed: a key, or `none`.
    - `config_hash` is the configuration in force, the one the run is held
      to; `run_config_hash` is the run's own, `None` where the run could not
      be read as this suite's (conditions 1 and 7).
    - `cases` and `checks` count the reference that would be written: its
      cases, and the distinct checks over its cases and its aggregate. `None`
      where it would not be written.
    - `refusal` is `(name, message)`: the exception's class, which is in
      `REFUSALS`, and its sentence. `None` where the promotion would write.
    - `failing` is what the reference that would be written does not pass:
      its cases that measure the system with their failed checks, and its
      run-level checks. `None` where it would not be written (ADR 0072 §2).
    """

    tenant: str
    suite: str
    run: str
    replacing: str
    config_hash: str
    run_config_hash: str | None
    excluding: tuple[str, ...]
    accepting_pins: tuple[str, ...]
    accepting_contradictions: tuple[str, ...]
    cases: int | None
    checks: int | None
    refusal: tuple[str, str] | None
    failing: NotPassing | None = None

    @property
    def would_write(self) -> bool:
        return self.refusal is None


def promotion_check_json(check: PromotionCheck) -> dict[str, object]:
    """The check for a program: the keys of a `promote --json` to come, plus
    `would_write`. A refusal is `{"name", "message"}`, `null` where there is
    none.

    Neutralised whole, as every other document of this package is: a case id
    or a check name with a control or an invisible character reaches a
    program escaped, never raw. (The delta-pass over 1.5.0, F2)"""
    return neutralised(
        {
            "output_version": OUTPUT_VERSION,
            "tenant": check.tenant,
            "suite": check.suite,
            "run": check.run,
            "replacing": check.replacing,
            "cases": check.cases,
            "checks": check.checks,
            "config_hash": check.config_hash,
            "run_config_hash": check.run_config_hash,
            "excluding": list(check.excluding),
            "accepting_pins": list(check.accepting_pins),
            "accepting_contradictions": list(check.accepting_contradictions),
            "would_write": check.would_write,
            # Said beside what would be written, never instead of it: a warning,
            # and the exit stays the one `would_write` decides. (ADR 0072 §2)
            "failing": None
            if check.failing is None
            else not_passing_json(check.failing),
            "refusal": (
                None
                if check.refusal is None
                else {"name": check.refusal[0], "message": check.refusal[1]}
            ),
        }
    )


def not_passing_json(failing: NotPassing) -> dict[str, object]:
    """What a run does not pass, for a program: each case that measures the
    system with its failed checks, and the run-level checks. One shape for
    `promote --check`'s `failing` and `compare`'s `reference_failing`.
    (ADR 0072 §2, §6)"""
    return {
        "cases": [
            {"case_id": case, "checks": list(checks)} for case, checks in failing.cases
        ],
        "run_level": list(failing.run_level),
    }
