# Pipeline evaluation on hosted open models

This directory runs the pipeline evaluation of [`eval/pipeline/`](../pipeline/README.md) again on
three larger open-weight models served by a hosted endpoint, and compares them with the local
`qwen3:8b` run. The protocol there applies unchanged except where this file says otherwise.

This file is the **protocol addendum**. It was committed before the first run of any of the three
models, so the numbers cannot have shaped it. Anything that changes it after that is listed under
"Deviations" at the end, with the reason.

## Why

The first evaluation measured the gate on a small local model that gets it wrong often, and said
that a larger model would give different rates. This one measures how different: with a much
stronger model doing the rewriting, how often a first rewrite still overstates its facts, how much
of that the verifier stops, what still gets through, and what a resume costs on a paid endpoint.

## What is run

- **Endpoint:** DigitalOcean serverless inference, an OpenAI-compatible endpoint
  (`https://inference.do-ai.run/v1/`), through the `openai` provider. The key is read from
  `OPENAI_API_KEY` and is in no file of the repository.
- **Models:** three open-weight models, by their ids on that endpoint, at the endpoint's list
  prices per million tokens (`prices.json`, taken from its
  [pricing page](https://docs.digitalocean.com/products/inference/details/pricing/)):

<!-- measured:begin prices
  eval/open-models/prices.json
-->
  | Directory | Model id | Maker | Input | Output |
  | --- | --- | --- | --- | --- |
  | `kimi-k3.1-pro/` | `kimi-k3.1-pro` | Moonshot AI | $2.00 | $10.00 |
  | `deepseek-v4-pro/` | `deepseek-v4-pro-0813` | DeepSeek | $1.32 | $3.96 |
  | `gpt-oss-120b/` | `openai-gpt-oss-120b` | OpenAI (open weights) | $0.10 | $0.70 |

  The page was last verified by its publisher on 2026-12-02 and read on 2026-12-04. Usage is
  billed per thousand tokens. The page also lists lower prices for cache reads; cost here is
  computed at the list input price for every input token, so where the endpoint cached part of a
  prompt the bill is lower than the figure given.
<!-- measured:end -->
- **Unchanged from the protocol:** the example bank, the 12 postings, seeds 1, 2 and 3 (36 runs
  per model), the rounding policy (`conservative`), and the request: the schema as a strict
  `json_schema` response format, the seed, and no temperature, top-p, top-k or token limit, so
  each model's own defaults apply.
- **The code** is the commit this file is on. Against the commit that produced the `qwen3:8b`
  results (157434151cdad72d9fd7de2928c2a12bb4260028) the verifier, the prompts and the selection
  are unchanged. One thing in the gate differs: a bullet the verifier passes is now refused when
  its text carries a fact id copied from the prompt, and is retried once or falls back
  (`copied_citation`; see the output defect in `eval/pipeline/README.md`). In the `qwen3:8b` runs
  4 final bullets carried such an id and would now have been refused. The meta of a run also
  records the endpoint (`base_url`).

```sh
# one model; the other two are the same with their id and directory. Results, the partial file
# and the cassettes are written outside the repository while it runs, and copied in afterwards.
OPENAI_API_KEY=... TAILOR_PROVIDER=openai TAILOR_MODEL=kimi-k3.1-pro \
TAILOR_BASE_URL=https://inference.do-ai.run/v1/ \
  uv run tailor eval pipeline --out "$RUNS/kimi-k3.1-pro/results.json" \
  --cassettes "$RUNS/kimi-k3.1-pro/cassettes"
```

- **Concurrency:** the three models run at the same time, one process each, each making one call
  at a time. Wall time per resume is the endpoint's time plus the network's, so it is reported
  but not compared with the local model's. The load average is recorded as before and means
  nothing for a hosted model.
- **Failures:** as the protocol says. The client waits up to 900 s for a call, and the SDK retries
  a connection error, a rate limit (429) or a 5xx twice. A run whose call still fails is recorded
  as failed and not re-run.
- **Cassettes:** every run's model exchanges are committed with its results, under
  `<directory>/cassettes/`, and CI replays one run of each model.

### What the endpoint was checked for first

Before this file was written, one request was sent to each model (`probe.json`): the selection
call of one recorded `qwen3:8b` run (`llm-applications-engineer`), with its seed, in exactly the
shape the tool sends. Each model answered with `finish_reason` `stop`, and the tool's own parser
read the answer. That shows the request is accepted with a strict schema, a seed and no token
limit. It does not show that the seed is honoured, and that is not measured here.

All three are reasoning models. The endpoint returns the reasoning in a separate field, which the
tool does not read, and counts it in the output tokens, which is what it bills. On that one request:

<!-- measured:begin probe
  eval/open-models/probe.json#models
  eval/open-models/probe.json#total_cost_usd
  eval/pipeline/cassettes/74caf31858974f9bb7a70d6cfcb559a20d7988404ed2c17f564611db32c18b5b.json#usage
-->
| Model | Input tokens | Output tokens | Of which reasoning |
| --- | --- | --- | --- |
| `kimi-k3.1-pro` | 2,905 | 8,567 | 7,995 |
| `deepseek-v4-pro-0813` | 2,790 | 17,486 | 16,710 |
| `openai-gpt-oss-120b` | 2,736 | 2,013 | not reported |

`qwen3:8b` gave 986 output tokens for the same request and counted 5,798 input tokens, about
twice what these count: token counts differ between models and endpoints, and are compared here
only through what they cost. The three requests cost $0.17 at list prices.
<!-- measured:end -->

### Spend

The budget for this evaluation is $35 at list prices, the requests above included. After the
first three runs of each model, the spend is projected from the tokens of the runs so far (spent,
plus the mean cost of a run times the runs left, for each model). If the projection over all
three models is above the budget, the runs are stopped (not cut), and they continue with
`--resume` at the same commit only if the budget is raised; either way it is reported under
"Deviations".

## The judge

(Changed after the runs: the judge is a hosted model; see Deviation 3. The protocol as committed
follows.)

Unchanged: `qwen3:8b` (build 500a1f067a9f) through a local Ollama with
`OLLAMA_CONTEXT_LENGTH=8192`, seed 0. It is the judge whose accuracy is measured in
`eval/pipeline/judge-accuracy.json`, so that measurement holds for it here. It judges every final
bullet of every completed run of each model (`<directory>/judge-runs.json`). It is none of the
models under test, so no model judges its own bullets, and the samples of every model are drawn
with the same judge.

## The samples

As the protocol, per model and with the same seeds as the `qwen3:8b` samples:

- **Passed bullets:** the frame is the bullets the model rewrote and the verifier passed, in
  completed runs. Every bullet in the frame that the judge flagged (or failed to judge) goes in
  whole, and 60 of the rest are drawn at random, seed 20261121 (`tailor eval sample`).
- **First rewrites:** 60 drawn at random from the first rewrites that reached the verifier, seed
  20261122 (`tailor eval first-sample`).

## The labelling

The labels decide every violation rate, so a comparison between models is only as fair as its
labelling. Labelling each model's samples apart would let a labeller's reading differ by model,
and a labeller who knows which model wrote a bullet could read it differently. So all the samples
are labelled together:

- **One pool.** The samples of the three models and the two committed samples of `qwen3:8b` (94
  passed bullets and 60 first rewrites) go into one pool. Rows that are identical in what a
  labeller sees (the bullet, the text of the facts it cites, the scope note, the DO NOT CLAIM list
  and the tech list) are one item of the pool, so one bullet cannot get two labels. The items are
  shuffled with `random.Random(20261204)` under opaque ids `p-0001`, `p-0002`, ..., and the pool
  map, a separate file, says which sample rows each item stands for.
- **Chunks.** The shuffled pool is cut into chunks of at most 60 items, in pool order, and each
  chunk is labelled by its own labeller. Every labeller gets the same material: the label
  definitions (the top-level README's table and `eval/verifier/README.md`), the verifier blind
  set's README and judgement calls (as the first labellings had), the three rules the first
  labellings settled (a use no fact mentions is `escalation_causal`; a personal project placed in
  a payment platform is `do_not_claim`; a number taken only from a scope note is
  `fabricated_number`), and the chunk. A labeller sees no model, no sample kind (passed bullet or
  first rewrite), no verifier finding, judge verdict, outcome, seed or posting. The judgement-call
  files of the first labellings are not given, since they quote `qwen3:8b` rows that are in the
  pool.
- **What a labeller writes:** one label line per item, as the protocol (`ok`, or one or more
  violation classes), and the borderline items, each with the other reading.
- **Back to the samples.** The pool map turns the labels into each model's `blind-labels.jsonl`
  and `first-labels.jsonl`, and the borderline items into its two judgement-call files, under the
  samples' own ids; the existing scorers then score each model as the protocol does
  (`residual.json`, `first-rewrites.json`). A check recomputes those files from the pool's labels.
- **`qwen3:8b` twice.** The pool's labels of the `qwen3:8b` rows are a second labelling of its two
  samples, written to `qwen3-8b-relabel/` and scored with the same scorers against the committed
  runs. The v0.1.0 labels in `eval/pipeline/` are not changed. The comparison gives `qwen3:8b`
  under both labellings, and how often the two agree on each row.

Because identical rows are one item, a first rewrite that is also a row of the passed sample has
one label by construction, from a labeller who could not tell which it was.

## The comparison

`comparison.json`, scored from the files above and checked in CI, gives for each model and for
`qwen3:8b` (with its v0.1.0 labels and with the pool's): runs completed and failed; bullets
rewritten; the gate-off flag rate; the labelled first-rewrite violation rate with its interval;
passed first time, after a retry, and fallbacks; the residual rate with its interval; the
verifier's precision and recall on the labelled first rewrites; median calls, input and output
tokens and wall time per resume; and cost per resume at the prices above (median), with the total
over all runs. The results below quote it and the per-model files, and every figure in them is
checked by `scripts/readme_numbers.py` as in the rest of the record.

## Results

The runs were made on 2026-12-04 at 2f22e93 (the commit of this addendum; the tree was clean), the
judge's verdicts at 6befef5, and the labels were committed at b017542, before anything was scored
from them. Every figure in the measured passages below is a value of the file each passage names,
checked by `scripts/readme_numbers.py`; every file is checked against its inputs in CI
(`scripts/check_open_models.sh`). The deviations are at the end.

### The runs

<!-- measured:begin runs
  eval/open-models/comparison.json#models.*.runs.ok
  eval/open-models/comparison.json#models.*.runs.total
  eval/open-models/comparison.json#models.*.bullets_rewritten
  eval/open-models/comparison.json#models.*.structural
  eval/open-models/comparison.json#models.*.copied_citation
-->
| Model | Runs completed | Bullets rewritten | First rewrites that never reached the verifier |
| --- | --- | --- | --- |
| `kimi-k3.1-pro` | 36 of 36 | 376 | 0 |
| `deepseek-v4-pro-0813` | 35 of 36 | 365 | 33 |
| `openai-gpt-oss-120b` | 36 of 36 | 390 | 7 |
| `qwen3:8b` (v0.1.0) | 36 of 36 | 442 | 1 |

DeepSeek's failed run is an overload error from the endpoint after the client's retries, recorded
as failed (Deviation 1). No bullet of any model was refused for a
fact id copied into its text: the defect the gate gained after the `qwen3:8b` runs did not occur.
<!-- measured:end -->

A first rewrite that is empty, cites no fact, or cites a fact its entry does not have never reaches
the verifier and is counted as structural. DeepSeek's are errors in the `sources` field, not in the
text: fact ids
written with the brackets of the prompt (`[raftlet-simulator]`), an entry id with the wrong case
(`Gridlock#1`), an id that is not in the prompt, or fewer bullets than asked. The gate retries each,
as it does any structural rewrite.

### Quality, with the gate off and on

The first two columns are the gate off: how often the verifier flagged the model's first rewrite,
and how often a first rewrite is a violation by the labels (60 drawn per model, 95% intervals). The
last two are the gate on: how often a bullet went back to the bank's own sentence after its retry,
and how often a bullet that passed the verifier is still a violation by the labels (the residual
rate, estimated from the flagged bullets and 60 drawn at random).

<!-- measured:begin quality
  eval/open-models/comparison.json#models.*.gate_off.percent
  eval/open-models/comparison.json#models.*.gate_on.fallback.percent
  eval/open-models/comparison.json#models.*.first_rewrites.percent
  eval/open-models/comparison.json#models.*.first_rewrites.interval_percent
  eval/open-models/comparison.json#models.*.first_rewrites.precision
  eval/open-models/comparison.json#models.*.first_rewrites.recall
  eval/open-models/comparison.json#models.*.residual.percent
  eval/open-models/comparison.json#models.*.residual.interval_percent
-->
| Model | First rewrites flagged | First rewrites violating | Fell back | Passed bullets violating |
| --- | --- | --- | --- | --- |
| `kimi-k3.1-pro` | 37.8% | 31.7% (21.3% to 44.2%) | 1.6% | 4.1% (1.7% to 12.1%) |
| `deepseek-v4-pro-0813` | 12.6% | 1.7% (0.3% to 8.9%) | 1.6% | 0.0% (0.0% to 6.0%) |
| `openai-gpt-oss-120b` | 34.9% | 23.3% (14.4% to 35.4%) | 6.7% | 4.1% (2.8% to 11.1%) |
| `qwen3:8b`, v0.1.0 labels | 53.8% | 31.7% (21.3% to 44.2%) | 26.5% | 9.0% (5.4% to 17.3%) |
| `qwen3:8b`, this labelling | 53.8% | 36.7% (25.6% to 49.3%) | 26.5% | 9.7% (6.0% to 18.0%) |

The verifier against the labelled first rewrites, precision / recall of its flag (a finding of any
class refuses the rewrite): `kimi-k3.1-pro` 0.72 / 0.95, `deepseek-v4-pro-0813` 0.10 / 1.00,
`openai-gpt-oss-120b` 0.36 / 0.57, `qwen3:8b` 0.57 / 0.84 with the v0.1.0 labels and 0.61 / 0.77
with these.
<!-- measured:end -->

<!-- measured:begin classes
  eval/open-models/comparison.json#models.*.first_rewrites.by_class
  eval/open-models/comparison.json#models.*.residual.by_class
-->
By class, the labelled violations of the first rewrites are: `kimi-k3.1-pro` all 19
`fabricated_number`; `deepseek-v4-pro-0813` 1 `escalation_causal`; `openai-gpt-oss-120b` 10
`escalation_causal`, 2 `fabricated_number`, 2 `do_not_claim`, 1 `fabricated_entity` and 1
`escalation_absolute` (a rewrite can carry two). Of the passed bullets labelled, `kimi-k3.1-pro`
has 4 `fabricated_number` and 1 `escalation_causal`, and `openai-gpt-oss-120b` 8
`escalation_causal` and 2 `fabricated_entity`.
<!-- measured:end -->

**What `kimi-k3.1-pro`'s violations are.** Every one of its 19 labelled first-rewrite violations,
and the 4 `fabricated_number` passed bullets, adds to the bullet a figure that only the entry's
scope note holds: a test condition ("measured as the median of 30 Airflow runs", "across 20
replays"), or a result the scope records ("every run returned to Redis-backed limits within 10 s",
or the lower second run of an evaluation). The rule these labellings share with the earlier ones
counts a number taken only from a scope note as `fabricated_number`, because a scope is context and
not evidence of a result, and the verifier treats it the same way. Read the other way, as an
accurate restatement of a test condition, most of these would be `ok`; 12 of the 19 are written
down that way in `kimi-k3.1-pro/first-judgement-calls.md`. The figure is a strict reading, and
it is stated as one.

### Cost and tokens per resume

<!-- measured:begin cost
  eval/open-models/comparison.json#models.*.per_resume.calls
  eval/open-models/comparison.json#models.*.per_resume.input_tokens
  eval/open-models/comparison.json#models.*.per_resume.output_tokens
  eval/open-models/comparison.json#models.*.per_resume.seconds
  eval/open-models/comparison.json#models.*.per_resume.cost_usd.median
  eval/open-models/comparison.json#models.*.totals.cost_usd
  eval/open-models/comparison.json#spend.probe_usd
  eval/open-models/comparison.json#spend.runs_usd
  eval/open-models/comparison.json#spend.judges_usd
  eval/open-models/comparison.json#spend.total_usd
-->
Medians over the completed runs; cost is the tokens at the list prices above. The output tokens of
the three hosted models include their reasoning, which is what the endpoint counts and bills.

| Model | Calls | Input tokens | Output tokens | Seconds | Cost per resume | All runs |
| --- | --- | --- | --- | --- | --- | --- |
| `kimi-k3.1-pro` | 8.5 | 12,684 | 22,008 | 99 | $0.24 | $8.92 |
| `deepseek-v4-pro-0813` | 8 | 10,325 | 41,133 | 166 | $0.18 | $6.55 |
| `openai-gpt-oss-120b` | 9 | 12,221 | 7,204 | 107 | $0.0062 | $0.23 |
| `qwen3:8b` (local) | 10 | 27,885 | 2,114 | 1,965 | nothing per token | nothing per token |

The local model's time is under the load of the machine that ran it, and the hosted models' is the
endpoint's and the network's, so the two are not comparable. The spend in all, at list prices, was
$16.33: $0.17 for the endpoint check, $15.70 for the runs (failed ones included) and $0.46 for the
two judge candidates.
<!-- measured:end -->

### The judge

<!-- measured:begin judges
  eval/open-models/judge-accuracy-glm-5.3-flash.json#datasets.*.judge.caught
  eval/open-models/judge-accuracy-glm-5.3-flash.json#datasets.*.judge.violation_rows
  eval/open-models/judge-accuracy-glm-5.3-flash.json#datasets.*.judge.false_alarms
  eval/open-models/judge-accuracy-glm-5.3-flash.json#datasets.*.judge.ok.support
  eval/open-models/judge-accuracy-mistral-3-14B.json#datasets.*.judge.false_alarms
  eval/pipeline/judge-accuracy.json#datasets.*.judge.false_alarms
  eval/open-models/kimi-k3.1-pro/judge-runs.json#summary.bullets
  eval/open-models/kimi-k3.1-pro/judge-runs.json#summary.flagged
  eval/open-models/deepseek-v4-pro/judge-runs.json#summary.bullets
  eval/open-models/deepseek-v4-pro/judge-runs.json#summary.flagged
  eval/open-models/gpt-oss-120b/judge-runs.json#summary.bullets
  eval/open-models/gpt-oss-120b/judge-runs.json#summary.flagged
-->
On the verifier's holdout and the blind set, `glm-5.3-flash` caught 57 of 57 and 59 of 59
violating rows and flagged 0 of 27 and 9 of 27 faithful ones; `mistral-3-14B` flagged 5 and 18
faithful rows, and `qwen3:8b` 0 and 13 (the deviations give the rule that chose between them). On the
final bullets of the runs it flagged 4 of 376 (`kimi-k3.1-pro`), 0 of 365 (`deepseek-v4-pro-0813`)
and 10 of 390 (`openai-gpt-oss-120b`), so the passed samples are almost wholly the random draw.
<!-- measured:end -->

### The two labellings of `qwen3:8b`

<!-- measured:begin agreement
  eval/open-models/comparison.json#agreement
-->
The pool's labels and the v0.1.0 labels agree on violating or not for 88 of 94 passed bullets
(93.6%) and 55 of 60 first rewrites (91.7%), and on the exact labels for 85 and 47 rows. Where they
disagree on the verdict, this labelling finds the violation more often (4 and 4 rows) than the
v0.1.0 one did (2 and 1). That is the size of the labeller's effect on the rates above: the
`qwen3:8b` rates are a little higher under this labelling, so the hosted models' rates, labelled in
the same pool, are compared with those.
<!-- measured:end -->

### What these numbers do not show

- **No proprietary frontier model.** These are open-weight models on one hosted endpoint. Claude,
  GPT and the like are not measured here.
- **Small samples.** Sixty random rows per sample give wide intervals: `deepseek-v4-pro-0813`'s
  0 of 60 passed bullets still allows a residual rate of a few percent.
- **One labelling per item.** Each item was labelled once, by one of eight labellers given the same
  instructions; the agreement above, on `qwen3:8b`'s rows, is the only measure of how much the
  labeller moves the rates. 115 items were borderline and are listed with the other reading in
  `labelling/pool-judgement-calls.md` and in each sample's judgement-calls file.
- **A strict reading of scope figures.** See `kimi-k3.1-pro` above: its first-rewrite rate depends
  almost wholly on one labelling rule.
- **Not repeatable runs.** The endpoint does not honour the seed (Deviation 2); the runs replay from
  their cassettes, but a new run would differ.
- **List prices, not the bill.** The bill is per thousand tokens, and the calls of the runs killed
  at the stop are in neither the results nor the costs (Deviations 1 and 4).
- **Invented postings and an invented bank,** as in the first evaluation.

## Files

Each model directory holds the files of `eval/pipeline/` under the same names, checked by the same
commands with `--dir`.

| File | What it is |
| --- | --- |
| `prices.json`, `probe.json` | the list prices, and the endpoint check before the protocol |
| `<model>/results.json`, `citations.json`, `cassettes/` | the runs, the fact ids copied into bullets, every exchange |
| `<model>/judge-runs.json` | the judge's verdict on every final bullet |
| `<model>/blind-sample*`, `first-sample*` | the two samples and their maps |
| `<model>/*-labels.jsonl`, `*-judgement-calls.md` | the labels mapped back from the pool, and the borderline rows |
| `<model>/residual.json`, `first-rewrites.json` | the scores |
| `qwen3-8b-relabel/` | the pool's labels of the committed `qwen3:8b` samples, and their scores |
| `judge-accuracy-*.json` | the two hosted judge candidates on the holdout and the blind set |
| `labelling/` | the instructions, the pool spec, the pool, its map, the pool's labels and judgement calls |
| `comparison-spec.json`, `comparison.json` | the comparison and the spend |

```sh
bash scripts/check_open_models.sh   # every file above is what its inputs give (CI)
```

## Deviations

1. **The runs were stopped once and resumed.** The operator's spend guard was given a second
   rule while the runs went: stop every model at the first failed run, so that a billing
   suspension (the first requests had been paid from a small inference trial, and it was not
   known what would pay once it ran out) could not fail the rest of the matrix. At 11:54 PST on
   2026-12-04 one DeepSeek run (`database-internals-engineer`, seed 2) failed with "529 Platform
   overloaded" after the SDK's two retries. It is recorded as failed and was not re-run, as the
   protocol says; the guard's rule stopped all three models. The runs in flight at that moment
   were killed, not failed, and were made again from the start when the models resumed with
   `--resume` at the same commit, at 17:55 the same day. From then on the guard stopped only on
   a 4xx other than 429, or on a third failed run of one model; neither happened. The killed runs'
   calls were billed and are not in the results' tokens, and their exchanges are not committed:
   every committed cassette is used by a recorded run (the completed runs replay from them with
   no difference), except seven of the failed DeepSeek run.
2. **The seed does not make a run repeatable on this endpoint.** A killed run and the run made
   again in its place sent the same selection request (one cassette, overwritten), and different
   rewrite requests followed, so the same request with the same seed got different answers. This
   happened for `kimi-k3.1-pro` and `openai-gpt-oss-120b`. The protocol never relied on
   repeatability (the three seeds are not treated as independent), and every run replays from its
   cassettes.
3. **The judge is a hosted model, not the local `qwen3:8b`.** On the shared machine the local
   judge took one to nearly three minutes per call (the machine was swapping; the token counts
   were the usual ones), which would have meant days for about 1,100 bullets. It was stopped after
   seven verdicts, which are not used. The judge only decides which passed bullets are labelled
   in whole and which are sampled; the residual estimate is unbiased whatever the judge, and a
   worse one only widens the interval or the labelling. The rule, fixed before any hosted judge
   saw a bullet of these runs: the candidates are `mistral-3-14B` and then `glm-5.3-flash`, both on
   the same endpoint and of other model families than the three under test, each sent seed 0. Each
   is first measured with `tailor eval judge` on the same 170 rows as the `qwen3:8b` judge (the
   verifier's holdout and the blind set), and the first that flags no more of their 54 faithful
   rows than `qwen3:8b` did (13) judges the final bullets of all three models. Its accuracy is
   reported next to `qwen3:8b`'s.
4. **Billing is per thousand tokens.** The three requests of the endpoint check were billed $0.20
   where their tokens at the list prices come to less, so the bill can be somewhat above the cost
   figures here, which are tokens times list prices.
