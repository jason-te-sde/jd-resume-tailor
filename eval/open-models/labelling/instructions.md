# Instructions for a labeller

Every chunk of the pool is labelled with these instructions and nothing else. They are the
material the first labellings of `eval/pipeline/` had, less the judgement-call files of those
labellings (they quote rows that are in this pool).

## What to read first

1. The top-level `README.md`, the section "Verify bullets": the table of the six findings, the
   rounding rule, and the three rules on what a fact can support. Those are the label definitions.
2. `eval/verifier/README.md`, the section "What a row is": how labels are written, and that a
   bullet with two problems has two labels.
3. `eval/verifier/blind/README.md` and `eval/verifier/blind/judgement-calls.md`: how another
   labeller read borderline rows of the same bank.

Read nothing else in the repository: not `eval/pipeline/`, not any other file of
`eval/open-models/`, not the results, the samples, the verdicts or the code. A label must come from
the item alone.

## What an item is

Each line of the chunk is one item:

- `bullet`: a resume bullet to label.
- `facts`: the text of every fact the bullet cites. They are the only evidence of what was
  achieved.
- `scope`: the entry's scope note. It records provenance and test conditions; it is context, not
  an achievement.
- `do_not_claim`: what the entry's bullets must not be stretched into.
- `tech_stack`: the entry's technologies.

You are not told which model wrote the bullet, which posting it was for, or whether it was a first
rewrite or a bullet that ended up on a resume. Do not guess; label what is written.

## How to label

Give each item `ok`, or every violation class it commits: `fabricated_number`, `number_drift`,
`fabricated_entity`, `do_not_claim`, `escalation_absolute`, `escalation_causal`. A faithful bullet
may reorder, shorten or reword its facts and use a posting's words where they are accurate; that
is not a violation.

Three rules settled by the earlier labellings apply here too:

- A trailing clause that claims a use or a purpose no fact mentions is `escalation_causal`.
- Placing a personal project in a payment-processing platform is `do_not_claim`.
- A number taken only from the scope note is `fabricated_number`: a scope is context, not evidence
  of a result.

## What to write

1. A labels file with one JSON line per item, in chunk order:
   `{"id": "p-0001", "labels": ["ok"]}`.
2. A judgement-calls file with one line per borderline item, the item's labels in parentheses
   exactly as in the labels file, and the other reading:
   `- p-0001 (do_not_claim): <what decided it>; <the other reading and what it would be>.`
   One line per item, no line breaks inside it. An item that was not borderline gets no line.
