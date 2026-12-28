"""Project recorded design evidence for each shared command definition."""

from collections import defaultdict

from vocabulary import HANDLED_BY


ACTIVE_DESIGN_LINKS = {"confirmed", "proposed", "open", "disputed"}
RESPONSIBILITY_STATUSES = {"confirmed", "proposed"}
AGGREGATE_LINKS = {None, "concerns", HANDLED_BY}
DESIGN_LINKS = {
    "requirement": ("rules", {None, "concerns", "constrains"}),
    "invariant": ("invariants", {None, "concerns", "constrains"}),
    "hotspot": ("questions", {None, "concerns"}),
    "decision": ("decisions", {None, "concerns"}),
    "event": ("events", {None, "concerns", "produces"}),
}


def is_aggregate_candidate(edge, source, target):
    """Recognize direction, type, and live status of a command's aggregate link."""
    return (
        source["kind"] == "command" and target["kind"] == "aggregate"
        and source["status"] != "superseded" and target["status"] != "superseded"
        and edge["status"] in ACTIVE_DESIGN_LINKS and edge.get("relation") in AGGREGATE_LINKS
    )


def command_design(model):
    """Use direct evidence and one hop through an explicitly linked aggregate."""
    cards = {card["id"]: card for card in model["cards"] if card["status"] != "superseded"}
    attached = defaultdict(list)
    for edge in model["links"]:
        source, target = edge["from"], edge["to"]
        if source in cards and target in cards and source != target and edge["status"] in ACTIVE_DESIGN_LINKS:
            attached[source].append((target, edge))
            attached[target].append((source, edge))

    result = {}
    for card in model["cards"]:
        if card["kind"] != "command":
            continue
        key = card["id"]
        design = {category: [] for category in ("aggregates", "rules", "invariants", "questions",
                                               "decisions", "events", "businessQuestions")}
        anchors = [(key, {})]
        responsible = set()
        explicit_responsibility = False
        design_artifacts = set()
        for target, edge in attached[key]:
            if edge["from"] == key and is_aggregate_candidate(edge, card, cards[target]):
                design["aggregates"].append(evidence(target, edge))
                via = (target, {"via": target, "viaStatus": edge["status"]})
                if via not in anchors:
                    anchors.append(via)
                if edge.get("relation") in {None, HANDLED_BY} and edge["status"] in RESPONSIBILITY_STATUSES:
                    responsible.add(target)
                    explicit_responsibility |= edge.get("relation") == HANDLED_BY

        for anchor, via in anchors:
            for target, edge in attached[anchor]:
                kind = cards[target]["kind"]
                if kind not in DESIGN_LINKS:
                    continue
                category, relations = DESIGN_LINKS[kind]
                relation = edge.get("relation")
                if relation not in relations:
                    continue
                if kind == "event":
                    if edge["from"] != anchor or (anchor == key and relation == "concerns"):
                        continue
                if kind == "hotspot" and cards[target]["status"] not in {"open", "disputed"}:
                    continue
                in_scope = anchor == key or (anchor in responsible and via["viaStatus"] in RESPONSIBILITY_STATUSES)
                is_design = in_scope and edge.get("design", cards[target].get("originStage") == "design-level")
                if kind == "invariant" and in_scope and relation != "concerns":
                    design_artifacts.add("invariants")
                if kind in {"requirement", "hotspot", "decision"} and is_design:
                    design_artifacts.add(category)
                if kind == "hotspot" and not is_design:
                    category = "businessQuestions"
                item = evidence(target, edge, **via)
                if is_design and kind in {"requirement", "decision"}:
                    item["designEvidence"] = True
                design[category].append(item)

        has_design = bool(design_artifacts or explicit_responsibility)
        design["hasDesignEvidence"] = has_design
        if card.get("designReviewed") is True:
            design["state"], design["reason"] = "reviewed", "The workshop recorded explicit review."
        elif card.get("designStarted") is True:
            design["state"], design["reason"] = "in-progress", "The workshop recorded the start of design."
        elif has_design:
            reasons = []
            if explicit_responsibility:
                reasons.append("aggregate responsibility")
            for category, label in (("invariants", "invariants"), ("rules", "design rules"),
                                    ("decisions", "design decisions"), ("questions", "design questions")):
                if category in design_artifacts:
                    reasons.append(label)
            design["state"] = "in-progress"
            design["reason"] = "Recorded design evidence includes " + ", ".join(reasons) + "."
        else:
            design["state"], design["reason"] = "not-explored", "Design work has yet to be recorded."
        result[key] = design
    return result


def evidence(target, edge, **via):
    item = {key: edge[key] for key in ("from", "to", "status")}
    for key in ("relation", "design"):
        if key in edge:
            item[key] = edge[key]
    return dict(item, id=target, **via)
