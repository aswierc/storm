"""Arrange workshop cards in board coordinates without changing their meaning."""

from collections import defaultdict
from dataclasses import dataclass, field
from math import ceil, sqrt
from typing import Optional


CARD_W, CARD_H = 176, 132
GAP = 12
PITCH_X, PITCH_Y = CARD_W + GAP, CARD_H + GAP
PAD = 16
STEP_INSET = 12
AXIS_HEIGHT = 40
LANE_HEADER = 40
BACKLOG_HEADER = 48
GROUP_HEADER = 36

# Anchor preferences describe proximity within a step. Link direction remains in the model.
ANCHORS = {
    "command": ("event",),
    "actor": ("command", "event"),
    "read-model": ("actor", "command", "event"),
    "policy": ("event", "command"),
    "aggregate": ("command", "event"),
    "invariant": ("aggregate", "command", "event"),
    "hotspot": ("event", "command", "aggregate"),
    "external": ("event", "command"),
    "term": ("context", "event"),
    "context": ("external", "event"),
    "requirement": ("event", "command", "context"),
    "decision": ("event", "aggregate", "context"),
}


@dataclass
class Layout:
    width: int
    height: int
    positions: dict[str, tuple[int, int]]
    lanes: list[tuple[str, int, int]]
    steps: list[tuple[int, int, int]]
    backlog_y: Optional[int]
    groups: list[tuple[str, int, int, int, int]]
    frames: list[tuple[str, int, int, int, int]] = field(default_factory=list)
    backlog_ids: list[str] = field(default_factory=list)
    companions: list[str] = field(default_factory=list)
    sizes: dict[str, tuple[int, int]] = field(default_factory=dict)
    boundaries: dict[str, tuple[int, int, int, int]] = field(default_factory=dict)
    main_size: Optional[tuple[int, int]] = None
    rules: list[str] = field(default_factory=list)


def _timeline_bands():
    """Grow a compact cell without renumbering occupied slots."""
    yield [(0, 0), (1, 0)]
    yield [(0, 1), (1, 1)]
    yield [(0, 2), (1, 2)]
    columns, rows = 2, 3
    while True:
        if columns >= 2 * rows:
            yield [(column, rows) for column in range(columns)]
            rows += 1
        else:
            yield [(columns, row) for row in range(rows)]
            columns += 1


def _backlog_bands(columns):
    row = 0
    while True:
        yield [(column, row) for column in range(columns)]
        row += 1


def _distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _neighbors_first(cards, neighbors):
    """Keep local companions near their anchors, preserving workshop order elsewhere."""
    order = {card["id"]: index for index, card in enumerate(cards)}
    companions, roots = defaultdict(list), []
    for index, card in enumerate(cards):
        preferred = ANCHORS.get(card["kind"], ())
        candidates = [
            (preferred.index(cards[other_index]["kind"]), abs(index - other_index), other_index)
            for other in neighbors[card["id"]]
            if (other_index := order.get(other)) is not None
            and cards[other_index]["kind"] in preferred
        ]
        if candidates:
            _, distance, anchor = min(candidates)
            if distance > 2:
                companions[anchor].append(index)
                continue
        roots.append(index)

    def visit(index):
        yield cards[index]
        for child in companions.get(index, ()):
            yield from visit(child)

    for index in roots:
        yield from visit(index)


def _place(cards, neighbors, bands):
    """Use explicit links only within the current cell or Backlog group."""
    placed, events, by_kind = {}, set(), defaultdict(list)
    available = []
    for card in cards:
        key, kind = card["id"], card["kind"]
        if not available:
            available = next(bands)
        nearby = [other for other in neighbors[key] if other in placed]
        if nearby:
            # Ties prefer closeness to an event. Placement carries no ordering semantics.
            event_neighbors = [other for other in nearby if other in events]

            def cost(slot):
                return (
                    min(_distance(slot, placed[other]) for other in nearby),
                    min((_distance(slot, placed[other]) for other in event_neighbors), default=0),
                    slot[1],
                    slot[0],
                )

            slot = min(available, key=cost)
            available.remove(slot)
        elif by_kind[kind]:
            previous = by_kind[kind][-1]
            slot = min(available, key=lambda point: _distance(point, previous))
            available.remove(slot)
        else:
            slot = available.pop(0)
        placed[key] = slot
        by_kind[kind].append(slot)
        if kind == "event":
            events.add(key)
    return placed


def _extent(positions):
    return (
        max(x for x, _ in positions.values()) * PITCH_X + CARD_W,
        max(y for _, y in positions.values()) * PITCH_Y + CARD_H,
    )


