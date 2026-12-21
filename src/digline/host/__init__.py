"""The layer that touches the world: the clock, git, and the user's own files.

**The only layer allowed to read the clock and git.** That sentence used to be
written about `digline.cli`, and it was right about the layer and wrong about
its name — it got away with it because there had only ever been one front end.

There are two things in a command-line tool, and only one of them is a command
line. The **host** is the process that has a filesystem, a clock and a git
repository: it reads the time once and passes it down as a value, asks git what
commit this is, imports the user's `suite.py` without touching the bytecode
cache, and reads the files a suite declares as the thing under test. The
**terminal** is argparse, the help text, the printed tables and the exit codes.
Any front end needs the first; only a terminal needs the second.

So `digline.cli` is one host front end, and `digline-mcp` is another. Neither
imports the other, and `tests/test_layering.py` holds that: nothing under
`src/digline/` outside `cli/` may import `digline.cli`. (ADR 0011 §7)

The clock rule is unchanged and is the reason this layer is drawn where it is.
`created_at` is *passed in* so a run is reproducible; a **duration** is not a
clock — it cannot say what time it is — so `perf_counter` for `latency_ms` in a
target stays allowed.
"""

from digline.host.artifacts import read_artifacts, read_pinned
from digline.host.authorship import to_withhold, written_by_digline
from digline.host.comparing import record_compare
from digline.host.diffed import SUMMARY_LIMIT, Diffed, diffed
from digline.host.environment import (
    DIRTY_SUFFIX,
    WORKTREE_NOTE,
    ProcessState,
    git_commit,
    in_a_worktree,
    process_state,
    this_process,
    unignored,
    unignored_notes,
    utc_now_iso,
)
from digline.host.errors import UsageError
from digline.host.importing import (
    Carried,
    Declaration,
    ImportAnswer,
    ImportGroup,
    ImportListing,
    Shape,
    answer_id,
    carried_lines,
    hold_in,
    import_carry,
    import_elect,
    import_listing,
    imported_since,
    listed,
    listing_lines,
    revise,
    revise_file,
    written_lines,
)
from digline.host.launch import (
    Planned,
    count_refusal,
    plan_run,
    run_check_of,
    run_planned,
    stopped_of,
)
from digline.host.layout import choose_root, find_layout
from digline.host.listing import (
    RunKey,
    RunKeys,
    SuiteRuns,
    baseline_key,
    left_out,
    left_out_parts,
    one_table,
    run_keys,
    suite_runs,
)
from digline.host.loader import (
    SUITE_ATTR,
    TARGET_ATTR,
    Loaded,
    NameTable,
    SourceOnlyLoader,
    load_name_table,
    load_suite,
    load_target,
    refused_exit,
    slow_import_notes,
)
from digline.host.measure import (
    Measured,
    Prepared,
    around_target,
    measure,
    prepare,
    refuse_unreadable_baseline,
    seed_observed,
)
from digline.host.promotion import (
    PROMOTION_REFUSALS,
    PromotionCheck,
    check_promotion,
    pricing_for,
    promote,
    promote_priced,
    promotion_notes,
    promotion_refusal,
    target_for,
)
from digline.host.proposal import (
    ProposalFile,
    change_numbers,
    found_proposal,
    proposal_places,
    proposed_suite,
    read_proposal,
    suggest_lines,
    suite_file_of,
)
from digline.host.reading import (
    Explained,
    Reported,
    explained,
    history,
    instant,
    reported,
)
from digline.host.recording import (
    record_status,
    recorder_status,
    switch_off,
    switch_on,
)
from digline.host.reference import check_reference
from digline.host.refusals import NOT_REFUSALS, REFUSALS, SAID_ALONE
from digline.host.register import entry_for, record
from digline.host.resolve import (
    LATEST,
    NO_BASELINE,
    Resolved,
    need_baseline,
    read_run,
    refuse_partial,
    replacing,
    resolve_key,
    stepped_over,
)
from digline.host.series import (
    SERIES_KEY,
    Series,
    SeriesCeiling,
    checked_series,
    series_ceiling,
    series_named,
    series_spent,
)
from digline.host.state import CaseChecks, SuiteState, suite_state
from digline.host.suggest import (
    PROPOSAL,
    SUITE_RULE,
    Suggested,
    rejected_of,
    suggest_for,
    suggest_new,
)
from digline.host.toml_suite import (
    SUITE_SUFFIX,
    TomlDeclaration,
    load_toml_suite,
    read_cases,
    read_toml_declaration,
    suggest_model,
)
from digline.host.unfinished import Unfinished, unfinished_of, unfinished_runs
from digline.host.where import (
    STATES,
    Compared,
    State,
    SuiteFound,
    Where,
    compared,
    record_lines,
    suites_of,
    tenants_under,
    where,
)

