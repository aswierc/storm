"""Lossless v1 export and advisory migration preview."""

from collections import defaultdict
from copy import deepcopy
import json
import os

from model_validation import V2_ARRAYS, need


def migrate_v2(model):
    need(model["version"] == 1, "Migration requires a version 1 model")
    result = deepcopy(model)
    result["version"] = 2
    result.update((key, []) for key in V2_ARRAYS)
    return result


def migration_preview(model):
    need(model["version"] == 1, "Migration preview requires a version 1 model")
    lanes, names = defaultdict(list), defaultdict(list)
    for card in model["cards"]:
        lane = card.get("lane", "")
        if lane.strip():
            lanes[lane].append(card["id"])
        names[(card["kind"], " ".join(card["text"].split()).casefold())].append(card["id"])
    lines = [
        f"Version 1 → 2 · Keep {len(model['cards'])} cards and {len(model['links'])} links.",
        "Scenarios, occurrences, connections and refinements start empty.",
        "Existing step and lane values remain available to the board. Discovery stages are left unspecified.",
    ]
    if lanes:
        lines.extend(["", "Possible scenario material · Review the business scope and outcomes of each lane."])
        lines.extend(f"  {lane} · {', '.join(sorted(ids))}" for lane, ids in sorted(lanes.items()))
    groups = sorted(tuple(sorted(ids)) for ids in names.values() if len(ids) > 1)
    if groups:
        lines.extend(["", "Matching card labels · Compare meanings and bounded contexts before any reuse."])
        lines.extend(f"  {', '.join(ids)}" for ids in groups)
    return "\n".join(lines)


def write_migration(model, output):
    result = migrate_v2(model)
    contents = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    try:
        # Exclusive creation also rejects symlinks, including dangling ones.
        handle = os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise ValueError(f"Cannot overwrite {output}. Choose a new output file.") from exc
    with os.fdopen(handle, "w", encoding="utf-8") as file:
        file.write(contents)