def _offset(target, source, x, y):
    target.update({key: (x + column * PITCH_X, y + row * PITCH_Y)
                   for key, (column, row) in source.items()})


def _neighbors(links):
    neighbors = defaultdict(set)
    for edge in links:
        neighbors[edge["from"]].add(edge["to"])
        neighbors[edge["to"]].add(edge["from"])
    return neighbors


def layout(cards, links):
    """Build board geometry using explicit lane and step fields as scaffolding."""
    return _timeline_layout(cards, _neighbors(links), {})


def _timeline_layout(cards, neighbors, anchors):
    timeline, backlog = defaultdict(lambda: defaultdict(list)), defaultdict(list)
    for card in cards:
        lane = card.get("lane", "")
        if "step" in card:
            timeline[lane][card["step"]].append(card)
        elif card["id"] not in anchors:
            backlog[lane].append(card)
    for card in cards:
        anchor = anchors.get(card["id"])
        if anchor is not None:
            timeline[anchor.get("lane", "")][anchor["step"]].append(card)

    grid, step_widths, lane_heights = {}, defaultdict(int), defaultdict(int)
    for lane, cells in timeline.items():
        for step, group in cells.items():
            placed = _place(_neighbors_first(group, neighbors), neighbors, _timeline_bands())
            width, height = _extent(placed)
            grid[lane, step] = placed
            step_widths[step] = max(step_widths[step], width + 2 * STEP_INSET)
            lane_heights[lane] = max(lane_heights[lane], height + LANE_HEADER + PAD)

    steps, columns = [], {}
    x = PAD
    for step, width in sorted(step_widths.items()):
        steps.append((step, x, width))
        columns[step] = x + STEP_INSET
        x += width + GAP
    board_width = max(PAD * 2, x - GAP + PAD)

    positions, lanes = {}, []
    y = AXIS_HEIGHT if steps else PAD
    for lane, cells in timeline.items():
        height = lane_heights[lane]
        lanes.append((lane, y, height))
        for step in cells:
            _offset(positions, grid[lane, step], columns[step], y + LANE_HEADER)
        y += height + GAP

    backlog_y = y + PAD if backlog else None
    groups = []
    if backlog_y is not None:
        x, y, shelf_height = PAD, backlog_y + BACKLOG_HEADER, 0
        # Keep the parking area compact even under a very long timeline.
        count = sum(map(len, backlog.values()))
        right_edge = max(
            ceil(sqrt(count * 1.6)) * PITCH_X + PAD + STEP_INSET,
            round(board_width * .72),
        )
        for lane, group in backlog.items():
            columns = ceil(sqrt(len(group) * 1.6))
            placed = _place(group, neighbors, _backlog_bands(columns))
            width, height = _extent(placed)
            width += 2 * STEP_INSET
            height += GROUP_HEADER + PAD
            if x > PAD and x + width > right_edge:
                x, y, shelf_height = PAD, y + shelf_height + GAP, 0
            groups.append((lane, x, y, width, height))
            _offset(positions, placed, x + STEP_INSET, y + GROUP_HEADER)
            board_width = max(board_width, x + width + PAD)
            x += width + GAP
            shelf_height = max(shelf_height, height)
        y += shelf_height

    parked = {card["id"] for group in backlog.values() for card in group}
    return Layout(board_width, y + PAD, positions, lanes, steps, backlog_y, groups,
                  backlog_ids=[card["id"] for card in cards if card["id"] in parked],
                  companions=list(anchors))


def _event_timeline(cards, neighbors, kinds, anchor_kinds):
    eligible = [card for card in cards if card["kind"] in kinds]
    stepped = {card["id"]: (index, card) for index, card in enumerate(eligible)
               if "step" in card and card["kind"] in anchor_kinds}
    anchors = {}
    for card in eligible:
        if "step" in card or card["kind"] == "event":
            continue
        related = [stepped[key] for key in neighbors[card["id"]] if key in stepped]
        if related:
            preferred = ANCHORS.get(card["kind"], ())

            def priority(candidate):
                index, other = candidate
                kind = other["kind"]
                return (preferred.index(kind) if kind in preferred else len(preferred),
                        other.get("lane", "") != card.get("lane", ""), index)

            anchors[card["id"]] = min(related, key=priority)[1]
    return _timeline_layout(eligible, neighbors, anchors)


