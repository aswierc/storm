"""Trace recorded definition and occurrence dependencies for workshop review."""

from collections import defaultdict, deque
from dataclasses import dataclass

from scenario import ScenarioIndex, refinement_children, refinement_occurrences
from vocabulary import STAGES, STATUS


@dataclass(frozen=True)
class Hop:
    target: str
    direction: str
    label: str
    status: str


def dependency_graph(edges):
    graph = defaultdict(list)
    for edge in edges:
        source, target = edge["from"], edge["to"]
        caption = edge["label"]
        if edge.get("relation") and edge["relation"] != caption:
            caption += " · " + edge["relation"]
        graph[source].append(Hop(target, "→", caption, edge["status"]))
        graph[target].append(Hop(source, "←", caption, edge["status"]))
    for neighbors in graph.values():
        neighbors.sort(key=lambda hop: (hop.status != "confirmed", hop.target, hop.label, hop.direction, hop.status))
    return graph


def _scoped(refinement):
    return "scenarioId" in refinement or bool(refinement.get("childOccurrenceIds"))


def definition_graph(model):
    edges = list(model["links"])
    for refinement in model.get("refinements", ()):
        if _scoped(refinement):
            continue
        for child in refinement["childCardIds"]:
            edges.append({
                "from": refinement["parentCardId"], "to": child,
                "label": f"refinement {refinement['id']}", "status": refinement["status"],
            })
    return dependency_graph(edges)


def shortest_paths(graph, starts):
    """Trace one representative shortest path per reachable item."""
    pending = deque(sorted(starts))
    paths = dict.fromkeys(pending)
    while pending:
        source = pending.popleft()
        for hop in graph.get(source, ()):
            if hop.target not in paths:
                paths[hop.target] = source, hop
                pending.append(hop.target)
    return paths


def trace(paths, target):
    hops = []
    while paths[target] is not None:
        source, hop = paths[target]
        hops.append(hop)
        target = source
    route = [target]
    for hop in reversed(hops):
        route.append(f"— {hop.label} [{STATUS[hop.status]}] {hop.direction} {hop.target}")
    return " ".join(route)


def _definition_dependencies(lines, paths, index):
    if len(paths) < 2:
        return
    lines.extend(["", "Definition dependencies · Recorded links and refinements"])
    groups = defaultdict(list)
    kinds = {
        "command": "Commands", "policy": "Policies", "aggregate": "Aggregates",
        "invariant": "Invariants", "context": "Bounded contexts",
    }
    for key in sorted(paths):
        if paths[key] is not None:
            card = index.cards[key]
            groups[kinds.get(card["kind"], "Other cards")].append(card)
    for name in sorted(groups):
        lines.append(f"  {name}")
        for card in groups[name]:
            lines.append(f"    {card['id']} · {card['text']} [{STATUS[card['status']]}]")
            lines.append(f"      {trace(paths, card['id'])}")


def _scenario_contexts(lines, occurrences, index):
    contexts = set()
    for occurrence in occurrences:
        context = index.cards[occurrence["cardId"]].get("contextId")
        if context:
            contexts.add(context)
    if contexts:
        labels = (f"{key} · {index.cards[key]['text']}" for key in sorted(contexts))
        lines.append("    Bounded contexts · " + " / ".join(labels))


