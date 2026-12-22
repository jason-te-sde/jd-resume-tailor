# Usage

This page covers the fact bank, `tailor plan`, `tailor run` and `tailor render`, and the judge. The
verifier's rules are in [verifier.md](verifier.md), and the measured results in
[evaluation.md](evaluation.md).

## The fact bank

A bank is a JSON file with a list of `experiences`, each a `work` or a `project` entry with an id,
a title, bullets and, optionally, a `scope`. The format is defined by
[`src/tailor/bank/bank.schema.json`](../src/tailor/bank/bank.schema.json) and the
[example](../examples/alex-rivera/README.md) shows it in use. A bank records what is true about
your own work: what the repository holds, what was measured, and on a team project, which part
was yours and which the team owned. Three conventions matter:

- **Bullets are facts.** Each bullet of an entry is something a resume may restate, and the
  sentence the tool falls back to when a rewrite fails verification. An entry may instead list
  structured `facts` with their numbers.
- **`DO NOT CLAIM:` in a scope** lists what the bullets must not be stretched into, one claim per
  semicolon or sentence.
- **`Same project as <id>`** in a scope marks entries that describe one project, so a resume does
  not list it twice.

Unknown fields are errors, on purpose: a misspelled `scope` would otherwise be ignored without a
word, and the scope is where the limits live.

### Checking a bank

