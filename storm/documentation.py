"""Generate Markdown from a validated workshop model."""

import json
import re

from scenario import ScenarioIndex, refinement_occurrences
from vocabulary import KINDS, STAGES, STATUS

MARK = '<!-- eventstorming-workshop-v1 -->'


def clean(text):
    return re.sub(r'([\\`*_{}\[\]<>|~!#$])', r'\\\1', ' '.join(text.split()))


def label(text):
    # Mermaid quoted labels accept decimal character entities. Keep syntax out of user text.
    return ''.join(c if c.isalnum() or c in ' .,?!–—' else f'#{ord(c)};' for c in ' '.join(text.split()))


def document(model):
    out = [MARK, '# ' + clean(model["title"]), '', '**Stage** · ' + STAGES[model["stage"]][0]]
    for key, title in [("focus", "Focus"), ("next", "Next step")]:
        if model[key]:
            out.extend(['', f'**{title}** · ' + clean(model[key])])
    for stage, resume in model.get("paused", {}).items():
        out.extend(['', f'**{STAGES[stage][0]}** · ' + clean(resume)])
    cards = sorted(model["cards"], key=lambda c: ("step" not in c, c.get("step", 0)))
    for kind, (name, color) in KINDS.items():
        group = [c for c in cards if c["kind"] == kind]
        if not group:
            continue
        out.extend(['', '## ' + name])
        for card in group:
            meta = [STATUS[card["status"]]]
            if "step" in card:
                meta.append('step ' + str(card["step"]))
            if card.get("lane"):
                meta.append(clean(card["lane"]))
            out.extend(['', f'- **{clean(card["id"])}** · {clean(card["text"])} ({" · ".join(meta)})'])
            if card.get("originStage"):
                out.append("  - Origin stage · " + STAGES[card["originStage"]][0])
            if card.get("designReviewed") is True:
                out.append("  - Design · Reviewed")
            elif card.get("designStarted") is True:
                out.append("  - Design · Started")
            if card.get("contextId"):
                out.append("  - Bounded context · " + clean(card["contextId"]))
            for key, prefix in [("definition", "Definition · "), ("note", ""), ("source", "Source · ")]:
                if card.get(key):
                    out.append('  - ' + prefix + clean(card[key]))
    if model["links"]:
        out.extend(['', '## Links', ''])
        for e in model["links"]:
            relation = f' · {e["relation"]}' if "relation" in e else ""
            design = " · Design evidence" if e.get("design") is True else ""
            out.append(f'- {clean(e["from"])} → {clean(e["to"])} · {clean(e["label"])}{relation}{design} ({STATUS[e["status"]]})')
    if cards:
        out.extend(['', '## Workshop graph', '', 'Dashed lines show unconfirmed or historical links.'])
        out.extend(graph(cards, model["links"]))
    if model["version"] == 2:
        out.extend(scenario_sections(model))
    return '\n'.join(out) + '\n'


def graph(cards, links):
    out = ['', '```mermaid', 'flowchart LR']
    nodes = {card["id"]: f"n{i}" for i, card in enumerate(cards)}
    for card in cards:
        node = nodes[card["id"]]
        caption = " · ".join([card["id"], card["text"], STATUS[card["status"]]])
        out.append(f'  {node}["{label(caption)}"]')
        out.append(f'  style {node} fill:{KINDS[card["kind"]][1]},color:#172735,stroke:#64748b')
    for edge in links:
        arrow = '-->' if edge["status"] == "confirmed" else '-.->'
        out.append(f'  {nodes[edge["from"]]} {arrow}|"{label(edge["label"])}"| {nodes[edge["to"]]}')
    out.extend(['```', ''])
    return out


def scenario_sections(model):
    index = ScenarioIndex(model)
    out = []
    if index.scenarios:
        out.extend(["", "## Scenarios"])
    for scenario_id, scenario in sorted(index.scenarios.items()):
        title = f"{scenario_id} · {scenario['name']}"
        meta = f"{STAGES[scenario['stage']][0]} · {STATUS[scenario['status']]}"
        if "variant" in scenario:
            meta += " · " + scenario["variant"].capitalize()
        out.extend(["", f"### {clean(title)}", "", meta])
        if scenario.get("description"):
            out.extend(["", clean(scenario["description"])])
        for condition in scenario.get("preconditions", ()):
            out.append(f"- Starting condition · {clean(condition)}")
        if scenario.get("expectedOutcome"):
            out.append(f"- Expected outcome · {clean(scenario['expectedOutcome'])}")
        for key in scenario.get("relatedScenarioIds", ()):
            out.append(f"- Related scenario · {clean(key)} · {clean(index.scenarios[key]['name'])}")
        local_cards, connections = index.project(scenario_id)
        if local_cards:
            out.extend(["", "#### Occurrences", ""])
        for card in sorted(local_cards, key=lambda item: (item.get("step", float("inf")), item["id"])):
            meta = [f"definition {STATUS[card['status']]}"]
            if "occurrenceStatus" in card:
                meta.append(f"occurrence {STATUS[card['occurrenceStatus']]}")
            if "step" in card:
                meta.append(f"step {card['step']}")
            if card.get("lane"):
                meta.append(clean(card["lane"]))
            out.append(f"- {clean(card['id'])} · {clean(card['cardId'])} · {clean(card['text'])} ({' · '.join(meta)})")
            if card.get("occurrenceNote"):
                out.append(f"  - {clean(card['occurrenceNote'])}")
            if "example" in card:
                example = json.dumps(card["example"], ensure_ascii=False)
                out.append(f"  - Example · {clean(example)}")
        if connections:
            out.extend(["", "#### Local connections", ""])
        for edge in connections:
            relation = f" · {edge['relation']}" if "relation" in edge else ""
            out.append(f"- {clean(edge['from'])} → {clean(edge['to'])} · {clean(edge['label'])}{relation} ({STATUS[edge['status']]})")
            source = index.cards[index.occurrences[edge["from"]]["cardId"]].get("contextId")
            target = index.cards[index.occurrences[edge["to"]]["cardId"]].get("contextId")
            if source and target and source != target:
                out.append(f"  - Context crossing · {clean(source)} → {clean(target)}")
        if local_cards:
            out.extend(graph(local_cards, connections))
    refinements = model.get("refinements", ())
    if refinements:
        out.extend(["", "## Refinements", ""])
    for refinement in sorted(refinements, key=lambda item: item["id"]):
        out.append(f"- {clean(refinement['id'])} · {clean(refinement['parentCardId'])} · {STATUS[refinement['status']]}")
        if "scenarioId" in refinement:
            key = refinement["scenarioId"]
            out.append(f"  - Scenario · {clean(key)} · {clean(index.scenarios[key]['name'])}")
        if "exampleOccurrenceId" in refinement:
            out.append("  - Example occurrence · " + clean(refinement["exampleOccurrenceId"]))
        if refinement.get("note"):
            out.append(f"  - {clean(refinement['note'])}")
        for key in refinement.get("childCardIds", ()):
            out.append(f"  - {clean(key)} · {clean(index.cards[key]['text'])}")
        for occurrence in refinement_occurrences(refinement, index):
            out.append(f"  - {clean(occurrence['scenarioId'])} / {clean(occurrence['id'])} · {clean(occurrence['cardId'])}")
    return out
