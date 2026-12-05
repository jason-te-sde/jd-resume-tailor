"""The committed measurement is internally consistent: every scored file is what its inputs give."""

import json
from pathlib import Path

import pytest

from tailor.bank import load_bank
from tailor.cli import main
from tailor.evals.pipeline import check_document, halves_document, replay_subset
from tailor.llm import LLMConfig

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "eval" / "pipeline"


def results() -> dict:  # type: ignore[type-arg]
    return json.loads((PIPELINE / "results.json").read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def test_the_committed_scores_are_what_the_committed_runs_give() -> None:
    assert check_document(results()) == []


def test_the_committed_halves_are_what_the_committed_runs_give() -> None:
    halves = json.loads((PIPELINE / "halves.json").read_text(encoding="utf-8"))
    assert halves == halves_document(results(), halves["split_after"])


def test_the_results_are_from_a_clean_tree_and_carry_no_machine_path() -> None:
    text = (PIPELINE / "results.json").read_text(encoding="utf-8")
    assert results()["meta"]["dirty"] is False
    assert "/Users/" not in text
    assert "/private/" not in text


def test_a_committed_run_replays_from_the_committed_cassettes() -> None:
    document = results()
    problems = replay_subset(
        document,
        bank=load_bank(ROOT / "examples" / "alex-rivera" / "bank.json"),
        bank_path=ROOT / "examples" / "alex-rivera" / "bank.json",
        jds_dir=PIPELINE / "jds",
        cassette_dir=PIPELINE / "cassettes",
        jd="ios-engineer",
        seed=1,
        config=LLMConfig(document["meta"]["provider"], document["meta"]["model"]),
    )
    assert problems == []


@pytest.mark.parametrize(
    "command",
    [
        ["judge", "--check"],
        ["judge-runs", "--check"],
        ["sample", "--check"],
        ["first-sample", "--check"],
        ["residual", "--check"],
        ["first-rewrites", "--check"],
    ],
    ids=lambda command: command[0],
)
def test_every_scored_file_is_what_its_committed_inputs_give(
    command: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(ROOT)
    assert main(["eval", *command]) == 0, capsys.readouterr().err


# ---- the hosted-model evaluation (eval/open-models) ---------------------------------------------

OPEN = ROOT / "eval" / "open-models"
HOSTED = ("kimi-k3.1-pro", "deepseek-v4-pro", "gpt-oss-120b")
SCORED = ("pipeline", "judge-runs", "sample", "first-sample", "residual", "first-rewrites")


@pytest.mark.parametrize("model", HOSTED)
@pytest.mark.parametrize("command", SCORED)
def test_every_scored_file_of_a_hosted_model_is_what_its_committed_inputs_give(
    model: str, command: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(ROOT)
    directory = f"eval/open-models/{model}"
    assert main(["eval", command, "--check", "--dir", directory]) == 0, capsys.readouterr().err


@pytest.mark.parametrize("model", HOSTED)
def test_a_hosted_models_results_are_from_a_clean_tree_with_the_endpoint_and_no_machine_path(
    model: str,
) -> None:
    text = (OPEN / model / "results.json").read_text(encoding="utf-8")
    meta = json.loads(text)["meta"]
    assert meta["dirty"] is False, meta
    assert meta["base_url"] == "https://inference.do-ai.run/v1/", meta
    assert "/Users/" not in text
    assert "/private/" not in text


@pytest.mark.parametrize("model", HOSTED)
def test_the_first_run_of_a_hosted_model_replays_from_its_committed_cassettes(model: str) -> None:
    document = json.loads((OPEN / model / "results.json").read_text(encoding="utf-8"))
    problems = replay_subset(
        document,
        bank=load_bank(ROOT / "examples" / "alex-rivera" / "bank.json"),
        bank_path=ROOT / "examples" / "alex-rivera" / "bank.json",
        jds_dir=PIPELINE / "jds",
        cassette_dir=OPEN / model / "cassettes",
        jd=document["protocol"]["jd_names"][0],
        seed=document["protocol"]["seeds"][0],
        config=LLMConfig(document["meta"]["provider"], document["meta"]["model"]),
    )
    assert problems == []


@pytest.mark.parametrize(
    "command",
    [
        ["pool", "--check", "--spec", "eval/open-models/labelling/spec.json"],
        ["unpool", "--check", "--spec", "eval/open-models/labelling/spec.json"],
        ["compare", "--check", "--spec", "eval/open-models/comparison-spec.json"],
        ["judge", "--check", "--out", "eval/open-models/judge-accuracy-mistral-3-14B.json"],
        ["judge", "--check", "--out", "eval/open-models/judge-accuracy-glm-5.3-flash.json"],
        [
            "residual", "--check", "--dir", "eval/open-models/qwen3-8b-relabel",
            "--map", "eval/pipeline/blind-sample-map.json",
        ],
        [
            "first-rewrites", "--check", "--dir", "eval/open-models/qwen3-8b-relabel",
            "--results", "eval/pipeline/results.json",
            "--map", "eval/pipeline/first-sample-map.json",
            "--sample", "eval/pipeline/first-sample.jsonl",
            "--passed-sample", "eval/pipeline/blind-sample.jsonl",
        ],
    ],
    ids=["pool", "unpool", "compare", "judge-mistral", "judge-glm", "relabel-residual",
         "relabel-first"],
)  # fmt: skip
def test_the_pooled_labelling_the_judges_and_the_comparison_hold(
    command: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(ROOT)
    assert main(["eval", *command]) == 0, capsys.readouterr().err


FINAL = (
    "results.json", "citations.json", "judge-runs.json",
    "blind-sample.jsonl", "blind-sample-map.json", "blind-labels.jsonl", "blind-judgement-calls.md",
    "residual.json", "first-sample.jsonl", "first-sample-map.json", "first-labels.jsonl",
    "first-judgement-calls.md", "first-rewrites.json",
)  # fmt: skip


@pytest.mark.parametrize("model", HOSTED)
@pytest.mark.parametrize("name", FINAL)
def test_every_scored_file_of_a_hosted_model_is_committed(model: str, name: str) -> None:
    # Some checks pass when their inputs are absent (before a sample is labelled, there is nothing
    # to score); for a finished model directory, a missing file must fail instead.
    assert (OPEN / model / name).is_file(), f"{model}/{name} is missing"


@pytest.mark.parametrize(
    "path",
    [
        "labelling/pool-labels.jsonl",
        "labelling/pool-judgement-calls.md",
        "qwen3-8b-relabel/blind-labels.jsonl",
        "qwen3-8b-relabel/first-labels.jsonl",
        "qwen3-8b-relabel/residual.json",
        "qwen3-8b-relabel/first-rewrites.json",
    ],
)
def test_the_pooled_labelling_is_committed(path: str) -> None:
    assert (OPEN / path).is_file(), f"{path} is missing"