def _scenario_usage(lines, paths, card_id, index):
    if not index.scenarios:
        return
    lines.extend(["", "Used in"])
    for scenario_id in sorted(index.scenarios):
        scenario = index.scenarios[scenario_id]
        occurrences = index.occurrences_by_scenario[scenario_id]
        direct = [occurrence for occurrence in occurrences if occurrence["cardId"] == card_id]
        if not direct:
            continue
        lines.append(f"  {scenario_id} · {scenario['name']} [{STATUS[scenario['status']]}]")
        _scenario_contexts(lines, occurrences, index)
        starting = {item["id"] for item in direct}
        local_paths = shortest_paths(dependency_graph(index.connections_by_scenario[scenario_id]), starting)
        for occurrence in sorted(direct, key=lambda item: item["id"]):
            line = f"    {occurrence['id']}"
            if "status" in occurrence:
                line += f" · occurrence {STATUS[occurrence['status']]}"
            lines.append(line)
        for occurrence_id in sorted(local_paths.keys() - starting):
            occurrence = index.occurrences[occurrence_id]
            definition = index.cards[occurrence["cardId"]]
            caption = f"{occurrence_id} · {definition['id']} · {definition['text']} [{STATUS[definition['status']]}]"
            if "status" in occurrence:
                caption += f" · occurrence {STATUS[occurrence['status']]}"
            lines.extend([f"    {caption}", f"      {trace(local_paths, occurrence_id)}"])
    if not index.occurrences_by_card[card_id]:
        lines.append("  No direct occurrences recorded.")

    related = defaultdict(list)
    for key in sorted(paths.keys() - {card_id}):
        for occurrence in index.occurrences_by_card[key]:
            related[occurrence["scenarioId"]].append(occurrence)
    for occurrence in index.occurrences_by_card[card_id]:
        related.pop(occurrence["scenarioId"], None)
    if related:
        lines.extend(["", "Related scenarios · Through definition dependencies"])
        for scenario_id, occurrences in sorted(related.items()):
            scenario = index.scenarios[scenario_id]
            lines.append(f"  {scenario_id} · {scenario['name']} [{STATUS[scenario['status']]}]")
            for definition_id in sorted({item["cardId"] for item in occurrences}):
                lines.append(f"    {trace(paths, definition_id)}")
                for occurrence in occurrences:
                    if occurrence["cardId"] == definition_id:
                        status = STATUS[occurrence["status"]] if "status" in occurrence else ""
                        label = f" · occurrence {status}" if status else ""
                        lines.append(f"      {occurrence['id']}{label}")


def _context_usage(lines, context_id, index):
    definitions = [card for card in index.cards.values() if card.get("contextId") == context_id]
    if not definitions:
        return
    lines.extend(["", "Assigned definitions"])
    for card in sorted(definitions, key=lambda item: item["id"]):
        lines.append(f"  {card['id']} · {card['text']} [{STATUS[card['status']]}]")
        occurrences = index.occurrences_by_card[card["id"]]
        for occurrence in sorted(occurrences, key=lambda item: (item["scenarioId"], item["id"])):
            key = occurrence["scenarioId"]
            scenario = index.scenarios[key]
            label = f"    {key} · {scenario['name']} [{STATUS[scenario['status']]}] / {occurrence['id']}"
            if "status" in occurrence:
                label += f" · occurrence {STATUS[occurrence['status']]}"
            lines.append(label)


def _refinements(lines, model, paths, index):
    # Traverse the refinement tree without turning scoped uses into reusable links.
    edges = defaultdict(list)
    for refinement in model.get("refinements", ()):
        touched = {refinement["parentCardId"], *refinement_children(refinement, index)}
        for card_id in touched:
            edges[card_id].append((refinement, touched))
    seen = set(paths)
    pending = deque(sorted(paths))
    related = {}
    while pending:
        for refinement, touched in edges[pending.popleft()]:
            if refinement["id"] not in related:
                related[refinement["id"]] = refinement
                pending.extend(sorted(touched - seen))
                seen.update(touched)

    rows = []
    for refinement in sorted(related.values(), key=lambda item: item["id"]):
        parent = refinement["parentCardId"]
        scenario_id = refinement.get("scenarioId")
        heading = f"  {refinement['id']} · {parent} [{STATUS[refinement['status']]}]"
        if scenario_id:
            scenario = index.scenarios[scenario_id]
            heading += f" · {scenario_id} · {scenario['name']} [{STATUS[scenario['status']]}]"
        rows.append(heading)
        if refinement.get("note"):
            rows.append(f"    {refinement['note']}")
        for child in refinement.get("childCardIds", ()):
            rows.append(f"    {child} · {index.cards[child]['text']}")
        for occurrence in refinement_occurrences(refinement, index):
            card = index.cards[occurrence["cardId"]]
            label = f"    {occurrence['scenarioId']} / {occurrence['id']} · {card['id']} · {card['text']}"
            if "status" in occurrence:
                label += f" · occurrence {STATUS[occurrence['status']]}"
            rows.append(label)
    if rows:
        lines.extend(["", "Refinements", *rows])


