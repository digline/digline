# digline-anthropic

An [Anthropic](https://www.anthropic.com) target **and judges** for
[digline](https://pypi.org/project/digline/): a prompt file goes in, a priced
`Response` comes out.

```sh
pip install digline-anthropic
```

**Requires Python 3.12+**, like digline itself.

```python
from pathlib import Path
from digline_anthropic import AnthropicTarget

target = AnthropicTarget(
    prompt_file=Path(__file__).parent / "prompts/answer.md",
    system_file=Path(__file__).parent / "prompts/system.md",
    model="claude-haiku-4-5",
    max_tokens=1024,
    prefill="{",  # put JSON in the model's mouth, on a model that takes it
)
```

Both files are recorded in every run, so the committed baseline carries the
prompt that produced it. Cost comes from a price list declared in code and
replaceable in one argument; an unknown model raises rather than costing
nothing. The key is never named here — the SDK reads `ANTHROPIC_API_KEY`.

## The judges

A plugin is a target **and** a judge ([ADR
0004](https://github.com/digline/digline/blob/main/docs/adr/0004-every-plugin-is-a-target-and-a-judge.md)):
whoever generates can judge, with the same key and the same price list, and the
twenty lines of SDK-and-JSON leave your suite.

```python
from digline.core import LlmRubric
from digline_anthropic import AnthropicJudge

judge = AnthropicJudge(model="claude-haiku-4-5")
rubric = LlmRubric(
    rubric="The answer is one sentence and cites the passage it came from.",
    judge=judge,
    threshold=0.8,
    tolerance=0.05,
)
```

`Faithfulness` asks a judge to decompose rather than to score — how many claims
the output makes, how many the context supports — so it takes the other one:

```python
from digline.core import Faithfulness
from digline_anthropic import AnthropicClaimJudge

faithful = Faithfulness(
    judge=AnthropicClaimJudge(model="claude-haiku-4-5"),
    threshold=0.9,
    tolerance=0.05,
)
```

**A model that thinks before it answers needs a larger `max_tokens`.**
`max_tokens` defaults to 1024, enough for the object a judge is asked for. A
model that thinks before it answers spends its thinking out of the same
allowance, and when the thinking fills it every judging call is cut before the
first character. The verdict says so, with the provider's own reason and the
remedy: *"the judge returned no text: the provider reported 'max_tokens' (600
of 600 output tokens) … raise max_tokens"*. In the run reported in #599, with
`claude-opus-5`, every call was cut at 600 and judged normally at 16000. Raise
it where
the judge is built, `AnthropicJudge(model="claude-opus-5", max_tokens=16000)`,
and the same for `AnthropicClaimJudge`. A judge given by coordinates in a TOML
suite takes the plugin's defaults and cannot be given another `max_tokens`, so a
TOML suite that judges with such a model moves its judge into a `suite.py`
(`docs/declarative.md`, *The judge, by coordinates*).

Both put `{` in the model's mouth and prepend it before parsing, on a model
that takes a prefill, and both read a reply the model wrapped in a fence or a
sentence. **Most current models refuse a prefill**, with a 400 that says *does
not support assistant message prefill*: Claude Haiku 4.5 is the one model in the
price list that takes one, as Anthropic's API reference read on 2026-11-30 says
it and no request of ours has checked. On the others the judges send none, by a table kept
beside the prices, `digline_anthropic.pricing.NO_PREFILL`; a model that refuses
and is not in it still fails, and so does a `prefill` passed by hand to one that
refuses, with the 400 said as the remedy: *build it with prefill=None*. What
judging cost is counted on the judge and never reset:

```python
from digline_anthropic import AnthropicJudge

judge = AnthropicJudge(model="claude-haiku-4-5")
print(f"{judge.calls} judgements, {judge.spent_usd:.4f} USD, {judge.latency_ms:.0f} ms")
```

A suite with `samples=5` and `Repeated(n=3)` makes fifteen judging calls per
case, so this is not a rounding error. For a per-run figure, read it before and
after and subtract. It is in-process only today, and ADR 0004 §3 says what it
would take to put it in the report.

Apache-2.0. Docs: [digline/digline](https://github.com/digline/digline).
