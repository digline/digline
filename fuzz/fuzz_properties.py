"""The property tests of `tests/test_properties.py`, driven by Atheris.

Hypothesis draws inputs from strategies; Atheris mutates bytes and keeps the
ones that reach new code in digline. `test.hypothesis.fuzz_one_input` joins the
two: Atheris supplies the bytes, Hypothesis turns them into the same inputs its
strategies describe, and the property is asserted as in the suite. So a target
here finds a defect only where a property of the suite is false, never a
"crash" in a harness written for the fuzzer.

    python fuzz/fuzz_properties.py <target> -max_total_time=60

`<target>` is one of `TARGETS`. Every flag after it is libFuzzer's. A failing
property raises, Atheris writes the input it failed on beside the working
directory and exits non-zero, and Hypothesis prints the example.

Run by `.github/workflows/fuzz.yml`, on Linux x86_64 only: Atheris ships no
other wheel, which is why it lives in the `fuzz` dependency group and never in
`dev`.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

import atheris

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

# Instrumented so that Atheris is guided by coverage of digline itself.
with atheris.instrument_imports(include=["digline"]):
    import test_properties as p

TARGETS: dict[str, Callable[..., None]] = {
    "identity": p.test_identity_ignores_how_a_check_is_judged_and_the_hash_does_not,
    "floor-width": p.test_a_floor_width_moves_no_identity,
    "hash-order": p.test_the_hash_is_one_value_for_one_suite_in_any_order,
    "adapter-judged": p.test_declaring_how_an_adapter_is_judged_moves_neither,
    "projection": p.test_a_projected_name_reads_back_as_the_name,
    "grouped-name": p.test_a_grouped_name_splits_back_into_its_two_parts,
    "count": p.test_a_well_formed_count_is_read_as_written,
    "any-count": p.test_any_other_text_is_read_or_refused_and_nothing_else,
    "neutralised": p.test_neutralising_twice_is_neutralising_once,
}


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in TARGETS:
        sys.exit(f"usage: {sys.argv[0]} <{'|'.join(TARGETS)}> [libFuzzer flags]")
    target = TARGETS[sys.argv.pop(1)]
    atheris.Setup(sys.argv, target.hypothesis.fuzz_one_input)  # type: ignore[attr-defined]
    atheris.Fuzz()


if __name__ == "__main__":
    main()
