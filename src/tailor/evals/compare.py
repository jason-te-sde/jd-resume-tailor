"""The comparison of models: what each one's runs, labels and tokens give, side by side.

Every figure is copied from a scored file (the results' scores, the labelled first rewrites, the
residual rate) or computed from the runs' tokens at list prices, so the comparison holds nothing
the files it reads do not. A model without a price (a local one) has no cost. :func:`agreement`
compares two labellings of the same rows.
"""

from __future__ import annotations

import statistics
from collections.abc import Mapping, Sequence
from typing import Any, Final

COMPARISON_VERSION: Final = 1
_PLACES: Final = 8


class CompareError(Exception):
    """The comparison cannot be built from its inputs."""


def run_costs(runs: Sequence[Mapping[str, Any]], price: Mapping[str, float]) -> list[float]:
    """The cost of each run in US dollars: its tokens at ``price`` (dollars per million)."""
    return [
        round(
            (run["input_tokens"] * price["input"] + run["output_tokens"] * price["output"]) / 1e6,
            _PLACES,
        )
        for run in runs
    ]


def _cost(document: Mapping[str, Any], price: Mapping[str, float] | None) -> tuple[Any, Any]:
    if price is None:
        return None, None
    every = run_costs(document["runs"], price)
    completed = [c for c, r in zip(every, document["runs"], strict=True) if r["status"] == "ok"]
    spread = (
        {
            "median": round(statistics.median(completed), _PLACES),
            "min": min(completed),
            "max": max(completed),
        }
        if completed
        else None
    )
    return spread, round(sum(every), _PLACES)


