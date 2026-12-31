# Releasing

One workflow, `.github/workflows/publish.yml`, fires on a tag. What follows is
the part that is not in the file, plus the things that have already gone wrong
once.

## Choosing the version

Before 1.0, the **minor** number moves when something a user relies on stops
working as it did: a public name removed or renamed, in any package, as the
three levels below read *a public name*, a CLI subcommand or option
removed or changed in meaning, an exit code changed, or a schema change that
needs `migrate` or a re-promote. 0.12.0 was a minor for this reason.

**From 1.0.0, a minor does not break a public Python signature.** *Ruled
2026-10-29, for 1.0.0.* A public name, read in the three levels below, is not
removed or renamed in a minor, and a function, method or class it names does
not lose a parameter, rename one, or gain a required one. Such a change waits
for the next major. So from 1.0.0 the first item of the list above, *a public
name removed or renamed*, moves the **major**, and the rest of the list still
moves the minor.

**What the promise does not cover is what makes it keepable.** Two contracts
have versions of their own, and they keep moving in a minor as they did before
1.0: what a program reads, the `--json` output and every MCP response, says its
shape in `OUTPUT_VERSION`; and the stored document says its shape in
`SCHEMA_VERSION`, with `digline migrate` as the way through. A minor that moves
either says so in that number, and breaks no Python signature by doing it.

**Nor does it cover the CLI, by choice and not by omission.** The promise is
about the Python API. The command line's surface, its subcommands, its options
and its exit codes, may still change in a minor, and the list above that says
so stays true. The reason is the work on a first use, which may touch the words
of the commands and what `run`'s exit means: promising that surface now would
shut out a change we want to be able to make. Whoever ties a script to an exit
code or to a subcommand's name should know it.

**The plugins' caps depend on this sentence.** From 1.0.0 each plugin declares
`digline<2`: every minor of 1.x installs under the cap, which is safe only
because a minor does not change a signature the plugin calls.

**The rule holds for each package, not only for digline.** A package's version
moves by what its own users rely on. For `pytest-digline` that includes the
nodeids of its rows, which `-k`, `--deselect`, `--lf` and a CI configuration
name, and the exit status a session ends with. A change that makes one of
these stop working as it did moves the package's minor before 1.0, whatever
digline's own number does. *Added 2026-10-14.* The examples above are all
digline's, and a package's version had been chosen from them by analogy twice:
`pytest-digline` 0.2.0, and the nodeid change for a suite named as
`file.py:attribute`. Without this sentence the second could not be decided.

The **patch** number is for everything that leaves existing suites, scripts and
stored documents working unchanged: fixes, documentation, CI, and additions — a
new public name, subcommand or option — as 0.10.1, 0.12.1 and 0.13.3 did.

**The enumeration governs, and the opening sentence summarises it.** *Ruled
2026-10-26.* *Something a user relies on stops working as it did* names what
the list after it names, and does not add a case of its own: a minor is a
public name removed or renamed, a CLI subcommand or option removed or changed
in meaning, an exit code changed, a schema change that needs `migrate` or a
re-promote, or a bump of `OUTPUT_VERSION`. A change to what a report or a
sentence **says**, touching none of these, is a patch. Two instances, both
merged on 2026-10-26 and ruled patches: #738, a custom aggregate's `_graded`
refusing an empty denominator as `_ratio` does, and #740, a rise over a moved
denominator withdrawn from the improvements.

**A bump of `OUTPUT_VERSION` is a minor.** *Ruled 2026-10-25 (#669).* It is not
added to the minor's list by analogy: it is derived from the patch's rule. The
patch is for what leaves existing scripts working unchanged, and
`OUTPUT_VERSION` exists to tell a script that something it reads has changed
what it means. A release that bumps it has, by construction, not left them
unchanged.

**The rule of 2026-10-12 covers any value, not only a number.** *Extended
2026-10-25 (#669).* A value whose meaning changes while its key and its type
stay the same is a bump of `OUTPUT_VERSION`: a number, a count or a boolean.
`within_noise` is the case that showed it: in 0.33.0 the boolean went from
*covered by the interval the samples spanned* to *covered by the declared
floor*, and a consumer branches on it. A word in a vocabulary is still outside
the rule, as `docs/api.md` says. The rule lives in `src/digline/wire/contract.py`
and is extended there too.

Check it by diffing the public names, the CLI, `SCHEMA_VERSION` and
`OUTPUT_VERSION` between the last tag and `main`, not from memory. The public names are the three levels
below.

**Since 2026-10-25, a public name is read in three levels.** Ruled that day.
The rule above says *a public name*, and the repository answered two ways:
`docs/api.md` says *"anything not listed here is internal and may change"*, and
*New public surface*, below, counts *"the names in an `__all__`"*.
`digline.host.__all__` held 52 names that day and `docs/api.md` listed 13.
**The levels are read in order, and the first that answers wins**, because the
first two overlap: `FileResultStore` is listed in `docs/api.md` and imported by
a plugin, and it is the first level's. **None of the three has a perimeter of
packages.** The first has `docs/api.md`'s, the second has the cap's, and the
third is the rest. *On 2026-10-25, `docs/api.md` documented seven packages.*
1. **A name `docs/api.md` lists**, in whatever package. Removing or renaming it
   moved the minor before 1.0, and moves the major from 1.0.0 (the promise
   above). The list decides and not the package. Two precedents read
   it, and they contradict each other. 0.25.1 applied the list, removing
   `digline.store.utc_now_iso` in a patch: *"It was never in the public API
   (`docs/api.md` lists `utc_now_iso` under `digline.host` only)"*. 0.21.2
   applied the package, removing `FileResultStore.key_for` in a patch: *"The
   removal is a patch under this project's own rule — `digline.store` is not one
   of the four modules whose public names make a minor"*. The levels govern,
   and 0.21.2 is not a precedent to follow but the evidence that the reading by
   package was wrong: its own entry says *"One such caller was already
   published: `digline-mcp` 0.4.1, which this release breaks"*.
2. **A name `docs/api.md` does not list, and a plugin uses**: a name it
   imports, or a method or an attribute it calls on something digline gives
   it. Removing or renaming it is the same break as the first level's: the
   minor before 1.0, the major from 1.0.0. Calls are in because of
   `FileResultStore.key_for` in 0.21.2: not listed, not an import, and it broke
   `digline-mcp` 0.4.1, which called `store.key_for(baseline)`. The reason is the
   cap. **Whatever is inside a plugin's cap installs under that plugin**,
   whatever module holds the name, so a release inside the cap that renamed
   what the plugin uses would break it on the user's machine with nothing here
   red. Before 1.0 each plugin declared `digline<X.Y`, the next minor, and only
   a patch was inside it. From 1.0.0 each declares `digline<2`, and every minor
   and patch of 1.x is inside it: so renaming a name a plugin uses does **not**
   move the minor, because a minor may not do it at all. It moves the major,
   the one release outside the cap. **No test enforces the consequence on the
   version**, as
   with the rule of 2026-10-12 on a number that changes meaning
   (`src/digline/wire/contract.py`), so review applies it. Which mechanism
   covers which half:
   - **the imports**: `INTRODUCED` in `tests/test_plugin_floors.py` dates them,
     and `test_every_dated_name_is_in_the_all_of_the_module_it_comes_from`
     keeps that list aligned, failing when a dated name a plugin imports
     leaves the `__all__` of the module it comes from. It holds the list, not
     the version;
   - **the calls**: there is no list. What would catch a broken call before
     publication is `.github/plugins_against_core.py`, in `publish.yml`'s
     `testpypi` job on a `v*` tag, before the `pypi` job starts. It installs
     the core TestPyPI serves beside the newest version PyPI serves of each
     plugin whose range admits it, and tries each the way its users do: every
     `digline-mcp` tool once, `run` included, a `pytest-digline` session with
     and without `--digline-run`, and each provider built through the core. A
     call broken on a path that reaches is red, and `pypi` does not start. A
     call on a path it does not reach is caught by nothing, and review applies
     the rule.
     *Added 2026-11-14 (P-1683).* The same check runs on every pull request,
     in `ci.yml`'s job *The core this pull request builds, against every
     plugin PyPI serves*, with the core taken from the wheel the job builds
     (`CORE_FROM=dist`). It is read, not required, because it reads PyPI.
3. **Any other name in an `__all__`**: internal, as `docs/api.md` says of what
   it does not list, and it may change in a patch. `digline.store.utc_now_iso`,
   removed in 0.25.1, is this level and was right to be a patch: `docs/api.md`
   never listed it under `digline.store`, and no plugin imported it.

**Then read both tables the pull requests left for this cut, before writing the
number.** *Owed to the next version*, below, holds what each package's number
must reflect, row by row; *Owed at the cut*, below, holds the plugin floors this
release must raise. They are two tables because they are read by different
things: the floors table is parsed by `tests/test_plugin_floors.py`, and a row
of another kind would be read as a floor. They carry obligations to the same
cut, so this step names both: a cut that reads one and not the other ships with
the other's rows still in it.

**Open, not ruled: whether the criterion measures only what breaks.** Raised
on 2026-10-01, cutting 0.25.2. Its heading had been opened as the next
minor, `— unreleased`, with no reason recorded. The diff against `v0.25.1`
showed:
- no schema change and no CLI change;
- no public name removed, and three added;
- two new refusals, each on input that public digline could not produce
  before.

The rule above made it a patch, and it shipped as one. The question it left is
about the rule itself. **The rule measures only whether something stops
working, and `project_served` opens a capability that was refused before**:
projecting a run nobody promoted, which ADR 0034 §2 refused until ADR 0038
narrowed it. Whether a capability opened that way should move the minor is not
decided here. It is to be ruled on its own, away from a release, and not while
cutting one.

## Two rituals, and mapping one of them is how you get surprised

**A schema bump is two rituals, not one.** Moving `SCHEMA_VERSION` obliges the
schema ritual — the `_STEPS` entry, the committed baselines migrated, the caps
raised, the tests that name the schema by number. But a schema that has moved
belongs to no release, so it also obliges a **version** bump, and that is a
second ritual with a different set of files: `CHANGELOG.md`, the claims `LIVE`
pins, `docker/README.md`'s tags *and* its minor tag, and the previous release's
version literals moved into `RECORDED` because they have become history.

Paid for on schema 16. The schema ritual was mapped carefully and executed in
one coordinated edit; the run that followed it cleared all 31 schema reds and
produced **five new ones**, every one of them from the version half. Nothing had
gone wrong — the mapping had covered one ritual and been called done.

So when a change moves `SCHEMA_VERSION`, budget both, and read the version half
below rather than assuming the schema half was the work. Four traps inside it,
none of which a substitution will find:

- **`docker/README.md` names the version five times and the *minor* tag once.**
  A script that moves the row `LIVE` pins moves one of six.
- **Head the entry `— unreleased`, and do not date it until the release commit.**
  This is the one that is easy to get backwards, and getting it backwards breaks
  two things at once. `## 0.19.0 — 2026-09-23` on a version PyPI does not serve
  is a false claim in a public file — and it also **switches off the window
  machinery above**: `tools/image_pins.py` substitutes a served version only for
  a pin whose version the changelog declares `— unreleased`, so a dated heading
  sends the real pin to the index wait and the image job fails for a reason that
  looks like a defect. `a72a8c0` is the shape to copy: the feature commit writes
  `— unreleased`, and the release commit dates it.
- **`tools/home_capture.py --check` keys off the newest *dated* entry**, not off
  `pyproject.toml` and not off the unreleased heading. So inside the window it
  stays green with a capture from the **previous** release, and re-generating it
  early makes it red the other way — captured with the new version, newest dated
  still the old one. Leave it alone until the release commit dates the heading.

  **One rule, two opposite answers, both correct** — worth stating because the
  history shows it twice in one day and the first will read as a mistake. On
  2026-09-23 the capture was regenerated, then **reverted** to the previous
  release's, then regenerated again. Nothing changed its mind: the file must
  match the newest *dated* entry, and what moved was the heading. While 0.19.0
  said `— unreleased` the 0.18.0 capture was the correct one; the release commit
  dated the heading, and at that moment the 0.19.0 capture became correct. A
  revert that looks like an undo is the same rule reading a different tree.

- **The previous release's literals become unaccounted the moment the number
  moves.** They are evidence — build logs, digests, "since 0.X.0" — and they
  must go into `RECORDED` with a reason, never be rewritten: a release whose
  evidence moved is a release nobody looked at. `RECORDED` is one dict, so add
  to the file's **existing** key rather than writing a second one. Python keeps
  the last duplicate key and discards the other in silence, and `ruff` does not
  flag it (checked: `F601`, `F602`, `F811`, `B035` all pass over it).

**So read this list as what has been met, not as what there is.** It has been
extended three times by things it was written about — the duplicate `RECORDED`
key, the home capture, and the dated heading that broke the image build — and a
list of traps assembled by walking into them is complete only up to the last
walk. Budget a pass of *run the gates, fix, run again* after the ritual you
mapped, and treat a new red there as ordinary rather than as evidence something
went wrong. **Every one of the four was there to be found by reading this file**:
the one that cost the most was the dated heading, written by somebody who had
read the gates section and the push order and not the changelog step. Read the
step you are about to perform, not the step that failed last time.

## Before the tag: moving the number

`version` in `pyproject.toml` is one line and **four edits**, plus a fifth on a
major. Nothing here is
optional and nothing is subtle; what it is, is unwritten — until 0.15.2 this
section did not exist, and the six red tests below were the only instructions
anybody got. They are good instructions. They are also a quarter of an hour
spent rediscovering them, every time, by somebody who has done it before.

Do them in this order, from the repository root:

```sh
# 1. The number itself, then the environment that reports it.
#    Without the sync, `test_dunder_version_is_the_installed_version` fails on
#    an editable install still naming the release before this one.
uv sync --all-packages

# 2. The claims written by hand: the seven files LIVE pins, and the plugin's
#    copy of the skill, which test_claude_plugin.py holds byte for byte to
#    .claude/skills/operating-digline/SKILL.md. List every occurrence of the
#    old version in these eight files first, and read each line whole: most
#    are live claims about what is released, and not all of them are (below).
#    On a minor, docker/README.md's `<major>.<minor>` tag row moves too, and no
#    substitution reaches it: edit that row by hand.
grep -n -F '<old>' README.md docker/Dockerfile docker/README.md \
    plugins/digline/.claude-plugin/plugin.json .claude-plugin/marketplace.json \
    AGENTS.md .claude/skills/operating-digline/SKILL.md \
    plugins/digline/skills/operating-digline/SKILL.md
```

`tests/test_versions.py::LIVE` names seven and what it reads in each:
`README.md`'s `## Status` line, `docker/Dockerfile`'s `ARG DIGLINE_VERSION`,
the tag table in `docker/README.md`, the Claude Code plugin's `version`
beside the `ref` its marketplace installs it from, and the release the
playbook's rules describe in `AGENTS.md` and in
`.claude/skills/operating-digline/SKILL.md`, whose copy in the plugin
`test_claude_plugin.py` holds byte for byte. The ref names a tag this
release has not pushed yet, so between the merge and the tag an install fails;
it points at a release, never at `main`, on purpose. `test_the_minor_tag_follows_the_release`
reads a fourth thing in that table — the `<major>.<minor>` tag, which has its
own shape and went stale unnoticed once already.

**A claim about now, or a record of then: read the sentence, not the
string.** A version in a sentence is one of the two, and the string is the
same in both. Ask what the number names. A claim about now names what is
released, and turns false the day another release ships unless it moves. A
record of then names a release that happened, and turns false if it moves.
Only the whole sentence answers that. Move the claims, by substitution where
every occurrence in a file is one; leave each record as it is, and register it
in step 3.

Since #807, `README.md` holds one of each. Its *Status* line, `` `1.0.0`. ``,
said what was released, and moved. *"From 1.0.0 a minor release does not break
a public Python signature"* says when the promise began, and is history. A
substitution over the file would have moved the promise's start to every
release after it. At 1.0.1's bump it was caught by listing the occurrences
first.

*Corrected 2026-10-30, after 1.0.1's bump.* This step said *"Every occurrence
of the old version in these eight files is a live claim about what is
released, so a plain substitution is right here and nowhere else"*, beside a
`sed` over all eight. That was true until #807 wrote the promise into
`README.md`.

**3. Register what the old number became.** Every literal of the *previous*
version left anywhere the sweep reads is now history, and history has to be
declared with its reason in `tests/test_versions.py::RECORDED`, file by file.
This is the step that takes the time, and it is the one worth taking: a version
in a sentence is either a claim about now, which the release moves, or a record
of what happened, which the release must not. There is no third kind, and the
test refuses to guess.

Two things fall out of it that are easy to miss. The comments written *during*
the change — "(the delta-pass over X)", naming which release's pass found what
— are literals like any other and need registering in the file they were
written in. And the existing reasons that say *"told as history now that X is
the tree's version"* are about the version that has just stopped being current:
reword them, or the record explains itself with a number that has moved on.

The sweep is wide on purpose: every root `*.md` but `CHANGELOG.md`, all of
`src/`, `docs/` outside `adr/`, `packages/*/src` and every `README.md` under
`packages/` and `examples/`. `CHANGELOG.md` and `docs/adr/` are out because
they are dated history in every line, and `tests/` is out because a fixture
names versions for a living.

**4. Add the release's row to `RELEASED`** in `tests/test_example_caps.py` —
`"<new version>": <SCHEMA_VERSION>`, the schema this tree writes. A patch that
moves no schema still gets a row; the row is what lets the example caps be
checked against a release rather than against a number in the air.

**And the marks come off in the same pull request.** A passage written before
this release says `Arrives with digline <major>.<minor>`, and once
`pyproject.toml` names that version the mark is false.
`tests/test_arrives_with.py` reads every Markdown file the repository tracks,
with each file's lines joined, and names each mark of a released version by
file and line. Take each one off and keep the passage, which now describes
what digline does. *Added 2026-12-02 (P-1751):* two marks of 1.4 were still in
`docs/explain.md` and `docs/view.md` after v1.4.0, in lower case and one of
them in a table row, and nothing read them.

**5. On a major, raise the example caps and relock the examples that carry a
lock.** Every `examples/*/pyproject.toml` pins digline under the next major —
`digline>=0.35.0,<2` from 1.0.0 — so a minor or a patch of 1.x is admitted by
all of them, and this step has nothing to do. A major is excluded by all of
them, and
`test_examples.py::test_every_example_admits_the_versions_this_workspace_declares`
says so, naming the first. Raise the bound by one major in every pyproject and
in any README that quotes it (`examples/langchain4j/README.md` does), then run
`uv lock` in each example that carries a `uv.lock`. Only the specifier line of
each lock should move; the version it resolves stays the newest the index
serves, because the new one is not served until the tag. Moving the locks to the
new version is still *After the tag* work.
**The `revision` line must not move either.** A `uv` that rewrites a lock writes
its own format there, and nothing in this repository fixes which `uv` that is.
`tests/test_lock_revision.py` holds each lock to the value declared for it, and
names the file that moved.

**Before 1.0 this step ran on every minor, and 1.0.0 runs it for the last time
in that form.** *Rewritten 2026-10-29.* Each example pinned digline under the
next minor, `<0.36` on 0.35.0, so every minor excluded every example. 1.0.0
moves the caps from `<0.36` to `<2`, and from then on the step waits for a
major. What lets a cap reach that far is the promise in *Choosing the version*:
a minor does not break a public Python signature.

**The floor of an example names the oldest digline that reads the baseline
committed beside it.** From 1.0.0 that is schema 22, so `>=0.35.0`. When the
baselines move to another schema, the floor moves with them, to the first
release that writes it, once the index serves it: a floor the index does not
serve cannot be locked, and `uv sync --locked` is a gate. **No gate checks this
yet.** `tests/test_example_caps.py` reads the newest release a cap admits and
never the oldest a floor admits, so a floor below the baseline's schema is
green. This paragraph is the specification of the gate that will check it.
Until it exists, review holds it. Why it matters: `uv` resolves to the newest
release, but `pip` leaves a digline already installed in place when it
satisfies the pin, and an older one refuses the baseline in the next directory.

**This step became mandatory on 2026-09-28, and the gate changed the ritual
without telling it.** On 0.21.0 the caps moved in the bump (`4785a9e`) and the
locks followed after the release (`c6d0fc5`, *Lock every example to digline
0.21.0*): a lock whose `requires-dist` still read `<0.22` against a pyproject
reading `<0.23` bothered nothing, because nothing installed it before the
post-release check. Since #196, `gates` runs `uv sync --locked` in every example
with a lock, and `--locked` refuses a lock that does not match its pyproject. So
the caps and the locks now move in the same pull request, or the bump
cannot go green. Found on the way to 0.22.0, where the step had never been
written: the test's own message cited this file for a rule this file did not
contain.

**The plugins' caps, on a major.** `digline-mcp` and `pytest-digline` pin
`digline>=X,<Y`, and from their releases that follow 1.0.0 that is `<2`: a
minor of 1.x moves neither cap, because it may not break a signature they call
(*Choosing the version*). Before 1.0 their caps moved on every minor. Nothing here reddens when the version moves past `Y`: both take
digline from the workspace, so the cap does not stop the resolution in this tree,
and the plugin floors gate reads the floor and drops everything after the comma.
What the cap decides is who gets the release. In a project, the resolver keeps the
core below `Y` and does not say why. `pip install -U digline` and `uv pip install
-U digline` install the newer core beside the capped plugin anyway: pip prints
`ERROR:` and exits 0, uv says nothing. So on a major the caps move with the
version, and nothing will remind you. *For 1.0.0, ruled 2026-10-29:* the core's
pull request leaves both plugins untouched, and each cap moves from `<0.36` to
`<2` in that plugin's own cut, digline-mcp's with its floor owed at the cut,
in the table below.

*Note of 2026-11-02.* The two names above were the two plugins that held
a cap when 1.0.0 was cut. From this date every package under `packages/`
holds `digline<2`: `digline-anthropic`, `digline-openai` and
`digline-bedrock` gained it here, and a test now reads the cap of every
package instead of this prose. The sentences about the workspace and the
floors gate hold for all of them: each takes digline from the workspace,
and the floors gate drops everything after the comma for every package.

**Then one more, which no test reddens: say which decisions this release
ships.** Every record in `docs/adr/` carries `- Shipped:`, a core version or
`unreleased`:

```sh
grep -l '^- Shipped: unreleased' docs/adr/*.md
```

For each one whose implementation is in this release, write the new version
and make sure its status is `accepted`. **A record that shipped in part says
which part**: the version, ` — `, and what is not built, as ADR 0030 does from
0.21.0 on. Half a thing shipped is neither `unreleased` nor shipped. Those
records are out of the grep above for good, so sweep them too, and when the
rest ships, drop the qualifier and leave the version: it names where the record
*first* shipped.

```sh
grep -l '^- Shipped: [0-9][^ ]* —' docs/adr/*.md
``` Decide *is in this release* from the
tree being tagged, not from the changelog: a changelog cites a record when it
mentions it, and that is how ADR 0030 — cited in 0.19.1 as "accepted, not
implemented" — would have been given a version it never shipped in. `tests/test_adr.py` refuses a version
that has no row in `RELEASED` and a `proposed` record that names a version,
but it cannot see a record left `unreleased` after its code shipped — nothing
in the tree says honestly that a decision is in force, and a status derived
from the code would be a guess. This step is the only thing that sees it. It
was missed for 0020, 0021, 0022 and 0024, which read `proposed` for over a
week after 0.13.0 and 0.14.0 shipped them.

**Then move `UNRELEASED` into `CALLED`, in the release commit.** In
`tests/test_plugin_floors.py`, every entry of `UNRELEASED` is a method or an
attribute a plugin calls that is on `main` and in no tag yet. The release
being cut is the one that carries it, so move each entry into `CALLED` with
this release's number, and leave `UNRELEASED` empty unless the tree being
tagged lacks one. Do it in the release commit and not after the tag, because
of what holds it: `test_an_unreleased_entry_is_in_no_release_tag` runs in
`ci.yml`'s `readers` job, a required check, and fails on an entry a tag
carries. Forgotten, it turns the first pull request after the tag red, naming
each entry.

**And the comments in `INTRODUCED` that say *not yet a release* become the
release, in the same commit.** *Added 2026-11-09.* An entry of `INTRODUCED`
whose name is on `main` and in no tag already carries the number the cut is
expected to give, so the number does not move. The comment above it does: it
says *"the number the cut is expected to give the core release that carries
… — not yet a release"*, and that turns false at the tag. List them:

```sh
grep -n 'not yet a release' tests/test_plugin_floors.py
```

For each one this release carries, write the release and how it was read,
*"1.1.1, the release that carries …: in its tag and not in 1.0.3's"*, and
drop what the comment says is still owed once the floor it names has moved.
No test reads a comment, so nothing reddens if this is skipped. The 0.34.0 and
0.35.0 comments said *not yet a release* until 2026-11-09, ten days and more
after their tags.

**And one more that no test reddens: raise the floors owed to this release.**
`tests/test_plugin_floors.py` computes a plugin's floor from the names it
imports. It cannot see a widened signature: a plugin that passes a new argument
to a function it already imported needs the release that added the argument,
and the gate still reads the old floor as enough. A floor may not name a release
that does not exist yet (*A floor names a core version*, below), so the pull
request that creates the need cannot write it. It writes a row here instead,
and the cut that settles the row deletes it.

*Recorded 2026-10-29:* **nor a renamed attribute that a plugin reads.** A
rename does not raise any floor the gate computes, and against an older core it
breaks nothing visibly when the old name survives with another meaning. At
`OUTPUT_VERSION` 5, `Explained.reading` became the document read, and the facts
it used to hold became `Explained.facts`. digline-mcp reading `read.reading`
against 0.35.0 would have found the facts there: wrong data, no error, and the
gate green, because `Explained.reading` is dated 0.13.0. A floor this package
already owed for another reason is what saves it this time. A check for the
class, an attribute whose meaning moved under its name, is work for after the
tag.

| Package | Owed because | Raise to | Then |
|---|---|---|---|

*Noted 2026-12-04 (P-1771), the rows above kept as written:* 1.5.0's tag
publishes the core alone, by Alessandro Prandini's brief of that day, so no
floor is raised in its release pull request. Each of the five is raised in
that package's own release pull request, after the index serves 1.5.0, as
digline-mcp's floor was raised after 1.3.0 (P-1694), and that pull request
deletes the row. *Done 2026-12-04 (P-1773, P-1774):* raised in #1094
(digline-anthropic 0.11.0 and digline-bedrock 0.10.0), #1095
(digline-openai 0.9.0), #1096 (digline-mcp 0.11.0) and the release pull
request of pytest-digline 0.7.0, each of which deleted its row.

**An empty table is the normal state.** `test_plugin_floors.py` refuses a
package whose `pyproject.toml` says *Owed at the cut* while this table has no
row naming it, so the two cannot drift apart in that direction. The other
direction is this step's job: a row left here after its floor moved is a row
nobody finished.

**And the records that still say `unreleased`: read `UNRELEASED_RECORDS`.**
*Added 2026-10-27.* `tests/test_adr.py` declares, each with the reason measured
for it, every record in `docs/adr/` whose `- Shipped:` line says `unreleased`.
It fails on a record that says it and is not declared, and on a declared one
that no longer says it, so an addition cannot arrive in silence. **What it
cannot see is a record whose code ships in this release while its line still
says `unreleased`.** That is the same absence as a floor nobody raised, in
another table: the code moved, and the line that should name the release did
not. Only the cut can read it, because only the cut knows the tree being
tagged. So read each entry against that tree. Where what the record names is
now in it, write this release's version on its `- Shipped:` line, with what is
not built after a ` — ` if only part of it is, and take the entry out. Where it
is not, the reason stays, and the entry with it. The step above that says
which decisions this release ships asks the same question from the records'
side.

**And what `SECURITY.md` says a release has not changed: read its two
claims.** *Added 2026-10-28.* Three things a release can make false that no
test reddens: a plugin's floor, which *Owed at the cut* keeps; a record's
`- Shipped:` line, which `UNRELEASED_RECORDS` keeps; and `SECURITY.md`, which
this file named six times before this step and kept in none of them. This is
the third to take a keeper. `test_versions.py` already holds every version
literal in that page to the current release or to `RECORDED`. What it cannot
see is a sentence with no number in it. So read these two, by name, against the
tree being tagged, and not the page as a whole:

1. **The delta-pass sentence**, in *The delta-pass*, which names each pass
   by the release it ran on: *"It has run on 0.7.1, on every minor release of
   0.x since, on 1.0.0, and on 1.1.1, after its tag, … It ran on 1.5.0, …
   It ran on 1.6.0 after its tag, … And it ran on 1.8.0 before its tag, …
   It ran on 1.9.0 before its tag, … It ran on 1.10.0 before its tag, …
   It ran on 1.10.1 before its tag, …
   It ran on 1.11.0 before its tag"*,
   then *"A pass that found something
   is in the changelog, beside the fix it led to. One that found nothing
   often left no line there, and its report is kept in the maintainers'
   notes"*. At a minor's cut, read two things for the minor before it, with
   its dots escaped:

   ```sh
   grep -c --null-data -E 'on[[:space:]]+<the previous minor, as 1\.8\.0>[[:space:],.]' SECURITY.md
   git -C private ls-tree --name-only origin/main delta-pass-<the previous minor>.md
   ```

   `--null-data` reads the file as one record, and `[[:space:]]` takes a
   line break where a space was, so a sentence wrapped between `on` and the
   number is still found; the count is `1` when it is, `0` with exit 1 when
   it is not. The first finds the sentence naming the pass, which is where a pass is
   recorded publicly; the changelog is not read for it, because a finding is
   entered there in the words of its fix (*"the check that found it"*, under
   digline-bedrock 0.11.0's *Security*), not by the pass's name. The second
   finds its report in the notes, on `origin/main`, after a fetch. No line from
   either, and the pass is not recorded: either it has not run, or it ran and
   left no record, and from outside the two look the same. Run the pass or
   record it before the tag, in `SECURITY.md` and in the notes. A patch does
   not move it.

   Against `SECURITY.md` at `44150d22`: `on 1\.8\.0[ ,.]` finds line
   182 and `on 1\.5\.0[ ,.]` line 181, exit 0; `on 1\.7\.0[ ,.]` finds
   nothing, exit 1, and no record names a pass over 1.7.0.
   `on 1\.6\.0[ ,.]` finds nothing either, though `delta-pass-1.6.0.md` is
   in the notes: a pass that ran and that the sentence does not name, which
   the first line catches and the second does not.

   *Changed 2026-12-15 (P-1899), the examples above kept as measured.* The
   first line read `grep -n -E 'on <the previous minor, as 1\.8\.0>[ ,.]'
   SECURITY.md`, one line at a time. The first wrapping of the sentence with
   1.6.0 named put `1.8.0` at the head of a line, and `on 1\.8\.0[ ,.]` then
   found nothing: a pass the sentence names, reported as not recorded. The
   wrapping committed keeps `on 1.8.0` on one line, so the old form finds it
   too; the form changed so that the next wrapping cannot do it again.
   Against `SECURITY.md` with 1.6.0 named, the form above finds 1.5.0, 1.6.0
   and 1.8.0, exit 0, and not 1.7.0, exit 1; it finds `on\n1.8.0 before` in
   a two-line control file, where the old form found nothing. Read with
   macOS's `/usr/bin/grep` and with ugrep 7.8.4; GNU grep documents the same
   option and was not run.

   *Changed 2026-12-15 (P-1895).* `SECURITY.md` had come to name each pass,
   and the step still quoted it as it read before, and searched the
   changelog for a phrase the 1.8.0 pass was never entered under. The step
   read: *"1. **The delta-pass sentence**, in *The delta-pass*: *"It has run
   on 0.7.1 and on every minor release since, each recorded in the changelog
   — except the newest minor while its own pass is still owed"*. At a
   minor's cut the minor before it stops being the newest, so its pass has
   to be in the changelog already:"*, then `grep -n 'delta-pass over <the
   previous minor>' CHANGELOG.md`, then *"No line, and the sentence turns
   false at this tag. Either the pass has not run, or it ran, found nothing
   and left no line, and from outside the two look the same. Run the pass or
   record it before the tag, or correct the sentence. A patch does not move
   it."*

   *Noted 2026-10-29, the step above kept as written.* At the cut of 1.0.0,
   the first cut this step was in force for (it landed in `3cbb3182`, after
   `v0.35.0` was tagged), it was not done. 0.35.0's pass had not run and left
   no line, and the sentence turned false at `v1.0.0`; 1.0.0's own pass is
   also owed. `SECURITY.md` now names the two releases waiting for a pass
   instead of an exception for one. And the `grep` above is narrower than
   the sentence: before 0.35.0 it finds no line for eighteen minors whose
   passes ran. Each has either a line in the changelog in other words
   (*"Found by the 0.9.0 delta-pass"*) or, from 0.20.0, a report in the
   maintainers' notes. The changelog names no pass at all over 0.24.0 or over
   0.27.0 to 0.32.0.

2. **What the image leaves out**, in *Advisories against a dependency*: *"the
   Docker image does not contain it"*, said of nltk, and *"The Docker image does
   not contain `digline-mcp`, and so has no PyJWT at all"*. Read
   `docker/Dockerfile` in the tree being tagged: it installs `digline` and the
   three provider plugins, and nothing else. Then read what those four depend
   on in the lock:

   ```sh
   uv tree --frozen --no-dev --package digline --package digline-anthropic \
     --package digline-openai --package digline-bedrock \
     | grep -i -E '^[^a-z]*(nltk|pyjwt|digline-mcp)[[ ]'
   ```

   Nothing printed is the answer that keeps both sentences true. Run the
   same pattern on `--package digline-mcp` as its control: it prints
   `digline-mcp` and `pyjwt[crypto]`. A Dockerfile that installs more, or a
   dependency that brings one of the three in, makes the sentences false on the
   day the image is published.

   **The lock is not what the image installs.** The image resolves its four
   pins from PyPI, as that same section of `SECURITY.md` opens by saying.
   What reads the image itself is `image-scan.yml`. It turns red on an image
   whose listing names one of the three, which `.github/image_scan.py` holds in
   `ABSENT`. But it reads the image already published, every Monday. So it
   reads after the tag, and this step reads before it.

**And the number each package owes: read *Owed to the next version*.** A pull
request that changes what a package's number must be, a break that moves the
minor or an output a user reads that changed, records it in that package's
changelog entry, under `## <package> — unreleased`, because the number is the
cut's to choose. A heading with no number is invisible to the tools. The four
that read changelog headings each find one by a version: `test_versions.py`,
`tools/image_pins.py`, `tools/home_capture.py`, and `.github/changelog_entry.py`,
which writes a tag's release notes. None of them matches it. At the
cut somebody has to turn it into a number, and until this table nothing made
them. So the pull request writes a row here
too, and the cut that chooses the number (*Choosing the version*, above) reads
it and deletes it.

*Added 2026-11-03:* **the *Then* column, in the shape of the table owed at the
cut.** A row also says who closes it and when: a session, Alessandro, or the
release. `tests/test_plugin_floors.py` refuses a row whose *Then* is empty or
names none of the three, so a debt cannot sit here with nobody to settle it.
The rows of digline 1.1 are the first: one release's work, spread over several
pull requests and the site, each written here by itself. One of them is closed
after the tag, on the site, and its *Then* says so.

| Package | What it carries | What the number must reflect | Then |
|---|---|---|---|
| `digline` | *Added 2026-11-09.* On digline.dev, the translated homes, `docs/{de,es,it}/index.md` with their catalog keys, and the Handbook's translated pages go through the translation flow at the cut (`.github/workflows/translate.yml`; the site's `RUNBOOK.md`, *Translations*). Measured at digline.dev `a71a5b04`: `tools/translate.py --plan` names `index` and five catalog keys in each of the three languages, and `--summary` names six Handbook pages behind the English in each, eighteen in all: `index`, `00-before-the-prompt`, `01-what-you-are-shipping`, `03-ground-truth`, `04-checks` and `05-the-judge`. *Changed 2026-12-04 (P-1778), by Alessandro's ruling:* the *Then* said *"a session, at the cut, runs the flow for the homes and, by hand, for the Handbook, one pull request per language, each read by a person before it merges; the pull request here that names the site's merge commits deletes this row"*. The Handbook is six pages per language, which are not done at a cut. | 1.1.1 | by hand, no release attached: a session runs the flow for the homes and, by hand, for the Handbook, one pull request per language, each read by a person before it merges; the pull request here that names the site's merge commits deletes this row |
| `digline` | *Added 2026-12-21.* `digline promote` refuses a run in which no check applied, which is right, and says it the wrong way: each case is marked *(could not be judged)* and the refusal adds the remedy for one, *fix the case or remove it from the suite*, where the case was judged and its checks said they did not apply. The branch is condition 10 in `src/digline/store/promotion.py`, which marks every case that is neither absent, suspended nor asked no check as one that could not be judged; a case whose every verdict is `not_applicable` is judged ([ADR 0092](docs/adr/0092-not-applicable-a-third-outcome.md) §1, §5). Measured on 1.11.0 with a suite of one case and one check that never applies: `NothingJudgedError`, exit 64, *judged none of the 1 case(s) its suite measures: where-is-my-order (could not be judged). … For a case that could not be judged, fix the case or remove it from the suite.* | the next minor: a refusal's sentence a person reads changes, and nothing it refuses | a session, in the next minor's work |
| `digline` | *Added 2026-12-28.* The image's base moves to the `python:3.12-slim` of 2026-12-19, and the `apt-get satisfy` list is gone (#1273). No Dockerfile change reaches the published image before the next `v*` tag. | Nothing by itself: a patch is enough. The changelog says it under *The image*: the eight Debian packages now come with the base, at the versions the 1.11.0 `Dockerfile` asked for at least | the release: whoever cuts it writes the paragraph and deletes this row |
| `digline` | *Added 2026-12-31.* `execute()` refuses a non-empty `done` with no `judged_under`, or with one that does not match, keeping a result by the rule `run --resume` has, and `run --resume` refuses a suite whose cases hold an object it cannot write down ([ADR 0017](docs/adr/0017-the-journal-and-the-resumed-run.md) §4.1, §6.1; #1281). Under `## digline — unreleased` in the changelog. | the next minor: a call that worked is refused, and `digline.core` gains `JudgedUnder` | the release: whoever cuts it gives the changelog's heading its number and deletes this row |
| `digline` | *Added 2026-12-31.* Two gaps declared and not closed, in `docs/api.md` under *`FromAutoevals`*: a scorer that is not a dataclass is in `identity` as its type's name, so its model or its prompt can change unseen; and `judged` on an adapter used alone is in no digest (#1190). Either lets a stale result be reused and a baseline be promoted ([ADR 0017](docs/adr/0017-the-journal-and-the-resumed-run.md) §4.1). `tests/test_judged_under.py` holds each as it is, and goes red when one is closed. | whatever closes one: it moves a digest that stored references carry, so it is a schema train's to weigh and not a patch's | Alessandro: whether and in which train; the pull request that closes one deletes its half of this row and the paragraph in `docs/api.md` |
| `digline` | *Added 2026-12-31.* A check's own number is rounded to six decimals in `identity` and `config_hash`, so `limit=0.4999999` and `limit=0.5000001` are one check, and a result judged under one is kept under the other. Left as it is, with no ADR, by Alessandro's ruling of 2026-12-31 (P-2000): written exactly, every stored reference whose check holds a number such as `2/3` would stop pairing. | nothing while it stands; closing it moves identities, and so a schema train | Alessandro: whether it is opened at all |

Empty is the normal state here too. A row left after its package's release is a
row nobody finished.

**A merge that changes a printed line the README quotes owes a row here, and
the row is closed by capturing the block again before the tag.** *Added
2026-10-30.* `tests/test_readme.py` replays every ```` ```console ```` block of
the README against the code of the commit it runs on. So a pull request that
changes a line `digline` prints, and that a block quotes, has to change the
page in the same pull request, or the replay is red. Once it merges, the page
on GitHub, which reads `main`, shows a line that `pip install digline` does not
print. It stays false for whoever installed until the next release, and the
replay is green throughout, because it reads the tree and not the index. That
pull request writes a row: the package `digline`, what it carries (the pull
request and the line, quoted as the page now shows it), what the number must
reflect (the block named by its `suite=` label, to capture again), and *Then*
(the release: the block captured again before the tag, and the row deleted).

**Before the tag, the block is captured again from the tree being tagged, as
a terminal shows it, and the row is deleted.** That means:
- each command run with standard output and standard error on one terminal,
  and the lines written in the order the terminal shows them. The key comes
  before the lines `run` says after it, though a pipe delivers it last;
- the replay then held to it, as for any block.

The row is what keeps the window from being forgotten. The capture is what
makes the page a transcript of the release it describes, not of a commit on
the way to it.

**A printed line is not a contract, and neither is its Python value.** *Added
2026-12-14.* This rule keeps a page true to what `digline` prints; it does not
promise the words. `digline.host.diffed` returns the lines `digline diff`
prints as a `Diffed`, and its promise is on the structured fields: the text of
`lines()`, `header`, `sentence` and `summary` may change in a minor, with the
row above owed where the README quotes it, and no version moved for it
([ADR 0087](docs/adr/0087-what-a-program-reading-a-store-may-rely-on.md) §2).

**Why this is a step and not a gate.** A gate would compare the page with the
release the index serves. It would be red on exactly the pull request that
repairs the code and the page together, and red until the release, because
the release that makes the page true comes after the merge. A check that the
documented process guarantees to be red is the one `CLAUDE.md` keeps out of
the required checks, for `docs`. The table and the capture before the tag are
the step. The measurement that found the window, and the probe that shows the
replay green while the page and PyPI disagree, are in the maintainers' notes,
`record-the-readme-replays-the-tree.md`.

**The plugins, after this release.** `digline-mcp` and `pytest-digline` are
published with caps below this core. Raising the caps in this tree reaches
nobody: until both are released again, a project that holds them resolves
the previous core, and is not told. So a release that moves the caps owes a
release of each plugin that holds one. With the caps at `<2` that is a major,
and 1.0.0 itself, whose caps move from `<0.36` to `<2`. A minor of 1.x moves
no cap, and owes the plugins nothing on this account.

*Note of 2026-11-02.* The obligation above now counts five plugins, not
two: every package under `packages/` holds a cap. And adding a cap owes
the same release as moving one, because the only reader of caps reads
`requires_dist` from PyPI: until each provider is released, its cap
reaches nobody. Those three releases are rows in the owed table.

### The six that stay red until you have done all four

Run the gates once after the bump and read them as a checklist rather than as
breakage. In the order they usually appear:

| Test | Wants |
|---|---|
| `test_versions.py::test_the_live_claims_say_what_pyproject_says` | step 2 |
| `test_versions.py::test_no_version_literal_is_left_unaccounted_for` | step 3 |
| `test_readme.py::test_the_status_version_is_the_version_in_pyproject` | step 2, `README.md` |
| `test_docker.py::test_the_image_pins_the_versions_this_workspace_declares` | step 2, `Dockerfile` |
| `test_docker.py::test_the_image_readme_documents_the_version_it_ships` | step 2, `docker/README.md` |
| `test_example_caps.py::test_the_schema_this_workspace_writes_belongs_to_a_release` | step 4 |

Two more failures are not part of this and come later by design, both fired by
the same act — dating the changelog entry below. `tools/home_capture.py
--check` then refuses the capture that names the previous version, and
`test_versions.py::test_a_dated_release_leaves_no_package_declared_unreleased`
refuses a package the tag carries whose own heading still says `unreleased`.
That is the next section, and both are steps of the same pull request: the
table above is the part that belongs to the bump.

### The window before the tag

Step 2 above opens a window, and it can be days wide. `docker/Dockerfile` now
pins a version **PyPI does not serve**, and it has to: the test in the table
above requires the image to pin what the workspace declares, so the two move
together and the index cannot follow until the release. Every build of that
image in between fails at the index wait — not because anything in the tree is
wrong, but because the thing it waits for does not exist yet.

This is **not** the short red documented under *After the tag*, and the two are
worth keeping apart. That one lasts minutes, sits on the release commit, and
heals itself when `publish` finishes. This one lasts until the tag: 0.16.0 was
pinned at 20:50 on 2026-09-18 and released at 13:17 the next day, sixteen and a
half hours; 0.17.0 was pinned on 2026-09-19 and was still unreleased the day
after. And it is not only the commits that touch `docker/`: the weekly
scheduled `ci` has no base commit to diff against, so it builds the image every
Monday, window or no window.

A red that stands for days and that nobody is meant to act on is a red that
stops being read, and it stops being read on the job that also reports the ones
that matter. So `ci` handles the window rather than leaving it:

- **`tools/image_pins.py` decides what the build installs.** A pin the index
  does not serve, whose exact version `CHANGELOG.md` declares with an
  `— unreleased` heading, is built at the newest version the index *does*
  serve. The job summary names every version it moved and why.
- **It reads a declaration, never the index alone.** A pin that is simply
  wrong — `0.17.O`, a letter for a zero — is declared nowhere, so nothing is
  substituted for it and the wait fails it by name, inside the window as
  outside it. Same for a version no heading mentions: it reaches the wait
  untouched, which is what tells *propagating* from *never uploaded*.
- **The image is built, not skipped.** The window is exactly when `docker/` is
  edited, so a skipped build would go dark precisely when it is needed. What a
  window build stops proving is the pin itself, and the pin is proven twice
  elsewhere: by `test_the_image_pins_the_versions_this_workspace_declares` in
  the tree, and by the real build at release.
- **To see the window's red on purpose**, run `ci` from the Actions tab with
  `image_pins_as_written` set. Nothing is substituted, and an absence from the
  index fails the job. That is the check to run by hand if you have edited
  `docker/Dockerfile` itself during the window.

Nothing here changes at release. The moment the heading below is dated, it
stops being a declaration, the substitution stops with it, and the pins are
waited for as written.

## Before the tag: the release commit is its own landing

**The tag does not point at the commit that built the feature.** It points at a
later one whose only job is to say the release happened — and today, 2026-09-23,
that shape was nearly missed: the feature had merged, every gate was green, and
the commit about to be tagged carried `## 0.19.0 — unreleased`. Tagging it would
have published a release whose own notes deny it shipped.

The precedent, and check it rather than trusting this paragraph: `v0.17.0` points
at **`b70c5d4`, *Release digline 0.17.0***, which is not the commit that wrote
any of that release's features. `a72a8c0` built one of them and wrote
`## 0.17.0 — unreleased`; `b70c5d4` dated it and touched `CHANGELOG.md`,
`docs/assets/home/home.json` and four example locks. Two landings, in that order.

So after the feature merges and before the tag, on a branch of its own and
through a pull request like every other change — **the tag then goes on that
pull request's merge commit**, once it is on `main` (*Tag the merge commit, and
nothing else*):

1. **Date every heading the tag carries**, core and each plugin, in one commit.
   `test_a_dated_release_leaves_no_package_declared_unreleased` is green while the
   core still says `unreleased` and goes red the moment you date it with a package
   left behind, naming the package.
2. **Regenerate the home capture**, which becomes due at exactly that moment and
   not before — see the rule above for why the two answers differ.
3. **Expect the image job to *skip* on this commit, and do not read the skip as
   a check that went missing.** That holds because the bump is **not** in
   this pull request: see *The bump and the release are two pull requests*
   below. `image-touched` builds only when the diff
   touches `docker/` or `ci.yml`/`docker-publish.yml`, and a release commit that
   dates the changelog and regenerates the capture touches none of them. On
   v0.21.2 it skipped, and that was correct.

   This step used to say to expect a **red** here. That is true of the *bump*
   commit — which does edit `docker/Dockerfile` and `docker/README.md`, so it
   does trip `image-touched`, and where dating is irrelevant because the heading
   is still `unreleased` — and of any build with no base to diff against, such
   as the weekly scheduled `ci`, where the substitution is switched off by the
   dated heading and the wait fails on a version the index does not serve yet.
   It was never true of the release commit, and it read as a defect in reverse:
   **a step that promises a signal which never arrives teaches people to stop
   reading the step.** The short post-tag red it was describing is real and
   heals when `publish` finishes; it simply arrives somewhere else. This is not
   the days-long window red described above either.

### The bump and the release are two pull requests, by construction

The version moves **at the cut**, not when the `— unreleased` section opens: a
bump made early makes every pull request in between declare a version the
index does not serve (ruled 2026-09-28, before 0.22.0). That can tempt you to
fold the bump into the release commit, and doing so breaks step 3 above. The
bump edits `docker/Dockerfile` and `docker/README.md`, so `image-touched`
builds. The release commit dates the heading, which switches `image_pins.py`'s
substitution off, so the build waits for a version the index does not serve yet
and fails. One pull request would put that red on the release pull request and
on the merge commit about to be tagged: a red that blocks nothing (the image job
is not required) and is guaranteed every time, which is the kind people learn
to stop reading.

So cut in two, back to back:

1. **The bump pull request**: *Before the tag: moving the number*, steps 1 to 5
   and the `Shipped:` sweep, with the heading still `— unreleased`. The image job builds and is **green**,
   because the substitution is still on: on 0.22.0's bump (#204) the job
   printed `digline==0.21.2   (the Dockerfile says 0.22.0)` and a note that
   0.22.0 *is declared unreleased … and the index does not serve it*, then
   waited for 0.21.2 and got it at once. Merge it as soon as `gates` is green.
2. **The release pull request**, branched from that merge: date the headings,
   regenerate the home capture, write the walkthrough line. The image job
   **skips**, and the tag goes on this pull request's merge commit.

**The window between them is minutes, and it is the only one.** For those
minutes `main` declares a version the index does not serve. That is the same
state the early bump held for days, and it is harmless for the same reason: the
heading says `— unreleased`. Nothing is tagged in between, and nothing should
be.

The reason this needs writing down at all is that the feature commit is *tempting*:
it is green, it is the change everyone was working on, and nothing about it
announces that it is not the release.

*Noted 2026-10-18, cutting 0.32.0, the section above kept as written.* Three
deviations from it, all on this release.
- **The version cannot wait for the cut when the release moves the schema.**
  Lines 391-393 at `51349aa` say *"The version moves **at the cut**"*, and the
  docstring of `test_the_schema_this_workspace_writes_belongs_to_a_release`
  (`tests/test_example_caps.py`, line 312 at `51349aa`) says `pyproject.toml`
  *"is bumped at release time"*. Schema 19 moved in #590 (`c3828de`), and that
  test stays red until the version has a `RELEASED` row for the schema the tree
  writes. So the version moved in the same pull request (`21e2a5a`), and that
  pull request was the bump. *Two rituals*, lines 60-66 at `51349aa`, already
  says a moved schema obliges a version bump; what it does not say is that the
  bump then leaves the cut.
- **The `Shipped:` sweep ran in the release pull request.** Lines 405-406 at
  `51349aa` put it in the bump pull request (*"steps 1 to 5 and the `Shipped:`
  sweep"*). #590 merged without it, and ADR 0049, 0051 and 0052 took
  `0.32.0` in the release pull request, the last two with their acceptance.
- **The walkthrough line was not in the release pull request.** Lines 604-606
  at `b2f423b` say the release pull request *"also carries one of two
  lines"*, and line 613 says *"The absence is declared, never left to be
  read."* #593 dated the 0.32.0 entry with neither. The walkthrough was not
  owed, and that is declared in v0.32.0's paragraph under *Status: what each
  path has proven*, which *After the tag* step 4 writes.

### A schema train is built on an integration branch

*Added 2026-12-19, by the maintainer's ruling of that day. Schema 27 is the
first train built this way, and its last two steps have not been taken yet.*

**A schema that takes more than one pull request is built on a branch of its
own, `schema-train-<n>`, cut from `main`, and reaches `main` once, whole.** The
bump is the train's first pull request and it moves the public pointers with it:
the plugin catalogue, the README, the examples' references. On `main` those
would name a version nobody can install for as long as the train lasts. On the
branch, `main` stays the last release in every respect, and a patch of it is cut
from `main` as always.

1. **Each passenger is a pull request into the branch.** `ci.yml` starts on it:
   its `pull_request:` trigger has no branch filter. Neither the ruleset nor the
   merge queue covers the branch, so what they do on `main` is done by hand; the
   rule is in `CLAUDE.md`, under *`main` is protected*.
2. **It is kept level with `main` by merging `main` into it**, never by a
   rebase, each time something lands there that the train touches, and before
   the last step in any case. The merge is made on a branch of its own, and goes
   in as a pull request like a passenger's. Where the two disagree on a version,
   the schema, or a file *Before the tag: moving the number* lists, the train's
   number stays.
3. **The last step is one pull request from the branch into `main`**, through
   the queue like any other. It holds the whole train, and each part of it has
   already been read where it landed: what is read here is the merge, and the
   four required checks on it. Its body names every issue the train closes,
   because a closing word in a pull request into the branch closed nothing.
4. **The release pull request follows at once**: *Before the tag: the release
   commit is its own landing*. Between the two, `main` names a version the index
   does not serve and writes a schema no release reads, so nothing else goes in
   between them.

## Before the tag: the changelog

`CHANGELOG.md` is updated **on the commit the tag will point at**, not after.
One entry per occasion, headed by the date and by what the tag releases — a
workspace tag lists the versions it carries (`digline 0.1.3, digline-anthropic
0.1.1, digline-openai 0.1.0`), a named tag heads its own package.

This is the step to do first, because it is the only one the workflow cannot
catch up on. A tag is a commit, and a changelog written afterwards describes a
release from a commit that is not in it: the file on PyPI and on `digline.dev`
stays the one that says nothing about the version somebody just installed.
Fixing that costs a re-tag, which is repeatable but only until the `pypi` job
has run — and, since release tags are protected, is the procedure in *Re-doing a
tag*.

**Date every package the tag carries, not only the core.** `publish.yml` builds
the whole workspace and uploads everything the index lacks, so a `v*` tag
releases each plugin whose version has moved since the last one — with no named
tag of its own, and with nothing in its heading to say so. `v0.17.0` published
`digline-anthropic 0.5.3` and `digline-openai 0.5.2` and left both headings
reading `— unreleased` on `main`. Date them the way the core's is dated, and
say which tag published them: a reader who goes looking for
`digline-anthropic-v0.5.3` will not find it.

`test_versions.py::test_a_dated_release_leaves_no_package_declared_unreleased`
is the gate, and it belongs to *this* step rather than to the four above: it is
green while the core's heading still says `unreleased`, and goes red the moment
you date it with a package left behind — naming the package. A plugin genuinely
waiting for a tag of its own goes in `UNRELEASED_ON_PURPOSE` with the reason,
which is a sentence somebody writes and somebody reads.

**A release that adds a condition a promotion asks of a document, or narrows
one, says so in the entry that adds it**: which condition, and that a
reference promoted before the release may now exit `1` under `digline
reference`. That command asks the conditions of the digline that runs it, not
of the one that promoted the reference, so the release alone can turn a
pipeline red on a repository nobody touched. A condition a document carries is
one `refusals_for` in `src/digline/store/promotion.py` returns. ([ADR
0086](docs/adr/0086-checking-a-reference-without-its-run.md) §5)

That makes two failures that arrive at this step and not at the bump: this one
when the heading is dated, and `home_capture.py --check` right after it. They
are gates of the table above, arriving later rather than gates of their own.

It is no longer only tidiness. `tools/image_pins.py` reads those headings to
decide whether a pin the index does not serve is expected (*The window before
the tag*). A stale `unreleased` cannot open that window by itself — the gate
asks the index first, and a version it serves ends the question — but it is a
trap for the day that version stops being served, when a real absence would
read as an expected one. The image job says so in its summary when it sees one.

The entry is also the **GitHub Release**. On a `v*` tag the `github-release`
job in `publish.yml` runs after PyPI, cuts the entry for that version out of the
tag's `CHANGELOG.md` with `.github/changelog_entry.py`, and publishes it as the
notes under the title `digline <version>`. It refuses a version with no entry or
an empty one, so an entry whose heading does not read `## <version> — <date>`
fails there — after PyPI, and not worth a re-tag: publish the release by hand
from the entry with `gh release create <tag> --notes-file`. A re-run rewrites
the notes rather than failing on the release it already made. Named plugin tags
get no release from it.

## Before the tag: a control a person meets first in a browser

A control whose first user clicks is **seen working in a browser before the
tag**, by a person, and the tag waits for it. HTTP-level tests check the
headers a browser is sent. They cannot check what the browser does with them,
and that is the part every user meets first. A control proven header by
header and never seen working is a control nobody has used.

### The walkthrough for `digline view --allow-promote` (ADR 0033 §8)

Run it before a tag whenever the launch key, the hand-over or the promote
form has changed. First done on 2026-09-25, before the release that shipped
the key; the steps below are the ones that were run, plus the two things that walkthrough had to find out
for itself.

**What it needs, which the first version of these steps did not say:**

- **A store with at least two runs, one of them the baseline.** Otherwise there
  is no row to promote and step 3 cannot happen. The quickstart gives you one
  offline, with no API key, in a scratch copy so nothing in the repository
  moves:

  ```sh
  cp -r examples/quickstart /tmp/walk && cd /tmp/walk
  git init -q && git add -A && git commit -qm walk
  uv run --project <digline checkout> digline run --suite suite.py
  uv run --project <digline checkout> digline promote --suite suite.py --run latest --replacing none
  git add .digline && git commit -qm baseline
  uv run --project <digline checkout> digline run --suite suite.py
  ```

  **Commit the baseline before step 3, or step 3 loses its check.** Step 3
  reads the promotion in `git diff .digline/*/baselines/`, and steps 4 to 6
  read the refusals there too. An untracked `.digline/` shows as `??`, and
  `git diff` says nothing whatever happens. On 2026-09-30, for 0.24.1, the
  store above had no such commit. The promotion and the four refusals were read
  off the page alone, and `git diff` could not be run. The `git add` line is
  there for that reason.

- **The digline you are releasing, not one from PyPI.** Every command runs as
  `uv run --project <digline checkout> …`, with the checkout synced
  (`uv sync --all-packages`). Never from inside an example's directory: each
  example has its own `.venv`, which resolves digline **from PyPI**. Measured
  on 2026-09-25, the four such venvs in one checkout held, from
  `.venv/bin/python -c "import digline; print(digline.__version__)"`:

  | example | digline in its `.venv` |
  |---|---|
  | `langchain` | 0.4.0 |
  | `llamaindex` | 0.7.2 |
  | `operator` | 0.12.1 |
  | `prompt-first` | 0.18.0 |

  Four published versions, none of them the code being released, and no
  command's output says which one ran. The first walkthrough ran the wrong
  digline three times before the key appeared, and a released
  `view --allow-promote` prints *promotion enabled*, truthfully, while testing
  none of what is being released.

0. **Check which digline you are running, before anything else.** From the
   directory you will run the steps in:

   ```sh
   uv run --project <digline checkout> python -c "import digline; print(digline.__file__)"
   ```

   It must print `<digline checkout>/src/digline/__init__.py`. A path under
   `site-packages` is a published digline: stop. **`digline --version` is not
   the check until the version has been bumped.** Before the bump the checkout
   says the same number PyPI's latest does (they printed the same line on
   2026-09-25), so it passes in exactly the case it exists to catch. After the bump it says the
   unreleased number, and it is worth running too. And the startup line is the
   last check: if it has no `?launch=`, you are not running the code under
   test.
1. In that store, run `digline view --suite suite.py --allow-promote`.
2. Click the address the startup line prints. The page loads, and the address
   bar ends in `/`, **without** `?launch=`.
3. Press *Keep as reference* on a row that is not the baseline. *Corrected
   2026-12-11:* this step and steps 4 to 6 named the button *Make baseline*,
   its label until 1.7.0 (ADR 0081). The page comes
   back on `/` with that row marked *baseline* (a `303` since 1.1.1, ADR 0061
   §4.2), and `git diff .digline/*/baselines/` shows the move.
4. The control, which is what makes step 3 mean anything: in a private window,
   open the bare `http://127.0.0.1:<port>/` and press *Keep as reference* on
   another row. It is refused with a 403 naming the printed address, and the
   baseline file does not change.
5. Stop the server, start it again, and press *Keep as reference* in the tab from
   step 2 without reopening the new address. Refused, and the baseline does
   not move.
6. **What must fail: the printed address, opened a second time** (since
   0.21.1, ADR 0033 §11). After step 2 of a fresh start, paste the *same*
   address step 2 opened into a private window. All three of these must fail:
   - **The address itself is refused.** A 403 saying it *has already been
     opened*, and no runs page behind it.
   - **The button is refused.** Go to the bare `http://127.0.0.1:<port>/` in
     that window and press *Keep as reference*: a 403 saying the request *carries
     no cookie from this server*.
   - **Nothing moves.** `git diff .digline/*/baselines/` shows nothing.

   **If any of the three succeeds, stop: the tag waits.** A working button in
   that window means the key was not spent. That is 0.21.0's K-1 exactly: the
   browser's history keeps this address, so anything that reads the history can
   do what that window just did. Step 2 is where the address has to work; this
   step is only the refusal, and a refusal is the only result that passes it.

Do it in the browser you use, and in a second engine if you have one. `SameSite`
is where engines have differed. If step 3 is refused, the release is wrong, not
the browser, and ADR 0033 is reopened before anything ships.

**Where it is recorded: the release's own changelog entry, whichever way it
went.** The tag waits for the walkthrough, and until 0.21.1 nothing kept
that it ran. 0.21.0's entry says so because somebody wrote it; 0.21.1's said
nothing, although the walkthrough had run, until a dated note was added on
2026-09-28. If the tree does not say it, nobody knows. So the release pull
request (*the release commit is its own landing*), which dates the entry,
also carries one of two lines:

- **It ran.** Say when and which steps, and what each control did, as
  0.21.0's *Seen working in a browser* bullet does. If the exact date is not
  known, write the window it fell in. Do not guess a date.
- **It was not owed.** Say so in one line, and say why: nothing in the
  launch key, the hand-over or the promote form changed since the last
  release that ran it. **The absence is declared, never left to be read.**
  Without that line, *not owed* and *skipped* look the same in the entry.

No test reads either line, on purpose. A check that the sentence exists would
teach writing the sentence, which is the reason given under *These three have
no gate, and must not be given one*. It is a record, and the person who ran
the walkthrough is the only one who can make it true.

### The walkthrough for `digline view --allow-record` (ADR 0061 §2, §4)

*Added 2026-11-09 (P-1586).* The page's two writes, from #904: the recorder
switched on and off, and recorded answers written as cases with a person's
yes or no. Run it before a tag whenever the key, the forms, the line under a
button or the script that keeps the line equal to the form has changed, and
before 1.1.1's, the first release that carries the flag.

**What has been run, and what has not.** The store below, and every step
that a request without a browser can make, were run on 2026-11-09 by a
session, with `curl` against the code of the branch that wrote this section:
the startup line, the `303` of the printed address and the `403` of its
second opening, the `403` of a write with no cookie and of one from another
origin, both writes answered with a `303` and read back from the files, and a
refusal answered with a `400` and the command's sentence. **No person has run
the steps in a browser yet.** What only a browser shows, the line under each
button following the form as it is edited and the cookie kept by one engine
and not by another, is the part this walkthrough exists for, and its first
run is the one that checks these steps.

*Added 2026-11-13 (P-1680).* **Owed again at the cut of 1.3.** The review
of ADR 0066 §2, `/review/<tenant>/<suite>/<id>`, is a form a person meets
first in a browser: two buttons and the name, and a line under each button
that digline's script now keeps equal to the form, where it kept the first
line of a form. None of it has been seen in a browser. The walkthrough is
run again before 1.3's tag, with the review among its steps.
*Added 2026-11-14 (P-1681).* The review's steps are 7 to 12 below. **None
of them has been run**, in a browser or by `curl`; `tests/test_review.py`
makes the same requests without a browser. This line stays until a person
has run them. *Run 2026-11-16, before 1.3.0's tag, by Alessandro, on the
release head `85bbf69d`: every step, 1 to 12, as written, and all ok.*
*Added 2026-11-30 (P-1725).* **Step 13, the second press**: from 1.4.0 an
answer that already has a verdict is offered a revision on the review page
(ADR 0067 §1 (b), §4), so step 12's *no button* holds only for an answer
already revised. Step 13 below runs the revision; it is part of the
walkthrough from 1.4.0's tag on.

**What it needs.**

- **A store with recorded answers, offline.** The fake OpenAI of
  `tests/test_record_proxy.py`, which the CI job `through-the-proxy` runs as
  a process, answers behind `digline record proxy`. Three terminals, all
  with the checkout synced (`uv sync --all-packages`). In the first, from
  the checkout:

  ```sh
  .venv/bin/python -m tests.proxy_upstream 18790
  ```

  In the second, a scratch directory with a suite that declares a capture
  source for a judged check, sampled twice, as a reviewed answer needs:

  ```sh
  mkdir /tmp/walk-record && cd /tmp/walk-record && git init -q
  cat > suite.toml <<'TOML'
  [suite]
  tenant = "walk"
  environment = "dev"
  name = "triage"
  cases = ["cases.json", "captured.json"]
  samples = 2
  min_agreement = "2/2"

  [capture]
  cases_file = "captured.json"
  repository = "private"
  check = "llm_rubric"

  [[assertions]]
  type = "llm_rubric"
  rubric = "Does the reply answer what the customer asked?"
  judge = "openai/gpt-4o-mini"
  threshold = 0.7
  tolerance = 0.05

  [target]
  type = "http"
  url = "http://127.0.0.1:9/answer"
  output_path = "answer"

    [target.body]
    messages = "case.vars.messages"
  TOML
  echo '[{"id": "by-hand"}]' > cases.json && echo '[]' > captured.json
  git add -A && git commit -qm walk
  <digline checkout>/.venv/bin/digline record on --tenant walk
  <digline checkout>/.venv/bin/digline record proxy --root "$PWD" --tenant walk \
    --port 18791 --upstream "openai=http://127.0.0.1:18790/v1"
  ```

  In the third, two calls through the proxy, then ctrl-c in the second
  terminal, which writes them:

  ```sh
  for q in "Where is my refund?" "The parcel never arrived."; do
    curl -sS http://127.0.0.1:18791/v1/chat/completions \
      -H "Content-Type: application/json" -H "Authorization: Bearer x" \
      -H "X-Digline-Suite: triage" \
      -d "{\"model\":\"gpt-4o-mini\",\"messages\":[{\"role\":\"user\",\"content\":\"$q\"}]}"
  done
  ```

  `digline record import --tenant walk --suite suite.toml`, from the
  scratch directory, then lists *2 answers in 1 group*, each `electable`.
  The judge is never called: nothing here runs the suite. **Stop the proxy
  with ctrl-c in its own terminal**, not with `kill` on a `uv run` in front
  of it: on 2026-11-09 a proxy started behind `uv run` outlived the `kill`,
  kept the port, and the next store's calls were recorded into the one
  before it.
- **The digline you are releasing**, as for `--allow-promote`: every
  command from `<digline checkout>/.venv/bin/digline`, and step 0 above.

1. From the scratch directory, run `digline view --suite suite.toml
   --allow-record`. The startup line says *the recorder's writes enabled, for
   the first browser that opens this address*, and carries `?launch=`.
2. Click the address. The page loads on `/`, **without** `?launch=`.
3. **The answers.** Open the recordings of `triage`,
   `/recordings/walk/triage/`, linked from the first page. Each of the two answers has `--good` and `--bad` beside it, and
   neither is chosen; there is no button that writes every answer. Choose
   `--good` on one and `--bad` on the other, and type a name with a space in
   it, `Ada Lovelace`. **Read the line under the button as you go**: it
   becomes `digline record import --tenant walk --suite suite.toml --good
   cap-… --bad cap-… --by 'Ada Lovelace'`, the name quoted. Press *Write the
   answers named*. The page comes back on the same recordings with each
   answer *already in the file*, `--good` and `--bad`, and `captured.json`
   holds two cases whose `metadata.reviewed_by` is `Ada Lovelace` and whose
   `reviewed_answer.good` is `true` and `false`. Reload the page: nothing is
   written again, and `git diff captured.json` is the same.
4. **The recorder.** On the recorder's page for `walk`, press *Switch off*.
   The page comes back on the recorder, its switch saying *recording off*,
   and `.digline/walk/recorder.toml` says `on = false`. Then type `0.5` in *sample* and read the line under
   *Switch on*: `digline record on --tenant walk --sample 0.5`, with the
   point and not a comma, whatever the system's locale. Press it: the file
   says `on = true` and `sample = 0.5`.
5. **A refusal.** On a fresh store, choose `--good` on an answer with the
   name left empty: a page that says *Nothing was written. --by NAME is
   missing*. Type `x` in *sample* and press *Switch on*: *Nothing was
   written. argument --sample: invalid float value: 'x'*, the parser's own
   words. No file changes for either.
6. **What must fail.** In a private window, open the bare
   `http://127.0.0.1:<port>/` and press *Switch off*: a `403`, *this request
   carries no cookie from this server*, and `recorder.toml` does not change.
   Then paste the address step 2 opened into that window: a `403`, *this
   address has already been opened*.

The review, steps 7 to 13, on **a fresh store made as above**, with its two
answers waiting, and a server started again with `digline view --suite
suite.toml --allow-record`, its printed address opened in the browser you
use.

7. **Open the review.** Open *The suite* in the menu: it says *Review them
   one at a time: 2 not yet reviewed*, as a link. Follow it to
   `/review/walk/triage/`: the first answer in the listing's order, *2
   answer(s) not yet reviewed*, its question and the answer whole, the
   buttons `--good` and `--bad` with neither chosen, and the name field
   empty.
8. **Next, without writing.** Press *Next, without writing*: the second
   answer's page, and `captured.json` is still `[]`.
9. **A `--bad`, and the name written once.** On the second answer, type
   `Ada Lovelace` and **read the line under each button as you go**: both
   become `digline record import --tenant walk --suite suite.toml --good`
   (or `--bad`) `cap-… --by 'Ada Lovelace'`, the name quoted. Press `--bad`.
   The `303` lands on the first answer, the one still waiting: the page opens
   with *Written: cap-…, --bad, by Ada Lovelace.*, says *Reviewing as Ada
   Lovelace*, and has the field filled. The address carries `?after=` and the
   id, never the name. `captured.json` holds one case, `reviewed_answer.good`
   `false`.
10. **What must fail.** In a private window, open the first answer's address,
    type a name and press `--good`: a `403`, *this request carries no cookie
    from this server*, and `captured.json` does not change.
11. **A `--good`, with no name typed.** Back in the first browser, press
    `--good` on the first answer without touching the field. The `303` lands
    on `/review/walk/triage/`, which reads back *Written: cap-…, --good, by
    Ada Lovelace.* and says *No answer is waiting*. `captured.json` holds two
    cases whose `metadata.reviewed_by` is `Ada Lovelace`. Reload: nothing is
    written again.
12. **An answer already reviewed.** Open either answer's address: *already in
    the file*, its flag and *by Ada Lovelace*, and **no button**. *The state of
    the suite*, linked under it, says *0 not yet reviewed*.
    *Noted 2026-11-30 (P-1725), the step kept as written:* from 1.4.0 the
    answer also offers its other verdict as a revision, and step 13 presses
    it. No button is left only on an answer already revised.
13. **The second press: a verdict revised after the blind one.** On the
    first answer, given `--good` in step 11, the page offers the other
    verdict alone, `--bad`, under *Change the verdict, after reading the
    disagreements*. With `Ada Lovelace` in the name field, **read the line
    under the button**: `digline record revise --case cap-… --bad --by 'Ada
    Lovelace'`, the name quoted. Press it. The page reads back *Revised to
    --bad: the gate holds this one.*, and offers that answer nothing more.
    In `captured.json` the case's `reviewed_answer.good` is still `true`, the
    blind verdict, and beside it `reviewed_answer.revised` holds `good`
    `false`, `by` `Ada Lovelace` and the time. Reload: nothing is written
    again.

**If a write in step 6 or step 10 succeeds, stop: the tag waits**, as for
`--allow-promote`. Do it in the browser you use, and in a second engine if
you have one.

**Where it is recorded:** the release's own changelog entry, in one of the
two lines above, *it ran* or *it was not owed*, said of this walkthrough by
name.

### The walkthrough for `digline view --allow-run` (ADR 0081 §4 to §6, ADR 0076 §3)

*Added 2026-12-11, for 1.7.0's tag.* The page's third write, from ADR 0081's
Part A: a partial measurement launched from the page, in two presses, the
plan and then the count of calls typed back. Beside it, the promote form
meeting a partial measurement, which it refuses with a chip and no button.
Run it before a tag whenever the launch form, the count, the ceiling, the
state page at `/run`, the proposal's page under the flag, or the promote
form's refusal of a partial measurement has changed, and before 1.7.0's, the first release that carries the flag.

**What has been run, and what has not.** On 2026-12-11 a session ran the
store below and every step a request without a browser can make, with `curl`
against the release branch's head `15078bea`:
- the startup line, and the `303` of the printed address;
- the plan, answered `200` and calling nothing;
- a wrong count, answered `400` with nothing written;
- the right count, answered `303` to `/run`, then the run finished and its
  file was written;
- the row marked `%` with the chip *partial* and no button;
- a promotion of that run forced by hand, answered `400`, with
  `git diff .digline/*/baselines/` empty;
- a launch with no cookie, answered `403`, and the printed address opened
  again, answered `403`.

**A person ran them in a browser on 2026-12-11**, in Chrome, steps 1 to 8,
before 1.7.0's tag, and 1.7.0's changelog entry records it. The browser shows
what `curl` cannot: the line under each button following the form as it is
edited, and the cookie kept by one engine and not by another.

**What it needs.**

- **A store with a baseline, offline.** The quickstart's target and judge
  are functions in its own files, so no step calls a provider or a model. In
  a scratch copy, so nothing in the repository moves:

  ```sh
  rm -rf /tmp/walk-run && cp -r examples/quickstart /tmp/walk-run && cd /tmp/walk-run
  git init -q && git add -A && git commit -qm walk
  uv run --project <digline checkout> digline run --suite suite.py
  uv run --project <digline checkout> digline promote --suite suite.py --run latest --replacing none
  git add .digline && git commit -qm baseline
  ```

  **Commit the baseline**, as for `--allow-promote`: step 7 reads the refusal
  in `git diff .digline/*/baselines/`.
- **The digline you are releasing.** Step 0 of the `--allow-promote`
  walkthrough, as written there: `digline.__file__` under the checkout, not
  under `site-packages`.

1. In that store, start the server with both flags:

   ```sh
   uv run --project <digline checkout> digline view --suite suite.py --allow-run --allow-promote --max-cost 0.10
   ```

   The startup line ends `promotion enabled, for the first browser that
   opens this address; and partial measurements launched from the page
   under --allow-run, each stopped above 0.1 USD — ctrl-c to stop`. If it
   says nothing of `--allow-run`, you are not running the code under test.
2. Click the address the startup line prints. The runs page loads, and the
   address bar ends in `/`, **without** `?launch=`. Under the runs is
   *Measure a few cases*, with three boxes: `where-is-my-order`,
   `how-do-i-return` and `is-it-waterproof`. The suspended
   `refund-status` is not offered.
3. Tick `where-is-my-order` alone, and **read the line under the button**:
   `digline run --suite suite.py --max-cost 0.1 --case where-is-my-order`.
   It follows the boxes as you tick them. Press *Plan the run*. The page *What
   this run will be* says, under *The calls it plans*, `tenant 'northwind' · 1
   case × 1 sample = 1 call to the target`, and below it `A partial
   measurement: 1 of 4 cases × 1 samples, as the suite asks`. Then comes
   an estimate from the baseline run. Nothing has been called yet:
   `.digline/northwind/runs/support/` still holds one file.
   *Corrected 2026-12-11, for 1.7.1.* This step quoted `A partial
   measurement: 1 of 4 cases × 1 samples, where the suite asks 1`, the line
   1.7.0 printed. Since 1.7.1 a measurement taken at the suite's own samples
   reads *as the suite asks*, and the line goes on to say what `diff` reads
   it beside. Only the text changed: the launch form, the count, the ceiling,
   the state page at `/run` and the promote form's refusal did not, so by the
   sentence above the walkthrough was not owed for 1.7.1.
4. **What must fail: a wrong count.** Type `2` in the field and press *Run
   it*. A `400`: *Nothing was written. calls=2 does not match this suite,
   which plans 1 calls to the target*. The runs directory still holds one
   file.
5. Go back, type `1`, and press *Run it*. The page moves to `/run`, *The run
   launched from this page*, which says *Running* or, on a reload, *Finished:
   run <key>.* It offers *Read it alone* and says *No other partial
   measurement at these samples, under this configuration, to diff it
   against.* The runs directory now holds two files. Press *Read it alone*:
   the run's page opens under a first line that says it is a partial
   measurement.
6. Open *Runs* in the menu. The new row is marked `%`, and where a row has
   *Keep as reference* it has the chip *partial* and no button. Hold the pointer
   on the chip: *This run is a partial measurement, the cases and the samples
   chosen at launch, so it cannot become a baseline: a reference is a
   measurement of the suite. Run the suite.*
7. **What must fail: the partial measurement promoted.** The page offers no
   button for it, and that absence is half the check. The other half is the
   store's refusal, which the page cannot show without a button, so make the
   request the button would make, from the terminal, with the browser's
   cookie. In the browser's developer tools, copy the cookie the server set
   for `127.0.0.1`, named `digline-view-<port>`, as `name=value`, then:

   ```sh
   curl -s -H 'Origin: http://127.0.0.1:<port>' -H 'Cookie: <the cookie>' \
     --data 'locale=en&run=<the partial key>&replacing=<the baseline key>' \
     http://127.0.0.1:<port>/promote
   ```

   It is refused, *Refused: run <key> is a partial measurement (1 case × 1
   samples): a reference is a measurement of the suite. Run the suite*, and
   `git diff .digline/*/baselines/` shows nothing.
8. **A proposal's numbers** (*added 2026-12-20, for 1.11.0: ADR 0081 Part B;
   no person has run this step yet*; *run 2026-12-21, before 1.11.0's tag, by
   Alessandro, in Chrome, on the code of `07581be6af2bb0e326856fbec858ff96c33978c9`,
   as written, the second press made from a second tab open on the page rather
   than with the back button, and refused*). In a second terminal, in the same store,
   write a proposal by hand, which the server reads at the next request:

   ```sh
   cat > suite.proposed.toml <<'TOML'
   # suite.proposed.toml, written by `digline suggest` for suite "support"
   [[assertions]]
   # params_digest = "0000000000000000"
   type = "length"
   maximum = 1  # placeholder: yours to write
   unit = "characters"
   TOML
   ```

   Open *Proposal* in the menu, and open it again in a second tab. In the
   first, type `400` in the field `maximum` and press *Write these numbers*:
   the page comes back with `400` in the field, and `diff` against a copy
   taken before shows two lines moved, `maximum` and `params_digest`, with the
   comment still there. In the second tab, which read the file before it
   moved, type `500` and press *Write these numbers*: refused, the file
   *changed since this page read it*, and the file does not move.
   *Corrected 2026-12-21, after 1.11.0's tag.* This said to press the
   browser's back button and write again. The pages are served `no-store`, so
   a browser may ask the server for the page again, read the new digest, and
   be refused for another reason, *no number differs from the file's: nothing
   to write*: that is also a refusal with nothing written, and it is not the
   check of a page that read the file before it moved. Both answers were
   measured with `curl`, not in a browser; what one browser's back button
   does was not.
   Then, under *Measure some of these checks*, tick `1. length` and
   `where-is-my-order`. **The command under the button follows the case and
   never names the proposal**, and the line above it says so. Press *Plan the
   run*, type `1`, press *Run it*. The page says *Finished*, and *Read it
   alone* opens the run under a first line that begins *A partial measurement
   of a proposal's checks*. Its row in *Runs* has the chip *partial* and no
   button.
9. **What must fail: another browser.** In a private window, open the bare
   `http://127.0.0.1:<port>/`, tick a case and press *Plan the run*. A
   `403`: *this request carries no cookie from this server*. Then paste
   the address step 2 opened into that window: a `403` saying it has already
   been opened. The runs directory still holds three files.
10. Stop the server with ctrl-c in its terminal, and remove the scratch copy:
   `rm -rf /tmp/walk-run`.

**If a write in step 4, 7, 9 or the second press of step 8 succeeds, stop: the
tag waits**, as for `--allow-promote`. Do it in the browser you use, and in a second engine if
you have one.

**Where it is recorded:** the release's own changelog entry, in one of the
two lines above, *it ran* or *it was not owed*, said of this walkthrough by
name.

## Before the tag: the gates

Run **exactly what CI runs**, from the repository root:

```sh
uv sync --all-packages --locked
uv run pytest -q -m "not live" -n 4 --dist loadgroup --ignore=tests/test_type_gate.py --durations=25
uv run pytest -q -m "not live" tests/test_type_gate.py
uv run ruff format --check .
uv run ruff check .
uv run pyright
uv run python tools/home_capture.py --check
uv run python tools/example_locks.py
```

Copied from `.github/workflows/ci.yml` and held to it by
`tests/test_releasing.py`, which reads the `gates` job and fails if this block
falls behind it. That test exists because the block went stale the first time it
mattered: v0.2.0 was tagged after a check that ran `ruff` over
`src packages tests` instead of `.`, and CI failed on the tag with a code sample
in `docs/api.md` — **`ruff format` formats the Python blocks inside a Markdown
file**, and no narrower path list ever sees them.

Two of these are easy to think you can skip, and both were the same mistake:

- **`.` and not a list of directories.** `docs/` and `examples/` are checked
  too, and they are where a sample rots.
- **`uv`, not the ambient interpreter.** `uv sync` is what updates `uv.lock`
  after a version bump; a lock still naming the previous version is a lock that
  describes a release that does not exist. Running `ruff` and `pytest` straight
  from a system Python never touches it.

**A change to the recording's format, or to a provider map's reading, updates
the Java recorder in the same pull request**: `RECORDING_VERSION` and the date
at the head of each file in `recorders/java/src/main/java/dev/digline/`, and
the fixtures `recorders/fixtures/make.py` writes, which
`tests/test_recorder_java.py` holds from the Python side and the job
`recorder-java` from the Java side.

### What CI does not run

A check CI cannot run is run by somebody or by nobody, and a list that does not
say who is a list of holes. So each row names where the check runs instead, and
that column is never empty. `tests/test_releasing.py` holds the table to the
tree: every node id must exist, none may appear in `ci.yml` (a check CI runs
does not belong here), and no row may leave the last column blank.

| Check | Why CI does not run it | Where it runs instead |
|---|---|---|
| `tests/test_artifact_boundaries.py::test_a_case_folded_store_path_is_the_store_on_this_filesystem` | It skips with `this filesystem is case-sensitive`, and every Ubuntu runner's filesystem tells upper and lower case apart. | The gates above, on the machine that tags. A macOS disk as it comes does not tell them apart, and there the check runs: it ran and passed in the gates at `2a21282` on 2026-10-19. |

## Before the tag: the home capture

`docs/assets/home/home.json` is what the home of digline.dev shows: the
quickstart and a one-line prompt regression, **run** by
`tools/home_capture.py`, with every command's stdout, stderr and exit code as
they came out. `sync-docs.sh` carries it to the site with the rest of `docs/`.

The file records the `digline_version` that produced it, and the last gate above
fails when that is not the **newest dated release in `CHANGELOG.md`** — the first
`## X.Y.Z — YYYY-MM-DD` heading, which is exactly what digline.dev's home hook
reads. Not `pyproject.toml`: the home is a public claim about what is released,
so it never shows the output of an untagged version, and a version set on a
branch ahead of its tag (`## X.Y.Z — unreleased`) keeps the last release's
capture until the tag PR. So this is a step of that PR, required rather than
remembered, and in this order:

1. Date the heading: `## X.Y.Z — unreleased` becomes `## X.Y.Z — YYYY-MM-DD`.
2. `uv run python tools/home_capture.py --check` now fails, naming the old
   capture. That failure is the step working.
3. Regenerate and stage the file **and the lock**, on the same branch, before
   the tag:

```sh
uv lock
uv sync --all-packages --locked
uv run python tools/home_capture.py
git add uv.lock docs/assets/home/home.json
```

`uv lock` on its own line, and it is the **only** place in this file that moves
the lock. Everywhere else asks for `--locked`, which refuses a lock that does
not match `pyproject.toml` instead of rewriting it. That split is deliberate:
the version has just been bumped, so this is the one moment the lock is
*supposed* to change, and making it a named command rather than a side effect of
`uv sync` is what stops the change from happening somewhere nobody is looking.
Only the versions should move, not the `revision` line at the top: it is the
format of the `uv` that wrote the lock, and `tests/test_lock_revision.py` names
a lock whose format moved, with the value declared for it and why.

v0.15.1 is why. Its tag points at a lock still naming 0.15.0: `uv sync` had
refreshed the lock while the home capture was regenerated, only the capture was
staged, and every gate went green over it — CI's own `uv sync` rewrote the lock
in the runner and exited 0. `git add uv.lock` is in the command above for that
reason.

**And a dependabot lock PR open across the bump is not a merge conflict, which
is the trap.** v0.17.1 was cut with #61 open — a `uv.lock` bump of five
dependencies — and the version bump had moved the same file. `git merge-tree`
reported it merges clean, because the two edits are in different regions of the
file, and that proves nothing about whether the result *resolves*: **a
three-way-merged lock is not a lock any tool generated.** `uv sync --locked` is
the only thing that can answer it, and by then the lock is in the tree. The
answer is to let dependabot rebase and regenerate against the new `main` rather
than to take the clean merge, and to judge its gates afterwards on their own
terms — a `ruff` bump finding new lint is a decision somebody makes, not a
release blocker.

The script fails on its own if the regression it captures stops being red, or
if no case comes back worse — a capture that went green would put a claim on
the home the tool did not make. Read the diff of the file before committing it:
the run keys and the date always move, anything else moving is news.

**The site, at the tag.** Some things on digline.dev become true only when the
release is out, so they happen here, after step 3, and not in *Owed to the next
version*, whose rows go when the number is chosen while these must last until
the tag:

- **The recapture itself**, carried to the site by `sync-docs.sh` and built as
  *Before the tag: the site*, below, describes.
- **`/start/`'s own counts.** The prose at `docs/start.md:35` in digline.dev,
  and its three translations, say how many checks moved within noise.
  `claim_problems` in digline.dev's `tools/hooks/home.py` fails the site's build
  when the English page's words and the capture disagree. It reads
  `start/index.html` alone, so nothing fails when a translation disagrees. A
  recapture that moves the count moves the prose and its three translations
  with it, in a pull request on digline.dev for `docs/start.md` and
  `docs/{de,es,it}/start.md`. (On 0.33.0 it goes from three to two, because the
  `steady` scenario's cost no longer rises for a reason.)

## Before the tag: the alert list

One question, asked of the Code scanning tab: **new alerts since the last tag?**

```sh
gh api repos/digline/digline/code-scanning/alerts --paginate \
  -q '.[] | select(.state == "open")
      | "\(.created_at[:10])  \(.tool.name)  \(.rule.id)  \(.most_recent_instance.location.path // "-")"'
```

The list is meant to be short enough to read in one breath, and it is short on
purpose: every alert that is not going to be acted on has been dismissed *with
its reason written down*, so what stays open is what somebody still owes an
answer for. Dismissing to make a number go down is how the list stops being
worth reading; the reason is the part that keeps it honest, and it is the same
candour the security page prints.

An entry with a date after the last tag is the whole point of the step: judge
it, then either fix it before tagging or dismiss it with a sentence. An entry
older than the tag has already been judged — leave it.

The Dependabot alerts are a second list, and nothing else in the release reads
them:

```sh
gh api repos/digline/digline/dependabot/alerts --paginate \
  -q '.[] | select(.state == "open")
      | "\(.dependency.package.name)  \(.dependency.manifest_path)  \(.security_advisory.ghsa_id)  fixed: \(.security_vulnerability.first_patched_version.identifier // "none")"'
```

An open entry with a `fixed:` version is owed an `--upgrade-package` that names
it, before the tag: neither Dependabot's version updates nor the example locks'
regeneration after the tag will move it (*After the tag*, step 3, *Dependabot
moves only what a manifest declares*).
An entry with `fixed: none` stays open with its reason written on it.

Three scheduled workflows feed these lists, every Monday. `image-scan.yml` scans
the published image's `latest` with trivy and uploads what it finds to Code
scanning, so its alerts are in the first list under the tool `Trivy`, each
naming the digest it was found in. `dependency-audit.yml` reads every lock with
osv-scanner and keeps one issue open, labelled `dependency-audit`, while a lock
holds an advisory that `.github/accepted_advisories.toml` does not accept, or
once the base image meets by itself the minimums `docker/Dockerfile` asks for.
An open one is judged here, like an alert:

```sh
gh issue list -R digline/digline --label dependency-audit --state open
```

The third is about our own advisories. `advisory-audit.yml` compares the ones
this repository has published with the ones `SECURITY.md` names, and keeps one
issue open, labelled `advisory-audit`, while they differ. An advisory published
after a release and never written there is what it finds:

```sh
gh issue list -R digline/digline --label advisory-audit --state open
```

## Before the tag: the site

The gates above check this repository. This one checks the **other** one, and it
is here because skipping it is what v0.3.0 cost.

```sh
git clone https://github.com/digline/digline.dev ../digline.dev   # once
cd ../digline.dev && uv sync
make preview DIGLINE=../digline
uv run tools/check-glyphs.py site
```

The second line reads the build the first one made: every character a page
shows must be in the site's font subsets, which `mkdocs build --strict` does not
check. It is the `glyphs` job in `ci.yml`, whose comment says what a green there
does not cover.

**When, and it is not where you would put it: after the last *docs* edit, not
after the last *code* edit.** This check reads `docs/`, `CHANGELOG.md`,
`ROADMAP.md` and one page per `examples/*/README.md`. None of those is code, so
the moment the gates above go green is the wrong moment to run it — what
decides whether it still holds is the last prose written, and on a release the
last prose is usually written *after* the code is finished, in the commit that
carries the fix or in the changelog entry that describes it.

**So `make preview` before the tag does not cover an entry written after it.**
That is not a hypothetical: on digline-mcp 0.1.4 this check ran, passed, and
the `Security` entry was then written into `CHANGELOG.md` in the commit that
carried the fix — with a relative `](SECURITY.md)` link, which resolves on
GitHub and is not a page on the site. `mkdocs build --strict` aborted and the
`docs` job went red on `main`, after a check that had genuinely looked and had
genuinely been green when it looked.

Run it again whenever a docs file moves after it, which on most releases means
**last, immediately before the tag**, and always again after writing a
changelog entry. The `docs` job is **not** a required check on `main`, and
*Queued for the next site push* below is why it cannot be one. Since 2026-09-23
there is no longer a push that lands some other
way either — `main` refuses a ref whose `gates` have not passed (`CLAUDE.md`
§ Conventions) — so a red `docs` reaches `main` only through a merge somebody
chose. It does not make the timing optional: a green that looked at the wrong
tree is still green, which is why this has to be run at the right moment rather
than merely run.

**`make preview`, and not `tools/sync-docs.sh` followed by
`uv run mkdocs build --strict`.** That is the target the `docs` job calls on a
pull request — called rather than copied, so this block cannot drift from the
gate. The two-step form this file carried until 0.13.2 is worse than nothing:
`tools/sync-docs.sh` refuses a checkout that is dirty or **ahead of
`origin/main`**, which a release branch always is, and the build run after it
renders whatever `docs/product/` already held and says `Documentation built`.
The refusal is an exit code two lines above, and nothing downstream reads it.
On this release it went green three times while `docs/product/` did not carry
the new changelog entry at all; the `docs` job, on the same tree, failed on the
first try — a relative link in that entry, `](tools/home_capture.py)`, which
resolves on GitHub and is not a page on the site. A check that can pass having
looked at nothing is the vacuously green assertion decision 3 of `CLAUDE.md`
forbids, and it had been sitting in this file.

digline.dev builds the site from two repositories: its own pages, and the
documentation here — `docs/`, `CHANGELOG.md`, `ROADMAP.md`, and one page per
`examples/*/README.md`. It builds `--strict`, so **two things that are correct
on GitHub fail there**:

- **a relative link in an example README.** `](report.html)` resolves in the
  directory and not on the site, where the target was never copied. The four
  oldest examples carry no links at all, which is why the rule went years
  without being written down.
- **a page with no entry in the site's `nav`.** Adding `examples/<name>/` here
  needs one line in `digline.dev`'s `mkdocs.yml`, under `- Examples:`:
  `- <label>: product/examples/<name>.md`. Adding `docs/adr/<name>.md` needs
  the same line under `- Decisions:`, as `product/adr/<name>.md`.

**A new page costs three lines there, not one**, and they are in three files:

| Where | What | Fails as |
|---|---|---|
| `mkdocs.yml`, `nav:` | the entry | a `--strict` warning, so a failed build |
| `tools/hooks/seo.py`, `PRODUCT` | the title and the `<meta name="description">` | a `PluginError` naming the page |
| `tools/hooks/llms.py`, `DESCRIPTIONS` | what the page answers, for llms.txt | a `PluginError` naming the page |

The last two are for pages under `product/` — everything copied out of this
repository. A page written in `digline.dev` itself carries its description in
its own front matter instead, and the same gate says so.

`PRODUCT` is the newest of the three and the one most likely to be forgotten,
because until it was gated a missing entry was silent: the hook fell back to the
page's first paragraph and shipped it to Google as the description. That
fallback is a net, not a decision.

All of it is gated — by the `docs` job in `ci.yml`, which runs this same build
on every push and on every pull request, calling the site's own targets rather
than a copy of them: `make preview` on a pull request, because the sync refuses
a checkout ahead of `origin/main` and a pull request is always at least one
commit ahead, and the ordinary build everywhere else. And, for the nav entry
specifically, by `tests/test_examples.py`, `tests/test_adr.py` and
`tests/test_docs_pages.py`, which name the page and the line to add.
So this block should already be green by the time you reach it. Run it anyway:
the job checks `digline.dev`'s **default branch**, and what the release will
actually build against is whatever that branch holds at dispatch time.

### Queued for the next site push

The three-line rule above collects a batch per release, and the pages are held
back deliberately: `digline.dev` is on its default branch and this documentation
is not merged yet, so adding the entries early would fail the site build on
pages that do not exist. They land together.

**And they land in one order: this repository first, the site immediately
after.** Not the other way round, however much "never push digline alone"
sounds like it. The two repositories are not symmetrical:

Since 2026-09-23 "land" means the same thing in both: **push the branch, open a
pull request, wait for green, then merge.** Here, since 2026-09-29, "merge"
means enqueue. The queue runs the gates once more and lands the commit about
three minutes later, so "digline has landed" is the pull request reading
`MERGED`, not the enqueue returning. `main` here is protected by a
ruleset nothing bypasses — a pull request (zero approvals), the three `gates`
checks on the ref, and the branch up to date before merging — so a direct push
is refused and `git push origin main` is not a step in this file. The ruleset
has required the pull request only since 2026-09-24; it was needed before that
anyway, because `ci.yml` runs on `pull_request` and on pushes to `main`, so a
branch push produces no checks, and a ref with no checks cannot land. `CLAUDE.md` § Conventions is the
rule and says why. What it changes is only how each of the two pushes below
reaches its default branch; the order between the two repositories is
unaffected, and is still this one.

- `digline.dev`'s `main` requires a pull request **and** a `Build` check, and
  `docs.yml` checks out `digline/digline` at its **default branch** when no
  dispatch payload names a ref. So a site pull request carrying a nav entry
  **cannot go green** until the page is on this repository's `main`. Site-first
  is not risky, it is impossible.
- The window between the two merges is the one time that asymmetry costs
  something. A tag dispatched while the site's entries are still in a pull
  request rebuilds nothing: the site goes on describing the previous version
  until somebody merges them, and the red run reads as a broken release rather
  than as a wait somebody planned. Nothing is lost and no re-tag is needed —
  that merge rebuilds the site from the tag — so the `site_nav` job in
  `publish.yml` **says so and does not stop anything**. It compares this tag's
  `docs/adr/` against the site's nav, with the token it already has, and warns
  naming the records the site cannot show yet. It cannot block: it runs after
  `pypi`, where everything irreversible has already happened, and a failure
  there would stop nothing while making a foreseeable wait look like a defect.

- This repository's `main` requires `gates (3.12)`, `gates (3.13)` and `gates (3.14)`, and
  **nothing else**. The `docs` job — `The site still builds from these docs`,
  which clones the site and builds it — was required from 2026-09-22 and is
  **not** required since 2026-09-23. `gates` does not set
  `DIGLINE_SITE_CONFIG`, so `tests/_site.py` skips there and the two nav checks
  never run; `docs` is where they run for real.

**Why the `docs` job cannot be a required check here, which is the rule and not
a concession: a check that the documented process guarantees will be red cannot
be a required check.** The two bullets above are that guarantee. A site entry
cannot land before the page (bullet one), so between the two merges the page is
on `main` with no nav line — and that is the state the nav gate is built to
fail. Requiring it would mean no ADR and no docs page could ever land, because
each side is waiting for the other. Under the ruleset that required it the
deadlock was latent rather than harmless: `main-protection` exempted the
repository's admins with `bypass_mode: always`, so the requirement **never once
bound anybody**, which is why nobody met it. It was deleted rather than
reshaped; its payload is in the commit that deleted it — *Fold the two rulesets
into one, and record why the docs job is not among them* — so restoring it
verbatim is one `gh api -X POST repos/digline/digline/rulesets` call.

And the correction that finding turned up: **merging here first *is* seen by the
nav gate, contrary to what this section used to say.** The pull-request build is
`make preview`, where `MKDOCS_OMITTED_FILES=info` lets a page with no nav line
through — but `ci.yml`'s step *The nav gates, where they may not skip* then runs
`test_every_adr_has_a_page_in_the_site_nav` with `DIGLINE_SITE_REQUIRED=1`
against a fresh clone of the site, precisely because the preview build lets it
through. So `docs` is red on the pull request that adds the page, one merge
earlier than this file used to claim, and stays red on `main` until the site
entry lands. That blocks no merge (it is not required), no release and no
deploy: a failed site build does not deploy, and the live site keeps serving what
it already had. Close the window, then re-run `docs`.

**The open piece that would let the check be required again**, named here
because deleting a ruleset should not read as giving up a protection when what
it removed was an unusable one. Teach the pull-request nav gate to tolerate a
page **added by the pull request under test** while still failing for a
pre-existing page with no entry — the diff against the base ref is what
separates the two, and only the second is somebody's omission. The deadlock goes
with it and `docs` can join the required list. Not started, and it is not a
release step.

**What the requirement covers, and what it does not.** It covers the files this
repository sends to the site — `docs/`, `CHANGELOG.md`, `ROADMAP.md`,
`docker/README.md`, `examples/*/README.md` — and it refuses what `--strict`
refuses in them: a relative link that resolves on GitHub and not on the site, a
dead anchor, a nav entry pointing at nothing, a hook's `PluginError`. It does
**not** cover the site's own orphan pages: `omitted_files` is `info` on a pull
request here, and a page of digline.dev's that no nav entry lists is
digline.dev's `Build` to catch, not this one. Three site builds broke on
2026-09-22 — ADR 0028 with no nav entry, a chapter that grew the Handbook, and
a relative `SECURITY.md` link in the changelog — and all three came from this
side of the line.

**When the site is red for its own reasons.** The `docs` job checks out
digline.dev's default branch as it is, so a site that cannot build turns `docs`
red on every pull request here. That blocks no merge — `docs` is not a required
check, for the reason above — but it hides the next real red behind a known one,
so repair the site first: nearly always the right fix, and usually a minute.

**There is no way round a red required check, and there is not meant to be.**
This paragraph used to offer `gh pr merge --admin`, over a `RepositoryRole:
always` bypass kept for the purpose. That bypass is gone: the ruleset's
`bypass_actors` is empty, and `--admin` is refused like any other merge. When
a `gates` check is red, the remedy is to fix what reddened it —
the code, or the check if the check is wrong — on a branch, through a pull
request, like every other change. Suspending the requirement is not a remedy
either: it is the thing nobody remembers to restore.

This paragraph exists because the rule was stated backwards for three days
running, from a memory that had recorded it correctly and was read the wrong
way round. The direction is not intuitive — the repository whose required
checks are *blind* to the site is the one that has to move first — so it is
written down here rather than carried in anybody's head.

**A change to a page that already exists is not queued here.** This list is
for new pages, which need their three entries before the site's strict build
accepts them. A page the site already has needs no entry, so a change to it —
a Status line changed by an acceptance, say — never appears on this list. It
still reaches the public only with the site's next deploy, and a merge here
does not start one: follow it with a push to the site's `main`. When the site
has nothing to change, that push is an empty commit (`git commit
--allow-empty`), and it reaches `main` the way every change there does, through
a pull request, since the site's `main` takes no direct push. A manual run of
the site's workflow builds and does not publish, so it does not serve. See
#521.

**Nothing is queued, read on 2026-10-13.** Read off `digline.dev`'s
`origin/main` at `9b7bfc2` rather than remembered — every `docs/` page and
every ADR on this repository's `main` at `ecf941e` carries all three
entries there: the `nav` line, `PRODUCT` in `tools/hooks/seo.py`,
`DESCRIPTIONS` in `tools/hooks/llms.py`. Checked by finding each page's
`product/` path in each of the three files.

0.15.1, 0.15.2 and 0.15.3 added no page between them: 0.15.2 and 0.15.3 amended
ADR 0012, and an amendment needs no entry because the page already has its
three. `docs/adr/0023` reached `main` with `a4c2aa6` on 2026-09-24, by a route
other than the `capture` branch, and has its three entries on digline.dev.

This paragraph was dated *0.15.0* while the tree was at 0.15.3, which is the
rot it warns about two lines below: three releases passed and the sentence
still read as current. It was replaced on 2026-10-10, when ADR 0048 queued the
first line since, and it now names the commits it was read at, not a release.

The next page added goes in this list with its destination, and comes out of it
when the site has it: **three lines each**, per the table above, in three files.
Check it the way the sentence above was checked — `git show origin/main:<file>`
in `digline.dev`, not from memory, because this list is exactly the kind that
rots quietly once it stops being true.

**A failure here is not a re-tag.** The site job is the last step of
`publish.yml` and runs *after* PyPI, so a docs defect discovered at that point
leaves the packages correct and the site describing the version before them.
Fix it on `main`, then re-run the failed `site` job. v0.3.0 went out that way.

**The three nav gates run in CI now, and may not skip there.**
`tests/test_docs_pages.py`, `tests/test_adr.py` and `tests/test_examples.py`
each carry one check that reads digline.dev's `nav`, and `tests/_site.py` skips
them wherever the site is not on disk — which was everywhere in CI, since the
`gates` job clones no site. Ten skipped at the bottom of a green run is a
silence, not an absence: nothing anywhere had checked that a page carries its
nav line. The `docs` job, which clones the site to build it, now runs those
three by node id with **`DIGLINE_SITE_REQUIRED=1`**, under which a skip is a
failure — and beside them a control that points the config at nothing and must
fail, because a gate whose whole value is that it refuses to skip has to be
shown refusing. `tests/test_releasing.py` holds that list to every test that
reads the site config, so a fourth cannot be written and quietly skip forever.

Locally nothing changes: without digline.dev beside the repository the three
still skip, and the skip now says what went unverified rather than only how to
fix it. Set `DIGLINE_SITE_CONFIG` to run them, or do not; the variable that
forbids the skip is set in one job, deliberately.

CI also runs the gates on **3.12, 3.13 and 3.14**. One locally is enough before
a tag — the others are what CI is for — but a failure on one version alone is
a real failure, not a runner quirk. #365 was a defect on 3.14 alone.

## The two tag shapes

| Tag | Means |
|---|---|
| `v0.1.3` | a **workspace** release, led by the core |
| `digline-bedrock-v0.1.0` | a **single package**, on its own version line |
| `pytest-digline-v0.1.1` | the same shape — the package need not be named `digline-*` |

The named shape is **`<package>-v<version>`**, and the workflow's trigger has to
say so. It used to say `digline-*-v*`, which was true for as long as every
package was called `digline-something`. `pytest-digline` inverts the prefix —
that is the convention a pytest plugin is discovered by — so its first tag,
pushed on 2026-09-10, matched **neither** pattern and `publish.yml` never ran.
A release that silently does nothing is worse than one that fails: there is no
red to look at, no job to open, and the first sign is a package that never
appears on the index. Nothing was spent; the pattern became `*-v[0-9]*` and the
tag was deleted and re-pushed.

**Check the run started.** After pushing any tag, confirm `publish` is actually
queued before walking away — `gh run list --limit 3`. It is the one failure in
this file that produces no signal of its own.

Version numbers are per package and they collide: `digline-bedrock` at 0.1.0 has
no `v0.1.0` left to take, because that tag released the core in its own first
version. The named shape exists for exactly that, and it is checked more
strictly — `digline-bedrock-v0.1.0` verifies that *that* package is at that
version, where `v0.1.3` only asks that somebody in the workspace is.

Tags are annotated, with the released versions as the subject:

```sh
git tag -a v0.1.3 -m "digline 0.1.3, digline-anthropic 0.1.1, digline-openai 0.1.0"
git tag -a digline-bedrock-v0.1.0 -m "digline-bedrock 0.1.0"
git tag -a pytest-digline-v0.1.1 -m "pytest-digline 0.1.1"
git push origin <tag>
```

**The tag names the occasion; it does not decide the content.** Every package is
built on every tag, and `select_unpublished.py` uploads only what the index does
not already have. So a plugin-only tag publishes only that plugin — because
everything else is already released, not because the tag said so.

### Tag the merge commit, and nothing else

**The tag goes on the merge commit of the release pull request, once it is on
`main`.** Not on the release commit on its branch, not on a branch head, not on
anything `main` does not contain. `main` is protected — a pull request, the three
`gates` checks on the ref — and a tag is not: before this rule a tag on an
unmerged branch would have built, uploaded and spent the version number from
code no gate had passed.

```sh
git fetch origin
git log --oneline -1 origin/main        # main's tip, not always the release PR
git merge-base --is-ancestor <sha> origin/main && echo on-main
git tag -a v<version> -m "<every package the run publishes>" <sha>
git push origin v<version>
```

*Corrected 2026-10-18, the rule above kept as written.* The comment beside
`git log` read *"the merge commit of the release PR"*, which said that `main`'s
tip is that commit. It is only while nothing has landed since. On 2026-10-18 it
was not: #604 and #605 merged after #603, the release pull request of
pytest-digline 0.3.0, and a tag on the tip would have published digline-mcp
0.6.0 beside it. Before that tag, `tools/tag_names.py "pytest-digline 0.3.0"`
run on the tip named the two packages and exited `1`, and on #603's merge
commit named one and exited `0`. **Nothing would have stopped a tag on the
tip.** `tag_names.py` is run by hand: no step of `publish.yml` or
`docker-publish.yml` runs it. And the check below admits the tip, because the
tip is an ancestor of `origin/main`. **The rule is the merge commit of the
release pull request. The command only reads the tip, and when the tip is not
that commit, it is found from the pull request**
(`gh pr view <N> --json mergeCommit`) and tagged instead.

**`publish.yml` and `docker-publish.yml` refuse any other commit.** Their first
job, `on-main`, runs `.github/on_main.py`, and every job that builds or publishes
waits for it (`tests/test_release_from_main.py` fails if one does not — including
a job added later, which is recognised by what it does, not by its name). What
it actually checks is *is the tagged commit an ancestor of `origin/main`*; that
also admits the release branch's head once the pull request has merged, and an
older commit on `main`. The rule above is stricter than the check, on purpose:
the merge commit is the one `gates` ran on as `main`.

It does not refuse over a race. A commit that is not on `main` yet is fetched
again, then looked up with `GET /repos/digline/digline/commits/<sha>/pulls`, and
only then refused, with one of three messages. Each names the tag and the SHA:

| The red says | It means | Do |
|---|---|---|
| `not on main` | no pull request into `main` carries the commit, or only one closed without merging | the tag is wrong: re-do it on the merge commit (*Re-doing a tag* below) |
| `head of open PR #N: merge it, then tag the merge commit or re-run` | the tag went on before the merge | merge #N; then either re-run the failed workflow — the tagged commit is now on `main` — or re-do the tag on the merge commit, which is the rule |
| `on merged PR #N but main does not show it yet: re-run` | the merge and the tag raced, and `main` had not propagated | re-run the failed jobs (`gh run rerun <id> --failed`); nothing needs re-tagging |

A false red is the moment somebody is tempted to switch a guard off. None of the
three is a reason to: each says what to do instead, and none of them needs the
job removed.

**Exercised, and this line is what the check asked for.** It landed 2026-09-26
carrying an instruction to confirm the job on the first release after it and
then delete itself. That release was `v0.21.0`, and `v0.21.1` followed: in
both, `publish` and `docker-publish` each carry an `Is this commit on main?`
job that ran and passed — `publish` runs `36311430504` and `36319030686`,
`docker-publish` run `36319030731`. Read job by job, not from a run's rollup:
a green run whose job list lacks it is not the same evidence, which is the
whole reason the instruction existed. Confirmed on the way to 0.21.2, two
releases after it was owed.

**One exception**, for a security fix cut while `main` is ahead of the released
schema: *A security fix for a released minor, while `main` is ahead of its
schema*, below.

### Re-doing a tag

**Release tags are protected.** The tag ruleset `release-tags` on
`digline/digline` covers `refs/tags/v*` and `refs/tags/*-v[0-9]*` — the two
shapes `publish.yml` fires on, written as the `pypi` and `testpypi`
environments write them — with the rules `deletion` and `update` and an empty
bypass list. Creating a tag is free; deleting one or moving it is refused, for
everybody. A re-tag is therefore a change to the ruleset, and it is written here
because it is needed in the middle of a release that has gone wrong, which is
the worst moment to work it out.

**First: can it be re-done at all?** Only until the `pypi` job has uploaded. A
version on PyPI is spent, and a re-tag after that re-releases nothing — cut the
next version instead. Check the run's `pypi` job before touching anything.

```sh
repo=digline/digline tag=v<version>

# 1. Stop what the old tag started, so nothing publishes while you work.
gh run list --repo $repo --branch "$tag" --json databaseId,workflowName,status
gh run cancel <id> --repo $repo            # each one still running

# 2. The ruleset, as it is now. Keep the file: it is what step 5 compares to.
id=$(gh api repos/$repo/rulesets --jq '.[] | select(.target == "tag") | .id')
gh api repos/$repo/rulesets/$id > /tmp/release-tags.before.json

# 3. Suspend it, delete the tag, and restore it — in that order, with nothing
#    in between. Creating the new tag does not need the ruleset off.
gh api -X PUT repos/$repo/rulesets/$id -f enforcement=disabled --jq .enforcement
git push origin ":refs/tags/$tag"
gh api -X PUT repos/$repo/rulesets/$id -f enforcement=active --jq .enforcement
git tag -d "$tag"

# 4. Tag the merge commit, as above, and push it.
git tag -a "$tag" -m "<every package the run publishes>" <sha>
git push origin "$tag"
```

**5. Confirm the ruleset is back, by reading it — not by remembering step 3.**

```sh
gh api repos/$repo/rulesets/$id --jq \
  '{enforcement, rules: [.rules[].type], include: .conditions.ref_name.include, bypass: .bypass_actors}'
```

Expect `"enforcement": "active"`, `rules` `["deletion", "update"]`, the two
patterns above, and `bypass` `[]` — the same as `/tmp/release-tags.before.json`
said. A ruleset left disabled is the failure this step exists for: nothing
reddens, and the next tag is unprotected. Then `gh run list --limit 3` to
confirm `publish` started for the new tag.

Why suspend the whole ruleset rather than add yourself to its bypass list: a
bypass entry is a line somebody has to notice is still there, and the state to
check afterwards is then a list; `enforcement` is one word, and step 5 reads it.

### A tag whose publish stops before PyPI

*Added 2026-11-09 (P-1618), from v1.1.0.* **The shape:** the `testpypi` job
uploaded, then a check after the upload went red, and `pypi` was skipped. The
version is spent on TestPyPI and free on PyPI, and the tag is on `main`. On
v1.1.0 that check was *The core against every plugin PyPI serves*:
digline-mcp 0.8.1, whose range admitted the release, raised `TypeError`
beside it.

**The tag stays, and the release takes the next number.** *Re-doing a tag*,
above, re-releases the same version, and here it would prove nothing.
`select_unpublished.py` skips what TestPyPI already serves, so the run of a
re-done tag would upload nothing there, and its install would take the broken
file TestPyPI kept. A green on that run would be about the old code. So:

1. **Cancel what the tag started and is still running.** That means
   `docker-publish`, which waits for a version PyPI will not serve
   (*Re-doing a tag*, step 1). `publish` has already ended red.
2. **Leave the tag where it is.** It names a commit on `main`, which is
   true, and deleting it is a change to the ruleset that buys nothing.
3. **Repair, and cut the next number**, a patch, in one release pull
   request, as *Before the tag: moving the number* and *the changelog* say.
   - The changelog's heading takes the new number.
   - The entry says, in its first lines, that the tagged version did not
     reach PyPI and why.
   - `RELEASED` keeps the tagged version, because the tag names it.
   - Every floor, `Shipped:` line and claim that named the tagged version
     as the release moves to the new one.
4. **Close the follow-up issue of the tag by hand.** `release-followup`
   opens one for it on the `publish` run's completion. It cannot tick *the
   reviewer gate*, because no approval was ever asked for: the run never
   reached `pypi`. And no later run will tick it, because the run that
   would is the tag's own `publish`, which does not run again. Close it once,
   with a comment that names the `publish` run, the step that stopped it, and
   the release that took the next number. That is the rule
   `.github/release_followup.py` already gives for a release whose reading
   was not kept. Once it is closed, no run asks about that release again,
   because a run asks only about its own release and about the ones whose
   issue is open.
5. **Record it in the Status block**, under the tag, as a tag that never
   reached PyPI.

v1.1.0 is the instance. Its follow-up is #971, its `publish` run is
`42639021156`, and 1.1.1 took the number (#972).

### A security fix for a released minor, while `main` is ahead of its schema

*Added 2026-12-19 (P-1971). No release has taken this road.* Once a schema
bump is on `main`, a patch of the released minor cannot be cut there: `main`
writes a schema no release reads. This is how such a patch goes out, for a
security fix and nothing else. **While a train is on its integration branch it
is not needed**: `main` is still the released minor, the patch is cut there, and
`main` is then merged into the train. It is for a bump that is on `main` with
its release not yet out. Below, `<minor>` is the released line, `<fix>`
the patch to cut and `<train>` the version `main` already names.

**Only while `<minor>` is the newest release.** On a tag push
`docker-publish.yml` always moves `latest` to the image it builds, and the
site's `sync-docs.sh` refuses a tag that is not the latest release. With a newer
minor out, cut the fix on that one, which is what `SECURITY.md` supports.

**What was tried, and what was not.** On 2026-12-19, in a local clone with a
local origin: steps 1, 4, 5 and 7, `on_main.py` before and after step 4, and
the test named below, with one plain commit standing in for the pull requests
of step 2. Everything GitHub does here was read in the workflows and in the
rulesets, and not run: a pull request into a branch that is not
`main`, its merge, and the two publish workflows on such a tag. The first
release to take this road corrects this section with what it met.

1. **The branch, `release/<minor>`**, from the last commit of `main` that
   still writes the schema `<minor>` reads: the first parent of the merge that
   moved it. Check that it holds nothing users would get beside the fix:

   ```sh
   git diff --stat v<last release> <commit> -- src packages docker pyproject.toml
   ```

   If that prints anything, start from the tag `v<last release>` instead.
2. **The fix, the bump and the release, as pull requests into that branch**,
   in the shape this page already gives them (*The bump and the release are two
   pull requests*). `ci.yml` starts on them: its `pull_request:` trigger has no
   branch filter.
   - **Nothing enforces their checks.** The ruleset that requires them, and the
     merge queue, cover the default branch only. Read the four checks `main`
     requires on the head, then merge that head and no other:
     `gh pr merge <N> --merge --match-head-commit <sha>`.
   - The `docs` job, which is not one of the four, builds against digline.dev's
     own `main`. It is red if the nav there already lists a page this branch
     does not have, and so is the site's build of the tag.
3. **Do not tag yet.** `publish.yml` and `docker-publish.yml` start with
   `on-main`, which asks whether the tagged commit is an ancestor of
   `origin/main`. The merge commit of the release pull request is not one until
   step 4 has landed, and a tag put on it now is refused.
4. **Unite it with `main`, on a branch of its own.** Branch from
   `release/<minor>`, merge `main` into it, resolve, and open that pull request
   into `main`, through the queue like any other. Not from `release/<minor>`
   itself: a merged head branch is deleted, and the next fix would not find it.
   - **Every number stays `main`'s**: `pyproject.toml`, `uv.lock`, the files
     step 2 of *Before the tag: moving the number* lists, and the schema.
   - **`CHANGELOG.md` keeps both entries**, `<train>` — unreleased — above
     `<fix>`, dated.
   - **The `<fix>` row of `RELEASED` is left out** of
     `tests/test_example_caps.py`. The required check *The old readers* fails
     on a row whose tag does not exist, and excuses only the version
     `pyproject.toml` names, which here is `<train>`.
   - The fix itself is adapted to `main`, with its test.
5. **Tag the merge commit of the release pull request on `release/<minor>`**,
   once step 4 reads `MERGED`. This is the one case where the tag is not on a
   merge commit of `main`'s own line: that line holds `<train>`, and a tag there
   would build the wrong version. `on-main` admits it, because step 4 made it
   an ancestor. `publish` and `docker-publish` run from the tagged commit, and
   the click on `pypi` is a person's, as always.
6. **Ask for the follow-up by hand.** `release-followup` reads its version from
   `main`'s `pyproject.toml`, which names `<train>` and has no tag, so on its
   own it asks about nothing:
   `gh workflow run release-followup.yml --ref main -f version=<fix>`.
   The `ci` run that follows `publish` is on `main`'s tip, and its example legs
   wait for `<train>` on the index: a red there says nothing about `<fix>`.
7. **Put the `<fix>` row in `RELEASED` on `main`**, with the follow-up's pull
   request, now that the tag exists.

### Plugins ride the core tag, and the annotation names them

That sweep is **intended**: it is how a family ships in one run, and `v0.15.0`
used it deliberately to release digline with three plugins at once. A plugin
gets a named tag of its own when it needs a release of its own — between core
releases, or at a version the core is not moving to.

**What is not optional is naming them.** A tag is a signature, and the
annotation is the only place the occasion is recorded in a ref. So the message
lists **every package the run will publish, at its version**:

```sh
git tag -a v0.15.0 -m "digline 0.15.0, digline-anthropic 0.5.2, digline-openai 0.5.1, digline-bedrock 0.5.1"
```

Run the check before tagging, with the message you are about to use:

```sh
uv run tools/tag_names.py "digline <version>, digline-anthropic <version>"
```

It reads every workspace `pyproject.toml`, asks the index (the JSON API, not
`/project/<name>/<version>/`, which answers 200 for anything) which of those
versions it already serves, and prints what the run will upload. It exits
non-zero when the message names fewer packages than the run publishes — and
also when the run would publish **nothing at all**, which is a tag nobody
should cut and the shape a re-tag of an already-released version takes.

This is the same move as the counts at the `[GATE]`: a number read out loud
rather than a memory trusted. `tests/test_tag_names.py` covers it offline, with
`v0.17.0`'s real message as the control that must fail.

**Its answer depends on what PyPI serves, so read it after the previous
package is served.** A reading taken while the release before it is still
unpublished counts that release too. *Observed 2026-10-28:* run for
digline-bedrock 0.7.0 while digline-anthropic 0.7.0 was not yet on the index,
it said *"this run will publish 2 package(s)"* and named both. Read again once
PyPI served anthropic, it named bedrock alone.

### Not built: a package whose text moved under a version the index serves

**`tag_names.py` asks which *versions* the index lacks, so it cannot see a
package whose shipped files changed while its version did not.** Such a package
is served already, the run uploads nothing for it, and the new text reaches
nobody who installs it. The version-literal gate cannot see it either: it
watches numbers, not what the numbers ship.

It happened on the way to `v0.21.0`. `digline-mcp`'s `list_runs` playbook
stopped letting an agent run `digline migrate` (d8cbbeb) after 0.4.0 was on
PyPI, and the version stayed 0.4.0. Run against that tree, `tag_names.py` listed
`digline 0.21.0` alone and exited 0, while the changelog said every agent-facing
surface carried the change. It was caught by reading, and 0.4.1 was cut for it.

**The proposed check**, in `tag_names.py` because that step already talks to the
index and already runs before every tag: for each workspace package whose
version the index serves, download that wheel, build one from the tree, and
compare the importable files — the wheel minus `.dist-info`. Any difference
refuses the tag and names the files. **On that tree it would have named
`digline_mcp/descriptions.py`**, and that is the control that must fail when it
is built: at `bc8eb16`, the first parent of `v0.21.0`'s commit, `digline-mcp`
still says 0.4.0 over the new text, and the check has to refuse there.

- **The built wheel, not a git diff.** A diff against the tag that published a
  version needs the tags, which a shallow CI clone does not have, and it needs
  the prose *Published by … tag* line to find the tag at all.
- **`.dist-info` is reported and not refused.** A change there alone is
  metadata, and metadata rides a package's next real release rather than
  earning its own.

Until it is built, the check is a person: before tagging, for each package
`tag_names.py` does **not** list, ask whether anything under its `src/` changed
since the tag that published its version.

**A change that alters nothing that runs and nothing a user reads rides the
package's next real release, and is not re-decided at every tag.** The
condition decides it, not the size of the diff. The typical case is a type
annotation, or an import under `TYPE_CHECKING`, in a module with
`from __future__ import annotations`. The installed code behaves identically,
and nothing a user reads changes. Such a change goes in the list below once,
with its package and its commit. At each later tag the check above only
confirms that the diff since the publishing tag is still exactly that. **Any
other change under that `src/` reopens the question**, and so does a change
that turns out to reach a message, a docstring a tool prints, or anything
executed. It is the same rule `.dist-info` follows above, applied to source
text: a release has to be earned by a change a user can meet.

Ruled 2026-09-30, after four releases in a row had given the same answer to
the same diff: v0.22.0, v0.23.0, v0.24.0 and v0.24.1.

Carried today: **`pytest-digline` 0.7.0**, published by
`pytest-digline-v0.7.0`. `1105ae9a`, of 2026-12-07, added four comment lines
to `plugin.py`, in `_failing`, saying that from digline 1.6 such a delta's
outcome is `not_compared` and the flag still reads it. Nothing that runs
changed and nothing a user reads. *Entered 2026-12-11, cutting 1.7.1*: the
diff was there at the cuts of 1.6.0, 1.6.1 and 1.7.0 too, and none entered it.
It rides `pytest-digline`'s next real release.

The list's first entry was `pytest-digline` 0.2.0,
published by `v0.19.0`: `1653ce6` changed `plugin.py` on two lines, an import
under `TYPE_CHECKING` and one annotation. It rode `pytest-digline` 0.2.1, a
real release for the refusals the delta-pass over 0.25.1 found, and came out
of this list then, as the entry said it would.

### A floor names a core version, so the core publishes first

**Not negotiable, and it is an ordering rule rather than a waiting one.** When a
plugin's `digline>=` floor names a core version, that core is published before
the plugin — or a user installs a plugin whose floor names a version that is not
there, and `pip` refuses to resolve it. The tag sweep above already does this
when both ride one tag: the core uploads in the same run and the index waits
cover propagation. What the rule forbids is the other shape — a plugin released
on a named tag of its own, ahead of the core release its floor points at.

The floor gate (`tests/test_plugin_floors.py`) catches the floor that is too
*low*. Nothing in this repository can catch a floor that is correct and
published too *early*: the failure is about which versions the index serves, and
no test here asks the index that question. This paragraph is the control.

It is why a floor may not name a release that does not exist yet, which
`packages/digline-mcp/pyproject.toml` says beside its own floor.

### digline-mcp's registry entry moves with its version

`packages/digline-mcp/server.json` describes the package to the official MCP
registry under `dev.digline/digline-mcp`, and it names digline-mcp's version
twice: `version` and `packages[0].version`. **A release of digline-mcp moves
both, in the same commit that moves its `pyproject.toml`.**
`packages/digline-mcp/tests/test_server_json.py` fails until they agree, and it
holds the README's `mcp-name` line to the manifest's `name` beside them.

The registry verifies the entry against that exact release on PyPI, by reading
`mcp-name` in its description. So the entry is published only **after** PyPI
serves the version, and a release that does not publish digline-mcp leaves the
registry alone. The `mcp-registry` job in `publish.yml` publishes it after the
`pypi` job, on any tag whose `server.json` version the registry does not yet
hold. It runs only on the tags that can carry digline-mcp, `v*` and
`digline-mcp-v*`, which are the environment's two tag rules; on any other
named tag it is skipped, never red. It first waits for PyPI's `/pypi/digline-mcp/<version>/json`, which is the
page the registry reads, and refuses if the `mcp-name` line is not in it. A red
there needs no re-tag: the packages are on PyPI, so re-run the job. A registry
entry cannot be changed once published, so a wrong one is corrected by the next
release, not in place.

**Moving the `mcp-publisher` pin means re-reading one function.** The job retries
the publish only when the registry says PyPI answered 404, recognised by its
exact text, which `.github/mcp_registry.py` quotes from `pypiVersion404Error` in
the registry's `internal/validators/registries/pypi.go` at the pinned tag. A new
pin moves `PUBLISHER_VERSION` there too, and `tests/test_mcp_registry.py` fails
until it does; then re-read the function at the new tag. A text that drifted is
not retried, so the failure is a red to read, never a silent loop.

### Four releases that no ref names

Recorded here because the repository cannot answer it in refs, and **not**
backfilled: pushing a tag runs `publish`, and a run against versions the index
already serves is a run whose green means nothing. Read from PyPI's upload
timestamps, which are the only surviving record.

| package | version | uploaded (UTC) | carried by | that tag's message |
|---|---|---|---|---|
| `digline-anthropic` | 0.5.0 | 2026-09-15T14:57:35Z | `digline-openai-v0.5.0` | `digline-openai 0.5.0` |
| `digline-bedrock` | 0.5.0 | 2026-09-15T14:57:36Z | `digline-openai-v0.5.0` | `digline-openai 0.5.0` |
| `digline-anthropic` | 0.5.3 | 2026-09-20T09:43:57Z | `v0.17.0` | `digline 0.17.0` |
| `digline-openai` | 0.5.2 | 2026-09-20T09:43:58Z | `v0.17.0` | `digline 0.17.0` |

**And the same defect runs the other way, in the same window.**
`digline-anthropic-v0.5.0` and `digline-bedrock-v0.5.0` were cut *after* their
packages were already on the index — 14:59:35Z and 15:04:51Z against uploads at
14:57 — so both runs **published nothing, and both went green**. A release
ceremony was performed, a ref was written, `publish` ran to completion and
reported success, and not one file moved.

Read together with the four above, that is one defect with two faces. Above, a
tag published more than it named; here, a tag named something and published
nothing. In both the ref and the message stopped describing the run, and in
both the green said only that the machinery had executed — never that it had
done the thing the tag claimed. A green that cannot distinguish "uploaded four
packages" from "uploaded none" is not evidence about either.

`tools/tag_names.py` refuses **both** directions — a message naming fewer
packages than the run will publish, and a tag whose run would publish nothing
at all — and that is what makes it a gate rather than a reminder. A check that
caught only the omission would have let these two through with the same
meaningless success they already had.

And the habit did work twice: `v0.15.0` named all four packages it carried, and
`v0.15.3` named `pytest-digline 0.1.6` beside the core. It was a habit rather
than a rule, which is why it lapsed at `v0.17.0`, and why it is a check now.

## Before the first tag of a *new* package

**Configure its pending publisher on TestPyPI *and* on PyPI.** Both, before
pushing the tag.

A package that has never been released has nothing for trusted publishing to
attach to, and the failure comes at the *end* — after the build, after the
checks, after TestPyPI — with a version number spent on one index and not the
other. This is not something the workflow can check for you: it is a setting in
an account.

**And wire it into `publish.yml` in the same pass.** A pending publisher with no
job to claim it is the same failure one step later: the tag builds nothing, and
nobody notices until somebody tries to install the package.

### `digline-mcp` was the first package this section was ever about

It was written after `digline-bedrock` and had never been exercised — every
release until then was a version bump of packages that already existed on both
indexes, so the section read as advice for a hypothetical. **v0.6.0 was the tag
that exercised it**, and it is history now rather than a plan. What was done
before that tag, in this order:

1. pending publisher on **TestPyPI**, for `digline-mcp`;
2. pending publisher on **PyPI**, for `digline-mcp`;
3. the **two hardcoded lists** in `publish.yml` updated. Discovery, `uv build
   --all-packages`, `select_unpublished.py` and both upload steps were
   glob-driven and picked a new package up on their own — the wiring that was
   *not* automatic was the post-publish check that installs from the index:
   the `pip install …` line and the `import …` line beside it. A package
   missing from those two lines was published and never verified, which is the
   failure that looks like success;
4. only then the tag.

The order matters and the first three are not reversible by a re-run: a spent
version number stays spent.

**Step 3 no longer exists, since 0.7.2.** `.github/dist_manifest.py` reads the
roster out of `dist/` — the wheels this tag just built — and writes the three
shapes the verification steps need: exact pins for the real index, unversioned
names for TestPyPI, and module names for the import check, which
`.github/verify_imports.sh` then imports one at a time. There is no list to
edit, so there is no list to forget. Both scripts refuse to run on an empty
roster rather than pass having checked nothing.

So the standing procedure for the next new package is **the two pending
publishers, then the tag**. Those are still settings in an account and still
not reversible by a re-run, and they remain the part of this section that no
amount of scripting can check for you.

## The secrets

Two, and each is read on the one step that needs it. This heading said *The one
secret* until `MCP_PRIVATE_KEY` came with the `mcp-registry` job; error messages
in `publish.yml` cite it by name.

### `MCP_PRIVATE_KEY`

A secret of the **`mcp-registry` environment**, not of the repository.

| | |
|---|---|
| What | the ed25519 private key, as 64 hex characters, whose public half is served at `https://digline.dev/.well-known/mcp-registry-auth` |
| Why | the `mcp-registry` job logs in with `mcp-publisher login http --domain=digline.dev`, and the key signs for **every** name under `dev.digline/`, not only digline-mcp |
| Where | Settings → Environments → `mcp-registry`. Deployment rule: **tags** `v*` and `digline-mcp-v*`, typed as tags, not branches. **What holds that perimeter is the rule and what reaches it, not a flag:** the tag ruleset refuses moving or deleting a release tag; `on-main` refuses a tagged commit `main` does not contain, and the job waits on it through `build`, `testpypi` and `pypi`; and the job's `if:` keeps it off every other tag. **`can_admins_bypass` is `false`, as on `pypi`.** GitHub counts the tag rule among the environment's deployment protection rules (the API lists it as `branch_policy`), and the flag is what stops an administrator from using *Start all waiting jobs* to force a job past those rules. *Not measured here:* GitHub documents that bypass only for a job in a *Pending* state, and does not say whether a job on a tag the rule refuses ever waits or fails at once, so whether the flag ever applies to the tag rule is not known. Either way an administrator can still edit the rule itself in Settings, and nothing here prevents that. No required reviewer, by ruling: the entry is `server.json` at the tag, already through a pull request and `test_server_json.py`, so the click would inspect nothing |
| Expires | never. **A rotation is two changes together**: the new key here and the new public half in digline.dev's `.well-known/mcp-registry-auth`. One without the other fails the next login |
| Known limit | `login http` takes the key only as `--private-key`, so it is in the process arguments on the runner while the login runs. Accepted on a runner that lives for one job; GitHub masks it in the log. Asked upstream for an environment variable or a file: [modelcontextprotocol/registry#1704](https://github.com/modelcontextprotocol/registry/issues/1704) |

A red at the login needs no re-tag either: set or fix the secret, re-run the job.

### `DIGLINE_DEV_DISPATCH_TOKEN`

A repository secret on `digline/digline`.

| | |
|---|---|
| What | fine-grained PAT, **Contents: read and write on `digline/digline.dev` only** — nothing else, no other repository |
| Why | two jobs post a `repository_dispatch` to the site's repository: `publish.yml`'s `site`, on a release, and `site-docs.yml`'s `dispatch`, after a push to `main` that touched what the site reads (#521). A workflow's own `github.token` is scoped to *this* one |
| Where | Settings → Secrets and variables → Actions, and it is read on the step, not the job |
| Created | 2026-08-31 |
| Expires | **2027-09-01**, the 366-day maximum. They always expire: record the date here on every rotation — a year from now this row is the only warning you get |

It fails at the **end** of a release, after PyPI, and a failure there needs no
re-tag: the packages are published, and only the site is behind. Add or renew
the secret and re-run the failed job.

**It is read on `main` too, and that is where an expired token shows first.**
`site-docs.yml` reads it after every push to `main` that touched `docs/`,
`CHANGELOG.md`, `ROADMAP.md`, `docker/README.md` or an example's README, which
is most merges. Its step goes red rather than skipping when the secret is
missing or refused, so the day the token expires the next such merge is red,
usually long before a release. Renew the secret and re-run that `site-docs`
job: the site then builds from `main`'s tip, which carries every change since.

**A re-run replays the workflow file from the tag's commit, not from `main`.**
So a fix merged into `main` does not reach a re-run of an older release — for that
one, either the secret has to match the name *that* commit expects, or the
dispatch is sent by hand:

```sh
gh api repos/digline/digline.dev/dispatches --method POST \
  -f event_type=digline-release -f 'client_payload[ref]'=v0.2.0
```

**That shape is for a release, and only for one.** The site checks out
`client_payload.ref`, so the dispatch above rebuilds *the tag* — which is the
whole point when the tag is what went to PyPI and the site has to describe it.

To rebuild outside a release — docs edited on `main` after the tag, which is
the ordinary case — use `workflow_dispatch` instead:

```sh
gh workflow run docs.yml --repo digline/digline.dev
```

It carries no ref, and a checkout with no ref takes the default branch. Reach
for the release shape here and the build renders the tree **as the tag left
it**, then reports success: every edit made since is simply absent, and nothing
in the run says so. A `v0.4.0` rebuild sent an hour after the release would have
served the ROADMAP the tag carried, not the one on `main`.

## What CI proves about each index

Both indexes are now checked the same way: upload, then **install what was just
uploaded and run the quickstart against it**. The two steps are twins on purpose
— if one grows a check, the other should.

| Job | Index | Proves |
|---|---|---|
| `testpypi` | TestPyPI | the wheels are installable and the quickstart runs, *before* anything irreversible |
| `pypi` | PyPI | the index a user actually installs from serves this tag's versions |

The `pypi` half was missing until **0.7.1**. Every release before it verified
TestPyPI and took PyPI on trust, which is the wrong way round: TestPyPI is the
rehearsal and PyPI is the one somebody types. Two details in that step are load-
bearing and neither is obvious:

- **`--no-cache-dir`.** Minutes after the 0.7.1 upload, a warm pip cache still
  answered `No matching distribution found for digline==0.7.1` while PyPI's JSON
  API already served it. The cache is per runner and usually cold, so this is
  insurance against the day it is not.
- **Exact pins, read from `dist/`.** Without them a lagging index resolves the
  *previous* release, every command below succeeds, and the step goes green
  having proved nothing. That is not hypothetical: on the 0.7.1 release run the
  examples job did exactly this, and six of eight legs installed 0.7.0 and
  passed. The step also refuses to run when the glob matches no wheel, because a
  check that can pass by finding nothing is the vacuously green assertion
  `CLAUDE.md` decision 3 forbids.

`select_unpublished.py` copies rather than moves, which is what leaves `dist/`
whole for that step to read.

*Ruled 2026-10-18.* **Between the `testpypi` job and the `pypi` gate, the core
being released is run against every plugin PyPI serves. That check is the step
*The core against every plugin PyPI serves* of the `testpypi` job, which runs
`.github/plugins_against_core.py`.** *Corrected 2026-10-23, when #687 added that
step:* it said *"That check is owed at that point of `publish.yml`, and today
it does not exist"*, which was true until then. In a clean
environment: the core as TestPyPI serves it, which is the wheel the `pypi` job
will publish, and each plugin at the newest version PyPI serves. It holds for a
tag of the core: a tag of plugins alone puts no core on TestPyPI, so there is
no new core to run them against. Its result goes in the job summary beside the
counts that the amendment of 2026-10-04 (*After the tag: what to watch, and
what to ignore*) puts in front of the approver before the click. A user who
installs or upgrades the core gets exactly that pair, and nothing else tests
it. `tests/test_plugin_floors.py` looks the other way, from the plugin in the
tree to the core it needs, and the plugin in the tree is not the one users
have.
*Added 2026-11-14 (P-1683).* The check also runs before the tag, on every
pull request: `ci.yml`'s job *The core this pull request builds, against every
plugin PyPI serves* runs the same script with `CORE_FROM=dist`, the core
installed from the wheel the job builds, because the version a pull request
builds is on no index. A red there is a served plugin broken by the change.
It is not among the required checks, as `glyphs` is not: it reads another
index, and a plugin released elsewhere can turn it red on a pull request that
caused nothing. The step in `publish.yml` stays as ruled, the last word before
the gate.
*Added 2026-11-30 (P-1697, P-1722).* A second job asks the question that
job's install asks before it: `ci.yml`'s *Each package this pull request
builds, beside the others PyPI serves*. It installs every workspace package
at the version the tree declares, in one clean environment, from PyPI where
PyPI serves that version and from the wheel the job builds where it does not,
leaves out what `plugins_against_core.py excluded` classifies, and ends in
`uv pip check`. digline-anthropic-v0.10.0 is the case it exists for, below
in *Status*: digline-bedrock 0.8.1 required `digline-anthropic<0.10`, and
nothing before the tag had resolved the new version beside it. Measured
before it landed, on `0385d9fb` with uv 0.13.7: green as the tree stands,
and red with digline-anthropic built at 0.11.0 beside the served
digline-bedrock 0.9.1, which requires `digline-anthropic<0.11`. Read, not
required, for the same reason as the job above.

*Ruled 2026-10-23.* **Each plugin ends in one of three words, and only one is
red.** *works*: in the range it declares, and it works beside this core.
*excluded*: its newest served version caps digline below this core, which is
the cap doing its job and not a break; the summary says that this release owes
it a release, by the rule *The plugins, after this release* in *Before the tag:
moving the number*. *broken*: in its range, and it does not install or does not
work beside this core. Only *broken* fails `testpypi`, so `pypi` does not
start.

The plugins are tried in two ways, and each is declared:
- **pytest-digline and digline-mcp as their users run them**: a pytest session
  that names a suite, and every tool of the MCP server.
- **The three providers, digline-anthropic, digline-openai and
  digline-bedrock, by importing each package and building its public entry
  points, with no network and no key.** The break this check looks for is a
  signature, not a credential.

0.32.0 was released before this check was ruled, and both served plugins that
call the comparison broke on it. *Corrected 2026-10-23:* it said *"0.32.0 was
released without this check"*, which is true and reads as a debt it is not:
digline 0.32.0's wheel reached PyPI at 09:05:03Z on 2026-10-18, and the ruling
reached `main` with #605 at 12:49:35Z the same day. The releases that did go
out without it, after the ruling, are digline 0.32.1 (wheel on PyPI 2026-10-19
at 07:55:45Z) and digline 0.33.0 (2026-10-21 at 13:37:47Z), and on 0.33.0's tag
digline-mcp 0.6.2 and pytest-digline 0.3.1 (13:37:49Z and 13:37:51Z), which
have no tag of their own. Each time is the wheel's `upload_time_iso_8601` on
PyPI's JSON page for that version, and #605's is its `mergedAt`; its merge
commit, `6b3b200`, carries 12:44:30Z, when the queue built it. 0.32.0 made `declared` a mandatory argument of
`headline`. The changelog declared the break for *"a program that calls
digline's functions"*, and two of those programs were ours, each declaring
`digline>=0.31.0` with nothing above it:
- **pytest-digline 0.2.4** stopped every session that named a suite with
  *"TypeError: headline() missing 1 required keyword-only argument:
  'declared'"*, and pytest exited `3`. Under `--digline-run` the target had
  already been called and the run written.
- **digline-mcp 0.5.0** answered its `compare` tool with *"Error executing
  tool compare"*, over the same `TypeError`. Its other seven tools answered.

Both were found the same day, after the tag, by the delta-passes over the two
plugins. The scripts are in `private/delta-pass-plugins-2026-10-18-probes/`.
The repair is pytest-digline 0.3.0 and digline-mcp 0.6.0, each declaring
`digline>=0.32.0,<0.33`, and it reaches users with their two tags.

*Added 2026-10-18.* **After the `pypi` job, PyPI can serve a version that a
resolver does not find yet.** Measured twice that day, by the check in a clean
environment after each tag:
- **pytest-digline 0.3.0**, wheel uploaded at 13:06:48Z. `uv pip install
  pytest-digline==0.3.0` found no such version, after the version's JSON
  endpoint already served it, with the project's endpoint still naming 0.2.4
  as the latest. The simple index was next read at 13:08:37Z and listed it,
  and the next attempt resolved.
- **digline-mcp 0.6.0**, wheel uploaded at 13:13:48Z. The simple index listed
  it at 13:14:56Z, the install after that found no such version, and a retry
  at 13:15:19Z resolved.

So the check in a clean environment after a tag retries, and a failure on its
first attempt is not a missing publication. How long the index takes is not
measured here, and no wait is set.

## Signatures on the GitHub release

From the first release after 0.19.1, the last step of `github-release` attaches
a `.sigstore.json` for every file the tag put on PyPI. They are **PyPI's own signatures**, not new
ones: `pypa/gh-action-pypi-publish` makes a PEP 740 attestation for every
upload under trusted publishing, and `.github/release_bundles.py` turns the ones
signed from this tag into bundles, which `sigstore verify github --ref` then
checks against the file PyPI serves before anything is attached. What it is
for: OpenSSF Scorecard's Signed-Releases looks only at a release's files, and
until this it saw none. It is the one Scorecard check we can move; the others
that score low are capped by there being one maintainer.

**Signatures, never packages.** Somebody will propose attaching the wheels and
the sdist too, "for completeness". The answer is no, and this is why. The
packages would make a second place serving the same bytes as PyPI, and nothing
would notice the day the two diverged — and they already diverge, because
**every tag rebuilds every package and `hatchling` is unpinned**
(`requires = ["hatchling>=1.27"]`), so the same version number can be built
from different source. Measured on 2026-09-24 by rebuilding `v0.19.1` and
comparing against PyPI's digests: the two files that tag published (the core's
wheel and sdist) came out identical, and of the ten older plugin files it
rebuilt, four did not — three
because the builder moved (`Generator: hatchling 1.32.3` on PyPI, `1.32.4` in
the rebuild), one because `digline_bedrock-0.5.1.tar.gz` now carries a test
added after 0.5.1 shipped. That is true whether or not anything is attached,
and it is the reason `dist/` is authoritative **only for the files its own run
uploaded**: the script reads `dist/` for names and versions, never for bytes. A
signature names the served file by digest and leaves PyPI the only place that
serves it, so the invariant "the release holds the bytes PyPI serves" never
comes into existence and nothing has to guard it.

Which files are this tag's is read from the signing certificate, which names
the ref the upload ran from — not from `to-publish/`, which a re-run finds
empty. The script **refuses**:

- **an empty list.** A job that attaches nothing and passes is the check that
  cannot fail, and the release would go out unsigned with a green on it.
  Anticipated rather than discovered.
- a file at the tag's own version with no attestation, or one signed from
  another ref;
- served bytes that do not match PyPI's own digest, or an attestation naming
  another repository or workflow.

A re-run writes the same bytes — `tests/test_release_bundles.py` pins it —
which is what makes `gh release upload --clobber` safe. **Safe for what it
uploads, not free:** it moves `publish` to a new attempt, and the approvals
endpoint forgets attempt 1. `release-followup` keeps its reading for exactly this
case; see *After the tag*, the reviewer gate.

**It waits for PyPI itself, because no other wait asks its question.** The
`pypi` job's wait (`await_index.py`) asks `/simple/`, which is what `pip`
resolves from. This script asks `/pypi/<name>/<version>/json` and then
`/integrity/…/provenance`, and the JSON page answered 404 behind `/simple/`
three times. On v0.21.0 that was ten seconds after the `pypi` job went green,
on v0.22.0 43 seconds after the upload, and on v0.23.0 36. *Corrected
2026-09-30: this said "twice", and v0.21.0's own Status entry records the
first.* Each time a single read took the 404 for an absence and refused, and the
re-run was what attached the signatures. So every read now asks again until it
answers or `TIMEOUT` (600 seconds in `publish.yml`) runs out, and it ends in
one of three words:
- **an answer**;
- **absent**, a 404 that held to the last read, which is refused as before;
- **unread**, an index that never answered, which exits **2** under *Signatures
  not judged*.

A re-run is the remedy for the third, and it is not a refusal, because nothing
was learned about the release. `tests/test_release_bundles.py` holds the wait
with a control: the same lagging index read once (`TIMEOUT=0`) is refused, and
the tests written for the wait fail against the script before it.

**Rehearsed by hand on `v0.19.1`, 2026-09-24,** before CI depended on it: two
bundles (the core's wheel and sdist), ten plugin files skipped by the tag that
published each (`v0.17.0`, `v0.15.0`, `v0.19.0`), both verified against the
served files, a control with the wrong ref refused, a second run
byte-identical, and the downloaded attachments identical to what was uploaded.

Not covered: a plugin released on its own tag has no GitHub release, so no
signature there; and Scorecard's 10 needs a SLSA `.intoto.jsonl`. Renaming a
bundle to that suffix would pass a check that reads names only, and is not
done.
*Added 2026-12-05 (P-1787):* the `.intoto.jsonl` now comes from a generator
that writes one, from the first workspace release after 1.5.1. See the next
section.

## Provenance on the GitHub release

From the first workspace release after 1.5.1, `publish.yml`'s `provenance` job
attaches **`<tag>.intoto.jsonl`** to the release: a SLSA provenance, signed
with this run's identity, that names the files the tag put on PyPI by digest
and says which workflow, at which commit, built them. **It is generated, never
renamed**: the file is the output of
`slsa-framework/slsa-github-generator`'s generic generator, and no bundle or
other file is ever given that suffix.

**Its subjects are the bytes PyPI serves.** `github-release` downloads every
file this tag put on PyPI, verifies each against PyPI's signature, attaches
the signatures, and then hashes those same downloaded files. A file with no
signature attached stops the job before anything is attested. `dist/` is never
read for the digests, for the reason in the section above: a rebuild can
differ from what was uploaded.

**Verify it** with [`slsa-verifier`](https://github.com/slsa-framework/slsa-verifier),
against a file downloaded from PyPI:

```sh
slsa-verifier verify-artifact digline-<version>-py3-none-any.whl \
  --provenance-path v<version>.intoto.jsonl \
  --source-uri github.com/digline/digline \
  --source-tag v<version>
```

**Why at a tag and not at a commit.** Every other `uses:` in the workflows is
a 40-character commit (`tools/actions.py`). The generator must be called at
`@vX.Y.Z`: `slsa-verifier` verifies a provenance by the tag of the generator
that wrote it, and the build fails at a shorter tag (the generator's README,
*Referencing SLSA builders and generators*, at the tag `publish.yml` calls). A commit pin would be
a provenance nobody can verify. `tools/actions.py` takes that repository at an exact version tag and
nothing else, and `tests/test_actions_pinned.py` holds the exception to it.
The cost, accepted when the job was added: OpenSSF Scorecard's
Pinned-Dependencies counts the call as unpinned while that release is not
immutable, which took the check from 10 to 9.

**Its permissions are its own.** `actions: read`, `id-token: write` and
`contents: write`, on that job alone, which is what the generator asks of its
caller. No other job gains anything.

**What it moves, and how slowly.** Scorecard's Signed-Releases scores each of
the last five releases, 10 with provenance and 8 with signatures alone, and
takes the floor of their mean. The releases before this job keep their 8, so
the check reads 8, 8, 9, 9 and then 10 across the next five workspace
releases.

**A re-run.** The generator attaches the file under the same name. Whether it
replaces an asset already there has not been tried; if a re-run of
`provenance` refuses because the file exists, delete that one asset from the
release and re-run the job.

**Not covered:** a plugin released on its own tag has no GitHub release, as
above, so no provenance either.

## Every install in `publish.yml` is pinned to its bytes

*Added 2026-12-05 (P-1787).* The four installs that verify a tag (each wheel
on its own and each plugin beside the core, in `build`; the roster from
TestPyPI and from PyPI) run under `pip install --require-hashes`, from a file
`.github/hashed_requirements.py` writes. It pins:
- the workspace wheels to the digest of the file this run built;
- the roster to every digest the index lists for that version;
- every third-party package to the version and hashes `uv.lock` holds.

Its docstring says why the closure of each package, and nothing wider, is
installed. Two consequences to know when reading a red:
- **The third-party versions are the lock's**, not the newest the index
  serves. The newest are what `ci.yml` installs on every pull request.
- **A requirement the lock does not hold fails the install.** pip names it
  under *Hashes are required in --require-hashes mode*. In `pypi`, that and a
  digest that does not match stop the retries at once, with their own error,
  because a re-run gives the same answer.

## The index race

**An upload returning 200 is not the index serving the file.** `publish`
uploads, and its consumers start the moment it completes. So the first
`pip install` after a tag is structurally early.

**The rule.** Every place `pip` resolves the index from gets its own wait. The
wait runs there, beside the install it protects. It asks exactly what `pip`
asks. It **never retries**: it waits for these exact files and names what is
missing.

**Reading a red:**

| The red says | It means | Do |
|---|---|---|
| `/simple/digline/ is served and lists 41 file version(s), none at 0.13.0` | propagation, or a version that was never uploaded | before `pypi` has uploaded, the expected red (*After the tag*); after it, check the `pypi` job's log lists the file, and re-run only if it does |
| `/simple/digline-mcp/ answered 404 — a project that has never been published, or a name that is misspelled` | a package **new to the index**, or a misspelling | check the spelling; for a new package, see *Before the first tag of a new package* |
| `served` for every pin, then `No matching distribution found` from `pip` in the same `RUN` | the wait and `pip` got different answers | `gh run rerun <id> --failed`, read the log, and see *The diagnostic* below |
| `No matching distribution found` from `pip`, with no `the index at … must serve` above it | a consumer with no wait | add one: see *Applying it* |

A green run proves a wait ran only if its `served` lines are in the log.

### Why each clause

- **A wait, not a retry.** A bare retry cannot tell *not yet propagated* from
  *genuinely missing*: a typo'd pin, a version that never uploaded, a project
  that does not exist. It burns its budget and fails the same way for both, so
  a real defect becomes a slow flake. The wait asks the one question that
  separates them, *is this exact file served?*, and answers in the two shapes
  above. The second shape exists because a brand-new project has no page at
  all, so an edge can hold a cached 404 for its URL. That lasts longer than a
  page that only has to gain a line.
- **From where `pip` resolves.** One place's view of the index proves nothing
  about another's. A runner, a container and a Docker build's network namespace
  can each reach a different edge. So a job can hold several consumers, and a
  wait protects only the one it runs in.
- **The same question `pip` asks.** PyPI answers `/simple/<name>/` with
  `Vary: Accept-Encoding, Accept`, so two requests that differ in either header
  read two different cached copies of one URL. `await_index.py` sends pip
  25.0.1's `Accept` (the JSON simple API first) and `Accept-Encoding`
  (`gzip, deflate`), and reads the JSON page. It keeps the HTML page as the
  fallback `pip` keeps. It also sends pip's `Cache-Control: max-age=0` in place of
  `no-cache`, not because that header is proven to matter but because the goal is the same
  question, not a better one. The script says so beside the headers, and
  `tests/test_await_index.py` holds each one to pip's.

### Applying it

**To find a consumer, do not list the workflow's jobs. List every
`pip install`, and ask where it runs.**

| Consumer | Where it resolves | Waits for | Deadline |
|---|---|---|---|
| `publish.yml` → `pypi` | the runner | every pin in `dist/` | 10 min |
| `docker-publish.yml` → `smoke` | the runner | the four pins in `docker/Dockerfile` | 30 min — it waits on a *person* approving `pypi` |
| `docker-publish.yml` → `smoke`, build step | **inside the build** | the same four pins, beside `pip install` | 5 min |
| `docker-publish.yml` → `publish`, multi-arch build | **inside the build**, amd64 and arm64 | the same four pins | 5 min |
| `ci.yml` → `image` | the runner | the same four pins | 4 min |
| `ci.yml` → `image`, build step | **inside the build** | the same four pins | 4 min |
| `ci.yml` → `examples-from-pypi` | the runner | this workspace's core version | 4 min |

The consumers start as `ci.yml` on `workflow_run: [publish] types: [completed]`,
and `docker-publish.yml` beside it on the same `v*` tag.

**How the wait inside a build works.** It is `docker/await_index.py`, the same
script as `.github/await_index.py`, copied into the build context and held byte
for byte by `tests/test_docker.py`. It is bind-mounted, so no byte of it lands
in the image. It runs in the same `RUN` as `pip install`, so a cached install is
never separated from its wait. It is gated by `ARG AWAIT_INDEX_TIMEOUT`,
**default `0`**: a local `docker build docker/` waits for nothing, and only the
three builds above pass a timeout. The same test holds each of them to a
non-zero one.

The same `RUN` mounts that file a second time, as
`/tmp/index_capture/sitecustomize.py`, on the `PYTHONPATH` of the `pip` command
alone. That is the other half of the capture below, and it rides the same gate.

### The diagnostic, built — read two lines, not a log

**The four fields this was specified with would have measured the wrong thing,
and finding that out is what building it bought.** The specification was
`X-Served-By`, `X-Cache`, `Age` and the time, for both requests: on the reasoning
that two different servers in `X-Served-By` would confirm per-server luck and one
server would refute it. Measured on 2026-09-25, **two different edge servers is
the ordinary case** — see *The control* below: the wait and `pip`, 1.1s apart in
one `RUN` on a build where nothing was wrong, were answered by two different
Fastly edges holding the identical page. So `X-Served-By` differing carries
almost no information, and a reading built on it would have confirmed the
hypothesis on the first divergence it met, whatever the cause.

**The discriminator is `X-PyPI-Last-Serial`**, which was not in the
specification and costs nothing: it is PyPI's own monotonic counter of a
project's state, on the same response. It says *older* rather than merely
*different*, and it says it independently of routing — a lower serial on pip's
side is a stale snapshot whichever server sent it. `ETag` comes with it, for
free, and settles whether two pages are byte-identical. So the capture records
six fields, not four, and the two that decide it are the two that were not
asked for.

What follows from that is the table below: per-server luck is confirmed only by
`via` **and** `serial` moving together, and refuted by one server giving two
answers. The next reading is then a lookup rather than an argument, at the one
moment — mid-release, on a red — when nobody should be having the argument.

v0.20.1 was the condition this was kept ready for: `served digline==0.20.1` and
then, a second later in the same `RUN`, a version list ending at 0.20.0 —
**after** the same-question fix, so the variant is ruled out and per-server luck
is the one hypothesis left. Built 2026-09-25.

**One line shape, two producers.** Both halves print an `index-capture` line, so
a reading is a field-by-field comparison of two lines and not an archaeology of
a build log.

**The control, and it is from the real path.** This is the pair the paragraph
above rests on, taken from `ci`'s `image` job on PR #132 — the first build to run
this at all — and not from a laptop. One `RUN` (`#9`), the in-build wait and then
`pip`, on a build where **nothing was wrong**:

    index-capture side=wait name=digline t=2026-09-25T12:09:27.6Z took=0.025s
      status=200 variant=json serial=41442088 etag=r39LI8WAzV7Tls9SLWeqaA
      age=- cache=MISS,HIT
      via=cache-iad-khef600091-IAD,cache-iad-khef600091-IAD,cache-iad-kiad7000081-IAD
      versions=39 asked=0.20.1 served=yes
    index-capture side=pip  name=digline t=2026-09-25T12:09:28.7Z took=0.004s
      status=200 variant=json serial=41442088 etag=r39LI8WAzV7Tls9SLWeqaA
      age=- cache=MISS,HIT
      via=cache-iad-khef600091-IAD,cache-iad-khef600091-IAD,cache-iad-kcgs7200037-IAD
      versions=- asked=- served=-

(One line each; wrapped here to fit. `#9 1.503 Collecting digline==0.20.1`
follows, and `#9 8.626 Successfully installed … digline-0.20.1 …`.)

**Same object, different third node, 1.1 seconds apart, in one `RUN`.** The
`serial` and the `etag` are identical — one page — while the last hop of the
`via` chain is `kiad7000081` for the wait and `kcgs7200037` for `pip`. That is
row three of the table below, and it is the sentence that makes the table
readable: **different edge servers is what agreement looks like.** Not a
coincidence of one healthy build either — it is the same gap, in the same place,
that failed on v0.15.0 and v0.20.1, and the pip here is the image's own 25.0.1.

Which is why the four fields this was specified with would have read this build
as per-server luck. Keep the control: without it a divergence has nothing to be
compared against, and `via` alone would confirm the hypothesis on any red at all.

**How to read it.** Take the `side=wait` line for the pin and the `side=pip`
line for the same `name`, in the same `RUN`:

| `via` | `serial` / `etag` | Reading |
|---|---|---|
| differ | differ | **per-server luck confirmed** — two servers, and pip's is the older object |
| same | differ | **per-server luck refuted** — one server gave two answers; the question moves to the object, not the routing |
| differ | same | the routine case above: two servers, one object. Not the failure |

Row three is the control and will be most of what the logs hold. Row one is the
only row that confirms, and it needs **both** halves of the evidence — which is
the whole correction above: `via` alone was never going to be one of them.

**Where it lives, and why not in a step of its own.** Half one is in
`.github/await_index.py`, on every request it makes. Half two is the *same file*,
bind-mounted a second time as `/tmp/index_capture/sitecustomize.py` and put on
the `PYTHONPATH` of the Dockerfile's `pip` command alone, where `site` imports it
before pip's first line runs; it then reports each `/simple/` page pip resolves.
A step of its own could only make a **third** request, after the fact, to
whatever server answers next — and the failure is a disagreement between the two
requests that already happened. Nothing about pip changes: no proxy, no index
URL, no headers, no extra request.

**What it costs on a normal run**, which is the question that decides whether it
can exist at all. It is **always on wherever it runs**, because the observation
that has to be compared is the `served` one *preceding* the failure, and nothing
knows a failure is coming when that request is made. A capture armed by the
failure can only ever describe one of the two requests. So:

- the wait prints one line per pin per poll — **four** lines where the index is
  already ahead, **44** on a wait like v0.20.0's (eleven polls × four pins);
- pip's half prints one line per project page it resolves — **33** for the
  image's four pins, its own self-check and every transitive dependency
  included. Predicted with pip 26.2.1 before the first build, then **counted as
  33** in PR #132's `image` job, on the image's own pip. A number with a check
  attached, rather than a green standing in for one;
- **no extra HTTP request and no extra second of wall time** on either side:
  both read headers off a response that was going to be read anyway;
- both halves ride the existing `AWAIT_INDEX_TIMEOUT` gate, so a local
  `docker build docker/` waits for nothing and prints nothing, exactly as
  before. `tests/test_docker.py` holds the three release builds to turning it
  on, because a diagnostic that is silently off is the failure mode here.

**What it does not do.** It does not read the body of pip's request: consuming
that stream would break the install, and a diagnostic that can become the
outage it was to explain is not one to put on the release path. So `versions` is
`-` on pip's side, and the three things that stand in for it are exact — `etag`
(the same object), `serial` (which snapshot), and pip's own `(from versions: …)`,
which it prints itself in the case that matters. It also covers `pip` only: the
runner-level consumers resolve with `uv`, and the divergence has never been seen
anywhere but inside the build — which is also the one place both requests are in
the same `RUN`, and so the only place they are comparable.

### Status: what each path has proven

This is the part that changes from release to release. Step 4 of *After the
tag* updates it on every tag, and step 6 is what puts the capture's reading in
it — including the sentence that says the capture ran and found nothing, which
is the one a quiet log cannot supply.

- **v1.11.0 — a minor, schema 27, the core alone on its tag, and the
  image.** Read by the session that cut the tag, from the APIs and the logs,
  between 12:24Z and 12:52Z on 2026-12-21. Cut in two pull requests: #1258,
  the schema train, merged at 10:42:48Z as
  `07581be6af2bb0e326856fbec858ff96c33978c9`; #1259, the release, merged at
  12:23:42Z as `027dfac383956b41a2e8350450d96938e569c83a`.
  `tools/tag_names.py "digline 1.11.0"` on that merge commit named one
  package, exit 0. The tag object is
  `8b5ca55050de3bcef34d10c67afd398c3fd608b1`, its tagger date 12:24:57Z, and
  `publish` (`50800098402`) was created at 12:25:02Z.
  - **Attempt 1 ended red, in the provenance alone.** In the `generator` job,
    *Create and sign provenance* ran ten minutes and ended at 12:44:06Z on
    `verify: creating verifier: 504 Gateway Timeout`. The job still read
    `success` and attached nothing. `upload-assets` found an empty path, and
    `final` read `failure`. Every other job was green, the GitHub Release,
    the site's rebuild and the MCP registry's job among them. The release
    then carried the two signatures and no `v1.11.0.intoto.jsonl`.
  - **Attempt 2**, the `generator` job re-run at 12:48:05Z as *A re-run*
    under *Provenance on the GitHub release* says, read `success`. Its three
    jobs ended at 12:49:21Z, and the release carries
    `v1.11.0.intoto.jsonl` (22084 bytes) and one signature for each of the
    two files. Nothing was deleted first, because nothing had been attached.
    **This session did not run `slsa-verifier`** on it, because the machine
    it worked from has none.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 12:29:03Z and the `PyPI` job
    started at 12:31:20Z, inside the 30 minutes. Release follow-up #1270
    ticked *the publish run records an approved*.
  - **The counts.** Twelve files were built, and `twine check` read `PASSED`
    on each. TestPyPI's selection and PyPI's own were the same: `publish` for
    the two files of digline 1.11.0, `skip` for the other ten. The `imported`
    line named digline, digline_anthropic, digline_bedrock, digline_mcp,
    digline_openai and pytest_digline, and the quickstart planned 3 calls to
    its target.
  - **The MCP registry.** The job found digline-mcp 0.14.0 already held and
    skipped the publish.
  - **`docker-publish` (`50800097100`, step 2)** read `success` on attempt 1.
    The quickstart job's runner-side wait served `digline==1.11.0` after
    390s, at 12:31:56Z. Inside its build the four pins were `served` after
    0s, and `Successfully installed` named digline 1.11.0, digline-anthropic
    0.11.1, digline-openai 0.9.0 and digline-bedrock 0.12.0 in the same
    `RUN`. In the multi-arch build the amd64 leg was `CACHED` from the
    quickstart's build, so it proves nothing of its own. arm64 ran, its pins
    were `served` after 0s, and it made the same install. The smoke test read
    `quickstart ok`. At 12:51:54Z the registry read one digest for `1.11.0`,
    `1.11` and `latest`,
    `sha256:c60b2b6e64ca71e95f6989759ef1acc2230bf965adae7e10998ff5f4055056d5`.
    The control, `1.10.1`, read 1.10.1's `f6ecc78c`. This session did not
    run the image as root for `find` or `dpkg-query`.
  - **The image's scan**: `docker-publish`'s last job dispatched
    `image-scan` (`50802180442`, `success`), which read that digest on both
    architectures. Its counts and alerts were read as step 2 asks and
    reported to the maintainer; this entry does not repeat them.
  - **The capture (step 6)**: the capture ran, the pair was present for every
    pin in both builds, and it had nothing to explain. `wait` and `pip` read
    the same serial and the same etag for each pin. For digline the serial
    was 45467197, in the quickstart's build and in the arm64 leg. The
    runner-side wait read 1.10.1's serial, 45340424, on every poll from
    12:25:26Z to 12:31:26Z, and 45467197 at 12:31:56Z.
  - **The examples (steps 3 and 5)**: this pull request moves the eight
    locks to digline 1.11.0 with `--upgrade-package digline`, written by uv
    0.13.7. Only digline moved. `tools/example_locks.py` read 8 of 8 on
    Python 3.14. The schema moved, so the thirteen floors rose to
    `digline>=1.11.0,<2`, and every committed example baseline reads 27.
    Eleven reports were rendered against the published 1.11.0. Each run was
    made from a clean tree at the locks' commit, and each report names that
    commit and none `-dirty`. `prompt-first` is held by judgement, as a live
    measurement. `rag`'s comparison says checks got worse, as its 1.10.1
    report did. The dispatch of `ci.yml` waits for this pull request's merge.
  - **The action (step 7)**: digline-action#48 moves the default image to
    1.11.0 and migrates its fixtures to schema 27; its tag and `v1` follow
    its merge, by the maintainer. Read on
    #1270, `main` and `v1` of digline-action both default to 1.10.1.
  - **The plugins**: two were owed, pytest-digline 0.8.0 with its floor at
    1.11.0, and digline-mcp 0.14.1. #1271 releases both and waits for the
    maintainer's yes before its tag. Every plugin PyPI serves admits digline
    1.11.0, the line release-followup ticked on #1270.

- **v1.10.1 — a patch, the core alone on its tag, and the image.** Read by
  the session that cut the tag, from the APIs and the logs, between 17:41Z
  and 18:00Z on 2026-12-18. Cut in two pull requests: #1245, the bump, merged
  at 17:09:51Z as `1f35c97ddf52a09f6d4e7c8795fd7f8d8f3c0905`; #1246, the
  release, merged at 17:40:12Z as `8559264395018bbbc5c8be3699a58034d46d1c15`.
  `tools/tag_names.py "digline 1.10.1"` on that merge commit named one
  package, exit 0. The tag object is
  `108941ea301bc44c7336ee58dc1ce6fd33955e4b`, its tagger date 17:41:42Z, and
  `publish` (`50352197902`) was created at 17:41:45Z, attempt 1. It read
  `success`, every job green, the GitHub Release, the site's rebuild, the MCP
  registry's job and the four jobs of the provenance among them; the last
  ended at 17:52:44Z.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 17:46:36Z and the `PyPI` job
    started at 17:48:49Z, inside the 30 minutes. Release follow-up #1247
    ticked *the publish run records an approved*.
  - **The counts.** Twelve files were built, and `twine check` read `PASSED`
    on each. TestPyPI's selection and PyPI's own were the same: `publish` for
    the two files of digline 1.10.1, `skip` for the other ten. The `imported`
    line named digline, digline_anthropic, digline_bedrock, digline_mcp,
    digline_openai and pytest_digline, and the quickstart planned and made 3
    calls to its target.
  - **The provenance was verified**, after the rest of this entry was
    written: at 18:17:02Z `slsa-verifier` v2.7.1 read `PASSED`, exit 0, on the
    wheel and on the sdist downloaded from PyPI, built at
    `8559264395018bbbc5c8be3699a58034d46d1c15`. The control, the same check
    with `--source-tag v1.10.0`, failed with exit 1. The release carries
    `v1.10.1.intoto.jsonl` and one signature for each of the two files. Read
    from PyPI's JSON API, digline 1.10.1 requires `jsonschema>=4.21`.
  - **The MCP registry.** The job found digline-mcp 0.14.0 already held and
    skipped the publish.
  - **`docker-publish` (`50352197314`, step 2)** read `success` on attempt 1.
    The quickstart job's runner-side wait served `digline==1.10.1` after
    481s, at 17:50:05Z; inside its build the four pins were `served` after
    0s, and `Successfully installed` named digline 1.10.1, digline-anthropic
    0.11.1, digline-openai 0.9.0 and digline-bedrock 0.12.0 in the same
    `RUN`. In the multi-arch build the amd64 leg was `CACHED` from the
    quickstart's build, so it proves nothing of its own; arm64 ran, its pins
    `served` after 0s and the same install. The smoke test read `quickstart
    ok`. `1.10.1`, `1.10` and `latest` read one digest from the registry at
    17:55:57Z,
    `sha256:f6ecc78cbf08c41de11afd48ce00255eb478b06c04d95f80f971ef80fa7d8d9a`,
    and `1.10.0` read 1.10.0's `f1e4dadd`, as the control. Its revision label
    is the tagged commit on both architectures. This session did not run the
    image as root for `find` or `dpkg-query`.
  - **The image's scan**: `docker-publish`'s last job dispatched
    `image-scan` (`50354667514`, `success`), which read that digest on both
    architectures. Its counts and alerts were read as step 2 asks and
    reported to the maintainer; this entry does not repeat them.
  - **The capture (step 6)**: the capture ran, the pair was present for every
    pin in both builds, and it had nothing to explain. `wait` and `pip` read
    the same serial and the same etag for each pin; for digline, 45340424 in
    the quickstart's build and in the arm64 leg.
  - **The examples (steps 3 and 5)**: this pull request moves the eight
    locks to digline 1.10.1 with `--upgrade-package digline`, written by uv
    0.13.7; digline-anthropic stays at 0.11.1. `tools/example_locks.py`
    exited 0, 8 of 8 on Python 3.14. No schema moved, so no floor moved.
    Eleven reports were rendered against the published 1.10.1, each run made
    from a clean tree at the locks' commit with no provider key in the
    environment, each naming that commit and none `-dirty`; `prompt-first` is
    held by judgement, as a live measurement. `quickstart-toml` ran in a
    Linux container, from a clean clone at that commit, because another
    process on the machine held the port its stub needs; the other ten ran on
    macOS. `digline compare` exits 0 on ten of them and 1 on `rag`, whose
    comparison says six checks got worse, as its 1.10.0 report did. With
    times, commits and keys set aside, only measured milliseconds moved, in
    `langgraph` and `support-agent`. `support-agent`'s judge replayed its
    recording: its counts read 0 in and 0 out. The dispatch of `ci.yml` waits
    for this pull request's merge.
  - **The action (step 7)** follows this pull request's merge. Read on #1247,
    `main` and `v1` of digline-action both default to 1.10.0.
  - **The plugins**: none was owed. Every plugin PyPI serves admits digline
    1.10.1, the line release-followup ticked on #1247.
- **v1.10.0 — a minor, the core and digline-bedrock on its tag, and the
  image.** Read by the session that cut the tag, from the APIs and the logs,
  between 10:42Z and 11:01Z on 2026-12-18. Cut in two pull requests: #1235,
  the bump, merged at 07:43:52Z as `d60b5a45`; #1236, the release, merged at
  10:41:47Z as `3c91adc1`. `tools/tag_names.py "digline 1.10.0,
  digline-bedrock 0.12.0"` on `3c91adc1` named two packages, digline 1.10.0
  and digline-bedrock 0.12.0, exit 0. The tag object is `6ec5cc2e`, its
  tagger date 10:42:18Z, and `publish` (`50278490637`) was created at
  10:42:21Z, attempt 1. It read `success`, every job green, the GitHub
  Release, the site's rebuild, the MCP registry's job and the four jobs of
  the provenance among them; the last ended at 10:50:28Z.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 10:46:27Z and the `PyPI` job
    started at 10:47:34Z, inside the 30 minutes. Release follow-up #1237
    ticked *the publish run records an approved*.
  - **The counts.** Twelve files were built, and `twine check` read `PASSED`
    on each. TestPyPI's selection and PyPI's own, read before the gate, were
    the same: `publish` for the four files of digline 1.10.0 and
    digline-bedrock 0.12.0, `skip` for the other eight. The `imported` line
    named digline, digline_anthropic, digline_bedrock, digline_mcp,
    digline_openai and pytest_digline, and the quickstart planned and made 3
    calls to its target.
  - **The provenance was not verified** by this session: no `slsa-verifier`
    run. The release carries `v1.10.0.intoto.jsonl` and one signature for
    each of the four files. Read from PyPI's JSON API: digline 1.10.0
    requires `jsonschema>=4.21`, and digline-bedrock 0.12.0 requires
    `digline<2,>=1.5.0`, `digline-anthropic<0.12,>=0.11.0` and
    `boto3>=1.35`.
  - **The MCP registry.** The job found digline-mcp 0.13.0 already held and
    skipped the publish.
  - **`docker-publish` (`50278490097`, step 2)** read `success` on attempt 1.
    The quickstart job's runner-side wait served `digline==1.10.0` and
    `digline-bedrock==0.12.0` after 330s, at 10:48:19Z; inside its build the
    four pins were `served` after 0s, and `Successfully installed` named
    digline 1.10.0, digline-anthropic 0.11.1, digline-openai 0.9.0 and
    digline-bedrock 0.12.0 in the same `RUN`. In the multi-arch build the
    amd64 leg was `CACHED` from the quickstart's build, so it proves nothing
    of its own; arm64 ran, its pins `served` after at most 1s and the same
    install. The smoke test read `quickstart ok`. `1.10.0`, `1.10` and
    `latest` read one digest from the registry at 11:00:24Z,
    `sha256:f1e4dadd88f3278f6ee45f551fc37aaebe2ab148d5a9134d828a36916ad06488`,
    and `1.9.0` read 1.9.0's `ccc7025c`, as the control. This session did
    not run the image as root for `find` or `dpkg-query`.
  - **The image's scan**: `docker-publish`'s last job dispatched
    `image-scan` (`50280475051`, `success`), which read that digest on both
    architectures. Its counts and alerts were read as step 2 asks and
    reported to the maintainer; this entry does not repeat them.
  - **The capture (step 6)**: the capture ran, the pair was present for every
    pin in both builds, and it had nothing to explain. `wait` and `pip` read
    the same serial and the same etag for each pin; for digline, 45322670 in
    the quickstart's build and in the arm64 leg.
  - **The examples (steps 3 and 5)**: this pull request moves the eight
    locks to digline 1.10.0 with `--upgrade-package digline`, written by uv
    0.13.7; no lock holds digline-bedrock, and digline-anthropic stays at
    0.11.1. `tools/example_locks.py` exited 0, 8 of 8 on Python 3.14. No
    schema moved, so no floor moved. Eleven reports were rendered against the
    published 1.10.0, each run made from a clean tree at the locks' commit
    with no provider key in the environment, each naming that commit and none
    `-dirty`; `prompt-first` is held by judgement, as a live measurement.
    `digline compare` exits 0 on ten of them and 1 on `rag`, whose comparison
    says six checks got worse, as its 1.9.0 report did. With times, commits
    and keys set aside, two things moved: each report gains the line that
    introduces the system's checks, and `classifier`, `operator` and
    `support-agent` gain *How often these checks raise a false alarm*.
    `support-agent`'s judge replayed its recording: its counts read 0 in and
    0 out. The dispatch of `ci.yml` waits for this pull request's merge.
  - **The action (step 7)** follows this pull request's merge. Read on #1237,
    `main` and `v1` of digline-action both default to 1.9.0.
  - **The plugins**: digline-bedrock 0.12.0 rode the tag. Every plugin PyPI
    serves admits digline 1.10.0, the line release-followup ticked on #1237.
- **v1.9.0 — a minor, the core and digline-anthropic on its tag, and the
  image.** Read by the follow-up's session, from the APIs and the logs,
  after the tag. Cut in two pull requests: #1216, the bump, merged at
  13:55:29Z as `73995fdf`; #1217, the release, merged at 14:30:49Z as
  `72736d97`. `tools/tag_names.py "digline 1.9.0, digline-anthropic 0.11.1"`
  on `72736d97` named two packages, digline 1.9.0 and digline-anthropic
  0.11.1, exit 0. The tag object is `517125de`, its tagger date 14:31:19Z,
  and `publish` (`49563911799`) was created at 14:31:32Z, attempt 1. It
  read `success`, every job green, the GitHub Release, the site's rebuild,
  the MCP registry's job and the four jobs of the provenance among them;
  the last ended at 15:20:11Z.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 14:35:44Z and the `PyPI` job
    started at 15:17:14Z, 41 minutes later. Release follow-up #1218 ticked
    *the publish run records an approved*.
  - **The provenance and the counts were not read** by this session: no
    `slsa-verifier` run, and the `PASSED`, `publish` and `skip` lines were
    not counted. Read from PyPI's JSON API at 15:21Z: digline 1.9.0
    requires `jsonschema>=4.21`, and digline-anthropic 0.11.1 requires
    `anthropic>=0.40` and `digline<2,>=1.5.0`.
  - **The MCP registry.** The job found digline-mcp 0.12.0 already held and
    skipped the publish.
  - **`docker-publish` (`49563911371`, step 2) read `failure` on attempt 1,
    and `success` on attempt 2.** Attempt 1's quickstart job waited on the
    runner from 14:31:54Z for digline 1.9.0 and digline-anthropic 0.11.1,
    which `/simple/` did not list, until its 1800s ran out at 15:01:28Z: the
    upload came at 15:18Z, after the approval. Not a race and not a defect
    of the image: the wait ran out before the gate was approved. Both versions
    read 200 from PyPI's JSON API at 15:20Z, and the failed jobs were
    re-run at 15:20:56Z, after reading which versions the red named. In
    attempt 2 the runner-side wait served the four pins after 0s at
    15:21:08Z; inside the quickstart's build the four pins were `served`
    after 0s, and `Successfully installed` named digline 1.9.0 and
    digline-anthropic 0.11.1 in the same `RUN`. In the multi-arch build the
    amd64 leg was `CACHED` from the quickstart's build, so it proves nothing
    of its own; arm64 ran, its pins `served` and the same install. The
    `RUN` that clears the setuid and setgid bits ran in the quickstart's
    build and in the arm64 leg, and the smoke test read `quickstart ok`.
    `1.9.0`, `1.9` and `latest` read one digest from the registry at
    15:26:58Z,
    `sha256:ccc7025c88977aac81fd3062e4cd0b99994407987e2c91357138f8afa9e61339`,
    and `1.8.0` read 1.8.0's `4f8d9462`, as the control. This session did
    not run the image as root for `find` or `dpkg-query`.
  - **The image's scan**, read as step 2 asks: `docker-publish`'s last job
    dispatched `image-scan` (`49575835726`, `success`), which read that
    digest on both architectures: 393 found, critical 0, high 68, medium
    117, low 141, unknown 67; 10 with a fixed version, and 10 results in the
    SARIF. The scheduled scan of the 1.8.0 image that morning
    (`49470029465`) read 349 found, unknown 24, and 10 with a fixed
    version: the 44 more are without a fixed version, 43 of them of unknown
    severity. The 10 results at `72736d97` are alerts already dismissed as
    *won't fix*, each created before the tag. Read at 15:27:25Z, no Code
    scanning alert is open, and the newest Trivy alert in any state was
    created on 2026-12-11, before the tag.
  - **The capture (step 6)**: the capture ran, and the pair was present for
    digline in both builds of attempt 2. In the quickstart's build `wait`
    and `pip` both read serial 45158311, and in the arm64 leg both read
    45158311. Attempt 1's runner-side wait read 45075975, with no 1.9.0,
    until it gave up, and attempt 2's builds began after the upload, so it
    had nothing to explain.
  - **The examples (steps 3 and 5)**: this pull request moves the eight
    locks to digline 1.9.0 with `--upgrade-package digline`, and the four
    that hold digline-anthropic to 0.11.1 with `--upgrade-package
    digline-anthropic`, written by uv 0.13.7; `tools/example_locks.py`
    read 8 of 8 on Python 3.14. No schema moved, so no floor moved. Eleven
    reports were rendered against the published 1.9.0, each run from a
    clean tree in a chain from the locks' commit with no provider key in
    the environment, each naming a commit `HEAD` reaches and none `-dirty`;
    `prompt-first` is held by judgement, as a live measurement. With times,
    commits and keys masked, what moved is what 1.9.0 says: each report
    gains *Time per case, the target's*, with times in `langgraph` and
    `support-agent` and *not recorded* in the nine whose documents carry no
    recorded answers. `rag`'s `digline report` exits 1, because the
    comparison it renders says six checks got worse, as its 1.8.0 report
    did. `support-agent`'s judge replayed its recording: its counts read 0
    in and 0 out. The dispatch of `ci.yml` waits for this pull request's
    merge.
  - **The action (step 7)** follows this pull request's merge. Read on #1218,
    `main` and `v1` of digline-action both default to 1.8.0.
  - **The plugins**: digline-anthropic 0.11.1 rode the tag. Every plugin
    PyPI serves admits digline 1.9.0, the line release-followup ticked on
    #1218.
- **v1.8.0 — a minor, the core and digline-bedrock on its tag, and the
  image.** Read by the follow-up's session, from the APIs and the logs,
  after the tag. Cut in two pull requests: #1189, the bump, merged at
  08:21:55Z as `efe71517`; #1191, the release, merged at 09:05:58Z as
  `2f7db30a`. `tools/tag_names.py "digline 1.8.0, digline-bedrock 0.11.0"`
  on `2f7db30a` named two packages, digline 1.8.0 and digline-bedrock
  0.11.0, exit 0. The tag object is `865dfbb4`, its tagger date 09:06:14Z,
  and `publish` (`49250666989`) was created at 09:06:22Z, attempt 1. It
  read `success`, every job green, the GitHub Release, the site's rebuild,
  the MCP registry's job and the four jobs of the provenance among them;
  the last ended at 09:15:26Z.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 09:10:16Z and the `PyPI` job
    started at 09:12:32Z. Release follow-up #1192 ticked *the publish run
    records an approved*.
  - **The provenance and the counts were not read** by this session: no
    `slsa-verifier` run, and the `PASSED`, `publish` and `skip` lines were
    not counted. Read from PyPI's JSON API at 09:32Z: digline 1.8.0
    requires `jsonschema>=4.21`, and digline-bedrock 0.11.0 requires
    `digline<2,>=1.5.0`, `digline-anthropic<0.12,>=0.11.0` and
    `boto3>=1.35`, as each `pyproject.toml` at the tag declares.
  - **The MCP registry.** The job found digline-mcp 0.12.0 already held and
    skipped the publish; read from the registry afterwards, 0.12.0 is its
    latest entry.
  - **`docker-publish` (`49250666650`, step 2)** read `success`. The
    quickstart job's runner-side wait began at 09:06:42Z, before the upload,
    and served `digline==1.8.0` and `digline-bedrock==0.11.0` after 391s, at
    09:13:13Z; inside its build the four pins were `served` after 0s, and
    `Successfully installed` named digline 1.8.0 and digline-bedrock 0.11.0
    in the same `RUN`. In the multi-arch build the amd64 leg was `CACHED`
    from the quickstart's build, so it proves nothing of its own; arm64 ran,
    its pins `served` and the same install. The `RUN` that clears the setuid
    and setgid bits ran in the quickstart's build and in the arm64 leg, and
    the smoke test read `quickstart ok`. `1.8.0`, `1.8` and `latest` read one
    digest from the registry after the run ended,
    `sha256:4f8d94624be92d29fa50e427ebf6a6b91e7455ce2fa454fbee3031559e21f60f`,
    its revision label `2f7db30a`. Run as root in that image on linux/amd64
    and linux/arm64, `find / -xdev -perm /6000 -type f` printed nothing, and
    `dpkg-query` read `libc6` and `libc-bin` at 2.41-12+deb13u6.
  - **The image's scan**, read as step 2 asks: `docker-publish`'s last job
    dispatched `image-scan` (`49252631810`, `success`), which read that
    digest on both architectures: 341 found, critical 0, high 68, medium
    121, low 134, unknown 18; 10 with a fixed version, and 10 results in the
    SARIF. The image 1.7.1 published read 339 found and 10 with a fixed
    version. Read at 09:32:54Z, no Trivy alert is open, and the newest Trivy
    alert in any state was created on 2026-12-11, before the tag.
  - **The capture (step 6)**: the capture ran, and the pair was present for
    digline in both builds. In the quickstart's build `wait` and `pip` both
    read serial 45075975, and in the multi-arch build both read 45075975.
    The runner-side wait read 44946671, with no 1.8.0, until 09:13:13Z, and
    both builds began after that, so it had nothing to explain.
  - **The examples (steps 3 and 5)**: this pull request moves the eight
    locks to digline 1.8.0 with `--upgrade-package digline`, written by uv
    0.13.7. No example depends on digline-bedrock, so no other package is
    named, and no schema moved, so no floor moved. Eleven reports were
    rendered against the published 1.8.0, each run from a clean tree in a
    chain from the locks' commit with no provider key in the environment,
    each naming a commit `HEAD` reaches and none `-dirty`; `prompt-first` is
    held by judgement, as a live measurement. With times, commits and keys
    masked, what moved is what 1.8.0 says: every report states its exit code
    and what decides it, `langchain`'s uncertain verdicts say they move no
    exit code, and `rag`'s six checks that went from passing to failing say
    they fail now. `rag`'s `digline report` exits 1, because the comparison
    it renders says six checks got worse, as its 1.7.1 report did.
    `support-agent`'s judge replayed its recording: its counts read 0 in and
    0 out. The dispatch of `ci.yml` waits for this pull request's merge.
  - **The action (step 7)** follows this pull request's merge. Read on #1192,
    `main` and `v1` of digline-action both default to 1.7.1.
  - **The plugins**: digline-bedrock 0.11.0 rode the tag. Every plugin PyPI
    serves admits digline 1.8.0, the line release-followup ticked on #1192.
- **v1.7.1 — a patch, the core alone on its tag, and the image.** Read by
  the follow-up's session, from the APIs and the logs, after the tag. Cut
  in two pull requests: #1177, the bump, which also cleared the image's
  setuid and setgid bits, merged at 14:13:14Z as `64beacab`; #1178, the
  release, merged at 14:41:27Z as `38ca9982`. `tools/tag_names.py "digline
  1.7.1"` on `38ca9982` named one package, exit 0. The tag object is
  `f0ba1736`, its tagger date 14:42:24Z, and `publish` (`48805262328`) was
  created at 14:42:29Z, attempt 1. It read `success`, every job green, the
  GitHub Release, the site's rebuild, the MCP registry's job and the four
  jobs of the provenance among them; the last ended at 14:50:44Z.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 14:46:42Z and the `PyPI` job
    started at 14:47:56Z. Release follow-up #1179 ticked *the publish run
    records an approved*.
  - **The provenance and the counts were not read** by this session: no
    `slsa-verifier` run, and the `PASSED`, `publish` and `skip` lines were
    not counted. Read from outside at 14:51Z, PyPI's `latest` is 1.7.1.
  - **`docker-publish` (`48805261589`, step 2)** read `success`. The
    quickstart job's runner-side wait began at 14:43:18Z, before the upload,
    and served `digline==1.7.1` after 330s, at 14:48:48Z; inside its build
    the four pins were `served` after 0s, and `Successfully installed` named
    digline 1.7.1 in the same `RUN`. In the multi-arch build the amd64 leg
    was `CACHED` from the quickstart's build, so it proves nothing of its
    own; arm64 ran, its pins `served` and the same install. The new last
    `RUN`, which clears the setuid and setgid bits, ran in the quickstart's
    build and in the arm64 leg, and the smoke test, which fails on a bit
    left, read `quickstart ok`. `1.7.1`, `1.7` and `latest` read one digest
    from the registry after the run ended,
    `sha256:79bc2dd0f68ab36c7a5ece760b95bd7cea128313addf2a5d4eff48304134ad5b`,
    its revision label `38ca9982`. Run as root in that image on linux/amd64
    and linux/arm64, `find / -xdev -perm /6000 -type f` printed nothing, and
    `dpkg-query` read `libc6` and `libc-bin` at 2.41-12+deb13u6.
  - **The image's scan**, read as step 2 asks since 1.7.1:
    `docker-publish`'s last job dispatched `image-scan` (`48807206988`,
    `success`), which read that digest on both architectures: 339 found,
    critical 0, high 68, medium 104, low 134, unknown 33; 10 with a fixed
    version, and 10 results in the SARIF. The image 1.7.0 published read 355
    found and 26 with a fixed version. The sixteen Trivy alerts on glibc
    opened against 1.7.0, eight CVEs on `libc6` and `libc-bin`, read `fixed`
    at 14:53:43Z, when the scan uploaded. Read at 14:57:52Z, no Trivy alert
    is open and the scan opened none.
  - **The capture (step 6)**: the capture ran, and the pair was present for
    digline in both builds. In the quickstart's build `wait` and `pip` both
    read serial 44946671, and in the multi-arch build both read 44946671.
    The runner-side wait read 44935531, with no 1.7.1, until 14:48:48Z, and
    both builds began after that, so it had nothing to explain.
  - **The examples (steps 3 and 5)**: this pull request moves the eight
    locks to digline 1.7.1 with `--upgrade-package digline`, written by uv
    0.13.7. No plugin moved, so no other package is named, and no schema
    moved, so no floor moved. Eleven reports were rendered against the
    published 1.7.1, each run from a clean tree in a chain from the locks'
    commit with no provider key in the environment, each naming a commit
    `HEAD` reaches and none `-dirty`; `prompt-first` is held by judgement,
    as a live measurement. With times, commits and keys masked, what moved
    is what 1.7.1 says: the tally in words, a case id marked as a case, and
    four reports' cost line naming a judge that records no calls as *not
    recorded* where it read *unknown*. `rag`'s `digline report` exits 1,
    because the comparison it renders says six checks got worse, as its
    1.7.0 report did. `support-agent`'s judge replayed its recording: its
    counts read 0 in and 0 out. The dispatch of `ci.yml` waits for this pull
    request's merge.
  - **The action (step 7)** follows this pull request's merge. Read on #1179,
    `main` and `v1` of digline-action both default to 1.7.0.
  - **The plugins**: none moved. Every plugin PyPI serves admits digline
    1.7.1, the line release-followup ticked on #1179.
- **v1.7.0 — a minor, the core alone on its tag, and schema 26.** Read by
  the follow-up's session, from the APIs and the logs, after the tag. The
  bump was already on `main`; #1167, the release, merged at 08:41:01Z as
  `b3e2bfb7`. `tools/tag_names.py "digline 1.7.0"` on `b3e2bfb7` named one
  package, exit 0. The tag object is `93acd7f6`, its tagger date 08:41:31Z,
  and `publish` (`48747134713`) was created at 08:41:42Z.
  - **Attempt 1 failed before any upload.** In `TestPyPI, then install from
    it`, the attestation's signature got `500` from `rekor.sigstore.dev` at
    08:43:20Z, *unexpected result from transparency log*. TestPyPI and PyPI
    then answered `404` for `digline/1.7.0/json`, with `1.6.1` on TestPyPI
    `200` as the control. The failed jobs were re-run at 08:44:01Z, and
    attempt 2 read `success`, every job green, the GitHub Release, the
    site's rebuild, the MCP registry's job and the four jobs of the
    provenance among them; the last ended at 08:51:00Z. The MCP registry's
    job found digline-mcp 0.11.1 already held and skipped the publish; read
    from the registry afterwards, its newest entry is still 0.11.1, of
    2026-12-04.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 08:47:47Z; the `PyPI` job was
    created at 08:47:47Z and started at 08:47:57Z. Release follow-up #1168
    ticked *the publish run records an approved*.
  - **The index**: the wait's first read, at 08:48:23Z, saw serial
    44737976, and the second, at 08:48:33Z, saw 44935531 and `digline==1.7.0`
    served after 10s. Read from outside at 08:50Z: PyPI lists 1.7.0, its
    wheel and its sdist, while the project's `latest` still read 1.6.1; at
    08:51:15Z it read 1.7.0.
  - **The provenance and the counts were not read** by this session: no
    `slsa-verifier` run, and the `PASSED`, `publish` and `skip` lines were not
    counted.
  - **`docker-publish` (`48747134086`, step 2)** read `success`. The
    quickstart job's runner-side wait read serial 44737976 every 30s from
    08:41:56Z and 44935531 at 08:48:27Z; inside its build the four pins were
    `served` after 0s. In the multi-arch build the four pins were `served`
    after 0s too. `1.7.0`, `1.7` and `latest` read one digest from the
    registry, anonymously, after the run ended,
    `sha256:6ad83384e2d472f2a6c3eaaba19b9ef2ff10cb664e16d508ca027c941b217468`.
    Its last job dispatched `image-scan` (`48748877933`, `success`), whose
    counts this session did not read.
  - **The capture (step 6)**: the capture ran, and the pair was present for
    digline in both builds: in the quickstart's build and in the multi-arch
    build `wait` and `pip` both read serial 44935531. Both builds began after
    the upload, so it had nothing to explain.
  - **The examples (steps 3 and 5)**: this pull request moves the eight
    locks to digline 1.7.0 with `--upgrade-package digline`, written by uv
    0.13.7. No plugin moved, so no other package is named. The schema moved
    from 25 to 26 and every example's baseline is at 26, so the twelve
    floors rise to `digline>=1.7.0,<2` with the locks. Eleven reports were
    rendered against the published 1.7.0, each run from a clean tree in a
    chain from the locks' commit with no provider key in the environment,
    each naming a commit `HEAD` reaches and none `-dirty`; `prompt-first` is
    held by judgement, as a live measurement. With times, commits and keys
    masked, no line of any report moved. `rag`'s `digline report` exits 1,
    because the comparison it renders says six checks got worse, as its
    1.6.1 report did. `support-agent`'s judge replayed its recording: its
    counts read 0 in and 0 out. The dispatch of `ci.yml` waits for this pull
    request's merge.
  - **The action (step 7)** is moved by Alessandro, and this session did not
    touch it. Read on #1168 at 08:51:55Z, `main` and `v1` of digline-action
    both default to 1.6.1.
  - **The plugins**: none moved. Every plugin PyPI serves admits digline
    1.7.0, the line release-followup ticked on #1168.
- **v1.6.1 — a patch, the core alone on its tag.** Read by the follow-up's
  session, from the APIs and the logs, after the tag. Cut in two pull
  requests: #1139, the bump, merged at 17:57:49Z as `ed9c4d28`; #1140, the
  release, merged at 18:18:28Z as `b0d26d34`. `tools/tag_names.py "digline
  1.6.1"` on `b0d26d34` named one package, exit 0. The tag object is
  `770239a8`, its tagger date 18:18:59Z, and `publish` (`47889179361`) was
  created at 18:19:03Z, attempt 1. It read `success`, every job green, the
  GitHub Release, the site's rebuild, the MCP registry's job and the four
  jobs of the provenance among them; the last ended at 18:29:05Z. The MCP
  registry's job found digline-mcp 0.11.1 already held and skipped the
  publish.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 18:25:46Z; the `PyPI` job was
    created at 18:25:46Z and started at 18:25:57Z, so it waited 11 seconds.
    Release follow-up #1141 ticked *the publish run records an approved*.
  - **Counts**: 12 `PASSED`, a wheel and an sdist for each of six packages;
    2 `publish`, 10 `skip` on TestPyPI's selection and on PyPI's, read
    before the gate; `imported 6`, in the TestPyPI install and again after
    PyPI; the quickstart's run, 3 calls.
  - **The installs, pinned to their bytes**: in `build`, ten installs, 100
    to 333 hashes a file; in `testpypi` and in `pypi`, the roster from the
    index, 438 hashes. The `testpypi` step read TestPyPI and PyPI once a
    round and ended at the sixth read, when both served
    `digline/1.6.1/json`; its install was then retried once, at 18:24:49Z,
    when pip found no 1.6.1 on TestPyPI's simple index, and succeeded at
    18:25:13Z. The `pypi` install was not retried.
  - **The index**: uploads at 18:26:18Z and 18:26:21Z; the wait saw
    `digline==1.6.1` after 11s, at serial 44737976. Read from outside at
    18:32Z: PyPI lists 1.6.1, its wheel and its sdist.
  - **The provenance**: the release carries `v1.6.1.intoto.jsonl`, 22055
    bytes, beside the two `.sigstore.json`. `slsa-verifier` v2.7.1, its
    darwin-arm64 binary matching the sha256 its repository publishes
    (`39abfcf5…`), verified both files PyPI serves against it with
    `--source-uri github.com/digline/digline --source-tag v1.6.1`: `PASSED`,
    exit 0, each. The control, `--source-tag v1.6.0`, failed: *expected tag
    'v1.6.0', got 'v1.6.1'*, exit 1.
  - **`docker-publish` (`47889178575`, step 2)** read `success`. The
    quickstart job's runner-side wait began at 18:19:17Z, before the upload,
    and served digline 1.6.1 after 451s, at 18:26:47Z; inside its build the
    four pins were `served` after 0s and `Successfully installed` named
    digline 1.6.1 in the same `RUN`. In the multi-arch build the amd64 leg
    was `CACHED`, so it proves nothing; arm64 ran, its four pins `served`
    and the same install. `1.6.1`, `1.6` and `latest` read one digest from
    the registry at 18:33:16Z,
    `sha256:f4a251b853d0d6814e2aee133bab752e16f3db8defbc83896a459bd75627e6ff`.
  - **The image's scan**: `docker-publish`'s last job dispatched
    `image-scan` (`47891715825`, `success`), which read that digest on both
    architectures: 330 found, critical 0, high 68, 10 with a fixed version;
    none of nltk, pyjwt or digline-mcp among the 52 Python packages. Read at
    18:51:15Z, no Trivy alert is open and 10 are dismissed.
  - **The capture (step 6)**: the capture ran, and the pair was present for
    digline in both builds. In the quickstart's build `wait` and `pip` both
    read serial 44737976, and in the arm64 leg both read 44737976. Both
    builds began after the upload, so it had nothing to explain.
  - **The examples (steps 3 and 5)**: #1142 moved the eight locks to digline
    1.6.1 with `--upgrade-package digline`, written by uv 0.13.7, and merged
    at 18:47:01Z as `7b2638b1`. No plugin moved, so no other package is
    named, and no schema moved, so no floor moved. Eleven reports were
    rendered against the published 1.6.1, each run from a clean tree in a
    chain from `7b2638b1` with no provider key in the environment, each
    naming a commit `HEAD` reaches; `prompt-first` is held by judgement, as
    a live measurement. In each, nothing moved but the run's time and
    commit. `rag`'s `digline report` exits 1, because the comparison it
    renders says six checks got worse, as its 1.6.0 report did.
    `support-agent`'s run replayed its recording at no cost: its judge's
    counts read 0 in and 0 out. The
    dispatch of `ci.yml` against `main` after #1142's merge, `47894777881`
    on `7b2638b1`, read `success` at 18:58:07Z, every example leg green,
    `prompt-first`'s among them.
  - **The action (step 7)**: digline-action #39 moved the default to 1.6.1
    and merged at 18:46:05Z as `67b11def`; no fixture moved, since 1.6.1
    keeps schema 25. `v1.20.0` points there, its tag object `0c5cc7e4`. `v1`
    is moved by hand; read at 18:59:14Z, after `v1.20.0` was pushed, it
    still points at `866e3e36`, the merge that defaults to 1.6.0.
  - **The plugins**: none moved. Every plugin PyPI serves admits digline
    1.6.1, the line release-followup ticked on #1141.

- **v1.6.0 — a minor, the core alone on its tag.** Read by the follow-up's
  session, from the APIs and the logs, after the tag. Cut in two pull
  requests: #1133, the bump, merged at 13:54:32Z as `01256211`; #1134, the
  release, merged at 14:20:33Z as `ced52523`. The tag object is `76bbbe49`,
  its tagger date 14:21:13Z, and `publish` (`47840877960`) was created at
  14:21:18Z, attempt 1. It read `success`, every job green, the GitHub
  Release, the site's rebuild, the MCP registry's job and the four jobs of
  the provenance among them; the last ended at 14:28:57Z.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 14:25:19Z; the `PyPI` job was
    created at 14:25:19Z and started at 14:25:51Z, so it waited 32 seconds.
    Release follow-up #1135 ticked *the publish run records an approved*.
  - **Counts**: 12 `PASSED`, a wheel and an sdist for each of six packages;
    2 `publish`, 10 `skip` on TestPyPI's selection and on PyPI's, read
    before the gate; `imported 6`, in the TestPyPI install and again after
    PyPI; the quickstart's run, 3 calls.
  - **The installs, pinned to their bytes**: in `build`, ten installs, 100
    to 333 hashes a file; in `testpypi` and in `pypi`, the roster from the
    index, 438 hashes. Neither install was retried. The `testpypi` step read
    TestPyPI and PyPI once a round and ended at the sixth read, when both
    served `digline/1.6.0/json`.
  - **The index**: uploads at 14:26:14Z and 14:26:16Z; the wait saw
    `digline==1.6.0` after 0s, at serial 44726607. Read from outside at
    15:06:59Z: PyPI lists 1.6.0, its wheel and its sdist.
  - **The provenance**: the release carries `v1.6.0.intoto.jsonl`, 22103
    bytes, beside the two `.sigstore.json`. `slsa-verifier` v2.7.1, its
    darwin-arm64 binary matching the sha256 its repository publishes
    (`39abfcf5…`), verified both files PyPI serves against it with
    `--source-uri github.com/digline/digline --source-tag v1.6.0`: `PASSED`,
    exit 0, each. The control, `--source-tag v1.5.3`, failed: *expected tag
    'v1.5.3', got 'v1.6.0'*, exit 1.
  - **`docker-publish` (`47840877744`, step 2)** read `success`. The
    quickstart job's runner-side wait began at 14:21:33Z, before the upload,
    and served digline 1.6.0 after 331s, at 14:27:04Z; inside its build the
    four pins were `served` after 0s and `Successfully installed` named
    digline 1.6.0 in the same `RUN`. In the multi-arch build the amd64 leg
    was `CACHED`, so it proves nothing; arm64 ran, its four pins `served`
    and the same install. `1.6.0`, `1.6` and `latest` read one digest from
    the registry between 15:06:59Z and 15:08:27Z,
    `sha256:8fd0eb6b18312c6700e3da382df92da8e04469b18771201c4bc5fcb345cb02ea`.
  - **The image's scan**: `docker-publish`'s last job dispatched
    `image-scan` (`47843221571`, `success`), which read that digest on both
    architectures: 330 found, critical 0, high 68, 10 with a fixed version;
    none of nltk, pyjwt or digline-mcp among the 52 Python packages. Read at
    15:24:49Z, no Trivy alert is open and 10 are dismissed.
  - **The capture (step 6)**: the capture ran, and the pair was present for
    digline in both builds. In the quickstart's build `wait` and `pip` both
    read serial 44726607, and in the arm64 leg both read 44726607. Both
    builds began after the upload, so it had nothing to explain.
  - **The examples (steps 3 and 5)**: #1136 moved the eight locks to digline
    1.6.0 with `--upgrade-package digline`, written by uv 0.13.7, and merged
    at 15:20:58Z as `eccfc397`; `support-agent`'s is among them for the
    first time. No plugin moved, so no other package is named, and no schema
    moved, so no floor moved. Eleven reports were rendered against the
    published 1.6.0, each run from a clean tree in a chain from `eccfc397`
    with no provider key in the environment, each naming a commit `HEAD`
    reaches; `prompt-first` is held by judgement, as a live measurement. Ten
    gained `not_compared` in their tally, which 1.6.0 adds, and nothing else
    moved in them but the run's time and commit; `support-agent`'s already
    had it, and its replay on 1.6.0 judged every case and found nothing
    worse. `rag`'s `digline report` exits 1, because the comparison it
    renders says six checks got worse, as its 1.5.3 report did. The
    dispatch of `ci.yml` against `main` after #1136's merge,
    `47853026586` on `eccfc397`, read `success` at 15:30:12Z, every
    example leg green, `prompt-first`'s among them; `support-agent`'s replayed at no cost and said
    every case could be judged.
  - **The action (step 7)**: digline-action #38 moved the default to 1.6.0
    and merged at 15:19:32Z as `866e3e36`; no fixture moved, since 1.6.0
    keeps schema 25. `v1.19.0` points there, its tag object `8bfc063d`. `v1`
    is moved by Alessandro; read after `v1.19.0` was pushed, at 15:19Z, it
    still points at `7c577bbb`, the merge that defaults to 1.5.3.
  - **The plugins**: none moved. Every plugin PyPI serves admits digline
    1.6.0, the line release-followup ticked on #1135.

- **v1.5.3 — a patch, the core alone on its tag, and the image's Debian
  security fixes pinned.** Cut in two pull requests: #1116, the bump with
  the image's pins, merged at 10:23:27Z as `1c70aa35`; #1117, the release,
  merged at 10:35:49Z as `622f3f1d`. `tools/tag_names.py "digline 1.5.3"`
  on `622f3f1d` named one package, exit 0. The tag object is `649dc5e0`, its
  tagger date 10:36:12Z, and `publish` (`47639332567`) was created at
  10:36:15Z, attempt 1. It read `success`, every job green, the GitHub
  Release, the site's rebuild, the MCP registry's job and the four jobs of
  the provenance among them; the last ended at 10:42:41Z. Neither browser
  walkthrough was owed, said in the entry. The full suite ran once for the
  cut, on the release head's tree.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 10:39:58Z; the `PyPI` job was
    created at 10:39:59Z and started at 10:40:07Z, so it waited 8 seconds.
    Read every 20 seconds, the run was never seen `waiting`. Release
    follow-up #1118 ticked *the publish run records an approved*.
  - **Counts**: 12 `PASSED`, a wheel and an sdist for each of six packages;
    2 `publish`, 10 `skip` on PyPI's selection; `imported 6`, in the
    TestPyPI install and again after PyPI; the quickstart's run, 3 calls.
  - **The installs, pinned to their bytes**: in `build`, ten installs, 100
    to 333 hashes a file; in `testpypi` and in `pypi`, the roster from the
    index, 438 hashes. In `testpypi` the install was retried once, at
    10:38:41Z, and passed on the second try; in `pypi` it passed on the
    first. **The repair of 1.5.2's follow-up held**: the `testpypi` step read
    TestPyPI and PyPI once a round and ended at the sixth read, when TestPyPI
    served `digline/1.5.3/json`, about 50 seconds after the upload, where
    1.5.2's waited out PyPI's whole `TIMEOUT`.
  - **The index**: uploads at 10:40:29Z and 10:40:31Z; the wait saw
    `digline==1.5.3` after 0s, and `/pypi/digline/1.5.3/json` answered 200
    at the sixth read, after 50s. Read from outside at 11:03:39Z: 200.
  - **The provenance**: the release carries `v1.5.3.intoto.jsonl`, 22247
    bytes, beside the two `.sigstore.json`. `slsa-verifier` v2.7.1, its
    darwin-arm64 binary matching the sha256 its repository publishes
    (`39abfcf5…`), verified both files PyPI serves against it with
    `--source-uri github.com/digline/digline --source-tag v1.5.3`: `PASSED`,
    exit 0, each. The control, `--source-tag v1.5.2`, failed: *expected tag
    'v1.5.2', got 'v1.5.3'*, exit 1.
  - **`docker-publish` (`47639332318`, step 2)** read `success`. The
    quickstart job's runner-side wait began at 10:36:30Z, before the upload,
    and served digline 1.5.3 after 331s, at 10:42:01Z; inside its build the
    four pins were `served` after 0s, and the apt step installed the pinned
    openssl and libzstd packages. In the multi-arch build the amd64 leg was
    `CACHED`, apt and install included, so it proves nothing; arm64 ran,
    apt included. `1.5.3`, `1.5` and `latest` read one digest at 10:48:16Z,
    `sha256:08a748864b046b9c9542ba4f265f77adc7e5fb17f0d0705c27a6fa0839bb7982`,
    and `1.5.3-does-not-exist` is not found.
  - **The image's scan**: `docker-publish`'s last job dispatched
    `image-scan` (`47640355812`, `success`), which read that digest on both
    architectures: 328 found, critical 0, high 68, 10 with a fixed version;
    none of nltk, pyjwt or digline-mcp among the 52 Python packages. Read at
    10:48:28Z, the 40 Trivy alerts open before the tag read `fixed`, none
    closed by hand, and no Trivy alert is open. The 10 with a fixed version
    are 10 alerts already dismissed: eight in the `pip` the image keeps, and
    two in `login.defs` and `passwd`, whose fix is to `newgidmap`, in `uidmap`,
    which the image does not contain.
  - **The capture (step 6)**: the capture ran, and the pair was present for
    digline in both builds. In the quickstart's build `wait` and `pip` both
    read serial 44670125, and in the arm64 leg both read 44670125. Both
    builds began after the upload, so it had nothing to explain.
  - **The examples (steps 3 and 5)**: the seven locks moved to digline 1.5.3
    with `--upgrade-package digline`, written by uv 0.13.7 with `revision =
    5` kept. No plugin moved, so no other package is named, and no schema
    moved, so no floor moved. Ten reports were rendered against the
    published 1.5.3, each run from a clean tree in a chain from `2a609f45`,
    each naming a commit `HEAD` reaches; `prompt-first` is held by
    judgement, as a live measurement. Nine gained the section on what
    passing every sample does not rule out, which 1.5.3 adds, and nothing
    else moved in them; `rag`'s `digline report` exits 1, because the
    comparison it renders says six checks got worse, as its 1.5.2 report
    did. The dispatch of `ci.yml` waits for this pull request's merge.
  - **The action (step 7)**: digline-action #37 moved the default to 1.5.3
    and merged at 11:04:04Z as `7c577bbb`; no fixture moved, since 1.5.3
    reads schema 25 as 1.5.2 does. `v1.18.0` points there, its tag object
    `ad2dd971`. `v1` is moved by Alessandro; read at 11:04:14Z it still
    points at `e138928f`, the merge that defaults to 1.5.2.
  - **The plugins**: none moved. Every plugin PyPI serves admits digline
    1.5.3, the line release-followup ticked on #1118.

- **v1.5.2 — a patch, the core alone on its tag, and the first release with
  a SLSA provenance on its GitHub Release.** Cut in two pull requests, as
  *The bump and the release are two pull requests* asks: #1111, the bump,
  merged at 11:11:47Z as `400db600`; #1112, the release, merged at 11:30:12Z
  as `4d3d5ce4`. `tools/tag_names.py "digline 1.5.2"` on `4d3d5ce4` named one
  package, exit 0. The tag object is `4a554a25`, its tagger date 11:30:41Z,
  and `publish` (`47514834329`) was created at 11:30:45Z, attempt 1. It read
  `success`, every job green, the GitHub Release, the site's rebuild, the MCP
  registry's job and the four jobs of the provenance among them; the last
  ended at 12:31:20Z. Neither browser walkthrough was owed, said in the
  entry.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 11:44:49Z, the `PyPI` job read
    `waiting` at 11:44:58Z, and it started at 12:28:43Z, after Alessandro's
    click, and ended at 12:30:16Z.
  - **Counts**: 12 `PASSED`, a wheel and an sdist for each of six packages;
    2 `publish`, 10 `skip` on PyPI's selection; `imported 6`, in the
    TestPyPI install and again after PyPI; the quickstart's run, 3 calls.
  - **The installs, pinned to their bytes** (the first release under
    `--require-hashes`, from #1110): in `build`, ten installs, each wheel on
    its own and each plugin beside the core, 100 to 333 hashes a file; in
    `testpypi` and in `pypi`, the roster from the index, 438 hashes, each on
    the first try. The `testpypi` step waited for
    `https://pypi.org/pypi/digline/1.5.2/json` through its whole `TIMEOUT`,
    60 reads, for a version only TestPyPI could serve at that point: about
    ten of the step's eleven minutes. The follow-up's pull request repairs
    it, so that an index is waited for only until one serves the version.
  - **The index**: uploads at 12:29:04Z and 12:29:06Z; the wait saw
    `digline==1.5.2` after 10s, and `/pypi/digline/1.5.2/json` answered 200
    at the fifth read, after 40s. Read from outside at 12:31:59Z: 200.
  - **The provenance**: the release carries `v1.5.2.intoto.jsonl`, 22247
    bytes, beside the two `.sigstore.json`. `slsa-verifier` v2.7.1, its
    binary matching the sha256 its repository publishes (`39abfcf5…`),
    verified both files PyPI serves against it with `--source-uri
    github.com/digline/digline --source-tag v1.5.2`: `PASSED`, exit 0, each.
    The control, `--source-tag v1.5.1`, failed: *expected tag 'v1.5.1', got
    'v1.5.2'*, exit 1.
  - **`docker-publish` (`47514834032`, step 2)** read `success`. Its install
    read `served` for the four pins and installed digline 1.5.2,
    digline-anthropic 0.11.0, digline-openai 0.9.0 and digline-bedrock
    0.10.0. The quickstart job's wait served digline 1.5.2 after 0s at
    12:29:32Z: the job started at 12:29:28Z, after the upload. The amd64 leg
    was `CACHED`, install included, so it proves nothing; arm64 ran. `1.5.2`,
    `1.5` and `latest` read one digest at 12:35:54Z,
    `sha256:0fae3f8a94dca5d78336033f8fddb38e08bbf2e0deb2b73adfe5598305210181`,
    and `1.5.2-does-not-exist` is not found.
  - **The image's scan**: `docker-publish`'s last job dispatched
    `image-scan` (`47520473274`, `success`), which read that digest on both
    architectures: 368 found, critical 0, high 75, 50 with a fixed version;
    none of nltk, pyjwt or digline-mcp among the 52 Python packages. The 40
    Trivy alerts open before the tag are open on the new digest, read at
    12:36Z, and none was closed by hand.
  - **The capture (step 6)**: the capture ran, and the pair was present for
    digline in both builds. In the quickstart's build `wait` and `pip` both
    read serial 44632159, and in the arm64 leg both read 44632159. Both
    builds began after the upload, so it had nothing to explain.
  - **The examples (steps 3 and 5)**: the seven locks moved to digline 1.5.2
    with `--upgrade-package digline`, written by uv 0.13.7 with `revision =
    5` kept. No plugin moved, so no other package is named, and no schema
    moved, so no floor moved. Ten reports were rendered against the
    published 1.5.2, each run from a clean tree in a chain from `9ba25119`,
    each naming a commit `HEAD` reaches; `prompt-first` is held by
    judgement, as a live measurement. `rag`'s `digline report` exits 1,
    because the comparison it renders says six checks got worse, as its 1.5.1
    report did. The dispatch of `ci.yml` waits for this pull request's merge.
  - **The action (step 7)**: digline-action #36 moved the default to 1.5.2
    and merged at 12:43:40Z as `e138928f`; no fixture moved, since 1.5.2
    reads schema 25 as 1.5.1 does. `v1.17.0` points there, its tag object
    `250773b9`. `v1` is moved by Alessandro; read at 12:43:53Z it still
    points at `16790bbf`, the merge that defaults to 1.5.1.
  - **The plugins**: none moved. Every plugin PyPI serves admits digline
    1.5.2, the line release-followup ticked on #1113.

- **digline-mcp-v0.11.1 — a named tag after the core, one package, its
  registry entry, and the fix of an advisory.** #1103 merged at 13:33:27Z as
  `9ff05994`; `tools/tag_names.py "digline-mcp 0.11.1"` on that commit named
  one package, exit 0. The tag object is `3fd75ada`, its tagger date
  13:33:57Z. `publish` (`47345028163`) read `success`; `digline-mcp on the
  MCP registry` among its jobs ended at 13:38:24Z, its log reading
  *Server dev.digline/digline-mcp version 0.11.1*.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 13:36:55Z, the `PyPI` job read
    `waiting` at 13:37:04Z, and it started at 13:37:30Z, after Alessandro's
    click, and ended at 13:38:12Z.
  - **Counts**: 12 `PASSED`; 2 `publish`, 10 `skip`; `imported 6`, in the
    TestPyPI install and again after PyPI. Uploads at 13:37:45Z and
    13:37:46Z; the wait served `digline-mcp==0.11.1` after 10s.
  - **Read from outside**: 404 at 13:37:38Z, while the `PyPI` job ran, and
    404 again at 13:38:35Z, after the registry's job had read the page
    served at 13:38:22Z; 200 at 13:38:48Z with the cache bypassed. The
    second 404 was a cached answer to the first, not the index.
  - **The advisory**: GHSA-333p-3wrq-vcc9, published at 13:46:26Z, low,
    CWE-200, names digline-mcp `0.11.0` as affected and `0.11.1` as patched.
    It carries no CVE, read at 13:48Z; *SECURITY.md* holds that one is
    requested for every advisory, and requesting it is the maintainer's.

- **v1.5.1 — a patch, the core alone on its tag, and digline-mcp 0.11.1
  after it on a tag of its own.** Cut in two pull requests, as *The bump and
  the release are two pull requests* asks: #1100, the bump, merged at
  12:46:25Z as `17077979`; #1101, the release, merged at 13:03:07Z as
  `54f21c10`. `tools/tag_names.py "digline 1.5.1"` on `54f21c10` named one
  package, exit 0. The tag object is `b417380b`, its tagger date 13:03:34Z,
  and `publish` (`47340059095`) started at 13:03:38Z, attempt 1. It read
  `success`, every job green, the GitHub Release, the site's rebuild and the
  MCP registry's job among them; the last ended at 13:09:58Z. Neither
  browser walkthrough was owed, said in the entry.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 13:06:44Z, the `PyPI` job read
    `waiting` at 13:07:03Z, and it started at 13:08:04Z, after Alessandro's
    click, and ended at 13:09:36Z.
  - **Counts**: 12 `PASSED`, a wheel and an sdist for each of six packages;
    2 `publish`, 10 `skip` on PyPI's selection; `imported 6`, in the
    TestPyPI install and again after PyPI; the quickstart's run, 3 calls.
  - **The index**: uploads at 13:08:21Z and 13:08:23Z; the wait saw
    `digline==1.5.1` after 10s, and `/pypi/digline/1.5.1/json` answered 200
    at the fifth read, after 40s. Read from outside at 13:15:04Z: 200.
  - **`docker-publish` (`47340059067`, step 2)** read `success`, its scan of
    the published image included (`image-scan`, `47341950103`, `success`).
    Its install read `served` for the four pins and installed digline 1.5.1,
    digline-anthropic 0.11.0, digline-openai 0.9.0 and digline-bedrock
    0.10.0. The quickstart job's wait served digline 1.5.1 after 300s: it
    began at the tag, and the index served the version once the `PyPI` job
    ran. The amd64 leg was `CACHED`, install included, so it proves nothing;
    arm64 ran. `1.5.1`, `1.5` and `latest` read one digest at 13:50:46Z,
    `sha256:f6985d085394b1fd9f3ae202de97cb702303d857108e821d9cce1148ecabc071`,
    and `1.5.1-does-not-exist` is not found.
  - **The image's alerts**: built on the pinned base
    `python:3.12-slim@sha256:5b5fe805…`, to which the tag still resolved at
    13:48Z. The 40 Trivy alerts open before the tag are open on the new
    digest, read at 13:48:26Z: 13 openssl CVEs in `libssl3t64`, `openssl`
    and `openssl-provider-legacy` at `3.5.9-1~deb13u1`, fixed in
    `3.5.10-1~deb13u1`, and alert 246, `libzstd1` at `1.5.7+dfsg-1`, fixed
    in `1.5.7+dfsg-1+deb13u1`. None was closed by hand. They go with the
    first image built on a base that carries the fixed packages.
  - **The capture (step 6)**: the capture ran, and the pair was present for
    digline in both builds. In the quickstart's build `wait` and `pip` both
    read serial 44583504; in the arm64 leg `wait` read 44572586, the index
    before the upload, at 13:12:00Z, then 44583504, and `pip` read 44583504.
    In `publish`'s wait, the read at 13:08:25Z saw serial 44572586 and the
    wait served 1.5.1 after 10s. It agreed once served, and the race was the
    wait's.
  - **The examples (steps 3 and 5)**: the seven locks moved to digline 1.5.1
    with `--upgrade-package digline`, written by uv 0.13.7 with `revision =
    5` kept. No lock names digline-mcp: `operator`, which depends on it,
    keeps none, and its `digline-mcp>=0.7,<0.12` admits 0.11.1. No schema
    moved, so no floor moved. Ten reports were rendered against the
    published 1.5.1, each run from a clean tree in a chain from `b9fb1eb3`,
    each naming a commit `HEAD` reaches; `prompt-first` is held by
    judgement, as a live measurement. The step-5 rule as corrected for
    1.5.0 reads ten inside and none curated. `rag`'s `digline report` exits
    1, because the comparison it renders says six checks got worse, as its
    1.5.0 report did. The dispatch of `ci.yml` waits for this pull
    request's merge.
  - **The action (step 7)**: digline-action #35 moved the default to 1.5.1
    and merged at 13:52:26Z as `16790bbf`; no fixture moved, since 1.5.1
    reads schema 25 as 1.5.0 does. `v1.16.0` points there, its tag object
    `b733caa4`. `v1` is moved by Alessandro; read at 13:52:39Z it still
    points at `02dd6fe4`, the merge that defaults to 1.5.0.
  - **The plugins**: none moved. Every plugin PyPI serves admits digline
    1.5.1, the line release-followup ticked on #1102.

- **pytest-digline-v0.7.0 — a named tag after the core, one package.** #1097
  merged at 09:54:03Z as `ce0c9d46`; `tools/tag_names.py "pytest-digline
  0.7.0"` on that commit named one package, exit 0. The tag object is
  `302a5fd1`, pushed at 09:54:40Z. `publish` (`47310935048`) read `success`.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 09:56:55Z, the `PyPI` job read
    `waiting` until Alessandro's click, and it started at 09:57:04Z and
    ended at 09:58:36Z.
  - **Counts**: 12 `PASSED`; 2 `publish`, 10 `skip`. Uploads at 09:57:25Z
    and 09:57:27Z. Read from outside at 09:58:53Z: 200.

- **digline-mcp-v0.11.0 — a named tag after the core, one package, and its
  registry entry.** #1096 merged at 09:34:10Z as `3e229d88`; `tools/tag_names.py
  "digline-mcp 0.11.0"` on that commit named one package, exit 0. The tag
  object is `e8050ae4`, pushed at 09:34:37Z. `publish` (`47307809674`) read
  `success`, `digline-mcp on the MCP registry` among its jobs, ended at
  09:38:45Z.
  - **The gate.** This session did not read the run's `approvals` record.
    `TestPyPI, then install from it` ended at 09:36:55Z, and the `PyPI` job
    started at 09:37:05Z and ended at 09:38:33Z.
  - **Counts**: 12 `PASSED`; 2 `publish`, 10 `skip`. Uploads at 09:37:23Z
    and 09:37:24Z. Read from outside at 09:39:00Z: 200.

- **digline-openai-v0.9.0 — a named tag after the core, one package.** #1095
  merged at 09:11:32Z as `3eaeafcb`; `tools/tag_names.py "digline-openai
  0.9.0"` on that commit named one package, exit 0. The tag object is
  `3e9a0edb`, pushed at 09:12:10Z. `publish` (`47304315045`) read `success`.
  - **The gate.** This session did not read the run's `approvals` record.
    The `PyPI` job read `waiting` at 09:15:00Z, and started at 09:17:45Z and
    ended at 09:19:08Z.
  - **Counts**: 12 `PASSED`; 2 `publish`, 10 `skip`. Uploads at 09:18:00Z
    and 09:18:01Z. Read from outside at 09:19:19Z: 200.

- **digline-bedrock-v0.10.0 — one named tag, two packages: digline-anthropic
  0.11.0 and digline-bedrock 0.10.0.** One tag for the two because
  digline-bedrock 0.9.1 required `digline-anthropic<0.11`, and the install
  after TestPyPI would have refused 0.11.0 alone, as it refused 0.10.0. #1094
  merged at 08:50:05Z as `a490e94f`; `tools/tag_names.py "digline-anthropic
  0.11.0, digline-bedrock 0.10.0"` on that commit named the two, exit 0.
  The tag object is `c1738e9d`, pushed at 08:50:45Z. `publish`
  (`47301093659`) read `success`.
  - **The gate.** This session did not read the run's `approvals` record.
    The `PyPI` job read `waiting` at 08:53:59Z, and started at 08:54:29Z and
    ended at 08:55:51Z.
  - **Counts**: 12 `PASSED`; 4 `publish`, 8 `skip`. Uploads from 08:54:49Z
    to 08:54:52Z. Read from outside at 08:58:32Z: 200 for both.

- **v1.5.0 — a minor, the core alone on its tag, and five plugins after it,
  on four tags.** Cut in two pull requests, as *The bump and the release are
  two pull requests* asks: #1091, the bump, merged at 07:45:27Z as
  `3fe92fdd`; #1092, the release, merged at 07:58:00Z as `b59a46b5`.
  `tools/tag_names.py "digline 1.5.0"` on `b59a46b5` named one package,
  exit 0. The tag object is `7309ee09`, its tagger date 07:58:32Z, and
  `publish` (`47293549283`) started at 07:58:36Z, attempt 1. It read
  `success`, every job green, the GitHub Release, the site's rebuild and the
  MCP registry's job among them; the last ended at 08:08:34Z.
  - **The gate.** This session did not read the run's `approvals` record.
    The `PyPI` job read `waiting` at 08:02:10Z, and started at 08:06:43Z,
    after Alessandro's click, and ended at 08:08:11Z.
  - **Counts**: 12 `PASSED`, a wheel and an sdist for each of six packages;
    2 `publish`, 10 `skip` on PyPI's selection; `imported 6`, in the
    TestPyPI install and again after PyPI; the quickstart's run, 3 calls.
  - **The index**: uploads at 08:07:00Z and 08:07:02Z; the wait saw
    `digline==1.5.0` after 10s, and `/pypi/digline/1.5.0/json` answered 200
    at the fifth read, after 40s. Read from outside at 08:17:43Z: 200.
  - **`docker-publish` (`47293549391`, step 2)** read `success`, its scan of
    the published image included. Its install read `served` for the four
    pins and installed digline 1.5.0, digline-anthropic 0.10.2,
    digline-bedrock 0.9.1 and digline-openai 0.8.0, the plugins the
    Dockerfile pinned at the tag; the plugins released after it reach an
    image with the next `v*` tag. The wait for digline 1.5.0 served it at
    once. The amd64 leg was `CACHED`, install included, so it proves
    nothing; arm64 ran. `1.5.0`, `1.5` and `latest` read one digest at
    10:12Z,
    `sha256:4ed9fabbfc5b1e275dfe948e782f3679318db507be18034c49d85d660fddba9a`,
    whose `libzstd1` is still `1.5.7+dfsg-1`, so Trivy's alert 246 stays.
  - **The capture (step 6)**: the capture ran, and the pair was present for
    digline. In the image's build `wait` and `pip` both read serial
    44572586. In `publish`'s wait, the read at 08:07:05Z saw serial
    44368739, the index before the upload, and the wait served 1.5.0 after
    10s. It agreed once served, and the race was the wait's.
  - **The examples (steps 3 and 5)**: the seven locks moved to digline 1.5.0
    with `--upgrade-package digline`, written by uv 0.13.7 with `revision =
    5` kept; the three that name digline-anthropic were locked with
    `--upgrade-package digline-anthropic` too, and moved to 0.11.0. No
    schema moved, so no floor moved. Ten reports were rendered against the
    published 1.5.0, each run from a clean tree in a chain from `29e42985`,
    each naming a commit `HEAD` reaches; `prompt-first` is held by
    judgement, as a live measurement. **Seven of the ten read as curated to
    the step-5 rule**, which looks for `-dirty` anywhere in the file: 1.5.0's
    headline names the two runs' commits, and the reference's carries its
    own `-dirty`. The reports' Code version is clean in every one. The
    dispatch of `ci.yml` waits for this pull request's merge.
  - **The action (step 7)**: digline-action #34 moved the default to 1.5.0
    and merged at 10:15Z as `02dd6fe4`; no fixture moved, since 1.5.0 reads
    schema 25 as 1.4.0 does. `v1.15.0` points there, its tag object
    `841e20d9`. `v1` is moved by Alessandro; read at 10:16Z it still points
    at `a7cf7287`, the merge that defaults to 1.4.0.
  - **The plugins**: each released after the core, its floor raised to
    `digline>=1.5.0,<2` in its own pull request once the index served 1.5.0,
    in the entries above.

- **digline-anthropic-v0.10.2 — a named tag after the core, one package.**
  #1058 merged at 11:27:11Z as `4dd8292f`, after `main` was merged into it
  with one conflict, in *Owed to the next version*: each side had deleted a
  different row, and the resolution kept neither. `tools/tag_names.py
  "digline-anthropic 0.10.2"` ran on that merge commit, which was
  `origin/main`, at 11:27:41Z: one package, named, exit 0. The tag object is
  `3e4de84b`, pushed at 11:27:52Z. `publish` (`46409565525`) read `success`
  at 12:20:02Z. The image job was red on the pull request, waiting for a
  version the index did not serve, as on #1022 and #1023.
  - **The gate.** This session did not read the run's `approvals` record.
    The `PyPI` job read `waiting` at 11:30:12Z and started at 12:18:14Z.
  - **Counts**: 12 `PASSED`; 2 `publish`, 10 `skip`.
  - **The index**: uploads at 12:18:36Z and 12:18:38Z; the wait saw
    `digline-anthropic==0.10.2` after 0s, and its JSON answered 200 after
    50s. Read from outside at 12:20:11Z: 200, and `9.9.9`, 404;
    `requires_dist` reads `anthropic>=0.40`, `digline<2,>=1.1.1`.
  - **The examples**: the three locks that name it move to 0.10.2 in the
    pull request that writes this entry. The image reaches it with the next
    `v*` tag.

- **pytest-digline-v0.6.2 — a named tag after the core, one package.** #1057
  merged at 11:01:06Z as `c3a13f20`, after `main` was merged into it.
  `tools/tag_names.py "pytest-digline 0.6.2"` ran on that merge commit, which
  was `origin/main`, at 11:01:17Z: one package, named, exit 0. The tag object
  is `3942cd4c`, pushed at 11:01:31Z. `publish` (`46405416223`) read
  `success`; its `PyPI` job ended at 11:12:24Z.
  - **The gate.** This session did not read the run's `approvals` record.
    The `PyPI` job read `waiting` at 11:04:10Z and started at 11:11:00Z.
  - **Counts**: 12 `PASSED`; 2 `publish`, 10 `skip`.
  - **The index**: uploads at 11:11:16Z and 11:11:17Z; the wait saw
    `pytest-digline==0.6.2` after 0s, and its JSON answered 200 after 50s.
    Read from outside at 11:15:18Z: 200, and `9.9.9`, 404; `requires_dist`
    reads `digline<2,>=1.1.1`, `pytest>=8.0`. No example locks it.

- **v1.4.0 — a minor for schema 25 and `OUTPUT_VERSION` 6, the core alone
  on its tag, and two plugins after it, each on a tag of its own.** #1047
  merged at 10:19:43Z as `b6ab249e`, on the head `6c93055f`. The tag object
  is `8beae0c2`, its tagger date 10:20:18Z, and `publish` (`46399067638`)
  started at 10:20:27Z, attempt 1. This session did not run
  `tools/tag_names.py` before the tag: read on `b6ab249e` at 10:31:47Z, after
  the upload, it says *nothing to publish*, exit 1, which is what it says of
  a tree whose every version the index serves. `publish` read `success`,
  every job green, the GitHub Release and the MCP registry's job among them;
  the last job ended at 10:26:48Z.
  - **The gate.** This session did not read the run's `approvals` record,
    and did not see the `PyPI` job waiting: `TestPyPI, then install from it`
    ended at 10:23:24Z, and the `PyPI` job started at 10:24:49Z.
  - **Counts**: 12 `PASSED`, a wheel and an sdist for each of six packages;
    2 `publish`, 10 `skip`, on TestPyPI and on PyPI's selection before the
    gate alike; `imported 6`; the quickstart's run, 3 calls.
  - **The index**: uploads at 10:25:07Z and 10:25:10Z; the wait saw
    `digline==1.4.0` after 10s, and `/pypi/digline/1.4.0/json` answered 200
    at the fifth read, after 40s. Read from outside at 10:27:00Z: 200; and
    `9.9.9`, read at 10:34:33Z, 404.
  - **`docker-publish` (`46399067645`, step 2)** read `success` at
    10:32:30Z. Its install read `served` for the four pins and installed
    digline 1.4.0, digline-anthropic 0.10.1, digline-bedrock 0.9.1 and
    digline-openai 0.8.0, the plugins the Dockerfile pinned at the tag; the
    plugins released after it reach an image with the next `v*` tag. The
    wait for digline 1.4.0 served it at once. The amd64 leg was `CACHED`,
    install included, so it proves nothing; arm64 ran. `1.4.0`, `1.4` and
    `latest` read one digest at 10:32:50Z,
    `sha256:f51f1568de649a53ee3b14087eb61c071b58deb24da06e0cadcdfa155fe0273b`,
    and `1.3.0` its own, `sha256:6995fb99…`, as the control.
  - **The capture (step 6)**: the capture ran, and the pair was present for
    digline. In the image's build `wait` and `pip` both read serial
    44368739. In `publish`'s wait, the first read, at 10:25:13Z, saw serial
    43721762 and an index that did not list 1.4.0, and the second, at
    10:25:23Z, saw 44368739 and 1.4.0. It agreed once served, and the race
    was the wait's.
  - **The examples (steps 3 and 5)**: the seven locks moved to digline 1.4.0
    with `--upgrade-package digline`, written by uv 0.13.7 with `revision =
    5` kept; the three that name digline-anthropic were locked with
    `--upgrade-package digline-anthropic` too and stay on 0.10.1, the
    version PyPI served, until its next release is out. The schema moved, so the
    eleven floors rose to `digline>=1.4.0,<2` with the locks. Ten reports
    were rendered against 1.4.0, each run from a clean tree in a chain from
    `b409e579`, each naming a commit `HEAD` reaches and none `-dirty`;
    `prompt-first` is held by judgement, as a live measurement. The dispatch
    of `ci.yml` waits for this pull request's merge.
  - **The action (step 7)**: digline-action #33 moved the default to 1.4.0,
    with its fixtures migrated to schema 25 by the 1.4.0 image, merged at
    10:38:13Z as `a7cf7287`; `v1.14.0` points there, its tag object
    `e9803c51`. `v1` did not move: the session's forced update of it was
    refused, and read at 10:38:44Z it still points at `57da1ded`, the
    merge that defaults to 1.3.0.
  - **What changed under each plugin's `src/` since the tag that published
    its version**, read with `git diff --stat <tag> b6ab249e` at 10:31:47Z,
    after the tag:
    - digline-anthropic, since `digline-anthropic-v0.10.1`: `pricing.py`;
      its next release.
    - digline-bedrock, since `digline-bedrock-v0.9.1`: nothing.
    - digline-mcp, since `digline-mcp-v0.10.0`: nothing.
    - digline-openai, since `digline-openai-v0.8.0`: nothing.
    - pytest-digline, since `pytest-digline-v0.6.1`: `plugin.py`; its
      next release.

- **digline-mcp-v0.10.0 — a named tag after the core, one package, and its
  registry entry.** #1025 merged at 11:24:45Z as `335f6b5e`, the floor raised
  to `digline>=1.3.0,<2` once PyPI served 1.3.0; `tools/tag_names.py
  "digline-mcp 0.10.0"` ran on it, `origin/main`, immediately before the tag:
  one package, named, exit 0. The tag object is `018a878c`, pushed at
  11:25:17Z. `publish` (`43857594662`) read `success` at 11:35:40Z.
  - **The gate.** This session did not read the run's `approvals` record.
    The `PyPI` job read `waiting` at 11:27:52Z and started at 11:33:58Z.
  - **Counts**: 16 `PASSED`; 2 `publish`, 10 `skip`.
  - **The index**: uploads at 11:34:09Z and 11:34:10Z; the wait saw
    `digline-mcp==0.10.0` after 0s. Read from outside at 11:35:45Z: 200, and
    `9.9.9`, 404; `requires_dist` reads `digline<2,>=1.3.0`.
  - **The registry**: `mcp-registry` published `dev.digline/digline-mcp`
    0.10.0, read at 11:35:56Z `active`, `isLatest` true, published at
    11:35:33Z; 0.9.1 reads `isLatest` false.

- **digline-openai-v0.8.0 — a named tag after the core, one package.** #1022
  merged at 11:10:26Z as `5e3d3571`, after `main` was merged into it with
  two conflicts, in `docker/Dockerfile` and `RELEASING.md`, each resolved by
  keeping both sides' versions and deletions, and `uv.lock` regenerated
  rather than taken from the three-way merge. `tools/tag_names.py
  "digline-openai 0.8.0"`: one package, exit 0. The tag object is
  `837e1946`, pushed at 11:10:55Z. `publish` (`43855460873`) read `success`
  at 11:17:21Z.
  - **The gate.** This session did not read the run's `approvals` record.
    The `PyPI` job read `waiting` at 11:12:52Z and started at 11:15:52Z.
  - **Counts**: 16 `PASSED`; 2 `publish`, 10 `skip`.
  - **The index**: uploads at 11:16:09Z and 11:16:10Z; the wait saw
    `digline-openai==0.8.0` after 10s. Read from outside at 11:17:26Z: 200,
    and `9.9.9`, 404. 0.8.0 carries the *Security* entry owed as 0.7.1 and
    never released.

- **digline-anthropic-v0.10.1 — one named tag, two packages:
  digline-anthropic 0.10.1 and digline-bedrock 0.9.0.** digline-bedrock
  0.9.0 requires `digline-anthropic>=0.10.1,<0.11`, so the two are published
  together, by Alessandro Prandini's decision of 2026-11-16 (P-1697, and
  P-1699 for the tag's name). The tag is on #1024's merge commit,
  `3873d485`, merged at 10:57:40Z: #1024 gave `publish.yml`'s per-plugin
  install `--find-links dist/`, without which the tag below failed.
  `tools/tag_names.py "digline-anthropic 0.10.1, digline-bedrock 0.9.0"`:
  two packages, named, exit 0. The tag object is `9121992c`, pushed at
  10:58:09Z. `publish` (`43853525543`) read `success` at 11:02:17Z.
  - **The gate.** This session did not read the run's `approvals` record.
    The `PyPI` job read `waiting` at 11:01:00Z and started at 11:01:13Z.
  - **Counts**: 20 `PASSED`; 4 `publish`, 8 `skip`.
  - **The index**: digline-anthropic 0.10.1 uploaded at 11:01:22Z and
    11:01:25Z, digline-bedrock 0.9.0 at 11:01:23Z and 11:01:26Z; the wait
    saw each after 10s. Read from outside at 11:02:22Z: 200 for both, and
    `9.9.9`, 404; digline-bedrock's `requires_dist` reads
    `digline-anthropic<0.11,>=0.10.1`.

- **digline-bedrock-v0.9.0 — a tag that published nothing.** #1023 merged at
  10:43:19Z as `851692f0`, and `tools/tag_names.py "digline-anthropic
  0.10.1, digline-bedrock 0.9.0"` named two packages, exit 0. The tag object
  is `dcaee41b`, pushed at 10:43:38Z, annotated with both. `publish`
  (`43851418395`) failed at 10:44:52Z in *Build and check every package*,
  before any upload: the per-plugin install gave pip no `--find-links
  dist/`, so digline-bedrock's requirement on digline-anthropic 0.10.1 was
  looked for on the index, which did not serve it. TestPyPI and PyPI were
  skipped; read at 10:47:24Z, TestPyPI answered 404 for both versions. The
  tag stays on `main`, and the two packages went out on
  `digline-anthropic-v0.10.1`, above.

- **digline-anthropic-v0.10.0 — a tag that never reached PyPI.** #1016
  merged at 10:16:29Z as `1011646a`, and `tools/tag_names.py
  "digline-anthropic 0.10.0"` named one package, exit 0. The tag object is
  `6d116e1a`, pushed at 10:16:58Z. `publish` (`43847433695`) uploaded
  digline-anthropic 0.10.0 to TestPyPI, and its install then refused it,
  `ResolutionImpossible`: digline-bedrock 0.8.1 requires
  `digline-anthropic<0.10`. The `pypi` job was skipped, and a second attempt
  failed the same way. Read at 10:22:23Z: TestPyPI serves 0.10.0, 200, and
  PyPI does not, 404. The tag stays, by *A tag whose publish stops before
  PyPI*, and digline-anthropic takes 0.10.1, published with digline-bedrock
  0.9.0 on one tag. `release-followup` opened no issue for it: it asks about
  `v*` tags.

- **v1.3.0 — a minor for schema 24, the core alone on its tag, and the
  plugins after it, each on a tag of its own.** By Alessandro Prandini's
  decision of 2026-11-16 (P-1694), cut before ADR 0067 and 0068 are built.
  #1014 merged at 09:50:16Z as `0cb600d2`, on the head `3a9b6905`, which
  added the walkthroughs' lines to `85bbf69d`, the head they ran on.
  `tools/tag_names.py "digline 1.3.0"` ran on that merge commit, which was
  `origin/main`, immediately before the tag: one package, named, exit 0. The
  tag object is `ee12c91b`, pushed at 09:50:53Z. `publish` (`43843451344`)
  read `success` at 10:02:40Z, every job green, the GitHub Release among
  them.
  - **The gate.** This session did not read the run's `approvals` record. The
    `PyPI` job read `waiting` at 09:54:36Z and started at 10:00:50Z.
  - **Counts**: 16 `PASSED`; 2 `publish`, 10 `skip`.
  - **The index**: uploads at 10:01:04Z and 10:01:06Z; the wait saw
    `digline==1.3.0` after 10s. Read from outside at 10:02:24Z: 200, and
    `9.9.9`, 404.
  - **`docker-publish` (`43843451314`, step 2)** read `success`. Its install
    read `served` for the four pins and installed digline 1.3.0,
    digline-anthropic 0.9.1, digline-bedrock 0.8.1 and digline-openai 0.7.0,
    the plugins the Dockerfile pinned at the tag; the plugins released after
    it reach an image with the next `v*` tag. The wait for digline 1.3.0
    served it once after 601s and twice at once. Neither leg's install was
    `CACHED`. `1.3.0`, `1.3` and `latest` read one digest,
    `sha256:6995fb9918e5cf768de88d9a7063cfe0a17df3e525cd135f8de657604645b52e`,
    and `1.2.0` its own, `sha256:ea4767c8…`, as the control. The base is
    the `python:3.12-slim` of #1013 (`e3608a78`).
  - **The capture (step 6)**: the capture ran, and the pair was present for
    digline. `wait` read serial 43453156 from 09:51:10Z to 10:00:42Z, before
    the index listed 1.3.0, and 43721762 from 10:01:12Z; `pip` read 43721762
    twice. It agreed once served, and the race was the wait's.
  - **The examples (steps 3 and 5)**: the seven locks moved to digline 1.3.0
    with `--upgrade-package digline`, and the three that name
    digline-anthropic to 0.10.1, written by uv 0.13.7 with `revision = 5`
    kept; no example locks digline-mcp, and `operator` admits `<0.11`. The
    schema moved, so the eleven floors rose to `digline>=1.3.0,<2` with the
    locks. Ten reports were rendered against 1.3.0, each run from a clean tree
    in a chain from `6fdc3439`, each naming a commit `HEAD` reaches;
    `prompt-first` is held by judgement, as a live measurement. The dispatch
    of `ci.yml` waits for this pull request's merge.
  - **The action (step 7)**: digline-action #32 moved the default to 1.3.0,
    with its fixtures migrated to schema 24 by the 1.3.0 image, merged at
    `57da1ded`; `v1.13.0` and `v1` point there, `v1` moved from `8bca2a38`
    with a lease on its old tag object.
  - **The check a person makes before the tag** (*Not built: a package whose
    text moved under a version the index serves*), written before the tag,
    on the release pull request's branch on 2026-11-16 at 08:16Z:
    `tools/tag_names.py "digline 1.3.0"` printed *this run will publish 1
    package(s): digline 1.3.0*, exit 0. For each package it does not list,
    what changed under its `src/` since the tag that published its version,
    read with `git diff --stat <tag> HEAD`:
    - digline-anthropic, since `digline-anthropic-v0.9.1`: `judge.py`, and
      the README; the judges' cap of 1024, its 0.10.0.
    - digline-bedrock, since `digline-bedrock-v0.8.1`: `judge.py`, and
      `pricing.py`'s module docstring alone; its 0.9.0.
    - digline-mcp, since `digline-mcp-v0.9.1`: `server.py`, `recordings.py`
      and `descriptions.py`, and its `pyproject.toml`; its 0.10.0.
    - digline-openai, since `digline-openai-v0.7.0`: `judge.py` and
      `recording.py`; its 0.8.0.
    - pytest-digline, since `pytest-digline-v0.6.1`: nothing.
    Each change is the one its `— unreleased` heading in `CHANGELOG.md`
    says, and none reaches a user through the core's tag: each waits for
    its own. Read again on the merge commit `0cb600d2`, immediately before
    the tag: the same five answers, and `tag_names.py` one package.
- **v1.2.0 — a minor for `digline suggest`'s meaning, and the three
  advisories of the delta-pass over 1.1.1 fixed, the core alone on its tag.**
  #986 merged at 12:24:30Z; its first head was red on the three gates and the
  two site jobs, all on *Home capture is current*, because the capture of
  *Before the tag: the home capture* had not been taken, and `460fb8c1` took
  it. `tools/tag_names.py "digline 1.2.0"` ran on the merge commit
  `ed2cf199`, which was `origin/main`, immediately before the tag: one
  package, named, exit 0. The plugins stayed at the versions PyPI served, so
  the tag published digline alone. The tag object is `9c8bbba7`. `publish`
  (`42815553681`) read `success` at 12:30:52Z, every job green, the GitHub
  Release among them.
  - **The advisories** GHSA-v524-xvf5-jrf9, GHSA-mg7q-phfv-2g93 and
    GHSA-v7r8-xg2j-wjx4 were published between 12:02:30Z and 12:04:37Z,
    before the release branch was pushed; read at 12:05:08Z, each named 1.2.0
    as patched, and none carried a CVE.
  - **The gate.** This session did not read the run's `approvals` record. The
    `PyPI` job read `waiting` at 12:28:50Z and started at 12:28:59Z.
    *The core against every plugin PyPI serves* read `success`.
  - **Counts**: 16 `PASSED`; 2 `publish`, 10 `skip`.
  - **The index**: uploads at 12:29:15Z and 12:29:17Z; the wait on `/simple/`
    saw every pin at once, and `/pypi/digline/1.2.0/json` answered 200 at the
    sixth read, after 50s. Read from outside at 12:30:35Z: 200, and `9.9.9`,
    404. Read after the run, the project's JSON still left 1.2.0 out, so
    `tag_names` read it as unpublished until it caught up, before
    digline-anthropic's tag at 12:45:47Z.
  - **`docker-publish` (`42815553679`, step 2)** read `success` at 12:35:01Z.
    Its install read `served` for the four pins and installed digline 1.2.0,
    digline-anthropic 0.9.0, digline-bedrock 0.8.0 and digline-openai 0.7.0,
    the plugins PyPI served at the tag, since 1.2.0's own Dockerfile pinned
    them; 0.9.1 and 0.8.1 reach an image with the next `v*` tag. The wait for
    digline 1.2.0 served it once after 271s and twice at once. The amd64 leg
    was `CACHED`, install included, so it proves nothing; arm64 ran. `1.2.0`,
    `1.2` and `latest` read one digest at 12:35:24Z,
    `sha256:ea4767c85769f9fc821123289c8f7710209217a171357409cad8e93abd42f177`,
    and `1.1.1` its own, `sha256:1944bfae…`, as the control.
  - **The capture (step 6)**: the capture ran, and the pair was present for
    digline. `wait` read serial 43410489 nine times, before the index listed
    1.2.0, and 43453156 three times; `pip` read 43453156 twice. It agreed
    once served, and the race was the wait's, which is where it belongs.
  - **The examples (steps 3 and 5)**: the seven locks moved to digline 1.2.0
    with `--upgrade-package digline`, and the three that name digline-anthropic
    to 0.9.1, written by uv 0.13.7 with `revision = 5` kept; no example locks
    digline-mcp. `tools/example_locks.py`: 7 of 7 install. Ten reports were
    rendered against 1.2.0, each run again from a clean tree in a chain from
    `128b60c7`, each naming a commit `HEAD` reaches; `prompt-first` is held by
    judgement, as a live measurement. The dispatch of `ci.yml` waits for this
    pull request's merge.
  - **The action (step 7)**: digline-action #30 moved the default to 1.2.0,
    merged at `2e15ce37`; `v1.12.0` and `v1` point there, `v1` moved from
    `3118486a` with a lease on its old tag object.

- **digline-anthropic-v0.9.1, digline-bedrock-v0.8.1, digline-mcp-v0.9.1 and
  pytest-digline-v0.6.1 — four named tags after v1.2.0's, one package each.**
  Each release pull request carried its number alone, each merged after
  `main` was merged into it, and `tools/tag_names.py` ran on each merge commit
  immediately before its tag: one package, named, exit 0. This session did not
  read any run's `approvals` record; every `PyPI` job waited and then ran.

  | Tag | Merge commit (pull request) | Tag object | `publish` | `PyPI` job started | Uploads | `/pypi/…/json` |
  |---|---|---|---|---|---|---|
  | `digline-anthropic-v0.9.1` | `23f3309d` (#988) | `2d1e0e17` | `42818546327` | 12:49:04Z | 12:49:20Z, 12:49:22Z | 200 after 20s |
  | `digline-bedrock-v0.8.1` | `399b6697` (#989) | `293eeee0` | `42820041483` | 13:02:03Z | 13:02:16Z, 13:02:17Z | 200 after 40s |
  | `digline-mcp-v0.9.1` | `eddb393e` (#990) | `47b69d74` | `42821743968` | 13:11:54Z | 13:12:30Z, 13:12:31Z | 200 after 20s |
  | `pytest-digline-v0.6.1` | `f385a214` (#991) | `c0e3f52c` | `42823412074` | 13:21:26Z | 13:21:52Z, 13:21:53Z | 200 after 30s |

  Each run read `success`, with 16 `PASSED`, 2 `publish` and 10 `skip`; the
  wait on `/simple/` saw each new version missing and then served, after 10s.
  Each was read from outside after its run, 200, with `9.9.9` at 404.
  digline-mcp's `mcp-registry` job published `dev.digline/digline-mcp` 0.9.1,
  read at 13:14:36Z `active`, `isLatest` true, and 0.9.0 false. No
  `docker-publish` ran on these tags.

- **pytest-digline-v0.6.0 — the last of digline 1.1's named tags after the
  core, one package, and the family checked against the index as a whole.**
  `tools/tag_names.py "pytest-digline 0.6.0"` ran on #980's merge commit,
  `5ff3a5f7`, which was `origin/main`, immediately before the tag: one
  package, named, exit 0. The tag object is `22658fc7`. `publish`
  (`42783809298`) read `success` at 08:40:06Z, with `github-release`, the
  site jobs and the MCP registry skipped, as on any plugin tag, and no
  `docker-publish`, which fires on `v*` only.
  - **The gate.** This session did not read the run's `approvals` record.
    The `PyPI` job read `waiting` at 08:38:15Z and started at 08:38:34Z.
  - **Counts**: 16 `PASSED` in the run's log. Each selection gave 2
    `publish`, pytest-digline 0.6.0's wheel and sdist, and 10 `skip`.
    *The core against every plugin PyPI serves* was skipped: the tag does
    not publish the core.
  - **The index**: uploads at 08:38:54Z and 08:38:55Z. The wait on
    `/simple/` saw pytest-digline 0.6.0 after 10s, and every other pin at
    once: digline 1.1.1, digline-anthropic 0.9.0, digline-bedrock 0.8.0,
    digline-mcp 0.9.0 and digline-openai 0.7.0. `/pypi/pytest-digline/0.6.0/json`
    answered 404 four times and 200 at the fifth read, after 40s, and the
    install after PyPI imported all six. Read from outside at 08:40:12Z:
    200, and its control, `9.9.9`, 404; `requires_dist` reads
    `digline<2,>=1.1.1` and `pytest>=8.0`.
  - **Step 3, the example locks, had nothing to move:** no example locks
    pytest-digline, and at 08:35:49Z every `examples/*/uv.lock` named
    digline 1.1.1 and, where it names one, digline-anthropic 0.9.0. No
    dispatch was made: the `ci` run that followed this `publish`
    (`42784424499`, `workflow_run`, at `5ff3a5f7`) ran every example leg
    against the index and read all eleven `success` at 08:47:13Z.
    `langchain`, `llamaindex` and `prompt-first` installed
    digline-anthropic 0.9.0, and `operator` digline-mcp 0.9.0. The run
    read `failure` for the two site jobs alone, the `COMMAND_GROUPS` red
    declared at the cut. A dispatch on the same ref would have cancelled
    it (`ci.yml`, `concurrency`).
  - **Steps 2, 5, 6 and 7 had nothing to do on any of digline 1.1's named
    tags.** No `docker-publish` ran, so there was no log to read and no
    capture to write: the image tagged `1.1.1` carries the plugins v1.1.1's
    `docker/Dockerfile` pinned, digline-anthropic 0.8.0, digline-openai 0.6.0
    and digline-bedrock 0.7.0, until the next `v*` tag builds it from
    `docker/Dockerfile`, which pins 0.9.0, 0.7.0 and 0.8.0. No committed
    `examples/*/report.html` names a plugin's version, and the image
    `digline-action` defaults to did not move.

- **digline-openai-v0.7.0 — a named tag after the core, one package.** Cut by
  another session, which measured what follows; this entry was written from
  its report, and the times re-read here say so. #979 merged at 07:57:48Z,
  head `aa4029a1`, after `main` was merged into it with two conflicts, in
  `RELEASING.md` and `tests/test_versions.py`, each resolved by keeping both
  deletions. `tools/tag_names.py "digline-openai 0.7.0"`: one package. The
  tag object is `5bce1b80`, on the merge commit `eb8b5683`. `publish`
  (`42779069518`) read `success`, its last job done at 08:04:03Z, with the
  `PyPI` job approved at the gate.
  - **The index**: the wheel uploaded at 08:02:54Z and the sdist at
    08:02:55Z, re-read here at 09:00:34Z; the session read
    `/pypi/digline-openai/0.7.0/json` from outside at 08:04:18Z.
  - **Step 3 had nothing to move:** no example depends on digline-openai.

- **digline-mcp-v0.9.0 — a named tag after the core, one package, and its
  registry entry.** Cut by another session, which measured what follows;
  this entry was written from its report, and the times re-read here say so.
  #977 merged at 07:44:49Z, head `75aee7e5`, after `main` was merged into it
  with the same two conflicts, resolved the same way. `tools/tag_names.py
  "digline-mcp 0.9.0"`: one package. The tag object is `43594e24`, on the
  merge commit `3e189121`, pushed at 07:45:18Z. `publish` (`42777502277`)
  read `success`, its last job done at 07:49:38Z: five jobs green, the MCP
  registry among them, with the `PyPI` job approved at the gate.
  - **The registry**: 0.9.0 published, `isLatest` true and 0.8.1 false, as
    the session read it; re-read here at 09:00:45Z, the official registry
    lists `dev.digline/digline-mcp` 0.9.0 `active`, published at
    07:49:35Z.
  - **The index**: the wheel uploaded at 07:48:13Z and the sdist at
    07:48:14Z, re-read here at 09:00:34Z; the session read the version from
    outside at 07:49:57Z.
  - **Step 3, and a leg that read the index too early.** No example locks
    digline-mcp; `operator` admits `digline-mcp>=0.7,<0.10` with no lock.
    The dispatch `42778062668` installed digline-mcp 0.8.1 in that leg at
    07:50:48Z, 2 minutes 35 seconds after the upload, because its wait asks
    for the core alone (*Owed to the next version*, the row added
    2026-11-10). The `ci` run that followed digline-openai's `publish`
    (`42779752149`, at `eb8b5683`) installed 0.9.0 there, and its
    `operator` and `mcp-tools` legs read `success`, the thirteen tools
    answering, as the session read it.

- **digline-bedrock-v0.8.0 — a named tag after the core and after
  digline-anthropic's, one package.** `tools/tag_names.py "digline-bedrock
  0.8.0"` ran on #978's merge commit, `3fbc2455`, which was `origin/main`,
  immediately before the tag: one package, named, exit 0. PyPI then served
  digline 1.1.1 and digline-anthropic 0.9.0, the two floors, and answered
  404 for digline-bedrock 0.8.0. The tag object is `1f216fed`. `publish`
  (`42775232556`) read `success` at 07:29:15Z, skipping what a plugin tag
  skips.
  - **The gate.** This session did not read the run's `approvals` record.
    The `PyPI` job read `waiting` at 07:28:06Z and started at 07:28:11Z.
  - **Counts**: 16 `PASSED`; 2 `publish`, 10 `skip`.
  - **The index**: uploads at 07:28:26Z and 07:28:27Z. The wait on
    `/simple/` saw every pin `after 0s`, digline-bedrock 0.8.0 among them,
    at 07:28:28Z, and `/pypi/digline-bedrock/0.8.0/json` answered 200 at
    the fourth read, after 30s. Read from outside at 07:29:19Z: 200, and
    its control, `9.9.9`, 404. `requires_dist` reads `boto3>=1.35`,
    `digline-anthropic<0.10,>=0.9` and `digline<2,>=1.1.1`.
  - **Step 3 had nothing to move:** only the root `uv.lock` names
    digline-bedrock, as a workspace member.

- **digline-anthropic-v0.9.0 — a named tag after the core, one package, and
  the first after the section *A tag whose publish stops before PyPI*.**
  `tools/tag_names.py "digline-anthropic 0.9.0"` ran on #975's merge commit,
  `ea2958f8`, which was `origin/main`, immediately before the tag: one
  package, named, exit 0. The tag object is `c163e0f9`. `publish`
  (`42770656606`) read `success` at 06:55:14Z, skipping what a plugin tag
  skips. It is a minor and not 0.8.1, by #919's criterion: the digest moves
  with `extra_body`.
  - **The gate.** This session did not read the run's `approvals` record.
    The `PyPI` job read `waiting` at 06:47:46Z and started at 06:53:11Z.
  - **Counts**: 16 `PASSED`; 2 `publish`, 10 `skip`.
  - **The index**: uploads at 06:53:27Z and 06:53:29Z. The wait on
    `/simple/` read digline-anthropic 0.9.0 missing twice, *none at 0.9.0*,
    and served after 20s; `/pypi/digline-anthropic/0.9.0/json` answered 404
    six times and 200 at the seventh read, after 60s. Read from outside, the
    project's JSON still named 0.8.0 at 06:55:18Z, while at 06:55:23Z the
    version's JSON answered 200 and its control 404; at 07:04:09Z the
    project's JSON named 0.9.0.
  - **Step 3, the example locks.** `langchain`, `llamaindex` and
    `prompt-first` are every example lock that names digline-anthropic.
    #975 raised their caps to `<0.10`; #976 moved each lock to 0.9.0 with
    `--upgrade-package digline-anthropic`, merged at `7090d2c2`. Its locks
    were first written with uv 0.13.6, a version taken from the entries
    below rather than from `[tool.uv] required-version`, which reads
    `==0.13.7` since 2026-11-09 and does not reach a project outside the
    workspace; written again with 0.13.7 the diff was empty. Read in a leg:
    see pytest-digline-v0.6.0's entry, above.
  - **#971, v1.1.0's follow-up, was closed by hand** at 06:48:19Z, as
    step 4 of *A tag whose publish stops before PyPI* says, with a comment
    naming `publish` `42639021156`, the step that stopped it, and #972.

- **v1.1.1 — the release of what v1.1.0 tagged, with `measure()`'s 1.0 form
  back, and every plugin PyPI serves working beside it.** Tagged on #972's
  merge commit, `acad7d9a`, which was `origin/main`; the tag object is
  `488d5474`, pushed at 15:43Z. `publish` (`42647542153`) read `completed`,
  `success`, at 15:49:02Z, every job green on attempt 1. `docker-publish`
  (`42647542012`) read `success` at 15:54:01Z.
  - **The check a person makes before the tag ran before it**, as v1.1.0's
    entry asked. It was read by Session A (P-1617) at 15:42:19Z on
    `acad7d9a`, a minute before the tag. `tools/tag_names.py "digline
    1.1.1"` named one package and exited 0. Against the tag that published
    each version, the files changed under each plugin's `src/` were:
    digline-anthropic 0.8.0, 1; digline-openai 0.6.0, 2; digline-bedrock
    0.7.0, 1; digline-mcp 0.8.1, 3; pytest-digline 0.5.1, 1. Each is a
    release owed after the core's (*Owed at the cut*), so the reading did
    not change the tag. Written here in the first pull request after the tag
    (P-1617 bis): before the tag, the session's report was the record.
  - **The plugins**: *The core against every plugin PyPI serves* read all
    five as **works**: digline-anthropic 0.8.0, digline-bedrock 0.7.0,
    digline-mcp 0.8.1 (`<2,>=1.0.2`, the plugin that broke 1.1.0),
    digline-openai 0.6.0 and pytest-digline 0.5.1.
  - **The gate.** The `PyPI` job was created at 15:46:47Z and started at
    15:46:57Z. This session did not read the run's `approvals` record:
    `release-followup` (`42648435557`) ticked *the reviewer gate*, the publish
    run records an `approved`, in #973. The session's poll, every 20 seconds,
    never read the run as `waiting`, so the message asking for the click was
    not sent before it.
  - **The index**: the `pypi` job uploaded digline 1.1.1's wheel and sdist and
    skipped the ten files of the five plugins already served. The upload
    times PyPI records are 15:47:14Z and 15:47:15Z. The wait saw every pin
    `after 0s`, and pytest-digline 0.5.1 `after 1s`. Read from outside at
    15:55:22Z, `/pypi/digline/1.1.1/json` answers 200, with `9.9.9` at 404 as
    the control read at 15:49:15Z. Its two files carry the SHA256 the upload
    step printed, `1ea7f4d2…` for the wheel and `b01bc46c…` for the sdist.
  - **The image**: `docker-publish`'s smoke build waited 240s for digline
    1.1.1 to be served, from 15:43:51Z to 15:47:51Z. Its install read
    `served` for the four pins and installed `digline-1.1.1` beside
    digline-anthropic 0.8.0, digline-openai 0.6.0 and digline-bedrock 0.7.0.
    The multi-arch build installed the same in the leg that ran. The other
    leg was `CACHED`, so it proves nothing. `1.1.1`, `1.1` and `latest` read
    one digest from GHCR at 15:55:13Z,
    `sha256:1944bfae8ea1f83737183e21ed03067133266d086e90d6d0a17f7f26a2c40484`,
    and `1.0.3` reads its own, `sha256:e9f5c8be…`, as the control. The image
    carries the plugins at the versions served today. The plugin releases
    owed at the cut reach it only with the next `v*` tag.
  - **The capture (step 6)**: the capture ran, and the pair was present for
    every pin. In the smoke build and in the multi-arch leg that ran, `wait`
    and `pip` for `digline` agree on serial 43410489. The earlier reads at
    serial 43011336 were before the upload. It had nothing to explain.
  - **The examples (steps 3 and 5)**: the seven locks moved to 1.1.1 with
    `--upgrade-package digline`, locked with uv 0.13.6 so that `revision = 5`
    holds; only digline's lines move in each. The ten reports inside step 5's
    perimeter were rendered against 1.1.1, each from a clean tree, each
    naming its parent commit; `prompt-first` is held by judgement. `rag`'s
    reads *What got worse (6)*, as on 1.0.3. The dispatch of `ci.yml` against
    `main` follows the pull request that lands them. The locks of
    `langchain`, `llamaindex` and `prompt-first` name digline-anthropic
    0.8.0, and move again with the plugin releases owed at the cut.
  - **Step 7**, digline-action's default image, is not in this entry. #973
    and that repository's tags say where it stands.

- **v1.1.0 — a workspace tag that never reached PyPI, stopped by the check
  that exists to stop it.** Tagged on #970's merge commit, `68487682`, which
  was `origin/main`, with `tools/tag_names.py "digline 1.1.0"` run on that
  tree immediately before: one package, named, exit 0. The tag object is
  `8504156c`, pushed at 14:53Z. `publish` (`42639021156`) read `failure` at
  14:56:22Z. `on-main` and the build passed. The `testpypi` job uploaded
  digline 1.1.0 to TestPyPI, installed it and ran the quickstart, and then *The
  core against every plugin PyPI serves* found **digline-mcp 0.8.1 broken**:
  its range, `<2,>=1.0.2`, admits 1.1.0, and its `run` tool raised
  `TypeError: measure() missing 1 required keyword-only argument:
  'marker_root'`. `pypi` was `skipped`, so no click was asked for and none
  was given. Read from outside at 14:57:01Z, `/pypi/digline/1.1.0/json`
  answered 404, with 1.0.3's at 200 as the control, and
  `test.pypi.org/pypi/digline/1.1.0/json` answered 200: the version is spent
  on TestPyPI and free on PyPI. `docker-publish` (`42639021106`) was
  cancelled by hand at 15:06Z (*Re-doing a tag*, step 1), inside *The
  quickstart, inside the image*, waiting for a version PyPI would not serve.
  Alessandro's decisions of 16:05 (P-1616): the repair is a patch, the
  release is 1.1.1, and v1.1.0 stays as the tag of a release that never came
  out. No section of this file describes that shape: *Four releases that no
  ref names* is about packages published under no tag of their own, and
  about tags that published nothing and read green, where this one is red
  and on TestPyPI.
  - **The check a person makes before the tag ran after it**, the miss the
    entry below named as owed. At 14:53Z, on `68487682`, against the tag
    that published each version: digline-anthropic 0.8.0 (1 file under
    `src/` moved), digline-openai 0.6.0 (2), digline-bedrock 0.7.0 (1),
    digline-mcp 0.8.1 (3) and pytest-digline 0.5.1 (1). Each is a release
    already owed after the core's (*Owed at the cut*), so the reading did not
    change the tag.
  - **For 1.1.1, before its tag**, at 15:16:04Z on the release branch of
    1.1.1, whose diff against `68487682` touches nothing under `packages/`:
    `tools/tag_names.py "digline 1.1.1"` names one package and exits 0. The
    five plugins are the five above, by the same reading, since nothing
    under `packages/` moved. The tag's own pull request reads it again on
    its final head before the tag.
  - **What would have caught it before the tag**: a pull request runs
    nothing that installs a served plugin beside the core it builds. *Owed to
    the next version* has the row. `tests/test_public_signatures.py` holds
    the class that this break fell into for the core's three packages.

  **The next tag must show** the plugin check passing on its own run, and
  the person's check above read on the head the tag goes on.

- **digline-anthropic-v0.8.0 — a named tag after the core, one package, a
  reply that reports `"not_available"` priced at the standard rate.** It
  shipped #877's repair as a minor, because a suite with a `cost_budget` on
  such a model exited `2` and now exits by its verdict. `publish`
  (`41609547902`) passed on attempt 1 and read `completed`, `success`, at
  09:19:28Z, with `github-release`, the site jobs and the MCP registry
  skipped, as on any plugin tag, and no `docker-publish`, which fires on `v*`
  only. `tools/tag_names.py "digline-anthropic 0.8.0"` ran on #878's merge
  commit, `274de208`, which was `origin/main`, immediately before the tag:
  one package, named, exit 0. The tag object is `fe9dfbd2`.
  - **The gate.** This session did not read the run's `approvals` record, so
    this entry says nothing about who approved or when. The `PyPI` job was
    created at 09:17:51Z and started at 09:18:00Z. No follow-up issue names
    this tag: `release-followup` (`41610095155`), started by this `publish`,
    read `success`.
  - **Counts**: 16 `twine check` `PASSED`, 12 in the build and 2 in each
    upload job. TestPyPI's selection, and PyPI's read before the gate, gave 2
    `publish` and 10 `skip`, the two being digline-anthropic 0.8.0's wheel
    and sdist. `imported 6`, and the quickstart's 3 calls, after TestPyPI and
    after PyPI.
  - **The index**: uploads at 09:18:21Z and 09:18:22Z. The wait on
    `/simple/` saw digline-anthropic 0.8.0 `after 0s`, at 09:18:24Z. The
    install of the exact pins read from `dist/` then met the race the other
    way: at 09:18:57Z pip answered *No matching distribution found for
    digline-anthropic==0.8.0*, and the step's retry imported all six at
    09:19:24Z. Read from outside at 09:20:22Z:
    `/pypi/digline-anthropic/0.8.0/json` answered 200, and its control,
    `/pypi/digline-anthropic/9.9.9/json`, 404. The two files it serves carry
    the SHA256 the upload step printed for the files it took from `dist/`,
    `2be35ee2…` for the wheel and `ee014a19…` for the sdist, and
    `requires_dist` reads `digline<2,>=0.35.0`, so the cap reached the
    index with this release.
  - **The check a person makes until it is built ran after the tag, not
    before it, as *Not built* asks.** Measured at `274de208` against the tag
    that published each version: the core's `src/` moved since `v1.0.3`,
    which rides the next core release, and this tag did not publish the
    core. digline-mcp 0.8.1: 0 files. digline-openai 0.6.0 (2 files) and
    digline-bedrock 0.7.0 (1 file) moved with `c4bef150`, the recorder's
    maps, and pytest-digline 0.5.1 (1 file) with `2fc0e9af`, `7be88b4d` and
    `a1bff723`. In each of the three plugins that is text under a version
    the index serves, which *Not built* names, and none of it was published
    by this tag. digline-openai and digline-bedrock carry only their maps,
    which stay inert until a core release carries the recorder, and ADR
    0058 §6 says each plugin ships a minor with 1.1. Whether pytest-digline's
    text earns a release of its own is open.
    digline-anthropic 0.8.0 itself carries `c4bef150` beside #877: its
    `recording.py` and its `digline.recording_maps` entry point, which import
    nothing digline 1.0.3 lacks and stay inert until a core release carries
    the recorder. Its changelog entry did not name them, and names them since
    the pull request that added this entry.
  - **Step 3, the example locks.** `langchain`, `llamaindex` and
    `prompt-first` are every example lock that names digline-anthropic. Each
    moved from 0.7.0 to 0.8.0 with `--upgrade-package digline-anthropic`,
    three lines per lock, written by uv 0.13.6 so that `revision = 5` holds
    (#880, merge commit `55e87acb`). `ci.yml` dispatched against `main`
    (`41611929015`) read `success` at 09:39:21Z: every example leg green,
    `prompt-first`'s installing `digline-anthropic==0.8.0`, and the image job
    green. The image job was red on #878's head, waiting for a version the
    index did not serve yet; the `ci` run that followed `publish`
    (`41610095187`) read `success`, the image job green, when it was read at
    09:25:58Z.
  - **Step 5 had nothing to do:** no committed report names
    digline-anthropic. `git grep -F 'digline-anthropic'` over the eleven
    `examples/*/report.html` found nothing, and its control,
    `anthropic`, found two lines in `prompt-first`'s, the provider and the
    judge. A first control, `digline`, found nothing either: these reports do
    not print the product's name, so it could not have answered.

  **The next tag must show** the check a person makes before the tag, not
  after it.

- **digline-mcp-v0.8.1 — a named tag after the core, one package, `unpriced`
  on the `run` tool.** `publish` (`41217962673`) passed on attempt 1 and read
  `completed`, `success`, at 16:11:20Z, with `github-release` and the site
  jobs skipped, as on any plugin tag, and no `docker-publish`, which fires on
  `v*` only. `tools/tag_names.py "digline-mcp 0.8.1"` ran on #851's merge
  commit, `51970388`, which was `origin/main`, immediately before the tag:
  one package, named. `server.json` there named 0.8.1 in both `version`
  fields, read at 16:03:56Z. The tag object is `adce76c6`.
  - **The gate.** `publish` read `waiting`, on its `PyPI` job, at 16:07:54Z,
    and `completed` at 16:11:20Z. This session did not read the run's
    `approvals` record, so this entry says nothing about who approved. No
    follow-up issue names this tag: `release-followup` (`41218426435`), started
    by this `publish`, read `success` and opened none.
  - **Counts**: 16 `twine check` `PASSED`, 12 in the build and 2 in each
    upload job. TestPyPI's selection, and PyPI's read before the gate, gave 2
    `publish` and 10 `skip`, the two being digline-mcp 0.8.1's wheel and
    sdist. `imported 6`, and the quickstart's 3 calls, after TestPyPI and
    after PyPI.
  - **The index**: the `pypi` job ran 16:09:19Z to 16:10:48Z, with uploads at
    16:09:37Z and 16:09:38Z. Its wait on `/simple/` saw digline-mcp 0.8.1
    `after 0s`, at 16:09:41Z. The next step read
    `/pypi/digline-mcp/0.8.1/json`, the page the registry validates against:
    five reads of `404` and a sixth of `200`, `after 50s`. The six lines were
    printed together when the step ended, at 16:10:31Z, so the log gives the
    end and the length, not the time of each read.
  - **The MCP registry**: the job published `dev.digline/digline-mcp` 0.8.1,
    `isLatest: true`, `publishedAt` 16:10:57Z, and 0.8.0 became `false`. Read
    at 16:14:10Z, the entry matches `server.json` at the tag in every value,
    the description of `--names` word for word; the registry drops
    `"isRequired": false` and adds its `_meta`.
  - **The delta-pass** is `private/delta-pass-digline-mcp-0.8.1.md`
    (`88ce28e6`).
  - **The check in a clean environment**, at 08:40Z on 2026-11-01: a new
    venv on Python 3.13, and `pip install --no-cache-dir --index-url
    https://pypi.org/simple digline-mcp==0.8.1`, exit 0. It resolved
    `digline_mcp-0.8.1-py3-none-any.whl` and `digline-1.0.3-py3-none-any.whl`
    from `files.pythonhosted.org`, with no cache, and both installed with
    `direct_url` absent. The import exits 0, from the venv's
    `site-packages`. The quickstart, from the tag, ran through `digline run`
    with exit 0 and its 3 calls. Through the server, at 08:41Z: 8 tools, the
    `run` tool asked `acknowledge_calls=3` and then made the 3 calls with
    `unpriced: []`, and `list_runs` answered.
- **v1.0.3 — no race: every pair the capture wrote agreed, and the wait at
  the runner was for the gate and the upload.**
  `publish` (`41207011755`) and `docker-publish` (`41207011665`) passed on
  attempt 1, every job; `publish` read `completed` at 13:59:50Z and
  `docker-publish` at 14:04:27Z. `tools/tag_names.py "digline 1.0.3"` ran on
  #848's merge commit, `6134f231`, which was `origin/main`, immediately
  before the tag: one package, named. Every plugin's version was already
  served, so none rode the tag.
  - **The gate.** `publish` read `waiting`, on its `PyPI` job, from
    13:48:43Z to at least 13:52:37Z, and `completed` at 13:59:50Z. This
    session did not read the run's `approvals` record, so this entry says
    nothing about who approved: #849, the follow-up for v1.0.3, reads it.
  - **Counts**: 16 `twine check` `PASSED`, 12 in the build and 2 in each
    upload job. TestPyPI and PyPI each uploaded digline 1.0.3's wheel and
    sdist, and skipped the ten files of the five plugins already on the
    index. `imported 6`, digline and the five plugins, and the quickstart's 3
    calls, after TestPyPI and after PyPI. *The core against every plugin
    PyPI serves* read each of the five as **works**.
  - **The index**: the `pypi` job's wait saw digline 1.0.3 `after 10s`, and
    its version page `after 40s`, on the fifth read.
  - **The signatures and the release.** The `github-release` job ran: 2
    bundles, one per file, each `OK` from sigstore. The `mcp-registry` job
    planned nothing: *"the registry already holds"* digline-mcp 0.8.0.
    digline.dev's `docs` run `41208019254`, on the dispatch, built and
    deployed green.
  - **The index race, both builds, and the capture's pair for the core's pin
    (step 6).** The capture ran, the pair was present for every pin, and it
    had nothing to explain.
    - **The smoke build waited 781 seconds at the runner**, because the tag
      was pushed before the gate: from 13:45:47.4Z every read saw serial
      42974458, and the read at 13:58:48.4Z saw serial 43011336 with 1.0.3.
      Inside the build (`#10`) the wait saw it `after 15s`. The pair agreed:
      `side=wait` at 13:59:18.8Z and `side=pip` at 13:59:19.1Z both read
      serial 43011336, etag `uRc9aewGo4BgpsmfNBescQ`, through the same shield
      (`cache-iad-khef600056-IAD`), with a different last hop
      (`cache-hhr-khhr2060051-HHR` and `cache-phx1710116-PHX`). It installed
      `digline-1.0.3` beside the three provider plugins.
    - **The multi-arch build, arm64 (`#17`): the pair agreed.** `side=wait` at
      14:01:49.6Z and `side=pip` at 14:01:55.1Z both read serial 43011336,
      the same etag, through the same shield, with a different last hop
      (`cache-dfw-kdfw8210080-DFW` and `cache-chi-kmdw8640047-CHI`). The leg
      installed `digline-1.0.3` beside the three provider plugins.
    - **The amd64 leg was `CACHED`** in the steps after the base, the
      install included, so its log proves nothing about what that leg
      installed.
  - **The image**: `1.0.3`, `1.0` and `latest` read one digest at 14:07:17Z,
    `sha256:e9f5c8beb57d5279e91fed56cdafa5288546b9c76c4a84ac1a308f33509f19e3`;
    `1.0.2` reads its own, as recorded below. The `.dist-info` in the layers
    was not opened.
  - **The examples**: the `workflow_run` `ci` after `publish` (`41208037009`)
    ran on the tag's commit, 19 jobs green and one skipped. The seven locks
    moved to 1.0.3 with `--upgrade-package digline`, locked with uv 0.13.6
    so that `revision = 5` holds. The ten reports inside step 5's perimeter
    were rendered against 1.0.3, each from a clean tree, each naming its
    parent commit; `prompt-first` is held by judgement. The dispatch against
    `main` follows the pull request that lands them.
  - **No plugin release is owed.** `release-followup` (`41208036985`) reads
    every plugin PyPI serves as admitting 1.0.3.
  - **Step 7, digline-action's default image, as read at 14:00:47Z, with
    this repository's `main` at `6134f231`: not done.** `action.yml`
    defaulted to `ghcr.io/digline/digline:1.0.2` on digline-action's `main`
    (`999f6811`), which `v1` also points at. This entry does not
    say where the step stands after that reading: #849, the follow-up for
    v1.0.3, and digline-action's tags do.
- **v1.0.2 — no race: every pair the capture wrote agreed, and the wait at
  the runner was for the upload and then for the index to show it.**
  `publish` (`41082535927`) and `docker-publish` (`41082535595`) passed on
  attempt 1, every job. `tools/tag_names.py "digline 1.0.2"` ran on #839's
  merge commit, `64093082`, which was `origin/main`, immediately before the
  tag: one package, named. Every plugin's version was already served, so none
  rode the tag.
  - **The gate was a person's click, and this session read its record without
    touching it.** `approvals` on `41082535927` reads `approved` by `alexpran`
    on `pypi`, and the environment reads `can_admins_bypass: false`.
  - **Counts**: 16 `twine check` `PASSED`. TestPyPI and PyPI each uploaded
    digline 1.0.2's wheel and sdist, and skipped the ten files of the five
    plugins already on the index. `plugins_against_core.py` excluded none, so
    `imported 6`, digline and the five plugins, and the quickstart's 3 calls,
    after TestPyPI and after PyPI. *The core against every plugin PyPI serves*
    read each of the five as **works**.
  - **The index**: the `pypi` job's wait saw digline 1.0.2 `after 10s` on
    `/simple/`, and its version page `after 30s`, on the fourth read.
  - **The signatures and the release.** The `github-release` job ran: 2
    bundles, one per file, each `OK` from sigstore, and both `.sigstore.json`
    are on the release. The `mcp-registry` job planned nothing: *"the registry
    already holds"* digline-mcp 0.8.0. digline.dev's `docs` run
    `41083242214`, on the dispatch, built and deployed green.
  - **The index race, both builds, and the capture's pair for the core's pin
    (step 6).** The capture ran, the pair was present for every pin, and it
    had nothing to explain.
    - **The smoke build waited 241 seconds at the runner**, and the tag was
      pushed before the upload: eight reads from 15:38:43.5Z to 15:42:14.1Z saw
      serial 42959555 with no 1.0.2, and the ninth, at 15:42:44.2Z, saw serial
      42974458 with it. PyPI took the wheel at 15:41:46.9Z, so the last of the
      eight came after the upload and before the index showed it. Inside the
      build (`#10`) the wait saw it `after 0s`. The pair agreed: `side=wait`
      at 15:43:00.0Z and `side=pip` at 15:43:00.5Z both read serial 42974458,
      etag `HM1YmTEkFWl/QC7FaHFWsg`, through the same shield
      (`cache-iad-khef600052-IAD`), with a different last hop
      (`cache-chi-kmdw8640024-CHI` and `cache-dfw-kdfw8210058-DFW`). It
      installed `digline-1.0.2` beside the three provider plugins.
    - **The multi-arch build, arm64 (`#17`): the pair agreed.** `side=wait` at
      15:45:03.6Z and `side=pip` at 15:45:07.7Z both read serial 42974458, the
      same etag, through the same shield, with a different last hop
      (`cache-chi-kmdw8640037-CHI` and `cache-dfw-kdfw8210096-DFW`). The leg
      installed `digline-1.0.2` beside the three provider plugins.
    - **The amd64 leg was `CACHED`** in every step after the base, the install
      included, so its log proves nothing about what that leg installed.
  - **The image**: `1.0.2`, `1.0` and `latest` were pushed as one index,
    `sha256:85e37c3eee39bb4a4939c1e0290b479f48ee9699d9829317ff640736269908ef`.
    The `.dist-info` in the layers was not opened.
  - **The examples**: the `workflow_run` `ci` after `publish` (`41083284522`)
    ran the eleven legs on the tag's commit, each green, the seven that keep
    a lock on the 1.0.1 it names. The seven locks moved to 1.0.2 with
    `--upgrade-package digline`, locked with uv 0.13.6 so that `revision = 5`
    holds. The dispatch against `main` follows the pull request that lands
    them.
  - **No plugin release is owed.** `release-followup` (`41083284511`) reads
    every plugin PyPI serves as admitting 1.0.2.
  - **Step 7, digline-action's default image, as read at 15:42Z, with this
    repository's `main` at `64093082`: not done.** `action.yml` defaulted to
    `ghcr.io/digline/digline:1.0.0` on digline-action's `main` (`3b9e1da0`)
    and on `v1` (`a48e1eeb`). 1.0.0, 1.0.1 and 1.0.2 all write schema 22 and
    `OUTPUT_VERSION` 5, and the action reads only the key `digline run` prints
    on standard output and the first line of `digline compare`, so at that
    reading a workflow at `@v1` was not broken. It ran two patches behind and
    printed 1.0.0's lines: after `run`, no line saying where the run went and
    what to type next (1.0.1); a bill line that reads *0.000000 USD* for a
    target that states no cost; and *not recorded on both sides* for a rule
    with no single value on one side, which is false in two of the three ways
    that row arises (both 1.0.2). This entry does not say where the step
    stands after that reading: #840, the follow-up for v1.0.2, and
    digline-action's tags do.
- **v1.0.1 — the race happened inside the smoke build: the wait read the new
  page, and pip, 0.6 seconds later, the old one. Row one of the table,
  per-server luck, confirmed.** `publish` (`41033180217`) passed on attempt 1,
  every job. `docker-publish` (`41033180364`) failed on attempt 1, in *The
  quickstart, inside the image*, and passed on attempt 2, where only the failed
  job was re-run, as *One red still ends in a re-run* says for this shape.
  `tools/tag_names.py "digline 1.0.1"` ran on #824's merge commit, `2e29be23`,
  which was `origin/main`, immediately before the tag: one package, named.
  Every plugin's version was already served, so none rode the tag.
  - **The gate was a person's click, and this session read its record without
    touching it.** `approvals` on `41033180217` reads `approved` by `alexpran`
    on `pypi`, with `can_admins_bypass: false`.
  - **Counts**: 16 `twine check` `PASSED`, the twelve files at the build and
    digline's two again before each upload. TestPyPI and PyPI each uploaded
    digline 1.0.1's wheel and sdist, and skipped the ten files of the five
    plugins already on the index. `plugins_against_core.py` excluded none, so
    `imported 6`, digline and the five plugins, and the quickstart's 3 calls,
    after TestPyPI and after PyPI. *The core against every plugin PyPI serves*
    read each of the five as **works**.
  - **The index**: the `pypi` job's wait saw digline 1.0.1 `after 10s` on
    `/simple/`, and its version page `after 20s`, on the third read.
  - **The signatures and the release.** The `github-release` job ran: 2
    bundles, one per file, each `OK` from sigstore, and both `.sigstore.json`
    are on the release. The `mcp-registry` job planned nothing: *"the registry
    already holds"* digline-mcp 0.8.0. digline.dev's `docs` run
    `41035373010`, on the dispatch, is green.
  - **The index race, both attempts, and the capture's pair for the core's pin
    (step 6).** The capture ran and the pair was present for every pin. On
    attempt 1 it had something to explain, and it explained it.
    - **Attempt 1, the smoke build: row one.** The wait at the runner read 35
      times from 09:24:38.5Z to 09:41:40.3Z and saw serial 42909722 with no
      1.0.1; the 36th read, at 09:42:10.3Z, saw serial 42959555 with it. The
      tag was pushed before the upload: PyPI records the wheel at
      09:41:29.8Z. Inside the build (`#10`), `side=wait` at 09:42:25.6Z read
      serial 42959555, etag `+0bhLhjCDRvONE4AVKXdig`, `served=yes`, through
      `cache-iad-khef600055-IAD,cache-iad-khef600079-IAD,cache-chi-kmdw8640070-CHI`.
      `side=pip` at 09:42:26.2Z read serial 42909722, etag
      `e5re6Nee5qKjoUqBmWQ1iA`, through
      `cache-iad-khef600071-IAD,cache-iad-khef600079-IAD,cache-dfw-kdfw8210055-DFW`,
      and pip said *No matching distribution found for digline==1.0.1*. The
      `via` differ and pip's serial is the older one.
    - **Attempt 2, the smoke build: the pair agreed.** `side=wait` at
      10:05:54.9Z and `side=pip` at 10:05:55.4Z both read serial 42959555, the
      same etag, through the same shield (`cache-iad-khef600055-IAD`), with a
      different last hop (`cache-hhr-khhr2060023-HHR` and
      `cache-hhr-khhr2060022-HHR`). It installed `digline-1.0.1` beside the
      three provider plugins.
    - **Attempt 2, the multi-arch build, arm64 (`#17`): the pair agreed.**
      `side=wait` at 10:08:37.5Z and `side=pip` at 10:08:44.1Z both read
      serial 42959555, the same etag, through the same shield, with a
      different last hop (`cache-bfi-krnt7300056-BFI` and
      `cache-bfi-krnt7300100-BFI`). The leg installed `digline-1.0.1` beside
      the three provider plugins.
    - **The amd64 leg was `CACHED`** in every step after the base, the install
      included, so its log proves nothing about what that leg installed.
  - **The image**: `1.0.1`, `1.0` and `latest` were pushed as one index,
    `sha256:ec6c7f304dfb7b076d1b0427310c525506e2604a4a382b8fe9ccabd3b9e6aa07`.
    The `.dist-info` in the layers was not opened.
  - **The examples**: the `workflow_run` `ci` after `publish` (`41035407916`)
    ran the eleven legs on the tag's commit, each green, the seven that keep
    a lock on the 1.0.0 it names. The seven locks moved to 1.0.1 with `--upgrade-package digline`,
    locked with uv 0.13.6 so that `revision = 5` holds. The dispatch against
    `main` follows the pull request that lands them.
  - **No plugin release is owed.** `release-followup` (`41035407689`) reads
    every plugin PyPI serves as admitting 1.0.1.
  - **Not done at the tag.** Step 7, digline-action's default image. Its
    `action.yml` defaults to `ghcr.io/digline/digline:1.0.0` on its `main`
    (`3b9e1da0`) and on `v1` (`a48e1eeb`). 1.0.0 and 1.0.1 both write schema
    22, so a workflow at `@v1` runs a release one patch behind and reads and
    writes the same documents; it is not broken.
- **v1.0.0 — no race: every pair the capture wrote agreed, and the waits were
  for an upload not yet made.** `publish` (`40857569689`) and `docker-publish`
  (`40857569851`) passed on attempt 1, every job.
  `tools/tag_names.py "digline 1.0.0"` ran on #808's merge commit, `b4859d93`,
  which was `origin/main`, immediately before the tag: one package, named.
  Every plugin's version was already served, so none rode the tag.
  - **The gate was a person's click, and this session did not read it.**
  - **Counts**: 16 `twine check` `PASSED`. TestPyPI and PyPI each uploaded
    digline 1.0.0's wheel and sdist, and skipped the ten files of the five
    plugins already on the index. `plugins_against_core.py` classified
    digline-mcp 0.7.0 and pytest-digline 0.5.0 as excluded by their own cap,
    `<0.36`, and both install checks left them out and said so: `imported 4`,
    digline and the three provider plugins, and the quickstart's 3 calls, after
    TestPyPI and after PyPI.
  - **The index**: the `pypi` job's wait saw digline 1.0.0 `after 10s` on
    `/simple/`, and its version page `after 60s`, on the seventh read.
  - **The signatures and the release.** The `github-release` job ran: 2
    bundles, one per file, each `OK` from sigstore. The `mcp-registry` job
    planned nothing: *"the registry already holds"* digline-mcp 0.7.0.
  - **The index race, both builds, and the capture's pair for the core's pin
    (step 6).** The capture ran, the pair was present for every pin, and it
    had nothing to explain.
    - **The smoke build waited 300 seconds at the runner**, and the tag was
      pushed before the upload: ten reads from 10:26:36.2Z to 10:31:06.4Z saw
      serial 42827076 with no 1.0.0, and the eleventh, at 10:31:36.4Z, saw
      serial 42909722 with it. PyPI took the wheel at 10:31:16.8Z. Inside the
      build the wait saw it `after 0s`. The pair agreed: `side=wait` at
      10:31:50.9Z and `side=pip` at 10:31:51.3Z both read serial 42909722,
      etag `e5re6Nee5qKjoUqBmWQ1iA`, through the same shield
      (`cache-iad-khef600071-IAD`) with a different last hop.
    - **The multi-arch build, arm64 (`#17`): the pair agreed.** Its wait read
      serial 42827076 at 10:33:53.2Z and serial 42909722 at 10:34:08.6Z,
      `after 16s`. `side=wait` at 10:34:08.6Z and `side=pip` at 10:34:12.4Z
      both read serial 42909722, the same etag, through the same shield, with
      a different last hop (`cache-phx1710038-PHX` and
      `cache-hhr-khhr2060043-HHR`). The leg installed `digline-1.0.0` beside
      the three provider plugins.
    - **The amd64 leg was `CACHED`** in every step after the base, the install
      included, so its log proves nothing about what that leg installed.
  - **The image**: `1.0.0`, `1.0` and `latest` were pushed as one index,
    `sha256:a6cb618109149f7ce7c788a90fe724b7c7bdebe9c32106b0e3c1f3cc5bc83b3b`.
    The `.dist-info` in the layers was not opened.
  - **The examples**: the `workflow_run` `ci` after `publish` (`40858474692`)
    ran the legs on the tag's commit. Ten were green and one red, `operator`:
    its pin `digline-mcp>=0.7,<0.8` resolved digline-mcp 0.7.0, whose cap
    `<0.36` kept digline at 0.35.0, and `.github/mcp_tools.py`, which reads
    `list_runs`'s `rows`, a key 0.35.0 still calls `runs`, failed `diff` on
    *"list_runs gave 0"*. The seven locks moved to 1.0.0 with `--upgrade-package digline`,
    locked with uv 0.13.6 so that `revision = 5` holds. The dispatch against
    `main` follows the pull request that lands them.
  - **The plugin releases owed, and released.** digline-mcp 0.8.0, on
    `digline>=1.0.0,<2` (#810, `digline-mcp-v0.8.0` on `d22d235d`, `publish`
    `40862896947`), and its registry entry, which the registry lists. Then
    pytest-digline 0.5.1, on `digline>=0.34.0,<2` (#811,
    `pytest-digline-v0.5.1` on `1228d4bc`, `publish` `40879448789`). Each tag
    published one package, `tools/tag_names.py` named it on the merge commit,
    and each release was read served from PyPI and installed into an empty
    environment. pytest-digline's `tag_names.py` was read only once
    digline-mcp 0.8.0 was served.
  - **Not done at the tag.** Step 7, digline-action's default image, which
    `release-followup` reads as 0.35.0 on its `main` and 0.34.0 on `v1`.
- **v0.35.0 — no race: every pair the capture wrote agreed, and the one wait
  was at the runner, before any build.** `publish` (`40541751806`) and
  `docker-publish` (`40541751578`) passed on attempt 1, every job.
  `tools/tag_names.py "digline 0.35.0"` ran on #761's merge commit, `20df5ddc`,
  which was `origin/main`, immediately before the tag: one package, named.
  Every plugin's version was already served, so none rode the tag.
  - **The gate was a person's click, and this session did not read it.**
    `release-followup` on `5226f5f2` (`40546946536`) reads *"the publish run
    records an approved"*.
  - **Counts**: 16 `twine check` `PASSED`. TestPyPI and PyPI each uploaded
    digline 0.35.0's wheel and sdist. `plugins_against_core.py` classified
    digline-mcp 0.6.3 and pytest-digline 0.4.0 as excluded by their own cap,
    `<0.35`, and both install checks left them out and said so: `imported 4`,
    digline and the three provider plugins, and the quickstart's 3 calls, after
    TestPyPI and after PyPI.
  - **The index**: the `pypi` job's wait saw digline 0.35.0 `after 20s`.
  - **The signatures and the release.** The `github-release` job ran: 2
    bundles, one per file, each `OK` from sigstore, and both `.sigstore.json`
    are on the release.
  - **The index race, both builds, and the capture's pair for the core's pin
    (step 6).** The capture ran, the pair was present for every pin, and it
    had nothing to explain.
    - **The smoke build waited 180 seconds at the runner.** Six reads from
      16:31:51.1Z to 16:34:21.4Z saw serial 42751266 with no 0.35.0, and the
      seventh, at 16:34:51.4Z, saw serial 42827076 with it. Inside the build
      the wait saw it `after 0s`. The pair agreed: `side=wait` at 16:34:51.4Z
      and `side=pip` at 16:35:09.9Z both read serial 42827076, etag
      `19a2DVY9aDA0jFKdmn1LjQ`.
    - **The multi-arch build, arm64 (`#17`): the pair agreed.** `side=wait` at
      16:37:51.4Z and `side=pip` at 16:37:58.0Z both read serial 42827076, the
      same etag, through the same shield (`cache-iad-khef600055-IAD`), with a
      different last hop (`cache-pao-kpao1770050-PAO` and
      `cache-sjc1000141-SJC`). That is row three, two servers and one object.
      The leg installed `digline-0.35.0` beside the three provider plugins.
    - **The amd64 leg was `CACHED`** in every step after the base, the install
      included, so its log proves nothing about what that leg installed.
  - **The image**: `0.35.0`, `0.35` and `latest` were pushed as one index,
    `sha256:a2d39ec953e4309edba3015e23c900a166dbfc807165ac2d93ec01db8f921239`.
    `release-followup` reads them as one digest. The `.dist-info` in the layers
    was not opened.
  - **The examples**: the `workflow_run` `ci` after `publish` (`40542427415`)
    ran the legs on the tag's commit. Seven were red, each on `digline==0.34.0`
    from its lock against a schema-22 baseline, refused with 64: the expected
    shape of *The example legs*. The four without a lock were green. The seven
    locks moved to 0.35.0 with `--upgrade-package digline` in #763, locked with
    uv 0.13.6 so that `revision = 5`, Dependabot's format, holds. The dispatch
    against `main`, `40546273553`, had eleven legs green, each on digline
    0.35.0. Its push `ci`, `40546254627`, reads `cancelled`, as step 3 says it
    will. And the dispatch's own `gates` read `cancelled`: #760 landed on
    `main` while it ran, and its push `ci` took the same concurrency group.
  - **The plugin releases owed.** `release-followup` reads digline-mcp 0.6.3
    and pytest-digline 0.4.0 as capping the core below v0.35.0: the releases
    they owe are not out. The order of the chain, package by package, is in
    `private/record-release-chain-0.35.0.md`.
- **v0.34.0 — the race happened inside the multi-arch build: on arm64 the
  wait read the new page, and pip, eleven seconds later, the old one. Row one
  of the table, per-server luck, confirmed.** `publish` (`40290068678`)
  failed on attempt 1, in the `PyPI` job's install check, after a successful
  upload (#717), so `github-release` and the site jobs were skipped.
  `docker-publish` (`40290068669`) failed on attempt 1 and passed on attempt
  2, where only the failed job was re-run. `tools/tag_names.py "digline
  0.34.0"` ran on #715's merge commit, `2fa8366`, which was `origin/main`,
  immediately before the tag: one package, named. Every plugin's version was
  already served, so none rode the tag.
  - **The gate was not seen waiting, and its record was not read by this
    session.** The session's 20-second poll found the `PyPI` job only once it
    had finished: it started at 08:09:55Z, nine seconds after `TestPyPI` ended.
    `release-followup` reads the run's approvals as `approved` (#716). The
    approvals endpoint itself was not read here, so neither the approver nor
    the deployment's times are recorded.
  - **Counts**: 12 `twine check` `PASSED`. TestPyPI's selection, and PyPI's
    read before the gate, gave 2 `publish` and 10 `skip`, the two being
    digline 0.34.0's wheel and sdist. `imported 6`, and the quickstart's 3
    calls, after TestPyPI. After PyPI they were not reached.
  - **The index**: the uploads began at 08:10:13Z (wheel) and 08:10:14Z
    (sdist), and the `pypi` job's wait saw digline 0.34.0 `after 10s`. The
    install check that follows then failed ten times of ten with
    `ResolutionImpossible`. That was not the index: digline-mcp 0.6.2 and
    pytest-digline 0.3.1 publish `digline<0.34,>=0.32.0`, so no index can
    install the manifest. #717 has the reading. `plugins_against_core.py`, in
    the `TestPyPI` job, had already classified both as excluded by their cap.
  - **The signatures and the release, by hand.** The skipped `github-release`
    job's two steps were run from the tag:
    - `.github/changelog_entry.py 0.34.0` on the tag's `CHANGELOG.md`, then
      `gh release create v0.34.0 --verify-tag --title "digline 0.34.0"`;
    - `release_bundles.py` with the run's `dist` artifact, which wrote 2
      bundles and skipped 10 files by the ref their certificates name;
    - `sigstore verify github --ref refs/tags/v0.34.0`, which exited 0 for
      both.

    The published notes are byte-identical to the extracted entry, and both
    `.sigstore.json` are on the release.
  - **The index race, both builds, and the capture's pair for the core's pin
    (step 6).**
    - **The smoke build waited 211 seconds at the runner.** Seven reads from
      08:07:23.0Z to 08:10:23.6Z saw serial 42544177 with no 0.34.0, and the
      eighth, at 08:10:53.6Z, saw serial 42751266 with it. Inside the build
      (`#9`) the wait saw it `after 0s`. The pair agreed: `side=wait` at
      08:11:07.5Z and `side=pip` at 08:11:08.8Z both read serial 42751266,
      etag `MEAauHIvFiDS009hNBW5dw`, through the same shield
      (`cache-iad-khef600030-IAD`), with a different last hop. That is row
      three, two servers and one object.
    - **The multi-arch build, attempt 1, arm64 (`#15`): the pair disagreed.**
      `side=wait` at 08:13:15.5Z read serial 42751266, etag
      `MEAauHIvFiDS009hNBW5dw`, `served=yes`, first and last hop
      `cache-iad-khef600030-IAD` and `cache-dfw-kdfw8210061-DFW`. `side=pip`
      at 08:13:26.8Z, 11.3 seconds later, read serial 42544177, etag
      `Y+hHvDLBfP7p62bBFhay9A`, first and last hop `cache-iad-khef600052-IAD`
      and `cache-chi-kmdw8640056-CHI`. Both the
      `via` and the serial differ, and pip's is the older object: row one.
      pip then answered *"No matching distribution found for
      digline==0.34.0"*. The in-build wait had said `served` `after 0s`, so
      the wait held and pip still reached a server that had not caught up.
    - **Attempt 2, arm64 (`#15`): the pair agreed.** `side=wait` at
      08:17:51.5Z and `side=pip` at 08:18:02.4Z both read serial 42751266,
      the same etag, through the same `via`. The leg installed
      `digline-0.34.0`.
    - **The amd64 leg was `CACHED`** in both attempts, every step after the
      base, so its log proves nothing about what that leg installed.
  - **The artifact was read instead**, from the registry's API after the
    build. `ghcr.io/digline/digline:0.34.0` is index
    `sha256:4aba540b14cb6272de24942138315aa936bdf1456822fb5ab8c016281658cb60`:
    - linux/amd64
      `sha256:95c1c7bc72318ef1caf18e572d6e08ad917f2b987f3e1996742aac7e3c83bef9`
      and linux/arm64
      `sha256:06d7a870550cdcee326d22996441d667cbc48f746caad9dd197b8857d817cf43`;
    - both configs carry `org.opencontainers.image.version` `0.34.0` and
      revision `2fa8366`, and their history's install step ran with
      `DIGLINE_VERSION=0.34.0`.

    **Narrower than v0.32.1's reading**: the `.dist-info` in the layers was
    not opened. `0.34.0`, `0.34` and `latest` resolve to that one index, read
    by `release-followup` (#716).
  - **The examples**: the `workflow_run` `ci` after `publish`
    (`40291159501`) ran the legs on the tag's commit. Six were red, each on
    `digline==0.33.0` from its lock against a schema-21 baseline: the
    expected shape of *The example legs*. The seven locks moved to 0.34.0 with
    `--upgrade-package digline` in #718, and the digline package alone moved
    in each. The dispatch against `main`, `40294355400`, had eleven legs green,
    each on digline 0.34.0. Its push `ci`, `40294338419`, reads `cancelled`, as
    step 3 says it will. `operator` resolved digline-mcp 0.5.0 beside it
    (#719).
  - **Not done at the tag.** Step 5, the example reports, and step 7,
    digline-action's default image, which `release-followup` reads as 0.33.0
    on its `main` and `v1` (#716). The releases this minor owes digline-mcp
    and pytest-digline, and their floors in *Owed at the cut*, are still owed.
    The delta-pass was not run at the tag.
  - **The delta-pass, run on 2026-10-26, after the tag**, against `v0.33.0`.
    - **Four names are declared nowhere**: `digline.host.promotion_notes`,
      `digline.wire.compare.before_interval_json`, `Noise.asked` with
      `AssertionDelta.noise_asked`, and the module `digline.core.gate`.
    - **All four are level 3** of *Choosing the version*, the rest of an
      `__all__`. No shipped plugin imports any of them or reads them, measured
      on the five wheels PyPI serves. So no release is owed for them.
    - **No probe found a path**, and no finding earns a GHSA.
    - **The rule the pass was run under was short.** After a bump it diffed
      one table of the JSON contract, which missed three keys. *After the
      green, before the announcement: the delta-pass* now diffs the derived
      contract.

  **The next tag must show** the pair for every pin again, and whether row one
  comes back. This is the first time it disagreed after the in-build wait
  said `served`, so a wait at one server does not hold pip at another. It must
  also show the counts after PyPI, which the install check stopped short of
  here, and the gate read from the approvals endpoint.

- **digline-mcp-v0.6.1 — a named tag after the core, one package, the
  server's half of ADR 0043 §8's amendment.** `publish` (`39224246309`) passed
  on attempt 1. `github-release` and the site jobs were skipped, as on any
  plugin tag, and there was no `docker-publish`. `tools/tag_names.py
  "digline-mcp 0.6.1"` ran on #613's merge commit, `e3d1fa3`, which was
  `origin/main`, immediately before the tag: one package, named.
  `server.json` at that commit was read for 0.6.1 in both `version` fields,
  because the registry entry it becomes cannot be changed.
  - **The gate**: `approved` by `alexpran` on `pypi`. Deployment `7169362352`
    went `waiting` at 08:41:18Z, `queued` at 08:41:25Z (about seven seconds),
    `in_progress` at 08:41:27Z and `success` at 08:42:05Z.
  - **Counts**: 12 `twine check` `PASSED`. TestPyPI's selection, and PyPI's
    read before the gate, gave 2 `publish` and 10 `skip`, the two being
    digline-mcp 0.6.1's wheel and sdist, with digline 0.32.1 among the skips.
    `imported 6`, and the quickstart's 3 calls.
  - **The index**: uploads at 08:41:47Z and 08:41:48Z, and the `pypi` job's
    wait saw digline-mcp 0.6.1 `after 0s`. In the check in a clean
    environment, the first `uv pip install digline-mcp==0.6.1`, at about
    08:44, found no such version, and the retry 30 seconds later resolved.
    That is the third measurement of the lag *What CI proves about each index*
    declares, after pytest-digline 0.3.0's and digline-mcp 0.6.0's.
  - **The MCP registry**: the job published `dev.digline/digline-mcp` 0.6.1,
    `isLatest: true` at 08:42:17Z, and 0.6.0 became `false`.
  - **The check in a clean environment**: digline-mcp 0.6.1 and digline
    0.32.1 from PyPI, no cache, both installed with `direct_url` absent.
    - The tool definitions are byte-identical, 327 lines, and every tool
      answers, `compare` with `exit_code 0`.
    - On the stdio channel, read until the server exits on its own, there are
      0 lines that are not JSON-RPC, against 10 with 0.6.0.
    - The three late writes still reach it, 9 lines, as the amendment
      declares.

    `private/release-digline-mcp-0.6.1-checks/`.
  - **The delta-pass** is `private/delta-pass-digline-mcp-0.6.1.md`
    (`8ac217e`, its probes named in `0e8d851`). No finding.

- **v0.32.1 — the smoke build waited 300 seconds, and the gate about two
  minutes.** `publish` (`39218641054`) passed on attempt 1, `github-release`
  and the site jobs included. `docker-publish` (`39218641170`) passed on
  attempt 1. `tools/tag_names.py "digline 0.32.1"` ran on #611's merge commit,
  `0e3afe9`, which was `origin/main`, immediately before the tag: one package,
  named. digline-mcp was still 0.6.0 in its `pyproject.toml`, so already
  served and skipped. Its 0.6.1 followed on its own tag.
  - **The gate**: `approved` by `alexpran` on `pypi`. Deployment `7168512022`
    went `waiting` at 07:53:26Z, `queued` at 07:55:23Z (about two minutes),
    `in_progress` at 07:55:24Z and `success` at 07:56:14Z.
  - **Counts**: 12 `twine check` `PASSED`. TestPyPI's selection, and PyPI's
    read before the gate, gave 2 `publish` and 10 `skip`, the two being
    digline 0.32.1's wheel and sdist. `imported 6`, and the quickstart's 3
    calls.
  - **The index**: uploads at 07:55:45Z and 07:55:47Z, and the `pypi` job's
    wait saw digline 0.32.1 `after 10s`. In the check in a clean environment
    `digline==0.32.1` resolved at the first attempt.
  - **The signatures**: `release_bundles.py` read the version endpoint
    `after 10s` and had its two bundles at 07:56:38. `sigstore verify` printed
    `OK` for both, and both `.sigstore.json` are on the release.
  - **The index race, both builds.** The smoke build waited 300 seconds, from
    its first read at 07:51:08Z to the eleventh at 07:56:08Z. Ten reads saw
    serial 42392033 with no 0.32.1, and the eleventh saw serial 42428832 with
    it. Inside the build (`#9`) the wait saw it `after 0s`, and the multi-arch
    build's arm64 leg (`#15`) saw it `after 1s`.
  - **The multi-arch build's amd64 leg was `CACHED`** (`#10` to `#13`), so its
    log proves nothing about what that leg installed. **The artifact was read
    instead**, from the registry's API after the build, by the script in
    `private/image-0.32.0-read/`, and what it answered is
    `private/release-0.32.1-checks/image-read-0.32.1.out`.
    `ghcr.io/digline/digline:0.32.1` is index
    `sha256:dd84bb0b3a94ae8180e1c0e8fe7f4f203ee578af2685730882c2a0a51d073539`:
    - linux/amd64
      `sha256:aa36a2cde0bdbee023a64789f2ab6c8b95ab557e09061077fdaa659077b37723`
      and linux/arm64
      `sha256:7e169df18ea3fcd602ba41d3b53e4194a2361b2eee35a31fea47b4327e74db0f`
      both declare `digline-0.32.1` in their `.dist-info`;
    - the base layers it shares with `0.32.0` (layers 0 to 3 and the 32-byte
      one) are the same on each architecture;
    - the layer with site-packages is new on both.

    `0.32.1`, `0.32` and `latest` resolve to that one index, read by
    `release-followup` on `e3d1fa3`.
  - **The check in a clean environment**: digline 0.32.1 from PyPI, no cache,
    `direct_url` absent, on quickstart-toml of `v0.32.1` and on a suite that
    prints at import.
    - `run`'s standard output is one line, the key, and `compare`'s first line
      is digline's sentence.
    - `key=$(digline run …)` holds one line, where with 0.32.0 it held eight.

    `private/release-0.32.1-checks/`.
  - **The delta-pass** is `private/delta-pass-0.32.1.md` (`18d0e5d`). No
    finding.
  - **The seven example locks** moved to 0.32.1 with `--upgrade-package
    digline`, in the pull request that wrote this paragraph.

    *Deviation, 2026-10-19.* *The example legs* asks for one dispatch, against
    `main` once the locks are in, and that is the run that counts. A second
    was run on the branch before the merge, to learn whether the locks
    resolved against the published package rather than find out after:
    `ci.yml` run `39227044486`, on `after-0.32.1` at `fccffb7`. Its eleven
    example legs were green. The run still reads `failure`, for one job, *"The
    site still builds from these docs"*. `tools/sync-docs.sh` refuses a
    checkout ahead of `origin/main`, which is what that check exists for, and
    the same job was green in the pull request's run, `39227072319`. That red
    in the list of runs is expected, and not a defect of the branch.
  - **What this release does not prove, declared.** Fifteen tests skip in
    `gates`; `private/release-0.32.1-checks/` lists them with their reasons.
    - The eleven readers across versions, such as
      `test_the_table_agrees_with_the_tags`, need a release tag. They cannot
      run in CI: `gates` checks out shallow, with no tags, and the jobs that
      fetch the whole history run no pytest.
    - The three checks of the site's nav run only in the `docs` job, which is
      not among the checks required to merge.
    - The one about a case-folded store path cannot run on a Linux runner,
      whose filesystem is case-sensitive.
  - **Not done at the tag**: step 7, digline-action's default image, is still
    0.31.0 on its `main` and `v1`. `release-followup` reads it as `FAIL` on
    `e3d1fa3`, and #594 and #612 stay open.

- **digline-mcp-v0.6.0 — a named tag after the core, one package, the
  repair of 0.5.0's `compare` on digline 0.32.0.** `publish` (`39130414788`)
  passed on attempt 1, with `github-release` and the site jobs skipped, as on
  any plugin tag, and no `docker-publish`. `tools/tag_names.py "digline-mcp
  0.6.0"` ran on #604's merge commit, `e9d0761`, immediately before the tag:
  one package, named. `server.json` there named 0.6.0 in both `version`
  fields. `/approvals` reads `approved` by `alexpran` on `pypi`.
  - **The gate was seen waiting**: at 13:13:21Z the session's poll found the
    `PyPI` job queued on the environment. Deployment `7155050263` went
    `waiting` at 13:13:15Z, `queued` at 13:13:22Z (about seven seconds),
    `in_progress` at 13:13:23Z and `success` at 13:14:15Z.
  - Counts: 12 `twine check` `PASSED`, one per file built; TestPyPI's
    selection and PyPI's read before the gate, 2 `publish` and 10 `skip`, the
    two being `digline-mcp` 0.6.0's wheel and sdist, with `pytest-digline`
    0.3.0 among the skips; `imported 6` and the quickstart's 3 calls, after
    TestPyPI and after PyPI.
  - The `pypi` job ran 13:13:23Z to 13:14:15Z. Uploads at 13:13:48 and
    13:13:49. The job's wait saw `digline-mcp` 0.6.0 served `after 10s`.
  - **The MCP registry**: the job published `dev.digline/digline-mcp` 0.6.0,
    `isLatest: true` at 13:14:25Z, and 0.5.0 became `false`.
  - **The index**: the simple index listed 0.6.0 at 13:14:56Z, the install
    after that found no such version, and a retry at 13:15:19Z resolved. That
    is the second measurement of the lag.
  - **The check in a clean environment**: `digline-mcp` 0.6.0 and digline
    0.32.0 from PyPI, no cache. Every tool answers, `compare` with `exit_code
    0`. `private/delta-pass-plugins-2026-10-18-probes/` (`e4ab3e2`).

- **pytest-digline-v0.3.0 — a named tag after the core, one package, the
  repair of 0.2.4 on digline 0.32.0.** `publish` (`39129908323`) passed on
  attempt 1, with `github-release` and the site jobs skipped, as on any plugin
  tag, and no `docker-publish`. `tools/tag_names.py "pytest-digline 0.3.0"`
  ran on #603's merge commit, `12cd529`, immediately before the tag: one
  package, named. On `main`'s tip, `6b3b200`, the same command named two,
  `digline-mcp` 0.6.0 beside it, which is why the tag went on the merge commit
  (*Tag the merge commit, and nothing else*). `/approvals` reads `approved` by
  `alexpran` on `pypi`.
  - **The gate was not seen waiting**: the session's 20-second poll found the
    `PyPI` job only once it had finished. Deployment `7154973886`'s states,
    read afterwards, hold the window: `waiting` at 13:06:25Z, `queued` at
    13:06:31Z (about six seconds), `in_progress` at 13:06:33Z and `success` at
    13:07:27Z.
  - Counts: 12 `twine check` `PASSED`, one per file built; TestPyPI's
    selection and PyPI's read before the gate, 2 `publish` and 10 `skip`, the
    two being `pytest-digline` 0.3.0's wheel and sdist; `imported 6` and the
    quickstart's 3 calls, after TestPyPI and after PyPI.
  - The `pypi` job ran 13:06:32Z to 13:07:26Z. Uploads at 13:06:48 and
    13:06:50. The job's wait saw `pytest-digline` 0.3.0 served `after 20s`.
  - **The index**: the version's JSON endpoint served 0.3.0 while the
    project's still named 0.2.4 as the latest, and `uv pip install
    pytest-digline==0.3.0` found no such version. The simple index was next
    read at 13:08:37Z and listed it, and the next attempt resolved. That is
    the first measurement of the lag *What CI proves about each index*
    declares.
  - **The check in a clean environment**: `pytest-digline` 0.3.0 and digline
    0.32.0 from PyPI, no cache, `direct_url` absent. `--digline-run` and a
    session that reads `latest`, on quickstart-toml, both end `0`.
    `private/delta-pass-plugins-2026-10-18-probes/` (`287cfd6`).

- **v0.32.0 — the gate was approved seven seconds after the run began
  waiting, and the smoke build waited 211 seconds for an upload that came
  after the click.** `publish` (`39113757246`) passed on attempt 1,
  `github-release` and the site jobs included. `docker-publish`
  (`39113757217`) passed on attempt 1. `tools/tag_names.py "digline 0.32.0"`
  ran on #593's merge commit, `b2f423b`, which was `origin/main`, immediately
  before the tag: one package, named. digline-mcp's and pytest-digline's
  `src/` had moved since the tags that published their versions (#562, #566,
  #570, #571, #575, #590), on purpose, because their floors may not name
  0.32.0 before it is served; each follows on its own tag.

  **The reviewer gate.** `/approvals` reads `approved` by `alexpran` on
  `pypi`, and the environment reads `can_admins_bypass: false`. The `pypi`
  deployment went `waiting` at 09:04:33Z and `queued` at 09:04:40Z, and the
  job ran 09:04:41Z to 09:05:22Z. The session had not yet sent the approver
  anything when the approval came; the counts below were on the run's page
  before it, written by the run.
  - 12 `twine check` `PASSED`, one per file built; TestPyPI's selection, and
    PyPI's read before the gate, 2 `publish` and 10 `skip`, the two being
    `digline` 0.32.0's wheel and sdist; `imported 6`, and the quickstart's 3
    calls.
  - Uploads at 09:05:02 and 09:05:04. The `pypi` job's wait saw `digline`
    0.32.0 served `after 0s`.
  - **The version endpoint and its control were read by hand at 09:19:48Z**,
    not at the time: `/pypi/digline/0.32.0/json` answered 200 and
    `/pypi/digline/9.9.9/json` answered 404.

  **The signatures.** `release_bundles.py` ran with `TIMEOUT=600` and
  `INTERVAL=10`, and had its two bundles at 09:05:34. Ten files were skipped,
  each by the tag that published it. `sigstore verify` printed `OK` for both,
  and both `.sigstore.json` are on the release.

  **The index race, both builds.**
  - **The smoke build waited 211 seconds**, from its first read at 09:02:30
    to the eighth at 09:06:01, because `docker-publish` started with the tag
    and the upload came after the click. Seven reads saw serial 42135226 with
    no 0.32.0; the eighth saw serial 42392033 with it. Inside the build (`#9`)
    the wait saw it `after 0s`, and the multi-arch build's arm64 leg (`#15`)
    `after 0s`.
  - **The multi-arch build's amd64 leg was `CACHED`** (`#10` to `#13`), so it
    installed nothing and proves nothing about the index: the arm64 leg is the
    one that read it.

    *Added 2026-10-18.* What that leg published was read afterwards from the
    artifact, through ghcr.io's registry API, and not from the log.
    `ghcr.io/digline/digline:0.32.0` declares `digline-0.32.0` in its
    `.dist-info` on linux/amd64
    (`sha256:b82a01f3dd46d12ce8afdc9ba8d0d92a577f2957bea60756df93a96bc90bb83e`)
    and on linux/arm64
    (`sha256:f036b214e109ea1a507cbeefd945fd380679db5d378561f3f0a21f468152020a`).
    Between `0.32.0` and `0.31.0` the one layer the two tags share is 32 bytes
    and holds no `.dist-info`. The layer with site-packages has a different
    digest in each tag, so no layer with site-packages was reused.
    `pytest_digline` and `digline_mcp` are in neither architecture. The script
    and its output are in `private/image-0.32.0-read/`. **Not known: what that
    leg had in its cache**, because the build's log was not read for it. This
    says that what was published is right, not why the leg was `CACHED`.
  - Both builds that ran installed `digline-0.32.0`, `digline-anthropic-0.6.1`,
    `digline-bedrock-0.6.1` and `digline-openai-0.5.2`.
  - `0.32.0`, `0.32` and `latest` resolve to one digest,
    `sha256:92392560329d6f19afa74ad165bdcc441f63aaccc4c6e23e411f1a5e545dc98d`,
    read from the registry's manifest endpoint on each tag.

  **Step 6, the capture.** In the smoke build (`#9`) and the arm64 leg
  (`#15`), `side=wait` and `side=pip` were logged for `digline` with the same
  serial, 42392033, and the same `etag`, the page after the upload. In `#9`
  the last hop of `via` differed between the two, which is the table's third
  row; in `#15` it was the same. The capture ran, the pair was present, and it
  had nothing to explain. Only `digline`'s pair was read for this entry.

  **Elsewhere.**
  - The seven example locks moved to 0.32.0 with `--upgrade-package digline`.
    Their diff was read, three lines per lock, and nothing else moved. The
    first pass left `classifier`'s on 0.31.0, and a second pass a minute later
    moved it, read at the time as the index reaching that machine late.
  - Nine example reports were re-rendered against 0.32.0. `classifier` is
    curated and `prompt-first` held, as the step says.
  - The MCP registry job skipped: the registry already holds digline-mcp
    0.5.0. The site's nav job found every record of the tag listed.
  - **The browser walkthrough was not owed**, by Alessandro's decision of
    2026-10-18: nothing in the launch key, the hand-over or the promote form
    changed since 0.30.0, the last release that ran it. The promotion behind
    the form gained ADR 0049's refusal of a run that judged nothing. That
    the form refuses it as it refuses every other refusal is **read in the
    code, not exercised**, at `b2f423b`: the form calls `promote_priced`
    (`src/digline/cli/view.py`, line 708), which hands
    `declared=suite.declared()` to the store's `promote_baseline`
    (`src/digline/host/promotion.py`, line 114), whose `refusals_for`
    raises `NothingJudgedError` (`src/digline/store/promotion.py`, line
    191), and the view catches it among `REFUSALS` (`view.py`, line 717).
    It is the same `promote_baseline` with the same refusals as `digline
    promote`, and a walkthrough is what would have shown it. **The 0.32.0
    entry carries neither of the two lines this file prescribes** (lines
    600-614 at `b2f423b`), and it is declared here because *"the absence
    is declared, never left to be read"*.
  - The delta-pass is `private/delta-pass-0.32.0.md`, with one finding
    awaiting a ruling.
  - `digline-action`'s default image (step 7) is not moved yet.

- **pytest-digline-v0.2.4 — a named tag after the core, one package, its
  floor owed to 0.31.0.** `publish` (`38272207404`) passed on attempt 1, with
  `github-release` and the site jobs skipped, as on any plugin tag, and no
  `docker-publish`. `tools/tag_names.py "pytest-digline 0.2.4"` ran on #536's
  merge commit, `c14580d`, immediately before the tag: one package, named.
  `/approvals` reads `approved` by `alexpran` on `pypi`; this time the run was
  seen waiting before the click. The table of floors owed is empty again.
  - Counts: 12 `twine check` `PASSED`, one per file built; TestPyPI's
    selection and PyPI's read before the gate, 2 `publish` and 10 `skip`, the
    two being `pytest-digline` 0.2.4's wheel and sdist; `imported 6` and the
    quickstart's 3 calls, after TestPyPI and after PyPI.
  - The `pypi` job ran 15:45:19Z to 15:46:04Z. Uploads at 15:45:46 and
    15:45:47. The job's wait saw `pytest-digline` 0.2.4 served `after 0s`.
  - **The version endpoint and its control** were read by hand at 15:46:26Z:
    `/pypi/pytest-digline/0.2.4/json` answered 200, with
    `requires_dist` naming `digline>=0.31.0`, and
    `/pypi/pytest-digline/9.9.9/json` answered 404.

- **digline-mcp-v0.5.0 — a named tag after the core, one package, its floor
  owed to 0.31.0 and its minor owed to a required `--root`.** `publish`
  (`38264614662`) passed on attempt 1, with `github-release` and the site jobs
  skipped, as on any plugin tag, and no `docker-publish`. `tools/tag_names.py
  "digline-mcp 0.5.0"` ran on #530's merge commit, `6ed83c4`, immediately
  before the tag: one package, named. `/approvals` reads `approved` by
  `alexpran` on `pypi`. **The session's 20-second poll never saw the run
  waiting**: the approval came inside one interval, and the record is the
  endpoint, read afterwards.
  - Counts: 12 `twine check` `PASSED`, one per file built; TestPyPI's
    selection and PyPI's read before the gate, 2 `publish` and 10 `skip`, the
    two being `digline-mcp` 0.5.0's wheel and sdist; `imported 6` and the
    quickstart's 3 calls, after TestPyPI and after PyPI.
  - The `pypi` job ran 14:42:59Z to 14:43:58Z. Uploads at 14:43:38 and
    14:43:39. The job's wait saw every pin served `after 0s`.
  - **The version endpoint and its control** were read by hand at 14:48:30Z:
    `/pypi/digline-mcp/0.5.0/json` answered 200 and
    `/pypi/digline-mcp/9.9.9/json` answered 404. The wheel PyPI serves carries
    `mcp-name: dev.digline/digline-mcp` in its `METADATA`, the line the MCP
    registry verifies; nothing was published to the registry.

- **v0.31.0 — the smoke build waited 181 seconds for an upload that came after
  the click, and the multi-arch build's amd64 leg was cached.** `publish`
  (`38261719707`) passed on attempt 1, `github-release` and the site jobs
  included. `docker-publish` (`38261719653`) passed on attempt 1.
  `tools/tag_names.py "digline 0.31.0"` ran on #528's merge commit, `8bd4df6`,
  which was `origin/main`, immediately before the tag: one package, named.
  digline-mcp's and pytest-digline's `src/` had moved since the tags that
  published their versions (#396 and the rest), on purpose, because their
  floors may not name 0.31.0 before it is served; digline-mcp was released on
  its own tag, above, and pytest-digline follows on its own.

  **The reviewer gate.** `/approvals` reads `approved` by `alexpran` on
  `pypi`, and the environment reads `can_admins_bypass: false`. The `pypi` job
  ran 14:19:14Z to 14:20:18Z.
  - 12 `twine check` `PASSED`, one per file built (the run's log carries four
    more `PASSED` lines, from the two publishing actions); TestPyPI's
    selection, and PyPI's read before the gate, 2 `publish` and 10 `skip`, the
    two being `digline` 0.31.0's wheel and sdist; `imported 6`, and the
    quickstart's 3 calls.
  - Uploads at 14:19:31 and 14:19:33. The `pypi` job's wait saw `digline`
    0.31.0 served `after 10s`.
  - **The version endpoint and its control were read by hand at 14:48:30Z**,
    not at the time: `/pypi/digline/0.31.0/json` answered 200 and
    `/pypi/digline/9.9.9/json` answered 404.

  **The signatures.** `release_bundles.py` ran with `TIMEOUT=600` and
  `INTERVAL=10`, and had its two bundles at 14:20:37. Ten files were skipped,
  each by the tag that published it. `sigstore verify` printed `OK` for both,
  and both `.sigstore.json` are on the release.

  **The index race, both builds.**
  - **The smoke build waited 181 seconds**, from its first read at 14:16:50 to
    the seventh at 14:19:51, because `docker-publish` started with the tag and
    the upload came after the click. Six reads saw serial 41917008 with no
    0.31.0; the seventh saw serial 42135226 with it. Inside the build (`#9`)
    the wait saw it `after 0s`, and the multi-arch build's arm64 leg (`#15`)
    `after 0s`.
  - **The multi-arch build's amd64 leg was `CACHED`** (`#10` to `#13`), so it
    installed nothing and proves nothing about the index: the arm64 leg is the
    one that read it.
  - Both builds that ran installed `digline-0.31.0`, `digline-anthropic-0.6.1`,
    `digline-bedrock-0.6.1` and `digline-openai-0.5.2`.
  - `0.31.0`, `0.31` and `latest` resolve to one digest,
    `sha256:88f6c45e71b377d59e97d66c0bc221f391ec4cc02ec8769d075ee6c7ad3262ee`,
    read with `docker buildx imagetools inspect` on each tag.

  **Step 6, the capture.** In the smoke build (`#9`) and the arm64 leg
  (`#15`), `side=wait` and `side=pip` were logged for `digline` with the same
  serial, 42135226, the one after the upload. The capture ran, the pair was
  present, and it had nothing to explain. Only `digline`'s pair was read for
  this entry.

  **Elsewhere.**
  - The seven example locks moved to 0.31.0 with `--upgrade-package digline`.
    Their diff was read, three lines per lock, and nothing else moved. No lock
    names `digline-mcp` or `pytest-digline`, and digline-anthropic, which
    three of them name, did not move.
  - The browser walkthrough was not owed, ruled by Alessandro, and the
    release's entry says so.
  - The example reports are re-rendered in a pull request of their own, and
    `digline-action`'s default image in its own repository (step 7).

- **digline-mcp-v0.4.6 and pytest-digline-v0.2.3 — two named tags after the
  core, each one package, each the floor owed to 0.30.0.** `publish`
  (`37604898265` and `37607951844`) passed on attempt 1 each, with
  `github-release` and the site jobs skipped, as on any plugin tag, and no
  `docker-publish`. `tools/tag_names.py` ran on each merge commit (#491,
  `e20f43e`; #492, `6aff9cc`) immediately before its tag: one package, named,
  exit 0. `/approvals` reads `approved` by `alexpran` on `pypi` for both.
  - Counts, each run: 16 `twine check` `PASSED`; TestPyPI's selection and
    PyPI's read before the gate, 2 `publish` and 10 `skip` each; `imported 6`
    and the quickstart's 3 calls, after TestPyPI and after PyPI.
  - The `pypi` jobs ran 10:17:50Z to 10:18:33Z and 11:34:38Z to 11:35:17Z.
    Uploads at 10:18:09 and 10:18:10 (`digline-mcp`), 11:34:55 and 11:34:57
    (`pytest-digline`). Each wait saw its package served `after 0s` and
    `after 1s`.
  - **The version endpoint and its control** were read by hand at 11:45:13Z:
    `/pypi/digline-mcp/0.4.6/json` and `/pypi/pytest-digline/0.2.3/json`
    answered 200, and `/pypi/<name>/9.9.9/json` answered 404 for both. The
    project endpoint, read right after the first upload, still named 0.4.5
    as latest: the lag this check exists for.

- **v0.30.0 — the gate was approved before the site was green, and the image's
  smoke build waited 210 seconds for an upload that came after the click.**
  `publish` (`37600295655`) passed on attempt 1, `github-release` and the site
  jobs included. `docker-publish` (`37600295609`) passed on attempt 1.
  `tools/tag_names.py "digline 0.30.0"` ran on #488's merge commit, `9daba1a`,
  which was `origin/main`, immediately before the tag: one package, named,
  exit 0. The check a person makes until it is built: digline-mcp's and
  pytest-digline's `src/` had moved since the tags that published their
  versions (#451, #452, #475), on purpose, because their floors may not name
  0.30.0 before it is served; both were released on their own tags, above.
  anthropic, bedrock and openai: 0 files.

  **The reviewer gate.** `/approvals` reads `approved` by `alexpran` on
  `pypi`, and the environment reads `can_admins_bypass: false`. The `pypi` job
  ran 09:26:19Z to 09:27:09Z. The order set for this release, digline.dev
  green before the click, was not kept: digline.dev #166's `Build` was red at
  09:25:31Z and went green at 09:33:22Z. Recorded with its consequence in
  `private/record-release-0-30-0.md`.
  - 16 `twine check` `PASSED`; TestPyPI's selection, and PyPI's read before
    the gate, 2 `publish` and 10 `skip`, the two being `digline` 0.30.0's
    wheel and sdist; `imported 6`, and the quickstart's 3 calls.
  - Uploads at 09:26:36 and 09:26:38. The `pypi` job's wait saw `digline`
    0.30.0 served `after 10s`, serial 41917008.
  - **The version endpoint and its control were not read at the time.** They
    were read by hand at 11:45:13Z, after the omission was named:
    `/pypi/digline/0.30.0/json` answered 200 and `/pypi/digline/9.9.9/json`
    answered 404.

  **The signatures.** `release_bundles.py` ran with `TIMEOUT=600` and
  `INTERVAL=10`, and had its two bundles at 09:27:24, about 15 seconds after
  the `pypi` job ended. Ten files were skipped, each by the tag that published
  it. `sigstore verify` printed `OK` for both, and both `.sigstore.json` are on
  the release.

  **The index race, both builds.**
  - **The smoke build waited 210 seconds**, from 09:23:55 to 09:27:25, because
    `docker-publish` started with the tag and the upload came after the
    click. It saw `digline==0.30.0` served on its eighth read, serial
    41917008. Inside the build, the wait saw it `after 0s`, and the multi-arch
    build's `after 0s`.
  - Both builds installed `digline-0.30.0`, `digline-anthropic-0.6.1`,
    `digline-bedrock-0.6.1` and `digline-openai-0.5.2`.
  - `0.30.0`, `0.30` and `latest` resolve to one digest,
    `sha256:8c82e8e11f99746a3c9f137d14151e07f4fb4837ee6cde8fc2e4c66f61344120`,
    read with `docker buildx imagetools inspect` on each tag.

  **Step 6, the capture.** In the smoke build (`#9`) and the arm64 leg
  (`#15`), `side=wait` and `side=pip` were logged for `digline` with the same
  serial, 41917008, the one after the upload. Only `digline`'s pair was read
  for this entry.

  **Elsewhere.**
  - The seven example locks moved to 0.30.0 with `--upgrade-package digline`.
    Their diff was read, three lines per lock, and nothing else moved. No lock
    names `digline-mcp` or `pytest-digline`.
  - #455's langchain4j bumps rode the same pull request, with the Jackson
    comment's numbers measured again.
  - **The example reports were not re-rendered here.** That is a pull request
    of its own, owed.
  - digline.dev #166 entered ADR 0045 and `digline delete`, and needed a fifth
    place #482 did not name: the home selftest's fixture.

- **digline-anthropic-v0.6.1 — one package, and the warning at the gate came
  after the click.** It shipped #392's repair: a US-only reply priced at 1.1x.
  `publish` (`37124536845`) passed on attempt 1. `github-release` and the site
  jobs were skipped, as on any plugin tag, and `docker-publish` did not run.
  - **`tag_names.py "digline-anthropic 0.6.1"`** ran on #418's merge commit,
    `2e67e42`, which was `origin/main`, immediately before the tag. Its whole
    output was read: one package, named, *"the message names every one of
    them"*, exit 0.
  - **The check a person makes until it is built.** No other package's `src/`
    moved since the tag that published its version: 0 files each for
    digline-openai 0.5.2 (`v0.17.0`), digline-bedrock 0.6.1 (its own tag),
    digline-mcp 0.4.3 (`v0.26.0`) and pytest-digline 0.2.1 (its own tag). The
    core's `src/` had moved since `v0.27.0` (#413, #416). That rides the next
    core release, and this tag did not publish the core.
  - **The reviewer gate held, and the session's warning came after the
    click.** `/approvals` reads `approved` by `alexpran` on `pypi`, and the
    environment reads `can_admins_bypass: false`. The `pypi` job was created,
    and so began waiting, at 12:59:04, and started at 12:59:14. The session
    watched with a poll every 20 seconds and never saw the waiting state, so
    the counts reached Alessandro after he had approved.
  - **The cause, which is worth more than the miss.** Those ten seconds were
    not a window of the workflow. They were the time to the click. On
    digline-bedrock-v0.6.1 the same wait lasted 76 seconds (14:39:13 to
    14:40:29), and the session reported in time. A watch that polls cannot
    promise to see a state that lasts exactly as long as the reviewer takes,
    and GitHub notifies the reviewer itself. The wait did not go wrong. It was
    too slow for that window, and any poll is a race against the person it
    exists to inform.
  - **The counts, read after the click from the finished jobs:**
    - 12 `twine check` `PASSED` in the build, then 2 on `to-publish/`;
    - TestPyPI's selection, and PyPI's, 2 `publish` and 10 `skip`. The two are
      `digline-anthropic` 0.6.1, wheel and sdist. The ten are the five other
      packages, each already on the index;
    - `imported 6`, and the quickstart's 3 calls, after TestPyPI and again
      after PyPI.
  - **On PyPI:** uploads at 12:59:30.5 and 12:59:31.7. The run's wait saw
    0.6.1 served `after 10s`. The version endpoint answered 200, and its
    control, `/pypi/digline-anthropic/9.9.9/json`, answered 404.
  - **Step 3 had work, for the first time on a plugin tag.** `langchain`,
    `llamaindex` and `prompt-first` locked `digline-anthropic` 0.6.0, and kept
    pricing a US-only reply low. Each moved to 0.6.1 with `--upgrade-package
    digline-anthropic`, three lines per lock and nothing else. `ci.yml` is
    dispatched once that lands. **Step 5 had nothing to do:** no committed
    report names digline-anthropic.

  **The next tag must show** the counts in front of the reviewer before the
  click, by a mechanism that does not race the click. Until there is one, a
  [GATE] that a session announces by polling is a courtesy, not a stop.

  *Corrected 2026-10-04, the paragraphs above kept as written.* They read the
  late warning as a miss, and the cause as new. Neither was. On 2026-10-02, at
  v0.26.0, *After the tag* ruled that **the counts come after the click**,
  after three releases in a row where the approval had come first (v0.25.2,
  v0.25.3, v0.26.0), and v0.25.3's entry already says *"a shorter poll does
  not fix that, because the reading takes longer than the click"*. So the
  session followed the rule, and the record should have cited it. What this tag
  adds is the contrast: 76 seconds of waiting on digline-bedrock-v0.6.1
  against 10 here, both the reviewer's time. The mechanism the paragraph asks
  for is the job summary. It followed this tag, and *After the tag* says what
  it writes.

- **v0.29.0 — a TestPyPI job that never started, cancelled and re-run on
  attempt 2, and the gate read on that attempt.** `publish` (`37322049792`)
  passed on attempt 2, `github-release` and the site jobs included.
  `docker-publish` (`37322049781`) passed on attempt 2, and its attempt 1 was
  the consequence of `publish`'s, not a race. `tools/tag_names.py "digline
  0.29.0, pytest-digline 0.2.2"` ran on #464's merge commit, `7ab55c5`, which
  was `origin/main`, immediately before the tag: two packages, both named,
  exit 0. The check a person makes until it is built: digline-mcp's `src/`
  had moved since `digline-mcp-v0.4.4` (three files, #433, #445, #448), on
  purpose, because its floor may not name 0.29.0 before 0.29.0 is served. It
  is released on its own tag. anthropic, bedrock and openai: 0 files.

  **Attempt 1 never started TestPyPI.** The build passed at 14:08:04. The
  TestPyPI job then sat `queued` for 25 minutes with no runner assigned, and
  the deployment it opened on `testpypi` (`6861176931`) carried no status at
  all, not even `waiting`, where every earlier release's went through
  `waiting`, `queued`, `in_progress` and `success` in under a minute. The
  environment had no reviewer and no wait timer, and its policies admitted the
  tag. Neither workflow has a `concurrency`. Runners were free: `ci` on `main`
  ran until 14:10. Nothing had reached either index, so the run was cancelled
  at 14:52 and re-run with `--failed`. TestPyPI started at 14:52:47 on attempt
  2, reusing attempt 1's build, and no re-tag was needed.

  **The reviewer gate, on attempt 2.** `/approvals` answers for the run's
  latest attempt, here 2, and reads `approved` by `alexpran` on `pypi`. The
  environment reads `can_admins_bypass: false`. Attempt 1 has no approval, and
  that is correct: it never reached `pypi`. The `pypi` job waited from
  14:53:57 and started at 14:54:17. The session read the counts from the
  finished jobs while it waited and sent them in its message:
  - 16 `twine check` `PASSED`: 12 in `dist/`, 4 in `to-publish/`;
  - TestPyPI's selection, and PyPI's read before the gate, 4 `publish` and 8
    `skip`. The four are `digline` 0.29.0 and `pytest-digline` 0.2.2, wheel
    and sdist;
  - `imported 6`, and the quickstart's 3 calls.

  **Not observed:** whether that message reached the approver before the
  click, with the job waiting 20 seconds, and whether the job summary showed
  beside *Review deployments*.

  Uploads landed at 14:54:44.7 and 14:54:47.9 (`digline`), 14:54:46.5 and
  14:54:49.2 (`pytest-digline`). The `pypi` job's wait saw every pin served,
  `digline` 0.29.0 `after 10s`. The version endpoint answered 200 and its
  control, `/pypi/digline/9.9.9/json`, answered 404.

  **The signatures.** `release_bundles.py` ran with `TIMEOUT=600` and
  `INTERVAL=10`, started at 14:55:26, and had its four bundles at 14:55:28:
  the JSON page and the provenance answered on the first read, 14 seconds
  after the `pypi` job ended, with no 404 and no second request. Eight files
  were skipped, each by the tag that published it. `sigstore verify github`
  printed `OK` for all four, and all four `.sigstore.json` are on the release.

  **The index race, both builds.**
  - **Attempt 1's smoke build waited from 14:06 for an upload that could not
    come**, because `publish` sat in its queue. It failed at its 1800-second
    deadline, at 14:36:27, naming `digline==0.29.0` absent from `/simple/`.
    That red was read, and re-run only after the upload.
  - **Attempt 2's smoke build saw every pin served `after 0s`**, and the
    multi-arch build `after 1s`. Its amd64 layers `#10` to `#13` were
    `CACHED`, and prove nothing new. The arm64 leg ran.
  - Both builds installed `digline-0.29.0`, `digline-anthropic-0.6.1`,
    `digline-bedrock-0.6.1` and `digline-openai-0.5.2`.
  - `0.29.0`, `0.29` and `latest` resolve to one digest,
    `sha256:e4c164bfcf719088e9dd3ba970cb5bd5230763d440169794aec595c73ab2ccee`,
    read with `docker buildx imagetools inspect` on each tag.

  **Step 6, the capture: it ran, the pair was present for every pin, and it
  had nothing to explain.** In the smoke build (`#9`) and the arm64 leg
  (`#15`), `side=wait` and `side=pip` were logged for `digline`,
  `digline-anthropic`, `digline-openai` and `digline-bedrock`, and each pair
  carried the same serial. For `digline` that was 41842571, the one after the
  upload.

  **Elsewhere.**
  - The seven example locks moved to 0.29.0 with `--upgrade-package digline`.
    Their diff was read, three lines per lock, and nothing else moved. No lock
    names `pytest-digline`.
  - Nine reports were re-rendered in a chain from that commit, each naming the
    one before it, each from a tree `git status --porcelain` found clean and
    an environment reporting digline 0.29.0. The reachability check found all
    of them reachable. `classifier` (`-dirty`) and `prompt-first` (live) were
    left alone.
  - **Masked for keys, times and commits, every re-rendered report reads
    exactly as it did on 0.28.0.** The one line that differs in each is the
    commit it records. Against a control, two different reports differ by 21
    lines.
  - `rag`'s `report` exits 1. It is the example of a regression.
  - `release-followup` ran at 14:52, on the cancellation of attempt 1, and
    opened #465. It ticked the reviewer gate and named the three steps still
    owed, which this paragraph and its pull request are.
  - `scorecard` on `main` failed at 14:06 on an internal error of GitHub's
    GraphQL (`ListCommits`). Once this week, so not reported.

  **The next tag must show** the pair for every pin again, the counts before
  the click, and the job summary looked at beside the button before the click,
  with what it showed. **And if a job sits queued with no runner and a
  deployment with no status**, it is a job that did not start: cancel and
  re-run it once, and stop if the second attempt does the same.

- **v0.28.0 — the first tag with the counts in the job summary, the pair
  agreed for every pin in both builds, and the smoke build waited for the
  upload again.** `publish` (`37283374437`) and `docker-publish`
  (`37283374287`) both passed on attempt 1, `github-release` and the site jobs
  included. `tools/tag_names.py "digline 0.28.0"` ran on #439's merge commit,
  `ea8a1b3`, immediately before the tag: one package, named, exit 0.

  **The reviewer gate.** `/approvals` reads `approved` by `alexpran` on `pypi`,
  and the environment reads `can_admins_bypass: false`. The `pypi` job started
  at 08:28:18. **The counts reached the approver before the click this time**,
  in the session's message, read from the finished jobs' logs while the run
  waited:
  - 12 `twine check` `PASSED`;
  - TestPyPI's selection, and PyPI's read before the gate, 2 `publish` and 10
    `skip`. The two are `digline` 0.28.0, wheel and sdist;
  - `imported 6`, and the quickstart's 3 calls.

  The steps that write the job summary (`gate_summary.py`, *What PyPI would
  take, read before the gate*) succeeded in both jobs. **Whether the summary
  showed beside *Review deployments* was not observed.** The check-run API
  carries no summary, so this session could not see the page. The approver
  approved on the counts in the session's message and did not look at it. So
  on this tag the summary was not where the counts were read. Whether it can
  be is still open: the approver will look at it on purpose before clicking at
  the next release, and only then does this line become a fact.

  Uploads landed at 08:28:39.5 and 08:28:41.5. The version endpoint answered
  200 and its control, `/pypi/digline/9.9.9/json`, answered 404.

  **The index race, both builds.**
  - **The smoke build started at 08:24, before the click.** It saw `digline`
    0.28.0 absent from `/simple/` on every 30-second poll and was served
    `after 300s`, at 08:29:08, half a minute after the upload. The step's
    timeout is 1800 seconds, so that is the wait doing its job across the
    approval, not a near miss.
  - **The multi-arch build saw every pin served `after 1s`.** Its amd64 layers
    `#10` to `#13` were `CACHED`, and prove nothing new. The arm64 leg ran.
  - Both builds installed `digline-0.28.0`, `digline-anthropic-0.6.1`,
    `digline-bedrock-0.6.1` and `digline-openai-0.5.2`.
  - `0.28.0`, `0.28` and `latest` resolve to one digest,
    `sha256:4c6902060e6bd64bccd4026773cc148c308c9d8e562d965bb1cb4572673f4494`,
    read with `docker buildx imagetools inspect` on each tag.

  **Step 6, the capture: it ran, the pair was present for every pin, and it
  had nothing to explain.** In both builds, `side=wait` and `side=pip` were
  logged for `digline`, `digline-anthropic`, `digline-openai` and
  `digline-bedrock`, and each pair carried the same serial and the same etag.
  For `digline` that was serial 41829479, the one after the upload.

  **Elsewhere.**
  - The seven example locks moved to 0.28.0 with `--upgrade-package digline`.
    Their diff was read, three lines per lock, and nothing else moved.
  - Nine reports were re-rendered in a chain from that commit, each naming the
    one before it, and the reachability check found all of them reachable.
    `classifier` (`-dirty`) and `prompt-first` (live) were left alone.
  - **Masked for keys and times, every re-rendered report reads exactly as it
    did on 0.27.0.** Against a control, two different reports differ by 21
    lines, so the masking does not erase what it compares.
  - `rag`'s `report` exits 1. It is the example of a regression, and the exit
    code gates like `compare`'s.
  - `release-followup`'s first run, at 08:29:44, said the registry had no
    0.28.0 image. It asked before `docker-publish` had pushed, which finished
    at 08:33:57.

  **The next tag must show** the pair for every pin again, the counts before
  the click, and the job summary looked at beside the button before the click,
  with what it showed.

- **v0.27.0 — the pair agreed for every pin in both builds, and the smoke
  build waited for the upload instead of racing it.** `publish`
  (`37029824468`) and `docker-publish` (`37029824521`) both passed on attempt
  1, `github-release` and the site jobs included. `tools/tag_names.py "digline
  0.27.0"` ran on #407's merge commit, `0128afb`, immediately before the tag.
  Its whole output was read: one package, named, exit 0, and the `uv` note
  about a `VIRTUAL_ENV` it ignored.

  **The reviewer gate.** `/approvals` reads `approved` by `alexpran` on `pypi`,
  and the environment reads `can_admins_bypass: false`. The run was seen
  waiting at 15:53:23, and the `pypi` job started at 15:54:01. The counts,
  read after the click from the finished jobs:
  - 12 `twine check` `PASSED` in the build, then 2 on `to-publish/`;
  - TestPyPI's selection, and PyPI's, 2 `publish` and 10 `skip`. The two are
    `digline` 0.27.0, wheel and sdist. The ten are the five other packages,
    each already on the index;
  - `imported 6`, and the quickstart's 3 calls.

  Uploads landed at 15:54:23.1 and 15:54:24.6. The version endpoint answered
  200 and its control, `/pypi/digline/9.9.9/json`, answered 404.

  **The index race, both builds.**
  - **The smoke build started at 15:51, before the click.** It saw `digline`
    0.27.0 absent from `/simple/` on every 30-second poll from 15:51:31 to
    15:54:32. It was served at 15:55:02, `after 240s`. That is the wait doing
    its job across the approval, not a race.
  - **The multi-arch build saw every pin served `after 1s`.** Its amd64 layers
    `#10` to `#13` were `CACHED`, and prove nothing new.
  - Both builds installed `digline-0.27.0`, `digline-anthropic-0.6.0`,
    `digline-bedrock-0.6.1` and `digline-openai-0.5.2`.
  - `0.27.0`, `0.27` and `latest` were pushed onto one digest,
    `sha256:c9ee72309c0bc4a8d4d0508dd7f6bec66ca2067d07a68f16cbdb2cc9e5839623`.
    That was read from the push log, because the session's token cannot list
    the package.

  **Step 6, the capture: it ran, the pair was present for every pin, and it
  had nothing to explain.** In both builds, `side=wait` and `side=pip` were
  logged for `digline`, `digline-anthropic`, `digline-openai` and
  `digline-bedrock`, and each pair carried the same serial and the same etag.
  For `digline` that was serial 41738883, the one after the upload.

  **Elsewhere.**
  - The seven example locks moved to 0.27.0 with `--upgrade-package digline`.
    Their diff was read, three lines per lock, and nothing else moved.
  - Nine reports were re-rendered in a chain from that commit, each naming the
    one before it, and the reachability check found all of them reachable.
    `classifier` (`-dirty`) and `prompt-first` (live) were left alone.
  - **Masked for keys and times, every re-rendered report reads exactly as it
    did on 0.26.0.** Against a control, two different reports differ by 201
    lines, so the masking does not erase what it compares.
  - `rag`'s `report` exits 1. It is the example of a regression, and the exit
    code gates like `compare`'s.
  - `release-followup`'s first run, at 15:55:12, said the registry had no
    0.27.0 image. It asked before `docker-publish` had pushed, around 15:58.

  **The next tag must show** the pair for every pin again, the counts after
  the click, and the reports' text against the release before it.

- **digline-bedrock-v0.6.1 — a security patch, one package, and the gate
  read before the click.** It shipped the fix for F-1 of the delta-pass over
  0.6.0, the same day 0.6.0 was published. `publish` (`37021061817`) passed on
  attempt 1. `github-release` and the site jobs were skipped, as on any plugin
  tag, and `docker-publish` did not run.
  - **`tag_names.py "digline-bedrock 0.6.1"`** ran on #403's merge commit,
    `9c5be9d`, immediately before the tag. Its whole output was read: one
    package, named, and the `uv` note about a `VIRTUAL_ENV` it ignored. The
    first read sent stdout and the exit code to `/dev/null` together, so the
    code was read again on its own: 0.
  - **The reviewer gate.** `/approvals` reads `approved` by `alexpran` on
    `pypi`. The run was seen waiting at 14:39:17, and the `pypi` job started at
    14:40:29. **This time the counts were read and reported before the click**,
    from the jobs that had finished:
    - 12 `twine check` `PASSED` in the build;
    - TestPyPI's selection, 2 `publish` and 10 `skip`. The two are the wheel
      and sdist of `digline-bedrock` 0.6.1;
    - `imported 6`, and the quickstart's 3 calls;
    - the version endpoint answering 404.

    PyPI's own selection, read afterwards, was the same 2 and 10.
  - **On PyPI:** uploads at 14:40:49.2 and 14:40:50.6. The version endpoint
    answered 200 and its control, `/pypi/digline-bedrock/9.9.9/json`, answered
    404.
  - **Steps 3, 5 and 6 had nothing to do.** No example pins `digline-bedrock`,
    and no report names it. With no image build, the capture was never asked.
  - **The advisory:** GHSA-j589-v38m-4pwh, low, drafted by the session and
    published by Alessandro with a CVE requested. It is the first of the nine
    published advisories whose CVE was asked for at publication (see
    `SECURITY.md`).

- **digline-bedrock-v0.6.0 — the first tag to publish two plugins, and it
  published both.** One tag carried `digline-bedrock` 0.6.0 and
  `digline-anthropic` 0.6.0, because both versions moved in #395 and a tag
  publishes every workspace package the index lacks. `publish`
  (`37012587825`) passed on attempt 1. `github-release` and the two site jobs
  were skipped, as on any plugin tag.

  **`tag_names.py`, both directions.** On #395's tree, the message naming
  `digline-anthropic 0.6.0` alone exited 1 with *"this run will publish 2
  package(s)"*. That is what ruled one tag rather than two. On #397's merge
  commit, `b589136`, immediately before the tag, the message
  `digline-bedrock 0.6.0, digline-anthropic 0.6.0` printed *"this run will
  publish 2 package(s): digline-anthropic 0.6.0, digline-bedrock 0.6.0"* and
  *"the message names every one of them"*, and exited 0. Its whole output
  was read, not only the code: the one other line was `uv`'s warning about a
  `VIRTUAL_ENV` it ignored.

  **The reviewer gate.** `/approvals` reads `approved` by `alexpran` on `pypi`,
  and the environment reads `can_admins_bypass: false`. The TestPyPI job
  finished at 13:25:50, and the `pypi` job started at 13:39:15. Before the
  click, the session reported the jobs' states and that PyPI served neither
  0.6.0. The counts, read afterwards from the finished jobs:
  - 12 `twine check` `PASSED` in the build, then 4 on `to-publish/`;
  - TestPyPI's selection, and PyPI's, 4 `publish` and 8 `skip`. The four are
    the two plugins, wheel and sdist. The eight are `digline` 0.26.0,
    `digline-mcp` 0.4.3, `digline-openai` 0.5.2 and `pytest-digline` 0.2.1,
    each already on the index;
  - `imported 6`, and the quickstart's 3 calls.

  **Both on PyPI, and the project page said otherwise.** The four files were
  uploaded between 13:39:55.5 and 13:40:00.6. Read right after the run, the
  project JSON (`/pypi/<name>/json`) still named 0.5.4 and 0.5.1 as latest
  and listed no 0.6.0 file. The version JSON (`/pypi/<name>/0.6.0/json`)
  answered 200 with both files for each package, and the control,
  `/pypi/<name>/9.9.9/json`, answered 404. **Read the version endpoint, with a
  control that must fail.** The project endpoint lags, and on a check of what
  shipped, a lag looks the same as a package that did not.

  **Steps 2, 5 and 6 were not run, and none of them was skipped.**
  `docker-publish` triggers on `v*` only (its own comment says why), so no
  image was built. There was no `served` line to read, no digest to compare,
  and no `index-capture` pair: the capture was *never asked*, which is not the
  same as agreeing. The Dockerfile's pins already name both 0.6.0s, and the
  image takes them at the next workspace release. No committed `report.html`
  names a plugin's version, so nothing in step 5 moved.

  **Elsewhere.** The three example locks that pin `digline-anthropic` moved
  from 0.5.4 to 0.6.0, and their hashes match the release's attestations.
  **`examples/langchain`'s first `uv lock -q --upgrade-package
  digline-anthropic` exited 0 and moved nothing**, minutes after the upload;
  the second moved it. A quiet lock is not a moved lock: read the diff.

  **The next plugin-only tag must show** the version endpoint read with its
  control, and every lock's diff, not its exit code.

- **v0.26.0 — the pair agreed for every pin, the signatures' wait was
  answered on its first read, and the counts reached the approver after the
  click, now by rule.** `publish` (`36991389633`) and `docker-publish`
  (`36991389648`) both passed on attempt 1, `github-release` included.
  `tools/tag_names.py "digline 0.26.0, digline-mcp 0.4.3"` ran before the tag:
  two packages, both named. The control naming the core alone exited 1.

  **The reviewer gate.** `/approvals` reads `approved` by `alexpran` on `pypi`,
  and the environment reads `can_admins_bypass: false`. The run was seen
  waiting at 09:45:46 and the `pypi` job started at 09:45:47. It is the third
  release in a row where the approval came before the counts could, and the
  order is now written the other way round (*After the tag*, the paragraph
  after *The approval is a person's click*). The counts, read afterwards from
  the finished jobs:
  - 12 files built and 12 `twine check` `PASSED`, then 4 more on
    `to-publish/`;
  - TestPyPI's selection 4 `publish` and 8 `skip`. The four are `digline`
    0.26.0 and `digline-mcp` 0.4.3, wheel and sdist; the eight are the four
    other packages, each *already on the index*;
  - `imported 6`, and the quickstart's 3 calls.

  **The signatures' wait was answered on its first read.** The four uploads
  answered `200 OK` between 09:46:09.6 and 09:46:12.9. The step ran from
  09:46:52.5 to 09:46:53.5, with no `waiting` and no `served` line. **So the
  first read fell about 40 seconds after the last upload, and was answered.**
  Four bundles, the first release to carry four because `digline-mcp` rode the
  tag, all `OK`. Eight files skipped, each with the tag that published it.
  - **Against the earlier tags:** served at ~40 (here and v0.24.1), ~36–48
    (v0.25.2), ~44–45 (v0.25.3), 58.6 (v0.25.0) and 59 (v0.24.0). Not served
    at 36 (v0.23.0) and 43 (v0.22.0), before the loop existed. v0.25.1 was
    absent until about 92 and served at about 102.

  **`/simple/` caught up in 10 seconds**, the sixth tag in a row at 10 or 11:
  one `waiting` line per new package, then `every version is served (after
  10s)`.

  **Inside the builds, the pair agreed for every pin.**
  - The smoke build and the multi-arch build each carry a `side=wait` and a
    `side=pip` line for all four pins, with the same `serial` and `etag` on
    both sides. For `digline` that is `41724613` and
    `pCDsC+sFtKRY7XzSWbbVMw`: the page with 0.26.0, where v0.25.3's pip read
    the one before it.
  - The runner's wait for the smoke took 180 seconds. It started at 09:43:21,
    before the upload, and saw the new serial at 09:46:21. The in-build waits
    said `after 0s` and `after 1s`.
  - pip's half printed 66 lines across the two builds.
  - Both builds installed `digline-0.26.0`, `digline-anthropic-0.5.4`,
    `digline-openai-0.5.2` and `digline-bedrock-0.5.1`.
  - The multi-arch amd64 layers `#10` to `#13` were `CACHED`.
  - The three tags resolve to one digest,
    `sha256:ac722635e63bff589d729546d261213de75d4fe0a4d823d3dde50c23d6ae0315`.
  - **Row one did not recur.** v0.25.3's divergence stays one reading, and
    nothing makes it a pattern yet.

  **Elsewhere.** The seven example locks moved to 0.26.0 with
  `--upgrade-package digline` (#383). The three that pin `digline-anthropic`
  moved it from 0.5.3 to 0.5.4, which its own tag published that morning and
  which no lock had picked up.

  **The next tag must show** the pair for every pin again, and the counts
  after the click.

- **v0.25.3 — the capture caught its first divergence: inside the smoke
  build, the wait saw the new page and pip, 1.4 seconds later, the old one.
  Row one of the table: per-server luck, confirmed.** `publish`
  (`36866404637`) passed on attempt 1, `github-release` included.
  `docker-publish` (`36866404652`) failed on attempt 1 and passed on attempt 2.
  `tools/tag_names.py "digline 0.25.3"` ran before the tag: one package, named.

  **The reviewer gate, and why the counts before the click did not work.**
  `/approvals` reads `approved` by `alexpran` on `pypi`, and the environment
  reads `can_admins_bypass: false`. The session polled `pending_deployments`
  every 3 seconds this time, and saw the run waiting at 13:10:03. The `pypi` job
  started at 13:10:07. **So the window between the wait and the click was about
  4 seconds**, and the counts, read job by job from the finished jobs' logs,
  reached the approver after the click. It is the second time today: on
  v0.25.2 the approval fell in an 11-second window that a 20-second poll never
  saw. **Counts read out before the approval are not workable while the
  approver clicks as soon as the gate shows.** A shorter poll does not fix that,
  because the reading takes longer than the click. Nothing is ruled. The counts
  were right, and they are recorded below for the record:
  - 12 files built and 12 `twine check` `PASSED`;
  - TestPyPI's selection 2 `publish` and 10 `skip`, the five plugins' files
    each *already on the index*;
  - `imported 6`, and the quickstart's 3 calls.

  **The signatures' wait was answered on its first read again.** The uploads
  answered `200 OK` at 13:10:30.2 (wheel) and 13:10:32.5 (sdist). The step ran
  from 13:11:16.255 to 13:11:17.165, under a second for every read. No
  `waiting` and no `served` line, and `release_bundles.py` prints `served` only
  from the second read on. **So the first read fell about 44 to 45 seconds after
  the last upload, and was answered.** Two bundles, both `OK`, and ten files
  skipped with the tag that published each.
  - **Against the earlier tags:** not served at 36 s (v0.23.0) and 43 s
    (v0.22.0), before the loop existed. Served at 40 (v0.24.1), ~36–48
    (v0.25.2), ~44–45 (here), 58.6 (v0.25.0) and 59 (v0.24.0). v0.25.1 was
    absent until about 92 s and served at about 102.
  - **What that sample says:** the first read lands where the job's start puts
    it, 36 to 60 seconds after the upload. The page becomes available inside the
    same band, before or after the read. One more answered first read says
    nothing about v0.25.1's tail.

  **`/simple/` caught up in 11 seconds**, the fifth tag in a row at 10 or 11:
  one `waiting` line, then `every version is served (after 11s)`.

  **`docker-publish`, attempt 1: the divergence, in two lines.** The runner's
  wait printed `served digline==0.25.3 (after 210s)`. Then, inside the smoke
  build (`#9`), in one `RUN`:

      index-capture side=wait name=digline t=2026-10-01T13:11:29.1Z took=0.019s
        status=200 variant=json serial=41686473 etag=YEWhj7TmO1LShn6KMPfBdw
        age=- cache=MISS,HIT,HIT
        via=cache-iad-khef600031-IAD,cache-iad-khef600031-IAD,cache-iad-khef600079-IAD,cache-pao-kpao1770024-PAO
        versions=50 asked=0.25.3 served=yes
      index-capture side=pip  name=digline t=2026-10-01T13:11:30.5Z took=0.003s
        status=200 variant=json serial=41680881 etag=vDSQkATL4LOEwdCtRe4xCA
        age=- cache=MISS,HIT,HIT
        via=cache-iad-khef600020-IAD,cache-iad-khef600020-IAD,cache-iad-khef600079-IAD,cache-sjc10071-SJC
        versions=- asked=- served=-

  (One line each; wrapped here to fit.) pip then failed with *No matching
  distribution found for digline==0.25.3*.
  - **Read against the table:** the `via` chains differ at their first two
    hops, `khef600031` against `khef600020`. The `serial` and the `etag` differ
    too, and pip's serial is the **older** one: 41680881 is the page from before
    0.25.3, the serial the v0.25.2 builds read.
  - **That is row one: per-server luck, confirmed.** Two servers, and pip's held
    the older object.
  - **The first divergence the capture has recorded.** v0.15.0 and v0.20.1
    failed the same way before it existed. The paragraphs below record
    agreement for v0.25.0, v0.25.1 and v0.25.2. The tags between its building
    and v0.25.0 were not read for this paragraph.
  - **What the reading resolves to is the re-run** this file gives for this case
    (`gh run rerun 36866404652 --failed`).

  **Attempt 2 agreed everywhere.** Both builds (`#9` and `#15`) carry a
  `side=wait` and a `side=pip` line for all four pins, with the same `serial` and
  `etag` on both sides. For `digline` that is `41686473`. The runner's wait and
  both in-build waits said `after 0s`. Both builds installed `digline-0.25.3`,
  `digline-anthropic-0.5.3`, `digline-openai-0.5.2` and `digline-bedrock-0.5.1`.
  The multi-arch amd64 layers `#10` to `#13` were `CACHED`. The three tags
  resolve to one digest,
  `sha256:439b590f1e632375555a0d036c5565f8e24b873a302331d25b56b73649f9e43e`.

  **Elsewhere.** All seven example locks moved to 0.25.3 on the first pass, with
  `--upgrade-package digline` (#342). The versions were read back from the
  seven files.

  **The next tag must show** the pair for every pin again. **And whether row one
  recurs:** one divergence is a reading, and a second is what would make it a
  pattern. What a pattern would oblige is not decided here.

- **v0.25.2 — the signatures' wait was answered on its first read, between
  about 36 and 48 seconds after the upload, and the pair agreed for every
  pin.** `publish` (`36849970929`) and `docker-publish` (`36849970903`) both
  passed on attempt 1, `github-release` included. `/approvals` reads
  `approved` by `alexpran` on `pypi`, and the environment reads
  `can_admins_bypass: false`. The approval came between TestPyPI finishing
  (10:36:39) and the `pypi` job starting (10:36:50): bounded by those two
  times, since `/approvals` carries none of its own. The session polling
  `pending_deployments` every 20 seconds again never saw it waiting, so the
  counts were read after it and not at the `[GATE]`. The three tags resolve
  to one digest,
  `sha256:b786eae8840a58d8e475bd690a1451cb7406bcbd380ed19c0b0f8afef4a85680`.

  **The signatures' wait, with its numbers.** Silent, and silent by design:
  `release_bundles.py` prints a `served` line only from the second read on, so
  no line means the first read was answered.
  - The uploads answered `200 OK` at 10:37:17 and 10:37:19. The `github-release`
    job started at 10:37:54 and printed `2 bundle(s)` at 10:38:05. So the
    first read fell between about 36 and 48 seconds after the upload. The
    window is bounded from the job's times, not measured by the script.
  - It made two bundles and skipped ten files, each named with the tag that
    published it. Both bundles verified `OK`.
  - **Against v0.25.1's tail:** that tag was still absent at about 92 seconds.
    This one was served at 48 or sooner. One more point for the distribution,
    and it says nothing about the tail.

  **`/simple/` caught up in 10 seconds**, the fourth tag in a row at 10 or 11:
  one `waiting` line, then `every version is served (after 10s)`.

  **Inside the builds, the pair agreed for every pin.**
  - The smoke build (`#9`) and the multi-arch build (`#15`) each carry one
    `side=wait` and one `side=pip` line for all four pins, with the same
    `serial` and `etag` on both sides. For `digline` that is `41680881` and
    `vDSQkATL4LOEwdCtRe4xCA`.
  - The runner's wait for the smoke took 210 seconds. It started at 10:34:38,
    before the `publish` run had built anything, so it waited for the whole
    road to PyPI: the build, TestPyPI, the approval and the upload. The
    in-build waits did not have to wait: `after 0s` in `#9`, and
    `after 0s` and `after 1s` in `#15`.
  - The last `via` hop differed within all eight pairs.
  - pip's half printed 33 lines in each build.
  - Both builds installed `digline-0.25.2`, `digline-anthropic-0.5.3`,
    `digline-openai-0.5.2` and `digline-bedrock-0.5.1`.
  - The multi-arch amd64 layers `#10` to `#13` were `CACHED`.

  The capture ran, the pair was present for every pin, and it had nothing to
  explain.

  **Elsewhere.** All seven example locks moved to 0.25.2 on the first pass,
  with `--upgrade-package digline`. The versions were read back from the seven
  files.

  **The next tag must show** the pair for every pin again, and the
  signatures' wait's reads with their times. A first read answered says only
  that the page can be served that early.

- **v0.25.1 — the signatures' wait fired against a real index for the first
  time. The JSON page answered 404 six times and was served on the seventh
  read, about 100 seconds after the upload: the longest lag measured.**
  `publish` and `docker-publish` both passed on attempt 1, `github-release`
  included. `/approvals` reads `approved` by `alexpran` on `pypi`, and the
  environment reads `can_admins_bypass: false`. The approval came in the 45
  seconds between TestPyPI finishing (16:34:07) and the `pypi` job starting
  (16:34:52). The session polling `pending_deployments` every 20 seconds never
  saw it waiting, so the counts were read after it and not at the `[GATE]`. The
  smoke's runner wait printed `every version is served (after 241s)`, and most
  of that was the approval. The three tags resolve to one digest,
  `sha256:e665ed0fca0402e7f22e59aa39944a4dc8f6e2cc9d533d0d55a6c773340e4f79`.

  **The signatures' wait, with its numbers.**
  - The upload finished at 16:35:10.2. `release_bundles.py` started at
    16:35:51.9, and its first read came about 42 seconds after the upload.
  - `/pypi/digline/0.25.1/json` answered 404 on reads 1 to 6, ten seconds
    apart. The sixth came about 92 seconds after the upload.
  - Read 7 printed `served … (after 60s, read 7)`, about 102 seconds after the
    upload. No `absent` and no `unread`.
  - It made two bundles and skipped ten files, each named with the tag that
    published it. Both bundles verified `OK`.
  - The log's lines all carry 16:36:54, because the output was flushed at the
    end. The times above come from the script's own `after 60s`, counted from
    its start.

  **The loop's first real firing.** It had run on four tags (v0.24.0, v0.24.1,
  v0.25.0 and now) and on the first three it never read a 404.
  `tests/test_release_bundles.py`'s offline control was the only evidence it
  held. This is the case it was written for: v0.21.0, v0.22.0 and v0.23.0
  refused on a single 404 and needed a re-run. This time the same absence
  was waited out, and the job went green on attempt 1.

  **The windows observed until now were an optimistic sample.** Each earlier
  tag measured one read and nothing after it:
  - not served at 36 seconds (v0.23.0) and 43 (v0.22.0);
  - served at 40 (v0.24.1), 58.6 (v0.25.0) and 59 (v0.24.0).

  Read together, they suggested the page catches up within about a minute.
  This tag shows it **still absent at about 92 seconds** and served only at
  about 102. So the lag has a longer tail than the sample showed, and an answer
  at 40 or 59 seconds said that the page can be served by then, not that it
  will be. `TIMEOUT` is 600 seconds in `publish.yml`, so the margin is still
  wide. Nothing here moves it.

  **`/simple/` again caught up first.** The `pypi` job's wait printed one
  `waiting` line and then `every version is served (after 10s)`. That is the
  third tag in a row at 10 or 11 seconds, while the JSON page took ten times
  as long.

  **Inside the builds, the pair agreed for every pin.**
  - The smoke build (`#9`, amd64) and the multi-arch build (`#15`, arm64) each
    carry a `side=wait` and a `side=pip` line for all four pins, with the same
    `serial` and `etag` on both sides. For `digline` that is `41648520` and
    `wNf5UEB+Z7hNU00keaKFHw`.
  - The in-build waits did not have to wait: `after 0s` in `#9`, and `after 0s`
    and `after 1s` in `#15`. The smoke build started after the runner wait, by
    which time the new serial was everywhere it read.
  - The last `via` hop differed within every pair in `#9`, and within three of
    four in `#15`. For `digline-anthropic` in `#15`, both sides reached the same
    server (`cache-phx1710110-PHX`): one server, one object.
  - pip's half printed 33 lines in each build.
  - Both builds installed `digline-0.25.1`, `digline-anthropic-0.5.3`,
    `digline-openai-0.5.2` and `digline-bedrock-0.5.1`.
  - The multi-arch amd64 layers `#10` to `#13` were `CACHED`.

  The capture ran, the pair was present for every pin, and it had nothing to
  explain.

  **Elsewhere.** All seven example locks moved to 0.25.1 on the first pass,
  with `--refresh-package digline` used from the start after `classifier`'s
  cached page on v0.25.0. The versions were read back from the seven files.

  **The next tag must show** the pair for every pin again, and the
  signatures' wait's reads with their times. Whether it waits again, and for
  how long, is what turns one firing into a distribution.

- **v0.25.0 — the pair agreed for every pin, and the signatures' wait did not
  have to wait: its first read came 58.6 seconds after the upload, later than
  any read that has met a 404.** `publish` and `docker-publish` both passed on
  attempt 1. `/approvals` reads `approved` by `alexpran` on `pypi`, and the
  environment reads `can_admins_bypass: false`. The approval came before the
  smoke's 30-minute deadline. The smoke's runner wait printed
  `every version is served (after 211s)`, and most of that was the approval.
  The three tags resolve to one digest,
  `sha256:0fcf3c1260a73b1734416056d907a07068e702383c51984ca05473d0461f035f`.

  **Inside the builds, the pair agreed for every pin.**
  - The smoke build (`#9`, amd64) and the multi-arch build (`#15`, arm64) each
    carry a `side=wait` and a `side=pip` line for all four pins, with the same
    `serial` and `etag` on both sides. For `digline` that is `41642074` and
    `DSUdlMpHqLvbdKqlblDOiw`.
  - **In `#9` the in-build wait had to wait**, as it did on v0.23.0, v0.22.0
    and v0.21.1, and did not on v0.24.1 (v0.24.0's entry does not say). Its
    first read, at 14:04:19.5, saw serial `41633880` and 46
    versions, none at 0.25.0. That was the same object the runner wait had read
    before the upload. It printed one `waiting` line, and at 14:04:34.8 it read
    `41642074` and printed `served digline==0.25.0 (after 15s)`. pip's read at
    14:04:35.6 got that same object. The build's first read came 60 seconds
    after the upload finished and still saw the old object.
  - The last `via` hop differed within every pair in both builds, which is row
    three of the table.
  - pip's half printed 33 lines in each build.
  - Both builds installed `digline-0.25.0`, `digline-anthropic-0.5.3`,
    `digline-openai-0.5.2` and `digline-bedrock-0.5.1`.
  - The multi-arch amd64 layers `#10` to `#13` were `CACHED`.
  - The multi-arch in-build wait printed `after 0s` and `after 1s`.

  The capture ran, the pair was present for every pin, and it had nothing to
  explain.

  **The signatures' wait: no `waiting` line, no `served … (after Ns, read N)`,
  and neither `absent` nor `unread`.** The step started at 14:04:17.9 and its
  output ends at 14:04:19.4. The script prints no line per read, so the number
  of reads is derived from what it had to read, not counted: six JSON pages,
  twelve attestations and the two files at 0.25.0, the same 20 as on v0.24.1.
  The result was two bundles, and ten files skipped, each named with the tag
  that published it.

  **What 58.6 seconds says, and what it does not.** The upload finished at
  14:03:19.3 and the script's first read came at 14:04:17.9. The JSON page has
  404'd at 36 seconds (v0.23.0) and 43 (v0.22.0), and answered at 40 (v0.24.1)
  and 59 (v0.24.0). This read came as late as v0.24.0's, so an answer here
  says nothing new about the lag.
  - The loop has still not met a 404 on a real index. Four tags have now run
    it.
  - Only `tests/test_release_bundles.py`'s offline control has shown it
    holding.

  **`/simple/` again caught up first.** The `pypi` job's wait printed one
  `waiting` line and then `every version is served (after 10s)`, as on v0.23.0
  and v0.24.1.

  **Elsewhere.** `uv lock --upgrade-package digline` moved six of the seven
  example locks to 0.25.0 on the first pass. `classifier`'s stayed at 0.24.1
  and moved on a second pass with `--refresh-package digline`: a cached index
  page, and the first time one has held back a lock here. The versions were
  read back from the seven files.

  **The next tag must show** the pair for every pin again, and whether the
  signatures' wait has to wait. A `waiting` line from it, and what it read
  next, is still the first observation of the loop against a real index.

- **v0.24.1 — the pair agreed again, and the signatures' wait again did not
  have to wait, this time 40 seconds after the upload, inside the window where
  the JSON page had 404'd before.** `publish` and `docker-publish` both passed
  on attempt 1. `/approvals` reads `approved` by `alexpran` on `pypi`. The
  approval came before the smoke's 30-minute deadline. The smoke's runner wait
  printed `every version is served (after 270s)`, and most of that was the
  approval. The three tags resolve to one digest,
  `sha256:1615f7eb3ff3794d7c88df16b4be443cac06bbe32618caa8eb6b60c7b84a9a0d`.

  **Inside the builds, the pair agreed for every pin.**
  - The smoke build (`#9`, amd64) and the multi-arch build (`#15`, arm64) each
    carry a `side=wait` and a `side=pip` line for all four pins, with the same
    `serial` and `etag` on both sides. For `digline` that is `41633880` and
    `7AICkafxLz3xcRSW/vohfg`.
  - In `#9` the last `via` hop differed within each pair, which is row three
    of the table. In `#15` it was the same server on both sides: one server,
    one object.
  - pip's half printed 33 lines in each build.
  - Both builds installed `digline-0.24.1`, `digline-anthropic-0.5.3`,
    `digline-openai-0.5.2` and `digline-bedrock-0.5.1`.
  - The multi-arch amd64 layers `#10` to `#13` were `CACHED`.
  - The in-build waits printed `after 0s` and `after 1s`.

  The capture ran, the pair was present for every pin, and it had nothing to
  explain.

  **The signatures' wait: 20 reads, none repeated, no third word.** The script
  made 20 reads in a second and a half, from 10:01:25.0 to 10:01:26.5:
  - six JSON pages;
  - twelve attestations;
  - the two files at 0.24.1.

  Each one answered on its first read. There is no `waiting` line and no
  `served … (after Ns, read N)`, and neither `absent` nor `unread` fired. The
  result was two bundles, and ten files skipped, each named with the tag that
  published it.

  **What 40 seconds says, and what it does not.** The upload finished at
  10:00:45.1, and the script's first read came 40 seconds later. That is
  between v0.23.0's 36 and v0.22.0's 43, where the JSON page 404'd. This
  time it answered. So the JSON page's lag behind the upload varies: at 40
  seconds it has been served and it has not.
  - It still proves nothing about the loop: no read met a 404, so the loop has
    not yet run against a real index.
  - Only `tests/test_release_bundles.py`'s offline control has shown it
    holding.

  **The two endpoints are not in step, and that is why only one consumer ever
  failed.** On this tag:
  - the `pypi` job's wait, which asks `/simple/`, printed one `waiting` line at
    10:00:55 and then `every version is served (after 11s)`;
  - on v0.23.0, `/simple/` answered after 10 s.

  The JSON page, asked by `release_bundles.py`, has lagged further behind:
  - not served at 36 s (v0.23.0) and at 43 s (v0.22.0);
  - served at 40 s (v0.24.1) and at 59 s (v0.24.0).

  The `pypi` job's wait has never failed over this, because it asks the
  endpoint that catches up first. `github-release` asks the other one, and
  failed three times (v0.21.0, v0.22.0, v0.23.0) until it gained a wait of its
  own.

  **`listed` never warned.** The one `release-followup` run after the tag
  fired no `::warning`.

  **Elsewhere.** `uv lock --upgrade-package digline` moved all seven example
  locks to 0.24.1 on the first pass. The versions were read back from the
  seven files.

  **The next tag must show** the pair for every pin again. It must also show,
  once more, whether the signatures' wait has to wait. A `waiting` line from
  it, and what it read next, is still the first observation of the loop against
  a real index.

- **v0.24.0 — the pair agreed on both legs, and `release_bundles.py`'s wait
  ran for the first time and never had to wait, so this green does not prove
  it.** `publish` passed on attempt 1, `github-release` included. Its approval
  reads `approved` by `alexpran` on `pypi` from `/approvals`, not from the
  run's green. `docker-publish` needed an attempt 2, for the reason *Applying
  it* gives the smoke's 30-minute deadline: it waits on a person. Attempt 1's
  runner wait ran from 07:59:27 to 08:28:59 and failed with *`/simple/digline/`
  is served and lists 44 file version(s), none at 0.24.0*. The approval came
  after that, and the upload finished at 08:46:56. After
  `gh run rerun --failed`, the three tags resolve to one digest,
  `sha256:d0cb215ddab661ec326c7238b37fd6fde3dd74fd4a8014040054e30cdd622dfc`.

  **Runner level.** The `pypi` job printed `every version is served (after
  10s)` at 08:47:07. The smoke's own wait, on attempt 2, printed `after 0s`.

  **Inside the builds, the pair agreed for every pin.**
  - The smoke build (`#9`, amd64) and the multi-arch build (`#15`, arm64) each
    carry a `side=wait` and a `side=pip` line for all four pins. On both sides
    of each pair, `serial` and `etag` are the same. For `digline` that is
    `41631205` and `tJx93VHaOSEhmO9mY6IDgQ`.
  - The last hop of `via` differs within each pair: `kiad7000188` against
    `kiad7000023`, and `kiad7000153` against `kiad7000126`. That is row three
    of the table, the routine case.
  - pip's half printed 33 lines in each build.
  - Both builds printed `Successfully installed` with `digline-0.24.0`,
    `digline-anthropic-0.5.3`, `digline-openai-0.5.2` and
    `digline-bedrock-0.5.1`.
  - The multi-arch amd64 layers `#10` to `#13` were `CACHED` from the smoke
    build, so they proved nothing of their own.

  The capture ran, the pair was present for every pin, and it had nothing to
  explain.

  **The signatures' wait: 20 reads, none repeated, no third word.** The script
  made 20 reads in about two seconds, from 08:47:55.8 to 08:47:57.9:
  - six JSON pages, one per package in `dist/`;
  - twelve attestations, one per file;
  - the two files at 0.24.0, fetched to check their digests.

  Each one answered on its first read. The log has no `waiting` line, and no
  `served … (after Ns, read N)` line, which the script prints only for a read
  that took more than one. Neither `absent` nor `unread` fired, and there was
  no `::error`. The result was two bundles for `refs/tags/v0.24.0`, and ten
  files skipped, each named with the tag that published it.

  **But the green does not prove the wait.** The first read came 59 seconds
  after the upload finished. The JSON page 404'd at 43 seconds on v0.22.0 and
  at 36 on v0.23.0. This read came later than both, so the page was already
  served. The repair ran and had nothing to absorb. Only
  `tests/test_release_bundles.py`'s offline control has shown the loop
  holding against a lagging index.

  **`listed` never warned.** None of the four `release-followup` runs after
  the tag fired a `::warning`.

  **Elsewhere.** `uv lock --upgrade-package digline` moved all seven example
  locks to 0.24.0 on the first pass. The versions were read back from the seven
  files before committing.

  **The next tag must show** the pair for every pin again. It must also show,
  once more, whether `release_bundles.py`'s wait has to wait. A `waiting`
  line, and what it read next, is the first observation of the loop against a
  real index. A clean first read, like this one, says only when the script
  started.

- **v0.23.0 — the wait held on both legs again, and the JSON endpoint 404'd
  a second time, so `release_bundles.py` is now a consumer owed its own
  wait.** `docker-publish` passed on attempt 1. All three tags resolve to one
  digest,
  `sha256:9b8baabbd1344c71fc68ee6287940df02a890d85f903f68f55c0cab115f30db8`.
  `publish` needed an attempt 2, for the same reason as v0.22.0.

  **Runner level.** `every version is served (after 211s)`, and most of that
  was the approval: the wait started at 14:18:18 and the upload landed at
  14:20:50. It read `serial=41586071` (the serial v0.22.0 ended on) via
  `cache-iad-khef600052-IAD` seven times, the last at 14:21:18, 28 seconds
  after the upload. At 14:21:48 it read `41598687` via
  `cache-iad-khef600024-IAD`.

  **Inside the builds, the pair agreed on both legs.** In the smoke build (`#9`,
  amd64), `side=wait` and `side=pip` both read `41598687` via `khef600024`,
  and the wait printed `after 0s`. In the multi-arch build (`#15`, arm64), the
  wait read the stale `41586071` via `khef600052` at 14:24:10. That was three
  minutes and twenty seconds after the upload, the same lag v0.22.0 measured.
  At 14:24:26 it read `41598687` via `khef600024` (`served digline==0.23.0
  (after 16s)`), and only then did `pip` ask, on the same serial. Both legs
  printed `Successfully installed` with `digline-0.23.0`,
  `digline-anthropic-0.5.3`, `digline-openai-0.5.2` and
  `digline-bedrock-0.5.1`. The multi-arch amd64 layers `#10` to `#13` were
  `CACHED` from the smoke build, so they proved nothing of their own. The
  capture ran, and the pair was present for every pin. The stale server this
  time was `khef600052`, the fresh one on v0.22.0. That is the same reading
  v0.21.2 made: which server lags is luck.

  **The JSON endpoint, a second time.** `publish`'s `pypi` job printed
  `served digline==0.23.0 (after 10s)` on `/simple/` at 14:21:04. At 14:21:28,
  36 seconds after the upload and 24 after `/simple/` answered,
  `release_bundles.py` got a 404 from `/pypi/digline/0.23.0/json`: *digline
  0.23.0 is in dist/ and not on https://pypi.org*. The v0.22.0 entry said a
  second 404 would make this a consumer that needs its own wait rather than a
  one-off. It is that now. The change it names, with both halves (read more
  than once, and a third word for *could not be read*), is **owed and not
  made**. Until it is, `github-release` fails on attempt 1 as a matter of
  course, and the re-run is part of every release. *Made the same day, after
  this entry was written:* the script now waits for its own reads and keeps a
  third word (*Signatures on the GitHub release*, above). The next tag is the
  first to run it.
  - `gh run rerun --failed` attached both bundles on attempt 2.
  - Before the re-run, the attempt-1 approval had already been read and kept.
    `release-followup` run 36582483933 kept it, and #243 ticks the gate from
    that artifact.
  - Checked from outside the run: `sigstore verify github --ref
    refs/tags/v0.23.0` passed on the wheel and on the sdist, each downloaded
    from PyPI. With `--ref refs/tags/v0.22.0`, both were refused.

  **`listed` never warned.** None of the three `release-followup` runs after
  the tag printed a `::warning`, so no read needed a retry this time. That
  says nothing either way about whether the retry pays for itself.

  **Elsewhere.** `uv lock --upgrade-package digline` moved all seven example
  locks to 0.23.0 on the first pass, without `--refresh-package`. The versions
  were read back from the seven files before committing.

  **The next tag must show** the pair for every pin again. It must also show
  whether `github-release` still needs its re-run: yes, unless the owed wait
  lands first. And once more whether `listed`'s `::warning` lines ever fire.

- **v0.22.0 — the wait held on both legs, and the race reached an endpoint
  that nothing waits for.** `docker-publish` passed on attempt 1. All three
  tags resolve to one digest,
  `sha256:893ee00846b1405d212aa3435492d0e939d241f0641d4edefb1fd9a339347cf4`.
  `publish` needed an attempt 2, for the reason in the last paragraph.

  **Runner level.** `every version is served (after 240s)`, and the time is the
  approval's, not the index's: the wait started at 08:25:42 and the upload
  landed at 08:29:04. It read `serial=41552657` (the serial v0.21.2 ended on)
  via `cache-iad-khef600045-IAD` nine times, the last at 08:29:12, eight seconds
  after the upload. It read `41586071` via `cache-iad-khef600052-IAD` at
  08:29:42.

  **Inside the builds, the pair agreed on both legs.** In the smoke build (`#9`,
  amd64), `side=wait` and `side=pip` both read `41586071` via `khef600052`, and
  the wait printed `after 0s`. The multi-arch build (`#15`, arm64) is the one
  where the in-build wait earned its place. At 08:32:24, more than three
  minutes after the upload, it read the stale `41552657` via `khef600045` again.
  At 08:32:40 it read `41586071` via `khef600052` (`served digline==0.22.0
  (after 16s)`). Only then did `pip` ask, on the same serial. Both legs printed
  `Successfully installed` with `digline-0.22.0`, `digline-anthropic-0.5.3`,
  `digline-openai-0.5.2` and `digline-bedrock-0.5.1`. The multi-arch amd64
  layers `#10` to `#13` were `CACHED` from the smoke build, so they proved
  nothing of their own. The capture ran, and the pair was present for every
  pin.

  **The server, for the third release running, was a different one.** The
  stale answers came through `khef600045`, which was the *fresh* server on
  v0.21.2. That is the reading that entry predicted. Which server is behind is
  luck, and nothing is owed to PyPI.

  **The new surface: `/pypi/<name>/<version>/json`, which no wait covers.**
  `publish`'s `pypi` job waited on `/simple/`, and at 08:29:18 its wait printed
  `served digline==0.22.0 (after 11s)`. `github-release` runs after it
  (`needs: pypi`), and at 08:29:47 `.github/release_bundles.py` asked for
  `/pypi/digline/0.22.0/json` and got a 404: *digline 0.22.0 is in dist/ and
  not on https://pypi.org*. That is 43 seconds after the upload, and 29 seconds
  after `/simple/` answered on another runner. The two requests came from
  different runners, so this reading cannot say whether the gap was between the
  two endpoints or between two edges. What it does say is that the wait answers
  a question the next job does not ask:
  - `await_index.py` asks `/simple/`.
  - `release_bundles.py` asks `/pypi/…/json` and then `/integrity/…/provenance`.
  - Its `_get` makes one request, reads a 404 as an absence, and refuses on the
    spot.

  The remedy the index race settled on, a wait per consumer that asks the
  question `pip` asks, was never applied to this consumer. `gh run rerun
  --failed` attached both bundles on attempt 2. They were verified afterwards
  from outside the run: `sigstore verify github --ref refs/tags/v0.22.0` passed
  on each against the file PyPI serves, and the same bundle with `--ref
  refs/tags/v0.21.2` was refused as the control. The attempt-1 approval was
  read before the re-run (`approved`, environment `pypi`), because the
  approvals endpoint forgets it afterwards.

  **The same family, one floor up: a GitHub listing, read once.** At 09:20,
  `release-followup` run `36548467393` asked `gh run list
  --workflow=publish.yml --branch v0.22.0 --limit 1` and got nothing, although
  the run had existed since 08:25. Four runs either side of it (08:51, 09:01,
  09:12, 09:29) found it. The script wrote `[]` for the approvals, and the
  check said *"records no approved: either the gate did not hold"*, about a
  gate that had held and whose approval `release-followup` had already read
  and kept (artifact `11020349819`, 08:30). #215 said so from 09:20 to 09:29.
  The run list was not the only read of that kind in the step: the approvals
  endpoint (`|| echo "[]"`) and the artifact list (`|| true`) turned a failure
  into an empty answer the same way, and had not yet been caught doing it.

  **So three instances in one morning, and one shape: an absence of an
  answer read as an answer.** The 404 on `/pypi/…/json`, the empty run list,
  and the artifact list that could have. The remedy has two halves, and the
  second is the one that was missing everywhere:
  - **read more than once** before believing an empty listing;
  - **keep a third word.** Beside *yes* and *no* there has to be *could not be
    read*, and a check that meets it says *not judged* instead of either.

  `release-followup` now has both. Each of its three reads goes through
  `listed`, which asks up to four times, five seconds apart. A read that never
  answers writes `"unread"`, which `approvals_finding` reports as *not
  judged*, and a run whose only open findings are unread leaves the release's
  issue as it found it. It still goes red for whoever is watching.
  The open-issue listing in the same workflow had the defect too: a failed
  `gh issue list` was an error, but an empty one was believed on one read, and
  in front of `gh issue create` that opens a duplicate of the issue the listing
  failed to show. Simulated with a stub `gh` whose listing shows the issue on
  the third read, the step as it stood created a second issue. It now stops on
  a failed listing, and lists again up to three more times before opening
  anything. **`release_bundles.py` has neither half yet**: it makes one
  request, takes a 404 as an absence, and refuses on the spot. It is left for
  a change of its own, which needs both halves, not only the retry.

  **Elsewhere, and this one was not the index.** The first
  `uv lock --upgrade-package digline` pass left `classifier` at 0.21.2 while the
  other five moved. That pass ran **without** `--refresh-package digline`,
  which the v0.21.2 entry below names. With the flag, `classifier` moved at
  once, which points at uv's local cache rather than at the index; the order
  was not re-run to prove it. The versions were read back from all six files
  before committing.

  **The next tag must show** the pair for every pin again, and whether
  `github-release` meets the JSON endpoint behind `/simple/` a second time. A
  second 404 there would make it a consumer that needs its own wait, not a
  one-off. It must also show whether `listed`'s `::warning` lines ever fire.
  If they fire and a later read answers, the retry is paying for itself. If
  they fire and every read stays empty, *not judged* is the true reading, and
  somebody should look at why.

- **v0.21.2 — the divergence appeared again, the wait held again, and the
  second observation falsifies the per-server hypothesis rather than
  confirming it.** `publish` and `docker-publish` both passed on attempt 1.
  All three tags resolve to one digest,
  `sha256:6057342d7be85e4796c7aad94debfbb0ff745f9742dc8e65ed9de043d1091554`.

  **Runner level.** `every version is served (after 10s)` — not the five
  minutes of the last two releases, because the `pypi` approval came before
  the wait rather than during it. `digline` read `serial=41552657` via
  `cache-iad-khef600045-IAD`, `digline-mcp` `41552658` via
  `cache-iad-kcgs7200132-IAD`, both `served=yes`.

  **Inside the smoke build (`#9`, amd64) the index was older, and stayed
  older for 211 seconds.** The wait read `41515308` — the serial v0.21.1
  ended on — **seven times**, every one of them via
  `cache-iad-khef600044-IAD`, each saying `/simple/digline/ is served and
  lists 41 file version(s), none at 0.21.2`. It then read `41552657` via
  `cache-iad-khef600045-IAD` (`served digline==0.21.2 (after 211s)`), and only
  then did `pip` ask: `side=pip … serial=41552657`, same first hop, followed
  by `Successfully installed … digline-0.21.2 …` (`#9 9.729`). **The pair
  agreed because the wait refused to hand `pip` the stale answer**, for the
  second release running. The other three pins (`digline-anthropic`,
  `digline-openai`, `digline-bedrock`) paired on one serial each, and the
  multi-arch build (`#15`, arm64) read `41552657` on both sides.

  **The falsification, and it is the point of this entry.** v0.21.1 left the
  hypothesis that one cache server lags: there, `khef600057` served the stale
  serial and `khef600044` the fresh one, and the entry asked whether a second
  observation would name the same server. It did not. Here the stale server
  **is `khef600044`** — the one that was fresh last time — and the fresh one
  is `khef600045`. So what is stable is not *which* server is behind but
  *that* one of them can be: which server answers is luck, and a server fresh
  for one release is not fresh for the next. **No sentence to PyPI is owed**,
  and the two-observation question that entry opened is closed. What remains
  worth watching is only whether the wait keeps holding.

  **Elsewhere.** The example locks did **not** meet the race this time:
  `uv lock --upgrade-package digline --refresh-package digline` took all six
  to 0.21.2 on the first pass, where v0.21.1 needed a second run. The
  versions were still read back out of the six files before committing, which
  is the step that does not depend on which way the race went.

  **The next tag must show** the pair for every pin again. The `via=` first
  hop is still the line to read on a stale serial, but no longer to identify
  a culprit — only to confirm that it keeps moving. A stale serial arriving
  through the *same* server three releases running would reopen what this
  entry closed.

- **v0.21.1 — the capture caught the divergence, the in-build wait absorbed
  it, and the lines name the cache server.** This is the first release where
  the capture recorded the thing it was built to explain. `docker-publish`
  passed on attempt 1. All three tags resolve to one digest,
  `sha256:a3c4f1649abffc2ae9476c566b5d8ce92ef789c97aec64f0137fb113d90ad2a5`.

  **Runner level.** The wait read `serial=41512032` until `12:31:59.3`, then
  `41515308` at `12:32:29.4` (`every version is served (after 301s)`). As on
  0.21.0, those seconds were the `pypi` approval, not the index.

  **Inside the smoke build (`#9`, amd64), fifteen seconds later, the index was
  older again.** The in-build wait read `serial=41512032` at `12:32:44.7`
  (`waiting digline==0.21.1 — … none at 0.21.1`). It waited, read `41515308` at
  `12:32:59.9` (`served digline==0.21.1 (after 15s)`), and only then did `pip`
  ask: `side=pip … serial=41515308` at `12:33:00.9`, followed by `#9 22.83
  Successfully installed … digline-0.21.1 …`. **The pair agreed because the
  wait refused to hand `pip` the stale answer.** On v0.15.0 and v0.20.1 the
  wait said *served* and `pip` got the older list. Here the older list reached
  the wait first, and the wait held.

  **Per-server luck, observed rather than inferred.** Every reading at
  `41512032`, from the runner and from inside the build, came through the
  first hop `cache-iad-khef600057-IAD`. Every reading at `41515308` came
  through `cache-iad-khef600044-IAD`. Both are the `json` variant, so this is
  not the `Vary` defect #29 fixed: it is two cache servers of one variant, one
  refreshed and one not, and which one answers is luck. *The diagnostic,
  built* left that hypothesis standing after v0.20.1 with no way to decide it
  after the fact. These lines decide it for this release.

  **The multi-arch build (`#15`, arm64)** read `41515308` on both sides
  (`served … (after 0s)`, then `pip` at `12:35:19.5`), through `khef600044`,
  and installed at `#15 104.2`. The other three pins (`digline-anthropic`,
  `digline-openai`, `digline-bedrock`) paired on one serial each in both
  builds.

  **Elsewhere.** `publish`'s signatures job did not meet the race this time,
  and passed on attempt 1. **The example locks met it:** `uv lock
  --upgrade-package digline --refresh-package digline` left `classifier` at
  0.21.0 while five others took 0.21.1. A second run of the same command, once
  the simple index listed 0.21.1, fixed it, and the versions were read back out
  of all six locks before committing.

  **The next tag must show** the pair for every pin again. If a stale serial
  appears, the line to read is its `via=` first hop. One observation names a
  server; a second naming the same pattern would be worth a sentence to PyPI.

  *Answered by v0.21.2, above: the second observation named a **different**
  server as the stale one — `khef600044`, which is the one that was fresh
  here. No sentence to PyPI is owed. Read this entry as the observation it
  was, not as a standing suspicion.*

- **v0.21.0 — the capture ran, the pair was present for every pin, and it had
  nothing to explain.** The first release with *The diagnostic, built* in the
  image. `docker-publish` passed on attempt 1, and all three tags resolve to
  one digest, `sha256:c134a22330c3e9b8aef33b367440a98fc94496ff084a5d1b8a29ff3f579e7b49`.

  **The pairs.** In the smoke build (amd64, `#9`) and in the multi-arch build
  (arm64, `#15`), each of the four pins — `digline`, `digline-anthropic`,
  `digline-openai`, `digline-bedrock` — has a `side=wait` and a `side=pip`
  line, and each pair carries one `X-PyPI-Last-Serial`. For the core that is
  `41512032` on both sides of both builds: `#9` asked at `10:12:42.1` and `pip`
  at `10:12:43.4`, `#15` at `10:14:50.1` and `10:15:08.2`. Each `RUN` then
  reached `Successfully installed … digline-0.21.0 …` (`#9 8.445`,
  `#15 133.3`). *Agreed*, and read, not assumed from a quiet log. The
  multi-arch leg's `#10`–`#13` are `CACHED`: its amd64 half reused the smoke
  build and proves nothing new, so `#15` is the build that counts.

  **The runner-level wait was waiting for the approval, not the index.** It
  read `serial=41442088` thirteen times from `10:05:57.8` to `10:11:58.5`, then
  `41512032` at `10:12:28.5` (`every version is served (after 391s)`). The
  `pypi` deployment was `waiting` from `10:08:13` to `10:10:32`, and its job
  finished at `10:12:01`. That wait was the upload arriving, not the index
  lagging behind it.

  **The race showed up somewhere else instead.** In `publish`, *GitHub Release,
  from the changelog* failed at `10:12:11.7`, ten seconds after the `pypi` job
  went green: `digline 0.21.0 is in dist/ and not on https://pypi.org: this
  runs after the upload`. It has the same shape as the image's race, but in a
  runner-level consumer with no wait of its own, and one runner's view does not
  prove another's. `gh run rerun --failed` made it green, with four bundles
  attached. **That re-run had a cost that nobody had written down**: it erased
  the approval record `release-followup` reads, because the endpoint answers
  for the run's latest attempt and attempt 2 had nothing to approve. The gate
  had held. `release-followup` run `36311781707` read attempt 1 at
  `10:12:39.68`: *the publish run records an approved*. **The deployment's
  states are no substitute for that record.** `testpypi` has no reviewer and
  runs the same `waiting → queued → in_progress → success`; its only
  difference is 0s of waiting against `pypi`'s 2m19s. The fix for that check
  is separate from this block.

  **The next tag must show** the pair again, present for every pin, and, if
  `pip` is ever handed an older serial than the wait read, the two lines that
  say so. The signatures step may want the index wait `docker-publish` already
  has. Not ruled: one instance is weather until it recurs.

- **v0.20.1 — the in-build divergence came back, after the same-question
  fix. So the diagnostic is owed before the next tag.** `docker-publish` failed
  on attempt 1 and passed on attempt 2 (`gh run rerun --failed`), which is the
  one red this file still answers with a re-run. It is written down here
  because of what it rules out.

  **Attempt 1, the smoke build.** The runner-level wait printed
  `waiting digline==0.20.1 — … none at 0.20.1` eight times, then `every version
  is served (after 241s)`. Inside the build, `#9 0.449 served digline==0.20.1
  (after 0s)`, and in the same `RUN`, a second later, `#9 1.447 ERROR: Could not
  find a version that satisfies the requirement digline==0.20.1`. The version
  list `pip` was handed **ended at 0.20.0**. That is v0.15.0's shape exactly, and
  it arrived **after** #29 made the wait ask pip's own question (the same
  `Accept`, the same `Accept-Encoding`, `max-age=0`). The variant is therefore
  ruled out, as *The diagnostic, built* says, and one
  hypothesis is left: **per-server luck**. The wait and `pip` reached different
  cache servers of the same variant, one refreshed and one not. The multi-arch
  job never ran on attempt 1: it needs the smoke build.

  **Attempt 2 — both pairs proven.** amd64 in `smoke`: `#9 0.381 served
  digline==0.20.1 (after 0s)`, `#9 1.520 Collecting digline==0.20.1`, `#9 8.844
  Successfully installed … digline-0.20.1 …` in one `RUN`, with the runner-level
  wait at `0s`. arm64 in the multi-arch build: `#15 4.954 served
  digline==0.20.1 (after 0s)`, `#15 23.21 Collecting digline==0.20.1`, `#15 131.0
  Successfully installed … digline-0.20.1 …`, `#15 DONE 137.4s`. The amd64
  layers are `CACHED` there, as on the two tags before.

  The three tags, `0.20.1`, `0.20` and `latest`, resolve to one digest:
  `sha256:cb8280e439517b8b3427e6c833c33af63bec83469b81a13346870d46cb8a6080`.

  The six locks moved to `digline 0.20.1`, read back one at a time, all on the
  first try.

  **The capture this asked for exists, since 2026-09-25** — see *The
  diagnostic, built*. It changes what a repetition of attempt 1 is worth: the
  two `index-capture` lines are in the log already, so the divergence can be
  read instead of re-run past.

  **What the next tag must show:** the same two-pair reading, an honest note on
  whether the race was live — and the capture's reading, which is now **step 6 of
  *After the tag*** rather than a thing to remember. The first time a `served` is
  again followed by a `pip` failure, that reading is the point of the tag and not
  a footnote to it: it is what turns per-server luck from the last hypothesis
  standing into a finding or a dead end. And on a tag where nothing goes wrong,
  step 6 still has to be written — that the capture ran, that the pair was there,
  and that it had nothing to explain. A silent log would otherwise be read later
  as agreement, when it is equally a capture that never ran.

- **v0.20.0 — both pairs proven, one in each job, and the runner-level wait
  equal to v0.19.2's to the second.** The fourth tag in a row where the
  runner-level wait absorbs the race and the in-build one reads `0s`.
  `docker-publish` succeeded on attempt 1.

  **The race, at the runner.** `smoke`'s wait printed `waiting digline==0.20.0 —
  /simple/digline/ is served and lists 37 file version(s), none at 0.20.0`
  eleven times, then `every version is served (after 330s)`. That is the same
  count and the same total as v0.19.2, and it is noted rather than read as a
  pattern: two points are not a trend. None of the three plugins the image
  carries moved this release. `digline-mcp` did move, and the image does not
  carry it.

  **amd64 — proven in `smoke`'s build, and CACHED in the multi-arch one.**
  `#9 0.325 served digline==0.20.0 (after 0s)`, then `#9 1.235 Collecting
  digline==0.20.0` and `#9 6.674 Successfully installed … digline-0.20.0 …` in
  one `RUN`. The multi-arch job's amd64 await layer reports `#10 CACHED`, so
  as on v0.19.2 the amd64 pair is in `smoke` and nowhere else.

  **arm64 — proven in the multi-arch build.** `#15 DONE 140.4s`, with
  `#15 5.072 served digline==0.20.0 (after 0s)` — and `after 1s` for the three
  plugins — then `#15 23.69 Collecting digline==0.20.0` and `#15 133.9
  Successfully installed … digline-0.20.0 …`, in one `RUN`.

  The three tags, `0.20.0`, `0.20` and `latest`, resolve to one digest:
  `sha256:f261c86e780e9b67b4abeef4402f91d348cf014e546280241899363df0de7bb9`.

  **The locks, read back one at a time this time too.** Regenerated about half
  an hour after `publish` went green, all six resolved `digline 0.20.0` on the
  first try. That is the opposite of v0.19.2's `classifier`, and it proves
  nothing about the edge: it is a later hour, not a fixed race. The rule from
  v0.19.2 stands — read every lock back.

  **What the next tag must show:** still the two-pair reading, and still whether
  a tag ever arrives where the runner-level wait clears at `0s` *and* the
  in-build one does not. Four tags have now not shown it.

- **v0.19.2 — both pairs proven, one in each job, and the longest runner-level
  wait yet.** Same reading as v0.19.1, and the third tag in a row where the
  runner-level wait absorbs the race and the in-build one reads `0s`.

  **The race, at the runner.** `smoke`'s wait printed `waiting digline==0.19.2 —
  /simple/digline/ is served and lists 36 file version(s), none at 0.19.2`
  eleven times, then `every version is served (after 330s)`. The three plugins
  read `after 0s` throughout: none of them moved this release, so the index had
  served them for days. 330s against v0.19.1's 210s and v0.17.1's 241s.

  **amd64 — proven in `smoke`'s build, and CACHED in the multi-arch one.**
  `#9 0.344 served digline==0.19.2 (after 0s)`, then `#9 1.322 Collecting
  digline==0.19.2` and `#9 7.221 Successfully installed … digline-0.19.2 …` in
  one `RUN`. The multi-arch job's amd64 layer reports `#12 CACHED`, so that job
  proves nothing about amd64 on its own — the pair is in `smoke`, and reading
  the multi-arch job alone would have found an arch with no evidence and no
  failure. Read the two arches apart, or this is invisible.

  **arm64 — proven in the multi-arch build.** `#15 DONE 142.8s`, with
  `#15 5.073 served digline==0.19.2 (after 0s)` — and `after 1s` for the three
  plugins — then `#15 23.53 Collecting digline==0.19.2` and `#15 136.3
  Successfully installed … digline-0.19.2 …`, in one `RUN`.

  The three tags, `0.19.2`, `0.19` and `latest`, resolve to one digest:
  `sha256:5ceab38344ec7e425241fedb86518a46414c26a60a79a284e9629dec299b1174`.

  **And one observation from outside CI, which the waits do not cover.**
  Regenerating the example locks immediately after `publish` went green,
  `examples/classifier` — alphabetically first — resolved `digline 0.19.1`
  while reporting success. The retry minutes later said `Updated digline
  v0.19.1 -> v0.19.2`. `uv lock` has no wait and asks a different edge than any
  runner; the only thing that caught it was reading the six locks back one at a
  time. **A lock that silently resolves the previous release is the index race
  arriving where nothing is waiting for it.**

  **What the next tag must show:** still the two-pair reading, and still whether
  a tag ever arrives where the runner-level wait clears at `0s` *and* the
  in-build one does not. Three tags have now not shown it.

- **v0.19.1 — both pairs proven, one in each job, and the race met at the runner
  and waited out.** `docker-publish` succeeded on attempt 1.

  - **amd64 — proven in `smoke`'s build.** `#9 0.341 served digline==0.19.1
    (after 0s)` beside the three plugins, then `#9 1.073 Collecting
    digline==0.19.1` and `#9 5.906 Successfully installed … digline-0.19.1
    digline-anthropic-0.5.3 digline-bedrock-0.5.1 digline-openai-0.5.2 …`. The
    same `RUN` (`#9`), with the install 0.7s after `served`.
  - **arm64 — proven in the multi-arch push.** `#15 [linux/arm64 stage-0 3/5]`
    printed `#15 5.061 served digline==0.19.1 (after 1s)`, then `#15 23.06
    Collecting digline==0.19.1` and `#15 133.0 Successfully installed …
    digline-0.19.1 …`, in one `RUN`.
  - **amd64 in the multi-arch push proved nothing, as it does every time.**
    `#11 [linux/amd64 stage-0 3/5]` is `CACHED`.

  The three tags, `0.19.1`, `0.19` and `latest`, resolve to one digest,
  `sha256:c1b65a63…6ee6`.

  **The race was met this time, and it is a fourth observation.** `smoke`'s
  runner-level wait printed `waiting digline==0.19.1 — /simple/digline/ is
  served and lists 35 file version(s), none at 0.19.1` seven times, then
  `served digline==0.19.1 (after 210s)`. The plugins were served at 0s. This is
  the shape of v0.17.1's 241s wait. The index had not caught up when the job
  started, the wait held the build, and the install inside the build found the
  version at 0s. The observations now number four: v0.15.0's failure, v0.15.1's
  live race, v0.17.1's 241s wait, and this 210s wait.

  **What the next tag must show:** the same two-pair reading across the two
  jobs, and an honest note on whether the race was live.

- **v0.19.1 — held after the go-ahead, and nothing had to be retracted.** A
  reconnaissance aimed at something else found two defects in the Claude Code
  plugin, which was already on `main`. Its hook fired in any repository and
  matched a phrase anywhere in the payload. Its description named the MCP
  server's absence of `promote` but not the hook. The plugin's marketplace pins
  the release tag rather than `main`, so nothing had to be retracted: `main`
  carried the defects and nobody could install them. They were fixed in #97,
  the release branch was rebased onto the fix, and every pre-tag check was run
  again on the rebased tree rather than carried forward from the one before it.

- **v0.19.0 — the pair proven on arm64 only, and the race absorbed rather than
  met.** `docker-publish` succeeded on attempt 1.

  - **amd64 — proved nothing, as predicted.** `#12 [linux/amd64 stage-0 3/5]` is
    `CACHED`. It is written here rather than omitted, because a leg that proves
    nothing and is not named reads afterwards as a leg that passed.
  - **arm64 — the pair, in one `RUN`.** `#15 [linux/arm64 stage-0 3/5]` printed
    `#15 18.32 Collecting digline==0.19.0` and `#15 99.85 Successfully installed
    … digline-0.19.0 digline-anthropic-0.5.3 digline-bedrock-0.5.1
    digline-openai-0.5.2 …`. So the 0.19.0 pin is proven on one architecture.

  **The race was absorbed, not met, and this is not a fourth observation.**
  `await_index` reported `served digline==0.19.0 (after 0s)`,
  `digline-anthropic==0.5.3 (after 0s)`, `digline-openai==0.5.2 (after 1s)` —
  no `waiting` line at all. The index was ahead of the build, so the fix was
  never exercised. **Three real observations stand** (v0.15.0's failure,
  v0.15.1's live race, v0.17.1's 241s wait) and a green that did not exercise
  the fix is not one of them. Counting it would grow the sample with a run that
  tested nothing, which is the shape this whole file exists to refuse.

- **v0.19.0 — stopped three times by its own ritual, by three different
  controls, none of them a test.** Worth the lines because a release that ships
  smoothly teaches nothing, and the three failures are of three distinct kinds.

  1. **The delta-pass found the feature inert.** `read_pinned` had no caller, so
     `Run.pinned` was empty in every run digline wrote and no comparison could
     exit 2 — behind **39 green tests**, each of which constructed the record
     directly and so could not see the gap between the suite and the driver.
  2. **The floor gate found two plugins that would have been broken** for anyone
     resolving against PyPI: both imported a name that arrived in 0.19.0 while
     declaring older floors. Unreachable by any test in this repository, because
     the failure is about versions that are *not* present.
  3. **The runbook caught a tag about to point at the wrong commit** — the
     feature merge, whose changelog still said `## 0.19.0 — unreleased`. The
     defect was not a forgotten rule: the wrong point looked like the right one.

  The common property is what makes them worth recording together: **none was
  reachable by a test**, and each needed a control that looks at something a
  test cannot — a wiring, a promise about absent versions, and a commit's place
  in a sequence.

- **The wait inside the build runs on the release path.** Seen on v0.15.0: both
  `docker-publish.yml` legs printed `served` under `#… the index at
  https://pypi.org must serve`.
- **The same-question fix is proven on the release path, on v0.15.1, in a live
  race.** It published first time: `docker-publish` succeeded on attempt 1, with
  no rerun, where v0.15.0 had needed one.

  The race was real rather than arranged. The runner-level wait sat on
  `digline==0.15.1` for **1471s** — the upload was behind the `pypi` reviewer
  gate — and cleared at 09:17:04, so the build started roughly fifteen seconds
  after the version first appeared on the index. That is the window v0.15.0 lost
  in.

  **The pair, per architecture, and one of them is not what it looks like:**

  - **amd64 — proven in `smoke`'s build.** `#9 0.403 served digline==0.15.1
    (after 0s)`, then `#9 1.515 Collecting digline==0.15.1` and `#9 8.948
    Successfully installed … digline-0.15.1 …`. Same `RUN` (`#9`), install 1.1s
    after `served`. This is the exact shape that failed on v0.15.0, where
    `served` at 0s was followed 1.2s later by *No matching distribution found*.
  - **arm64 — proven in the multi-arch push.** `#15 [linux/arm64 stage-0 3/5]`
    printed `served digline==0.15.1 (after 0s)` and installed in the same `RUN`,
    which the step's own command line shows is one `await_index.py … && pip
    install …`.
  - **amd64 in the multi-arch push proved nothing, and that is expected.**
    `#12 [linux/amd64 stage-0 3/5]` is `CACHED` — the layer was reused from
    `smoke`'s build on the same runner architecture. A cache hit is not a second
    observation, and reading the multi-arch job alone would have shown one pair
    and a silence. Both architectures are covered only because `smoke` runs the
    amd64 one first.

  So: two architectures, two independent pairs, across two jobs — not three
  pairs in the job the checklist points at. The next tag needs the same reading
  rather than a green, because a cache hit and a pass look identical from the
  summary.

- **v0.15.2, written back on 2026-09-18 from that tag's own logs.** Step 4 was
  not performed at the time — this block went from v0.15.1 to v0.15.3 — and the
  gap was found by the check that now asks. It is filled rather than left,
  because the evidence is still there and a release with no line here reads as a
  release nobody looked at.

  The same three parts, and the same verdict. `#9 [stage-0 3/5]` in `smoke`:
  `#9 0.415 every version is served (after 0s)`, then `#9 1.542 Collecting
  digline==0.15.2` and `#9 8.852 Successfully installed … digline-0.15.2 …` —
  one `RUN`, install 1.1s after `served`, which is **amd64** proven.
  `#11 [linux/amd64 stage-0 3/5]` in the multi-arch push is `CACHED` and proves
  nothing, exactly as the v0.15.1 paragraph predicts it will be every time.
  `#15 [linux/arm64 stage-0 3/5]`: `served` *(after 1s)*, `#15 20.48 Collecting`
  and `#15 107.1 Successfully installed`, which is **arm64** proven.

  **And the race was not live here either.** `after 0s` and `after 1s`: the
  index was already serving when the build asked, and the whole run took under
  four minutes from tag to release. So v0.15.1 remains the only tag on which the
  same-question fix has been observed under a real race — one observation, now
  twice unrepeated, which is the fact this list exists to keep visible rather
  than to let three greens obscure.

- **v0.15.3 read the same way, and the shape held — but the race was not
  live.** The reading is the one above, a second time and in the same three
  parts: `#9 [stage-0 3/5]` in `smoke` printed `every version is served (after
  0s)`, then `#9 1.596 Collecting digline==0.15.3` and `#9 8.750 Successfully
  installed … digline-0.15.3 …` — same `RUN`, install 1.2s after `served`, which
  is **amd64** proven. `#11 [linux/amd64 stage-0 3/5]` in the multi-arch push is
  `CACHED`, exactly as the paragraph above predicts, and proves nothing. `#15
  [linux/arm64 stage-0 3/5]` printed `served` *(after 1s)*, `#15 23.22
  Collecting` and `#15 132.9 Successfully installed`, which is **arm64** proven.
  Two architectures, two pairs, two jobs.

  **What this tag did not prove, said plainly.** `after 0s` and `after 1s` mean
  the index was already serving when the build asked: there was nothing to wait
  for. v0.15.1 sat on `digline==0.15.1` for 1471s behind the reviewer gate and
  cleared fifteen seconds before the build; v0.15.3's approval came quickly
  enough that the window never opened. So this tag proves the wait **costs
  nothing when the index is ahead of it**, and it does not re-prove the fix
  under a live race. One observation of the race remains one observation.

  What it did prove, in the other direction, is the 0.15.1 improvement to the
  *expected* red: the `image` job on PR #38 failed at `Wait for every pinned
  version to be served to this runner`, naming `digline==0.15.3` and the shape
  of the absence — `is served and lists 29 file version(s), none at 0.15.3` —
  so a reader could tell it from a typo'd pin without opening anything else.

  **What the next tag must show:** the same two-pair reading, and, if its
  approval is slow again, a `served` measured in hundreds of seconds rather
  than in one. A fast approval is not evidence that the race is gone; it is
  evidence that it did not happen this time.

- **v0.16.0 showed exactly what that paragraph asked for: the race, live, a
  second time.** The approval was slow — the runner-level wait sat on
  `digline==0.16.0` for **571s** behind the `pypi` reviewer gate, printing
  `waiting digline==0.16.0 — /simple/digline/ is served and lists 30 file
  version(s), none at 0.16.0` throughout, which is the legible absence 0.15.1
  bought — and then `served digline==0.16.0 (after 571s)`. The build started
  about sixteen seconds later.

  The same three parts, and the same verdict. **amd64 proven in `smoke`:**
  `#9 0.533 served digline==0.16.0 (after 0s)`, then `#9 1.689 Collecting
  digline==0.16.0` and `#9 8.633 Successfully installed … digline-0.16.0 …` —
  one `RUN`, install **1.2s** after `served`. That is the shape that failed on
  v0.15.0, where `served` at 0s was followed 1.2s later by *No matching
  distribution found*. **`#11 [linux/amd64 stage-0 3/5]` in the multi-arch push
  is `CACHED`**, as this list has predicted it will be every time, and proves
  nothing. **arm64 proven in the multi-arch push:** `#15 5.099 served
  digline==0.16.0 (after 0s)`, `#15 23.79 Collecting`, `#15 132.1 Successfully
  installed … digline-0.16.0 …` — one `RUN`, on the job's single
  `await_index.py … && pip install …` command line.

  Two architectures, two pairs, two jobs. All three image tags — `0.16.0`,
  `0.16`, `latest` — resolve to one digest, `sha256:02f7639b`.

  **So the same-question fix now has two observations under a real race**,
  v0.15.1 and this one, and the gap between them is worth naming: 0.15.2 and
  0.15.3 were both approved fast enough that the window never opened. The race
  is not reproducible on demand — it is produced by a human taking their time
  at the reviewer gate — which is why this block records *whether it happened*
  and never treats a green as an answer to that question.

  **What the next tag must show:** the same two-pair reading, and the honest
  note about whether the race was live. Three observations would be better than
  two, and the way to get one is not to hurry the approval.

- **v0.17.0 got the third observation, and it came from a *plugin* rather than
  the core.** The approval was fast, so the core never raced: `served
  digline==0.17.0 (after 0s)` and `pip` took it. What failed on attempt 1 was
  `digline-anthropic==0.5.3` — **published by this same workspace tag**, since
  `publish.yml` uploads everything the index lacks — where the wait printed
  `served digline-anthropic==0.5.3 (after 0s)` and `pip`, **1.5s later in the
  same `RUN`**, was told *Could not find a version that satisfies the
  requirement digline-anthropic==0.5.3 (from versions: … 0.5.2)*. That is the
  v0.15.0 shape exactly, on a package the same-question fix has never been
  watched on: the plugins move rarely, and when they do it is usually on their
  own tag, minutes after the core's.

  **So the divergence is not specific to the core's name**, which is the thing
  this observation adds. It also says what the fix cannot do: `PIP_HEADERS`
  makes the wait ask pip's question, and two edges can still answer it
  differently — the last paragraph of *What is not covered* is the standing
  version of this, now with a release behind it.

  Attempt 2, run by hand about twenty minutes later, read clean. **amd64 proven
  in `smoke`:** `#9 0.569 served` for all four pins, `#9 1.686 Collecting
  digline==0.17.0`, `#9 8.973 Successfully installed … digline-0.17.0
  digline-anthropic-0.5.3 digline-bedrock-0.5.1 digline-openai-0.5.2 …` — one
  `RUN`, install **1.1s** after `served`. **`#12 [linux/amd64 stage-0 3/5]` in
  the multi-arch push is `CACHED`**, as predicted every time, and proves
  nothing. **arm64 proven in the multi-arch push:** `#15 5.182 served`, `#15
  23.94 Collecting`, `#15 135.2 Successfully installed …`. Two architectures,
  two pairs, two jobs. All three image tags — `0.17.0`, `0.17`, `latest` —
  resolve to one digest, `sha256:e4672e7e`.

  **What the next tag must show:** the same two-pair reading; and, if it
  publishes a plugin, whether the plugin's own pin was waited out on the first
  attempt. One re-run is not a defect, but two releases in a row needing one on
  a plugin pin would say the wait's budget is wrong for a package the edges
  cache differently from the core.

- **v0.17.1 raced at the runner and not inside the build, and the distinction
  is the whole of what it proved.** It published first time — no re-run — and
  the plugin question the paragraph above asks does not apply: this tag carried
  the core alone, every plugin version already served, checked with
  `tools/tag_names.py` before the tag rather than assumed.

  **The wait was real.** The runner-level step sat on `digline==0.17.1` for
  **241s**, printing `waiting digline==0.17.1 — /simple/digline/ is served and
  lists 32 file version(s), none at 0.17.1` eight times from 0s to 211s before
  `served digline==0.17.1 (after 241s)`. The three plugin pins read `after 0s`
  throughout, so the message did what it was written for: it named *which* pin
  the run was waiting on, and said the index had answered and lacked the
  version rather than failed to answer.

  **But the build never met the race.** By the time `#9` asked from inside the
  image it was `after 0s`, because the runner-level wait had already absorbed
  it. The upload landed at 13:44:15Z, the runner's wait cleared at 13:44:43Z,
  and the build asked about half a minute after the version first existed — a
  window, but one nothing went wrong in. So the same-question fix was **not**
  exercised here: **v0.15.1, v0.16.0 and v0.17.0 remain the three observations
  under a real divergence, and this is not a fourth.** Written that way so four
  greens do not come to read as four observations.

  One corroboration from outside CI, kept because it is the same divergence
  seen from the other side: minutes after the upload,
  `pypi.org/pypi/digline/json` still named `0.17.0` as the latest and did not
  list 0.17.1 at all, while `/simple/digline/` — what `pip` reads — already had
  it, and a cache-busted request to the first endpoint then agreed. Two
  endpoints, two answers, no failure. That is the shape the fix is for,
  observed on a release where it cost nothing.

  **The pair, per architecture.** **amd64 proven in `smoke`:** `#9 [stage-0
  3/5]` printed `every version is served (after 0s)` for all four pins, then
  `#9 1.799 Collecting digline==0.17.1` and `#9 10.55 Successfully installed …
  digline-0.17.1 digline-anthropic-0.5.3 digline-bedrock-0.5.1
  digline-openai-0.5.2 …`, `#9 DONE 11.3s` — one `RUN`, install **1.2s** after
  `served`. **`#12 [linux/amd64 stage-0 3/5]` in the multi-arch push is
  `CACHED`**, as this list has predicted every time since v0.15.1, and proves
  nothing. **arm64 proven in the multi-arch push:** `#15 5.090 every version is
  served (after 1s)`, `#15 23.87 Collecting`, `#15 138.4 Successfully installed
  …`. Two architectures, two pairs, two jobs. All three image tags — `0.17.1`,
  `0.17`, `latest` — resolve to one digest, `sha256:5c14eac4`, whose manifest
  carries `linux/amd64` and `linux/arm64`.

  **What the next tag must show:** the same two-pair reading, and — since the
  runner-level wait has absorbed the race on three of the last four tags —
  whether the in-build await ever prints a non-zero wait of its own. If it never
  does, that is worth saying out loud rather than leaving implied: the in-build
  `await_index.py` would be a belt whose braces have held every time, and the
  case for keeping it would rest on the tags where the edges disagreed rather
  than on anything since.

- **v0.18.0 answered the question the paragraph above asked, and the answer is
  no.** Four of the last five tags now: **the race happened at the runner and
  never inside the build.**

  The runner-level step printed `waiting digline==0.18.0 — /simple/digline/ is
  served and lists 33 file version(s), none at 0.18.0` **nine times** and
  cleared at `every version is served (after 271s)`. That is a real race, and
  the index answered it on the served/listed distinction the message was
  written to make. By the time either build asked, there was nothing left to
  wait for: `#9 0.559 every version is served (after 0s)` in `smoke`, `#15 3.963
  … (after 1s)` on arm64.

  The two pairs, in the same three parts as every entry above:

  - **amd64 — proven in `smoke`'s build.** `#9 1.747 Collecting digline==0.18.0`
    and `#9 10.73 Successfully installed … digline-0.18.0 …`, one `RUN` (`#9`).
  - **amd64 in the multi-arch push proved nothing, as predicted.** `#11 [linux/
    amd64 stage-0 3/5]` is `CACHED`. Fifth tag running.
  - **arm64 — proven in the multi-arch push.** `#15 18.76 Collecting
    digline==0.18.0`, `#15 99.75 Successfully installed … digline-0.18.0 …`,
    `#15 DONE 104.8s` — a real install, not a cache hit.

  Three tags, one digest: `0.18.0`, `0.18` and `latest` all resolve to
  `sha256:a10d9bd7947a120dfe9324f62d96a741b40f8958ea99af4ba63df6d3b69a9a04`,
  read from the registry rather than from the build's own summary.

  **What this tag proves, and what it now costs to keep saying it.** The
  in-build `await_index.py` has printed `after 0s` or `after 1s` on every tag
  since v0.15.1 — the only one where it ever waited. The question above asked
  whether it ever prints a non-zero wait of its own; on this tag it did not,
  while the runner-level wait sat for 271s. So it is said out loud, as that
  paragraph asked: **the in-build await is a belt whose braces have held five
  tags running**, and the case for keeping it rests on v0.15.0, where the two
  edges genuinely disagreed, and on nothing since.

  **What the next tag must show:** the same two-pair reading, and whether a tag
  ever arrives where the runner-level wait clears at 0s *and* the in-build one
  does not. That is the only observation left that would re-earn the in-build
  step, and if several more tags pass without it, removing it becomes a decision
  somebody should take deliberately rather than a question this block re-asks
  every release.

### What is not covered, stated rather than assumed

The `testpypi` job installs unversioned names, on purpose — TestPyPI resolves
against a different set of uploads — so nothing holds it to a version and a
lagging index there can still resolve an older one. The examples carrying
a `uv.lock` — `ls examples/*/uv.lock` — pin exact versions that legitimately lag
a release until the locks are regenerated, and the wait says nothing about what any individual lock
resolves to. The `examples/*/.github/workflows/check.yml` are inert inside
this monorepo and are not reached by a release at all. `java-example.yml`
installs no Python package and is not a consumer.

And the part no amount of waiting closes: **PyPI's edges converge on their own
schedule.** The wait narrows the window to whatever the consuming runner can
see; it cannot make one edge speak for another. What *The diagnostic, built*
adds is not a fix for that but a record of it: when two requests disagree, the
two `index-capture` lines say whether the disagreement was between two servers
or within one. A reading, not a remedy.

### Evidence: eight times paid for

Each clause of the rule was learnt by losing the race, one floor further down
each time. Before the wait existed, whether the first consumer went red was
decided by scheduling, not by anything in the tree.

| Release | What failed | What it taught |
|---|---|---|
| 0.7.1 | a warm `pip` cache | the race, before any wait existed |
| 0.8.0 | the `rag` and `llamaindex` legs of the follow-on run (see *After the tag*) | the race, before any wait existed |
| 0.11.0 | the classifier lock regen | the race, before any wait existed |
| v0.13.0 | the `pypi` job verified its pins, and `docker-publish`'s image build ~30s later, inside a container's own network namespace, was still told `digline==0.13.0` did not exist | a wait in one job does not protect another: wait per consumer |
| `digline-openai-v0.5.0` | the follow-on `ci`: the core was current and a plugin was not, and the wait, which asked only about the core, passed | wait for every pin, not merely one (`tests/test_await_index.py` holds it) |
| v0.14.0, v0.14.1 | `docker-publish`: the image jobs' own wait on the runner passed, and `pip` *inside the Docker build* was served the previous version 16–20s later | a wait on the runner does not protect the build it starts: wait from where `pip` resolves. The first list of consumers was made by walking the jobs, which missed the in-build ones and cost two reruns |
| v0.15.0 | `docker-publish`, attempt 1: the wait inside `smoke`'s build printed `served digline==0.15.0 (after 0s)`, and `pip install` 1.2s later in the same `RUN` answered *No matching distribution found for digline==0.15.0*, listing versions up to 0.14.1. The job failed, the multi-arch push was skipped, and no image was published | the same place is not enough: ask the same question `pip` asks |

**v0.15.0, measured.** The two requests differed in both headers PyPI's `Vary`
names. The wait sent no `Accept` and `Accept-Encoding: identity`, and got the
HTML page. pip 25.0.1 sent the JSON simple API first and `gzip, deflate`, and got
the JSON page. Measured on the wire the same day, and consistent with that: each
copy was answered by a different shield server, and `Cache-Control: no-cache`
did not force a fresh copy. Attempt 2 (`gh run rerun --failed`): `smoke`'s build
printed `served` and installed all four. The multi-arch push's arm64 leg printed
`served` after waiting 16s and installed, and its amd64 layer was cached from the
same `RUN` in `smoke`. `0.15.0`, `0.15` and `latest` resolved to one digest.

## After the green, before the announcement: the delta-pass

**A release that adds surface gets an adversarial pass over that surface before
anyone is told about it.** Not the whole threat model again — the *delta*: what
this release made reachable that was not reachable before, and what a hostile
value in each new field would do at each boundary it can cross.

**A new public name earns the pass, even when a pass is where it came from, and
the pass covers the new names, not the whole surface.** A release of repairs
can still add names: 0.25.1's four refusal classes were each the fix of a
finding in the pass over 0.25.0, and a release made only of repairs reads as
having nothing to pass over. It has the names. Each one is a new message, and
each crosses the boundaries it is raised across, so the three questions below
apply to it as to any field. What it does not earn is a second pass over what
the earlier pass already read: that is the work it was born of.

**New public surface is three kinds of thing, and all three are listed.**
*Public surface* here is every `__all__`, wider than the three levels of
*Choosing the version*, on purpose: this list is what the pass reads, and the
levels are what a version is chosen by. The levels do not change it, and the
two are not an inconsistency to reconcile.
- **The names in an `__all__`.** Diff every `__all__` between the last tag and
  the tree being tagged. Do not count them from memory: on 0.25.1 a count
  given from memory said five, and there were four.
- **The keys of the JSON contract**, which a pipeline parses as surely as a
  program imports a name. Diff **the derived contract**, `_lines(_SHAPES)` in
  `src/digline/wire/contract.py`, imported in **both** trees.
  `tools/contract_diff.py` does it (#709): it extracts each reference with
  `git archive`, reads the contract in each with a separate interpreter, and
  prints one line per key added, removed or changed, nothing when nothing
  moved:

  ```sh
  uv run python tools/contract_diff.py v<last> HEAD
  ```

  Over v0.33.0 and v0.34.0 it prints the eight keys that release added and
  nothing else; a reference against itself prints nothing.

  `_SHAPES` is `_BASE` with every `_ADDED` entry and every `_ADDED_WORDS` word
  applied. It prints one line per key, with its types and a map's closed
  vocabulary, so a key added, removed or retyped and a word added each show
  as a line. **The three tables are how the contract is assembled, not the
  contract.** A bump of `OUTPUT_VERSION` moves keys from one table to another,
  and it may also add, remove or rename keys, which is what a bump is for. Only
  the derived contract shows both at once: the fold moves nothing in it, and a
  rename is one key removed and one added. A diff of one table alone is noise
  and a hole: over 0.34.0, a diff of `_BASE` carried 29 keys 0.33.0 had already
  shipped and missed the 3 added to `_ADDED` after the fold.

  *Corrected 2026-10-27 (#678).* The paragraph above said *"A bump of
  `OUTPUT_VERSION` moves keys from one table to another and adds or removes
  nothing, so a diff of one table alone is noise and a hole"*. That was true
  of the bump to 3, which changed no key, and is false of the bump to 4, which
  renamed seven. It strengthens the rule rather than weakening it: across a
  bump that renames, a diff of `_BASE` mixes the renames with every key the
  fold carried in, and only the derived contract separates them.
  `tests/test_wire_keys.py` refuses a document that carries a key the table
  does not name. For a tag older than the table, the record is the prose above
  `OUTPUT_VERSION`, written by hand. On 0.25.1 that diff names
  `on_record_not_read` and `unread_on_record` (#287). The pass over 0.25.1
  left them out, because the rule then said *names*.

  *Corrected 2026-10-26, by the delta-pass over 0.34.0.* The rule diffed a
  table, and is corrected in place to diff the contract. It was first written
  for `_ADDED`. Then #708 amended it for a bump, on #669's ruling, and the
  amendment kept the shape: one table instead of another. The pass over
  0.34.0 was the first to meet a bump, and it found the amendment short in
  both directions:
  - 29 of the 34 keys the bump folded into `_BASE` were 0.33.0's;
  - #714 added three keys to `_ADDED` after the fold.

  The pass diffed `_lines(_SHAPES)` instead, which gave 8 keys. The bullet
  read:
  - *"Diff `_ADDED` in `src/digline/wire/contract.py` between the two tags:
    since #312 every key added without a bump of `OUTPUT_VERSION` is an entry
    there, with the issue or ADR that added it. **When `OUTPUT_VERSION` moved
    between the two tags, diff `_BASE` instead.**"*
  - *"*Ruled 2026-10-25 (#669).* The bump folds `_ADDED` and `_ADDED_WORDS`
    into `_BASE` and empties them, so a diff of `_ADDED` would miss every key
    added in the cycle before the fold. `errored_checks` (#654) is the case
    that showed it: added in the cycle of 0.34.0 and folded at the bump to 3,
    it would not appear in the delta-pass over 0.34.0 by a diff of `_ADDED`.
    Diff `_ADDED_WORDS` beside it: since #402 a word added to a map's closed
    key vocabulary, such as a cause in `spread_absence`, is an entry there."*
- **The fields of every dataclass an `__all__` lists.** A dataclass is its
  fields, so a field added to a class that was already public is new surface,
  and the diff of the `__all__`s cannot see it: the class's name did not move.
  `tools/public_fields.py` finds them, by importing each package and reading
  `dataclasses.fields`. Run it in both trees and diff:

  ```sh
  uv run python tools/public_fields.py > /tmp/now.json
  git worktree add --detach /tmp/last v<last>
  (cd /tmp/last && uv sync -q --all-packages \
     && uv run python <this checkout>/tools/public_fields.py > /tmp/then.json)
  git worktree remove /tmp/last
  uv run python tools/public_fields.py --diff /tmp/then.json /tmp/now.json
  ```

  It prints one line per class or field added or removed, and nothing when
  nothing moved. **0.25.3 is why.** `SuiteRuns.unnamed` arrived on a class
  public since 0.25.2, beside one new name, `run_exit_code`. The diff of the
  `__all__`s found the name and not the field. The release entry counted
  one name, and the field was found by asking before the tag. Measured across
  all 92 public dataclasses between `v0.25.2` and the 0.25.3 tree: that field,
  and nothing else.

**The holes none of the three diffs sees, by name.** *Since 2026-10-30, the
one list.* A delta-pass report in `private/` points here and keeps no copy of
it, and a hole has a name and no number. Each is in one of three states:
**open**, with no probe; **covered in part**, by a probe whose limits are named;
or **closed**, by a tool in this repository. A probe kept in `private/` is *in
the notes, not a tool of the repository*: it is how a pass saw the hole, and
nothing here runs it.
- **Protocol.** A class that is not a dataclass, and first of all a
  `Protocol`: a method added to one, or a parameter added to a method, changes
  what an implementer owes and moves no name and no field. `NameRow`, in
  `digline.core`, is one. *Covered in part*, by
  `private/delta-pass-1.0.0-probes/protocols.py`, in the notes, not a tool of
  the repository. It reads every class under `src/` that names `Protocol` among
  its bases, with each method's parameters and each annotated attribute. It
  does not read `packages/`, a method's return type, or a class that is
  neither a dataclass nor a `Protocol`.
- **Inside a function.** A change that moves no name, no key and no field. In
  the JSON contract, what is left once `tests/test_wire_keys.py` holds the keys
  is the four cases `src/digline/wire/contract.py` names beside the table,
  under *What this does not catch*; they are read there, not copied here.
  *Open*, no probe: only the reading of the changelog entry and of the code
  sees it.
- **Property.** A property of a listed dataclass, which is read like a field.
  *Closed*, by `tools/public_fields.py`, which has read properties since
  2026-10-26, `functools.cached_property` included. Why it closed is the note
  of that day, below.
- **Meaning under the same name.** An attribute of a public class whose
  meaning moves while its name stays. `Explained.reading` is the instance: at
  0.35.0 it held the facts, at 1.0.0 it holds `"comparison"` or `"run"`, and
  the fields diff showed `facts` added and `scope` removed, and not this. It is
  an attribute, not a value in a JSON document, which *Inside a function*
  covers. *Open*, no probe. The floors meet the same class, in *Before the
  tag: moving the number*, *Recorded 2026-10-29*.
- **A package's `__all__`.** `tools/public_fields.py` reads the `__all__` of
  each package it imports, not of each module. A dataclass listed only in a
  module's `__all__` has its name in the `__all__` diff and its fields in no
  diff: digline-mcp's `server.py` and `errors.py` are such modules. *Open*, no
  probe.
- **Return type.** A function or method whose return type moves:
  `refuse_unreadable_baseline` went from `-> None` to `-> bool` in 1.0.1.
  *Covered in part*, by `private/delta-pass-1.0.1-probes/signatures.py`, in the
  notes, not a tool of the repository. It reads every function and method under
  `src/` and `packages/*/src` with `ast`, parameters and return annotation as
  written, so a return with no annotation reads the same at both tags whatever
  it returns.
- **Alias value.** A value added to a public type alias: `WithheldKind` gained
  `"cost_reason"` in #827, and a consumer that enumerates the kinds meets one
  more. *Covered in part*, by the same `signatures.py`, which reads a
  module-level alias: `type X = ...`, `X: TypeAlias = ...`, or a capitalised
  name bound to a subscript or a union. It does not read an alias inside a
  class, or a vocabulary held in a dict, such as `WITHHELD_WORDS` beside
  `WithheldKind`.

**Why names and not numbers.** Until 2026-10-30 five reports in `private/` kept
a copy each, numbered on their own, and the numbers collided. In the report on
1.0.1 the fourth declared gap is *Meaning under the same name*, and a paragraph
of the same report says *"Holes 4 and 5, as numbered in
`delta-pass-digline-mcp-0.8.0.md`"*, where 4 is *Return type*. Three was
*Property* in four of the copies and *A package's `__all__`* in two others.

*Replaced 2026-10-30 by the list above, and kept below as written.* It
declared two holes, and the note of 2026-10-26 a third. The four the list adds
had been declared only in reports in `private/`.

**Two gaps, declared rather than assumed.** Neither of these three diffs sees
them:
- **A class that is not a dataclass**, and first of all a `Protocol` and its
  methods. `NameRow`, in `digline.core`, is one, so the gap is already
  occupied. A method added to it, or a parameter added to a method, changes
  what an implementer owes and moves no name and no field.
- **A change inside a function that moves no name, no key and no field**: a
  key renamed, removed or retyped inside a `wire/` builder, read by nobody
  because no diff pointed at it. That is #312.
  *Narrowed 2026-10-02, the bullet above kept as written.* A key renamed,
  removed or retyped inside a `wire/` builder now fails
  `tests/test_wire_keys.py`. If the table is edited to match, `_BASE`'s digest
  fails it, and what that test asks for is a bump. What still moves no name,
  no key and no field, and is in no diff here: a value from a vocabulary that
  becomes another word, a number that changes meaning, bytes inside a string,
  and a type on a branch no fixture reaches. `contract.py` names the four
  beside the table (#312).
  *Added 2026-10-25 (#669).* That a value changed meaning is not a fourth item
  of the list above, on purpose. The three items find new surface by a diff
  between two tags, and a change of meaning shows in no diff: it is a question
  the author asks while writing the change, and `CONTRIBUTING.md` asks it.

*Added 2026-10-26, by the delta-pass over 0.34.0, the list above kept as
written.* **A property of a listed dataclass** was a third gap, and the list
did not name it. A property is read like a field, and none of the three diffs
saw one: `public_fields.py` read `dataclasses.fields` alone. `Comparison`
gained three in 0.34.0, `pinned_changed`, `pinned_changed_count` and
`pinned_gone`, and the pass found them only because the changelog entry named
them. From today the tool reads them, `functools.cached_property` included.
Each is listed as `@name` beside the fields, and the diff says `property
added` or `property removed`. So this one is closed rather than added to the
list.

**What holds that record, said here because it is weaker than the first.** An
`__all__` is code, so a new name cannot be exported without appearing in it.
The record in `contract.py` is prose that whoever adds a key writes by hand,
and no test reads it. A golden key set would force it, and only one command
has one: `COMPARE_KEYS` in `tests/test_cli.py`, for `compare --json`. The
other commands' builders in `src/digline/wire/` are pinned partly or not at
all. `tests/test_log.py`, for one, pins the fields of `log`'s types, which are
not its wire keys. Counted on 2026-10-01: nineteen `*_json` functions in
`wire/`, and one golden set. So the control on `contract.py` is the diff of
`src/digline/wire/` between the same two tags, read for added keys. A key that
appears there and not in `contract.py` is a record somebody owes, and it is
still surface to pass over.

*Corrected 2026-10-02, the paragraph above kept as written.* The record is no
longer prose alone. `_BASE` and `_ADDED` in `contract.py` are a table, and
`tests/test_wire_keys.py` holds every document `wire/` builds to it, key and
type, at every level, under fixtures that reach every shape and key in it. An
addition cannot reach `main` without an entry in the table, so the diff of the
derived contract is the list, and the diff of `wire/` is no longer the
control. The count above was also short. There were twenty-three builders,
the four `run_document` helpers among them. `shape_json` and `config_json`
were each pinned by one test, which the search that counted them did not
find. Measured before the table: of sixteen changes to keys quoted in no test,
fifteen left the suite green (#312).

*Corrected 2026-10-26, by the delta-pass over 0.34.0.* The sentence above
named one table as the list, and is corrected in place. It read *"An addition
cannot reach `main` without an `_ADDED` entry, so the diff of `_ADDED` is the
list"*. An addition also reaches `main` as a `_BASE` entry, at a bump, and
the keys above say why one table is not the list.

Ruled 2026-10-01, the names in the morning, the keys the same day, and the
fields of a listed dataclass that afternoon, before the tag of 0.25.3.
`private/delta-pass-0.25.1.md` is the first pass run under the first half.

*Ruled 2026-10-18.* **Every plugin tag carries a delta-pass over its own
surface.** The question above is what a release made reachable, and a plugin
tag is a release: it publishes a package the core's pass does not read,
because that pass diffs the core between two core tags. A plugin's pass diffs
the package between its last tag and the one being cut, in the same three
ways, and its report goes in `private/` beside the core's.
`tools/public_fields.py` already imports every plugin (`PACKAGES`, lines
33-47), so its diff names a plugin's classes beside the core's, and the core's
lines are the core pass's, not read again. The act came before the rule:
`private/delta-pass-plugins-0.6.0.md` passed over digline-anthropic and
digline-bedrock 0.6.0 on 2026-10-02, and `private/delta-pass-0.32.0.md` said
of its two plugins that *"their pass rides those tags"*.

The rule is here because 0.8.0 earned it in hours. That release added three
surfaces, and the pass over them found that `resolved_model` travelled in clear
out of a redacted run from a compatible endpoint, beside a `base_url` withheld
for describing the same thing. It was not an implementation slip — ADR 0005 §9
had *decided* it that morning, applying two different tests to two fields
arriving in the same reply — which is exactly the class of thing that survives
code review and dies under an adversarial read. It shipped as 0.8.1 the same
day, before the announcement round, which is the whole value of the ordering:
after the announcement it would have been an advisory instead of a changelog
line.

Three questions per new field, and they are the ones that worked:

- **Where does it cross?** The stored document, `--json` and MCP, the HTML
  report, the terminal. A field is only as safe as its loosest boundary.
- **Who wrote the value?** A first-party provider, or software the customer
  runs and nobody here reviews. `base_url` being set is what tells them apart,
  and it is a fact the code already holds.
- **What does a hostile value do?** ANSI escapes at a terminal, markup in the
  report, a forged newline in a sentence a reader trusts. `!r` and `escape()`
  are the two answers; check that one of them is actually in the path.

Reproduce on the artifact that travels — `run_to_json(redact(run))`, not the
in-memory object — and write the regression test so it fails against the
release you just cut. A pass that finds nothing is worth recording too: 0.8.0's
`finish_raw` and `ToolsCalled` metadata both came back clean, and saying so
stops the next reader re-auditing them.

**The report goes in `private/`, as `delta-pass-<version>.md`, and it goes there
the same day.** It is the working material the next pass reads to know what it
may skip, so where it is kept decides whether it exists at all: the 0.14.0
report was left in a session scratchpad, a scratchpad is per session and
temporary, and by the time the 0.15.0 pass went looking for the list of what had
come back clean it was gone — that pass took "the declared price and the tool
arguments" from a sentence in the brief rather than from the record. A findings
file that is not committed somewhere is a findings file that expires. `private/`
is the right somewhere: a separate repository, gitignored here, and already
where the frictions log lives for the same reason.

**A report given in a conversation is not the file.** *Added 2026-12-15
(P-1895).* What a session says in its answer lives in that conversation,
which the next pass does not read and cannot search. The 1.8.0 pass was
reported that way, by the maintainer's account (P-1895), and on 2026-12-15
no report of it was in the notes or found by its name on his machine: what
the next pass may skip was not where the next pass looks. So the pass is
done when the file is on the notes' `origin/main`, committed by the session
that ran it, and the answer names its commit.

**When a finding earns a GHSA, the session creates the draft.** `SECURITY.md`
draws the line between an advisory and a changelog entry; this says who does
which half of the advisory. The session posts it to
`repos/digline/digline/security-advisories` with the text the gate approved —
summary, CWE, affected and patched ranges, the CVSS vector, and the body
verbatim. **Publication stays a person's click** in the Security tab, for the
reason the reviewer gate exists: an advisory is a public statement in the
project's name, and the last step before it is public is somebody deciding to
make it so.

Two things the API will teach you the hard way otherwise. It **refuses
`severity` and `cvss_vector_string` together** — send the vector, which is the
richer fact, and let GitHub derive the class from it; then check the derived
severity is the one the gate approved rather than assuming, because a vector
that scores differently is a discrepancy to report and not to quietly accept.
And a draft created this way carries no CVE: requesting one is part of the same
click. If the token lacks `repository_advisories: write`, the fallback is the
old one — hand the fields over for manual entry, which is a slower path to the
same draft and no less correct.

0.12.1's is the worked example: `GHSA-g25g-q7j3-jcgp`, drafted from the
delta-pass over 0.12.0, `low` derived from a vector scoring 2.5.

### These three have no gate, and must not be given one

The pass itself, the report in `private/`, and the GHSA draft are the three
steps of this file that nothing in the repository checks, and that is a decision
rather than an omission. Written down because the alternative keeps suggesting
itself, and because the audit that produced this paragraph listed all three as
holes.

**A check on a file's existence teaches the making of the file.** A gate that
refused a release without `private/delta-pass-<version>.md` would be satisfied
by a file containing one line, and satisfied *identically* by one containing the
reading it is supposed to hold — so the first time the pass is skipped under
time pressure, the cheap way past the gate is to write the file, and the gate
now certifies the opposite of what it was built for. That is worse than no
gate: it converts a step somebody knows they skipped into a step the record says
they took.

The same applies to the other two. There is no shape of "a delta-pass happened"
a test can read — a pass that finds nothing looks, from outside, exactly like a
pass nobody ran, and the difference is entirely in whether somebody adversarially
read the diff. And a GHSA draft that exists is not a GHSA draft that says the
right thing; `SECURITY.md` decides whether a finding earns one at all, which is
a judgement about impact that no predicate holds.

**What is gatable is the consequence, not the act.** Every finding a pass makes
becomes a regression test that fails against the release just cut — that is the
rule two paragraphs above, and it is the honest half: the tests in
`tests/test_terminal_escapes.py`, `tests/test_wire_boundary.py` and
`tests/test_journal.py` are the record that particular passes happened, and they
hold forever without anybody being asked to prove diligence. The act stays
human, unwatched and in this file, which is where a step belongs when the only
thing that can verify it is the person doing it.

## After the tag: what to watch, and what to ignore

**In order, after every tag.** Each step is explained below or in the section it
names.

1. **The reviewer gate:** the approval on PyPI is Alessandro's click, and
   whether the gate held is the finding `release-followup` reports, not the
   run's green. A session does not call the approvals endpoint. See *Whether
   the reviewer gate actually held*, below.
   **Approve within 30 minutes of the tag.** `docker-publish` waits for the
   index for 1800 seconds (`TIMEOUT` in its wait for the pins) and then
   fails, because what it waits for is a person pressing a button. A later
   click costs a red `docker-publish`, and the image waits for a
   `gh run rerun <id> --failed` once the upload is served, after reading
   which pins the red names (*The index race*).
   *Added 2026-12-15, after 1.9.0.* The wait ran out at 15:01:28Z, the
   `PyPI` job started at 15:17:14Z, and the image was built by attempt 2.
2. **`docker-publish`:** read its log, not its green. That means the `served`
   lines and a clean `pip install` of the released versions in the same `RUN`,
   and all three image tags on one digest. See *The index race*.
   Then the counts of the `image-scan` it dispatches, with every open Trivy
   alert created after the tag: one with a fixed version is owed a pin, or a
   base, before the next tag.
   *Added 2026-12-11, after 1.7.0.* Its tag dispatched a scan that found 26
   vulnerabilities with a fixed version on each platform, sixteen of them new
   alerts on glibc, one high. The step asked for `docker-publish`'s log and
   not for the scan's, which turns red on no CVE by design, so nobody read
   the counts until the alerts were asked about. 1.7.1 pins the fixed glibc.
3. **The example locks:** regenerate them, then dispatch `ci.yml`. See *The example
   legs* below.
   The dispatch against `main` runs on the same ref as the push that landed the
   locks, so `cancel-in-progress` (`ci.yml`, `concurrency`) cancels the push's
   `ci` if it is still running. Nothing is left unverified, because the dispatch
   runs the same `ci` on the same commit, but that commit's run list keeps a
   cancelled `ci`: on 2026-10-19, at `253e6cd`, run 39229593661 (push,
   cancelled) and run 39229616911 (dispatch, green).
   **When the release moved the schema, the floors move here too, with the
   locks.** The floor of an example names the oldest digline that reads the
   baseline committed beside it. A schema bump moves the baselines before the
   tag, so from the tag to this step every floor names a release that no longer
   reads them. So in this step each example's floor rises to the release just
   tagged, in the same pull request as its lock. Why it waits for the tag is in
   *Before the tag: moving the number*, step 5, *The floor of an example names
   the oldest digline that reads the baseline committed beside it*.
4. **The status block:** update *The index race* → *Status: what each path has
   proven* with what this tag proved and what the next one must show. It
   changes every release, so it is updated by this step, not from memory.
   **An entry states what was measured, with the time and the SHA.** It
   attributes a decision to a person only where that person's own words are
   the source, and it says where they are. The state of another repository it
   does not state: it points to the release's follow-up issue and to that
   repository's tags.
5. **The example reports:** re-render every committed `report.html` **whose
   recorded commit is clean** against the tagged release, in the order the
   ritual requires — commit the example, render, commit the report on top,
   never amend and **never rebase** — so each report records a commit somebody
   can reach. A report
   is a photograph of the run that produced it, which is why a string change
   does **not** regenerate one: four of them carried a stale `What answered`
   heading from the moment that heading was corrected, deliberately, until the
   next tag. This step is what clears that debt, and it is a step so that it
   happens by procedure rather than because somebody noticed a heading.

   **`never rebase` is not a second way of saying `never amend`, and it is the
   one the process pushes you into.** A report names a commit; a rebase rewrites
   commits; so a rebase leaves every report naming something that no longer
   exists. Paid for on v0.21.2. Nine reports had been re-rendered, each
   recording its parent, when `main` moved and the branch went `BEHIND` — which
   the ruleset requires you to fix before merging. The branch was rebased, and
   **eight of the nine reports were left naming orphaned commits**: the files
   still said `86d2ff8`, `7904aa6` and six more, and those commits had ceased to
   be. Only the first survived, because it names a commit that was already on
   `main`.

   **The remedy is to merge `main` into the branch instead**, which is what
   every other branch in this repository does anyway — `git merge origin/main`,
   whose merge commit reads *Merge remote-tracking branch 'origin/main' into
   &lt;branch&gt;*. It satisfies the same up-to-date requirement and rewrites
   nothing.

   ```sh
   git merge origin/main        # not `git rebase origin/main`
   ```

   Then **check, rather than assume it held** — one line, and it is the only
   thing that answers the question the step exists for:

   ```sh
   for f in examples/*/report.html; do
     c=$(grep -oE 'Code version</dt><dd>[^<]*' "$f" | sed 's/.*<dd>//')
     case "$c" in *-dirty) continue;; esac          # curated: see the rule below
     git merge-base --is-ancestor "$c" HEAD || echo "unreachable: $f ($c)"
   done
   ```

   *Corrected 2026-12-04 (P-1776), after the follow-up of 1.5.0.* The loop
   read `-dirty` and the commit anywhere in the file: *"`grep -q -- '-dirty'
   "$f" && continue`"* and *"`c=$(grep -oE '\b[0-9a-f]{40}\b' "$f" | head
   -1)`"*. That was the report's own commit until 1.5.0, whose headline names
   the reference's commit too, with `-dirty` where the reference was made
   from a dirty tree: seven of 1.5.0's ten clean reports read as curated, and
   the loop skipped them. Both read the report's *Code version* now, as
   `.github/release_followup.py` does.

   The `-dirty` skip is not tidiness: a curated report names a commit that is on
   no branch **on purpose** — checked on v0.21.2, `examples/classifier`'s
   `b44ad6f` is a real object that `git branch --contains` finds nowhere — so
   without the skip this check reports the one report the step is telling you to
   leave alone. The same signature does both jobs, which is the point of it.

   Written down because the original rule named the door nobody is pushed
   through and stayed silent about the one the CI pushes everybody through:
   `--amend` is a choice somebody makes, a rebase is what an out-of-date branch
   asks for. A step that forbids the first and says nothing about the second is
   half a step.

   **A report whose commit ends in `-dirty` is curated, and this step leaves it
   alone.** Read it as a signature rather than as an accident: `-dirty` means
   the tree held uncommitted changes when the run was made, so the state that
   produced the report is **not in the repository and cannot be checked out**.
   For an ordinary report that would be a defect — the whole point of recording
   a commit is that a reader can reach it. For these it is the *declaration*:
   the example is showing something the committed application does not do on
   its own, and re-rendering it from a clean tree would silently replace the
   report its README explains with a weaker one that agrees with nothing
   written around it.

   No report carries the signature today. `examples/classifier`'s did until
   2026-10-27: its stand-in seeded each run from a counter in a file git
   ignores, so the state behind its report was not in the repository. Its seed
   is now an input, `CLASSIFIER_SEED`, and its report is the run with seed `2`
   against its baseline, rendered from a clean tree like the others (below).

   **Read the signature, do not keep a list.** `-dirty` at the end of a
   report's *Code version* is the whole rule (the loop above reads it there,
   and not in the headline, which names the reference's commit too), and it
   is the rule rather than a list of
   names for the reason this file has learned twice over — a count said `nine`
   while eleven legs ran, and a sentence named three locks while six existed. A
   name written here goes stale the day somebody curates a second report; the
   signature is carried by the artefact and cannot.

   So the step is not *re-render the examples*. It is **re-render the ones that
   are not claims**, and the discriminator is in the file you are about to
   overwrite.

   **There are two kinds of curated report and only one of them carries a
   signature.** A perturbed tree stamps `-dirty`. A **live measurement** stamps
   nothing, because the tree was clean when it ran: being live is not being
   dirty, and the rule above reads dirtiness. So the signature rule, which is
   right about what it can see, is blind to the second kind — and the second
   kind is the more valuable artefact, because it cost a key and a real model.

   `examples/prompt-first` is the one today, and **it is held by judgement, not
   by signature**. Its commit is clean, so the rule says re-render it; doing so
   without `DIGLINE_LIVE=1` and a key would replace a live measurement with a
   stand-in's. Its README says what that is worth, and the sentence is the
   reason this paragraph exists rather than a list: *"a baseline of canned
   answers scored that way is a measurement of nothing […] and the danger is
   precise: it looks exactly like a green run."*

   Naming it here contradicts *read the signature, do not keep a list* directly,
   and that is deliberate: **a declared list is less bad than a signature that
   silently fails to cover a case.** A stale name is a thing somebody notices; a
   rule that quietly does not apply is not. The list stands until the marker
   below exists, and the first thing that marker buys is deleting this
   paragraph.

   **Owed: a way for a run to declare that a real provider answered it — and it
   is an ADR before it is code**, because it adds a field to the run document,
   which is a published format under `SCHEMA_VERSION`.

   **The proof that nothing in the tree can answer it today**, checked on
   v0.21.2 rather than recalled:

   - A target's `config` property records **what it sends, and only that** — and
     that is correct, not a defect. `AnthropicTarget` keeps an injected client in
     `self._injected` and its `config` returns `super().config` plus
     `max_tokens` and `temperature`; the client is never mentioned
     (`packages/digline-anthropic/src/digline_anthropic/target.py`). **It is
     precisely because the target declares what it sends that the document
     cannot say who answered.** A run driven by `fake.FakeAnthropic()` writes the
     same `target_config` as a live one — `provider: anthropic`,
     `model: claude-haiku-4-5`, `resolved_model: …` — and no reader can tell them
     apart.
   - `DIGLINE_LIVE` appears **nowhere** under `src/` or any `packages/*/src/`. It
     is an example convention, read in four `suite.py` files to choose a client,
     and it never reaches a document.
   - Neither `Run` nor `Suite` has a field for it. `Run.metadata` is free-form,
     nothing in `src/` writes such a key, and every committed baseline has `{}`.
   - **`Run.rejudged_from` is the precedent to copy, and the near-miss that shows
     the shape is right.** `run/replay.py` says it exists so that *"no reader and
     no pipeline can mistake it for a measurement"* — exactly the job. But it
     separates *replayed from stored answers* from *measured now*, and a run
     against a stand-in is measured now by that definition: the field is absent
     for a faked run exactly as it is for a live one.

   **The trap, and it is the step immediately before this one: `uv sync` writes
   a `uv.lock` into the examples that deliberately keep none.** That lock
   is untracked, so the tree is dirty, and a report rendered from a dirty tree
   is stamped `-dirty` — *the exact marker the rule above reads as "leave this
   alone"*. Run the step as written and you curate, by accident, the reports it
   told you to re-render; the next release then skips them, and the one after
   that finds a report nobody can explain.

   It is written here rather than left in a commit message because a rule the
   preceding step can disarm needs the disarming named next to it. Two details
   make it bite:

   - **The report records the commit of the *run*, not of the render.** So
     re-rendering from a clean tree does not repair a run made from a dirty
     one: the whole example has to be run again.
   - **`git status --porcelain` is what digline reads** (`host/environment.py`),
     so the check is exactly that, from the repository root, and it must be
     clean **before the run**, not before the render.

   The order that works, per example:

   ```sh
   uv sync -q                       # may write a lock this example does not keep
   git ls-files --error-unmatch examples/<name>/uv.lock >/dev/null 2>&1 \
     || rm -f examples/<name>/uv.lock
   git status --porcelain           # must print nothing
   uv run --no-sync digline run    --suite <suite>
   uv run --no-sync digline report --suite <suite> --run latest --locale en \
       --out report.html
   ```

   `--no-sync` on the two digline calls is what keeps the lock from coming
   back between the check and the run. And some examples need more than a
   suite: `quickstart-toml` and `external-app` answer over HTTP, so their stub
   has to be running or every case fails the same way — the refusal says so,
   and says how many cases it would take with it. `classifier`'s report is the
   run with `CLASSIFIER_SEED=2`, so its `digline run` carries that seed, as its
   README says; without it the run reproduces the baseline and the report shows
   nothing moved.

6. **The capture's two lines:** in the same `docker-publish` log step 2 opens,
   find the `index-capture` pair for the core's pin — `side=wait` and `side=pip`,
   same `name`, same `RUN` — and read it against the table in *The index race* →
   *The diagnostic, built*. **Then write what it said into the Status block,
   including when it said nothing.**

   **A quiet log is not evidence of agreement.** It is equally evidence that the
   capture did not run — an `AWAIT_INDEX_TIMEOUT` that arrived as `0`, a mount
   that moved, a `PYTHONPATH` lost to an edit of the `RUN` — and a reader meeting
   a silent build later has no way to tell those apart. So the absence of the
   lines is itself the first finding, and it is a defect rather than a calm
   release: **go and look at why**, do not record a divergence that did not
   happen. Only once the lines are there does their agreement mean anything.

   Which makes the sentence to write, on a release where nothing went wrong,
   this one: *the capture ran, the pair was present for every pin, and it had
   nothing to explain.* It is the same principle as naming the `CACHED` amd64
   leg every time — a thing that proves nothing and is not named reads
   afterwards as a thing that passed — and the same distinction as a
   **cancelled** run being neither red nor green. Three surfaces, one rule: say
   which of *agreed*, *disagreed* and *never asked* you are looking at, because
   only the first two are readings and they all look alike in a log nobody
   annotated.

   Numbered last and not at 3, where its reading belongs: these numbers are
   addresses, cited from five places in this file and from
   `tests/test_release_followup.py`, and renumbering them to tidy an order would
   break the citations silently. Read it at step 2; write it at step 4's block.

7. **The action's default image:** in `digline/digline-action`, move the
   default to the released version in the four places its CI names
   (`action.yml` `inputs.image.default`, `ci.yml` `env.TEST_IMAGE`, every
   `ghcr.io/digline/digline:<version>` in `README.md`, and the derived-image
   example), merge, **then move the `v1` tag** to that merge and cut the
   matching `v1.x.y`. A bump on `main` that `v1` does not point at reaches
   nobody: until 2026-10-08 `@v1` still resolved to 0.9.0, through two bumps
   on `main`. If `SCHEMA_VERSION` moved, regenerate its fixtures in the same
   pull request, as 0.29.0 had to. Its weekly `image-tag` job goes red when
   this is skipped, and went red twice before anybody read it; it detects, it
   does not do.

**Seven questions now have a machine asking, and one place the answer lands.**
`release-followup.yml` runs after `publish` and on every push to `main`, and
asks the seven questions about a release that have an answer a machine can
check:
the example locks name the released version (step 3), the `publish` run's
approvals record an `approved` (step 1), the three image tags resolve to one
digest (step 2's other half), the Status block names the release (step 4),
the example reports inside step 5's perimeter were rendered after the tag
(step 5), and `digline-action`'s `action.yml` defaults to the released image
both on `main` and on `v1` (step 7), and every plugin PyPI serves admits the
release. Step 5 joined on 2026-10-26: 0.33.0's was skipped and nothing
noticed, and 0.34.0 found the nine reports still rendered against 0.32.1. The
plugins joined the same day (#731): a served version whose cap on digline
stops below the release is a plugin release the core release owes, and 0.34.0's
two were held only by rows in *Owed at the cut*. That question is red by name
until the owed release is out, read by `plugins_against_core.py owed` with the
`served` and `admits` the publish job reads by. It asks about a plugin's cap,
not about an example's pins on a plugin. Each is asked twice — once for the answer and
once for something that must be false — because most of them fail open by
construction, and a check that cannot fail has verified nothing.

Step 7 is asked here, and not only by `digline-action`'s weekly `image-tag`
job, because that job went red twice and nobody read it, and because it
reads `main` alone: a `main` bumped while `v1` stays put is green there and
reaches no user.

**What the seven read of the seven steps, and what stays prose.** The run goes
red when a check does not come back done: it did not hold, it could not be
judged, or it was not sound. That is all it reads. So a step is covered only
where one of the seven reads it from the fact, and the rest of it is done or
not done by a person, with nothing turning red:

| Step | Read from the fact | What no check reads |
|---|---|---|
| 1, the reviewer gate | whole: `release-followup` reads whether the approvals record an `approved`; no session reads them | nothing |
| 2, `docker-publish` | in part: the three image tags are one digest | the `served` lines and the clean `pip install` in its log |
| 3, the example locks | in part: each lock names the release | the dispatch of `ci.yml` and what it found |
| 4, the Status block | in part: the block names the release | what the block says about it |
| 5, the example reports | whole: rendered after the tag, each naming a commit | nothing |
| 6, the capture's two lines | none | all of it: they are written into the Status block, which step 4 reads for the release's name alone |
| 7, the action's default image | whole: `main` and `v1` default to the released image | nothing |

The seventh question, every plugin PyPI serves admits the release, is not one
of these steps. What it reads is owed by *The plugins, after this release*, in
*Before the tag: moving the number*.

**The four holes are declared, not closed.** Step 2's log, step 3's dispatch,
step 4's content and step 6 stay prose on purpose. A check invented to cover
one would read that a line exists, not that it says the right thing, and that
is the reason *These three have no gate, and must not be given one* gives for
the delta-pass: what is gatable is the consequence, not the act. A Status
block that says a step is undone does not turn the run red either: step 4 is
read for the release's name, and step 7 is read from `action.yml`.

**The finding is an issue, not a colour.** One open issue **per release**,
labelled `release-followup`, whose body is the current reading and whose title
names the step that is undone; a later run about the same release rewrites it,
and the run that finds that release's follow-up done closes it. Per release
rather than per repository, which is a correction rather than a preference: with
one issue for the whole repository, a green run about 0.15.3 closed an issue
naming 0.15.2 — a step nobody had done, marked done by a run that never looked
at it. **And every release with an open follow-up is asked again** (#634,
2026-10-26): a run asks about the version it was started for and about every
release named by an open `release-followup` issue, one matrix leg each. Until
then an issue about another release was left open and only named in the run's
notices, so a superseded release's issue could be closed by nothing but a
person, and closing it as *superseded* while what it reported was still true
would have been a false close.

**The run that closes the issue first rewrites its title and body to its own
reading**, which ticks every line and says the runbook is done, and only then
closes it. *Added 2026-12-14.* Until then the closing run left the title and
body of the run before it, and wrote its own reading in a comment. So #1179
and #1192, the follow-ups of 1.7.1 and 1.8.0, were closed with a body that
left the action's line unticked and a title that named it undone. Anyone who read the issue and
not its last comment read an open step on a closed issue.
`tests/test_release_followup.py` holds the order in the workflow's step.

**Five of the seven are asked only about the newest release**, and this is
what keeps such an issue from being immortal. The example locks, the `<minor>`
and `latest` image tags, `digline-action`'s default image, the example reports
and the plugins PyPI serves are the *current state of a moving thing*: asked about a superseded release
they report that the locks name something else, that `latest` points
elsewhere, that the action defaults to a newer image and that the reports were
rendered after a later tag — which is what they are supposed to do, so the
failure would be describing the repair. They answer **not applicable** there.
The other two keep their meaning for ever, because their subject is a record of
what happened at that release: the approvals of its publish run, and its
paragraph in the Status block. That is the line, and it is worth stating as a
rule because the next check added will sit on one side of it — *is this about
what was recorded then, or about what is true now?*

Without it the issue opened for 0.15.2 could never have been closed: two of its
lines could only go green by making the current tree wrong, so no run could
close it, and a red label open for ever is the signal people learn to ignore —
the failure this section exists to prevent, one level up.

That shape is the point rather than a convenience: this
checklist was skipped twice precisely because nothing stayed open, and the job
cannot use a red instead — between the tag and the follow-up commit the
repository is *supposed* to fail these, since a lock cannot name a version the
index has not served yet. A second expected red would undo the work spent making
the one expected red legible. The job does exit non-zero, for whoever is
watching; the issue is for whoever is not.

**What it does not check, and this is the important half.** It reads the image
*digests*, which is one line of step 2. The rest of step 2 — the `served` lines
in both legs, the clean `pip install` in the same `RUN`, and which of the pairs
was `CACHED` and therefore proved nothing — is a **reading**, and no predicate
holds it. Step 4 is the same: the job checks that the block names the release,
never that what it says is true. **Step 6 is the same again, and one half of it
is the most mechanical thing on this list** — whether the `index-capture` lines
are in the log at all is a `grep`, and nobody has written it; what the pair
*means* is a reading and could not be written. All three stay yours. Step 5's
question is narrower than the step too: it checks that each report in the
perimeter records a commit made after the tag, never that the render moved
anything or that the perimeter is right, so a curated report or `prompt-first`
is left out by the rules the step writes down, not by a reading. What the
job removes is the possibility of a step being *forgotten*, which is a different
thing from it being done well.

Three of the paragraphs below look like problems and are not, and the fourth is
the one check worth doing by hand.

**A red `ci` on the release commit is expected.** `docker/Dockerfile` pins
`digline==<the version being released>`, and the push-triggered `ci` fires
*before* the `pypi` job has uploaded it. So the image job fails, every time, on
the commit the tag points at. It self-heals: the `workflow_run` `ci` that
follows `publish` rebuilds it green. On 0.7.1 the failing build ran at 06:25:07
and the upload landed at 06:27:21. **Do not chase it, and do not re-tag for
it** — check that the follow-on run is green instead.

What changed is *which* red it is. It used to be `No matching distribution
found` from `pip`, which is the same sentence a typo'd pin produces. Now the
`Wait for every pinned version to be served to this runner` step fails first
and names the version and the shape of the absence, so the expected red and a
real defect no longer read alike. **If that step reports a project that has
never been published, that is not this race** — read it.

This red is the *short* one, and it belongs to the release commit. The days
between the version bump and the tag are the other window, and `ci` does not go
red through them: see *The window before the tag*. Dating the changelog heading
is what ends that window and hands the pins back to this race.

*Noted 2026-10-21, the three paragraphs above kept as written.* They do not
contradict step 3 of *The release commit is its own landing*. They presuppose a
tagged commit that also carries the bump of `docker/Dockerfile`, which was true
while the bump and the release were one commit. Since they are two pull
requests, the release commit touches nothing under `docker/`, and
`image-touched` in `ci.yml` skips it. It builds only where the diff against the
base touches `docker/`, `ci.yml` or `docker-publish.yml`, or where there is no
base. Measured on `v0.32.0` (`b2f423b`), `v0.32.1` (`0e3afe9`) and `v0.33.0`
(`79b38cc`, whose bump was #641): the image job was skipped on the
`merge_group` run and on the push to `main`, and built green on the
`workflow_run` `ci` after `publish`. Read off the condition and not measured: the
red is still there for a build with no base between the dated heading and
`publish`, such as the weekly schedule or a dispatch, and for a queue group in
which a pull request that touches `docker/` lands beside the release pull
request. The comment on the wait step in `ci.yml` carries the old sentence. It
is corrected after `publish`, because a change to `ci.yml` builds the image on
the release commit. *Corrected 2026-10-21: the comment now says what this
paragraph says.*

*Added 2026-10-21.* **On a release that moves the home capture, `docs` and
`glyphs` are red on the tagged commit, until the site's pull request lands.**
Both build digline.dev from this tree, and the site's build refuses a
`/start/` that does not show what `docs/assets/home/home.json` captured, so
every run on the release commit before that pull request lands keeps the red.
Neither is a required check, and neither is a reason to hold the tag. Measured
on v0.33.0's `79b38cc`. The `merge_group` run failed both jobs at 12:15Z and
the push run at 12:19Z, on *"home: /start/ does not show what was captured"*,
and digline.dev #215 moved `/start/` at 13:23:28Z. The `workflow_run` `ci`
that followed `publish`, on the same commit at 13:39Z, had both green.

**A red `docker-publish` on the release tag no longer means "re-run it".** It
used to: the job's own wait asked only about `digline`, from the runner, and
the build then installed four versions from inside a container. Re-running was
how it got past a plugin the index had not caught up on. The job now waits for
all four pins, so a red there is a failure to read rather than a button to
press again. Re-run it only after reading which version it names.

**One red still ends in a re-run, and v0.15.0 is its example:** the in-build wait
prints `served` for every pin and `pip install` in the same `RUN` then finds no
such version. On v0.15.0 that was the variant divergence under *The index race*,
which the wait no longer has. If it happens again, it is the one hypothesis left
there, and the diagnostic described there is built before the next tag. Re-run the failed jobs (`gh run rerun <id> --failed`). Then **read the log,
not the green**: `served` lines in both legs, `Successfully installed` with the
released versions, and all three tags on one digest.

**The example legs need a dispatch after the lock regen.** Two things
combine. `examples-from-pypi` is gated `if: github.event_name != 'push' &&
!= 'pull_request'`, so landing the lock commit — its pull request, and the push
to `main` its merge makes — does not run it; and the
`workflow_run` run that follows the tag checks out **the tag's commit**, which by
construction predates the lock regen. So that run's legs read the *old* version
and that is not a failure. On 0.8.0 two legs went red in that run for a second
reason worth knowing apart from the first: not a stale lock but a **propagation
race** — `rag` and `llamaindex` burned their six retries between 10:26:29 and
10:27:29 while the index still served `<=0.7.2`, and the other seven won the
same race by being scheduled seconds later. That second reason is now waited
out rather than retried past (see *The index race*), and the legs fail naming
the version if it genuinely never arrives. Same verdict either way: the
dispatch against `main` is the run that counts. Run it by hand against `main` once the locks are in:

```sh
gh workflow run ci.yml --ref main
```

**Every example that has a leg**, and the number is deliberately not written
here. It said `nine` for as long as there were nine; by v0.17.1 the dispatch ran
**eleven** while this section still said nine. A count in prose is a claim the
repository can contradict, and this one did no work the rule does not do — the
same argument that took `seven so far` out of `SECURITY.md` one file over. The
legs are whatever `examples-from-pypi` expands to: read the run, not this
sentence.

The examples that carry a `uv.lock` pin the exact version; the rest resolve at
install time. Regenerate every one of them — `ls examples/*/uv.lock` is the
list, and `.github/release_followup.py` reads the same glob — with `uv lock
--upgrade-package digline` in each, commit on a branch, land it through a pull
request, then dispatch against `main`. Do not work from a
list written here: this sentence named five for as long as five was right, and
`mcp-tools` arrived with a sixth that the ritual then skipped for a release.

Some of those locks pin a **plugin** as well, so a release that moves a plugin
needs `--upgrade-package <plugin>` beside `digline` or they come back naming a
plugin version that is no longer current. **Which ones is the same question as
which locks exist, and it has the same answer — look:**

```sh
grep -l 'name = "digline-anthropic"' examples/*/uv.lock
```

This sentence named three of them by hand until 2026-09-22, and they were the
right three. That is the point: so were the five above, until they were not.

**Dependabot moves only what a manifest declares, so a transitive dependency
never moves on its own.** Its weekly version updates (`.github/dependabot.yml`)
cover the root lock and every example lock, but they bump the packages a
`pyproject.toml` names and nothing beneath them; its automated security
updates, which would, are off for this repository (the
`automated-security-fixes` endpoint reads `enabled: false`). Measured on
urllib3: the release that fixed three advisories was on PyPI on 2026-09-15;
the version updates of 2026-09-28 (#183, #184) moved `ruff`, `langchain` and
the other declared packages and left urllib3 on the release before it, in the
root lock and in two example locks, for two weeks, until the alerts raised
nine entries on it. This step does not close that gap and was never meant to:
`uv lock --upgrade-package <name>` moves the package it names and keeps every
other pin where it was, and it names only digline and the plugins.

**An advisory on a transitive dependency therefore needs an
`--upgrade-package` that names it, and whoever triages the alert runs it.**
In its own pull request, as soon as the alert is judged — not riding the next
release, which would not move it — in every lock the alert lists:

```sh
uv lock --upgrade-package <dependency>   # in the root and in each example the alert names
```

Only the named package should move; read the diff before committing. When no
fixed release exists yet, or a parent's bound refuses it, there is nothing to
name — say so on the alert and leave it open. **An advisory with no patched
version can still have a release outside its range**: nltk's
GHSA-8mgp-746c-j5xp read `<= 3.10.3` with no `first_patched_version`, so
Dependabot raised nothing, and both locks were moved to 3.10.4 by hand on
2026-10-26 (#691).
*Before the tag: the alert list* is the backstop: an open Dependabot alert
with a fixed version is judged there, before the tag, if nobody did it sooner.

*(Worth trying next release: regenerate the locks **before** the tag.
They cannot resolve a version PyPI does not have yet, so it probably has to stay
a post-tag commit — but if a lock can be written against the version about to
ship, the dispatch stops being necessary.)*

**The approval is a person's click, and never a session's.** A session that
drives a release stops at the `[GATE]`, says the run is waiting for `pypi`,
and waits. The approval is given in the Actions tab by the person who owns the
account. A session never approves it through the API — no `POST` to
`pending_deployments`, not even when told "approve". An API approval is
recorded under that person's login, and nothing afterwards tells it apart from
their click. It is the one point of this file where somebody has to stop. If a
session clicks it, the gate becomes an automatic step with a person's name on
it, which certifies a decision nobody made. Ruled on 2026-09-30, at v0.24.0,
after a session offered to approve it.

**The counts come after the click, and they are owed.** They are:
- the files built, and the `twine check` lines that read `PASSED`;
- TestPyPI's selection, `publish` against `skip`;
- the `imported` line;
- the quickstart's calls.

*Amended 2026-10-04: the counts are now in front of the approver before the
click.* `publish.yml` writes them to the job summary, on the run's page where
*Review deployments* is, before the `pypi` job starts waiting. The build job
writes the `twine check` count. The `testpypi` job writes TestPyPI's
selection, the `imported` line, the quickstart's calls, and **PyPI's own
selection, asked before the gate**. That last one is new: the `pypi` job
selects only after the click, and TestPyPI's selection is against another
index with another history. Nothing races the click, because the summary is
written by the run and not reported by a session
(`.github/gate_summary.py`). **Not yet seen:** whether the summary shows
beside the button on this repository's page, and how a wait timer on `pypi`
would interact with its required reviewer. The next release is the test of
both.

The ruling below stands for what it rules: a session still reads the counts
from the logs of the finished `build` and `testpypi` jobs, which end before the
`pypi` job starts waiting, and records them. As written on 2026-10-02:

They are read from the finished jobs' logs. That takes longer than the click,
so they reach the approver after it, and the session does not hold the gate
open to read them first. **They are still owed.** The session reads them once
the approval is recorded and gives them to the approver. They then go into the
release's paragraph in *Status: what each path has proven*. A count that never
arrives is the failure, not a count that arrives after the click. A count that
does not match what the tag was meant to publish is read as a finding, as it
would have been before the click: the upload is spent by then, and that is the
same as on every release before this rule.

*Corrected 2026-11-02, the paragraph above kept as written.* Its clause *"once
the approval is recorded"* is restated: the session reads the counts from the
logs of the `build` and `testpypi` jobs, which end before the `pypi` job starts
waiting (`publish.yml:278`, `pypi` needs `testpypi`; `:143`, `testpypi` needs
`build`). It does not read the approvals record.

Ruled on 2026-10-02, at v0.26.0, after three releases in a row where the
approval came before the counts could. It came in an 11-second window that a
20-second poll never saw (v0.25.2), about 4 seconds after the wait (v0.25.3),
and 1 second after it (v0.26.0). Recording each time that the old order had not
worked was recording the same thing three times. The order changed instead.

**Whether the reviewer gate actually held is not visible in the run's green.**
A fast approval passes through `waiting` in seconds — on 0.7.1 it was **16** —
so any poll can miss it entirely, and a gate that fails open looks exactly the
same from the outside. That matters because it *has* failed open once, on
v0.5.0. The retrospective record answers it, and `release-followup` is what
reads it: `approvals_finding` in `.github/release_followup.py` reports whether
the `publish` run records an `approved`, beside a run with no gated environment
that must record none. The finding is printed in the job summary of every
`release-followup` run, and in the release's follow-up issue whenever the run
opens, rewrites or comments on one. The approval is Alessandro's click. **A
session does not call the approvals endpoint**, in any form and at any
release: it reads the gate's state from the run and its jobs.
The release's entry in *Status: what each path has proven* does not name who
approved, and does not point to a follow-up issue, which is opened only when a
check does not pass, so a release may have none.

*Changed 2026-11-02.* Until then this paragraph told the reader to read the
record with `gh api repos/digline/digline/actions/runs/<run-id>/approvals` and
to expect the approver's login.

**Unless the run was re-run.** `approvals` answers for the run's **latest
attempt**, and `gh run rerun --failed` makes a new attempt that has nothing to
approve. The re-run that *Signatures on the GitHub release* calls safe (safe for
what it uploads) therefore returns `[]` from then on, and the approval of
attempt 1 cannot be read again. v0.21.0 met it: the signatures job lost the
index race, the re-run made it green, and `release-followup` went from *records
an approved* at 10:12 to *records no approved* at 10:14 about a gate that had
held. **The deployment's states do not replace the record.** `testpypi` has no
reviewer and goes through the same `waiting → queued → in_progress → success`;
all that tells the two apart is how long `waiting` lasted, and a duration is
not an approval.

So `release-followup` keeps what it reads. A run that reads an approval uploads
it as the artifact `followup-approvals-<publish run id>` (90 days), and a run
that finds `publish` on attempt 2 or later with an empty endpoint reads the
newest one back. It accepts only a record of *that* run, from an *earlier*
attempt. With nothing kept, the line says the approval is **unreadable after a
re-run**, never that the gate did not hold, and stays unticked. v0.21.0 is that
case, because it predates the artifact: its reading lives in the log of
`release-followup` run 36311781707, and #149 was closed by hand with that line
quoted.

**Considered and refused, 2026-09-27: an attestation file.** It would be a
reviewed file in the repository saying, for a release, *the gate held, here is
the evidence*, and it would tick the line. It is the obvious proposal and it
will be made again, so here is why not. Once it exists, it is a written way to
say *trust me, it happened*, and it works for any line and any release. Today
it would be used for an honest case; in six months somebody in a hurry will use
it, and the file cannot tell the two apart. It also replaces the evidence with
an assertion exactly when the evidence is missing, which is when the evidence
matters most. A release whose reading was not kept is closed by hand, once,
with the reason written in the issue.


## Two failures already paid for

**A plugin wheel cannot resolve the core from the index on the tag that releases
them together.** `digline-anthropic` requires `digline>=0.1.3`, which is not
published yet at the moment the build job checks that each wheel installs on its
own. Hence `--find-links dist/` on those installs: the core is resolved from the
wheel built beside it, while the index stays reachable for `anthropic`, `openai`
and `boto3`.

**A loop that installs every wheel leaves only the last one installed.** "The
last one imports" is not the check anybody meant to write, so each plugin is
imported in a venv of its own, with the core wheel passed in explicitly.

## What is irreversible, and what is not

A version on an index can never be reused. That is why the `pypi` job sits
behind a required reviewer, and why a mistyped tag is the one mistake here with
no repair — the check that refuses a tag naming no package exists for that
alone.

Everything before PyPI is repeatable. A tag can be re-done on a fixed commit —
through the ruleset that protects it, by *Re-doing a tag*, and only on a commit
`main` contains: the run starts over, and whatever reached TestPyPI in the
meantime is skipped rather than re-uploaded.

`digline.dev` is rebuilt only on a `v*` tag. The site describes what the core
says — the quickstart, the format, `docs/` — and a plugin release changes none
of it.
