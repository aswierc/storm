"""Resolve historical examples before laying out shared Design definitions."""

from collections import defaultdict

from scenario import refinement_occurrences


def event_refinements(model, index):
    """List possible and explicitly identified example occurrences for the design audit."""
    for refinement in model.get("refinements", ()):
        parent = index.cards[refinement["parentCardId"]]
        if parent["kind"] != "event" or parent.get("bigPicture") is False:
            continue
        if refinement["status"] in {"superseded", "resolved"}:
            continue
        candidates = [use for use in refinement_occurrences(refinement, index)
                      if index.cards[use["cardId"]]["kind"] == "event" and use["cardId"] != parent["id"]]
        definitions = {key for key in refinement.get("childCardIds", ()) if index.cards[key]["kind"] == "event"}
        if candidates or definitions or refinement.get("exampleOccurrenceId"):
            yield refinement, candidates, definitions


def confirmed_design_examples(model, index):
    """Return explicit confirmed mappings without competing event definitions."""
    targets = defaultdict(set)
    confirmed = {}
    for refinement, _, _ in event_refinements(model, index):
        occurrence = index.occurrences.get(refinement.get("exampleOccurrenceId"))
        if occurrence is None:
            continue
        parent = refinement["parentCardId"]
        target = occurrence["cardId"]
        targets[parent].add(target)
        if refinement["status"] == "confirmed":
            confirmed[refinement["id"]] = (parent, target)
    return {key: (parent, target) for key, (parent, target) in confirmed.items() if len(targets[parent]) == 1}


def _has_independent_role(parent, definition, index, incident):
    if definition["status"] == "superseded":
        return True
    if any(index.scenarios[use["scenarioId"]]["stage"] != "big-picture"
           for use in index.occurrences_by_card[parent["id"]]):
        return True

    def aggregate_attachment(edge):
        return (index.cards[edge["from"]]["kind"] == "aggregate"
                and edge.get("relation") in {None, "concerns"})

    aggregate_links = {(edge["from"], edge["status"], edge.get("relation"))
                       for edge in incident[definition["id"]]
                       if edge["to"] == definition["id"] and aggregate_attachment(edge)}
    for edge in incident[parent["id"]]:
        other_id = edge["to"] if edge["from"] == parent["id"] else edge["from"]
        other = index.cards[other_id]
        if other["status"] == "superseded" or edge["status"] in {"superseded", "resolved"}:
            continue
        if other["kind"] == "hotspot" and other["status"] == "resolved":
            continue
        if edge.get("relation") == "precedes" and other["kind"] == "event" and not edge.get("design"):
            continue
        if edge["to"] == parent["id"] and aggregate_attachment(edge) and not edge.get("design"):
            matching = (edge["from"], edge["status"], edge.get("relation")) in aggregate_links
            # A legacy, proposed attachment can coexist with an explicit proposed
            # association. Removing the example adds no responsibility or flow edge.
            legacy = (edge.get("relation") is None and edge["status"] == "proposed"
                      and (edge["from"], "proposed", "concerns") in aggregate_links)
            if matching or legacy:
                continue
        return True
    return False


def project_design_model(model, scenario_index, *, confirmed=None):
    """Keep authored design links and omit only redundant, explicit examples."""
    incident = defaultdict(list)
    for edge in model["links"]:
        incident[edge["from"]].append(edge)
        incident[edge["to"]].append(edge)
    if confirmed is None:
        confirmed = confirmed_design_examples(model, scenario_index)
    examples = dict(confirmed.values())
    # Keep definitions that are an explicit target of another example.
    referenced_targets = set(examples.values())
    examples = {
        parent: definition for parent, definition in examples.items()
        if parent not in referenced_targets and not _has_independent_role(scenario_index.cards[parent], scenario_index.cards[definition],
                                     scenario_index, incident)
    }
    cards = [card for card in model["cards"] if card["id"] not in examples]
    links = [edge for edge in model["links"] if edge["from"] not in examples and edge["to"] not in examples]
    return cards, links, examples
