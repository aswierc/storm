"""Select the data for each renderer view before computing its geometry."""

from collections import defaultdict
from dataclasses import asdict
from math import ceil, sqrt

from board_layout import _neighbors, stage_layouts
from command_design import command_design
from design_projection import confirmed_design_examples, project_design_model
from process_audit import flow_kind
from process_layout import ProcessLayout, process_layout
from scenario import ScenarioIndex, refinement_children
from vocabulary import STAGES


FRAME_GAP = 36
FRAME_INSET = 12
FRAME_HEADER = 40
FRAME_MIN_WIDTH = 260
FRAME_MIN_HEIGHT = 96


def project_process_model(model, scenario_index):
    """Select the definitions and confirmed links of the general process."""
    kinds = {key: card["kind"] for key, card in scenario_index.cards.items()
             if card["status"] != "superseded"}
    confirmed = [edge for edge in model["links"] if edge["status"] == "confirmed"]
    active = {edge[field] for edge in confirmed if flow_kind(edge, kinds) == "flow"
              for field in ("from", "to")}
    supporting = set()
    for edge in confirmed:
        source, target = edge["from"], edge["to"]
        if kinds.get(source) in {"requirement", "hotspot"} and target in active:
            supporting.add(source)
        if kinds.get(target) in {"requirement", "hotspot"} and source in active:
            supporting.add(target)

    selected = active | supporting
    # Definition placement belongs to the workshop timeline. Use only the
    # general process links to place these notes.
    cards = [{field: value for field, value in card.items() if field not in {"step", "lane"}}
             for key, card in scenario_index.cards.items() if key in selected]
    return cards, [edge for edge in confirmed if edge["from"] in selected and edge["to"] in selected]


def _big_picture_cards(cards, index):
    visible = []
    for card in cards:
        uses = index.occurrences_by_card[card["id"]]
        big_picture_uses = [use for use in uses if index.scenarios[use["scenarioId"]]["stage"] == "big-picture"]
        origin = card.get("originStage")
        if card.get("bigPicture") is False:
            continue
        if not (card.get("bigPicture") or big_picture_uses or origin in {"domain-discovery", "big-picture"}
                or origin is None and (not uses or "step" in card)):
            continue
        # A known location in a Big Picture scenario can stand in for the
        # definition's location if all its recorded placements agree.
        places = {(use["step"], use.get("lane", "")) for use in big_picture_uses if "step" in use}
        if "step" not in card and len(places) == 1:
            step, lane = next(iter(places))
            card = dict(card, step=step, lane=lane)
        visible.append(card)
    return visible


def _crossings(projected, edges):
    """Expose recorded edges across contexts as local evidence, without adding links."""
    contexts = {card["id"]: card.get("contextId", card["cardId"] if card["kind"] == "context" else None)
                for card in projected}
    crossings = []
    for edge in edges:
        source, target = contexts[edge["from"]], contexts[edge["to"]]
        if source and target and source != target:
            crossings.append(dict(edge, fromContextId=source, toContextId=target))
    return crossings


def _frame_at(frame, dx, dy):
    name, x, y, width, height = frame
    return (name, x + dx, y + dy, width, height)


def _all_processes(plans):
    """Pack independently projected scenarios without modifying their geometry."""
    items = [(key, plan, max(FRAME_MIN_WIDTH, plan.width + 2 * FRAME_INSET),
              max(FRAME_MIN_HEIGHT, plan.height + FRAME_HEADER + FRAME_INSET))
             for key, plan in plans.items()]
    target_width = ceil(sqrt(sum(width * height for _, _, width, height in items) * 2))
    positions, sizes, nested_frames, flow, frames = {}, {}, [], {}, []
    x, y = FRAME_INSET, FRAME_INSET
    board_right, row_height = x, 0
    for scenario_id, plan, width, height in items:
        if x > FRAME_INSET and x + width > FRAME_INSET + target_width:
            x, y, row_height = FRAME_INSET, y + row_height + FRAME_GAP, 0
        frames.append((scenario_id, x, y, width, height))
        dx, dy = x + FRAME_INSET, y + FRAME_HEADER
        positions.update({key: (left + dx, top + dy) for key, (left, top) in plan.positions.items()})
        sizes.update(plan.sizes)
        nested_frames.extend(_frame_at(frame, dx, dy) for frame in plan.frames)
        flow.update(plan.flow)
        board_right = max(board_right, x + width)
        row_height = max(row_height, height)
        x += width + FRAME_GAP
    size = (board_right + FRAME_INSET, y + row_height + FRAME_INSET)
    plan = ProcessLayout(*size, positions, [], [], None, [], frames=nested_frames, sizes=sizes,
                         main_size=size, flow=flow, backlog_size=size, resolved_size=size)
    return {"plan": asdict(plan), "frames": frames}


def project_board(model):
    """Project definition views and exact, independent occurrence paths."""
    cards, links = model["cards"], model["links"]
    if model.get("version", 1) == 1:
        return stage_layouts(cards, links), {}

    index = ScenarioIndex(model)
    scenarios = model.get("scenarios", [])
    connections = model.get("connections", [])
    refinements = model.get("refinements", [])
    confirmed_examples = confirmed_design_examples(model, index)
    design_cards, design_links, examples = project_design_model(model, index, confirmed=confirmed_examples)
    metadata = {
        "commandDesign": command_design(dict(model, cards=design_cards, links=design_links)),
        "designExamples": examples,
        "designExampleRefinementIds": list(confirmed_examples),
        "viewLinks": {"design": design_links},
        "scenarios": scenarios,
        "occurrences": model.get("occurrences", []),
        "connections": connections,
        "refinements": refinements,
        "refinementsResolved": {item["id"]: refinement_children(item, index) for item in refinements},
        "stageLabels": {key: name for key, (name, _) in STAGES.items()},
    }

    process_plan = None
    if scenarios:
        process_cards, process_links = project_process_model(model, index)
        process_plan = process_layout(process_cards, process_links, _neighbors(process_links), include_requirements=True)
    assignments = {card["id"]: card["contextId"] for card in cards if "contextId" in card}
    views = stage_layouts(cards, links, big_picture_cards=_big_picture_cards(cards, index),
                          process_plan=process_plan, context_assignments=assignments, strict_responsibilities=True,
                          design_graph=(design_cards, design_links))
    if not scenarios:
        return views, metadata

    edge_indices = defaultdict(list)
    for position, edge in enumerate(connections):
        edge_indices[index.occurrences[edge["from"]]["scenarioId"]].append(position)
    plans, crossings = {}, {}
    for scenario in scenarios:
        key = scenario["id"]
        local_cards, local_edges = index.project(key)
        plan = process_layout(local_cards, local_edges, _neighbors(local_edges), scenario=True)
        plan.flow = {edge_indices[key][edge_index]: category for edge_index, category in plan.flow.items()}
        plans[key] = plan
        crossings[key] = _crossings(local_cards, local_edges)

    metadata["viewLinks"]["process"] = process_links
    metadata.update({
        "scenarioViews": {key: asdict(plan) for key, plan in plans.items()},
        "allProcesses": _all_processes(plans),
        "scenarioContext": crossings,
    })
    return views, metadata
