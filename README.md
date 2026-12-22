# jd-resume-tailor

[![CI](https://github.com/jason-te-sde/jd-resume-tailor/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/jason-te-sde/jd-resume-tailor/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

jd-resume-tailor builds a one-page PDF resume for a job description from a bank of facts about
your work. Every bullet a model rewrites is checked against the facts it cites before it reaches
the page.

Rewriting is where tailoring tools invent things: 0.875 becomes 88%, at-least-once becomes
exactly-once. A deterministic verifier flags numbers, technologies, absolutes, causal claims and
listed limits that the cited facts do not support. A flagged bullet gets one retry with the
findings shown to the model. If the retry fails too, the bank's own sentence is used.

## How it works

1. Extract: one model call reads the posting (a text file, or a Greenhouse, Lever or Ashby URL)
   into a title, requirements and keywords.
2. Select: one call scores each entry against the posting. Deterministic rules then keep two to
   three work entries and two to three projects, with two to four bullets each.
3. Rewrite: one call per entry rewrites its bullets, each citing fact ids. The verifier gates every
   rewrite.
4. Render: the plan fills a LaTeX template, and the PDF is fitted to one page by dropping the
   lowest-ranked bullets and then entries, never by rewording them.

Each run writes a provenance report that traces every bullet to its facts and lists what was
dropped.

## Features

- A JSON fact bank with a schema, validation and a `DO NOT CLAIM` list per entry.
- A deterministic verifier with six finding classes, and an LLM judge as a second reader.
- Anthropic or any OpenAI-compatible endpoint, including a local Ollama.
- Record and replay of every model call, so runs replay offline and in CI.
- Layout and ATS text-extraction checks on the PDF.
- A labelled verifier dataset gated in CI, and end-to-end evaluations that CI re-scores from
  committed data.

## Quick start

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12 or newer.

```sh
uv sync
uv run tailor bank check examples/alex-rivera/bank.json
```

```text
ok: examples/alex-rivera/bank.json
entries       13 (work: 3, project: 10)
candidates    11 (work: 3, project with code: 8)
facts         65 (49 from bullets, 12 from scope, 4 explicit)
do not claim  54 claims in 13 entries
same project  1 group
  gridlock, gridlock-bench
warnings      none
```

The example bank describes an invented person. This replays a recorded `qwen3:8b` run with no model
and no network, and renders the resume (needs `pdflatex` or `xelatex`):

```sh
TAILOR_CASSETTES=replay TAILOR_CASSETTE_DIR=examples/alex-rivera/cassettes \
TAILOR_PROVIDER=openai TAILOR_MODEL=qwen3:8b \
  uv run tailor run --jd examples/alex-rivera/jds/backend-engineer.txt \
  --bank examples/alex-rivera/bank.json --profile examples/alex-rivera/profile.json \
  --out out/
```

It writes `resume.pdf`, `resume.tex`, `plan.json` and `provenance.md` to `out/`. The committed
output is in [`examples/alex-rivera/out/`](examples/alex-rivera/out/):

![The top half of the example resume](examples/alex-rivera/out/resume-top.png)

To run a live model, drop the two cassette variables and choose a provider with flags,
environment variables or a `tailor.toml`:

```toml
[llm]
provider = "openai"                     # or "anthropic"
model = "qwen3:8b"
base_url = "http://localhost:11434/v1"  # a local Ollama
```

The Anthropic provider needs `ANTHROPIC_API_KEY`; a remote OpenAI-compatible endpoint needs
`OPENAI_API_KEY`.

| Command | What it does |
| --- | --- |
| `tailor bank check` | Validates a fact bank |
| `tailor plan` | Selects and rewrites bullets for a posting, behind the verifier |
| `tailor render` | Renders an existing plan to a one-page PDF, with no model |
| `tailor run` | `plan`, then `render` |
| `tailor verify` | Checks bullets against the facts they cite |
| `tailor judge` | Asks a model the verifier's six questions |
| `tailor eval` | Runs and re-scores the evaluations |

## Performance

<!-- measured:begin pipeline
  eval/pipeline/results.json#protocol
  eval/pipeline/results.json#meta.machine.memory_gb
  eval/open-models/comparison.json#models.*.first_rewrites.percent
  eval/open-models/comparison.json#models.*.first_rewrites.sampled
  eval/open-models/comparison.json#models.*.residual.percent
  eval/open-models/comparison.json#models.*.residual.labelled
  eval/open-models/comparison.json#models.*.gate_on.fallback.percent
  eval/open-models/comparison.json#models.*.per_resume.cost_usd.median
  eval/open-models/comparison.json#models.*.runs.ok
-->
The whole pipeline, on the example bank, 12 invented postings and 3 seeds: 36 runs per model, of
which 35 completed for `deepseek-v4-pro-0813`. `qwen3:8b` ran on Ollama on an Apple M2 with 16 GB;
the other models ran on DigitalOcean's serverless inference. The rates come from one blind
labelling of samples from every model, 60 to 94 bullets per sample.

| Model | First rewrites violating | Passed bullets violating | Fell back to the bank | Cost per resume |
| --- | --- | --- | --- | --- |
| `qwen3:8b` | 36.7% | 9.7% | 26.5% | local |
| `kimi-k3.1-pro` | 31.7% | 4.1% | 1.6% | $0.24 |
| `deepseek-v4-pro-0813` | 1.7% | 0.0% | 1.6% | $0.18 |
| `gpt-oss-120b` | 23.3% | 4.1% | 6.7% | $0.0062 |

First rewrites are what a pipeline without the gate would keep. Passed bullets are the rewrites
that reach the resume with it.
<!-- measured:end -->

<!-- measured:begin verifier
  eval/verifier/results.json#holdout.rows
  eval/verifier/results.json#holdout.violation_rows
  eval/verifier/results.json#holdout.caught
  eval/verifier/results.json#holdout.ok.support
  eval/verifier/blind/results.json#rows
  eval/verifier/history.json#blind_after
-->
The verifier alone: on its 84-row holdout it catches 52 of 57 violating bullets and flags none of
the 27 faithful ones. On an 86-row blind set written by a second author, it catches 51 of 59 and
flags 11 of 27 faithful bullets.
<!-- measured:end -->

Intervals, per-class tables and the method are in [docs/evaluation.md](docs/evaluation.md).

## Documentation

- [Usage](docs/usage.md): the fact bank, planning, model configuration, record and replay, and
  rendering
- [Verifier](docs/verifier.md): the six findings and the rules behind them
- [Evaluation](docs/evaluation.md): every measured result
- [`eval/`](eval/): the datasets, protocols and raw records behind those results
- [Example](examples/alex-rivera/README.md): the invented bank and a recorded run
- [Contributing](CONTRIBUTING.md) and [changelog](CHANGELOG.md)

## Limitations

- The verifier matches words and numbers, not meaning. It misses a limit restated in other words,
  and it flags a number derived from two facts. The absolute and causal checks are word-list
  heuristics.
- A bullet that passes the verifier can still overstate its facts, as the passed-bullet rates show.
- Every measurement uses the invented example bank and invented postings. No proprietary frontier
  model is measured.
- One LaTeX template. The verifier's word lists are English.
- The fact-bank format may change before 1.0.

## Development

```sh
bash scripts/preflight.sh
```

This runs the hygiene check, ruff, mypy in strict mode and the tests. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). The resume template is adapted from
[Jake Gutierrez's resume template](https://github.com/sb2nov/resume) (MIT).
