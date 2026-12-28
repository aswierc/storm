"""Validate workshop models and protect references before projection or export."""

from collections import defaultdict, deque
import json
from math import isfinite
import re

from process_audit import RELATIONS
from scenario import ScenarioIndex, refinement_children
from vocabulary import HANDLED_BY, KINDS, STAGES, STATUS


V2_ARRAYS = ("scenarios", "occurrences", "connections", "refinements")
VARIANTS = frozenset({"main", "alternative", "exception", "correction", "continuation"})
ID_PATTERN = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]*")
INVALID_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"{value} is not a JSON value")


def read_model(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique, parse_constant=invalid_constant)


def fields(obj, context, required, optional=()):
    need(isinstance(obj, dict), f"{context} must be a JSON object")
    for key in required:
        need(key in obj, f"{context} — missing required field {key}")
    extra = set(obj).difference(required, optional)
    need(not extra, f"{context} — unknown fields {sorted(extra)}")


def string(value, field, blank=False):
    need(isinstance(value, str) and (blank or value.strip()),
         f"{field} must be a string" if blank else f"{field} must be a non-empty string")
    need(not INVALID_CHARACTERS.search(value), f"{field} contains invalid characters")


def text_fields(obj, context, names, blank=()):
    for key in names:
        if key in obj:
            string(obj[key], f"{context}.{key}", blank=key in blank)


def list_field(value, field):
    need(isinstance(value, list), f"{field} must be an array")
    return value


def reference(value, known, label, context):
    string(value, context)
    need(value in known, f"{context} — unknown {label} ID {value}")
    return value


def references(values, known, label, context):
    result = set()
    for value in list_field(values, context):
        reference(value, known, label, context)
        need(value not in result, f"{context} — duplicate {label} reference {value}")
        result.add(value)
    return result


def register(obj, registry, context):
    name = obj["id"]
    string(name, f"{context}.id")
    need(ID_PATTERN.fullmatch(name), f"{context} — invalid ID {name}")
    need(name not in registry, f"{context} — duplicate ID {name}")
    registry.add(name)
    return name


def positive_step(obj, context):
    if "step" in obj:
        need(type(obj["step"]) is int and obj["step"] > 0, f"{context} — step must be a positive integer")


def validate_cards(cards, registry, version):
    warnings = []
    optional = ["step", "lane", "note", "source"]
    if version == 2:
        optional.extend(["definition", "originStage", "bigPicture", "contextId", "designStarted", "designReviewed"])
    for i, card in enumerate(cards):
        context = f"cards[{i}]"
        fields(card, context, ["id", "kind", "status", "text"], optional)
        name = register(card, registry, context)
        text_fields(card, context, ("kind", "status", "text", "lane", "note", "source", "definition", "originStage"),
                    blank=("lane", "note", "source", "definition"))
        need(card["kind"] in KINDS and card["status"] in STATUS, f"{name} — unknown card kind or status")
        positive_step(card, name)
        if "originStage" in card:
            need(card["originStage"] in STAGES, f"{name} — unknown originStage")
        if "bigPicture" in card:
            need(type(card["bigPicture"]) is bool, f"{name} — bigPicture must be a boolean")
        for key in ("designStarted", "designReviewed"):
            if key in card:
                need(type(card[key]) is bool, f"{name} — {key} must be a boolean")
                need(card["kind"] == "command", f"{name} — {key} is only allowed on command cards")
        if card["status"] == "confirmed" and not card.get("source", "").strip():
            warnings.append(f"{name} — confirmed card has no source")
        if card["status"] == "resolved" and not card.get("note", "").strip():
            warnings.append(f"{name} — no resolution recorded")
    by_id = {card["id"]: card for card in cards}
    for card in cards:
        if "contextId" in card:
            name = card["id"]
            context_id = reference(card["contextId"], by_id, "card", f"{name}.contextId")
            need(by_id[context_id]["kind"] == "context" and name != context_id,
                 f"{name}.contextId must reference another card that is a bounded context card")
    return warnings


