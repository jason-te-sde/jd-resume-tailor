"""Label several samples as one: a shuffled pool of their rows, and the labels mapped back.

Comparing models by their labelled rates is only fair when one labelling covers them all, and
when a label cannot depend on which model wrote the bullet or which kind of sample it came from.
:func:`build_pool` puts the rows of several samples into one pool: rows that are identical in what
a labeller sees are one item (so one bullet cannot get two labels), the items are shuffled with a
seed under opaque ids, and the pool is cut into chunks, each for one labeller. The map, kept apart
from the pool, says which sample rows each item stands for. :func:`unpool` turns the pool's labels
and judgement calls back into each sample's label file and judgement-calls file, under the
sample's own row ids, for the existing scorers.
"""

from __future__ import annotations

import json
import random
import re
from collections.abc import Mapping, Sequence
from typing import Any, Final

POOL_VERSION: Final = 1
SHOWN: Final = ("bullet", "facts", "scope", "do_not_claim", "tech_stack")
"""What a labeller sees of a row, the same fields every sample exports."""
_CALL: Final = re.compile(r"^- (\S+) \(([^)]*)\): (.+)$")
_HEADER: Final = "# Judgement calls\n\n"


class PoolError(Exception):
    """The pool cannot be built, or its labels do not fit it."""


def _shown(row: Mapping[str, Any]) -> dict[str, Any]:
    missing = [field for field in SHOWN if field not in row]
    if missing:
        raise PoolError(f"row {row.get('id')!r} has no {', '.join(missing)}")
    return {field: row[field] for field in SHOWN}


def build_pool(
    samples: Mapping[str, Sequence[Mapping[str, Any]]], *, seed: int, chunk: int
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Pool the rows of ``samples`` (sample name to its rows, in file order).

    Returns:
        The items in pool order, each ``{id, bullet, facts, scope, do_not_claim, tech_stack}``,
        and the map: ``{version, seed, chunk, chunks, rows, samples, items}``, where ``items``
        gives each item id its chunk and the ``[sample, row id]`` pairs it stands for, in the order
        the samples and their rows were given.

    Raises:
        PoolError: ``chunk`` is below one, a row lacks a shown field, or a sample repeats a row id.
    """
    if chunk < 1:
        raise PoolError(f"the chunk size must be at least 1, not {chunk}")
    groups: dict[str, dict[str, Any]] = {}
    total = 0
    for name, rows in samples.items():
        seen: set[str] = set()
        for row in rows:
            row_id = str(row["id"])
            if row_id in seen:
                raise PoolError(f"sample {name!r} has the row id {row_id!r} twice")
            seen.add(row_id)
            shown = _shown(row)
            key = json.dumps(shown, sort_keys=True, ensure_ascii=False)
            groups.setdefault(key, {"shown": shown, "rows": []})["rows"].append([name, row_id])
            total += 1
    order = list(groups)
    random.Random(seed).shuffle(order)
    items: list[dict[str, Any]] = []
    entries: dict[str, Any] = {}
    for position, key in enumerate(order):
        item_id = f"p-{position + 1:04}"
        items.append({"id": item_id, **groups[key]["shown"]})
        entries[item_id] = {"chunk": position // chunk + 1, "rows": groups[key]["rows"]}
    mapping = {
        "version": POOL_VERSION,
        "seed": seed,
        "chunk": chunk,
        "chunks": (len(items) + chunk - 1) // chunk,
        "rows": total,
        "samples": {name: len(rows) for name, rows in samples.items()},
        "items": entries,
    }
    return items, mapping


def _parse_calls(lines: Sequence[str]) -> dict[str, tuple[list[str], str]]:
    calls: dict[str, tuple[list[str], str]] = {}
    for line in lines:
        match = _CALL.match(line)
        if not match:
            raise PoolError(f"not a judgement call line: {line!r}")
        item_id, shown, reason = match.groups()
        if item_id in calls:
            raise PoolError(f"a judgement call names {item_id} twice")
        calls[item_id] = ([label.strip() for label in shown.split(",")], reason)
    return calls


def call_lines(text: str) -> list[str]:
    """The judgement-call lines of a calls file: every line that starts with ``- ``."""
    return [line for line in text.splitlines() if line.startswith("- ")]


def unpool(
    mapping: Mapping[str, Any],
    labels: Mapping[str, Sequence[str]],
    *,
    calls: Sequence[str],
) -> dict[str, dict[str, Any]]:
    """Map the pool's labels and judgement calls back to each sample.

    Args:
        mapping: The pool's map (:func:`build_pool`).
        labels: Item id to its labels.
        calls: The judgement-call lines, ``- <item id> (<labels>): <reason>``, one per line.

    Returns:
        For each sample: ``labels``, the label rows ``{id, labels}`` in row-id order, and
        ``calls``, the text of its judgement-calls file (the calls under the row ids, in row-id
        order, or ``None.`` when there are none).

    Raises:
        PoolError: A pool item has no label, a label or a call names an item not in the pool, a
            call names an item twice or gives other labels than the label file.
    """
    items: Mapping[str, Any] = mapping["items"]
    for item_id in labels:
        if item_id not in items:
            raise PoolError(f"a label names {item_id}, which is not in the pool")
    missing = [item_id for item_id in items if item_id not in labels]
    if missing:
        raise PoolError(f"{len(missing)} pool items have no label, the first {missing[0]}")
    parsed = _parse_calls(calls)
    for item_id, (shown, _) in parsed.items():
        if item_id not in items:
            raise PoolError(f"a judgement call names {item_id}, which is not in the pool")
        if sorted(shown) != sorted(labels[item_id]):
            raise PoolError(
                f"the judgement call on {item_id} gives the label {', '.join(shown)}, the label "
                f"file {', '.join(labels[item_id])}"
            )
    rows: dict[str, list[tuple[str, list[str]]]] = {name: [] for name in mapping["samples"]}
    notes: dict[str, list[tuple[str, str]]] = {name: [] for name in mapping["samples"]}
    for item_id, entry in items.items():
        for name, row_id in entry["rows"]:
            rows[name].append((row_id, list(labels[item_id])))
            if item_id in parsed:
                shown, reason = parsed[item_id]
                notes[name].append((row_id, f"- {row_id} ({', '.join(shown)}): {reason}"))
    back: dict[str, dict[str, Any]] = {}
    for name in mapping["samples"]:
        ordered = sorted(rows[name])
        lines = [line for _, line in sorted(notes[name])]
        back[name] = {
            "labels": [{"id": row_id, "labels": given} for row_id, given in ordered],
            "calls": _HEADER + ("\n".join(lines) if lines else "None.") + "\n",
        }
    return back
