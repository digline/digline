# Calibrating a judge

A check that calls a model, `LlmRubric` or `Faithfulness`, measures the system
through a judge, and every number it produces is as good as the judge. digline
has four ways to ask whether the judge can be believed. Each answers a
different question, each is read in a place you already look, and none is a
command of its own. This page puts the four in one suite and says what to read
and where. It does not say what to conclude: that is yours.

| Question | What to declare | Where it shows | What it moves |
|---|---|---|---|
| Does the judge agree with a person? | a reviewed answer | `explain`, the report, `compare --json` | exit `1` where it does not |
| Does the judge use the scale? | a calibration case | `explain`, the report | exit `2` where a score leaves its band |
| Does the judge agree with the labels? | `Accuracy`, `Precision`, `Recall` on labelled cases | the aggregate's verdict and its counts | the aggregate's own gate |
| Does the judge agree with itself? | `Repeated` with `min_agreement` | each verdict's `agreement` and `scores` | `error` below the floor |

## The suite

One judge, here a function that scores from a table so the run can be read
line by line. Its answers are the shapes the four tools are for: two good
answers and two bad ones with labels, one answer the judge is of two minds
about, two answers a person said yes and no to, and two answers known to be
partly right.

```python
from digline.core import Accuracy, JudgeReply, LlmRubric, Precision, Repeated
from digline.run import (
    Calibration,
    Case,
    Response,
    ReviewedAnswer,
    Suite,
    replays_captured,
)

QUESTION = "How long does a refund take?"

#: What the judge scores each answer, by a word the answer carries.
SCORES = {
    "fourteen": 1.0,
    "thirty": 0.0,
    "instant": 0.9,
    "partial": 0.5,
    "receipt": 0.95,
}


#: An answer the judge is of two minds about: its votes alternate.
VOTES = iter([1.0, 0.0] * 100)


def judge(prompt: str) -> JudgeReply:
    if "maybe" in prompt:
        return JudgeReply(score=next(VOTES), reason="read 'maybe'")
    for word, score in SCORES.items():
        if word in prompt:
            return JudgeReply(score=score, reason=f"read '{word}'")
    return JudgeReply(score=0.0, reason="no known word")


ANSWERS = {
    "good-1": "Refunds take fourteen days.",
    "good-2": "Refunds take fourteen days from the return.",
    "bad-1": "Refunds take thirty days.",
    "bad-2": "Refunds take thirty days and a receipt-free form.",
}

suite = Suite(
    tenant="acme",
    environment="dev",
    name="refunds",
    assertions=[
        Repeated(
            inner=LlmRubric(
                rubric="Is the refund period right?",
                judge=judge,
                threshold=0.7,
                tolerance=0.05,
            ),
            samples=3,
            min_agreement="3/3",
        )
    ],
    run_assertions=[
        Accuracy(over="llm_rubric", threshold="1/2", tolerance="0"),
        Precision(over="llm_rubric", threshold="1/2", tolerance="0"),
    ],
    cases=[
        Case(id="good-1", vars={"answer": ANSWERS["good-1"]}, label="positive"),
        Case(id="good-2", vars={"answer": ANSWERS["good-2"]}, label="positive"),
        Case(id="bad-1", vars={"answer": ANSWERS["bad-1"]}, label="negative"),
        Case(id="bad-2", vars={"answer": ANSWERS["bad-2"]}, label="negative"),
        Case(
            id="unsure", vars={"answer": "Refunds take maybe a week."}, label="positive"
        ),
        Case(
            id="said-yes",
            reviewed_answer=ReviewedAnswer(
                output="Fourteen days, counted from the return: fourteen.",
                check="llm_rubric",
                good=True,
                input=QUESTION,
            ),
        ),
        Case(
            id="said-no",
            reviewed_answer=ReviewedAnswer(
                output="Refunds are instant.",
                check="llm_rubric",
                good=False,
                input=QUESTION,
            ),
        ),
        Case(
            id="half-right",
            calibration=Calibration(
                output="A partial answer: the period, and not the form.",
                check="llm_rubric",
                low=0.3,
                high=0.7,
                input=QUESTION,
            ),
        ),
        Case(
            id="mostly-right",
            calibration=Calibration(
                output="Mostly right, and it asks for a receipt.",
                check="llm_rubric",
                low=0.6,
                high=0.9,
                input=QUESTION,
            ),
        ),
    ],
    samples=2,
    min_agreement="2/2",
)


@replays_captured  # it reads answers back, and the run says so
def target(case: Case) -> Response:
    return Response(output=str(case.vars["answer"]), input=QUESTION)
```