def _first(first: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if first is None:
        return None
    rate, flag = first["violation_rate"], first["gate_off_flag"]
    return {
        "frame": first["frame"],
        "sampled": first["sampled"],
        "violating": rate["violating"],
        "percent": rate["percent"],
        "interval_percent": rate["interval_percent"],
        "by_class": first["labelled"]["by_class"],
        "verifier_flagged": flag["flagged"],
        "verifier_flagged_violating": flag["flagged_violating"],
        "precision": flag["precision"],
        "recall": flag["recall"],
        "precision_percent": flag["precision_percent"],
        "recall_percent": flag["recall_percent"],
        "judgement_calls": first["judgement_calls"],
    }


def _residual(residual: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if residual is None:
        return None
    rate = residual["residual"]
    return {
        "labelled": residual["labelled"]["rows"],
        "labelled_violating": residual["labelled"]["violating"],
        "by_class": residual["labelled"]["by_class"],
        "flagged": residual["census"]["flagged"],
        "confirmed": residual["census"]["confirmed"],
        "random_sampled": residual["random"]["sampled"],
        "random_violations": residual["random"]["violations"],
        "frame": rate["frame"],
        "estimate": rate["estimate"],
        "percent": rate["percent"],
        "interval_percent": rate["interval_percent"],
        "faithful_percent": rate["faithful_percent"],
        "judgement_calls": residual["judgement_calls"],
    }


def model_entry(
    results: Mapping[str, Any],
    first: Mapping[str, Any] | None,
    residual: Mapping[str, Any] | None,
    price: Mapping[str, float] | None,
) -> dict[str, Any]:
    """One model's row of the comparison.

    Args:
        results: Its pipeline results (runs, meta, scores).
        first: Its scored first-rewrite labels, or ``None`` when not labelled.
        residual: Its scored residual sample, or ``None`` when not labelled.
        price: Its list price in dollars per million input and output tokens, or ``None`` for a
            model that costs nothing per token (a local one).
    """
    scores, meta = results["scores"], results["meta"]
    per_resume, totals = scores["per_resume"], scores["totals"]
    cost_per_resume, cost_total = _cost(results, price)
    return {
        "model": meta["model"],
        "base_url": meta.get("base_url"),
        "commit": meta["commit"],
        "price": dict(price) if price is not None else None,
        "runs": scores["runs"],
        "bullets_rewritten": scores["bullets"]["rewritten"],
        "gate_off": {
            "flagged": scores["gate_off"]["flagged"],
            "percent": scores["gate_off"]["percent"],
        },
        "structural": scores["gate_off"]["structural"],
        "copied_citation": scores["gate_off"]["copied_citation"],
        "gate_on": {
            outcome: dict(share)
            for outcome, share in scores["gate_on"].items()
            if outcome in ("first_pass", "after_retry", "fallback")
        },
        "first_rewrites": _first(first),
        "residual": _residual(residual),
        "per_resume": {
            "calls": per_resume["calls"]["median"],
            "input_tokens": per_resume["input_tokens"]["median"],
            "output_tokens": per_resume["output_tokens"]["median"],
            "seconds": per_resume["seconds"]["median"],
            "cost_usd": cost_per_resume,
        },
        "totals": {**totals, "cost_usd": cost_total},
    }


def agreement(
    first: Mapping[str, Sequence[str]], second: Mapping[str, Sequence[str]]
) -> dict[str, Any]:
    """How two labellings of the same rows agree: on the exact labels, and on violating or not.

    Raises:
        CompareError: The two do not label the same rows.
    """
    if set(first) != set(second):
        raise CompareError("the two labellings do not cover the same rows")
    rows = sorted(first)
    bad_first = {i for i in rows if "ok" not in first[i]}
    bad_second = {i for i in rows if "ok" not in second[i]}
    same_labels = sum(sorted(first[i]) == sorted(second[i]) for i in rows)
    same_verdict = sum((i in bad_first) == (i in bad_second) for i in rows)
    total = len(rows)
    return {
        "rows": total,
        "same_labels": same_labels,
        "same_labels_percent": same_labels * 100 / total if total else None,
        "same_verdict": same_verdict,
        "same_verdict_percent": same_verdict * 100 / total if total else None,
        "both_violating": len(bad_first & bad_second),
        "only_first": len(bad_first - bad_second),
        "only_second": len(bad_second - bad_first),
        "both_ok": total - len(bad_first | bad_second),
        "violating_first": len(bad_first),
        "violating_second": len(bad_second),
    }


def judge_spend(
    documents: Sequence[Mapping[str, Any]], price: Mapping[str, float]
) -> dict[str, Any]:
    """What a hosted judge cost: the tokens its files record (``meta.usage``) at ``price``."""
    tokens_in = sum(d["meta"]["usage"]["input_tokens"] for d in documents)
    tokens_out = sum(d["meta"]["usage"]["output_tokens"] for d in documents)
    cost = (tokens_in * price["input"] + tokens_out * price["output"]) / 1e6
    return {
        "input_tokens": tokens_in,
        "output_tokens": tokens_out,
        "cost_usd": round(cost, _PLACES),
    }


def build_comparison(
    entries: Mapping[str, dict[str, Any]],
    agreements: Mapping[str, dict[str, Any]],
    *,
    prices: Mapping[str, Any],
    probe_usd: float,
    judges: Mapping[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """The comparison document: the models, the agreements, and what was spent in all.

    The spend is the probe, the total cost of every priced model's runs, and each hosted judge's
    tokens (:func:`judge_spend`).
    """
    runs_usd = sum(e["totals"]["cost_usd"] for e in entries.values() if e["price"] is not None)
    judged = dict(judges or {})
    judges_usd = sum(j["cost_usd"] for j in judged.values())
    return {
        "version": COMPARISON_VERSION,
        "prices": {"source": prices.get("source"), "read_on": prices.get("read_on")},
        "models": dict(entries),
        "agreement": dict(agreements),
        "spend": {
            "probe_usd": probe_usd,
            "runs_usd": round(runs_usd, _PLACES),
            "judges": judged,
            "judges_usd": round(judges_usd, _PLACES),
            "total_usd": round(probe_usd + runs_usd + judges_usd, _PLACES),
        },
    }
