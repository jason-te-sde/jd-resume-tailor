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

Not yet measured.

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