def validate_edges(edges, known, scope, label, *, definition_kinds=None):
    identities = set()
    for i, edge in enumerate(edges):
        context = f"{scope}[{i}]"
        optional = ["relation", "design"] if definition_kinds is not None else ["relation"]
        fields(edge, context, ["from", "to", "label", "status"], optional)
        text_fields(edge, context, ("from", "to", "label", "status", "relation"))
        if "design" in edge:
            need(type(edge["design"]) is bool, f"{context} — design must be a boolean")
        source = reference(edge["from"], known, label, f"{context}.from")
        target = reference(edge["to"], known, label, f"{context}.to")
        need(edge["status"] in STATUS, f"{context} — unknown status")
        relation = edge.get("relation")
        if relation == HANDLED_BY and definition_kinds is not None:
            need(definition_kinds[source] == "command" and definition_kinds[target] == "aggregate",
                 f"{context} — handled-by must link a command to an aggregate")
        elif "relation" in edge:
            need(relation in RELATIONS, f"{context} — Unknown relation {relation!r}")
        identity = (source, target, edge["label"].strip().casefold())
        need(identity not in identities, f"{context} — duplicate link")
        identities.add(identity)


def validate_scenarios(scenarios, registry):
    ids = set()
    for i, scenario in enumerate(scenarios):
        context = f"scenarios[{i}]"
        fields(scenario, context, ["id", "name", "stage", "status"],
               ["description", "preconditions", "expectedOutcome", "variant", "relatedScenarioIds"])
        ids.add(register(scenario, registry, context))
        text_fields(scenario, context, ("name", "stage", "status", "description", "expectedOutcome", "variant"),
                    blank=("description", "expectedOutcome"))
        need(scenario["stage"] in STAGES, f"{context} — unknown stage")
        need(scenario["status"] in STATUS, f"{context} — unknown status")
        if "variant" in scenario:
            need(scenario["variant"] in VARIANTS, f"{context} — unknown scenario variant")
        preconditions = list_field(scenario.get("preconditions", []), f"{context}.preconditions")
        for precondition in preconditions:
            string(precondition, f"{context}.preconditions")
    for scenario in scenarios:
        scenario_id = scenario["id"]
        related = references(scenario.get("relatedScenarioIds", []), ids, "scenario",
                             f"{scenario_id}.relatedScenarioIds")
        need(scenario_id not in related, f"{scenario_id} cannot be related to itself as a scenario")
    return ids


def validate_example(example, context):
    need(isinstance(example, dict), f"{context} must be a JSON object")
    pending = [example]
    while pending:
        value = pending.pop()
        if isinstance(value, dict):
            for key, child in value.items():
                string(key, f"{context} key", blank=True)
                pending.append(child)
        elif isinstance(value, list):
            pending.extend(value)
        elif isinstance(value, str):
            string(value, f"{context} value", blank=True)
        else:
            legal = value is None or type(value) in (bool, int) or (type(value) is float and isfinite(value))
            need(legal, f"{context} contains a non-JSON value")


def validate_occurrences(occurrences, cards, scenarios, registry):
    by_id = {}
    for i, occurrence in enumerate(occurrences):
        context = f"occurrences[{i}]"
        fields(occurrence, context, ["id", "cardId", "scenarioId"],
               ["step", "lane", "example", "note", "status"])
        name = register(occurrence, registry, context)
        reference(occurrence["cardId"], cards, "card", f"{name}.cardId")
        reference(occurrence["scenarioId"], scenarios, "scenario", f"{name}.scenarioId")
        positive_step(occurrence, name)
        text_fields(occurrence, context, ("lane", "note", "status"), blank=("lane", "note"))
        if "status" in occurrence:
            need(occurrence["status"] in STATUS, f"{name} — unknown occurrence status")
        if "example" in occurrence:
            validate_example(occurrence["example"], f"{name}.example")
        by_id[name] = occurrence
    return by_id


