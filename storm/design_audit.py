"""Advisory design audit for shared definitions, reviews and historical examples."""

from collections import defaultdict

from design_evidence import command_design
from design_projection import event_refinements, project_design_model
from scenario import ScenarioIndex


def _example_findings(model, index):
    _, _, suppressed = project_design_model(model, index)
    aggregate_links = defaultdict(set)
    for edge in model["links"]:
        if index.cards[edge["from"]]["kind"] == "aggregate" and edge["status"] not in {"superseded", "resolved"}:
            aggregate_links[edge["to"]].add(edge["from"])

    findings = []
    for refinement, candidates, definitions in event_refinements(model, index):
        parent = refinement["parentCardId"]
        marker = refinement.get("exampleOccurrenceId")
        if marker is None:
            choices = [f"{use['id']} ({use['cardId']})" for use in candidates] + sorted(definitions)
            findings.append(f"{refinement['id']} ({parent}) has no explicit example occurrence. "
                            f"Review whether any event represents the same fact: {', '.join(choices)}.")
            targets = definitions | {use["cardId"] for use in candidates}
        else:
            target = index.occurrences[marker]["cardId"]
            targets = {target}
            if parent not in suppressed:
                findings.append(f"{refinement['id']} ({parent} / {marker}) remains in Design. Review its independent "
                                "links and occurrences, the refinement status, and competing mappings.")

        for child in sorted(targets):
            for aggregate in sorted(aggregate_links[parent] & aggregate_links[child]):
                findings.append(f"{aggregate} → {parent} and {aggregate} → {child} both exist. "
                                "Review the example and design links without changing their meaning or status.")

    return findings


def _link_labels(model):
    labels = defaultdict(set)
    for edge in model["links"]:
        labels[edge["from"], edge["to"], edge["status"], edge.get("relation")].add(edge["label"])
    return labels


def _design_signature(design, cards, labels, command):
    def wording(card_id):
        card = cards[card_id]
        return card["text"], card.get("definition"), card["status"]

    groups = ("aggregates", "rules", "invariants", "questions", "decisions", "events")
    evidence = {
        (group, item["from"], item["to"], item["status"], item.get("relation"),
         item.get("design"), item.get("via"), item.get("viaStatus"), wording(item["id"]),
         frozenset(labels[item["from"], item["to"], item["status"], item.get("relation")]))
        for group in groups for item in design[group]
        if group not in {"rules", "decisions"} or item.get("designEvidence")
    }
    return wording(command), evidence


def audit_model_design(model, previous=None):
    """Report facts for workshop review without rewriting the model."""
    index = ScenarioIndex(model)
    findings = _example_findings(model, index)
    previous_design = command_design(previous) if previous is not None else {}
    previous_cards = {card["id"]: card for card in previous["cards"]} if previous is not None else {}
    labels = _link_labels(model)
    previous_labels = _link_labels(previous) if previous is not None else defaultdict(set)
    for command, design in command_design(model).items():
        if design["state"] == "reviewed":
            if not design["hasDesignEvidence"]:
                findings.append(f"{command} is Reviewed with no supporting design evidence recorded. "
                                "Check the workshop record for the supporting decision or notes.")
            earlier = previous_design.get(command)
            if earlier is not None and earlier["state"] == "reviewed" and (
                _design_signature(earlier, previous_cards, previous_labels, command)
                != _design_signature(design, index.cards, labels, command)
            ):
                findings.append(f"{command} has changes to its definition or recorded design evidence since the earlier model. "
                                "Check whether its review still applies.")
        for question in sorted({item["id"] for item in design["questions"]}):
            findings.append(f"{command} has open design question {question}.")
        unclassified = {item["id"] for item in design["businessQuestions"]
                        if "design" not in item and index.cards[item["id"]].get("originStage") is None}
        for question in sorted(unclassified):
            findings.append(f"{command} has open question {question} without an explicit design scope. "
                            "Add design: true to the link if the workshop identifies it as a design question.")
        for link in design["aggregates"]:
            if link.get("relation") != "handled-by":
                findings.append(f"{command} → {link['id']} is an aggregate association. "
                                "Confirm whether the workshop intends to record responsibility via handled-by.")
    return findings