`tailor bank check` validates a bank and prints a summary of it (see the
[quick start](../README.md#quick-start)). A bank that breaks the format exits with status 1 and lists every problem with its path:

```text
invalid fact bank in my-bank.json: 2 problems
  $.experiences[0].id: required property is missing
  $.experiences[1].bullet_capabilities: has 2 items but there are 1 bullets; it needs one label per bullet
```

## Plan a resume

`tailor plan` reads a job description, chooses the entries and bullets that fit it, rewrites them
from the facts they cite, and keeps only what the verifier passes:

```sh
uv run tailor plan --jd examples/alex-rivera/jds/backend-engineer.txt \
  --bank examples/alex-rivera/bank.json --profile examples/alex-rivera/profile.json \
  --out plan.json
```

`--jd` is a text file or a URL. A Greenhouse, Lever or Ashby job URL is read through that board's
public JSON API; any other URL is fetched and reduced to text. The command writes `plan.json` and a
Markdown provenance report next to it (`plan.md`) and exits 0 when it has.

What happens, in order:

1. **Extract.** One model call turns the posting into title, company, responsibilities,
   requirements, nice-to-haves and keywords.
2. **Select.** One model call scores each candidate entry (every work entry, and projects with code)
   against the responsibilities. Everything after that is deterministic: two to three work entries
   and two to three projects that cover different responsibilities, never both halves of one
   project, each keeping two to four bullets in the order the model ranked them. Ties go to the
   smaller entry id.
3. **Rewrite.** One call per entry returns each bullet with the fact ids it cites. The prompt states
   the rules (no new numbers, technologies, absolutes or causes; round only the unflattering way;
   use the posting's words only where accurate), but the verifier enforces them. A bullet that
   fails the verifier, cites no fact, or cites a fact the entry does not have gets one retry, in
   which the model is shown what was wrong. If the retry fails too, the bank's own bullet is used
   and the plan records why. An entry with `adaptable: false` is copied without a model call.

The model is not chosen for you. Set it with `--model` and `--provider`, with `TAILOR_MODEL` and
`TAILOR_PROVIDER`, or in a `tailor.toml`; with none of them the command stops and says how.

```toml
[llm]
provider = "openai"                     # "anthropic", or "openai" for any OpenAI-compatible endpoint
model = "qwen3:8b"                      # a model id from your provider, or from `ollama list`
base_url = "http://localhost:11434/v1"  # openai provider only; this is a local Ollama
```

The Anthropic provider needs `ANTHROPIC_API_KEY`; an OpenAI endpoint needs `OPENAI_API_KEY` unless
it is local. No sampling parameters are sent. For Anthropic the answer comes back as the input of
one tool whose schema is the target schema; the Opus 5.5 and Sonnet 5.5 generations reject a forced
tool choice, so for those the request uses `auto` with a strict tool and an instruction to call it.

`TAILOR_CASSETTES=record` writes every model call to a file in `TAILOR_CASSETTE_DIR` (named by the
hash of the request); `replay` answers from those files with no model and no network, and says which
hash is missing if a prompt has changed. The recorded run in `examples/alex-rivera/` replays with:

```sh
TAILOR_CASSETTES=replay TAILOR_CASSETTE_DIR=examples/alex-rivera/cassettes \
TAILOR_PROVIDER=openai TAILOR_MODEL=qwen3:8b \
  uv run tailor plan --jd examples/alex-rivera/jds/backend-engineer.txt \
  --bank examples/alex-rivera/bank.json --out plan.json
```

## Render a resume

`tailor run` plans as above and then renders the plan to a one-page PDF:

```sh
uv run tailor run --jd examples/alex-rivera/jds/backend-engineer.txt \
  --bank examples/alex-rivera/bank.json --profile examples/alex-rivera/profile.json \
  --out out/
```

It writes `resume.tex`, `resume.pdf`, `plan.json` and `provenance.md` (the plan's report plus what
was dropped to fit) to `--out`. `tailor render --plan plan.json --profile profile.json --out out/`
renders an existing plan with no model. Both need `pdflatex` (or `xelatex`) on the path and say how
to install one when there is none; poppler's `pdftotext` is optional and switches on the layout
checks that read the PDF. The recorded run replays offline (set `TAILOR_CASSETTES=replay`,
`TAILOR_CASSETTE_DIR=examples/alex-rivera/cassettes`, `TAILOR_PROVIDER=openai` and
`TAILOR_MODEL=qwen3:8b`); its output is in [`examples/alex-rivera/out/`](../examples/alex-rivera/out/):

![The top half of the rendered example resume](../examples/alex-rivera/out/resume-top.png)

What the renderer does, and does not:

- **The template** is [Jake Gutierrez's resume template](https://github.com/sb2nov/resume) (MIT, the
  attribution and licence are kept in the file), with placeholders in place of the body. It holds no
  text to escape: every string from the plan or the profile goes through one tested function
  (`escape_latex`, or `escape_url` for links) as it is placed. The profile is plain text, not LaTeX.
  Its coursework, activities and awards are not rendered.
- **The engine** is pdflatex, retried with xelatex if the first fails on a font or a Unicode
  character.
- **The checks** read the log (page count, overfull boxes), the PDF (bullet gaps, bullets that wrap,
  how full the page is, whether the text extracts for an ATS) and the plan (bullets of one entry
  that start with the same word). The provenance report prints them.
- **Fitting.** If the PDF is over one page, the last bullet of an entry (the selection ranked them,
  most useful first) is dropped, from the lowest-scoring entry that still has more than two; when
  every entry is down to two, whole entries go, lowest score first, and the last work entry stays.
  The PDF is rebuilt after each drop, and the provenance report lists every drop in order with its
  reason. A bullet is never shortened or reworded, since a reworded bullet would not have passed the
  verifier. `--one-line-bullets` also drops until no bullet wraps, which most real bullets do (every
  bullet of the example resume wraps), so it is off by default and only reported.
- **Not done.** The page is never filled: if the plan is short the page stays short, and no bullet
  is added back. `fit` cannot help a plan whose two-bullet entries already overflow; it then exits
  1 and says so.

## Judge bullets

`tailor judge` asks a model the verifier's six questions about each bullet, against the facts it
cites, and gives a short reason. It uses the same provider layer and the same bullets file as
`tailor verify`:

```sh
uv run tailor judge --bank examples/alex-rivera/bank.json --bullets bullets.json
```

The judge is a second reader, not an authority: `tailor eval judge` scores it per class next to the
verifier on the same labelled rows. The results are in [evaluation.md](evaluation.md).