__all__ = [
    "ProposalFile",
    "found_proposal",
    "proposal_places",
    "change_numbers",
    "proposed_suite",
    "rejected_of",
    "read_proposal",
    "suggest_lines",
    "suite_file_of",
    "suite_state",
    "DIRTY_SUFFIX",
    "Explained",
    "LATEST",
    "NOT_REFUSALS",
    "NO_BASELINE",
    "REFUSALS",
    "Reported",
    "SAID_ALONE",
    "Resolved",
    "SUITE_ATTR",
    "PROPOSAL",
    "SUITE_RULE",
    "SUITE_SUFFIX",
    "Suggested",
    "TARGET_ATTR",
    "Loaded",
    "NameTable",
    "Measured",
    "Prepared",
    "SourceOnlyLoader",
    "RunKey",
    "RunKeys",
    "SuiteRuns",
    "SuiteState",
    "CaseChecks",
    "UsageError",
    "entry_for",
    "explained",
    "Declaration",
    "ImportAnswer",
    "ImportGroup",
    "ImportListing",
    "Shape",
    "answer_id",
    "around_target",
    "choose_root",
    "find_layout",
    "Carried",
    "carried_lines",
    "import_carry",
    "import_elect",
    "hold_in",
    "revise",
    "revise_file",
    "import_listing",
    "listed",
    "listing_lines",
    "written_lines",
    "imported_since",
    "record_compare",
    "git_commit",
    "history",
    "left_out",
    "left_out_parts",
    "one_table",
    "instant",
    "load_name_table",
    "load_suite",
    "refused_exit",
    "slow_import_notes",
    "SERIES_KEY",
    "Series",
    "SeriesCeiling",
    "checked_series",
    "series_ceiling",
    "series_named",
    "series_spent",
    "refuse_unreadable_baseline",
    "to_withhold",
    "written_by_digline",
    "load_target",
    "load_toml_suite",
    "measure",
    "prepare",
    "pricing_for",
    "promote",
    "check_promotion",
    "check_reference",
    "target_for",
    "PROMOTION_REFUSALS",
    "PromotionCheck",
    "promote_priced",
    "promotion_notes",
    "promotion_refusal",
    "need_baseline",
    "read_artifacts",
    "read_cases",
    "read_pinned",
    "read_run",
    "record",
    "record_status",
    "recorder_status",
    "replacing",
    "reported",
    "refuse_partial",
    "resolve_key",
    "stepped_over",
    "seed_observed",
    "run_keys",
    "baseline_key",
    "read_toml_declaration",
    "TomlDeclaration",
    "suite_runs",
    "suggest_for",
    "suggest_model",
    "suggest_new",
    "switch_off",
    "switch_on",
    "utc_now_iso",
    "unignored",
    "unignored_notes",
    "in_a_worktree",
    "WORKTREE_NOTE",
    "this_process",
    "process_state",
    "ProcessState",
    "STATES",
    "State",
    "Where",
    "where",
    "Compared",
    "compared",
    "SUMMARY_LIMIT",
    "Diffed",
    "diffed",
    "Unfinished",
    "unfinished_of",
    "unfinished_runs",
    "SuiteFound",
    "record_lines",
    "suites_of",
    "tenants_under",
    "Planned",
    "count_refusal",
    "plan_run",
    "run_planned",
    "run_check_of",
    "stopped_of",
]
