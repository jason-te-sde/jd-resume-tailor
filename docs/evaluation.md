# Evaluation

Summaries of every measurement, with links to the full records under [`eval/`](../eval/). Every
figure in a measured section (between `measured:begin` and `measured:end`) must be a value of the
files its header names; `scripts/readme_numbers.py` checks this in CI.

These sections were part of the top-level README until it was shortened. The protocols under
`eval/` refer to them there, as they were when the protocols were written.

## The verifier on its holdout

<!-- measured:begin verifier
  eval/verifier/results.json#dataset.rows
  eval/verifier/results.json#dataset.holdout
  eval/verifier/results.json#holdout.classes
  eval/verifier/history.json#dataset
  eval/verifier/history.json#holdout_before
  eval/verifier/history.json#holdout_after
-->

`tailor eval verifier` runs the verifier on 306 labelled bullets over the invented bank (89 of the
200 violations adapted from overclaim patterns found when checking real resume bullets against
their source repositories), with 84 rows held out (drawn once from the first 274 by a seeded hash,
recorded in `split.json`) and the rules tuned on the rest. Rows added later go to dev, so the
holdout does not change. "Before" is the first version of the verifier (the numbers committed at
83f1a0f); "after" is the version after an independent review of it, which fixed how percent
reductions round, bound each number to the claim it supports, kept scope notes out of the sources
for numbers, and flagged `production` and `led the team` that no fact states. Holdout, 84 rows:

| Class | Before: precision / recall | After: precision / recall |
| --- | --- | --- |
| fabricated_number | 1.00 / 1.00 | 1.00 / 1.00 |
| number_drift | 1.00 / 1.00 | 1.00 / 1.00 |
| fabricated_entity | 1.00 / 1.00 | 1.00 / 1.00 |
| do_not_claim | 1.00 / 0.56 | 1.00 / 0.67 |
| escalation_absolute | 1.00 / 1.00 | 1.00 / 1.00 |
| escalation_causal | 1.00 / 1.00 | 1.00 / 1.00 |

Any violation caught: 0.88 (50 of 57) before, 0.91 (52 of 57) after. Faithful bullets flagged: 0
of 27 before and after. No class got worse, so the CI gate holds the "after" numbers. The holdout
is small (5 to 18 rows per class) and the same person wrote the rules and the rows, so treat these
as an upper bound; the dev numbers are lower for escalation and do-not-claim. The weak spot is
`do_not_claim`, which fires when a bullet repeats the words of a limit, or says `production` with no
fact behind it. See [eval/verifier/README.md](../eval/verifier/README.md) for how the rows were made,
the dev numbers and what the verifier cannot see. CI fails if a later change makes the holdout
numbers worse.
<!-- measured:end -->

## A blind set

<!-- measured:begin blind
  eval/verifier/blind/results.json#rows
  eval/verifier/blind/results.json#judgement_calls.rows_in_the_set
  eval/verifier/blind/results.json#first_run.scores.classes
  eval/verifier/blind/results.json#first_run.scores.caught_violation_recall
  eval/verifier/blind/results.json#rescored.scores.classes
  eval/verifier/blind/results.json#rescored.scores.caught_violation_recall
  eval/verifier/history.json#blind_before
  eval/verifier/history.json#blind_after
-->

Because the rules and the main dataset have one author, a second author wrote 86 more rows from
the bank and the label definitions alone, without seeing the verifier, and the verifier was run on
them once, at 492a3fa ([eval/verifier/blind/](../eval/verifier/blind/)). The set was **re-scored, not
re-labelled** after the review's fixes: no label was changed, and the figures of the bank were
substituted in the rows' sources and bullets in the same way as in the bank. It is not used to
tune the verifier and not part of the CI gate. Before is that first run, after is the re-score:

| Class | Before: precision / recall | After: precision / recall |
| --- | --- | --- |
| fabricated_number | 0.59 / 0.83 | 0.48 / 0.83 |
| number_drift | 0.89 / 0.89 | 0.89 / 0.89 |
| fabricated_entity | 1.00 / 1.00 | 1.00 / 1.00 |
| do_not_claim | 1.00 / 0.31 | 1.00 / 0.31 |
| escalation_absolute | 0.79 / 0.85 | 0.73 / 0.85 |
| escalation_causal | 0.50 / 0.64 | 0.50 / 0.64 |

