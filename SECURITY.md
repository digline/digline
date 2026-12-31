# Security

## Supported versions

**The latest release, and nothing else.** digline is alpha and moves quickly —
releases are weeks apart, not quarters — and a fix backported to a version
nobody is running is time not spent on the one everybody is. If you hit
something on an older version, please reproduce it on the current release
before reporting — and if you cannot upgrade far enough to try, say so in the
report and we will work out what to do.

## Reporting a vulnerability

Use GitHub's **private vulnerability reporting** on this repository:
[Security → Report a vulnerability](https://github.com/digline/digline/security/advisories/new).
It is enabled, it is private until we publish, and it keeps the whole exchange
in one place.

Please do not open a public issue for a vulnerability, and please do not send
it by email — a report that arrives in one person's inbox waits for that
person.

What to expect:

- an acknowledgement that a human has read it, not a receipt from a robot;
- a fix in the next release, or an explanation of why it is not one — see the
  scope note below, which rules out a whole category in advance;
- credit in the advisory and the changelog if you want it, and none if you
  prefer that. Say which.

There is no bounty. There is a fast reply and a name in the record.

## When a finding becomes an advisory

Not every security fix is an advisory, and a project that publishes one for
everything teaches its readers to skim them. The line here is **exposure**, and
it is drawn in one place:

- **A published advisory** — GitHub Security Advisory with a CVE, requested
  in the same click that publishes it — for a vulnerability that **shipped**:
  a released version, on an index somebody could install from, that a user
  could be hurt by. The list below is a copy, written out because nothing here
  can read it at build time; the source is this repository's own advisories,
  which `gh api repos/digline/digline/security-advisories` returns and the
  Security tab shows — ask that, not this paragraph, for how many there are.
  `.github/workflows/advisory-audit.yml` compares the two every Monday, and
  keeps an issue open while this file names one advisory fewer, or one more.

  **The CVE has no exception, and severity is not one.** It is what puts the
  advisory in front of somebody who depends on the package and never reads
  this repository, because a dependency scanner matches on it. An advisory
  without one is seen only by whoever comes looking. **The CVE is requested
  when the advisory is published. Assigning it is GitHub's, and an assignment
  may never arrive.** A request missed at publication is made afterwards, with
  `POST /repos/{owner}/{repo}/security-advisories/{ghsa_id}/cve`, which
  accepts an advisory that is already published. Whether a CVE was assigned
  is read from the advisory, not from this page.

  *Changed 2026-12-04 (P-1783).* This paragraph said *"An advisory published
  without a CVE is a mistake to repair: request one afterwards"*, which made
  an assignment GitHub never gave read as our omission.
  [GHSA-g25g-q7j3-jcgp](https://github.com/digline/digline/security/advisories/GHSA-g25g-q7j3-jcgp)
  had its CVE requested on 2026-10-02, as the next paragraph records, and on
  2026-12-04 it still had none. Read from the API that day, none of this
  repository's published advisories carried a CVE.

  *Written 2026-10-02, replacing "with a CVE where one applies".* That clause
  named no case where a CVE does not apply, and the eight advisories published
  under it all went out without one, the high one included. No decision not
  to request one was recorded anywhere. It was a rule not applied, not a
  precedent. CVEs were requested for all eight that day. If an advisory is ever
  about something no scanner could match, such as a workflow or the site, the
  exception is written then, with the real case in front of it.

  **Grouped by what the looking was aimed at, because those are not
  interchangeable and the grouping is meant to help somebody decide where to
  look next.**

  *Looking at what a release added* — the delta-pass, on 0.7.1 and 0.7.2:
  [GHSA-x56p-g933-6xx6](https://github.com/digline/digline/security/advisories/GHSA-x56p-g933-6xx6)
  (high, `digline-mcp` executing a suite from anywhere on disk),
  [GHSA-j878-2v6m-m4vx](https://github.com/digline/digline/security/advisories/GHSA-j878-2v6m-m4vx)
  (medium, reads outside the perimeter), and
  [GHSA-xrvr-5x82-w7g7](https://github.com/digline/digline/security/advisories/GHSA-xrvr-5x82-w7g7)
  (low, a credential in a target URL reaching stderr and a CI log); and the
  delta-pass over 0.12.0, fixed in 0.12.1,
  [GHSA-g25g-q7j3-jcgp](https://github.com/digline/digline/security/advisories/GHSA-g25g-q7j3-jcgp)
  (low, perimeter fields in comparison deltas); and the delta-pass over 0.21.0,
  fixed in 0.21.1,
  [GHSA-cf5q-xj23-cr2q](https://github.com/digline/digline/security/advisories/GHSA-cf5q-xj23-cr2q)
  (medium, the launch key of `digline view --allow-promote` staying usable in
  the browser's history); and the delta-pass over digline-bedrock 0.6.0, fixed in 0.6.1,
  [GHSA-j589-v38m-4pwh](https://github.com/digline/digline/security/advisories/GHSA-j589-v38m-4pwh)
  (low, an AWS account in verdict reasons, run files and reports); and the
  delta-pass over 1.1.1, fixed in 1.2.0 and digline-anthropic 0.9.1,
  [GHSA-v524-xvf5-jrf9](https://github.com/digline/digline/security/advisories/GHSA-v524-xvf5-jrf9)
  (medium, the recorder writing through a symlink committed in the store),
  [GHSA-mg7q-phfv-2g93](https://github.com/digline/digline/security/advisories/GHSA-mg7q-phfv-2g93)
  (medium, `digline record proxy` answering a web page), and
  [GHSA-v7r8-xg2j-wjx4](https://github.com/digline/digline/security/advisories/GHSA-v7r8-xg2j-wjx4)
  (low, the recorder and the proxy writing or printing a credential); and
  the delta-pass over 1.5.0, fixed in digline-mcp 0.11.1,
  [GHSA-333p-3wrq-vcc9](https://github.com/digline/digline/security/advisories/GHSA-333p-3wrq-vcc9)
  (low, `where` naming case ids under `--names project`); and the delta-pass
  over 1.11.0, fixed in 1.11.0,
  [GHSA-x4wm-c7hq-9f42](https://github.com/digline/digline/security/advisories/GHSA-x4wm-c7hq-9f42)
  (low, writes through a link planted beside a file digline replaces).

  *Looking at whatever a sentence had to be precise about* — the denominator
  article, fixed across 0.15.1 to 0.15.3,
  [GHSA-8c38-f965-cgww](https://github.com/digline/digline/security/advisories/GHSA-8c38-f965-cgww)
  (a gate raised from `fail` to `pass` reported as an improvement, where an
  unjudgeable case had shrunk the denominator under it).

  *Looking at what was already there* — the standing-code pass of 2026-09-23,
  fixed in 0.19.2 —
  [GHSA-m9mw-rwqm-g38r](https://github.com/digline/digline/security/advisories/GHSA-m9mw-rwqm-g38r)
  (medium, `digline register` creating and appending outside the store on the
  write that creates the register),
  [GHSA-qjqq-hrq4-rfgh](https://github.com/digline/digline/security/advisories/GHSA-qjqq-hrq4-rfgh)
  (medium, `digline view` comparing `Origin` against the request's own `Host`),
  and
  [GHSA-3q9c-qq5w-ff5m](https://github.com/digline/digline/security/advisories/GHSA-3q9c-qq5w-ff5m)
  (medium, `digline migrate` writing through a symlink committed in the store).

  **The third group is aimed somewhere the first cannot see, and the
  distinction earns its place here rather than in a changelog.** A delta-pass
  asks three questions of what a release *added*; the standing-code pass asked
  them of code no release had touched. Sixteen delta-passes and the
  advisories above had run before those three were found, and none of them reached any of the three — **not
  because they were done badly, but because a delta-pass looks at the delta by
  construction.** Each of the three lived in code that had been sitting still:
  a guard that exists but is not called from a call site added later, a check
  whose two inputs are both supplied by the attacker, a collector that skips
  the containment its sibling applies. A run of green delta-passes is evidence
  about deltas and about nothing else.

  The middle group is the least predictable of the three and the hardest to
  schedule: nobody set out to audit the denominator, somebody set out to
  **describe** it, and being made to write a sentence precisely is what turned
  up a gate that read `fail` as `pass`. It is here as a kind rather than as an
  anecdote, because "write down exactly what this does" is a way of looking,
  and it is the one that costs nothing to start.

- **A `Security` entry in the changelog, and no advisory**, for a finding our own
  process caught **before** it was exposed — the audit, the adversarial pass, the
  release delta-pass. There is no version to warn anybody off, and an advisory
  against a defect nobody could reach is noise in the one channel that must not
  become noise. It is still written down, in full, where the fix is.

The second category is not a lighter one. It is where the finding that never
reached anybody goes, and the changelog says what it was rather than that
something was hardened.

## Every severity argument names its reader

**A rule about how this file is written, taken from getting it wrong.** When a
finding is rated here — as an advisory or as a thing that does not need one —
the argument says *who is harmed*, in words, and that reader is checked against
the surfaces the finding actually reaches.

The one that failed said a gap was *"not a way in ... it changes what a human
believes they are looking at"*. Every clause was true of the character that had
been measured, and the class also contained characters no human can see at all,
on a surface whose reader had become a program holding tools. The argument was
not too weak; it was about somebody else. It stood for a release because
re-reading it looks like agreeing with it — the reasoning is sound, and nothing
in the sentence points at the assumption underneath.

So: name the reader, and name what they do with what they receive. A terminal
obeys. A browser renders. A person reviewing a baseline decides whether to
approve it. An agent acts. A finding that is harmless to one of them is not
thereby harmless, and a surface can gain a reader in a release without any of
the prose about it changing.

## The delta-pass

**A release that adds surface gets an adversarial pass over that surface before
the announcement round.** Not before the tag — before anyone is told to
upgrade. It is a standing rule, and `RELEASING.md` carries the procedure.

Three questions per new field or new entry point: *where does it cross a
boundary, who wrote the value, and what does a hostile value do there.*
Reproduce on the artifact that actually travels, not on the code that builds it,
and write the regression test so that it fails against the release just cut.

It has run on 0.7.1, on every minor release of 0.x since, on 1.0.0, and on
1.1.1, after its tag, where it found the three advisories 1.2.0 fixes. It ran
on 1.5.0, where it found the one digline-mcp 0.11.1 fixes, listed above. It
ran on 1.6.0 after its tag, over what the core changed since 1.5.3, and
found nothing that crosses the perimeter, so no advisory. And it ran
on 1.8.0 before its tag, over the surfaces added since 1.1.1: the
server `digline view` starts, with its three flags, the recording proxy, the
tools of `digline-mcp`, the readers of the documents a repository commits,
the loader of a `suite.toml`, and the paths each of them is given. It found
one thing, with no exposure and so no advisory: digline-bedrock built its
client when a suite was loaded, so a command that calls no model resolved the
AWS credentials, which digline-bedrock 0.11.0 corrects. What that pass did not
cover: `/promote`, the recorder's switch and an import under real load;
the extensions, the proposal's page and `digline suggest`; and the plugins
beyond the point where each is loaded. It ran on 1.9.0 before its tag, over
the surfaces added since 1.8.0, and found nothing that crosses the perimeter,
so no advisory. It found three errors, each corrected before the tag: a target
time that is not a finite, non-negative number, a journal's process id too
large for the system to look up, and one of 0. It ran on 1.10.0 before its
tag, over the surfaces added since 1.9.0, and found nothing that crosses the
perimeter, so no advisory. What it found was corrected before the tag: a
Bedrock profile written only in the credentials file stopped `run --check`
with an internal error, and a cases file that could not be read was taken
for an empty one or refused with an error that was not digline's. It ran on
1.10.1 before its tag, over the surfaces added since 1.10.0, `EachStep` and
what `compare` says of it, and found nothing that crosses the perimeter, so
no advisory. It ran on 1.11.0 before its tag, over the surfaces added since
1.10.1, the page that changes a proposal's numbers first. It found writes that
followed a link standing in place of a file, some of them present since 1.1.0,
and five errors in how a journal and a proposal are read, all corrected in
1.11.0. The writes that followed a link are
[GHSA-x4wm-c7hq-9f42](https://github.com/digline/digline/security/advisories/GHSA-x4wm-c7hq-9f42)
(low). It ran on 1.12.0 before its tag, over the surfaces added since 1.11.0, the
evidence a program hands back with kept results and the function that migrates a
suite first, and found nothing that crosses the perimeter, so no advisory. What it
found was corrected before the tag: a document that nests its values too deep
stopped a migration, and stopped a run with an internal error. A pass
that found something is in the changelog, beside the fix it led to. One that
found nothing often left no line there, and its report is kept in the
maintainers' notes, which are not public. The pass
over 0.7.1's four fixes found two more, shipped the
same day as 0.7.2. The pass over 0.8.0 found `resolved_model` travelling in
clear out of a redacted run — a boundary decided that morning and wrong by
lunchtime — and 0.8.1 went out before the announcements. Neither became an
advisory, by the rule above; both are in the changelog under `Security`.

## What the design already commits to

None of this is a promise made by this file. Each line is a decision written
down before the code, with the record that argued it — read those rather than
trust this summary.

- **No network call digline makes on its own.** The ones your suite configures,
  to your provider, are the only ones there are. No telemetry, no update check,
  no phone home (fixed decision 5 in `CLAUDE.md`, and the README's *Not a
  funnel*).
- **No digline object holds a credential.** A key is never a constructor
  argument that gets stored, never in a `Response`, never in `Score.metadata`,
  never in an error message, never in a `repr`. Each provider's own SDK reads
  it from the environment
  ([ADR 0004 §5](docs/adr/0004-every-plugin-is-a-target-and-a-judge.md)). From
  0.5.0 the declarative suite format refuses an `api_key` key **by name**,
  because a suite file is a file that gets committed
  ([ADR 0007](docs/adr/0007-the-declarative-suite-format.md)).
- **A custom endpoint is recorded as a host, never as a URL.** `base_url`
  becomes host and port — never the scheme, never the path, and never the
  userinfo, so `https://user:secret@gateway/v1` cannot carry a credential into
  a run by accident. It is also the one field redaction holds back, because a
  host describes the client's own topology
  ([ADR 0005 §2](docs/adr/0005-the-configuration-of-the-system-under-test.md)).
- **A declared price is withheld at a named endpoint, and that is declared
  for what it is.** A negotiated rate is the customer's commercial fact, not a
  credential, so it never prints in a redacted document, a `--json`, an MCP
  response or `digline log`. But the suite's `config_hash` is computed from it
  and travels in clear:
  **withholding a declared rate is a latch, not a constraint** — the value never
  prints, but the hash narrows it; a rate you cannot afford to narrow belongs in
  a Python suite, or at an unnamed endpoint
  ([ADR 0022 §6](docs/adr/0022-the-declared-price.md)).
- **The payload stays where it is born; the verdict travels.** What crosses a
  boundary is a name, a status, a score, a threshold — not the prompt, not the
  output, not the reason, and not an artifact unless the suite declared a
  `Disclosure` in code that says so
  ([ADR 0002](docs/adr/0002-three-worlds-and-where-the-data-lives.md),
  [ADR 0003](docs/adr/0003-artifacts-travel-only-when-the-suite-says-so.md)).
- **There is no server side to disclose to.** The baseline and the runs are
  files in your own repository, under `.digline/`. digline has no hosted
  service, no account, and no database on your machine outside the project you
  ran it in (fixed decision 2). A vulnerability in digline is a vulnerability
  in a program you ran locally, not in something holding your data.

## Advisories against a dependency

**A scanner reads the lock files, and a lock file is not what ships.** OpenSSF
Scorecard and Dependabot grade this repository by the root `uv.lock`, each
example's lock and the Maven poms, and Dependabot labels what it finds there
`runtime` whichever group it came from. A user installs a published package's
declared dependencies, resolved on their own machine. So an advisory against a
dependency is answered here by what ships, not by what was counted. Either
count can move with no commit here, the day an advisory is published. The scan
says which advisories are open today; this section says which of them we
declared, and why. Each one declared here is a row of
`.github/accepted_advisories.toml`, which the weekly dependency audit subtracts
from what osv-scanner finds in the locks, unless its entry says the locks moved
out of the advisory's range, and then it has no row.
`tests/test_accepted_advisories.py` holds the two to each other, and every lock
to the version an entry says it moved to.

- **nltk, [GHSA-8mgp-746c-j5xp](https://osv.dev/GHSA-8mgp-746c-j5xp): moved
  out of the advisory's range in both locks, and never shipped.** nltk arrives
  through `llama-index-core`, which the root lock holds for the `dev` group only
  and `examples/llamaindex` holds for its own run. No published package depends
  on it — not `digline`, not a plugin, not `pytest-digline`, not `digline-mcp` —
  and the Docker image does not contain it. **On 2026-10-26 both locks moved
  from 3.10.3 to 3.10.4** (#691), with `--upgrade-package` and by hand, because
  the advisory names no patched version and Dependabot does not raise it. Its
  range reads `<= 3.10.3`. The three commits and the three pull requests it
  cites are in nltk's `v3.10.4` and not in `v3.10.3`, read from GitHub's
  compare API; **the code of the fix was not read**, so that 3.10.4 removes the
  problem is the advisory's range and nltk's history, not something measured
  here. The weekly audit of 2026-12-21 listed the two rows of
  `.github/accepted_advisories.toml` as no longer found, and they went on
  2026-12-28: if a lock comes back into the range, the audit says so.
- **pillow, [GHSA-rr9w-vmjp-9cg9](https://osv.dev/GHSA-rr9w-vmjp-9cg9)
  (CVE-2026-137940): accepted in both locks, because no release fixes it, and
  never shipped.** The advisory's range takes in every release up to the latest,
  read on 2026-12-31. pillow arrives through `llama-index-core`, which the root lock
  holds for the `dev` group only and `examples/llamaindex` holds for its own
  run. No published package depends on it — not `digline`, not a plugin, not
  `pytest-digline`, not `digline-mcp` — and the Docker image does not contain
  it. It has a row for each lock, dated 2026-12-31. **Both rows go when a pillow
  outside the range is out and the two locks have moved to it**, or when
  `llama-index-core` no longer brings it. They lapse, and the question is open
  again, if a published package or the image ever takes pillow in.
- **PyJWT, ten advisories published on 2026-09-29: fixed in the lock, and not
  reached by anything digline runs.** PyJWT arrives through `digline-mcp` →
  `mcp` → `pyjwt[crypto]`, and the root lock now holds a fixed release. The
  floor is mcp's, and mcp still allows the affected releases, at its latest
  version and on its main branch alike, so an environment that already held an older PyJWT keeps it when `digline-mcp` is
  installed. The Docker image does not contain `digline-mcp`, and so has no
  PyJWT at all. `digline-mcp` serves over stdio, and the one module in mcp that
  imports PyJWT is the client-side OAuth credentials extension. **Measured on
  2026-09-30, with mcp 2.2.0:** a real stdio session — initialize, then the tool
  listing — imported no `jwt` module, and the same watcher caught eleven when a
  control imported the client extension. The session called no tool. A tool
  runs digline's own code, and nothing in digline imports PyJWT or mcp's
  client.

  **`digline-mcp` declares no PyJWT floor of its own, and that was decided,
  not missed.** A package's dependencies say what it needs to run.
  `digline-mcp` does not run PyJWT's code, as the measurement above shows, so
  a direct dependency on PyJWT would be a false statement about what it needs.
  It would also go on constraining users after the reason for it had gone.
  This ruling rests on that measurement. If `digline-mcp` ever serves over a
  transport that loads mcp's auth code, or mcp moves PyJWT onto the stdio path,
  the ruling lapses and the question is open again.

## Defects in a released package, declared

The section above answers for what a dependency ships. This one answers for
what a package of ours shipped with a defect in it: what the defect puts where,
who can reach it, and which release takes it out. It is written when the defect
is found, not when the advisory question is settled, so somebody who installed
the version can read it today.

- **digline 0.6.0 to 0.28.0, with digline-mcp 0.1.0 to 0.4.4: a case's data
  in a refusal returned to the MCP agent. Fixed in digline-mcp 0.4.5, with
  digline 0.29.0, which it requires.**
  Found by the delta-pass over 0.28.0 (F-1), and measured back to the
  server's first release on 2026-10-05.
  - **What crosses, and where.** When code a suite runs raises, digline
    refuses it with a sentence that carries the exception's message, and
    digline-mcp returns that sentence to the agent as the tool's answer. The
    suite's code wrote that message, or a library it calls did, and it can
    quote what it rejected. `int()`, `float()`, `date.fromisoformat()` and
    Pydantic's `ValidationError` all quote the value. A suite that raises with
    the row it rejected quotes the row, its `vars` included. The answer goes
    into a model's context, and from there into transcripts and caches nobody
    controls.
  - **By release.** Measured with a real MCP client over stdio, each server
    installed from PyPI:
    - **Since the first release** (digline-mcp 0.1.0, which requires
      `digline>=0.6.0`): a suite that raises one of digline's own refusal
      types, such as `UsageError`. The translation passes every refusal type,
      and it cannot tell one digline raised from one the suite raised.
    - **Since digline 0.24.0**: an `ImportError` raised while a suite loads,
      such as `raise ImportError(f"unusable row {row}")`. It does not cross on
      0.23.0.
    - **0.28.0 widened the class. It did not open it.** It made three
      additions. ADR 0041 §4.1, rule 3, extended the refusal to every exception
      a suite raises while it loads. §4.3 added a `SystemExit` raised then. And
      `refused_exit` added a `SystemExit` raised by a target while `run` is
      under way. Before 0.28.0, a `SystemExit` ended the server instead.
    - **Not measured: the releases between 0.6.0 and 0.23.0.** The range covers
      them because the behaviour was measured at both ends of that gap, not
      because each release was. The `ImportError` was not measured on 0.6.0.
  - **Who is exposed.** Someone using digline-mcp whose suite's code raises,
    with a message that carries case data. That code is the suite while it
    loads or, since 0.28.0, a target that calls `sys.exit()` during `run`.
  - **What it does not reach**, measured at `d786d6f`, on `main` after
    0.28.0, with a marker string planted in a case's `vars`:
    - **An answer, as opposed to a refusal.** A target that raises case by case
      makes an errored verdict, whose `reason` the MCP projection never
      carries. The marker was absent from the answer.
    - **A page `digline view` serves.** The suite loads once, before the server
      starts, so a suite that raises there gets no server, only the sentence on
      stderr. The four reading pages carried no marker. `/promote` was not
      measured.
  - **The command line.** It prints the same sentence, to the terminal or the
    CI log of whoever ran the command. That is inside the perimeter, and it
    printed the message before 0.28.0 too, as Python's own traceback does.
  - **What fixes it: digline-mcp 0.4.5, with digline 0.29.0.** Both are
    needed. digline 0.29.0 alone does not fix it: with digline-mcp 0.4.4 the
    message still reaches the agent, because 0.4.4 returns the refusal's whole
    text. digline-mcp 0.4.5 requires `digline>=0.29.0`, so it cannot be
    installed against a core without the repair. The repair is
    [ADR 0043](docs/adr/0043-a-message-digline-did-not-write.md) (#445, #462).
    - **What the agent receives now.** The exception's type, its location and
      the command that prints the traceback, and a sentence saying the message
      was left out. Who wrote a message is read from the frame that raised it,
      through every wrap, never from its type. A refusal digline wrote crosses
      whole, and so does the import system's own *"No module named 'x'"*.
    - **One site is declared rather than read from a frame.** `compile()` is a
      builtin, so its frame is digline's, and *"keyword argument repeated:
      <name>"* can quote a name written in a case. Its message never crosses,
      whatever the frame.
    - **The command line is unchanged.** It prints the whole sentence, for the
      person who ran the command.
  - **Published as
    [GHSA-x6w8-q92m-23h3](https://github.com/digline/digline/security/advisories/GHSA-x6w8-q92m-23h3)**,
    low, on 2026-10-05. Its range was corrected the same day from
    `>= 0.28.0` to `digline >= 0.6.0` and `digline-mcp >= 0.1.0`, and its
    patched versions are filled in when the releases above are on PyPI. No CVE
    had been assigned when this line was written. Read it from the advisory,
    not from here.

- **digline-bedrock 0.6.0, and every earlier release on the second route below:
  an AWS account in verdict reasons, written by the plugin. Fixed in 0.6.1.**
  Found by the delta-pass over 0.6.0, the day 0.6.0 was published.
  - **What it writes, and where.** Two refusals of a reply quote the model:
    a 1-hour cache write (new in 0.6.0), and a reply with no usage block
    (older). When the model is an **application inference profile**, it is
    an ARN, and an ARN carries the customer's twelve-digit AWS account. The
    plugin scrubs ARNs and accounts out of every error the API raises, but
    these two refusals are raised after that scrub. So the account reached,
    in clear:
    - every verdict's `reason` for the case;
    - the run file;
    - the HTML report.

    Measured: it did **not** reach a redacted run document or the
    `run_document` the wire builds for `--json` and MCP, which do not carry
    the `reason`. The terminal was not measured.
  - **Who is exposed.** A suite whose Bedrock model is an application
    inference profile ARN, priced with an explicit `pricing=`, as the
    package's README shows. The 1-hour route also needs a request that asks
    for the 1-hour cache, and the plugin's target sends none. The no-usage
    route needs only a reply without `usage`.
  - **What it does not reach: a committed baseline.** A run with a refused
    case is an errored run, and promotion refuses it (condition 3). That was
    measured with one case refused, and with one refused beside one that
    passed.
  - **What 0.6.1 does.** It scrubs both refusals the way the API's errors are
    scrubbed, and keeps their class. A test drives both through the driver
    and fails against 0.6.0.
  - **What it is not.** A suite that names an ARN as its model has that ARN
    in its run's `target_config`, and in a promoted baseline's, because the
    model is recorded as configured. That value is the suite author's own,
    written by them. It is not this defect, and 0.6.1 does not change it.
  - **Published as
    [GHSA-j589-v38m-4pwh](https://github.com/digline/digline/security/advisories/GHSA-j589-v38m-4pwh)**,
    low, on 2026-10-02, with a CVE requested in the same click. No CVE was
    assigned when this line was written. Read it from the advisory, not from
    here.

## Choices a scanner reads as gaps

**These are choices that were made, not gaps waiting to be closed.** Each
paragraph says what was chosen, what holds the risk in its place, and what a
scanner reads instead.

**Dependencies are pinned by the lock, the actions by commit and the image by
digest; pip's hash pinning is not added on top.** `uv.lock` pins every package
the project resolves, and every package that comes from the index carries a
SHA-256 for each of its files. Every GitHub Action a workflow uses is pinned by
its commit SHA, and the image's base by its digest. Hash pinning in pip would
be a second mechanism for what the lock already fixes, the versions and the
resolution, and two would have to be kept in step. Scorecard reads the missing
pip hashes as unpinned dependencies, and its findings on them are dismissed for
that reason.

**The image pins pip itself to an exact version.** `docker/Dockerfile` upgrades
pip to that version before it installs digline, because a pip nobody pinned
changes what the build resolves. `tests/test_docker.py` holds the pin to an
exact version, and requires the comment beside it to name what watches it. What
watches it is the weekly scan of the published image, `image-scan.yml`, which
scans the whole image and so reads that pip too. It uploads to Code scanning
with `--ignore-unfixed`. An advisory against that pip therefore appears there by
name only once a version fixes it, and until then it is a number in the scan's
counts. The comment in the Dockerfile says the same. Scorecard reads the shape
of this pin as an unpinned dependency, and that is the declared cost of the
choice.

**The image keeps pip, because a derived image installs its suite's
dependencies with it.** That is the recipe `docker/README.md` documents: an
image built `FROM` this one, which runs `pip install` for what its suite needs.
The scan also reports the packages pip carries inside itself: `pip/_vendor`
lists urllib3, setuptools and msgpack among them. Those copies are not updated
on their own, because pip ships them; they move when pip moves. The urllib3
that is installed is a distribution of its own, and is already at the version
that fixes what is reported against the copy inside pip. Removing pip would break the recipe, and whoever put it back
with `ensurepip` would get the pip the base bundles, which is older than the
one pinned here.

**No fuzzing harness runs.** Three of digline's inputs come from nobody it
trusts: what a target answers, since everything digline judges is a model's
output; the arguments an agent passes to the tools of `digline-mcp`'s server;
and the requests a browser sends to `digline view`. What holds them today is
refusal. The readers refuse what they cannot read rather than accept it, and a
test provokes **37 of the 43 places** where a reader raises its refusal. That
was measured with line coverage over the whole suite on 2026-10-28, at
`0168df79`; the other six are reached by no test. The delta-pass asks of every
new entry point who wrote the value and what a hostile value does there.
Fuzzing would cover the input space of the parsers that those tests do not
walk, and it does not run: that is a declared limit, not a closed choice.

**Nothing reaches `main` except through the merge queue, and nobody can bypass
the ruleset that says so.** Its bypass list is empty, and asked for the
maintainer's own account, the API answers `never`. No review is required. There is one
maintainer, and an approval of their own change would record a review that did
not happen. In its place are four required checks, the three `gates` and *The
old readers, built from their tags, where they may not skip*, which every pull
request has to pass on its way in.

**Every change is checked against the gates, not by a second person.** Two
things stand in for review, and both are enforced: the four required checks,
and the merge queue, which tests the combination before it lands. A third is a
discipline and not a gate: a test is not believed until a mutation makes it
fail. It is a rule in `CONTRIBUTING.md`, carried out by whoever writes the test,
and no check verifies that a change arrived with its mutation.

**One more reads low for a reason of its own**, and not by choice: Maintained,
in the section below.

## Scorecard checks that read low by construction

**Maintained reads 0 until 2026-11-24, whatever the activity.** OpenSSF
Scorecard gives its minimum score to any repository created in the last 90
days, before it counts a single commit or issue. This repository was created
on 2026-08-26 at 13:07:35 UTC, so the rule holds until **2026-11-24 at
13:07:35 UTC**. Until then, no number of releases or pull requests moves the
check. Read from `checks/evaluation/maintained.go` on Scorecard's `main`
branch on 2026-10-02, not from the exact release the workflow pins.

**The 0 is explained by this paragraph only while the report gives this
reason**: *"project was created within the last 90 days"*. After that date the
check counts commits, plus issues updated by a member of the project, over 90
days. About twelve of them score 10, so a low score is a finding again. A
report that gives any other reason for a 0, *"project is archived"* or a
count, is not covered here either.

## Out of scope

**The behaviour of the models you evaluate.** Prompt injection, jailbreaks and
unsafe output from a model under test are not vulnerabilities in digline, and a
report about them will be closed as out of scope — kindly, and with this
paragraph.

digline measures whether answers got worse. It does not defend the model, it
generates no attacks, and it has no opinion about what an answer should say. An
attack that works on your application is a finding about your application, and
the useful thing to do with it is exactly what the README says: turn it into a
`Case`, so the suite makes sure it never works again.

What *is* in scope is digline mishandling what it is given — a credential
leaking into a run, a payload crossing a boundary the suite did not open, a
path escaping the working directory, a suite file causing execution nobody
asked for.

**A race against the filesystem is also out of scope, and this is the one place
it is written down.** Every path digline checks is checked and then opened:
`resolve()` says where a name leads, and the `open()` that follows is a second
call. Between them the filesystem can change, and an attacker who can replace a
file or a symlink *during a run* can have a checked path read a different file.
We have reproduced it — swapping a symlink in a loop while runs executed won 4
times in 30 — and we are not going to close it.

The reason is the shape of the tool, not the difficulty of the fix. digline runs
inside a repository you control, and the capability that race needs — writing to
that repository while a run is in progress — is already the capability to edit
`suite.py`, which is code and executes. A threat model where the attacker can
win a millisecond race but not change the file digline is about to run is not a
model of anything real.

Two things make it visible rather than silent, and both are deliberate: the
artifact is recorded under **the key it actually resolved to**, so a run that
read `../outside/secret.txt` says exactly that in its artifact section and in
every report built from it; and artifacts are hashed, so the same declared file
reading differently between two runs shows up as a change rather than as
nothing. A race that wins still leaves its name in the record.

What is **not** out of scope, and was fixed in 0.7.2, is a path that escapes
without any race at all — a symlink sitting in the store, checked once, read
once, no timing involved. The line is whether digline can tell: it can see where
a name leads at the moment it looks, and it is answerable for that.

## Closed: text that is never language is neutralised

**This section used to say bidirectional controls were open, and it argued that
they did not matter very much. The measurement — made by the 0.19.0 delta-pass,
whose subject was something else — was right, and the argument was wrong.** Both are kept here, because a reader who acted on the old sentence
deserves to see what replaced it and why.

### What is fixed

`report.visible()`, `core.json_visible()` and `report.escape()` now neutralise
the characters that are **never language**, listed once in
`core.NEVER_LANGUAGE`: the bidi embeddings and overrides U+202A–U+202E, the
interlinear annotation characters U+FFF9–U+FFFB, and the tag block
U+E0000–U+E007F. Each is written as its escape text — `\u202e`, `\U000e0041` —
so every surface shows that something was there.

0.10.1 closed DEL and the C1 block against a terminal; this is the range that
was never in that scope, and it is closed now for a reader that did not exist
then.

The rest of the `Cf` category is deliberately untouched, and the distinction is
the fix rather than a caveat. U+200E/U+200F and U+061C set direction in ordinary
Arabic and Hebrew prose; U+200C/U+200D carry meaning in Indic scripts and hold
emoji sequences together; U+2066–U+2069 are the isolates Unicode recommends
*instead of* the deprecated overrides. Neutralising the category would corrupt a
report rendered in a language this project exists to serve. The tests hold both
halves: eleven characters must be neutralised, five must survive, and a
ZWJ family emoji must come through every surface intact.

### The argument that was wrong

The old section said, of U+202E:

> *"It is **not** a way in. It moves no payload, crosses no boundary, and reads
> no file it was not given: it changes what a human believes they are looking
> at."*

That is true of U+202E and it was never the whole class. **The tag block does
not deceive a human at all — it is invisible to every surface here — and the
reader it addresses is an agent holding tools.** Since 0.15.0 `digline-mcp`
renders through `digline.wire`, and `core/text.py` had already written down what
that surface is for: *"a terminal is very often what reads the program's output
next"*. The reader changed and the argument did not follow it.

Measured rather than asserted: an invisible 49-character instruction spelled in
the tag block, embedded in a `case_id`, survived `redact()` with nothing
disclosed and arrived intact at all five surfaces — the run document, the
comparison JSON, the HTML report, a terminal line, and `--json`. A reviewer
reading the committed baseline saw `capital-of-italy`.

So the old sentence fails in its own terms. It still moves no payload, crosses
no boundary and reads no file. What it moves is an **instruction**, into the
context of the one reader that acts on instructions — and "not a way in" was a
claim about a human reader, made on a surface built for a machine one.

### What this cost, and the rule taken from it

The gap was found by a delta-pass whose subject was something else, recorded
here honestly, and then left open for a release on an argument about who was
reading. The lesson is not that the measurement was insufficient — it was
exact — but that **a severity argument has to name its reader**, and this one
named the wrong one for a surface that had gained a new reader in the meantime.