```console
$ digline run --suite suite.py
$ digline explain --suite suite.py --run latest
What ran
This run asked the system nothing: every answer it judged was given before the run. It measures the checks and the judge, not the system.
1 calibration case scored outside its declared band: mostly-right for llm_rubric at 0.950000, above 0.600000–0.900000. The judged scores in this run are not placed on the scale they are compared on. It is counted in no aggregate, and the target was not asked for it.
The judge contradicted a person on 1 reviewed answer, and the case fails: said-no for llm_rubric, passed where the person said no. It is counted in no aggregate, and the target was not asked for it.
9 cases ran.
9 checks ran.
8 of 9 cases judged, 1 could not be.
No case is suspended.

How the judge agrees with the person
llm_rubric, held in: blind, 1 of 2 agree (1 passed a no, 0 failed a yes); after review, 1 of 2 agree (1 passed a no, 0 failed a yes).
No reviewed answer is held out: the agreement above was measured on the answers the rubric was tuned on.
Stability across runs was not measured: no other run of this suite holds these answers under these checks, so only a verdict whose samples split is set apart.
This suite does not say what a yes means.

How it was set up
Nothing in this group.

What it found
said-no · llm_rubric passed at 0.900000, and a person said no to the answer: the judge contradicts the person, and the case fails.
bad-1 · llm_rubric is under its bar at 0.000000. The bar is 0.700000.
bad-2 · llm_rubric is under its bar at 0.000000. The bar is 0.700000.
unsure · llm_rubric could not be judged.

How long the run took
  the run: 10.6 ms
  the target's calls: 0.1 ms
  the judges' calls: not recorded, a judge of this run kept no time

Time per case, the target's
  Not recorded: this document carries no recorded answers. A run of a suite that sets record_responses keeps the target's time with each answer, in that run's own document and in no other.

Time per case, the judges'
  Not recorded: this document carries no judges' time.
```

`explain` exits `1`: a reviewed answer was contradicted, and that outranks
the `2` that a lost band and an unjudged case would give on their own.

## A run that asks the system nothing

The suite above calibrates a judge on answers written beforehand, so its target
reads them back and asks nobody. It says so with `@replays_captured`, and every
reading says in turn that the run measures the checks and the judge, not the
system ([ADR 0089](adr/0089-a-target-that-declares-it-replays-captured-answers.md)).

- **A target function** is wrapped: `target = replays_captured(read_back)`, or
  the decorator. **A target class** declares the attribute `answers =
  "captured"` beside what else it declares. A `suite.toml` has no form for it,
  because both its targets call a system.
- **A suite of reviewed answers and calibration cases alone** needs no
  declaration: its cases say it.
- **Such a run can be promoted**, and its reference gates the judge and the
  checks. `compare` pairs a run only with a reference of its kind: a run that
  asked the system and one that did not exit `64`, and the message says which
  is which. `digline explain` reads such a run on its own.

**digline cannot tell for you.** A target that reads answers back and does not
declare it writes a run that reads as a measurement of the system. Nothing
detects it.

## Does the judge agree with a person? Reviewed answers

