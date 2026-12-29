"""Read the recorded context model and scenario handoffs."""

from collections import defaultdict

from scenario import ScenarioIndex


def scenario_crossings(index, scenario_id):
    """Report each recorded connection whose two ends have explicit contexts."""
    contexts = {}
    for occurrence in index.occurrences_by_scenario.get(scenario_id, ()):
        card = index.cards[occurrence["cardId"]]
        contexts[occurrence["id"]] = card.get("contextId", card["id"] if card["kind"] == "context" else None)

    crossings = []
    for edge in index.connections_by_scenario.get(scenario_id, ()):
        source, target = contexts[edge["from"]], contexts[edge["to"]]
        if source and target and source != target:
            crossings.append(dict(edge, fromContextId=source, toContextId=target))
    return crossings


def context_mapping(model, index=None, crossings=None):
    """Keep definition links separate from scenario connections in every direction."""
    if index is None:
        index = ScenarioIndex(model)
    nodes = {
        card["id"]: {"id": card["id"], "members": [], "related": []}
        for card in index.cards.values() if card["kind"] == "context"
    }
    if not nodes:
        return {"nodes": [], "edges": [], "terms": []}

    terms, related = defaultdict(list), defaultdict(set)
    for card in index.cards.values():
        context_id = card.get("contextId")
        if context_id in nodes:
            nodes[context_id]["members"].append(card["id"])
            if card["kind"] == "term":
                terms[" ".join(card["text"].split()).casefold()].append(card)
            if card["kind"] in {"decision", "hotspot"}:
                related[context_id].add(card["id"])

    edges = {}
    for link in model["links"]:
        source, target = link["from"], link["to"]
        if source in nodes and target in nodes and source != target:
            edges.setdefault((source, target), {"links": [], "crossings": []})["links"].append(link)
        if link["status"] in {"superseded", "resolved"}:
            continue
        for context_id, card_id in ((source, target), (target, source)):
            if context_id in nodes and index.cards[card_id]["kind"] in {"decision", "hotspot"}:
                related[context_id].add(card_id)

    if crossings is None:
        crossings = {key: scenario_crossings(index, key) for key in index.scenarios}
    for scenario_id, local in crossings.items():
        for link in local:
            key = link["fromContextId"], link["toContextId"]
            edges.setdefault(key, {"links": [], "crossings": []})["crossings"].append(
                dict(link, scenarioId=scenario_id))

    for context_id, node in nodes.items():
        node["related"] = sorted(related[context_id])
    handoffs = [{"from": source, "to": target, **edge,
                 "related": sorted(related[source] & related[target])}
                for (source, target), edge in edges.items()]
    comparisons = [[card["id"] for card in cards] for cards in terms.values()
                   if len({card["contextId"] for card in cards}) > 1]
    return {"nodes": list(nodes.values()), "edges": handoffs, "terms": comparisons}


def audit_model_context(model):
    """Suggest workshop follow-up without taking a position on ownership."""
    index = ScenarioIndex(model)
    mapping = context_mapping(model, index)
    if not mapping["nodes"]:
        return ["No bounded contexts are recorded. Review a handoff or a term whose meaning varies by area."]

    findings = []
    for node in mapping["nodes"]:
        context_id = node["id"]
        card = index.cards[context_id]
        if not (card.get("definition", "").strip() or card.get("note", "").strip()):
            findings.append(f"{context_id} · {card['text']} has no recorded responsibility. "
                            "Confirm which business decisions it owns.")
    questions_by_context = defaultdict(list)
    for node in mapping["nodes"]:
        for card_id in node["related"]:
            card = index.cards[card_id]
            if card["kind"] == "hotspot" and card["status"] in {"open", "disputed"}:
                questions_by_context[card_id].append(node["id"])
    for card_id, context_ids in questions_by_context.items():
        findings.append(f"{card_id} is an open context question for {', '.join(context_ids)}.")

    recorded = {frozenset((edge["from"], edge["to"])) for edge in mapping["edges"]
                if any(link["status"] not in {"superseded", "resolved"} for link in edge["links"])}
    for edge in mapping["edges"]:
        source, target = edge["from"], edge["to"]
        if edge["crossings"] and frozenset((source, target)) not in recorded:
            scenarios = ", ".join(sorted({crossing["scenarioId"] for crossing in edge["crossings"]}))
            findings.append(f"{source} → {target} crosses contexts in {scenarios} without a current "
                            "context-to-context link. Verify the boundary and who defines the shared fact.")
        for link in edge["links"]:
            if link["status"] in {"proposed", "open", "disputed"}:
                findings.append(f"{source} → {target} · {link['label']} is {link['status']}. "
                                "Confirm the direction of influence and the agreed guarantees.")

    for group in mapping["terms"]:
        cards = [index.cards[card_id] for card_id in group]
        names = ", ".join(f"{card['id']} ({card['contextId']})" for card in cards)
        meanings = {" ".join(card.get("definition", "").split()).casefold() for card in cards}
        if len(meanings) != 1 or "" in meanings:
            findings.append(f"“{cards[0]['text']}” has separate definitions in {names}. "
                            "Check which meaning applies across the boundary and whether translation is required.")
    return findings
