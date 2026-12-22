# The verifier

The verifier is deterministic: no model call. `tailor plan` runs it on every rewrite, and it also
runs on its own. The private workflow this tool grew out of checks every resume with `tailor verify`
before compiling it.

This page was the "Verify bullets" section of the top-level README until the README was
shortened. The labelling instructions under [`eval/`](../eval/) refer to it there, as it was when
they were written.

## Verify bullets

`tailor verify` checks bullets against the facts they cite and says what is not supported:

```sh
uv run tailor verify --bank examples/alex-rivera/bank.json --bullets bullets.json
```

```json
[
  {"entry": "gridlock", "sources": ["gridlock#2"],
   "text": "Handled 41,000 checks/s with a p99 of 2.1 ms at 20,000 checks/s."},
  {"entry": "tidekv", "text": "Reached 18,000 writes/s by group-committing writers."}
]
```

Each bullet names its bank entry and, optionally, the fact ids it cites (without them every fact of
the entry is a source). The exit status is 0 when every bullet is ok, 1 when one is not, and 2 when
the check could not run. `--format json` gives the report as JSON; `--rounding nearest` relaxes the
number rule to ordinary rounding at two significant figures.

## Findings

Six kinds of finding, each with the offending span and the evidence:

| Finding | Meaning |
| --- | --- |
| `fabricated_number` | a number with no match in the sources, in the same unit family |
| `number_drift` | a number that matches only by rounding the flattering way (0.875 as 88%, 29.5 s as 29s, `8K+` for exactly 8,000, `up to 3.1x` from 3.08x, "reduced latency by 41%" from 40.6%) |
| `fabricated_entity` | a technology or proper noun in neither the sources nor the entry's tech stack |
| `do_not_claim` | the bullet repeats an item of the entry's `DO NOT CLAIM:` list |
| `escalation_absolute` | `guaranteed`, `never`, `exactly-once`, `100%`, `every`... that no source uses |
| `escalation_causal` | a "by X" or "so that" whose cause and result no source states together |

## Rounding

The rounding rule is directional: a number may be rounded the unflattering way only. For a
higher-is-better value (a throughput, a share) that is down: 0.875 may be 87%, not 88%. For a
lower-is-better value (a latency, a duration, a size) it is up: 29.5 s may be 30 s, not 29s. Which
one a number is comes from its unit and the words around it, a heuristic. A percentage that is the
size of a reduction ("reduced p99 latency by 41%", "41% fewer", "a 41% reduction") is the
exception: it is how much was saved, so higher flatters whatever it is a reduction of, and 40.6%
may be 40%, not 41%.

## What a fact can support

Three more rules decide what a fact can support:

- **A number is bound to its claim.** A bullet number must share a metric word with the fact it
  matches: the words around the number in the bullet (`p99 latency`), without numbers, units,
  generic verbs, the first word, or what follows a `by`, `through` or `thanks to`. `Cut p99 latency
  from 412 ms to 11 minutes` fails even though `11 minutes` is the deploy time of another fact of
  the entry. It is word overlap, so a bullet that names the metric in other words than the fact
  (`response time` for `latency`) is flagged too, and it cannot tell two numbers of one fact apart.
- **A scope is context, not an achievement.** A scope records provenance and test conditions. Its
  numbers cannot be the source of a bullet's numbers (`Handled 200 req/s in production` from a
  note about a 200 req/s test fails); it still backs names, absolutes, causes and the DO NOT CLAIM
  limits.
- **`production` and `led the team` need a fact.** A bullet that says `production`, or that it led
  or managed a team, is flagged when no cited fact says so (a fact that says "not production" does
  not). It is a `do_not_claim` finding when the entry's DO NOT CLAIM list rules out production,
  deployment or real users, and an `escalation_absolute` finding otherwise.

The first four checks are rules; the two escalation checks are heuristics over word lists and word
overlap, and the evaluation reports them separately.

## Known blind spots

What the verifier gets wrong on phrasing its rules were not written for is listed under
[the blind set](evaluation.md#a-blind-set). What it cannot see by design is in
[eval/verifier/README.md](../eval/verifier/README.md#what-the-verifier-cannot-see-by-design), with
the labelled dataset and the CI gate.