def _frame_layout(groups, neighbors, min_width=0):
    """Pack labeled, independent card groups into rows."""
    prepared = []
    for label, cards in groups:
        if not cards:
            continue
        columns = ceil(sqrt(len(cards) * 1.65))
        placed = _place(_neighbors_first(cards, neighbors), neighbors, _backlog_bands(columns))
        width, height = _extent(placed)
        prepared.append((label, placed, width + 2 * STEP_INSET, height + GROUP_HEADER + PAD))

    target_width = max(min_width, ceil(sqrt(sum(width * height for _, _, width, height in prepared) * 1.6)))
    frame_gap = GAP * 2
    frames, positions = [], {}
    x, y = PAD, PAD
    board_width, row_height = x, 0
    for label, placed, width, height in prepared:
        if x > PAD and x + width > PAD + target_width:
            x, y, row_height = PAD, y + row_height + frame_gap, 0
        frames.append((label, x, y, width, height))
        _offset(positions, placed, x + STEP_INSET, y + GROUP_HEADER)
        board_width = max(board_width, x + width)
        row_height = max(row_height, height)
        x += width + frame_gap
    return Layout(board_width + PAD, y + row_height + PAD, positions, [], [], None, [], frames=frames)


DISCOVERY_GROUPS = {
    "requirement": "Requirements",
    "term": "Domain terms",
    "actor": "Actors",
    "hotspot": "Hot Spots to review",
    "closed-hotspot": "Resolved Hot Spots",
    "decision": "Decisions",
    "context": "Bounded contexts",
}


def _discovery_groups(cards):
    grouped = defaultdict(list)
    for card in cards:
        kind = card["kind"]
        if kind == "hotspot" and card["status"] in {"resolved", "superseded"}:
            kind = "closed-hotspot"
        if kind in DISCOVERY_GROUPS:
            grouped[kind].append(card)
    return [(label, sorted(grouped[kind], key=lambda card: card.get("lane", "")))
            for kind, label in DISCOVERY_GROUPS.items()]


CONTEXT_GROUPS = {
    "external": "Unassigned external systems",
    "term": "Unassigned terms",
    "hotspot": "Unassigned Hot Spots",
    "decision": "Unassigned decisions",
    "event": None,  # Only events directly linked to a context are relevant here.
}


def _boundary_groups(cards, neighbors, root_kind, unassigned_labels, shared_label, display_name,
                     assignments=None):
    """Use explicit membership when available and direct associations otherwise."""
    assignments = assignments or {}
    roots = {card["id"]: card for card in cards if card["kind"] == root_kind}
    if root_kind == "context" and not roots:
        return []
    grouped = {key: [card] for key, card in roots.items()}
    loose, shared = defaultdict(list), []
    for card in cards:
        key, kind = card["id"], card["kind"]
        if key in roots or kind not in unassigned_labels:
            continue
        if key in assignments:
            grouped[assignments[key]].append(card)
            continue
        boundaries = neighbors[key] & roots.keys()
        if len(boundaries) > 1:
            shared.append(card)
        elif boundaries:
            grouped[next(iter(boundaries))].append(card)
        else:
            loose[kind].append(card)
    return ([(f"{display_name} {key} · {roots[key]['text']}", group) for key, group in grouped.items()]
            + [(shared_label, shared)]
            + [(label, loose[kind]) for kind, label in unassigned_labels.items() if label])


def stage_layouts(cards, links, *, big_picture_cards=None, process_plan=None, context_assignments=None,
                  strict_responsibilities=False, design_graph=None):
    """Build geometry for definition views."""
    from design_layout import design_layout
    from process_layout import process_layout

    neighbors = _neighbors(links)
    if big_picture_cards is None:
        big_picture_cards = cards
    if process_plan is None:
        process_plan = process_layout(cards, links, neighbors)
    context_groups = CONTEXT_GROUPS
    if context_assignments:
        context_groups = dict(CONTEXT_GROUPS, **{card["kind"]: None for card in cards
                                                if card["id"] in context_assignments
                                                and card["kind"] not in CONTEXT_GROUPS})
    design_cards, design_links = design_graph if design_graph is not None else (cards, links)
    design_neighbors = neighbors if design_graph is None else _neighbors(design_links)
    return {
        "overview": _timeline_layout(cards, neighbors, {}),
        "discovery": _frame_layout(_discovery_groups(cards), neighbors),
        "big-picture": _event_timeline(big_picture_cards, neighbors, {"event", "hotspot"}, {"event"}),
        "process": process_plan,
        "design": design_layout(design_cards, design_links, design_neighbors,
                                strict_responsibilities=strict_responsibilities),
        "context": _frame_layout(_boundary_groups(
            cards, neighbors, "context", context_groups, "Linked to multiple contexts", "Context",
            assignments=context_assignments,
        ), neighbors),
    }