def impact_report(model, card_id):
    index = ScenarioIndex(model)
    if card_id not in index.cards:
        raise ValueError(f"Unknown card ID {card_id}")
    card = index.cards[card_id]
    lines = [f"{card_id} · {card['text']}", f"Status · {STATUS[card['status']]}"]
    if "originStage" in card:
        lines.append(f"Origin stage · {STAGES[card['originStage']][0]}")
    if "contextId" in card:
        context = index.cards[card["contextId"]]
        lines.append(f"Bounded context · {context['id']} · {context['text']}")
    paths = shortest_paths(definition_graph(model), [card_id])
    _scenario_usage(lines, paths, card_id, index)
    _definition_dependencies(lines, paths, index)
    if card["kind"] == "context":
        _context_usage(lines, card_id, index)
    _refinements(lines, model, paths, index)
    return "\n".join(lines)


def _changed(before, current):
    return {key for key in before.keys() | current.keys() if before.get(key) != current.get(key)}


def _edge_rows(edges):
    return {tuple(sorted(edge.items())) for edge in edges}


def compare_report(model, previous):
    current, old = ScenarioIndex(model), ScenarioIndex(previous)
    card_changes = _changed(old.cards, current.cards)
    global_edge_changes = _edge_rows(model["links"]) ^ _edge_rows(previous["links"])
    endpoints = {value for row in global_edge_changes for field, value in row if field in {"from", "to"}}
    review = defaultdict(set)
    for key in _changed(old.scenarios, current.scenarios):
        review[key].add("scenario changed")
    for key in _changed(old.occurrences, current.occurrences):
        for index in (old, current):
            if key in index.occurrences:
                scenario_id = index.occurrences[key]["scenarioId"]
                review[scenario_id].add(f"occurrence {key} changed")
    for key in old.scenarios.keys() | current.scenarios.keys():
        if _edge_rows(old.connections_by_scenario[key]) != _edge_rows(current.connections_by_scenario[key]):
            review[key].add("local connections changed")

    current_refinements = {item["id"]: item for item in model.get("refinements", ())}
    old_refinements = {item["id"]: item for item in previous.get("refinements", ())}
    refinement_changes = _changed(old_refinements, current_refinements)
    for index, data, refinements in ((old, previous, old_refinements), (current, model, current_refinements)):
        seeds = card_changes | endpoints
        for key in refinement_changes & refinements.keys():
            refinement = refinements[key]
            if not _scoped(refinement):
                seeds.update([refinement["parentCardId"], *refinement["childCardIds"]])
        paths = shortest_paths(definition_graph(data), seeds)
        for key, refinement in refinements.items():
            if not _scoped(refinement):
                continue
            card_ids = {refinement["parentCardId"], *refinement_children(refinement, index)}
            if key not in refinement_changes and not paths.keys() & card_ids:
                continue
            scenario_ids = {item["scenarioId"] for item in refinement_occurrences(refinement, index)}
            if "scenarioId" in refinement:
                scenario_ids.add(refinement["scenarioId"])
            reason = f"refinement {key} changed" if key in refinement_changes else f"refinement {key} uses a related definition"
            for scenario_id in scenario_ids:
                review[scenario_id].add(reason)
        for card_id in paths:
            for occurrence in index.occurrences_by_card[card_id]:
                reason = "definition or link endpoint" if card_id in seeds else "related definition"
                review[occurrence["scenarioId"]].add(f"{reason} {card_id}")

    lines = ["Scenario review candidates · Confirm whether changes affect business meaning."]
    if card_changes:
        lines.append("Changed definitions · " + ", ".join(sorted(card_changes)))
    for key, reasons in sorted(review.items()):
        scenario = current.scenarios.get(key) or old.scenarios[key]
        lines.append(f"  {key} · {scenario['name']}")
        lines.extend(f"    {reason}" for reason in sorted(reasons))
    if not review:
        lines.append("No scenario review candidates.")
    return "\n".join(lines)
