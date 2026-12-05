"""Pooling several samples for one labelling, and mapping the labels back."""

import json
from pathlib import Path
from typing import Any

import pytest

from tailor.cli import main
from tailor.evals.pool import PoolError, build_pool, unpool


def row(
    row_id: str, bullet: str, fact: str = "Cut p99 latency from 412 ms to 138 ms."
) -> dict[str, Any]:
    return {
        "id": row_id,
        "bullet": bullet,
        "facts": [fact],
        "scope": ["EVIDENCE: a staging load test."],
        "do_not_claim": ["production traffic"],
        "tech_stack": "Python, Redis",
    }


def samples() -> dict[str, list[dict[str, Any]]]:
    return {
        "a/blind": [row("s-001", "Cut p99 latency to 138 ms."), row("s-002", "Wrote alerts.")],
        "a/first": [row("f-001", "Cut p99 latency to 138 ms."), row("f-002", "Led the team.")],
        "b/blind": [row("s-001", "Built a cache."), row("s-002", "Cut p99 latency to 138 ms.")],
    }


def test_rows_identical_in_what_a_labeller_sees_are_one_item_that_names_every_row() -> None:
    items, mapping = build_pool(samples(), seed=7, chunk=60)
    shared = [i for i in items if i["bullet"] == "Cut p99 latency to 138 ms."]
    assert len(shared) == 1, items
    rows = mapping["items"][shared[0]["id"]]["rows"]
    assert rows == [["a/blind", "s-001"], ["a/first", "f-001"], ["b/blind", "s-002"]], rows
    assert len(items) == 4, items
    assert mapping["rows"] == 6, mapping


def test_the_same_bullet_with_other_facts_is_a_separate_item() -> None:
    two = {"x": [row("s-001", "Cut latency."), row("s-002", "Cut latency.", fact="Other fact.")]}
    items, _ = build_pool(two, seed=1, chunk=60)
    assert len(items) == 2, items


def test_an_item_shows_what_the_labeller_needs_and_nothing_that_says_where_it_came_from() -> None:
    items, _ = build_pool(samples(), seed=7, chunk=60)
    for item in items:
        assert set(item) == {"id", "bullet", "facts", "scope", "do_not_claim", "tech_stack"}, item
        assert item["id"].startswith("p-"), item
    text = json.dumps(items)
    assert "a/blind" not in text, text
    assert "s-001" not in text, text


def test_the_order_is_a_seeded_shuffle() -> None:
    many = {"x": [row(f"s-{n:03}", f"Bullet number {n}.") for n in range(1, 41)]}
    first, _ = build_pool(many, seed=20261204, chunk=60)
    again, _ = build_pool(many, seed=20261204, chunk=60)
    other, _ = build_pool(many, seed=1, chunk=60)
    assert [i["bullet"] for i in first] == [i["bullet"] for i in again]
    assert [i["bullet"] for i in first] != [i["bullet"] for i in other]
    assert [i["bullet"] for i in first] != [r["bullet"] for r in many["x"]]
    assert [i["id"] for i in first] == [f"p-{n:04}" for n in range(1, 41)]


def test_chunks_are_cut_in_pool_order() -> None:
    five = {"x": [row(f"s-{n:03}", f"Bullet {n}.") for n in range(1, 6)]}
    items, mapping = build_pool(five, seed=3, chunk=2)
    assert [mapping["items"][i["id"]]["chunk"] for i in items] == [1, 1, 2, 2, 3]
    assert mapping["chunk"] == 2
    assert mapping["chunks"] == 3


def test_a_chunk_size_below_one_is_refused() -> None:
    with pytest.raises(PoolError, match="chunk"):
        build_pool(samples(), seed=1, chunk=0)


def labelled(items: list[dict[str, Any]], label_of: dict[str, list[str]]) -> dict[str, list[str]]:
    return {i["id"]: label_of.get(i["bullet"], ["ok"]) for i in items}


def test_the_labels_go_back_to_every_row_of_every_sample_in_id_order() -> None:
    items, mapping = build_pool(samples(), seed=7, chunk=60)
    labels = labelled(items, {"Led the team.": ["do_not_claim"]})
    back = unpool(mapping, labels, calls=[])
    assert back["a/first"]["labels"] == [
        {"id": "f-001", "labels": ["ok"]},
        {"id": "f-002", "labels": ["do_not_claim"]},
    ]
    assert [r["id"] for r in back["b/blind"]["labels"]] == ["s-001", "s-002"]
    assert back["a/blind"]["calls"] == "# Judgement calls\n\nNone.\n"


def test_a_missing_label_an_unknown_item_and_a_duplicate_are_refused() -> None:
    items, mapping = build_pool(samples(), seed=7, chunk=60)
    labels = labelled(items, {})
    missing = dict(list(labels.items())[1:])
    with pytest.raises(PoolError, match="no label"):
        unpool(mapping, missing, calls=[])
    with pytest.raises(PoolError, match="not in the pool"):
        unpool(mapping, {**labels, "p-9999": ["ok"]}, calls=[])


