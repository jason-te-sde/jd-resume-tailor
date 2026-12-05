"""The comparison of models: quality and cost per resume, from the scored files."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from tailor.cli import main
from tailor.evals.compare import CompareError, agreement, model_entry, run_costs

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "eval" / "pipeline"
PRICE = {"input": 2.0, "output": 10.0}


def load(name: str) -> Any:
    return json.loads((PIPELINE / name).read_text(encoding="utf-8"))


def runs(*tokens: tuple[int, int, str]) -> list[dict[str, Any]]:
    return [{"input_tokens": i, "output_tokens": o, "status": s} for i, o, s in tokens]


def test_a_run_costs_its_tokens_at_the_list_prices() -> None:
    costs = run_costs(runs((1_000_000, 100_000, "ok"), (500_000, 0, "ok")), PRICE)
    assert costs == [3.0, 1.0]


def test_the_cost_per_resume_is_over_completed_runs_and_the_total_over_every_run() -> None:
    document = load("results.json")
    document["runs"] = [
        {**document["runs"][0], "input_tokens": 1_000_000, "output_tokens": 0},
        {**document["runs"][1], "input_tokens": 3_000_000, "output_tokens": 0},
        {**document["runs"][2], "input_tokens": 9_000_000, "output_tokens": 0, "status": "failed"},
    ]
    entry = model_entry(document, None, None, PRICE)
    assert entry["per_resume"]["cost_usd"] == {"median": 4.0, "min": 2.0, "max": 6.0}, entry
    assert entry["totals"]["cost_usd"] == 26.0, entry


def test_a_local_model_has_no_cost() -> None:
    entry = model_entry(load("results.json"), None, None, None)
    assert entry["per_resume"]["cost_usd"] is None
    assert entry["totals"]["cost_usd"] is None


def test_an_entry_carries_the_scores_of_its_files() -> None:
    results, first, residual = (
        load("results.json"),
        load("first-rewrites.json"),
        load("residual.json"),
    )
    entry = model_entry(results, first, residual, None)
    assert entry["model"] == "qwen3:8b"
    assert entry["runs"] == {"total": 36, "ok": 36, "failed": 0}
    assert entry["bullets_rewritten"] == 442
    assert entry["gate_off"] == {
        "flagged": 238,
        "percent": results["scores"]["gate_off"]["percent"],
    }
    assert entry["gate_on"]["fallback"]["bullets"] == 117
    assert entry["first_rewrites"]["violating"] == 19
    assert entry["first_rewrites"]["sampled"] == 60
    assert (
        entry["first_rewrites"]["interval_percent"] == first["violation_rate"]["interval_percent"]
    )
    assert (
        entry["first_rewrites"]["precision_percent"] == first["gate_off_flag"]["precision_percent"]
    )
    assert entry["residual"]["percent"] == residual["residual"]["percent"]
    assert entry["residual"]["estimate"] == 29.4
    assert entry["per_resume"]["input_tokens"] == 27884.5
    assert entry["per_resume"]["calls"] == 10


def test_an_entry_without_labels_has_no_labelled_rates() -> None:
    entry = model_entry(load("results.json"), None, None, None)
    assert entry["first_rewrites"] is None
    assert entry["residual"] is None


def test_agreement_counts_rows_with_the_same_labels_and_the_same_verdict() -> None:
    a = {"s-1": ["ok"], "s-2": ["do_not_claim"], "s-3": ["escalation_causal"], "s-4": ["ok"]}
    b = {"s-1": ["ok"], "s-2": ["fabricated_entity"], "s-3": ["ok"], "s-4": ["number_drift"]}
    found = agreement(a, b)
    assert found["rows"] == 4
    assert found["same_labels"] == 1
    assert found["same_verdict"] == 2
    assert found["both_violating"] == 1
    assert found["only_first"] == 1
    assert found["only_second"] == 1
    assert found["both_ok"] == 1
    assert found["same_verdict_percent"] == 50.0


def test_agreement_needs_the_same_rows_on_both_sides() -> None:
    with pytest.raises(CompareError, match="same rows"):
        agreement({"s-1": ["ok"]}, {"s-2": ["ok"]})


@pytest.fixture
def spec(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    shutil.copytree(PIPELINE, tmp_path / "base", ignore=shutil.ignore_patterns("cassettes"))
    (tmp_path / "prices.json").write_text(
        json.dumps({"source": "https://example.com/pricing", "read_on": "2026-12-04",
                    "models": {"paid": {"input": 2.0, "output": 10.0}}}),
        encoding="utf-8",
    )  # fmt: skip
    (tmp_path / "probe.json").write_text(json.dumps({"total_cost_usd": 0.5}), encoding="utf-8")
    document = {
        "out": "comparison.json",
        "prices": "prices.json",
        "probe": "probe.json",
        "models": {
            "local": {"dir": "base", "price": None},
            "paid": {"dir": "base", "price": "paid"},
        },
        "agreement": {
            "passed": {"first": "base/blind-labels.jsonl", "second": "base/blind-labels.jsonl"}
        },
    }
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_compare_writes_the_comparison_and_the_check_holds_it(
    spec: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["eval", "compare", "--spec", str(spec)]) == 0, capsys.readouterr().err
    written = json.loads((spec.parent / "comparison.json").read_text(encoding="utf-8"))
    assert written["models"]["local"]["totals"]["cost_usd"] is None
    paid = written["models"]["paid"]["totals"]["cost_usd"]
    assert paid == pytest.approx((988_610 * 2.0 + 77_124 * 10.0) / 1e6)
    assert written["spend"]["probe_usd"] == 0.5
    assert written["spend"]["total_usd"] == pytest.approx(paid + 0.5)
    assert written["agreement"]["passed"]["same_labels"] == 94
    assert main(["eval", "compare", "--spec", str(spec), "--check"]) == 0
    written["models"]["paid"]["bullets_rewritten"] += 1
    (spec.parent / "comparison.json").write_text(json.dumps(written), encoding="utf-8")
    assert main(["eval", "compare", "--spec", str(spec), "--check"]) == 1
    assert "bullets_rewritten" in capsys.readouterr().err


def test_a_scored_file_the_spec_implies_must_exist(
    spec: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # A comparison that quietly left out a model's labelled rates would look complete.
    (spec.parent / "base" / "residual.json").unlink()
    assert main(["eval", "compare", "--spec", str(spec)]) == 2
    assert "residual.json" in capsys.readouterr().err


def test_an_agreement_the_spec_names_must_have_both_label_files(
    spec: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    document = json.loads(spec.read_text(encoding="utf-8"))
    document["agreement"]["passed"]["second"] = "base/missing-labels.jsonl"
    spec.write_text(json.dumps(document), encoding="utf-8")
    assert main(["eval", "compare", "--spec", str(spec)]) == 2
    assert "missing-labels.jsonl" in capsys.readouterr().err


def test_the_spend_counts_the_judges_from_the_usage_their_files_record(
    spec: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    prices = json.loads((spec.parent / "prices.json").read_text(encoding="utf-8"))
    prices["judges"] = {"judge": {"input": 1.0, "output": 2.0}}
    (spec.parent / "prices.json").write_text(json.dumps(prices), encoding="utf-8")
    document = json.loads(spec.read_text(encoding="utf-8"))
    document["judges"] = {"judge": ["base/judge-accuracy.json", "base/judge-runs.json"]}
    spec.write_text(json.dumps(document), encoding="utf-8")
    assert main(["eval", "compare", "--spec", str(spec)]) == 0, capsys.readouterr().err
    written = json.loads((spec.parent / "comparison.json").read_text(encoding="utf-8"))
    tokens_in = 250_417 + 441_298
    tokens_out = 15_430 + 29_943
    judges = written["spend"]["judges"]["judge"]
    assert judges["input_tokens"] == tokens_in, judges
    assert judges["output_tokens"] == tokens_out, judges
    assert judges["cost_usd"] == pytest.approx((tokens_in * 1.0 + tokens_out * 2.0) / 1e6)
    assert written["spend"]["total_usd"] == pytest.approx(
        written["spend"]["probe_usd"] + written["spend"]["runs_usd"] + judges["cost_usd"]
    )