Any violation caught: 0.85 (50 of 59) before, 0.86 (51 of 59) after. Faithful bullets flagged: 8 of
27 before, **11 of 27** after. The new rules added five findings on blind rows: four
`fabricated_number` (three on faithful rows, one on a violating row of another class) and one
`escalation_absolute` (on a violating row of another class). Of the three faithful rows that now
alarm, two are number binding (a number whose metric the bullet names in other words than the
fact) and one is a number the bullet took from a scope note. That is why precision fell in those
two classes and nothing else moved. These are the numbers to expect on
phrasing the rules were not written for; to reproduce them (the command scores every row, writes
nothing, and is not used by the gate):

```sh
uv run tailor eval verifier --data eval/verifier/blind --score-only
```

What it still gets wrong there (the review's fixes did not touch the first five; the last is new):

- A number the bullet derives from its sources, such as a speed-up computed from two durations, is
  reported as fabricated.
- The causal check flags a mechanism the source does state, and misses one in a trailing clause
  (`thanks to ...`, `and cutting ...`).
- A limit in other words than the `DO NOT CLAIM` item's is not recognised.
- `every` and `eliminating` in a harmless sense are taken for absolutes.
- A technology from the entry's tech stack passes the entity check even where no fact connects it
  to the claim: a local-model run kept "using GitHub Actions for CI pipelines" on a project whose
  facts never mention CI.
- Number binding is word overlap: it flags a number whose metric is named in other words than the
  fact's, and it passes a number that belongs to another claim of the same fact.

13 of the 86 blind rows were judgement calls for their author, so some disagreements are about the
label rather than the verifier.
<!-- measured:end -->

## One recorded plan, on a small local model

<!-- measured:begin plan
  examples/alex-rivera/plans/backend-engineer.plan.json#summary
  examples/alex-rivera/plans/backend-engineer.plan.json#usage
-->

One run, recorded in `examples/alex-rivera/cassettes` and replayed by CI: `tailor plan` with
`qwen3:8b` through Ollama, on the invented bank and `jds/backend-engineer.txt`. It chose two work
entries and two projects, 10 bullets, and made 10 model calls (24,406 input and 1,470 output
tokens):

| Outcome | Bullets |
| --- | --- |
| Passed the verifier first time | 5 |
| Passed after one retry that showed the model its findings | 4 |
| Fell back to the bank's own wording | 1 |

The plan and the provenance report of that run are in `examples/alex-rivera/plans/`. This is one
posting, one run, one small model: it shows that the gate works end to end (a rewrite that tied
the drop in on-call pages to a cause no fact states went back to the bank's sentence after two
attempts), not how often a given model fabricates. The run was recorded again after the verifier
and the example bank changed, so it differs from the first one. "Passed" means the verifier found
nothing; the verifier does not catch everything (see above), so a passed bullet can still be a
looser paraphrase than you would write. The measured rates with and without the gate, over the
whole evaluation, follow.
<!-- measured:end -->

## The whole pipeline, measured

<!-- measured:begin pipeline
  eval/pipeline/results.json#protocol
  eval/pipeline/results.json#scores.bullets.rewritten
  eval/pipeline/results.json#scores.gate_off
  eval/pipeline/results.json#scores.gate_on
  eval/pipeline/results.json#scores.per_resume.calls.median
  eval/pipeline/results.json#scores.per_resume.input_tokens.median
  eval/pipeline/results.json#scores.per_resume.output_tokens.median
  eval/pipeline/blind-sample-map.json#strata
  eval/pipeline/residual.json#confidence_percent
  eval/pipeline/residual.json#labelled
  eval/pipeline/residual.json#random.violations
  eval/pipeline/residual.json#census.confirmed
  eval/pipeline/residual.json#residual
  eval/pipeline/first-rewrites.json#frame
  eval/pipeline/first-rewrites.json#sampled
  eval/pipeline/first-rewrites.json#violation_rate.violating
  eval/pipeline/first-rewrites.json#violation_rate.percent
  eval/pipeline/first-rewrites.json#violation_rate.interval_percent
  eval/pipeline/first-rewrites.json#gate_off_flag.flagged_violating
  eval/pipeline/first-rewrites.json#gate_off_flag.false_alarms
  eval/pipeline/first-rewrites.json#gate_off_flag.ok
  eval/pipeline/first-rewrites.json#overlap_with_passed_sample.rows
  eval/pipeline/citations.json#first_rewrites.fabricated_number_only_id_digits
-->

`tailor eval pipeline` ran `tailor plan` over the example bank, 12 invented postings and 3 seeds
(36 runs, 442 bullets) with `qwen3:8b` through Ollama, recording every model call. The protocol was
committed before the first call and the results come from a clean tree
([eval/pipeline/](../eval/pipeline/README.md)). In every run the first rewrite of each bullet went to
the gate: it passed the verifier, was flagged by it, or (once) cited no fact of its entry and never
reached it. A bullet that did not pass was retried once, and kept or replaced by the bank's own
wording:

| Outcome | Bullets |
| --- | --- |
| First rewrite passed the verifier | 203 of 442 |
| First rewrite flagged by the verifier (what a run without the gate would have kept) | 238 of 442 |
| First rewrite cited no fact of its entry (structural) | 1 of 442 |
| Passed after one retry that showed the model what was wrong | 122 |
| Fell back to the bank's own wording | 117 |

What the verifier flagged in those 238 first rewrites, by class: `escalation_causal` 152,
`fabricated_number` 107, `fabricated_entity` 12, `escalation_absolute` 8, `do_not_claim` 3,
`number_drift` 1 (a rewrite can carry more than one). In 65 of the 107 `fabricated_number` flags,
the number flagged is only the digit of a fact id the model copied into its text. Every final bullet
passed the verifier or is the bank's sentence. A resume took a median of 10 model calls and 27,885
input and 2,114 output tokens; the cost of a local model is zero.

To measure what the verifier lets through, 94 of the 325 final bullets that passed it were
labelled blind from the facts: the 34 the judge flagged and 60 drawn at random from the other 291.
The labels put 14 of the 94 as violations, 10 of them among the flagged and 4 among the random 60.
That estimates 29.4 violating bullets among the 325 that were rewritten and passed: 9.0% of them
(95% interval 5.4% to 17.3%), so about 91% are faithful. A second labelling from the facts, of 60 of
the 441 first rewrites drawn at random, puts 19 of them as violations: 31.7% (95% interval 21.3% to
44.2%). The verifier flagged 16 of those 19, and 12 of the 41 that are faithful. 13 of the 60
repeat bullets of the first sample, so for those the labelling was not blind to the verdict; the
record gives the figures without them too.

The judge (`qwen3:8b`) was measured on the verifier's holdout and on the blind set, next to the
verifier. The per-class tables of both, the judge's flags on the final bullets and the blind
labelling are in [eval/pipeline/README.md](../eval/pipeline/README.md).

<!-- measured:end -->

## On larger hosted open models

<!-- measured:begin open-models
  eval/open-models/comparison.json#models.*.gate_on.fallback.percent
  eval/open-models/comparison.json#models.*.first_rewrites.percent
  eval/open-models/comparison.json#models.*.first_rewrites.interval_percent
  eval/open-models/comparison.json#models.*.first_rewrites.violating
  eval/open-models/comparison.json#models.*.residual.percent
  eval/open-models/comparison.json#models.*.residual.interval_percent
  eval/open-models/comparison.json#models.*.per_resume.cost_usd.median
  eval/open-models/comparison.json#agreement.*.same_verdict_percent
-->

The same evaluation was run on three open-weight models served by DigitalOcean's serverless
endpoint, with a protocol addendum committed before the first run. Every model's samples and the
committed `qwen3:8b` samples were labelled in one pool, shuffled together, so a label could not
depend on which model wrote the bullet:

| Model | First rewrites violating | Passed bullets violating | Fell back | Cost per resume |
| --- | --- | --- | --- | --- |
| `kimi-k3.1-pro` | 31.7% (21.3% to 44.2%) | 4.1% (1.7% to 12.1%) | 1.6% | $0.24 |
| `deepseek-v4-pro-0813` | 1.7% (0.3% to 8.9%) | 0.0% (0.0% to 6.0%) | 1.6% | $0.18 |
| `gpt-oss-120b` | 23.3% (14.4% to 35.4%) | 4.1% (2.8% to 11.1%) | 6.7% | $0.0062 |
| `qwen3:8b`, the same labelling | 36.7% (25.6% to 49.3%) | 9.7% (6.0% to 18.0%) | 26.5% | local |

On `qwen3:8b`'s rows the pooled labels and the v0.1.0 labels agree on violating or not for 93.6%
of the passed bullets and 91.7% of the first rewrites. All 19 of `kimi-k3.1-pro`'s violating first
rewrites add a figure that only the entry's scope note holds, mostly a test condition, which the
labelling rule counts as `fabricated_number`; read the other way most would be faithful. These are
open-weight models; no proprietary frontier model is measured. The record, with the deviations
(one run stopped and resumed, a seed the endpoint does not honour, a hosted judge), is in
[eval/open-models/README.md](../eval/open-models/README.md).

<!-- measured:end -->