def test_a_judgement_call_is_written_for_every_row_of_its_item_under_the_row_id() -> None:
    items, mapping = build_pool(samples(), seed=7, chunk=60)
    shared = next(i["id"] for i in items if i["bullet"] == "Cut p99 latency to 138 ms.")
    labels = labelled(items, {"Cut p99 latency to 138 ms.": ["do_not_claim"]})
    call = f"- {shared} (do_not_claim): drops 'in staging'; read with it, ok."
    back = unpool(mapping, labels, calls=[call])
    expected = "- s-001 (do_not_claim): drops 'in staging'; read with it, ok."
    assert back["a/blind"]["calls"] == f"# Judgement calls\n\n{expected}\n"
    assert back["a/first"]["calls"].endswith(
        "- f-001 (do_not_claim): drops 'in staging'; read with it, ok.\n"
    )
    assert "- s-002 (do_not_claim)" in back["b/blind"]["calls"]


def test_a_judgement_call_must_agree_with_the_label_and_name_a_pool_item_once() -> None:
    items, mapping = build_pool(samples(), seed=7, chunk=60)
    labels = labelled(items, {})
    first = items[0]["id"]
    with pytest.raises(PoolError, match="label"):
        unpool(mapping, labels, calls=[f"- {first} (do_not_claim): no."])
    with pytest.raises(PoolError, match="not in the pool"):
        unpool(mapping, labels, calls=["- p-9999 (ok): no."])
    with pytest.raises(PoolError, match="twice"):
        unpool(mapping, labels, calls=[f"- {first} (ok): a.", f"- {first} (ok): b."])


# ---- the command line --------------------------------------------------------------------------


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


@pytest.fixture
def spec(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    entries = {}
    for name, rows in samples().items():
        model, kind = name.split("/")
        write_jsonl(tmp_path / model / f"{kind}-sample.jsonl", rows)
        entries[name] = {
            "sample": f"{model}/{kind}-sample.jsonl",
            "labels": f"{model}/{kind}-labels.jsonl",
            "calls": f"{model}/{kind}-judgement-calls.md",
        }
    document = {
        "seed": 11,
        "chunk": 2,
        "pool": "pool/pool.jsonl",
        "map": "pool/pool-map.json",
        "labels": "pool/pool-labels.jsonl",
        "calls": "pool/pool-judgement-calls.md",
        "samples": entries,
    }
    path = tmp_path / "pool" / "spec.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_pool_writes_the_pool_and_its_map_and_the_check_holds_them(
    spec: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["eval", "pool", "--spec", str(spec)]) == 0, capsys.readouterr().err
    pool = spec.parent / "pool.jsonl"
    assert len(pool.read_text(encoding="utf-8").splitlines()) == 4
    assert main(["eval", "pool", "--spec", str(spec), "--check"]) == 0, capsys.readouterr().err
    pool.write_text(pool.read_text(encoding="utf-8").replace("Wrote", "Wrote 9"), "utf-8")
    assert main(["eval", "pool", "--spec", str(spec), "--check"]) == 1
    assert "pool.jsonl" in capsys.readouterr().err


def test_unpool_writes_each_samples_labels_and_calls_and_the_check_holds_them(
    spec: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["eval", "pool", "--spec", str(spec)]) == 0, capsys.readouterr().err
    items = [json.loads(line) for line in (spec.parent / "pool.jsonl").read_text().splitlines()]
    write_jsonl(
        spec.parent / "pool-labels.jsonl", [{"id": i["id"], "labels": ["ok"]} for i in items]
    )
    (spec.parent / "pool-judgement-calls.md").write_text(
        f"# Judgement calls\n\n- {items[0]['id']} (ok): borderline.\n", encoding="utf-8"
    )
    assert main(["eval", "unpool", "--spec", str(spec)]) == 0, capsys.readouterr().err
    written = (spec.parent.parent / "a" / "blind-labels.jsonl").read_text(encoding="utf-8")
    assert written.splitlines()[0] == '{"id": "s-001", "labels": ["ok"]}'
    assert main(["eval", "unpool", "--spec", str(spec), "--check"]) == 0, capsys.readouterr().err
    (spec.parent.parent / "a" / "blind-labels.jsonl").write_text(
        written.replace('"ok"', '"do_not_claim"', 1), encoding="utf-8"
    )
    assert main(["eval", "unpool", "--spec", str(spec), "--check"]) == 1
    assert "blind-labels.jsonl" in capsys.readouterr().err


def test_unpool_check_passes_while_no_label_is_committed(
    spec: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["eval", "pool", "--spec", str(spec)]) == 0, capsys.readouterr().err
    assert main(["eval", "unpool", "--spec", str(spec), "--check"]) == 0
    assert "no pool labels" in capsys.readouterr().out