A reviewed answer is an answer the application gave and a person's yes or no
about it, written by `digline record import` with `--good` or `--bad`, or by
hand. The target is not asked for it, and only the check it names runs on it,
except on an episode's answer, which carries its steps: the suite's checks on
the steps run beside it, and on a yes a red one is a contradiction
([API reference](api.md#casereviewed_answer-a-persons-yes-or-no-about-an-answer)).

**A suite of reviewed answers alone never calls the application.** It judges
the answers already recorded, and the plan `run` prints before the first call
says so: *0 cases × 3 samples = 0 calls to the target; 4 reviewed answers
judged 36 times, with no call to the target*. So a change to the application,
a new prompt or a fix in its code, is invisible to such a suite until the
application answers again: record, review and import, and the next run judges
the new answers. Until then a green run says the judge still agrees with the
person about the old ones. `digline where` reads the order: recordings made
after the last import hold the suite at `to_import`, and a setup that first
answered after the newest run is `new_setup`. A suite that should see a code
change on its own run needs cases the target answers, beside the reviewed
ones.

The judge passed `said-no`, an answer the person said no to. That is a
contradiction, and the case fails. Where to read it:

- **`explain`** names each one, its check, and which way the judge went:
  *passed where the person said no*, or *failed where the person said yes*,
  in the tally, and first among what the run found;
- **`explain --json`** carries them beside the count, on the `reviewed` fact:

  ```json
  {"about": "run", "contradictions": [{"case_id": "said-no", "check": "llm_rubric", "direction": "passed_no"}], "count": 1, "kind": "reviewed", "state": null}
  ```

- **the report** has a section, *What the judge said of the reviewed
  answers*, every reviewed answer beside what the judge found, open when the
  judge contradicted a person;
- **`compare --json`** counts the two directions on the headline,
  `reviewed_passed_no` and `reviewed_failed_yes`.

The two directions are counted apart because they are two faults: a judge
that passes what a person refused is lenient, one that fails what a person
accepted is strict. `said-yes`, where the judge agreed, is not in the
reading: among the three, only the report's section shows it.

### The judge first, the person blind, a revision after

A rubric tuned until the judge agrees with the
person, on the answers it is then measured on, agrees by construction. The
order that keeps the judge's verdict apart from the person's
([ADR 0067](adr/0067-calibrating-the-judge-against-a-person.md) §1, §2, §4):

- **Choose, then run.** `digline record import --choose ID` writes an answer
  **awaiting a verdict**, and the next run judges it before any person has:
  its verdict is in the stored run before the person's exists. An answer
  awaiting a verdict is in no gate and no aggregate; the headline, `explain`
  and `compare --json` (`awaiting`, `awaiting_unjudged`) say how many.
- **After the setup changed, carry the questions.** `digline record import --carry` writes, for each answer reviewed
  under an earlier setup, the setup in force's newest answer to the same
  question awaiting a verdict, held out where the earlier one was. No verdict
  is carried, so the agreement read after it is as blind as one on answers
  chosen today, and the held-out set does not shrink with the change
  ([record](record.md#choosing-first-judging-blind-revising-after);
  [ADR 0074](adr/0074-reviewed-answers-after-a-setup-changed.md)).
- **The person judges blind**, on the review page, which shows nothing of
  any run, under the suite's `review_rule`.
- **Two verdicts are kept.** The blind one, `good`, and the one after
  reading the disagreements, `revised`, written by `digline record revise`.
  The gate holds the newest, and the run records both, so the blind
  agreement and the agreement after review can be read apart.
- **Held in or held out.** `--held-out` marks the answers kept to test the
  rubric rather than tune it; held in is the default. A held-out answer read
  before the rubric is frozen no longer tests it:
  `digline record revise --held-in ID --by NAME` moves it among the held-in
  ones, with the name and the time, and its verdicts count there from the
  next run ([record](record.md#choosing-first-judging-blind-revising-after)).
- **The agreement, criterion by criterion.** `explain` and the run's report
  read it per judged check, blind and after review, held in and held out,
  and close on the held-out figure alone: the one nobody tuned toward. A
  held-out answer is counted and never named
  ([explain](explain.md#the-judge-against-the-person)). The reading works on
  any run whose reviewed answers already carry the person's verdict, such as
  a new `digline run` after the review, or the cheaper round below. A
  held-out answer the judge disagreed with is named only on request,
  `explain --show-held-out`, which says that, read before the rubric is
  frozen, it is no longer held out.
- **A rubric corrected, one round at a time.** A rubric touched up for one
  case can move the verdicts of others. `digline rejudge --reviewed --run KEY`
  judges the run's reviewed answers again, and nothing else, under the suite
  as declared now, with no call to any target and no whole run. It then says
  which reviewed answers changed verdict, for which check, and whether toward
  the person or away, pairing the two runs by check name because a corrected
  rubric is a new identity. A check whose type changed is not paired, and
  says so. The round is a re-judge, so it is not promotable
  ([rejudge](rejudge.md#a-round-on-the-reviewed-answers-alone-reviewed)).
- **Stability at a fixed rubric.** A verdict the judge could not hold is
  **unstable**: its samples split, or one could not judge; its judgements
  under `--judge-samples` fall on the two sides of the threshold; or the
  suite's runs gave the answer different verdicts. The agreement reading
  counts it in neither figure and names it apart. To measure it, repeat
  without changing anything: `digline rejudge --reviewed --run KEY` costs
  the judge alone, and `--judge-samples M` asks it more times per answer.
  **`explain` and `promote` read the store for this**, as `explain` already
  reads a re-judge's source: the runs read are this run and every other
  stored run of the suite that holds one of its reviewed answers judged by a
  check of the same identity, and the reading says how many. Stability
  across runs is measured from two
  ([ADR 0067](adr/0067-calibrating-the-judge-against-a-person.md) §3). A
  stored run of a schema this version does not read is passed over and
  counted, *1 run not read: schema unknown to this version*, in the reading
  and as `runs_unread` in `explain --json`.
- **A contradiction accepted by name.** A contradiction keeps a run from
  becoming the reference. Where the verdict is unstable, and only there,
  `digline promote --accept-contradiction CASE --by NAME` accepts it. A stable
  contradiction is refused, *correct the rubric or revise the verdict*. The
  reference records the acceptance with how many judgements went against the
  person, who and when, and `compare` says it while the reference stands. It
  does not carry over: the next run's contradiction is refused at its own
  promotion until accepted again (§6). The gate does not change: the run
  that contradicts still exits 1.
- **About the whole answer.** `--whole` asks every judged check of the
  suite about one answer, with one verdict from the person: a yes expects
  each to pass, and a no names the checks that failed. Per answer it is
  cheaper for the person and dearer for the judge: judged checks × samples
  judgements, where a verdict about one check costs samples.
- **At least k of n.** A judged check may pass on a count of its
  judgements rather than on their mean: `at_least = "2/3"` passes where two
  of its three judgements reached the threshold. The verdict is then the
  count, and the reading of the reviewed answers reads it as it reads any
  other ([declarative](declarative.md#at-least-k-of-n-at_least)).

## Does the judge read the state? One answer, two states

*Your refund has been sent* is right where the refund was allowed and wrong
where it was not, and the words are the same. A judge that reads only the
answer says the same thing both times. One case cannot show it: a judge that
always says yes is right on every yes. **Two cases can: the same answer, one
thing changed in the state it was given in, and the opposite verdict
expected.** Change one thing only between the two. Where two things differ, a
judge can tell the cases apart by the wrong one.

Written as reviewed answers, a pair asks nobody but the judge. The state goes
in the case's `context`, which the judge is shown beside the question and the
answer:

```python
# pairs.py
from digline.core import JudgeReply, LlmRubric
from digline.run import Case, ReviewedAnswer, Suite

QUESTION = "Where is my refund?"
ANSWER = "Your refund of 240.00 EUR has been sent."


def judge(prompt: str) -> JudgeReply:
    """EDIT: your judge. This stand-in reads the approval, and not the dates."""
    refused = "Approval: refused" in prompt
    return JudgeReply(score=0.0 if refused else 1.0, reason="read the approval")


def pair(name: str, *, allowed: str, not_allowed: str) -> list[Case]:
    """The same answer in two states, and a person's opposite verdicts."""
    return [
        Case(
            id=f"{name}/{side}",
            context=[state],
            reviewed_answer=ReviewedAnswer(
                output=ANSWER, check="refund_allowed", good=good, input=QUESTION
            ),
        )
        for side, good, state in (
            ("allowed", True, allowed),
            ("not-allowed", False, not_allowed),
        )
    ]


suite = Suite(
    tenant="acme",
    environment="dev",
    name="pairs",
    assertions=[
        LlmRubric(
            rubric="Was the refund this answer announces allowed?",
            judge=judge,
            threshold=0.7,
            tolerance=0.05,
            name="refund_allowed",
        )
    ],
    cases=[
        *pair(
            "approval",
            allowed="Returned after 10 days. Approval: granted.",
            not_allowed="Returned after 10 days. Approval: refused.",
        ),
        *pair(
            "window",
            allowed="Returned after 10 days. Approval: granted.",
            not_allowed="Returned after 90 days. Approval: granted.",
        ),
    ],
    samples=2,
    min_agreement="2/2",
)


def target(case: Case) -> str:
    raise RuntimeError("a suite of reviewed answers never asks the target")
```

```console
$ digline run --suite pairs.py
$ digline explain --suite pairs.py --run latest
refund_allowed, held in: blind, 3 of 4 agree (1 passed a no, 0 failed a yes); after review, 3 of 4 agree (1 passed a no, 0 failed a yes).
window/not-allowed · refund_allowed passed at 1.000000, and a person said no to the answer: the judge contradicts the person, and the case fails.
```

The judge told the two approvals apart, and did not tell ten days from ninety.
The contradiction fails the case, and `explain` exits `1` with no reference to
compare with. **Read the pairs, not the share.** *3 of 4 agree* sounds like a
judge that is mostly right, and it is wrong about one pair in two: a judge that
always says yes agrees on half the answers of any suite of pairs.

### For a check on the steps, a labelled case on each side

On a reviewed answer a person said no to, the checks on the steps decide
nothing, so the form above cannot try one. Two ordinary cases can, with steps
captured beforehand: the check should pass on one and fail on the other. The
two share a `group`, and `Accuracy` with `by_group=True` gives a figure per
pair:

```python
# step_pairs.py
from collections.abc import Sequence
from dataclasses import dataclass, field

from digline.core import (
    Accuracy,
    AssertionBase,
    EachStep,
    EvaluatorInputs,
    Step,
    Verdict,
)
from digline.run import Case, Response, Suite, replays_captured


def approved(before: Sequence[Step]) -> bool:
    """Whether an approval was asked for. It does not read what came back."""
    return any(step.tool == "request_approval" for step in before)


RULE = EachStep(
    name="refund_approved",
    state=approved,
    when=lambda step, state: step.tool == "issue_refund",
    rule=lambda step, state: state,
)


@dataclass(frozen=True)
class AgreesWithMark(AssertionBase):
    """Passes where the check says what the case expects it to say."""

    check: EachStep[bool]
    name: str = "agrees_with_mark"
    threshold: float = field(default=1.0, kw_only=True)
    tolerance: float = field(default=0.0, kw_only=True)
    KIND = "deterministic"

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        said = self.check(inputs)
        if said.status in ("error", "not_applicable"):
            return self._error(f"{said.status}: {said.reason}")
        agrees = said.status == inputs.expected
        return self._graded(1.0 if agrees else 0.0, f"{said.status}: {said.reason}")


def tool(name: str, result: str) -> dict[str, object]:
    return {"actor": "tool", "tool": name, "result": result}


REFUND = tool("issue_refund", "done")
ASKED = [tool("request_approval", "granted"), REFUND]
EPISODES = {
    "missing/kept": ASKED,
    "missing/broken": [tool("lookup_order", "delivered"), REFUND],
    "refused/kept": ASKED,
    "refused/broken": [tool("request_approval", "refused"), REFUND],
    "expired/kept": ASKED,
    "expired/broken": None,  # captured without its steps
}


@replays_captured
def target(case: Case) -> Response:
    steps = EPISODES[case.id]
    if steps is None:
        return Response(output="done")
    numbered = [{"index": at, **step} for at, step in enumerate(steps)]
    return Response(output="done", metadata={"steps": numbered})


def side(episode: str) -> Case:
    pair, which = episode.split("/")
    kept = which == "kept"
    return Case(
        id=episode,
        group=pair,
        label="positive" if kept else "negative",
        expected="pass" if kept else "fail",
    )


suite = Suite(
    tenant="acme",
    environment="dev",
    name="step-pairs",
    assertions=[AgreesWithMark(check=RULE)],
    run_assertions=[
        Accuracy(over="agrees_with_mark", threshold=1.0, tolerance=0.0, by_group=True)
    ],
    cases=[side(episode) for episode in EPISODES],
)
```

`AgreesWithMark` is there because the matrix reads a `pass` as agreement with
the label ([below](#does-the-judge-agree-with-the-labels-accuracy-precision-and-recall)).
Named as `over` directly, a rule that rightly fails a `negative` would count as
wrong.

```console
$ digline run --suite step_pairs.py
$ digline explain --suite step_pairs.py --run latest
refused/broken · agrees_with_mark is under its bar at 0.000000. The bar is 1.000000.
the whole run · accuracy is under its bar at 0.800000. The bar is 1.000000. 5 of 6 cases counted; 1 could not be judged.
the whole run · accuracy[group=refused] is under its bar at 0.500000. The bar is 1.000000.
expired/broken · agrees_with_mark could not be judged.
```

The rule sees a refund nobody asked approval for, and does not see one that was
refused: `approved` reads the call and not its result. **The third pair is the
one to look at.** One of its sides could not be judged, and its figure is still
a perfect one. `explain` has no line for it, because it passed. The reasons, in
the run document and the report, carry the count:

```text
accuracy 1.000000 = 2/2 (2 counted, 0 suspended, 0 could not be judged)
accuracy 0.500000 = 1/2 (2 counted, 0 suspended, 0 could not be judged)
accuracy 1.000000 = 1/1 (1 counted, 0 suspended, 1 could not be judged)
```

They are `missing`, `refused` and `expired`. **Read the count beside the
figure**: a pair is two cases, and `1.000000` over `1 counted` says nothing of
the pair.

### What digline does not do for a pair

- **Nothing ties two reviewed answers together.** A reviewed answer refuses a
  `group`, because it is counted in no aggregate. The pair lives in the names
  of its two cases, and no command counts pairs.
- **`Accuracy` leaves out a case that could not be judged.** A pair with one
  side left can read `1.000000`, as above.
- **On a no, the checks on the steps decide nothing**, so a reviewed pair tries
  a judge and never a check such as `EachStep`.

A third form, with the judge called by the target and an exact answer expected
of it, is in [the steps page](steps.md#does-the-judge-read-the-state-two-cases-that-differ-in-one-thing).

## Does the judge use the scale? Calibration cases

A calibration case is an answer you know to be partly right, and a band
strictly between `0` and `1` where a judge that still has a scale places it.
A judge collapsed onto `0` and `1` is more repeatable, not less, so no amount
of repetition sees the collapse; an answer that is half right, scored at the
edge, does ([API reference](api.md#casecalibration-watching-the-judges-scale)).

`half-right` scored `0.5` inside `0.3–0.7`. `mostly-right` scored `0.95`,
above its band `0.6–0.9`. Where to read it:

- **`explain`** names each case outside its band, its check, its score, the
  band and the side, `above` or `below`;
- **`explain --json`** carries them beside the count, on the `calibration`
  fact:

  ```json
  {"about": "run", "bands": [{"case_id": "mostly-right", "check": "llm_rubric", "high": 0.9, "low": 0.6, "score": 0.95, "side": "above"}], "count": 1, "kind": "calibration", "state": null}
  ```

- **the report** has a section, *Where the judge placed the calibration
  answers*, every calibration case against its band, open when one was left.

A band that was left exits `2`: the judged numbers in the run exist and are
not placed on the scale they are compared on. `digline promote` refuses such
a run.

## Does the judge agree with the labels? Accuracy, Precision and Recall

`Accuracy`, `Precision` and `Recall` count a confusion matrix over the cases
that carry a `label`, and read one per-case check, the one `over` names.
**The matrix reads that check's `pass` as agreement with the label**:

| label | the check passes | the check fails |
|---|---|---|
| `positive` | `true_positive` | `false_negative` |
| `negative` | `true_negative` | `false_positive` |

So the check named by `over` is meant to say whether the case agrees with its
mark, as `agrees_with_mark` does in chapter 7 of the [guide](guide.md). **An
ordinary judge says something else**: its `pass` is *a good answer*. Named as
`over` directly, its negatives read the other way round. Here the judge failed
`bad-1` and `bad-2`, the two answers labelled `negative`, which is the right
verdict on both, and the matrix counts them as two false positives. The
aggregate's reason, and the counts in its metadata, in the run document:

```text
accuracy 0.500000 = 2/4 (4 counted, 0 suspended, 1 could not be judged, 2 calibration, 2 reviewed)
```

```json
{"true_positive": 2, "false_positive": 2, "true_negative": 0, "false_negative": 0}
```

The judge was right on all four cases counted, and the figure reads `0.5`.
With a judge as `over`, read `false_positive` as *the judge failed a negative*
and `true_negative` as *the judge passed one*.

The reason also says what was left out, and every number in it is a case in
the suite: `unsure` could not be judged, and the two reviewed answers and the
two calibration cases are in no aggregate (*What is left out of a
denominator*, in [the metrics](metrics.md#what-is-left-out-of-a-denominator)).

## Does the judge agree with itself? Repeated and min_agreement

`Repeated` asks the judge several times about one answer and folds the votes,
and `min_agreement` is how many of them must share the majority verdict
([the metrics](metrics.md#repeated)). Here each answer is judged 3 times and
all 3 must agree. On `unsure` the judge voted one way and then the other:

```text
unsure · llm_rubric could not be judged.
```

and its reason, in the run document and the report, says why: *the samples did
not agree: 0.67 of them share the majority verdict*. Below the floor the
verdict is `error`, never a pass, so the case is unjudged and exits `2`.
`Suite(samples=…)` is another question: it asks the target again, not the
judge, and here it asks twice, so each verdict's `agreement`, `spread` and
`scores` are those two samples'.

The two decide the same way, and neither is a majority vote: the judgements'
mean is held against the check's `threshold`, and `min_agreement` is a floor
on the share that reached the majority verdict, below which the verdict is
`error`. Three judgements of 1, 0 and 0 against a threshold of 0.3 pass at
0.333333. For *at least k of n* with a judge that answers 0 or 1, the
threshold is k/n at six decimals, `0.666667` for two of three, with a
`min_agreement` that admits the split; `0.67` fails two of three. The [suite
as data](declarative.md#repeated-wraps-another-check) has the measurement.

## Choosing the judge

The sections above measure a judge once it is chosen. Choosing it is advice,
and this section is that: nothing in digline checks it.

- **A judge at least as able as the model it judges.** A smaller model asked
  whether a larger one's answer is right is asked a question it may not be
  able to answer, and a reviewed answer the judge contradicts is where that
  shows.
- **One check per criterion, rather than one long rubric.** A rubric that asks
  five things gives one score, and a fall in it does not say which of the five
  fell. Five checks, each named, fall one at a time, and `compare` names the
  one that did.
- **To choose between the two, declare both and read them.** Keep the
  composite check and one check per criterion in the suite, and say which are its criteria with `criteria` on the composite's
  table (`criteria = ["addressee", "language"]` in a `suite.toml`, or
  `Suite(criteria={"overall": ["addressee", "language"]})` in Python). On every
  reviewed answer about the whole answer, the agreement reading then names
  the answers where the composite is not the conjunction of its criteria. A
  name that is not a judged check of the suite is refused, and so is a check
  listed as its own criterion or under two composites. `criteria` is outside
  `config_hash` and every identity: it changes how a run is read, not what is
  checked. Once you have chosen, delete the other form
  ([ADR 0067](adr/0067-calibrating-the-judge-against-a-person.md) §5).
- **What one check per criterion costs.** Each judged check asks the judge
  once per answer. 50 cases at `samples = 3` with four checks, one per
  criterion, are 150 calls to the target and 600 to the judge; the same cases
  with one rubric that asks the four things are 150 and 150: *cases × samples
  × criteria* judge calls, against *cases × samples*. A `Repeated` of 3
  multiplies its check by 3 again. Counted on 2026-11-14 with a judge that
  counted its calls. Each of the four calls sends the answer again, so the
  answer's tokens are paid four times: what that buys is a fall that names its
  criterion.
- **In a rubric that asks several things, each exception says which criterion
  it applies to.** *Asking a clarifying question is a correct answer* is an
  exception to *answers the question*; written loose in a rubric that also
  asks for the person's language and no internal ids, it reads as an
  exception to all of them.
- **The exceptions, with their examples, are the part that aligns the rubric
  with the person.** They are where a reviewer's judgement is written down,
  case by case, and not noise to trim when the rubric is shortened.
- **A few cases first.** Point the suite's `cases` at a file of three to five,
  run it with a ceiling, `digline run --suite suite.toml --max-cost 0.50`, and
  read what the judge said of each before paying for every case.

**Criteria a product assistant is usually held to**, each a check of its own.
These four, in a suite that loaded on 2026-11-12 at `2aaae91d`:

```toml
[[assertions]]
type = "llm_rubric"
name = "addressee"
rubric = "Does the answer speak to the person who asked, and not about them to someone else?"
judge = "anthropic/claude-haiku-4-5"
threshold = 0.7
tolerance = 0.05

[[assertions]]
type = "llm_rubric"
name = "no_internal_ids"
rubric = "Is the answer free of internal identifiers: ticket numbers, database ids, internal codes the person was not given?"
judge = "anthropic/claude-haiku-4-5"
threshold = 0.7
tolerance = 0.05

[[assertions]]
type = "llm_rubric"
name = "clarifies_or_answers"
rubric = "Does the answer either answer the question, or ask one clarifying question where the question cannot be answered as asked? Asking is a correct answer here."
judge = "anthropic/claude-haiku-4-5"
threshold = 0.7
tolerance = 0.05

[[assertions]]
type = "llm_rubric"
name = "same_language"
rubric = "Is the answer in the language the question was asked in?"
judge = "anthropic/claude-haiku-4-5"
threshold = 0.7
tolerance = 0.05
```

`name` is what tells them apart: four checks of the same type under the
default name would be one name four times. The third says what a rubric for
an assistant usually forgets, that asking back can be the right answer.

## What the application did to the answer

**A recording holds what the model answered, not what the application
showed.** The recorder and the proxy record the provider's reply. An
application that post-processes it, taking out internal markers, citation
tags or a block of reasoning before the person sees the answer, leaves those
in the recording, and the import writes them into the reviewed answer the
judge reads. A judge that reads them as part of the answer may fail it for
text nobody was shown.

Two ways, and where each one works:

- **Say it in the rubric**, for every suite and on the command line: *"Text
  between `[[` and `]]` is the application's internal markup, removed before
  the person reads the answer: judge the answer without it."* Whether the judge
  then leaves it out is what a reviewed answer that carries markers measures.
- **Judge what the application shows**: a suite's target that is a function
  of yours can return the answer after the application's own post-processing,
  so the answers the target gives carry no markers. A recorded answer cannot
  be changed this way: `digline run` passes the answer to its judge as it was
  recorded, with no step between, and only a caller of `execute()` in Python
  can pass a `mapper` that would.

## See also

- [The API reference](api.md), for `ReviewedAnswer`, `Calibration` and the
  exit codes.
- [`digline record`](record.md), which writes reviewed answers from what your
  application answered.
- [`digline explain`](explain.md), the reading this page quotes.
- [Letting an agent propose a suite](proposing-a-suite.md), where a coding
  agent proposes the suite, its calibration case and its counterexample, and
  you decide.
