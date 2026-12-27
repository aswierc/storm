"""Classify recorded process links and report gaps for workshop review."""

from collections import defaultdict, deque


PROCESS_KINDS = frozenset({"actor", "command", "event", "external", "policy", "read-model"})
FLOW_RELATIONS = frozenset({"initiates", "produces", "triggers", "informs"})
RELATIONS = FLOW_RELATIONS | {"precedes", "constrains", "concerns"}
LEGACY_RELATIONS = {
    ("actor", "command"): "initiates",
    ("policy", "command"): "initiates",
    ("external", "command"): "initiates",
    ("command", "external"): "initiates",
    ("command", "event"): "produces",
    ("external", "event"): "produces",
    ("event", "policy"): "triggers",
    ("event", "external"): "triggers",
    ("event", "read-model"): "produces",
    ("read-model", "actor"): "informs",
    ("read-model", "command"): "informs",
    ("read-model", "policy"): "informs",
}


def _process_pair(edge, kinds):
    pair = kinds.get(edge["from"]), kinds.get(edge["to"])
    return (pair[0] in PROCESS_KINDS and pair[1] in PROCESS_KINDS
            and edge["status"] not in {"superseded", "resolved"})


def _relation(edge, kinds):
    if not _process_pair(edge, kinds):
        return ""
    pair = kinds[edge["from"]], kinds[edge["to"]]
    return edge.get("relation", LEGACY_RELATIONS.get(pair, ""))


def flow_kind(edge, kinds):
    """Return a display category using explicit semantics or the v1 endpoint types."""
    relation = _relation(edge, kinds)
    if relation in FLOW_RELATIONS:
        return "flow"
    if relation == "precedes":
        return "precedes"
    if (_process_pair(edge, kinds) and "relation" not in edge
            and kinds[edge["from"]] == kinds[edge["to"]] == "event"):
        return "reference"
    return ""


def chronology_conflicts(cards, links):
    """Report one representative reversed step per source, including indirect paths."""
    steps = {card["id"]: card["step"] for card in cards if "step" in card}
    kinds = {card["id"]: card["kind"] for card in cards if card["status"] != "superseded"}
    onward = defaultdict(set)
    for edge in links:
        if flow_kind(edge, kinds) in {"flow", "precedes"}:
            onward[edge["from"]].add(edge["to"])
    ordered = {key: sorted(targets) for key, targets in onward.items()}
    conflicts = []
    for key, step in sorted(steps.items()):
        visited = {key}
        pending = deque(ordered.get(key, ()))
        while pending:
            target = pending.popleft()
            if target in visited:
                continue
            visited.add(target)
            if target in steps and steps[target] < step:
                conflicts.append((key, target))
                break
            pending.extend(ordered.get(target, ()))
    return conflicts


def _component_roots(kinds, adjacency):
    roots = {}
    for key in sorted(kinds):
        if key in roots:
            continue
        pending = [key]
        while pending:
            member = pending.pop()
            if member in roots:
                continue
            roots[member] = key
            pending.extend(adjacency[member])
    return roots


def _disconnected_scenarios(cards, kinds, adjacency):
    roots = _component_roots(kinds, adjacency)
    scenarios = defaultdict(lambda: defaultdict(list))
    for card in sorted(cards, key=lambda card: card["id"]):
        lane, key = card.get("lane", ""), card["id"]
        if lane.strip() and key in roots and adjacency[key]:
            scenarios[lane][roots[key]].append(key)
    for lane, fragments in sorted(scenarios.items()):
        if len(fragments) > 1:
            representatives = ", ".join(sorted(keys[0] for keys in fragments.values()))
            yield f"{lane} — disconnected process fragments ({representatives})"


def _policy_coverage(kinds, links):
    # Sibling outcomes provide a structural clue. The facilitator applies the
    # policy's business condition and determines whether any link is missing.
    outcomes, triggers = defaultdict(set), defaultdict(set)
    for edge in links:
        source, target = edge["from"], edge["to"]
        if edge["status"] != "confirmed" or target not in kinds or source not in kinds:
            continue
        pair = kinds[source], kinds[target]
        relation = _relation(edge, kinds)
        if pair == ("command", "event") and relation == "produces":
            outcomes[source].add(target)
        if pair == ("event", "policy") and relation in {"initiates", "triggers"}:
            triggers[source].add(target)
    for command, events in sorted(outcomes.items()):
        if len(events) < 2:
            continue
        policies = set().union(*(triggers[event] for event in events))
        for policy in sorted(policies):
            for event in sorted(events):
                if policy not in triggers[event]:
                    yield f"{policy}, {command}, {event} — review whether this sibling outcome should trigger the policy"


