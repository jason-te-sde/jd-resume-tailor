#!/usr/bin/env bash
# The hosted-model evaluation (eval/open-models/): every scored file is what its committed inputs
# give, with no model and no network. CI and preflight both run this.
#
#   bash scripts/check_open_models.sh
#
# The list of model directories is fixed on purpose: a directory that went missing must fail the
# check, not be skipped.
set -euo pipefail
cd "$(dirname "$0")/.."

base=eval/open-models
models=(kimi-k3.1-pro deepseek-v4-pro gpt-oss-120b)
relabel="$base/qwen3-8b-relabel"

# Some checks pass when their inputs are absent (before a sample is labelled there is nothing to
# score); here every file is final, so a missing one fails first.
final=(results.json citations.json judge-runs.json blind-sample.jsonl blind-sample-map.json
  blind-labels.jsonl blind-judgement-calls.md residual.json first-sample.jsonl
  first-sample-map.json first-labels.jsonl first-judgement-calls.md first-rewrites.json)
for model in "${models[@]}"; do
  for name in "${final[@]}"; do
    test -f "$base/$model/$name" || { echo "missing: $base/$model/$name" >&2; exit 1; }
  done
done
for path in labelling/pool-labels.jsonl labelling/pool-judgement-calls.md \
    qwen3-8b-relabel/blind-labels.jsonl qwen3-8b-relabel/first-labels.jsonl \
    qwen3-8b-relabel/residual.json qwen3-8b-relabel/first-rewrites.json; do
  test -f "$base/$path" || { echo "missing: $base/$path" >&2; exit 1; }
done

for model in "${models[@]}"; do
  dir="$base/$model"
  echo "== $dir"
  uv run tailor eval pipeline --check --dir "$dir"
  # the first run of the matrix (backend-engineer, seed 1), rebuilt from its cassettes
  uv run tailor eval pipeline --replay --dir "$dir"
  for scored in judge-runs sample first-sample residual first-rewrites; do
    uv run tailor eval "$scored" --check --dir "$dir"
  done
done

echo "== $relabel (the pool's labels of the committed qwen3:8b samples)"
uv run tailor eval residual --check --dir "$relabel" --map eval/pipeline/blind-sample-map.json
uv run tailor eval first-rewrites --check --dir "$relabel" \
  --results eval/pipeline/results.json --map eval/pipeline/first-sample-map.json \
  --sample eval/pipeline/first-sample.jsonl --passed-sample eval/pipeline/blind-sample.jsonl

echo "== the hosted judge candidates, rescored from their recorded verdicts"
for judge in mistral-3-14B glm-5.3-flash; do
  uv run tailor eval judge --check --out "$base/judge-accuracy-$judge.json"
done

echo "== the pool and the comparison"
uv run tailor eval pool --spec "$base/labelling/spec.json" --check
uv run tailor eval unpool --spec "$base/labelling/spec.json" --check
uv run tailor eval compare --spec "$base/comparison-spec.json" --check
