"""The machine surface: the same facts as the report, rendered for a program.

`digline.report` is the document for world 3, written for a person who did not
choose English. This is the other recipient. One subject, two renderings — and
**one** rendering per recipient, which is the whole reason this package exists:
every `--json` the CLI prints and every response the MCP server returns is built
by a function in here, so two front ends cannot drift into two answers. The one
thing the server adds to such a document is the run's `key`, beside it, on three
tools; `contract.py` says where that is pinned.

It is the one place where fixed decision 9's boundary is a function you can
point at. Nothing in here emits a `Verdict.reason`, a suspension reason, or
metadata a `Disclosure` does not cover — a reason is payload, and the far side
of this boundary is a CI log or a model's context.

Pure, like the report: no I/O, no clock, held to it by
`tests/test_layering.py`. (ADR 0011 §6)
"""

from digline.wire.compare import compare_json, config_json, delta_json
from digline.wire.contract import (
    EXIT_INTERNAL,
    EXIT_OK,
    EXIT_UNJUDGED,
    EXIT_USAGE,
    EXIT_WORSE,
    OUTPUT_VERSION,
    exit_code,
    run_exit_code,
)
from digline.wire.diff import check_json, diff_json, interval_json
from digline.wire.explain import explain_json, fact_json
from digline.wire.launch import (
    STOP_REASONS,
    RunCheck,
    RunCheckEstimate,
    RunStopped,
    StopReason,
    run_check_json,
    run_stopped_json,
)
from digline.wire.log import log_json
from digline.wire.promotion import PromotionCheck, promotion_check_json
from digline.wire.record_compare import (
    RecordComparison,
    SetupValue,
    episode_shape,
    record_compare_json,
)
from digline.wire.recorder import (
    SuiteRecordings,
    TenantRecorder,
    recorder_status_json,
)
from digline.wire.recordings import (
    REVIEW,
    Listed,
    ListedGroup,
    Shape,
    import_listing_json,
)
from digline.wire.reference import ReferenceCheck, reference_check_json
from digline.wire.refusal import WITHHELD, refusal_text
from digline.wire.run import (
    RESUMED_JUDGES,
    contradiction_notes,
    resumed_judges_note,
    run_document,
    run_json,
    runs_json,
    usage_lines,
)
from digline.wire.suggest import (
    ProposedCheck,
    SuggestGroup,
    Suggestion,
    suggest_json,
)
from digline.wire.version import ahead_note, writer_ahead
from digline.wire.where import (
    STATES,
    WHERE_DOCS,
    State,
    Where,
    docs_url,
    where_command,
    where_json,
    where_said,
)

__all__ = [
    "contradiction_notes",
    "EXIT_INTERNAL",
    "EXIT_OK",
    "EXIT_UNJUDGED",
    "EXIT_USAGE",
    "EXIT_WORSE",
    "OUTPUT_VERSION",
    "REVIEW",
    "STATES",
    "WHERE_DOCS",
    "WITHHELD",
    "Listed",
    "ListedGroup",
    "ProposedCheck",
    "RecordComparison",
    "SetupValue",
    "Shape",
    "State",
    "PromotionCheck",
    "ReferenceCheck",
    "SuggestGroup",
    "Suggestion",
    "SuiteRecordings",
    "TenantRecorder",
    "Where",
    "ahead_note",
    "check_json",
    "compare_json",
    "config_json",
    "delta_json",
    "diff_json",
    "docs_url",
    "episode_shape",
    "exit_code",
    "explain_json",
    "fact_json",
    "import_listing_json",
    "interval_json",
    "log_json",
    "promotion_check_json",
    "STOP_REASONS",
    "RunCheck",
    "RunCheckEstimate",
    "RunStopped",
    "StopReason",
    "run_check_json",
    "run_stopped_json",
    "record_compare_json",
    "reference_check_json",
    "recorder_status_json",
    "refusal_text",
    "run_document",
    "run_exit_code",
    "run_json",
    "runs_json",
    "suggest_json",
    "RESUMED_JUDGES",
    "resumed_judges_note",
    "usage_lines",
    "where_command",
    "where_json",
    "where_said",
    "writer_ahead",
]