def validate_refinements(refinements, cards, scenarios, occurrences, registry, index):
    children_by_parent = defaultdict(set)
    incoming_counts = dict.fromkeys(cards, 0)
    for i, refinement in enumerate(refinements):
        context = f"refinements[{i}]"
        fields(refinement, context, ["id", "parentCardId", "status"],
               ["scenarioId", "childCardIds", "childOccurrenceIds", "exampleOccurrenceId", "note"])
        name = register(refinement, registry, context)
        parent = reference(refinement["parentCardId"], cards, "card", f"{name}.parentCardId")
        text_fields(refinement, context, ("status", "note"), blank=("note",))
        need(refinement["status"] in STATUS, f"{name} — unknown status")
        scenario_id = None
        if "scenarioId" in refinement:
            scenario_id = reference(refinement["scenarioId"], scenarios, "scenario", f"{name}.scenarioId")
        child_cards = references(refinement.get("childCardIds", []), cards, "card", f"{name}.childCardIds")
        child_occurrences = references(refinement.get("childOccurrenceIds", []), occurrences, "occurrence",
                                      f"{name}.childOccurrenceIds")
        need(scenario_id or child_cards or child_occurrences, f"{name} needs a scenario, child card, or child occurrence")
        for child in sorted(child_occurrences):
            child_scope = occurrences[child]["scenarioId"]
            need(scenario_id is None or child_scope == scenario_id,
                 f"{name} — child occurrence {child} belongs to {child_scope}, not {scenario_id}")
        if "exampleOccurrenceId" in refinement:
            example = reference(refinement["exampleOccurrenceId"], child_occurrences, "child occurrence",
                                f"{name}.exampleOccurrenceId")
            need(index.cards[parent]["kind"] == "event"
                 and index.cards[occurrences[example]["cardId"]]["kind"] == "event",
                 f"{name}.exampleOccurrenceId must link an event to another event definition")
        for child in refinement_children(refinement, index):
            if child not in children_by_parent[parent]:
                children_by_parent[parent].add(child)
                incoming_counts[child] += 1
    # Topological traversal catches cycles at any depth, including implicit scenario children.
    ready = deque(card for card, count in incoming_counts.items() if count == 0)
    while ready:
        for child in children_by_parent[ready.popleft()]:
            incoming_counts[child] -= 1
            if incoming_counts[child] == 0:
                ready.append(child)
    blocked = {card for card, count in incoming_counts.items() if count}
    if blocked:
        # Following a remaining predecessor from each blocked card reaches the cycle itself.
        predecessor = {}
        for parent in sorted(blocked):
            for child in children_by_parent[parent] & blocked:
                predecessor.setdefault(child, parent)
        path, seen = [], {}
        key = min(blocked)
        while key not in seen:
            seen[key] = len(path)
            path.append(key)
            key = predecessor[key]
        cycle = [key, *reversed(path[seen[key]:])]
        raise ValueError(f"Cyclic refinement: {' → '.join(cycle)}")


def validate(data):
    need(isinstance(data, dict), "model must be a JSON object")
    version = data.get("version")
    need(type(version) is int and version in (1, 2), "Model version 1 or 2 is required")
    required = ("version", "title", "stage", "focus", "next", "cards", "links")
    fields(data, "model", required, ("paused", *V2_ARRAYS) if version == 2 else ("paused",))
    text_fields(data, "model", ("title", "stage", "focus", "next"), blank=("focus", "next"))
    need(data["stage"] in STAGES, "Unknown stage")
    paused = data.get("paused", {})
    need(isinstance(paused, dict), "paused must be a JSON object")
    for stage, resume in paused.items():
        need(stage in STAGES, f"Unknown stage in paused: {stage}")
        string(resume, stage)
    registry = set()
    warnings = validate_cards(list_field(data["cards"], "cards"), registry, version)
    cards = registry.copy()
    definition_kinds = {card["id"]: card["kind"] for card in data["cards"]} if version == 2 else None
    validate_edges(list_field(data["links"], "links"), cards, "links", "card",
                   definition_kinds=definition_kinds)
    if version == 2:
        scenarios, occurrences, connections, refinements = (
            list_field(data.get(field, []), field) for field in V2_ARRAYS
        )
        scenario_ids = validate_scenarios(scenarios, registry)
        by_occurrence = validate_occurrences(occurrences, cards, scenario_ids, registry)
        validate_edges(connections, by_occurrence, "connections", "occurrence")
        for edge in connections:
            source, target = edge["from"], edge["to"]
            need(by_occurrence[source]["scenarioId"] == by_occurrence[target]["scenarioId"],
                 f"Connection {source} → {target} must remain in the same scenario")
        validate_refinements(refinements, cards, scenario_ids, by_occurrence, registry, ScenarioIndex(data))
    return warnings
