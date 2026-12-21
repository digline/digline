"""The version of the machine surface, and the exit codes it reports.

Both are contracts with a program rather than with a person, which is why they
live here and not in a front end. `digline.cli` re-exports every name in this
module, so `from digline.cli import EXIT_OK, OUTPUT_VERSION` keeps working.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Literal, get_args

from digline.core import (
    Declared,
    Outcome,
    Run,
    causes_of_one,
    causes_of_one_alone,
    causes_of_two,
)
from digline.report import Headline
from digline.report.log import EXCLUSIONS, SPREAD_ABSENCES

__all__ = [
    "EXIT_INTERNAL",
    "EXIT_OK",
    "EXIT_UNJUDGED",
    "EXIT_USAGE",
    "EXIT_WORSE",
    "OUTPUT_VERSION",
    "exit_code",
    "run_exit_code",
]

#: The shape of what `--json` prints, and nothing to do with `SCHEMA_VERSION`.
#:
#: Two contracts, two lifetimes. `SCHEMA_VERSION` is about documents already on
#: disk, which is why it comes with migrations: a file written last month must
#: still be readable. This one is about what a pipeline parses on stdout today,
#: where nothing needs migrating and the only question is whether the consumer
#: knows the shape moved. Tying them together would mean a reworded sentence
#: bumping the storage schema, and a new field inside a `Run` bumping the output
#: contract for consumers who saw no change.
#:
#: 1: `worse`, `unjudged`, `suspended`, `config_changed`, `artifacts_changed`,
#:    `counts`, `reasons_available`, `sentence`; `deltas` under `--json full`.
#:    Since then, and without a bump because added keys do not break a consumer
#:    (the rule, as a table now holds it, is the comment above `_BASE`):
#:    `target_config_changed` and `judge_config_changed` on the headline, and
#:    `target_config_deltas` / `judge_config_deltas` under `full` (ADR 0005 §7).
#:
#:    Also without a bump, by the same rule: `pinned_drifted` and
#:    `pinned_unchecked` on the headline (ADR 0029). The first is a new cause of
#:    exit 2, which a consumer reading `exit_code` already honours; the second is
#:    on the wire *because* it moves no number — a pin nobody could check is
#:    neither a pass nor a failure, and a pipeline that wants its own policy about
#:    that needs the count rather than a sentence to parse.
#:
#:    `digline diff --json` is under this same contract from the start, and its
#:    arrival is not a bump either: a *new command's* output breaks no existing
#:    consumer, because nothing that parses `compare --json` today sees a byte
#:    change. Its structure is symmetric and carries **no `worse` field** — the
#:    absence is the point, not an omission (ADR 0008 §1).
#:
#:    `digline explain --json` is under this same contract from its first
#:    release, and its arrival is not a bump either — by the same rule as
#:    `diff`'s, and the rule is **"a new command"** rather than "additive".
#:    The word matters: what it emits is a new top-level shape, a list of typed
#:    facts, not a key added to an existing document. Calling that additive
#:    would license adding shapes to `compare --json` later under a word that
#:    was never about them. It carries no sentence at all, which is the other
#:    half of ADR 0012 §3: the prose is a render of those facts, so shipping it
#:    would ship a derived value. (ADR 0012 §8)
#:
#:    `exit_code` joins the headline under the same rule (ADR 0011 §4). It is
#:    the number `AGENTS.md` §6 calls the contract, and it is a *field* because
#:    an MCP tool has no process to exit; it is on `compare --json` as well so
#:    that the two surfaces cannot answer differently. `diff` gains nothing of
#:    the kind and must not: it has no verdict to carry.
#:
#:    `rejudged` on the headline (ADR 0015 §8), `canary_moved` on the headline
#:    and `canary` on each delta (ADR 0016 §8): the same rule a fourth time.
#:    `canary_moved` is the first addition that can change the **exit code** of
#:    a run — and only of a suite that declares a canary, which no suite did
#:    before this release, so no existing consumer sees a number it did not see
#:    before.
#:
#:    `on_the_line` on the headline (ADR 0018 §8): the same rule a fifth time,
#:    and the quietest instance of it. It counts the checks whose measured band
#:    covers their own threshold — a fact about how firmly this run answered,
#:    not about how it compares — and unlike `canary_moved` it **cannot** move
#:    an exit code, by that section's own ruling. A consumer that ignores it
#:    parses the same numbers it parsed before.
#:
#:    `target_echoed` on the headline (ADR 0020 §3, row 7): the same rule a sixth
#:    time. The endpoint returned the requested id as the model that answered,
#:    so what answered is not identified. A fact and not a verdict — it moves no
#:    exit code — and never true behind a named endpoint, where the answering
#:    model is withheld.
#:
#:    `scale_lost` on the headline and `calibration` on each delta (ADR 0024
#:    §4.7): the same rule a seventh time. Like `canary_moved` it can change the
#:    exit code, and only of a suite that declares a calibration case, which no
#:    suite could before this release.
#:
#:    `denominator_moved` on the headline and on each `explain` check fact: the
#:    same rule an eighth time, and **it arrives with one change that is not an
#:    added key**, stated here rather than left to be discovered. The `counts`
#:    map no longer counts a delta whose two sides were measured over different
#:    numbers of cases — the key set is untouched, but `improved` or `regressed`
#:    is one lower in a run where that happened, and `worse` is false where the
#:    arithmetic pointed down. That is not a shape change and it is not additive
#:    either: it is the removal of a number that was an affirmative false claim,
#:    which is the only reason this rule tolerates one. The precedent is exact —
#:    ADR 0024 §4.4 took the calibration deltas out of the same map without a
#:    bump, and for the same reason. A consumer that summed the six counts to
#:    recover "how many deltas were there" was already wrong then.
#:    (the delta-pass over 0.15.1)
#:
#:    `denominator_moved` **on a delta whose outcome flipped from `fail` to
#:    `pass`**: the same rule a ninth time, and the same one number removed for
#:    the same reason. The entry above took the incomparable *movements* out of
#:    `counts`; this takes out the incomparable *flip upward*, which is the case
#:    the advisory behind that entry is about and the one it left in. So
#:    `improved` is one lower again in a run where a gate crossed its threshold
#:    on a denominator that had moved, and the flag is now true on rows where it
#:    read false. No key moves, and a flip the other way is untouched: it still
#:    counts, still makes `worse` true and still exits 1. The precedent is the
#:    one directly above, which is ADR 0024 §4.4's. (the delta-pass over 0.15.2)
#:
#:    *Annotated 2026-10-12, the two entries above kept as written.* They are
#:    the two times a number changed meaning without a bump, and they stay
#:    declared here rather than rewritten. From 2026-10-12 a change of meaning
#:    is a bump: the rule is the comment above `_BASE`.
#:
#:    `unreconciled` on the headline, and `unreconciled` as a tally kind on
#:    `explain --json`: added keys, under the same rule. It moves no exit code
#:    of its own. A run that does not reconcile already exits 2 through the
#:    errored verdict that each gap is recorded as. A run that reconciles, which
#:    is every run the shipped driver produced before it, reads `0` here and
#:    never meets the kind. (ADR 0027 §7)
#:
#:    `reference_unreconciled` on the headline, and `reference_unreconciled` as
#:    a tally kind on `explain --json`: added keys, under the same rule, and
#:    without a bump for the reason every entry above gives. The same count for
#:    the **reference** — the document that is versioned in git, and the one
#:    whose gaps nothing read until now. It moves **no exit code at all**, which
#:    is where it differs from the entry above it: the run being compared may
#:    itself reconcile perfectly, and failing it for the state of a baseline
#:    promoted weeks ago would fail the wrong run. What the number is for is a
#:    pipeline that wants to refuse a comparison standing on a measurement
#:    nobody can state. A comparison against a reference that reconciles, which
#:    is every one the shipped promotion path allows, reads `0` here and never
#:    meets the kind. (F-10, the second 0.17.0 delta-pass)
#:
#:    `misnamed` on the headline, and `misnamed` as a tally kind on
#:    `explain --json`: added keys, under the same rule. It moves no exit code
#:    of its own, for `unreconciled`'s reason: each refused verdict is already
#:    errored and exits 2 through that. A run whose assertions name their
#:    verdicts after themselves, which is every run of a shipped assertion,
#:    reads `0` here and never meets the kind. (ADR 0027 §6, amended
#:    2026-09-28)
#:
#:    `spread_absence` beside `spread` on `log --json`: an added key, under the
#:    same rule. The spread comes out empty for four different reasons and only
#:    one of them is a fact about the suite, so a consumer reading an empty
#:    `spread` could not tell a fresh store from a suite that declares no
#:    run-level check from a run whose aggregates all flipped. The key names
#:    which, counted by cause and never as a total. It reaches no exit code —
#:    `log` exits 0 whenever it read the store, and its `--json` has no
#:    `exit_code` at all. (ADR 0024 §7.5, amended 2026-09-22)
#:
#:    `suite_deltas` under `compare --json full` and over MCP, and a `"rule"`
#:    kind on `explain --json`: added keys, under the same rule. What moved on
#:    the **suite** side when `config_hash` changed — each threshold, tolerance,
#:    sample count and gate by value and by direction. Nothing is recorded to
#:    make them: they are derived from two stored documents out of fields every
#:    verdict has always carried, so no schema moves and a baseline promoted a
#:    year ago is read as well as one promoted today. It moves no exit code and
#:    gates nothing — where the bar sits is a person's declaration, and
#:    `promote_baseline` refusing across a changed `config_hash` is where they
#:    sign it. (ADR 0028)
#:
#:    *Recorded 2026-10-12, late.* Two additions under this version had no
#:    entry here, and are on the wire and in `_BASE`:
#:
#:    `within_noise` on the headline, and `within_noise`, `noise_min`,
#:    `noise_max` and `noise_samples` on each delta: added keys, under the same
#:    rule (2026-09-02; ADR 0006 §9, §10). The headline key counts the deltas
#:    whose movement lies inside the measured noise. `exit_code()` does not
#:    read it.
#:
#:    `shape` under `compare --json full`: an added key, under the same rule
#:    (2026-09-17; ADR 0024 §6.3). The shape reading's numbers beside the deltas
#:    they are read from, a list with no verdict in it. It moves no exit code.
#:
#: 2: **the first bump, and the first change that is not an added key.** Every
#:    entry above is something a consumer could ignore and go on parsing the
#:    bytes it parsed before. This one rewrites bytes inside values it already
#:    reads: DEL (U+007F) and the C1 block (U+0080–U+009F) are now written as
#:    their JSON escape spelling — six ASCII characters where there used to be
#:    one character — in every string this package renders, keys included.
#:
#:    **Why the value and not the serialised document.** `digline.cli` escaped
#:    those two ranges on the finished JSON text, where the change is invisible
#:    to a parser: `\\u009b` and the raw byte are one character to `json.loads`.
#:    That cannot be done for every front end. `digline-mcp` hands dictionaries
#:    to an SDK that serialises them itself, so digline never touches those
#:    bytes, and a tool name carrying U+009B — which *is* CSI, and opens on a
#:    terminal what ESC `[` opens — reached an MCP client raw. The only surface
#:    both front ends share is the value, so the value is where the rule had to
#:    go, and the cost moves from the terminal to the consumer.
#:
#:    **What it costs, stated plainly.** A pipeline that read a control character
#:    out of a provider-supplied string — a tool name, a model id, a finish
#:    reason — now reads its escape spelling instead. Nothing else moves: no key
#:    added or removed, no number changed, and any text without those two ranges
#:    is byte-identical. The trade is that a control byte inside text the
#:    measured system chose is not data anybody needs verbatim, and that one fact
#:    must not read differently at two front ends — which is the reason this
#:    package exists. (from the release delta-pass over 0.15.0)
#:
#:    `unread_on_record` on each span and each roll of `log --json`, and
#:    `on_record_not_read` beside `skipped` and `unreadable`: added keys, under
#:    the rule every added key above follows, so no bump. The runs the baseline
#:    or the register name that the scan did not read. A missing run folded
#:    away, joining spans and erasing rolls, and nothing said so. `0` and `[]`
#:    are what a store where every run named is read has always meant. They do
#:    **not** mean nothing is missing: a run neither artifact names leaves no
#:    trace. They move no exit code. `log` has none that depends on its
#:    reading. (#287)
#:
#:    `refused` on `log --json` and on MCP's `list_runs`, and
#:    `baseline_unreadable` on `list_runs`: added keys, under the same rule, so
#:    no bump. `refused` counts the runs the scan found and the store refused to
#:    read; `baseline_unreadable` says that `baseline_key: null` is a baseline
#:    that could not be read and not a suite with none. Wherever either would
#:    have been non-zero, the reading used to fail whole, so no consumer has
#:    ever parsed a response where these were anything but `0` and `false`.
#:    What does change is that a response now arrives where an error used to.
#:    (#314)
#:
#:    *Recorded 2026-10-12, late.* `baseline_key` on `compare --json`, in every
#:    shape, and over MCP: an added key, under the same rule, with no entry
#:    here until this one (2026-09-24; ADR 0031 §2). The key of the reference
#:    the comparison was made against, derived from that document, and the one
#:    `promote --replacing` has to name. It moves no exit code.
#:
#: 3: **the first bump for a change of meaning, and it leaves the version
#:    before it ambiguous.** In 0.33.0, under `output_version: 2`, three numbers
#:    and a boolean changed what they mean (ADR 0050): `noise_min` and
#:    `noise_max` on a case row became the baseline's score ± `width · √2 · sd
#:    / √K` rather than the range of its samples, `noise_samples` became `0` for
#:    any check with no floor, and `within_noise`, the count and the boolean,
#:    went from *covered by the interval the samples spanned* to *covered by the
#:    declared floor*. No key and no type moved, so this table could not see it,
#:    and the rule of 2026-10-12 said it was a bump. It was not applied. (#669)
#:
#:    **Version 2 means two things, and nothing in a document tells them
#:    apart.** A version-2 document produced by a digline before 0.33.0 and one
#:    produced by 0.33.0 carry the same `output_version` and the same keys, and
#:    their numbers mean different things. `digline_version`, where a document
#:    carries one, names the digline that **wrote the run**, not the one that
#:    produced the comparison: that is the digline installed when `compare`
#:    ran, and no `--json` output records it. A consumer holding a version-2
#:    document can tell the two apart only from outside it, by knowing which
#:    digline it ran. That is the cost of the bump 0.33.0 did not make, and this
#:    one does not undo it.
#:
#:    The bump changes no key and no type. It folds `_ADDED` and `_ADDED_WORDS`
#:    into `_BASE`: the 34 keys and the one word added under 2 are in version
#:    3's base, each beside the provenance its entry carried.
#:
#: 4: **the first bump that renames keys.** One concept, one name: the
#:    value a verdict's `score.name` holds is called `assertion` in the run file
#:    and in `compare`'s `deltas`, `diff`'s `checks` and `explain`'s `facts`,
#:    and it went by three other names. It is `assertion` in all of them now:
#:    - `name` on a verdict in the MCP tools `get_run` and `get_baseline` and
#:      in each aggregate row of `list_runs`, so inside one server the same
#:      verdict, under the same `assertion_id`, had two spellings;
#:    - `name` on each entry of `log --json`'s `spread`;
#:    - `check` on each entry of `shape`, in `compare --json full` and in
#:      `explain --json`'s shape facts;
#:    - `rule` on each entry of `suite_deltas`.
#:    And `answered` is `reported` on `log --json`'s sightings and spans: the
#:    verb every sentence already used for `resolved_model`, and a rename ADR
#:    0020 (amended) declared owed to the next bump.
#:
#:    No alias carries an old name beside its new one: a document with both
#:    would keep the two spellings the bump removes, and the bump is the
#:    transition. (#678)
#:
#:    **Two names stay, and are not renames.** `name` on an `explain` setting
#:    fact holds a rule's name, a configuration key or an artifact's path
#:    according to `kind`: a vocabulary, not one concept. `check` on a
#:    calibration band is the name the suite declared, and a verdict's
#:    `score.name` may differ from it (`CalibrationBand`; ADR 0024 §4.7,
#:    amended 2026-09-26): calling it `assertion` would claim an identity the
#:    core denies.
#:
#:    The bump folds `_ADDED` into `_BASE`: the five keys added under 3 are in
#:    version 4's base, each beside the provenance its entry carried. Three of
#:    them, `every_call_seen` and `every_cost_known` on a line of `usage`
#:    (#563) and `error_kind` on a case (#425), shipped in 0.34.0, the one
#:    release that wrote version 3, so no release wrote a version-3 `usage`
#:    line or case without them.
#:    The other two, `unpaired` on `compare` and `compare.full` (#642), were
#:    added after that tag and no release wrote them under 3: they ship first
#:    under 4.
#:
#: 5: **a bump that renames five keys, each a name that carried two things.**
#:    The name pass of 2026-10-27 found names that hold different concepts in
#:    different shapes, and these five are the ones whose fix touches no stored
#:    document (record of the name pass, *Le sei decisioni*):
#:    - `log.roll.sent` is `asked`: the one model a roll was asked for, where
#:      `sent` on a sighting and a span is a list;
#:    - `disclosure.artifacts` is `artifact_body`: the flag, where `artifacts`
#:      on a run is the map of the files; the Python parameter
#:      `Disclosure(artifact_body=)` moved with it, never one half without the
#:      other;
#:    - `explain.scope` is `reading`: which of the two documents this reading
#:      is, where `scope` on a delta, a check and a rule is case or run;
#:    - `runs.runs` is `rows`: the listing's rows, where `runs` on `log` and its
#:      spans is a count;
#:    - `diff.runs` is `sides`: the two runs compared, `left` and `right`.
#:    No alias carries an old name beside its new one, as at 4.
#:
#:    **`reported` stays** on `log --json`'s sightings and spans: it is the verb
#:    ADR 0020 (amended) chose, because nothing attests the model a provider
#:    names, and 4 put it on the wire. The Python field followed at 5 instead
#:    (`Sighting.reported`, `IdentitySpan.reported`), which is not on the wire.
#:
#:    The Python names behind `explain`'s `reading` followed: `explain_json`'s
#:    `scope=` is `reading=`, and its first parameter, the facts, which was
#:    `reading`, is `facts`, as the key beside it. So did `digline.host`'s
#:    `Explained`, which hands both to it: its `reading`, the facts, is
#:    `facts`, and its `scope` is `reading`. `__all__` decides what is public,
#:    and `Explained` is in `digline.host.__all__`. `docs/api.md` does not list
#:    it among `digline.host`'s names, and that is not an acquittal: it is
#:    `docs/api.md` incomplete.
#:
#:    The bump folds `_ADDED` into `_BASE`, by the rule written beside `_BASE`
#:    (#669) and as the bumps to 3 and to 4 above did: `unpriced` on `run`,
#:    added under 4 after 0.35.0, the release that wrote 4, ships first under 5.
#:    `_ADDED_WORDS` was empty, so no word folded. The pinned digest is the
#:    folded base's. With `unpriced` left in `_ADDED`, `_BASE` digests to
#:    another value, and the test that holds the pin passes on either. What
#:    holds the fold is a second test: where this tree's `OUTPUT_VERSION`
#:    differs from the one the last release declares, `_ADDED` and
#:    `_ADDED_WORDS` are empty. It refuses the unfolded pin, and the red that
#:    holds the pin suggests the folded digest.
#:
#:    **Re-pinned once before any release wrote 5**, under the exception beside
#:    `_BASE`. Pinned at the bump on 2026-10-28 (`9130e64e…`) with the flag in
#:    `disclosure` named `artifact_text`, and again on 2026-10-29
#:    (`de33fb5e…`), when that name was found to say less than the flag does:
#:    the flag lets the text's digest through with the text, so it became
#:    `artifact_body`. No release carries `artifact_text`.
#:
#:    *Re-pinned a second time on 2026-10-29 (`aec4de70…`), the paragraph
#:    above kept as written.* What moved `_BASE` is one word:
#:    `config_unrecorded` joined the vocabulary of `log.spread`'s `excluded`,
#:    because `digline log` stopped excluding a run that recorded no
#:    configuration as *asking another system* and names it instead (ADR 0056
#:    §2, the repairable half of `_add_configs`). It is an addition, which
#:    under a released version is an entry in `_ADDED_WORDS`. In this window
#:    `test_a_bump_since_the_last_release_leaves_added_empty` holds
#:    `_ADDED_WORDS` empty, so the word is in `_BASE`, with the comment it
#:    would have carried there, and the digest of 5 moved under the exception
#:    beside `_BASE`.
#:
#: 6: **a bump for two keys that may now be `null`** (ADR 0067; ruled
#:    2026-11-19, P-1710). A reviewed answer's record in the run document,
#:    `reviewed`, carried `check`, always a string, and `good`, always a
#:    boolean, since schema 23 under 5. ADR 0067 adds two forms that have
#:    neither: an answer reviewed **as a whole**, about every judged check of
#:    the suite, whose `check` is `null`, and an answer **awaiting** the
#:    person's verdict, whose `good` is `null`. A key a consumer has read as a
#:    string or a boolean that may now be `null` is a change a consumer can
#:    see, and by the rule beside `_BASE` that is a bump, not an added key:
#:    ADR 0067's header said no bump was needed, and its dated note of
#:    2026-11-19 says why one is. The other way round, `"reviewed": null` on
#:    those answers, would tell a consumer the case is not a reviewed answer,
#:    which is false. Beside them, added keys that ship first under 6 and so
#:    belong to its base: `revised` and `held_out` on `reviewed`, and
#:    `awaiting` and `awaiting_unjudged` on `compare`'s headline.
#:
#:    The bump folds `_ADDED` into `_BASE`, as the bumps to 3, 4 and 5 did, by
#:    keeping 5's base and what 5 added as they were written, `_BASE_AT_5` and
#:    `_ADDED_UNDER_5`, and deriving `_BASE` from them with `_AT_6`: each key
#:    keeps the provenance written beside it, and none is written twice.
#:    `_ADDED` and `_ADDED_WORDS` are empty, as
#:    `test_a_bump_since_the_last_release_leaves_added_empty` demands.
#:
#: 7: **a bump for three values that change meaning, and one word** (ADR 0049
#:    §3 and ADR 0012 §3, both as amended 2026-12-07; ruled that day, P-1799;
#:    #829). No key is renamed or removed and no type changes.
#:    - **`nothing_judged`**, on `compare`'s headline, reads one definition of
#:      a judged case: a case is judged when none of its verdicts is `error`,
#:      and a run judged something when a judged case that counts holds a
#:      verdict (as corrected 2026-12-07). Under 6 a `pass` beside an
#:      `error` made a case judged, so a run whose judge was down on every
#:      case read `false` here while `unjudged` counted every case.
#:    - **A delta's `outcome`**, on `compare.full`, is `not_compared` where
#:      `denominator_moved` is true, which read `regressed` or `improved` under
#:      6. `denominator_moved` stays, true on each of them.
#:    - **A check fact's `kind`**, on `explain`, follows the outcome: the same
#:      rows read `not_compared`.
#:    - **`counts`** gains the word `not_compared`, taken from `Outcome` as the
#:      other six are, and counts those deltas, which under 6 were counted
#:      under no word.
#:
#:    The bump folds `_ADDED` into `_BASE` as the bump to 6 did: the keys added
#:    under 6 keep the provenance written beside them, as `_ADDED_UNDER_6`, and
#:    `_ADDED` and `_ADDED_WORDS` are empty. Nothing is in a table of its own
#:    for 7, because the one word comes from `Outcome` and the rest is meaning.
#:    The register's line on disk gains `outcome.not_compared`, under
#:    `REGISTER_VERSION` 1; `log`'s `register_entry` carries no such key, as
#:    it carries neither `nothing_judged` nor `unpaired`.
#:
#: 8 is written beside `_AT_8`, below.
#:
#: 9: **a bump for a third outcome, and what existing keys hold because of it**
#:    (ADR 0092 §8). A check may answer that it does not apply to a case. No
#:    key is renamed or removed and no type changes.
#:    - **`status`**, in a run document, may hold `not_applicable`, with a
#:      `null` score that is not an error. Under 8 a `null` score was one.
#:    - **A delta's `outcome`**, on `compare.full`, reads `unchanged` on a pair
#:      of which one side does not apply, with `delta` `null`, unless the check
#:      started applying and fails, which is `regressed`.
#:    - **A delta's `stopped_applying`**, and the headline's
#:      `rules_stopped_applying`, read the outcome: true for a failure in the
#:      reference as for a pass, and for any check, where 8 read an
#:      `EachStep`'s pass alone.
#:    - **An aggregate's `considered`** leaves out the cases the check did not
#:      apply to, which an `EachStep`'s pass under 8 was counted among.
#:
#:    It adds `started_applying`, `rules_started_applying`, `not_applicable` on
#:    a check's agreement row and on `diff`'s counts, and, of a configuration,
#:    `reported` and `reviewed` (ADR 0084), in `_AT_9`. `rejudged_from` may name
#:    a run of another suite, and `rejudged_from_suite` beside it says which
#:    (ADR 0083): a key whose meaning moved, the second reason for the number.
#:    The bump folds `_ADDED`
#:    into `_BASE` as the bumps to 6 and 7 did: the keys added under 8 are
#:    `_ADDED_UNDER_8`, with the provenance written beside each, and `_ADDED`
#:    and `_ADDED_WORDS` are empty.
#:
#: **This record grows by an added key. No count of the keys is written, and no
#: enumeration of a set that can be found by looking — but the criterion is
#: narrower than either, and most counts in this repository are fine.**
#:
#: A record saying what it *decided* is dated history and does not age: each
#: entry above names what a release added and why it needed no bump, and an
#: occasion does not change. The defect lives in one place only — where a record
#: describes the **present state** of a set that *other* records grow. That is a
#: claim about today, in a document nobody revisits, about a set whose growth is
#: somebody else's amendment, so it is guaranteed to be falsified by a procedure
#: that does not pass through it.
#:
#: The repository holds exactly two of that species, both named in ADR 0012 §3
#: so a reader can check for a third rather than re-derive the criterion: ADR
#: 0002 §8's promotion conditions and ADR 0011's MCP tools. Both fixed
#: 2026-09-22, which makes that sweep complete rather than ongoing.
#:
#: A stale count is visible — five where six exist. A stale enumeration is not:
#: it contradicts nothing and simply never looks at the sixth, and a gate built
#: on one cannot fail on what it omits. So the count is the symptom and the list
#: is the disease. Enumerate where the enumeration **is** the source — the five
#: exclusion names in `digline.core.compare` exist in one place and every
#: renderer walks it — and look where the source is elsewhere.
#:
#: The cure sits at the point of growth rather than in a gate at the point of
#: reading: a check can look for numbers, it cannot ask whether a set has an
#: amendment procedure. So, when you add a key here: there is no total to
#: correct, because none is written.
#:
#: *Since 2026-10-02 (#312), the paragraph above kept as written:* when you add
#: a key, the record is an entry in `_ADDED` at the end of this module, and a
#: test refuses the key until it is there. A paragraph here may still say why.
OUTPUT_VERSION = 9

EXIT_OK = 0
EXIT_WORSE = 1
EXIT_UNJUDGED = 2
#: Not a verdict, and `exit_code()` never returns it: it is the front end
#: refusing the request that was made. `AGENTS.md` §6 states it as "`64` is the
#: CLI refusing the request you made.", and says of `EXIT_USAGE` and
#: `EXIT_INTERNAL` together: "Neither is a verdict on the suite."
#: It sits with the others because the five are one documented table, and a
#: reader asking what `2` means should not find some answers here and the rest
#: somewhere else.
EXIT_USAGE = 64
#: Not a verdict either, and `exit_code()` never returns it: a failure nobody
#: anticipated, which is not a fact about the suite. Before ADR 0041 it was 1,
#: Python's default, which read as "worse" from a gate that measured nothing
#: and from a reading that never gates. It is `EX_SOFTWARE` in `sysexits.h`,
#: beside 64's `EX_USAGE`, and that pairing is a choice: nothing here declared
#: 64 a `sysexits.h` value before. (ADR 0041)
EXIT_INTERNAL = 70


def exit_code(head: Headline) -> int:
    """The one place a headline becomes a number.

    Precedence is deliberate: **a regression, or a canary that moved, outranks
    an unjudged case and a lost scale.** Both need attention, but a regression
    is a statement about behaviour that got worse — and a moved canary a
    statement about *which model* answered — while an unjudged case is a
    statement about the harness. When both are true the louder fact must be
    the one the pipeline reports, or a real regression would hide behind a
    flaky provider.

    **A suspension, at two levels.** At the level of the case it never fails:
    it is a decision someone already made, not an outcome, and one suspended
    case among judged cases moves nothing. At the level of the run, a run of
    suspensions only does not pass: `head.nothing_judged`, for a run in which
    none of the cases that count was judged, read against what the suite
    declares. `0` asserts that something was measured, and there it was not.
    (ADR 0049 §1, §3, §6)

    `1` has three causes, and they are not enumerated here either:
    `digline.core.causes_of_one` names those that hold, and every reading
    that says why a run exits 1 says what it named. (ADR 0012 §2, as amended
    2026-12-17)

    `2` has six causes, and since ADR 0053 they are not enumerated here:
    `head.unjudged_causes` is the tuple `digline.core.causes_of_two` returned,
    the function promotion reads them with too, so the number and the refusal
    cannot disagree about which causes hold. Until then this body was the
    enumeration, and said it was the one place an enumeration was safe; a
    second reader made it unsafe. `EXIT_UNJUDGED` keeps the name of the first
    cause; renaming an exported constant to settle a naming debt would break
    consumers to improve a docstring.

    What is **not** read here: `head.pinned_unchecked`. A pin nobody could check
    is a fact about this comparison's competence rather than about the world, and
    turning it into a number would assert one layer up precisely what the fact
    layer declines to assert one layer down — the same reason a drifted pin
    returns 2 and not 1. It is on the headline, in the sentence and on the wire,
    and it moves nothing. (ADR 0029 §6, §8)

    `head.unpaired` looks like the same kind of fact and is read, for the reason
    a lost pin is: a check the comparison could not pair is a `new` beside a
    `missing` under one name, and nothing in either document says whether one
    became the other. Left at `0`, a fall between the two was a green: 0.75
    passing in the reference, 0.65 passing under a lowered bar, *Nothing got
    worse*. (#642)
    """
    if causes_of_one(head):
        # A reviewed answer the judge contradicted joins them: the person's
        # verdict is the expected one, so the case fails, in the gate, and not
        # as a lost scale. (ADR 0059 §1)
        #
        # Two facts, one number. A canary that moved says the model behind the
        # alias probably changed, which is a reason to stop whichever direction
        # it moved in — and it is deliberately not folded into `worse`, so the
        # headline can say what happened without saying something untrue about
        # it. (ADR 0016 §5)
        return EXIT_WORSE
    if head.unjudged_causes:
        # A lost scale is not an errored verdict — the score is real, and it is
        # the evidence — but the numbers beside it are not measurements, which
        # is what 2 already means. It comes after 1 by choice rather than by
        # necessity: a regression on a binary check beside a collapsed judge is
        # still true, both codes stop a pipeline, and the headline has already
        # put the calibration clause first. (ADR 0024 §4.5)
        #
        # A drifted pin joins them, and for the reason that chose 2 over 1: a
        # redacted comparison answers `unknown`, `Comparison.artifacts_changed`
        # already refuses to read that as a change, and returning 1 would have
        # this function assert what the layer below will not. `2` already means
        # *the numbers beside this are not what they look like*, which is true
        # here — the system that produced them is not the system the reference
        # approved. A regression still outranks it: both stop the pipeline and
        # the sentence names both, so ordering the quieter one first would only
        # hide the louder. (ADR 0029 §6)
        #
        # And a run that judged nothing, for the reason `2` already has: the
        # run could not be judged. Not `1`, which says a regression, and a run
        # that measured nothing is an absence, not a worsening. A moved canary
        # still outranks it, as it outranks every cause of 2. (ADR 0049 §3)
        #
        # And a lost pin, beside the drifted one and for its reason: a path the
        # reference pinned is gone and a pinned path has no reference value, so
        # the system that produced these numbers may not be the one the
        # reference approved, and nothing in either document says which. A
        # regression still outranks it. (ADR 0051 §3)
        return EXIT_UNJUDGED
    return EXIT_OK


def run_exit_code(run: Run, *, declared: Declared | None) -> int:
    """The exit code of a run with nothing to compare it against: a first
    round, before any baseline.

    **`exit_code`'s rule, restricted to what a lone run can say.** `1` needs a
    relation: a check got worse, a canary moved, a pin drifted from the
    reference. None of these has a meaning without a reference. The one `1`
    that has is a reviewed answer the judge contradicted, whose expected
    verdict is a person's and needs no reference (ADR 0059 §1). What remains
    is `2`, for a case that could not be judged,
    a calibration case outside its band, or a run that judged nothing. The
    first two are read from the run alone, by the functions `headline()` reads
    them with. The third is read against `declared`, **the same declaration the
    front end hands to `headline()`**: a run document does not record what its
    suite declares, and a path that read the run alone would let a judged
    canary turn a subject suite green. `None` is a document with no suite
    behind it. (ADR 0049 §3, *Requires*)

    **One function, so the rule has one place.** It was written inline twice,
    behind `digline report` and `digline explain`. The two copies agreed only
    because neither had moved yet (#318). `tests/test_run_exit_code.py` holds
    it to `exit_code`: for any run, this equals `exit_code` of the run compared
    with itself, which is the comparison with no relation in it, both given the
    same declaration.
    """
    # A reviewed answer is the one `1` a lone run can say: its expected verdict
    # is a person's, written in the suite, and it needs no reference. It is
    # read first, as `exit_code` reads it before every cause of 2. (ADR 0059
    # §1)
    if causes_of_one_alone(run):
        return EXIT_WORSE
    # No comparison, so the two pin causes cannot hold: they are relations.
    if causes_of_two(run, None, declared=declared):
        return EXIT_UNJUDGED
    return EXIT_OK


# --------------------------------------------------------------------------- #
# The shape of every document this package builds, as a table a test reads
# --------------------------------------------------------------------------- #
#
# The record above is prose, and no test can read it. What follows is the same
# contract in a form one can: every object the builders in this package emit,
# named, with each key and the JSON types its value may take.
# `tests/test_wire_keys.py` builds every document from fixtures that reach
# every branch, walks it against this table, and fails on a key the table does
# not name, on a key it names and the document lacks, and on a value of a type
# it does not allow. It also fails on a shape or an optional key no fixture
# reached, so no pin here goes vacuous. (#312)
#
# **What this table does not hold: a key a front end splices beside a
# document.** It types what the builders in this package emit, and that is
# not every response `digline-mcp` returns. Its `get_run` and `get_baseline`
# tools return a builder's document with the run's `key` added beside it, and
# its `explain` did too until `OUTPUT_VERSION = 4` (#678). That key is pinned
# elsewhere: by name, in `digline-mcp`'s
# `SPLICE_ALLOWED`, and by its tool tests. Nothing here moves if it does.
# Measured in the release that shipped this table: renamed in the server, the
# key left this table's test green and failed four of `digline-mcp`'s.
#
# **Two parts, so that an addition and a change cannot look alike.** `_BASE` is
# the shape as it stood at the current `OUTPUT_VERSION`'s bump, and it does not
# move under that version: `_BASE_DIGEST` holds its digest beside the version,
# and the test fails when the two disagree. `_ADDED` is where every key added
# since goes, one entry each, and `_SHAPES` is derived from the two. So:
#
# - **adding a key** is one entry in `_ADDED`, naming why. That is what the
#   current version's rule allows without a bump, and a release diffs `_ADDED`
#   between two tags to list what it added, or `_BASE` when the version moved
#   between them (`RELEASING.md`);
# - **adding a word to a map's closed key vocabulary** is one entry in
#   `_ADDED_WORDS`, naming why, under the same rule. A consumer meets a key in a
#   map it did not know, which is what it meets when a key is added to an
#   object. Ruled 2026-10-03: until then the vocabulary was part of the type,
#   and a new word moved `_BASE` (#402; ADR 0024 §7.5, amended 2026-10-03);
# - **renaming or removing a key, or changing what type a value may take**, is
#   an edit to `_BASE` or to an existing `_ADDED` entry. A consumer parsing the
#   old shape breaks, so it is a bump of `OUTPUT_VERSION`: fold `_ADDED` into
#   `_BASE`, empty `_ADDED`, and pin the new digest beside the new version.
#   `_ADDED_WORDS` folds too, back into `_BASE`'s vocabulary, because a word
#   is a key to a consumer and `_BASE`'s digest spells the vocabulary: left
#   out, the new base would claim a word it had as one added after it (#669);
#   - **the exception, ruled 2026-10-29: a version no release has written yet
#     may be re-pinned.** A version names a shape at the moment a consumer can
#     observe it, and a version that never shipped has said nothing to anyone.
#     So a rename or a type change made between a bump and its first release
#     moves `_BASE` and its digest under that same version, rather than
#     climbing to the next: a version climbed past before any release would be
#     a number no artifact carries. *Widened the same day:* an **addition**
#     in that window goes into `_BASE` too, a key or a word. It comes out for
#     the first time under that version, so it is part of the base that
#     version shows, and `_ADDED` and `_ADDED_WORDS` stay empty, as the test
#     below demands. **The exception ends at the tag.** From
#     the release that writes the version on, a movement of `_BASE` is a bump.
#     What keeps it honest is
#     `test_a_bump_since_the_last_release_leaves_added_empty`: while this
#     tree's `OUTPUT_VERSION` differs from the one the last release declares,
#     `_ADDED` and `_ADDED_WORDS` are empty, so the window cannot hide an
#     added key behind a re-pin and the fold cannot be skipped. Without that
#     test, *may be re-pinned* would mean *nobody looks*. Each re-pin is
#     written in the record of its version, above;
# - **changing what a number means**, with its key and its type unchanged, is a
#   bump of `OUTPUT_VERSION` too, from 2026-10-12 on. Ruled that day. A
#   consumer that reads the number would otherwise go on parsing it and be
#   wrong in silence, with the version unchanged. The two times it happened
#   before, the `denominator_moved` entries in the record above, stay as
#   written. **No test enforces this one**: the table cannot see a number
#   change meaning, which is on the list just below, so review applies it.
#   *Extended 2026-10-25 (#669):* not only a number. Any value whose meaning
#   changes while its key and its type stay the same is a bump: a number, a
#   count or a boolean. `within_noise` showed it, a boolean a consumer branches
#   on, which went from *covered by the interval the samples spanned* to
#   *covered by the declared floor* in 0.33.0. A word in a vocabulary is still
#   outside it, as the next paragraph says.
# - **refining a state of `where` into a new word** is not a bump of
#   `OUTPUT_VERSION`. `where`'s `state` names the first of its states that
#   holds, and a situation it reported under one word may come to be reported
#   under a narrower one: the document keeps its keys and their types, and a
#   consumer that branches on `state` meets a word it did not know, as it
#   meets a key added to an object. *Written 2026-12-14*, as the rule the
#   states added after the first release of `where --json` already followed:
#   `no_reference`, `suites_ran`, `worse_than_reference` and `reference_only`,
#   the last of which took a clone holding a reference and no run out of
#   `nothing_recorded`. A key a new state carries is still an entry in
#   `_ADDED`, as `reference` is.
#
# **A name is qualified by its role only where two things of the same kind can
# stand in one document.** `compare` and `explain` carry `run_key` because a
# second run can stand beside it, `baseline_key`, and with `explain`'s `scope:
# "comparison"` it does; `get_run` and `get_baseline` name the one run they are
# about `key`. So when `explain` carried both `key` and `run_key` for one run,
# `run_key` was the name to keep and `key`, the splice it replaced (#448), the
# one to remove, at the bump to 4. Ruled 2026-10-27 (#678).
#
# **What this does not catch, stated where the claim is made.** A value from a
# vocabulary a consumer matches on, such as an outcome or a kind, moving to
# another word: the type is still a string. A number that changes meaning, like
# the `counts` entries above. Bytes inside a string, like the bump to 2. A type
# a value may take on a branch no fixture reaches: a type listed here and never
# produced is allowed and not demanded. And the digest is a tripwire, not a
# lock: anybody can overwrite it, and the diff between two tags is where that
# is seen.
#
# **This is an enumeration**, which the record above warns against: a list
# kept beside the set it describes goes stale and says nothing. What keeps this
# one from going stale is that the test compares by **equality**. A key the
# builders emit and the table omits is a failure, not a silence, so the table
# cannot fall behind the code without a red.
#
# The prose record above stays as written, as the history up to this table.
# From #312 on, an added key is recorded in `_ADDED`; a paragraph above may
# still say why, and the entry points at it.

#: A JSON value's type, as a parser sees it. `integer` is never a `bool`, which
#: Python counts as one, and `number` is an integer or a float but never a
#: `bool` either: `False == 0` is exactly the confusion this table is for.
#: `any` is a value this table does not type, and only a mapping whose values
#: the suite declares, such as disclosed metadata, uses it.
type _Json = Literal["string", "integer", "number", "boolean", "null", "any"]


@dataclass(frozen=True, slots=True)
class _Obj:
    """An object of a named shape in `_SHAPES`."""

    shape: str


@dataclass(frozen=True, slots=True)
class _Arr:
    """A list whose every item is one of `of`."""

    of: frozenset[_Type]


@dataclass(frozen=True, slots=True)
class _Map:
    """An object whose keys come from the data rather than from the code.

    `keys` is the closed vocabulary they are drawn from, where there is one,
    taken from the module that owns it and never copied here; `None` where the
    set is open, like a path or a name a suite declared. Sparse either way: a
    key that would carry nothing may be absent.
    """

    of: frozenset[_Type]
    keys: frozenset[str] | None = None


@dataclass(frozen=True, slots=True)
class _OneOf:
    """An object of exactly one of `shapes`, told apart by its keys."""

    shapes: tuple[str, ...]


type _Type = _Json | _Obj | _Arr | _Map | _OneOf


@dataclass(frozen=True, slots=True)
class _Key:
    """One key of a shape: the types its value may take, and whether the key may
    be absent. An optional key is absent on some documents and present on
    others; it is never present and empty in place of absent."""

    types: frozenset[_Type]
    optional: bool = False


@dataclass(frozen=True, slots=True)
class _AddedKey:
    """One key added under the current `OUTPUT_VERSION`, without a bump.

    `ref` names the issue or the ADR that added it. There is no release field:
    the release a key shipped in is the first tag whose `_ADDED` holds it, and a
    field written by hand would add one more line to sweep at every cut.
    """

    shape: str
    key: str
    value: _Key
    ref: str


@dataclass(frozen=True, slots=True)
class _AddedWord:
    """One word added to a map's closed key vocabulary under the current
    `OUTPUT_VERSION`, without a bump. `ref` as on `_AddedKey`.

    The vocabulary is still taken from the module that owns it. `_BASE` reads
    it with these words taken out and `_derive` puts them back, so the owner
    stays the one place a word is written.
    """

    shape: str
    key: str
    word: str
    ref: str


#: Every word added to a map's key vocabulary under `OUTPUT_VERSION = 9`, with
#: the issue or ADR that added it. Appended to, never edited, like `_ADDED`. The
#: word added under 2, `projected` on `log.spread_absence`, is in `_BASE`'s
#: vocabulary (#669). None was added under 3, none under 5, none under 6 and
#: none under 7.
_ADDED_WORDS: tuple[_AddedWord, ...] = ()


def _as_written(shape: str, key: str, vocabulary: Iterable[str]) -> frozenset[str]:
    """`vocabulary` as `_BASE` was written: without the words added since."""
    added = {w.word for w in _ADDED_WORDS if (w.shape, w.key) == (shape, key)}
    return frozenset(vocabulary) - added


def _k(*types: _Type, optional: bool = False) -> _Key:
    return _Key(frozenset(types), optional)


def _arr(*types: _Type) -> _Arr:
    return _Arr(frozenset(types))


def _map(*types: _Type, keys: frozenset[str] | None = None) -> _Map:
    return _Map(frozenset(types), keys)


_STR = _k("string")
_INT = _k("integer")
_NUM = _k("number")
_BOOL = _k("boolean")
_STR_OR_NULL = _k("string", "null")
_NUM_OR_NULL = _k("number", "null")
_STRINGS = _k(_arr("string"))
_STRINGS_OR_NULL = _k(_arr("string"), "null")
#: `ConfigValue` on the wire: what a configuration field, or a setting fact,
#: may hold.
_SCALAR = _k("string", "integer", "number", "boolean", "null")
_COUNTS = _map("integer")

_HEADLINE: Mapping[str, _Key] = {
    "output_version": _INT,
    "worse": _BOOL,
    "unjudged": _INT,
    "suspended": _INT,
    "config_changed": _BOOL,
    "counts": _k(_map("integer", keys=frozenset(get_args(Outcome.__value__)))),
    "reasons_available": _BOOL,
    "sentence": _STR,
    "artifacts_changed": _BOOL,
    "target_config_changed": _BOOL,
    "judge_config_changed": _BOOL,
    "rejudged": _BOOL,
    "canary_moved": _BOOL,
    "pinned_drifted": _BOOL,
    "pinned_unchecked": _INT,
    "target_echoed": _BOOL,
    "on_the_line": _INT,
    "within_noise": _INT,
    "scale_lost": _BOOL,
    "denominator_moved": _INT,
    "unreconciled": _INT,
    "reference_unreconciled": _INT,
    "misnamed": _INT,
    "exit_code": _INT,
    "baseline_key": _STR,
    # What resolving a run stepped over, `Resolved.note`, which until then only
    # the CLI said, on stderr. A sentence and not its facts, as `runs.note` is:
    # the run it names is by construction one that cannot be read here, and a
    # key in a field of its own invites the `get_run` that fails. Empty when
    # nothing was stepped over, and always for a key typed by hand. On
    # `run_document` it is optional because `get_baseline` resolves nothing.
    # Added under `OUTPUT_VERSION = 2`, on `compare` and `compare.full`: #433.
    "note": _STR,
    # The run a document was read from, by its key, derived from the run as
    # `baseline_key` is from the reference: with `latest` the caller typed a
    # word, and a second call to learn the key can resolve a different run.
    # `explain` also names its reference, where its scope is `"comparison"`.
    # Optional because a builder's caller written before them passes no run;
    # every front end here passes one.
    # Added under `OUTPUT_VERSION = 2`, on `compare` and `compare.full`: #448.
    "run_key": _k("string", optional=True),
    # A run in which none of the cases that count was judged, read against the
    # suite's declaration: a new cause of exit 2, which a consumer reading
    # `exit_code` already honours, by the rule `pinned_drifted` arrived under.
    # Added under `OUTPUT_VERSION = 2`, on `compare` and `compare.full`: ADR 0049 §4.
    "nothing_judged": _BOOL,
    # A pinned path with no reference value and a pin the reference held and
    # the judged run does not: two counts that move no number, for the reason
    # `pinned_unchecked` is a count. And the two together, a new cause of exit
    # 2 that a consumer reading `exit_code` already honours. No bump: the keys
    # are added, and what changes is behaviour — a comparison that exited 0 on
    # that case now exits 2 — which no version of the format can say.
    # Added under `OUTPUT_VERSION = 2`, on `compare` and `compare.full`: ADR 0051 §1.
    "pinned_unreferenced": _INT,
    # Added under `OUTPUT_VERSION = 2`, on `compare` and `compare.full`: ADR 0051 §2.
    "pinned_withdrawn": _INT,
    # Added under `OUTPUT_VERSION = 2`, on `compare` and `compare.full`: ADR 0051 §3.
    "pinned_lost": _BOOL,
    # The modules the judged run found already loaded elsewhere: a count on the
    # comparison, the names on the run. `null` on both is *not recorded*, a run
    # written before the field or built by a caller that loaded nothing, and
    # never zero. Moves no number, so no consumer reading `exit_code` reads it
    # differently. (ADR 0052, decisions 2 and 3)
    # Added under `OUTPUT_VERSION = 2`, on `compare` and `compare.full`: ADR 0052.
    "modules_unchecked": _k("integer", "null"),
    # Every cause of exit 2 that holds, each named as the boolean or count
    # beside it on the same document: `unjudged`, `scale_lost`,
    # `pinned_drifted`, `pinned_lost`, `nothing_judged`, `unpaired`. What
    # `exit_code` reads, and what a promotion refuses on, all but `unpaired`, so
    # a pipeline can tell a run that exits 1 with a drifted pin beside the
    # regression from one that only regressed. `tests/test_cause_vocabulary.py`
    # holds every word `causes_of_two` can return to a key of this shape. (#642)
    # Moves no number; an added key, no bump. (ADR 0053)
    # Added under `OUTPUT_VERSION = 2`, on `compare` and `compare.full`: ADR 0053.
    "unjudged_causes": _STRINGS,
    # How many checks the comparison could not pair with their reference: a
    # `missing` and a `new` on the same case, scope and name. A new cause of exit
    # 2, named `unpaired` in `unjudged_causes`, which a consumer reading
    # `exit_code` already honours, by the rule `nothing_judged` arrived under.
    # What changes is behaviour, a comparison that exited 0 on that case now
    # exits 2, which no version of the format can say. (#642)
    # Added under `OUTPUT_VERSION = 3`, on `compare` and `compare.full`: #642.
    "unpaired": _INT,
}

_DIFF: Mapping[str, _Key] = {
    "output_version": _INT,
    "tenant": _STR,
    "suite": _STR,
    # `runs` until `OUTPUT_VERSION = 5`.
    "sides": _k(_Obj("diff.sides")),
    "counts": _k(_Obj("diff.counts")),
    "systems_differ": _BOOL,
    "artifacts_differ": _BOOL,
    "judges": _STRINGS,
    "sentence": _STR,
}

_VERDICT: Mapping[str, _Key] = {
    # `name` until `OUTPUT_VERSION = 4`. (#678)
    "assertion": _STR,
    "assertion_id": _STR,
    "status": _STR,
    "score": _NUM_OR_NULL,
    "threshold": _NUM,
    "tolerance": _NUM,
}

#: The shape of every document under `OUTPUT_VERSION = 5`, as 5's base was
#: pinned. Written on 2026-10-02 as version 2's base, folded at the bump to 3
#: (#669), at the bump to 4 (#678) and at the bump to 5: every key and word
#: added under 2, 3 and 4 is in it, each beside the provenance its entry in
#: `_ADDED` or `_ADDED_WORDS` carried. *Since the bump to 6 (ADR 0067), kept as
#: written:* it is no longer `_BASE` but what `_BASE` is folded from, with
#: `_ADDED_UNDER_5` and `_AT_6`, so each key keeps the provenance written
#: beside it here and none is copied twice.
_BASE_AT_5: Mapping[str, Mapping[str, _Key]] = {
    # `compare --json`, and the MCP `compare` tool. (compare.py)
    "compare": _HEADLINE,
    "compare.full": {
        **_HEADLINE,
        "deltas": _k(_arr(_Obj("delta"))),
        "shape": _k(_arr(_Obj("shape"))),
        "target_config_deltas": _k(_arr(_Obj("config_delta"))),
        "judge_config_deltas": _k(_arr(_Obj("config_delta"))),
        "suite_deltas": _k(_arr(_Obj("rule_delta"))),
    },
    "delta": {
        "case_id": _STR,
        "scope": _STR,
        "assertion": _STR,
        "outcome": _STR,
        "before": _NUM_OR_NULL,
        "after": _NUM_OR_NULL,
        "delta": _NUM_OR_NULL,
        "within_noise": _BOOL,
        "noise_min": _NUM_OR_NULL,
        "noise_max": _NUM_OR_NULL,
        "noise_samples": _INT,
        "canary": _BOOL,
        "calibration": _BOOL,
        "denominator_moved": _BOOL,
        # What a floor from the mean was computed from, on a comparison's row and on
        # explain's check: the declared width, the judged samples' standard
        # deviation, and the samples. The floor is `width * sqrt(2) * sd /
        # sqrt(noise_samples)` either side of the baseline's score: the sqrt(2) is
        # the movement's, a difference of two means (ADR 0050, decision 1 as
        # amended 2026-10-21), and a reader rebuilding the interval without it gets
        # one too narrow. `null`, `null` and `[]` on a range and where there is no
        # floor. On explain, whose interval it is: `reference` for the
        # floor a movement was judged against, `run` for the samples a run read
        # alone took, which is not a floor. (ADR 0050, the fourth item)
        # Added under `OUTPUT_VERSION = 2`: ADR 0050.
        "noise_width": _NUM_OR_NULL,
        # Added under `OUTPUT_VERSION = 2`: ADR 0050.
        "noise_sd": _NUM_OR_NULL,
        # Added under `OUTPUT_VERSION = 2`: ADR 0050.
        "noise_judged": _k(_arr("number")),
        # The range the reference's own samples spanned, on a comparison's row and
        # on explain's check, under one name and in `diff`'s `interval` shape:
        # `null` where the reference holds no samples for the check. It rides on a
        # flip too, where `noise_*` stays absent: the scale of the movement, never
        # the floor it was judged against, and no verdict reads it. (#1; ADR 0006
        # §6, amended)
        # Added under `OUTPUT_VERSION = 2`: #1.
        "before_interval": _k(_Obj("interval"), "null"),
    },
    "shape": {
        # `check` until `OUTPUT_VERSION = 4`. (#678)
        "assertion": _STR,
        "assertion_id": _STR,
        "run": _k(_Obj("shape.side")),
        "reference": _k(_Obj("shape.side"), "null"),
    },
    "shape.side": {
        "extremes": _INT,
        "scores": _INT,
        "single_claim": _INT,
        "claims_unrecorded": _INT,
        "sample_means": _INT,
    },
    "config_delta": {
        "field": _STR,
        "outcome": _STR,
        "before": _SCALAR,
        "after": _SCALAR,
        "withheld": _BOOL,
    },
    "rule_delta": {
        # `rule` until `OUTPUT_VERSION = 4`. (#678)
        "assertion": _STR,
        "assertion_id": _STR,
        "scope": _STR,
        "outcome": _STR,
        "direction": _STR,
        "field": _STR,
        "before": _NUM_OR_NULL,
        "after": _NUM_OR_NULL,
        "expansion": _STR,
    },
    # `diff --json`. (diff.py)
    "diff": _DIFF,
    "diff.full": {
        **_DIFF,
        "checks": _k(_arr(_Obj("diff.check"))),
        "target_config_deltas": _k(_arr(_Obj("config_delta"))),
    },
    "diff.sides": {"left": _k(_Obj("diff.run")), "right": _k(_Obj("diff.run"))},
    "diff.run": {
        "key": _STR,
        "label": _STR,
        "created_at": _STR,
        "environment": _STR,
        # What resolving a run stepped over, `Resolved.note`, which until then only
        # the CLI said, on stderr. A sentence and not its facts, as `runs.note` is:
        # the run it names is by construction one that cannot be read here, and a
        # key in a field of its own invites the `get_run` that fails. Empty when
        # nothing was stepped over, and always for a key typed by hand. On
        # `run_document` it is optional because `get_baseline` resolves nothing.
        # Added under `OUTPUT_VERSION = 2`: #433.
        "note": _STR,
    },
    "diff.counts": {
        "total": _INT,
        "differing": _INT,
        "favours_left": _INT,
        "favours_right": _INT,
        "within_tolerance": _INT,
        "only_left": _INT,
        "only_right": _INT,
        "errored": _INT,
        "interval_pairs": _INT,
        "left_exceeds": _INT,
        "right_exceeds": _INT,
    },
    "diff.check": {
        "case_id": _STR,
        "scope": _STR,
        "assertion": _STR,
        "outcome": _STR,
        "favours": _STR,
        "left": _NUM_OR_NULL,
        "right": _NUM_OR_NULL,
        "delta": _NUM_OR_NULL,
        "tolerance": _NUM,
        "flipped": _BOOL,
        "left_interval": _k(_Obj("interval"), "null"),
        "right_interval": _k(_Obj("interval"), "null"),
        "intervals_overlap": _BOOL,
        "intervals_disjoint": _BOOL,
    },
    "interval": {"min": _NUM, "max": _NUM, "samples": _INT},
    # `explain --json`, and the MCP `explain` tool, which returns it as it is.
    # (explain.py)
    "explain": {
        "output_version": _INT,
        # `scope` until `OUTPUT_VERSION = 5`.
        "reading": _STR,
        "exit_code": _INT,
        "facts": _k(_arr(_OneOf(("fact.check", "fact.setting", "fact.tally")))),
        # What resolving a run stepped over, `Resolved.note`, which until then only
        # the CLI said, on stderr. A sentence and not its facts, as `runs.note` is:
        # the run it names is by construction one that cannot be read here, and a
        # key in a field of its own invites the `get_run` that fails. Empty when
        # nothing was stepped over, and always for a key typed by hand. On
        # `run_document` it is optional because `get_baseline` resolves nothing.
        # Added under `OUTPUT_VERSION = 2`: #433.
        "note": _STR,
        # The run a document was read from, by its key, derived from the run as
        # `baseline_key` is from the reference: with `latest` the caller typed a
        # word, and a second call to learn the key can resolve a different run.
        # `explain` also names its reference, where its scope is `"comparison"`.
        # Optional because a builder's caller written before them passes no run;
        # every front end here passes one.
        # Added under `OUTPUT_VERSION = 2`: #448.
        "run_key": _k("string", optional=True),
        # Added under `OUTPUT_VERSION = 2`: #448.
        "baseline_key": _k("string", optional=True),
    },
    "fact.check": {
        "about": _STR,
        "kind": _STR,
        "scope": _STR,
        "case_id": _STR,
        "assertion": _STR,
        "assertion_id": _STR,
        "before": _NUM_OR_NULL,
        "after": _NUM_OR_NULL,
        "delta": _NUM_OR_NULL,
        "threshold": _NUM_OR_NULL,
        "noise_min": _NUM_OR_NULL,
        "noise_max": _NUM_OR_NULL,
        "noise_samples": _INT,
        "denominator_moved": _BOOL,
        # What a floor from the mean was computed from, on a comparison's row and on
        # explain's check: the declared width, the judged samples' standard
        # deviation, and the samples. The floor is `width * sqrt(2) * sd /
        # sqrt(noise_samples)` either side of the baseline's score: the sqrt(2) is
        # the movement's, a difference of two means (ADR 0050, decision 1 as
        # amended 2026-10-21), and a reader rebuilding the interval without it gets
        # one too narrow. `null`, `null` and `[]` on a range and where there is no
        # floor. On explain, whose interval it is: `reference` for the
        # floor a movement was judged against, `run` for the samples a run read
        # alone took, which is not a floor. (ADR 0050, the fourth item)
        # Added under `OUTPUT_VERSION = 2`: ADR 0050.
        "noise_width": _NUM_OR_NULL,
        # Added under `OUTPUT_VERSION = 2`: ADR 0050.
        "noise_sd": _NUM_OR_NULL,
        # Added under `OUTPUT_VERSION = 2`: ADR 0050.
        "noise_judged": _k(_arr("number")),
        # Added under `OUTPUT_VERSION = 2`: ADR 0050.
        "noise_source": _STR,
        # The range the reference's own samples spanned, on a comparison's row and
        # on explain's check, under one name and in `diff`'s `interval` shape:
        # `null` where the reference holds no samples for the check. It rides on a
        # flip too, where `noise_*` stays absent: the scale of the movement, never
        # the floor it was judged against, and no verdict reads it. (#1; ADR 0006
        # §6, amended)
        # Added under `OUTPUT_VERSION = 2`: #1.
        "before_interval": _k(_Obj("interval"), "null"),
    },
    "fact.setting": {
        "about": _STR,
        "kind": _STR,
        "name": _STR,
        "outcome": _STR_OR_NULL,
        "before": _SCALAR,
        "after": _SCALAR,
        "withheld": _BOOL,
        "added": _INT,
        "removed": _INT,
        "direction": _k("string", optional=True),
        "expansion": _k("string", optional=True),
    },
    "fact.tally": {
        "about": _STR,
        "kind": _STR,
        "count": _INT,
        "state": _k("boolean", "null"),
        "shape": _k(_Obj("shape"), optional=True),
    },
    # `log --json`. (log.py)
    "log": {
        "output_version": _INT,
        "tenant": _STR,
        "suite": _STR,
        "window": _k(_Obj("log.window")),
        "runs": _INT,
        "first": _STR_OR_NULL,
        "last": _STR_OR_NULL,
        "spans": _k(_arr(_Obj("log.span"))),
        "rolls": _k(_arr(_Obj("log.roll"))),
        "spread": _k(_arr(_Obj("log.spread"))),
        # The word `projected` in this vocabulary was added under
        # `OUTPUT_VERSION = 2`: #402; ADR 0024 §7.5, amended 2026-10-03.
        "spread_absence": _k(
            _map(
                "integer",
                keys=_as_written("log", "spread_absence", SPREAD_ABSENCES),
            )
        ),
        "replays": _k(_arr(_Obj("log.replay"))),
        # Keyed by the schema version a skipped document declared.
        "skipped": _k(_COUNTS),
        "unreadable": _INT,
        "refused": _INT,
        "on_record_not_read": _STRINGS,
        "reference": _k(_Obj("log.reference"), "null"),
        "register": _k(_arr(_Obj("register_entry"))),
        "register_torn": _BOOL,
        "register_unreadable": _BOOL,
    },
    "log.window": {"since": _STR_OR_NULL, "until": _STR_OR_NULL},
    "log.sighting": {
        "provider": _STR,
        "sent": _STRINGS,
        # `answered` until `OUTPUT_VERSION = 4`. (#678; ADR 0020, amended)
        "reported": _STR_OR_NULL,
        "absence": _STR_OR_NULL,
    },
    "log.span": {
        "side": _STR,
        "provider": _STR,
        "sent": _STRINGS,
        # `answered` until `OUTPUT_VERSION = 4`. (#678; ADR 0020, amended)
        "reported": _STR_OR_NULL,
        "absence": _STR_OR_NULL,
        "first_seen": _STR,
        "last_seen": _STR,
        "runs": _INT,
        "environments": _STRINGS,
        "unread_on_record": _INT,
    },
    "log.roll": {
        "side": _STR,
        "provider": _STR,
        # `sent` until `OUTPUT_VERSION = 5`.
        "asked": _STR,
        "before": _STR,
        "after": _STR,
        "last_before": _STR,
        "first_after": _STR,
        "silent_between": _INT,
        "unread_on_record": _INT,
    },
    "log.spread": {
        # `name` until `OUTPUT_VERSION = 4`. (#678)
        "assertion": _STR,
        "latest": _NUM,
        "reference": _NUM_OR_NULL,
        "low": _NUM_OR_NULL,
        "high": _NUM_OR_NULL,
        "runs": _INT,
        # The word `config_unrecorded` in this vocabulary was added under
        # `OUTPUT_VERSION = 5`, before any release wrote 5: ADR 0056 §2; ADR
        # 0024 §7.2, amended 2026-10-29. In `_BASE` and not in `_ADDED_WORDS`,
        # which stay empty until that release (the record of 5, above).
        "excluded": _k(_map("integer", keys=frozenset(EXCLUSIONS))),
        "unidentified": _INT,
        "commits": _INT,
        "versions": _STRINGS,
        "within_run_low": _NUM_OR_NULL,
        "within_run_high": _NUM_OR_NULL,
    },
    "log.replay": {"key": _STR, "created_at": _STR, "source": _STR},
    "log.reference": {
        "key": _STR,
        "created_at": _STR,
        "promoted_at": _STR_OR_NULL,
        "target": _k(_Obj("log.sighting")),
        "judge": _k(_Obj("log.sighting")),
    },
    "register_entry": {
        "recorded_at": _STR,
        "digline_version": _STR,
        "disposition": _STR,
        "run": _k(_Obj("register_entry.run")),
        "baseline": _k(_Obj("register_entry.baseline")),
        "outcome": _k(_Obj("register_entry.outcome")),
        "exit_code": _INT,
    },
    "register_entry.run": {
        "key": _STR,
        "created_at": _STR,
        "config_hash": _STR,
        "environment": _STR,
        "digline_version": _STR,
        "rejudged": _BOOL,
    },
    "register_entry.baseline": {
        "key": _STR,
        "config_hash": _STR,
        "promoted_at": _STR_OR_NULL,
    },
    "register_entry.outcome": {
        "regressed": _INT,
        "improved": _INT,
        "unchanged": _INT,
        "new": _INT,
        "missing": _INT,
        "errored": _INT,
        "unjudged": _INT,
        "suspended": _INT,
        "within_noise": _INT,
        "on_the_line": _INT,
        "worse": _BOOL,
        "canary_moved": _BOOL,
        "config_changed": _BOOL,
        "artifacts_changed": _BOOL,
        "target_config_changed": _BOOL,
        "judge_config_changed": _BOOL,
        "rejudged": _BOOL,
    },
    # `run --json`, `rejudge --json` and the MCP `run` tool. (run.py)
    "run": {
        "output_version": _INT,
        "key": _STR,
        "tenant": _STR,
        "suite": _STR,
        "sentence": _STR,
        "resumed": _BOOL,
        "reused": _INT,
        "judge_reading": _k("string", optional=True),
        "usage": _k(_Obj("usage"), optional=True),
        # What `digline run` and `digline rejudge` print on stderr before the first
        # call, `suite_notes(suite)`: a check whose class declares no `KIND`, a
        # tolerance that switches its check off. Sentences, as `runs.note` is. Always
        # present, so an empty list is a suite that was read, not a digline that
        # did not look. `run --json`, `rejudge --json` and MCP's `run` alike.
        # Added under `OUTPUT_VERSION = 2`: #396; ADR 0024 §6.4.
        "notes": _STRINGS,
        # How many checks could not run, case checks and aggregates alike:
        # `len(errored_verdicts(run))`. Required: `run --json`, `rejudge --json` and
        # MCP's `run` all carry it, `0` included, because a key present on some of
        # `run_json`'s documents and absent on others makes every reader branch on
        # the absence. A new number, so an added key and no bump. (#654)
        # Added under `OUTPUT_VERSION = 2`: #654.
        "errored_checks": _INT,
        # Why a cost is not known, each sentence once: what `digline run` and
        # `digline rejudge` print on stderr after the bill. Empty where there
        # was none: the producer looked and was given no sentence. Under
        # projection each sentence is withheld whole, as
        # `WITHHELD_WORDS["cost_reason"]`, and the list keeps its length: the
        # reasons exist, they cannot be shown, and their number names nothing.
        # Still a list of strings, so the key's shape did not move. Optional
        # in the table: both commands' `--json` carry it always, and MCP's
        # `run` carries it once its floor names a core that takes `mint`. In
        # this envelope, never in the stored run document (ADR 0004 §8.3).
        # Added on `main` on 2026-10-28, while `main` still wrote
        # `OUTPUT_VERSION = 4`. No release wrote it under 4: 1.0.0, which writes
        # 5, is the first to carry it. ADR 0004 §8.0, item 2.
        "unpriced": _k(_arr("string"), optional=True),
    },
    # The MCP `list_runs` tool. `list` prints no JSON. (run.py)
    "runs": {
        "output_version": _INT,
        "tenant": _STR,
        "suite": _STR,
        "baseline_key": _STR_OR_NULL,
        # `runs` until `OUTPUT_VERSION = 5`.
        "rows": _k(_arr(_Obj("runs.row"))),
        "note": _STR,
        "advice": _STRINGS,
        # Keyed by the schema version a skipped document declared.
        "skipped": _k(_COUNTS),
        "unreadable": _INT,
        "refused": _INT,
        "baseline_unreadable": _BOOL,
        # MCP's `list_runs`: the files the scan left out because their name is not
        # their run's key. A count, beside `unreadable` and `refused`. Not on
        # `log --json`, which has `refused` for a run the store refuses: that gap
        # is declared in ADR 0040 §6, not overlooked.
        # Added under `OUTPUT_VERSION = 2`: #332, #429; ADR 0040 §5.
        "misfiled": _INT,
    },
    "runs.row": {
        "key": _STR,
        "created_at": _STR,
        "environment": _STR,
        "git_commit": _STR_OR_NULL,
        "cases": _INT,
        "digline_version": _STR,
        "aggregate": _k(_arr(_Obj("runs.verdict"))),
    },
    "runs.verdict": _VERDICT,
    # The MCP `get_run` and `get_baseline` tools, which add `key` beside it
    # (above). (run.py)
    "run_document": {
        "output_version": _INT,
        "tenant": _STR,
        "environment": _STR,
        "suite": _STR,
        "config_hash": _STR,
        "created_at": _STR,
        "git_commit": _STR_OR_NULL,
        "digline_version": _STR,
        "promoted_at": _STR,
        "rejudged_from": _STR,
        "results": _k(_arr(_Obj("run_document.case"))),
        "aggregate": _k(_arr(_Obj("run_document.verdict"))),
        "target_config": _k(_Obj("system_config")),
        "judge_config": _k(_Obj("system_config")),
        # Keyed by an artifact's path.
        "artifacts": _k(_map(_OneOf(("artifact.disclosed", "artifact.withheld")))),
        "pinned": _STRINGS,
        "usage": _k(_Obj("usage"), "null"),
        # Keyed by a name the suite disclosed; the values are the suite's.
        "metadata": _k(_map("any")),
        "disclosure": _k(_Obj("disclosure")),
        # What resolving a run stepped over, `Resolved.note`, which until then only
        # the CLI said, on stderr. A sentence and not its facts, as `runs.note` is:
        # the run it names is by construction one that cannot be read here, and a
        # key in a field of its own invites the `get_run` that fails. Empty when
        # nothing was stepped over, and always for a key typed by hand. On
        # `run_document` it is optional because `get_baseline` resolves nothing.
        # Added under `OUTPUT_VERSION = 2`: #433.
        "note": _k("string", optional=True),
        # The modules the judged run found already loaded elsewhere: a count on the
        # comparison, the names on the run. `null` on both is *not recorded*, a run
        # written before the field or built by a caller that loaded nothing, and
        # never zero. Moves no number, so no consumer reading `exit_code` reads it
        # differently. (ADR 0052, decisions 2 and 3)
        # Added under `OUTPUT_VERSION = 2`: ADR 0052.
        "modules_unchecked": _k(_arr("string"), "null"),
    },
    "run_document.case": {
        "case_id": _STR,
        "suspended": _BOOL,
        "canary": _BOOL,
        "calibration": _k(_Obj("calibration"), "null"),
        "verdicts": _k(_arr(_Obj("run_document.verdict"))),
        # Of what kind a case's error was, `raised` or `shape`, or `null` where the
        # case did not error at the target or the mapper, or the run was written
        # before schema 21. The reason that says it does not cross. (#425)
        # Added under `OUTPUT_VERSION = 3`: #425.
        "error_kind": _k("string", "null"),
    },
    "run_document.verdict": {
        **_VERDICT,
        "samples": _k(_arr("number")),
        "sample_min": _NUM_OR_NULL,
        "sample_max": _NUM_OR_NULL,
        "sample_means": _BOOL,
        "judged": _BOOL,
        # Keyed by a metric the suite disclosed; the values are the suite's.
        "metadata": _k(_map("any")),
    },
    "calibration": {"check": _STR, "low": _NUM, "high": _NUM},
    "artifact.disclosed": {"sha": _STR, "text": _STR},
    "artifact.withheld": {"withheld": _BOOL},
    "system_config": {
        # Keyed by a configuration field a target or a judge declared.
        "values": _k(_map("string", "integer", "number", "boolean", "null")),
        "withheld": _STRINGS,
        "identities": _STRINGS,
    },
    "disclosure": {
        "run_metadata": _STRINGS,
        "score_metadata": _STRINGS,
        # `artifacts` until `OUTPUT_VERSION = 5`.
        "artifact_body": _BOOL,
    },
    "usage": {"target": _k(_Obj("usage.line")), "judge": _k(_Obj("usage.line"))},
    "usage.line": {
        "calls": _INT,
        "counted": _INT,
        "partial": _BOOL,
        "input_tokens": _INT,
        "output_tokens": _INT,
        "cache_read_tokens": _INT,
        "cache_write_tokens": _INT,
        "thinking_tokens": _k("integer", "null"),
        "spent_usd": _NUM,
        # Whether a line of the bill saw every call and knew the cost of each:
        # `false` where a call raised and is on no line, or was seen and not
        # priced; `null` where not recorded, a run written before schema 21 or a
        # judge digline cannot read. A consumer that summed `spent_usd` as the
        # whole bill can now tell when it is not. (#563)
        # Added under `OUTPUT_VERSION = 3`: #563.
        "every_call_seen": _k("boolean", "null"),
        # Added under `OUTPUT_VERSION = 3`: #563.
        "every_cost_known": _k("boolean", "null"),
    },
}


def _shape_added(
    shape: str, keys: Mapping[str, _Key], ref: str
) -> tuple[_AddedKey, ...]:
    """A shape added whole: one entry per key, all under one `ref`."""
    return tuple(_AddedKey(shape, key, value, ref) for key, value in keys.items())


#: `digline record compare --json`, a document of its own: digests, dates and
#: counts, and never a recorded word, which stays in the terminal's text
#: (fixed decision 9). `pair` and `setup_keys` are `null` where `--setup` and
#: `--show-setup` were not given, `case` and `since` where the filter was not.
_RECORD_COMPARE = "ADR 0058; digline record compare, piece D4 of 1.1"

#: `digline record status --json` (ADR 0058 §10), a document of its own. It
#: was born after 1.0.3, under `OUTPUT_VERSION = 5`, which 1.0.0 shipped, and
#: it was emitted without a line here until this entry: a key nobody listed,
#: which this table exists to refuse. Counts, sizes and a tenant's switch,
#: never a recording. `not_recorded` and `noted` are keyed by the reasons the
#: recorder writes, an open set. The switch's values are `null` unless it is
#: `valid`; `imported` and `since_last_import` are `null` where the status was
#: not asked about the suite.
_RECORD_STATUS = "ADR 0058 §10; digline record status, emitted since 1.1's piece 2"

#: A call the gate made, recorded by an application in another process while
#: a `digline run` was in progress, is the gate's and not traffic (ADR 0058,
#: as amended 2026-11-05).
_GATE = "ADR 0058, 2026-11-05; the gate is not traffic"

#: A reviewed answer that runs (ADR 0059 §1): the two directions a judge can
#: contradict a person in, counted on the headline, which `exit_code` reads;
#: the flag on a delta, which `counts` leaves out; and the check and the
#: person's yes or no on a case of the run document, `null` on every other.
_REVIEWED = "ADR 0059 §1; reviewed answers run, schema 23"

#: `explain --json` names each calibration case outside its band beside the
#: count: the case, the check, the score, the band and the side it landed on,
#: what the report's section shows. Only on the `calibration` tally, and only
#: where a band was left, so every other fact is byte for byte what it was.
_BANDS = "ADR 0024 §4.5; the reading of a lost band, beside the count"

#: `explain --json` names each judged check on a case whose verdict is not
#: firm beside the count: the case, the check, the mean, the threshold, the
#: margin and whether the check declared it, and why. Only on the `uncertain`
#: tally, so every other fact is byte for byte what it was.
_UNCERTAIN = (
    "ADR 0012 §3, as amended 2026-11-14; an uncertain verdict, beside the count"
)

#: The first verbs on the command line and over MCP (ADR 0011 §1, as noted
#: 2026-11-06): `digline where --json`, `digline record import --json`, the
#: facts of `digline suggest` its MCP tool returns, and an episode's shape on
#: `digline record compare --json`. Counts, shapes, digests of setups and
#: digline's words, never a recorded word (fixed decision 9).
_FIRST_VERBS = "ADR 0011 §1 and ADR 0023 §9, as noted 2026-11-06; the first verbs"

#: The cases a person left out of a reference at its promotion, and the cases
#: on one side of a comparison only: three counts on the headline, the names
#: under `full`, the exclusions on the run document, and a state of `where`.
#: Names of cases, as every case id crosses, and the person's own mark.
_CASES = "ADR 0065; a case excluded at promotion, and the cases a run was made with"

#: A shape of an output, as the listing groups by it.
_SHAPE: Mapping[str, _Key] = {
    "episode": _BOOL,
    "kind": _STR_OR_NULL,
    "actors": _STRINGS,
    "finish": _STR_OR_NULL,
}

#: Every key added under `OUTPUT_VERSION = 5` after its base was pinned, one
#: entry each, with the issue or ADR that added it. *Since the bump to 6, kept
#: as written:* folded into `_BASE` by `_derive`, beside `_BASE_AT_5`, and no
#: longer appended to; `_ADDED` below is where a key added under 6 goes once a
#: release has written 6.
_ADDED_UNDER_5: tuple[_AddedKey, ...] = (
    *_shape_added(
        "record_compare",
        {
            "output_version": _INT,
            "tenant": _STR,
            "suite": _STR,
            "case": _STR_OR_NULL,
            "since": _STR_OR_NULL,
            "setups": _STRINGS,
            "pair": _k(_arr("string"), "null"),
            "setup_keys": _k(_Obj("record_compare.setup_keys"), "null"),
            "cases": _k(_arr(_Obj("record_compare.case"))),
            "recordings": _INT,
            "not_shown": _k(_Obj("record_compare.not_shown")),
        },
        _RECORD_COMPARE,
    ),
    *_shape_added(
        "record_compare.setup_keys",
        {"same": _INT, "keys": _k(_arr(_Obj("record_compare.key")))},
        _RECORD_COMPARE,
    ),
    *_shape_added("record_compare.key", {"key": _STR, "side": _STR}, _RECORD_COMPARE),
    *_shape_added(
        "record_compare.case",
        {
            "id": _STR,
            "kind": _STR,
            "setups": _k(_arr(_Obj("record_compare.setup"))),
        },
        _RECORD_COMPARE,
    ),
    *_shape_added(
        "record_compare.setup",
        {"setup": _STR, "answers": _k(_arr(_Obj("record_compare.answer")))},
        _RECORD_COMPARE,
    ),
    *_shape_added(
        "record_compare.answer",
        {
            "digest": _STR,
            "first_at": _STR_OR_NULL,
            "last_at": _STR_OR_NULL,
            "times": _INT,
        },
        _RECORD_COMPARE,
    ),
    *_shape_added(
        "record_compare.not_shown",
        {
            "orphans": _INT,
            "detached": _INT,
            "interrupted": _INT,
            "oversize": _INT,
            "unreadable": _INT,
            "undated": _INT,
        },
        _RECORD_COMPARE,
    ),
    *_shape_added(
        "record_status",
        {
            "output_version": _INT,
            "tenants": _k(_arr(_Obj("record_status.tenant"))),
        },
        _RECORD_STATUS,
    ),
    *_shape_added(
        "record_status.tenant",
        {
            "tenant": _STR,
            "switch": _k(_Obj("record_status.switch")),
            "recordings": _k(_Obj("record_status.recordings")),
        },
        _RECORD_STATUS,
    ),
    *_shape_added(
        "record_status.switch",
        {
            "path": _STR,
            "state": _STR,
            "on": _BOOL,
            "sample": _NUM_OR_NULL,
            "redact": _STR_OR_NULL,
            "ceiling": _k("integer", "null"),
            "interval": _NUM_OR_NULL,
            "declared": _STRINGS,
            "refusal": _STR_OR_NULL,
            "production_refusal": _STR_OR_NULL,
        },
        _RECORD_STATUS,
    ),
    *_shape_added(
        "record_status.recordings",
        {
            "path": _STR,
            "size": _INT,
            "stopped_at_ceiling": _BOOL,
            "unreadable": _INT,
            "suites": _k(_arr(_Obj("record_status.suite"))),
        },
        _RECORD_STATUS,
    ),
    *_shape_added(
        "record_status.suite",
        {
            "suite": _STR,
            "calls": _INT,
            "episodes": _INT,
            "orphans": _INT,
            "inside_episodes": _INT,
            "interrupted": _INT,
            "not_recorded": _k(_COUNTS),
            "noted": _k(_COUNTS),
            "imported": _k("boolean", "null"),
            "since_last_import": _k("integer", "null"),
        },
        _RECORD_STATUS,
    ),
    _AddedKey("compare", "reviewed_passed_no", _INT, _REVIEWED),
    _AddedKey("compare", "reviewed_failed_yes", _INT, _REVIEWED),
    _AddedKey("compare.full", "reviewed_passed_no", _INT, _REVIEWED),
    _AddedKey("compare.full", "reviewed_failed_yes", _INT, _REVIEWED),
    _AddedKey("delta", "reviewed", _BOOL, _REVIEWED),
    _AddedKey("run_document.case", "reviewed", _k(_Obj("reviewed"), "null"), _REVIEWED),
    *_shape_added("reviewed", {"check": _STR, "good": _BOOL}, _REVIEWED),
    _AddedKey(
        "fact.tally", "bands", _k(_arr(_Obj("fact.tally.band")), optional=True), _BANDS
    ),
    _AddedKey(
        "fact.tally",
        "uncertain",
        _k(_arr(_Obj("fact.tally.uncertain")), optional=True),
        _UNCERTAIN,
    ),
    *_shape_added(
        "fact.tally.uncertain",
        {
            "case_id": _STR,
            "check": _STR,
            "score": _NUM,
            "threshold": _NUM,
            "margin": _NUM,
            "margin_declared": _BOOL,
            "split": _BOOL,
            "near": _BOOL,
            "agreement": _k("number", "null"),
            "errored_samples": _INT,
        },
        _UNCERTAIN,
    ),
    _AddedKey(
        "fact.tally",
        "contradictions",
        _k(_arr(_Obj("fact.tally.contradiction")), optional=True),
        _REVIEWED,
    ),
    *_shape_added(
        "fact.tally.contradiction",
        {"case_id": _STR, "check": _STR, "direction": _STR},
        _REVIEWED,
    ),
    _AddedKey("fact.check", "good", _k("boolean", optional=True), _REVIEWED),
    *_shape_added(
        "fact.tally.band",
        {
            "case_id": _STR,
            "check": _STR,
            "score": _NUM,
            "low": _NUM,
            "high": _NUM,
            "side": _STR,
        },
        _BANDS,
    ),
    # The processes that wrote recordings and keep no counts file, which a
    # writer outside digline's recorder never keeps.
    _AddedKey(
        "record_status.recordings",
        "uncounted",
        _INT,
        "ADR 0062 §2; the counts file is not part of the recording's contract",
    ),
    # The recordings a `digline run` made of itself, through an application
    # that records in another process, kept apart from every other count;
    # and the markers a run left behind that no writer reads any more, by
    # the run's key, `null` where the marker could not be read.
    _AddedKey("record_status.suite", "from_gate", _INT, _GATE),
    # Each suite's recordings by setup, as the import reads them: the setup in
    # force per form by its eight characters, how many eligible recordings sit
    # under another setup, and those setups. The same three on the import's
    # listing. (P-1671)
    _AddedKey(
        "record_status.suite",
        "setups_in_force",
        _k(_Obj("record_status.setups_in_force")),
        "recordings under an earlier setup, 2026-11-12",
    ),
    *_shape_added(
        "record_status.setups_in_force",
        {"single_calls": _STR_OR_NULL, "episodes": _STR_OR_NULL},
        "recordings under an earlier setup, 2026-11-12",
    ),
    _AddedKey(
        "record_status.suite",
        "under_earlier_setups",
        _INT,
        "recordings under an earlier setup, 2026-11-12",
    ),
    _AddedKey(
        "record_status.suite",
        "earlier_setups",
        _STRINGS,
        "recordings under an earlier setup, 2026-11-12",
    ),
    _AddedKey(
        "import_listing",
        "under_earlier_setups",
        _INT,
        "recordings under an earlier setup, 2026-11-12",
    ),
    _AddedKey(
        "import_listing",
        "earlier_setups",
        _STRINGS,
        "recordings under an earlier setup, 2026-11-12",
    ),
    # How many cases a group's answers are to: fewer than its answers where a
    # case was answered differently. A count, never a ranking. (P-1671)
    _AddedKey(
        "import_listing.group",
        "cases",
        _INT,
        "recordings grouped by case, 2026-11-12",
    ),
    _AddedKey(
        "record_status.recordings",
        "stale_gate_markers",
        _k(_arr("string", "null")),
        _GATE,
    ),
    # An episode's shape beside each setup: the model calls its episodes made,
    # a count, and the models its calls name, values of the configuration.
    _AddedKey("record_compare.setup", "calls", _k(_arr("integer")), _FIRST_VERBS),
    _AddedKey("record_compare.setup", "models", _STRINGS, _FIRST_VERBS),
    *_shape_added(
        "where",
        {
            "output_version": _INT,
            "tenant": _STR,
            "suite": _STR_OR_NULL,
            "state": _STR,
            "count": _INT,
            "shapes": _k(_arr(_Obj("where.shape"))),
            "run_key": _STR_OR_NULL,
            "run_exit_code": _k("integer", "null"),
            "last_import": _STR_OR_NULL,
            "capture": _k("boolean", "null"),
            "next": _k(_Obj("where.next")),
        },
        _FIRST_VERBS,
    ),
    *_shape_added("where.shape", {**_SHAPE, "recordings": _INT}, _FIRST_VERBS),
    *_shape_added(
        "where.next",
        {
            "say": _STR,
            "command": _STR_OR_NULL,
            "docs": _k(_arr(_Obj("where.doc"))),
        },
        _FIRST_VERBS,
    ),
    *_shape_added(
        "where.doc", {"page": _STR, "anchor": _STR, "url": _STR}, _FIRST_VERBS
    ),
    # The proposal `digline suggest` wrote and nobody adopted, by its path
    # relative to the root, in `no_suite_yet` alone: absent in every other
    # state, `null` where there is none.
    _AddedKey(
        "where",
        "proposal",
        _k("string", "null", optional=True),
        "ADR 0063, the read-only view ruled 2026-11-09",
    ),
    # The suite's checks no case is asked, by name, in every state; an empty
    # list where every check has a case or no suite was given. Added for a
    # check left with no case in a Java application with a judged suite.
    _AddedKey("where", "idle_checks", _STRINGS, "a check no case is asked, 2026-11-12"),
    *_shape_added(
        "import_listing",
        {
            "output_version": _INT,
            "tenant": _STR,
            "suite": _STR,
            "declaration": _k(_Obj("import_listing.declaration")),
            "setups": _k(_Obj("import_listing.setups")),
            "samples": _INT,
            "deterministic_output": _BOOL,
            "groups": _k(_arr(_Obj("import_listing.group"))),
            "recordings": _INT,
            "not_shown": _k(_Obj("import_listing.not_shown")),
            "examined_through": _STR_OR_NULL,
            "review": _k(_Obj("import_listing.review")),
        },
        _FIRST_VERBS,
    ),
    *_shape_added(
        "import_listing.declaration",
        {
            "cases_file": _STR_OR_NULL,
            "repository": _STR,
            "check": _STR_OR_NULL,
            "taken_from": _STR_OR_NULL,
        },
        _FIRST_VERBS,
    ),
    *_shape_added(
        "import_listing.setups",
        {"single_calls": _STR_OR_NULL, "episodes": _STR_OR_NULL},
        _FIRST_VERBS,
    ),
    *_shape_added(
        "import_listing.group",
        {
            "shape": _k(_Obj("import_listing.shape")),
            "setup": _STR_OR_NULL,
            "answers": _INT,
            "recordings": _INT,
            "waiting": _INT,
            "good": _INT,
            "bad": _INT,
            "refused": _k(_Obj("import_listing.refused")),
        },
        _FIRST_VERBS,
    ),
    *_shape_added("import_listing.shape", _SHAPE, _FIRST_VERBS),
    *_shape_added(
        "import_listing.refused",
        {
            "already_in_the_file": _INT,
            "earlier_setups": _INT,
            "no_input": _INT,
            "conversation": _INT,
        },
        _FIRST_VERBS,
    ),
    *_shape_added(
        "import_listing.not_shown",
        {
            "orphans": _INT,
            "detached": _INT,
            "interrupted": _INT,
            "oversize": _INT,
            "unreadable": _INT,
        },
        _FIRST_VERBS,
    ),
    *_shape_added(
        "import_listing.review",
        {"sentence": _STR, "command": _STR, "address": _STR},
        _FIRST_VERBS,
    ),
    *_shape_added(
        "suggest",
        {
            "output_version": _INT,
            "tenant": _STR,
            "suite": _STR,
            "repository": _STR,
            "form": _STR_OR_NULL,
            "proposal": _STR,
            "written": _BOOL,
            "command": _STR,
            "nothing": _BOOL,
            "recorder_on": _BOOL,
            "recorded_suites": _STRINGS,
            "setups": _k(_Obj("suggest.setups")),
            "judge": _k(_Obj("suggest.judge")),
            "checks": _k(_arr(_Obj("suggest.check"))),
            "already": _STRINGS,
            "runs": _k(_Obj("suggest.runs")),
            "placeholders": _INT,
            "adopted": _k(_Obj("suggest.adopted")),
            "calibration": _k(_Obj("suggest.calibration")),
            "counterexample": _k(_Obj("suggest.counterexample")),
            "groups": _k(_arr(_Obj("suggest.group"))),
            "unassigned": _INT,
            "assistant": _k(_Obj("suggest.assistant")),
        },
        _FIRST_VERBS,
    ),
    *_shape_added(
        "suggest.setups",
        {"single_calls": _STRINGS, "episodes": _STRINGS},
        _FIRST_VERBS,
    ),
    *_shape_added(
        "suggest.judge",
        {"check": _STR, "declared": _BOOL, "plugins": _STRINGS},
        _FIRST_VERBS,
    ),
    *_shape_added(
        "suggest.check",
        {"number": _INT, "type": _STR, "name": _STR, "placeholders": _INT},
        _FIRST_VERBS,
    ),
    *_shape_added(
        "suggest.runs", {"read": _INT, "unread": _INT, "empty": _INT}, _FIRST_VERBS
    ),
    *_shape_added(
        "suggest.adopted",
        {"file": _STR_OR_NULL, "lines": _k(_arr("integer"))},
        _FIRST_VERBS,
    ),
    *_shape_added("suggest.calibration", {"proposed": _BOOL}, _FIRST_VERBS),
    *_shape_added(
        "suggest.counterexample",
        {"reviewed_noes": _INT, "cases_file": _STR_OR_NULL, "constructed": _BOOL},
        _FIRST_VERBS,
    ),
    *_shape_added(
        "suggest.group",
        {
            **_SHAPE,
            "answers": _INT,
            "recordings": _INT,
            "waiting": _k("integer", "null"),
        },
        _FIRST_VERBS,
    ),
    *_shape_added(
        "suggest.assistant",
        {"asked": _BOOL, "sentence": _STR, "command": _STR},
        _FIRST_VERBS,
    ),
    _AddedKey("compare", "cases_added", _INT, _CASES),
    _AddedKey("compare", "cases_removed", _INT, _CASES),
    _AddedKey("compare", "cases_excluded", _INT, _CASES),
    _AddedKey("compare.full", "cases_added", _INT, _CASES),
    _AddedKey("compare.full", "cases_removed", _INT, _CASES),
    _AddedKey("compare.full", "cases_excluded", _INT, _CASES),
    _AddedKey("compare.full", "cases_changed", _k(_Obj("cases_changed")), _CASES),
    *_shape_added("cases_changed", {"added": _STRINGS, "removed": _STRINGS}, _CASES),
    _AddedKey(
        "compare.full",
        "excluded_at_promotion",
        _k(_arr(_Obj("exclusion"))),
        _CASES,
    ),
    _AddedKey(
        "run_document",
        "excluded_at_promotion",
        _k(_arr(_Obj("exclusion"))),
        _CASES,
    ),
    *_shape_added("exclusion", {"case_id": _STR, "by": _STR, "at": _STR}, _CASES),
)


def _derive(
    base: Mapping[str, Mapping[str, _Key]],
    added: tuple[_AddedKey, ...],
    words: tuple[_AddedWord, ...] = (),
) -> Mapping[str, Mapping[str, _Key]]:
    shapes = {name: dict(keys) for name, keys in base.items()}
    for entry in added:
        shapes.setdefault(entry.shape, {})[entry.key] = entry.value
    for word in words:
        spec = shapes[word.shape][word.key]
        shapes[word.shape][word.key] = replace(
            spec, types=frozenset(_with_word(t, word.word) for t in spec.types)
        )
    return shapes


def _with_word(value: _Type, word: str) -> _Type:
    if isinstance(value, _Map) and value.keys is not None:
        return _Map(value.of, value.keys | {word})
    return value


#: What the bump to 6 moved, as entries over the folded base (ADR 0067): a
#: reviewed answer's `check` may be `null`, an answer reviewed as a whole, and
#: its `good` too, an answer awaiting the person's verdict. A key that was
#: always a string or a boolean and may now be `null` is the change the rule
#: beside `_BASE` calls a bump. `revised` and `held_out` are new keys beside
#: them, and the headline counts the answers awaiting a verdict and those of
#: them the judge could not judge (P-1710). And the agreement reading on
#: `explain`'s `agreement` tally, with ADR 0067's second pull request (P-1713):
#: added keys only. They ship first in the release that writes 6, so they are
#: part of its base, not of `_ADDED`.
_REVIEWED_AT_6 = "ADR 0067 §1, §2, §4; OUTPUT_VERSION 6"
_AGREEMENT_AT_6 = "ADR 0067 §1 (c), (e), §5; the agreement reading"
_RUBRICS_AT_6 = "ADR 0067 §1 (d); a re-judge against the run it was made from"
_STABILITY_AT_6 = "ADR 0067 §3, §6, §1 (e); stability and the accepted contradiction"
_AT_6: tuple[_AddedKey, ...] = (
    *_shape_added(
        "reviewed",
        {
            "check": _STR_OR_NULL,
            "good": _k("boolean", "null"),
            "revised": _BOOL,
            "held_out": _BOOL,
        },
        _REVIEWED_AT_6,
    ),
    _AddedKey("compare", "awaiting", _INT, _REVIEWED_AT_6),
    _AddedKey("compare", "awaiting_unjudged", _INT, _REVIEWED_AT_6),
    _AddedKey("compare.full", "awaiting", _INT, _REVIEWED_AT_6),
    _AddedKey("compare.full", "awaiting_unjudged", _INT, _REVIEWED_AT_6),
    # The agreement reading, on `explain`'s `agreement` tally (ADR 0067 §1
    # (c), (e), §5, ADR 0012 §3's thirteenth amendment): added keys, and in
    # 6's base because no release has written 6 yet.
    _AddedKey(
        "fact.tally",
        "agreement",
        _k(_Obj("fact.tally.agreement"), optional=True),
        _AGREEMENT_AT_6,
    ),
    *_shape_added(
        "fact.tally.agreement",
        {
            "held_in": _INT,
            "held_out": _INT,
            "stability_measured": _BOOL,
            "checks": _k(_arr(_Obj("fact.tally.agreement.check"))),
            "composites": _k(_arr(_Obj("fact.tally.agreement.composite"))),
            "composites_held_out": _INT,
        },
        _AGREEMENT_AT_6,
    ),
    *_shape_added(
        "fact.tally.agreement.check",
        {
            "check": _STR,
            "assertion_id": _STR,
            "held_out": _BOOL,
            "blind": _k(_Obj("fact.tally.agreement.tally")),
            "after": _k(_Obj("fact.tally.agreement.tally")),
            "revised": _INT,
            "unjudged": _INT,
        },
        _AGREEMENT_AT_6,
    ),
    *_shape_added(
        "fact.tally.agreement.tally",
        {"agree": _INT, "passed_no": _INT, "failed_yes": _INT},
        _AGREEMENT_AT_6,
    ),
    *_shape_added(
        "fact.tally.agreement.composite",
        {
            "case_id": _STR,
            "composite": _STR,
            "composite_passed": _BOOL,
            "failed": _STRINGS,
        },
        _AGREEMENT_AT_6,
    ),
    # A re-judge against the run it was made from, on `explain`'s `rubrics`
    # tally (ADR 0067 §1 (d), ADR 0012 §3's fourteenth amendment): added keys,
    # in 6's base for the agreement's reason.
    _AddedKey(
        "fact.tally",
        "rubrics",
        _k(_Obj("fact.tally.rubrics"), optional=True),
        _RUBRICS_AT_6,
    ),
    *_shape_added(
        "fact.tally.rubrics",
        {
            "source": _STR,
            "source_held": _BOOL,
            "answers": _INT,
            "paired": _k(_arr(_Obj("fact.tally.rubrics.paired"))),
            "unpaired": _k(_arr(_Obj("fact.tally.rubrics.unpaired"))),
            "changes": _k(_arr(_Obj("fact.tally.rubrics.change"))),
            "held_out_changes": _INT,
        },
        _RUBRICS_AT_6,
    ),
    *_shape_added(
        "fact.tally.rubrics.paired",
        {
            "check": _STR,
            "check_type": _STR,
            "before_id": _STR,
            "after_id": _STR,
            "changed": _BOOL,
        },
        _RUBRICS_AT_6,
    ),
    *_shape_added(
        "fact.tally.rubrics.unpaired",
        {
            "check": _STR,
            "why": _STR,
            "before": _STR_OR_NULL,
            "after": _STR_OR_NULL,
        },
        _RUBRICS_AT_6,
    ),
    *_shape_added(
        "fact.tally.rubrics.change",
        {
            "case_id": _STR,
            "check": _STR,
            "before": _STR,
            "after": _STR,
            "toward": _k("boolean", "null"),
        },
        _RUBRICS_AT_6,
    ),
    # Stability on the agreement reading, the held-out cases named on
    # request, and the contradictions accepted at a promotion (ADR 0067 §3,
    # §6, §1 (e)): added keys, in 6's base for the agreement's reason.
    *_shape_added(
        "fact.tally.agreement",
        {
            "runs_read": _INT,
            "runs_unread": _INT,
            "unstable": _k(_arr(_Obj("fact.tally.agreement.unstable"))),
            "unstable_held_out": _INT,
            "held_out_disagreed": _INT,
            "held_out_disagreements": _k(
                _arr(_Obj("fact.tally.agreement.disagreement"))
            ),
        },
        _STABILITY_AT_6,
    ),
    _AddedKey("fact.tally.agreement.check", "unstable", _INT, _STABILITY_AT_6),
    _AddedKey("fact.tally.agreement.composite", "held_out", _BOOL, _STABILITY_AT_6),
    *_shape_added(
        "fact.tally.agreement.unstable",
        {
            "case_id": _STR,
            "check": _STR,
            "assertion_id": _STR,
            "held_out": _BOOL,
            "why": _STR,
        },
        _STABILITY_AT_6,
    ),
    *_shape_added(
        "fact.tally.agreement.disagreement",
        {"case_id": _STR, "check": _STR, "direction": _STR},
        _STABILITY_AT_6,
    ),
    _AddedKey(
        "compare.full",
        "accepted_contradictions",
        _k(_arr(_Obj("accepted_contradiction"))),
        _STABILITY_AT_6,
    ),
    _AddedKey(
        "run_document",
        "accepted_contradictions",
        _k(_arr(_Obj("accepted_contradiction"))),
        _STABILITY_AT_6,
    ),
    *_shape_added(
        "accepted_contradiction",
        {
            "case_id": _STR,
            "check": _STR,
            "direction": _STR,
            "agreement": _k(_Obj("accepted_contradiction.agreement")),
            "by": _STR,
            "at": _STR,
        },
        _STABILITY_AT_6,
    ),
    *_shape_added(
        "accepted_contradiction.agreement",
        {"against": _INT, "judgements": _INT},
        _STABILITY_AT_6,
    ),
)

#: `digline promote --check`, the second piece of L12, 2026-12-01.
_PROMOTE_CHECK = "promote --check, 2026-12-01"

#: ADR 0069's second pull request: a case's expectation that changed.
_EXPECTATION = "ADR 0069; an expectation per case, 2026-12-02"
_WHERE_ROOTS = "ADR 0070; where once per root digline.toml declares, 2026-12-02"
#: ADR 0072's first pull request: what a reference does not pass, at promote
#: --check, and an excluded case the suite still declares, at compare.
_NOT_PASSING = "ADR 0072; promoting a case that does not pass, 2026-12-03"
#: Its second: what the reference itself does not pass, at compare.
_REFERENCE_FAILING = "ADR 0072 §6; what the reference does not pass, 2026-12-03"

#: ADR 0073's second pull request: a series of runs and what it spent.
_SERIES = "ADR 0073 §3; the cost of a series of runs, 2026-12-03"

#: Every key added under `OUTPUT_VERSION = 6` after its `_BASE` was pinned, one
#: entry each, with the issue or ADR that added it, as `_ADDED` held them when
#: the bump to 7 folded them. Kept as written, like `_ADDED_UNDER_5`.
_ADDED_UNDER_6: tuple[_AddedKey, ...] = (
    # Which cases moved, and which way, in the two states about the cases:
    # absent in every other state. Added for a suite whose `where` said a
    # count of cases changed and named none, on a hand-written multi-turn
    # agent in Python.
    _AddedKey(
        "where",
        "cases_added",
        _k(_arr("string"), optional=True),
        "the cases a where state names, 2026-11-30",
    ),
    _AddedKey(
        "where",
        "cases_removed",
        _k(_arr("string"), optional=True),
        "the cases a where state names, 2026-11-30",
    ),
    # The newest run compared with the reference, in the two states that read
    # it, and the suites with runs where no suite was given and nothing was
    # recorded: absent in every other state. Added for a suite whose `where`
    # said *Nothing to do* over a run worse than its reference, and for a
    # project of cases written by hand told it had recorded nothing. (#1063)
    _AddedKey(
        "where",
        "compared_exit_code",
        _k("integer", optional=True),
        "where compares the newest run with the reference, 2026-12-01",
    ),
    _AddedKey(
        "where",
        "suites",
        _k(_arr(_Obj("where.suite")), optional=True),
        "where lists the suites with runs, 2026-12-01 (#1063)",
    ),
    *_shape_added(
        "where.suite",
        {
            "name": _STR,
            "runs": _INT,
            "run_key": _STR,
            "run_exit_code": _INT,
            "reference": _BOOL,
            "compared_exit_code": _k("integer", "null"),
        },
        "where lists the suites with runs, 2026-12-01 (#1063)",
    ),
    # `digline where --json` with no root named, where `digline.toml` declares
    # several and the command started inside none: a document of its own, the
    # file and, per root, the `where` document `--root` gives there.
    # (ADR 0070 §2)
    *_shape_added(
        "where_roots",
        {
            "output_version": _INT,
            "file": _STR,
            "roots": _k(_arr(_Obj("where_roots.root"))),
        },
        _WHERE_ROOTS,
    ),
    *_shape_added(
        "where_roots.root",
        {"path": _STR, "where": _k(_Obj("where"))},
        _WHERE_ROOTS,
    ),
    # `digline promote --check --json`, a document of its own: what a
    # promotion would write, or the refusal it would raise first, asked with
    # nothing written. Its keys but `would_write` are the ones a future
    # `promote --json` would carry, which has none today. `cases`, `checks`
    # are `null` where it would refuse, `run_config_hash` where the run could
    # not be read as this suite's, `refusal` where it would write.
    *_shape_added(
        "promote_check",
        {
            "output_version": _INT,
            "tenant": _STR,
            "suite": _STR,
            "run": _STR,
            "replacing": _STR,
            "cases": _k("integer", "null"),
            "checks": _k("integer", "null"),
            "config_hash": _STR,
            "run_config_hash": _STR_OR_NULL,
            "excluding": _STRINGS,
            "accepting_pins": _STRINGS,
            "accepting_contradictions": _STRINGS,
            "would_write": _BOOL,
            "refusal": _k(_Obj("promote_check.refusal"), "null"),
        },
        _PROMOTE_CHECK,
    ),
    *_shape_added(
        "promote_check.refusal",
        {"name": _STR, "message": _STR},
        _PROMOTE_CHECK,
    ),
    # A case's expectation that changed between the two sides, read from the
    # digests a check records and never from a value, and whether it could not
    # be read because one side is redacted: on the headline, on each row, and
    # the same on `diff`. Added for a hand-written multi-turn agent in Python
    # whose cases each expect something of their own. (ADR 0069 §2)
    *(
        _AddedKey(shape, key, kind, _EXPECTATION)
        for shape in ("compare", "compare.full", "diff", "diff.full")
        for key, kind in (
            ("expectations_changed", _INT),
            ("expectations_unread", _BOOL),
        )
    ),
    _AddedKey("delta", "expectation_changed", _BOOL, _EXPECTATION),
    _AddedKey("diff.check", "expectation_changed", _BOOL, _EXPECTATION),
    # The excluded cases a compared run carries, which the suite still
    # declares, named apart from the cases added. (ADR 0072 §3)
    _AddedKey("compare.full", "excluded_measured", _STRINGS, _NOT_PASSING),
    # What the reference a promotion would write does not pass: its cases
    # that measure the system, each with the checks that failed, and its
    # run-level checks; `null` where it would refuse. (ADR 0072 §2)
    _AddedKey(
        "promote_check",
        "failing",
        _k(_Obj("promote_check.failing"), "null"),
        _NOT_PASSING,
    ),
    *_shape_added(
        "promote_check.failing",
        {"cases": _k(_arr(_Obj("promote_check.failing.case"))), "run_level": _STRINGS},
        _NOT_PASSING,
    ),
    *_shape_added(
        "promote_check.failing.case",
        {"case_id": _STR, "checks": _STRINGS},
        _NOT_PASSING,
    ),
    # What the reference itself does not pass, counted on the headline and
    # named under `full` in `promote --check`'s shape, and the cases added
    # since it that this run fails. (ADR 0072 §6)
    *(
        _AddedKey(shape, key, _INT, _REFERENCE_FAILING)
        for shape in ("compare", "compare.full")
        for key in (
            "reference_failing_cases",
            "reference_failing_checks",
            "added_failing",
        )
    ),
    _AddedKey(
        "compare.full",
        "reference_failing",
        _k(_Obj("promote_check.failing")),
        _REFERENCE_FAILING,
    ),
    _AddedKey("compare.full", "added_failing_cases", _STRINGS, _REFERENCE_FAILING),
    # The series the run read names and what its runs spent, on
    # `where` and `explain`; `null` where it names none. (ADR 0073 §3)
    *(
        _AddedKey(shape, "series", _k(_Obj("series"), "null"), _SERIES)
        for shape in ("where", "explain")
    ),
    *_shape_added(
        "series",
        {
            "name": _STR,
            "runs": _INT,
            "usd": _NUM,
            "every_cost_known": _k("boolean", "null"),
            "unfinished_runs": _INT,
        },
        _SERIES,
    ),
)

#: What `OUTPUT_VERSION = 8` moved and added. 8 changes what `outcome` holds
#: on an aggregate's delta whose count moved: compared on the cases both runs
#: judged, it reads `regressed`, `improved` or `unchanged` where 7 read
#: `not_compared`, a change of what an existing key holds (ADR 0080 §4). And
#: it adds `common` beside it, on `compare`'s delta and on `explain`'s check,
#: `null` where nothing was recounted (ADR 0080 §1). Nothing was added under 7
#: after the release that wrote it, so the fold of `_ADDED` into `_BASE` moves
#: no key. `common` ships first in the release that writes 8, so it is
#: part of its base, not of `_ADDED`.
_COMMON_AT_8 = "ADR 0078 §4; the aggregate over the cases both runs judged"
_AT_8: tuple[_AddedKey, ...] = (
    _AddedKey("delta", "common", _k(_Obj("common"), "null"), _COMMON_AT_8),
    _AddedKey("fact.check", "common", _k(_Obj("common"), "null"), _COMMON_AT_8),
    *_shape_added(
        "common",
        {"cases": _INT, "score_now": _NUM, "score_before": _NUM},
        _COMMON_AT_8,
    ),
)

_TIMINGS_AT_8 = "ADR 0077 §5; the named timings a target reports"
_TIMINGS: tuple[_AddedKey, ...] = (
    # The run's summary and the reference's, by name, on both shapes of
    # `compare`; `null` where the run records no timings. (ADR 0077 §5)
    *(
        _AddedKey(shape, "timings", _k(_Obj("compare_timings"), "null"), _TIMINGS_AT_8)
        for shape in ("compare", "compare.full")
    ),
    *_shape_added(
        "compare_timings",
        {"reference_recorded": _BOOL, "lines": _k(_arr(_Obj("timing_line")))},
        _TIMINGS_AT_8,
    ),
    *_shape_added(
        "timing_line",
        {
            "name": _STR,
            "now": _k(_Obj("timing"), "null"),
            "before": _k(_Obj("timing"), "null"),
        },
        _TIMINGS_AT_8,
    ),
    *_shape_added(
        "timing",
        {"samples": _INT, "median_ms": _NUM, "max_ms": _NUM},
        _TIMINGS_AT_8,
    ),
    # And the run's own summary on `explain`, by name; `null` where the run
    # records none, or no run was passed.
    _AddedKey("explain", "timings", _k(_map(_Obj("timing")), "null"), _TIMINGS_AT_8),
)

_PARTIAL_AT_8 = "ADR 0076 §2; a partial measurement, the cases and samples chosen"
_PARTIAL: tuple[_AddedKey, ...] = (
    # On what `run` wrote and on each row `list` gives: `null` for a run of
    # the suite. (ADR 0076 §2, ADR 0080 §1)
    _AddedKey("run", "partial", _k(_Obj("partial"), "null"), _PARTIAL_AT_8),
    _AddedKey("runs.row", "partial", _k(_Obj("partial"), "null"), _PARTIAL_AT_8),
    *_shape_added(
        "partial",
        {
            "cases": _STRINGS,
            "samples": _INT,
            "suite_samples": _INT,
            "suite_config_hash": _STR,
        },
        _PARTIAL_AT_8,
    ),
)

#: Each case's target time on the surfaces, from the recorded answers.
_CASE_TIME = "the target's time for each case, from its recorded answers"

#: ADR 0086: a reference checked without its run, `digline reference --json`.
_REFERENCE = "ADR 0086; a reference checked without its run, 2026-12-12"

#: ADR 0087: the plan of `run --check --json`, and a run that stopped unwritten.
_RUN_CHECK = "ADR 0087 §4; the plan run --check says, 2026-12-14"
_RUN_STOPPED = "ADR 0087 §5; a run that stopped before it was written, 2026-12-14"

_ABSENT = "ADR 0049 §3, ADR 0076; a declared case the run does not carry, P-1915"
#: ADR 0090: what a check's noise floor says about its own false alarms.
_FALSE_WORSE = "ADR 0090; a check's noise floor and its own false alarms, 2026-12-16"
_SPREADS = "ADR 0090, as noted 2026-12-17; the run's spread beside the reference's"
#: ADR 0012 §2, as amended 2026-12-17: an exit 1 never without its cause.
_EXIT_ONE = "ADR 0012 §2, as amended 2026-12-17; the causes of an exit 1"
#: ADR 0091 §5: a rule that applied in the reference and to no step here.
_STOPPED = "ADR 0091 §5; a rule that stopped applying, 2026-12-18"
#: Every key added under `OUTPUT_VERSION = 8` after its base was pinned, one
#: entry each, with the issue or ADR that added it, as `_ADDED` held them when
#: the bump to 9 folded them. Kept as written, like `_ADDED_UNDER_6`.
_ADDED_UNDER_8: tuple[_AddedKey, ...] = (
    # Each case's target time, from the run's recorded answers: the median and
    # the worst of their `latency_ms`, `null` for a case that recorded none.
    # On `explain`, `null` as a whole where no run was passed; on `run`,
    # absent under projection and where the caller passes no run, because a
    # time rides the recorded answers and a projection carries none.
    _AddedKey(
        "explain", "case_latency", _k(_arr(_Obj("case_latency")), "null"), _CASE_TIME
    ),
    _AddedKey(
        "run",
        "case_latency",
        _k(_arr(_Obj("case_latency")), optional=True),
        _CASE_TIME,
    ),
    *_shape_added(
        "case_latency",
        {"case_id": _STR, "target": _k(_Obj("timing"), "null")},
        _CASE_TIME,
    ),
    # `digline reference --json`, a new command's document, so no bump
    # (ADR 0012 §8): the reference in force held against the suite in force
    # from its document alone. `not_asked` is never empty, which is why the
    # key at the top is `every_asked_holds` and not `holds`. (ADR 0086)
    *_shape_added(
        "reference",
        {
            "output_version": _INT,
            "tenant": _STR,
            "suite": _STR,
            "reference": _STR,
            "projected": _BOOL,
            "every_asked_holds": _BOOL,
            "asked": _k(_arr(_Obj("reference.asked"))),
            "not_asked": _k(_arr(_Obj("reference.unasked"))),
            "not_applicable": _k(_arr(_Obj("reference.unasked"))),
        },
        _REFERENCE,
    ),
    *_shape_added(
        "reference.asked",
        {"condition": _STR, "holds": _BOOL, "message": _STR},
        _REFERENCE,
    ),
    *_shape_added(
        "reference.unasked",
        {"condition": _STR, "why": _STR},
        _REFERENCE,
    ),
    # The committed reference of a suite with no run in this store, in
    # `where`'s `reference_only` alone: absent in every other state. Added for
    # a fresh clone told it had recorded nothing and never run, over a
    # reference it had committed. (#1175)
    _AddedKey(
        "where",
        "reference",
        _k(_Obj("where.reference"), optional=True),
        "where names a reference with no run under it, 2026-12-12 (#1175)",
    ),
    *_shape_added(
        "where.reference",
        {"key": _STR, "promoted_at": _STR_OR_NULL},
        "where names a reference with no run under it, 2026-12-12 (#1175)",
    ),
    # `digline run --check --json`, which `run` refused until then: the plan,
    # with nothing called and nothing written. A document of its own on a
    # mode of an existing command whose `--json` was refused, as `promote
    # --check --json` was on 2026-12-01, so no bump. (ADR 0087 §4)
    *_shape_added(
        "run_check",
        {
            "output_version": _INT,
            "tenant": _STR,
            "suite": _STR,
            "cases": _INT,
            "samples": _INT,
            "target_calls": _INT,
            "reused": _INT,
            "calibration_calls": _INT,
            "reviewed_calls": _INT,
            "judge_calls_at_least": _BOOL,
            "sentence": _STR,
            "partial": _k(_Obj("partial"), "null"),
            "max_cost": _NUM_OR_NULL,
            "estimate": _k(_Obj("run_check.estimate"), "null"),
            "no_estimate": _STR_OR_NULL,
        },
        _RUN_CHECK,
    ),
    *_shape_added(
        "run_check.estimate",
        {
            "from_run": _STR,
            "usd": _NUM,
            "every_cost_known": _k("boolean", "null"),
            "same_config": _BOOL,
        },
        _RUN_CHECK,
    ),
    # The cases the suite declares and the run does not carry, on
    # `compare`'s headline: an added key, so `OUTPUT_VERSION` stays 8, as
    # `awaiting` was added beside it. (Ruled 2026-12-16, P-1915)
    # Why the import was not read: a suite not named, or one named that
    # declares no capture source, which `record status --suite` refused
    # before. An added key, so `OUTPUT_VERSION` stays 8. (P-1918)
    _AddedKey(
        "record_status.suite",
        "import_not_read",
        _STR_OR_NULL,
        "P-1918; a suite with no capture source answers instead of refusing",
    ),
    _AddedKey("compare", "absent_cases", _STRINGS, _ABSENT),
    _AddedKey("compare.full", "absent_cases", _STRINGS, _ABSENT),
    _AddedKey("fact.tally", "absent_cases", _k(_arr("string"), optional=True), _ABSENT),
    # `digline run --json` for a run that stopped before it was written,
    # where it printed nothing: why, and the journal left. A document of its
    # own where stdout was empty, by the same rule, so no bump. (ADR 0087 §5)
    *_shape_added(
        "run_stopped",
        {
            "output_version": _INT,
            "tenant": _STR,
            "suite": _STR,
            "run": _STR,
            "reason": _STR,
            "journal": _STR_OR_NULL,
            "cases_journalled": _k("integer", "null"),
            "spent_usd": _NUM_OR_NULL,
            "ceiling_usd": _NUM_OR_NULL,
            "series": _STR_OR_NULL,
            "refusal": _STR_OR_NULL,
        },
        _RUN_STOPPED,
    ),
    # What a check's noise floor says about its own false alarms, flat on a
    # comparison's row and on `explain`'s check like the `noise_*` keys beside
    # them: the rate at which it is reported worse when nothing changed, the
    # degrees of freedom of the t it is a tail of, whether it is an upper bound
    # (a tolerance wider than the floor) and whether the reference's samples
    # came from a replay (the true rate higher), the smallest drop the rule
    # reports with the term that set it and the nearer threshold, and why none
    # of it is said. Added keys, so `OUTPUT_VERSION` stays 8. (ADR 0090)
    *(
        _AddedKey(shape, key, spec, _FALSE_WORSE)
        for shape in ("delta", "fact.check")
        for key, spec in (
            ("noise_false_worse", _NUM_OR_NULL),
            ("noise_degrees_of_freedom", _k("integer", "null")),
            ("noise_false_worse_bound", _BOOL),
            ("noise_replayed", _BOOL),
            ("smallest_reported_drop", _NUM_OR_NULL),
            ("smallest_reported_drop_from", _STR_OR_NULL),
            ("smallest_reported_drop_flips_at", _NUM_OR_NULL),
            ("false_worse_reason", _STR_OR_NULL),
        )
    ),
    # The run's expected count of checks reported worse when nothing
    # changed, the sum of the stated rates, on `compare` in every shape and on
    # `explain`, `null` there where the reading is not a comparison.
    # (ADR 0090, decision d)
    _AddedKey(
        "compare",
        "expected_false_worse",
        _k(_Obj("expected_false_worse")),
        _FALSE_WORSE,
    ),
    _AddedKey(
        "compare.full",
        "expected_false_worse",
        _k(_Obj("expected_false_worse")),
        _FALSE_WORSE,
    ),
    _AddedKey(
        "explain",
        "expected_false_worse",
        _k(_Obj("expected_false_worse"), "null"),
        _FALSE_WORSE,
    ),
    *_shape_added(
        "expected_false_worse",
        {"count": _NUM, "of": _INT, "bounded": _INT, "replayed": _BOOL},
        _FALSE_WORSE,
    ),
    # The standard deviation of the reference's judged samples and of the
    # run's, on the rows that state a rate, and whether the run as a whole was
    # noisier: the stated figure is then too low.
    # Added keys, so `OUTPUT_VERSION` stays 8. (ADR 0090, as noted 2026-12-17)
    *(
        _AddedKey(shape, key, _NUM_OR_NULL, _SPREADS)
        for shape in ("delta", "fact.check")
        for key in ("false_worse_reference_sd", "false_worse_run_sd")
    ),
    _AddedKey(
        "expected_false_worse",
        "run_noise",
        _k(_Obj("expected_false_worse.run_noise")),
        _SPREADS,
    ),
    *_shape_added(
        "expected_false_worse.run_noise",
        {
            "state": _STR,
            "reason": _STR_OR_NULL,
            "cases": _INT,
            "varied_only_in_run": _INT,
            "varied_only_in_reference": _INT,
            "unequal_samples": _INT,
        },
        _SPREADS,
    ),
    # Every cause of exit 1 that holds, each named as the key beside it on
    # `compare`, as `unjudged_causes` names those of 2: wherever a document
    # carries a code that can be 1. Optional on `explain`, whose builder a
    # published `digline-mcp` calls without it. `null` on a register line
    # that exits 1 and recorded no cause. Added keys, so `OUTPUT_VERSION`
    # stays 8.
    _AddedKey("compare", "exit_one_causes", _STRINGS, _EXIT_ONE),
    _AddedKey("compare.full", "exit_one_causes", _STRINGS, _EXIT_ONE),
    _AddedKey(
        "explain", "exit_one_causes", _k(_arr("string"), optional=True), _EXIT_ONE
    ),
    _AddedKey(
        "register_entry",
        "exit_one_causes",
        _k(_arr("string"), "null"),
        _EXIT_ONE,
    ),
    _AddedKey("where", "run_exit_one_causes", _STRINGS, _EXIT_ONE),
    _AddedKey(
        "where",
        "compared_exit_one_causes",
        _k(_arr("string"), optional=True),
        _EXIT_ONE,
    ),
    _AddedKey("where.suite", "run_exit_one_causes", _STRINGS, _EXIT_ONE),
    _AddedKey("where.suite", "compared_exit_one_causes", _STRINGS, _EXIT_ONE),
    # An `EachStep`'s rule that applied in the reference and to no step in the
    # run: on each row, and counted on the headline, which is all a reader
    # without `full` is given. Added keys, so `OUTPUT_VERSION` stays 8.
    _AddedKey("delta", "stopped_applying", _BOOL, _STOPPED),
    _AddedKey("compare", "rules_stopped_applying", _INT, _STOPPED),
    _AddedKey("compare.full", "rules_stopped_applying", _INT, _STOPPED),
)

#: What `OUTPUT_VERSION = 9` added, with a third outcome: what it moved is
#: meaning, and is in the record above.
_NOT_APPLICABLE = "ADR 0092 §8; a check that does not apply, 2026-12-19"
_REPORTED = "ADR 0084 §3, §4; who reported a configuration, 2026-12-20"
_ANOTHER_SUITE = "ADR 0083 §4, §9; a re-judge of another suite's run, 2026-12-20"
_REVIEWED_ROUND = "ADR 0067 §1 (d); a round on the reviewed answers, 2026-12-20"
_GIVEN_BEFORE = "ADR 0089 §3; a target that replays captured answers, 2026-12-20"
_DURATION = "ADR 0088 §7; the judges' time and a run's duration, 2026-12-20"
_UNFINISHED_SPEND = "ADR 0085 §3; a series counts an unfinished run, 2026-12-20"
_PROPOSAL_MEASURED = "ADR 0081 §10; a proposal's checks measured, 2026-12-20"
_STR_OPTIONAL = _k("string", optional=True)
_AT_9: tuple[_AddedKey, ...] = (
    _AddedKey("delta", "started_applying", _BOOL, _NOT_APPLICABLE),
    _AddedKey("compare", "rules_started_applying", _INT, _NOT_APPLICABLE),
    _AddedKey("compare.full", "rules_started_applying", _INT, _NOT_APPLICABLE),
    _AddedKey("fact.tally.agreement.check", "not_applicable", _INT, _NOT_APPLICABLE),
    _AddedKey("diff.counts", "not_applicable", _INT, _NOT_APPLICABLE),
    # Who reported a configuration, and which keys of one the application
    # reported the suite had declared: null is *not recorded*.
    _AddedKey("system_config", "reported", _STR_OR_NULL, _REPORTED),
    _AddedKey("system_config", "reviewed", _STRINGS_OR_NULL, _REPORTED),
    _AddedKey("log.sighting", "reviewed", _STRINGS_OR_NULL, _REPORTED),
    _AddedKey("log.span", "reviewed", _STRINGS_OR_NULL, _REPORTED),
    # Which suite a re-judge's `rejudged_from`, or a replay's `source`, is of.
    _AddedKey(
        "run_document",
        "rejudged_from_suite",
        _k(_Obj("source_suite"), optional=True),
        _ANOTHER_SUITE,
    ),
    *_shape_added(
        "source_suite", {"suite": _STR, "verified": _STRINGS}, _ANOTHER_SUITE
    ),
    _AddedKey("compare", "rejudged_from_suite", _STR_OPTIONAL, _ANOTHER_SUITE),
    _AddedKey("compare.full", "rejudged_from_suite", _STR_OPTIONAL, _ANOTHER_SUITE),
    _AddedKey("log.replay", "source_suite", _STR_OR_NULL, _ANOTHER_SUITE),
    # What a re-judge narrowed itself to, and what a target declared of its
    # answers: digline's words, absent where there is nothing to say.
    _AddedKey("run_document", "rejudged_only", _STR_OPTIONAL, _REVIEWED_ROUND),
    _AddedKey("run_document", "answers", _STR_OPTIONAL, _GIVEN_BEFORE),
    _AddedKey("run", "answers", _STR_OPTIONAL, _GIVEN_BEFORE),
    _AddedKey("compare", "answers", _STR_OPTIONAL, _GIVEN_BEFORE),
    _AddedKey("compare.full", "answers", _STR_OPTIONAL, _GIVEN_BEFORE),
    _AddedKey("explain", "answers", _STR_OPTIONAL, _GIVEN_BEFORE),
    # How long a run took by phase, and each case's judges: null is *not
    # recorded*, and a `judges` with `samples` 0 is a case that called none.
    _AddedKey("explain", "duration", _k(_Obj("duration"), "null"), _DURATION),
    _AddedKey("explain", "judge_time", _k(_arr(_Obj("judge_time")), "null"), _DURATION),
    _AddedKey("explain", "resumed_at", _STRINGS_OR_NULL, _DURATION),
    *(
        _AddedKey(shape, key, _k(_Obj(sides), optional=True), _DURATION)
        for shape in ("compare", "compare.full")
        for key, sides in (
            ("duration", "duration_sides"),
            ("judge_time", "judge_time_sides"),
        )
    ),
    *_shape_added(
        "duration",
        {
            "wall_ms": _NUM,
            "target_ms": _NUM,
            "judges_ms": _k("number", "null"),
            "legs": _INT,
            "legs_timed": _INT,
            "left_out": _INT,
        },
        _DURATION,
    ),
    *_shape_added(
        "duration_sides",
        {
            "now": _k(_Obj("duration"), "null"),
            "before": _k(_Obj("duration"), "null"),
        },
        _DURATION,
    ),
    *_shape_added(
        "judge_time",
        {"case_id": _STR, "judges": _k(_Obj("judges_time"), "null")},
        _DURATION,
    ),
    *_shape_added(
        "judge_time_sides",
        {
            "now": _k(_arr(_Obj("judge_time"))),
            "before": _k(_arr(_Obj("judge_time"))),
        },
        _DURATION,
    ),
    *_shape_added(
        "judges_time",
        {
            "samples": _INT,
            "median_ms": _k("number", "null"),
            "max_ms": _k("number", "null"),
        },
        _DURATION,
    ),
    # What a run that did not finish puts in its series' sum.
    _AddedKey("series", "unfinished_counted", _INT, _UNFINISHED_SPEND),
    _AddedKey("series", "unfinished_unread", _INT, _UNFINISHED_SPEND),
    # That a partial measurement asked a proposal's checks: digests, and absent
    # where it asked the suite's.
    _AddedKey(
        "partial",
        "proposal",
        _k(_Obj("proposal_measured"), optional=True),
        _PROPOSAL_MEASURED,
    ),
    *_shape_added(
        "proposal_measured", {"digest": _STR, "checks": _STRINGS}, _PROPOSAL_MEASURED
    ),
)

#: The shape of every document under `OUTPUT_VERSION = 9`: 5's base, and what
#: each version since moved and added. 7 moved meaning and one word `Outcome`
#: owns, so it adds no table here, and nothing was added under it. **It does
#: not move** under `OUTPUT_VERSION = 9` once a release has written 9: an added
#: key then goes in `_ADDED`, and anything else is a bump.
_BASE: Mapping[str, Mapping[str, _Key]] = _derive(
    _BASE_AT_5,
    (
        *_ADDED_UNDER_5,
        *_AT_6,
        *_ADDED_UNDER_6,
        *_AT_8,
        *_TIMINGS,
        *_PARTIAL,
        *_ADDED_UNDER_8,
        *_AT_9,
    ),
)

#: Every key added under `OUTPUT_VERSION = 9` since its `_BASE` was pinned, one
#: entry each, with the issue or ADR that added it. Appended to, never edited:
#: changing an entry's types is a change a consumer can see, and the rule for
#: that is a bump. Empty until a release has written 9
#: (`test_a_bump_since_the_last_release_leaves_added_empty`).
_ADDED: tuple[_AddedKey, ...] = ()

#: The contract as it stands: `_BASE` with every `_ADDED` entry in it. Derived,
#: so the two parts above are the only places a key is written.
_SHAPES: Mapping[str, Mapping[str, _Key]] = _derive(_BASE, _ADDED, _ADDED_WORDS)


def _spell(value: _Type) -> str:
    match value:
        case str():
            return value
        case _Obj(shape):
            return f"<{shape}>"
        case _Arr(of):
            return f"[{_spell_all(of)}]"
        case _Map(of, keys):
            vocabulary = "" if keys is None else "|".join(sorted(keys))
            return f"map<{vocabulary}>[{_spell_all(of)}]"
        case _OneOf(shapes):
            return "one of(" + "|".join(f"<{s}>" for s in shapes) + ")"


def _spell_all(types: frozenset[_Type]) -> str:
    return "|".join(sorted(_spell(t) for t in types))


def _lines(shapes: Mapping[str, Mapping[str, _Key]]) -> list[str]:
    """The table as one line per key, in a fixed order: what the digest is taken
    over, and what a failure prints, so the two read the same."""
    return [
        f"{name}.{key}{'?' if spec.optional else ''}: {_spell_all(spec.types)}"
        for name in sorted(shapes)
        for key, spec in sorted(shapes[name].items())
    ]


# Read by `tests/test_wire_keys.py`, and by nothing in this package: the digest
# is a check on the table, not something a builder needs.
def _digest(shapes: Mapping[str, Mapping[str, _Key]]) -> str:  # pyright: ignore[reportUnusedFunction]
    text = "\n".join(_lines(shapes))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


#: The `OUTPUT_VERSION` `_BASE` belongs to, and `_BASE`'s digest. A test holds
#: both: a `_BASE` that moved under the same version is a rename, a removal or
#: a type change that did not bump.
_BASE_DIGEST: tuple[int, str] = (
    9,
    "5980bdb79fb9cfc31fb1dd2a6efdd4ce2d10a0b87813eb0ff0bd12c6aa61b338",
)