def audit_process(cards, links, *, review_ids=None):
    """Return deterministic advisory findings from the recorded process graph."""
    kinds = {card["id"]: card["kind"] for card in cards
             if card["kind"] in PROCESS_KINDS and card["status"] != "superseded"}
    incoming, outgoing = defaultdict(set), defaultdict(set)
    adjacency = defaultdict(set)
    for edge in links:
        source, target = edge["from"], edge["to"]
        category = flow_kind(edge, kinds)
        if source != target and category:
            adjacency[source].add(target)
            adjacency[target].add(source)
            if category == "flow":
                relation = _relation(edge, kinds)
                outgoing[source].add((target, relation))
                incoming[target].add((source, relation))

    def has_link(edges, endpoint_kinds, relations):
        return any(kinds[endpoint] in endpoint_kinds and relation in relations for endpoint, relation in edges)

    def outcomes(command):
        events = {target for target, relation in outgoing[command]
                  if kinds[target] == "event" and relation == "produces"}
        for system, relation in outgoing[command]:
            if kinds[system] == "external" and relation in {"initiates", "triggers"}:
                # A shared external system does not identify which call caused an outcome.
                callers = {source for source, _ in incoming[system] if kinds[source] == "command"}
                if callers == {command}:
                    events.update(target for target, relation in outgoing[system]
                                  if kinds[target] == "event" and relation == "produces")
        return events

    starts = {"initiates", "triggers"}
    findings = []
    for key, kind in sorted(kinds.items()):
        if review_ids is not None and key not in review_ids:
            continue
        if review_ids is None and not adjacency[key]:
            findings.append(f"{key} — no recorded process connection")
        if kind == "command":
            if not has_link(incoming[key], {"actor", "command", "event", "external", "policy"}, starts):
                findings.append(f"{key} — command has no recorded initiator")
            if not outcomes(key):
                findings.append(f"{key} — command has no recorded outcome event")
        elif kind == "actor" and not has_link(outgoing[key], {"command"}, starts):
            findings.append(f"{key} — actor has no linked command")
        elif kind == "policy":
            if not has_link(incoming[key], {"event"}, starts):
                findings.append(f"{key} — policy has no recorded triggering event")
            if not has_link(outgoing[key], {"command"}, starts):
                findings.append(f"{key} — policy has no resulting command")
        elif kind == "read-model" and not has_link(outgoing[key], {"actor", "command", "policy"}, {"informs"}):
            findings.append(f"{key} — read model has no linked decision")
    if review_ids is not None:
        return findings
    findings.extend(_disconnected_scenarios(cards, kinds, adjacency))
    findings.extend(_policy_coverage(kinds, links))
    steps = {card["id"]: card["step"] for card in cards if "step" in card}
    for source, target in chronology_conflicts(cards, links):
        findings.append(f"{source} → {target} — flow conflicts with steps {steps[source]} → {steps[target]}")
    return findings


def audit_model_process(model, scenario_id=None):
    """Return sections of advisory findings without joining scenario graphs."""
    from scenario import ScenarioIndex

    index = ScenarioIndex(model)
    if scenario_id is not None and scenario_id not in index.scenarios:
        raise ValueError(f"Unknown scenario ID {scenario_id}")
    if not index.scenarios:
        return [("", audit_process(model["cards"], model["links"]))]
    keys = [scenario_id] if scenario_id else sorted(index.scenarios)
    sections = []
    for key in keys:
        scenario = index.scenarios[key]
        cards, edges = index.project(key)
        findings = audit_process(cards, edges)
        if not cards:
            findings.append(f"{key} — scenario has no recorded occurrences")
        if scenario.get("variant") in {"alternative", "exception", "correction", "continuation"}:
            if not scenario.get("relatedScenarioIds"):
                findings.append(f"{key} — review which scenario this {scenario['variant']} relates to")

        linked = {edge[field] for edge in edges for field in ("from", "to")}
        for card in sorted(cards, key=lambda item: item["id"]):
            if card["kind"] not in PROCESS_KINDS and card["id"] not in linked:
                findings.append(f"{card['id']} — occurrence has no recorded connection")

        kinds = {card["id"]: card["kind"] for card in cards if card["status"] != "superseded"}
        adjacency = defaultdict(set)
        for edge in edges:
            if edge["from"] != edge["to"] and flow_kind(edge, kinds):
                adjacency[edge["from"]].add(edge["to"])
                adjacency[edge["to"]].add(edge["from"])
        roots = _component_roots(set(adjacency), adjacency)
        groups = sorted(set(roots.values()))
        if len(groups) > 1:
            findings.append(f"{key} — review disconnected process fragments ({', '.join(groups)})")
        sections.append((f"{key} · {scenario['name']}", findings))
    if scenario_id is None:
        unused = {card["id"] for card in model["cards"] if card["kind"] in {"actor", "command", "policy", "read-model"}
                  and card["id"] not in index.occurrences_by_card}
        if unused:
            findings = audit_process(model["cards"], model["links"], review_ids=unused)
            if findings:
                sections.append(("Unplaced process definitions · General links only", findings))
    return sections
