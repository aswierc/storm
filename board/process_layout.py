"""Place explicitly linked process fragments from left to right."""

from collections import defaultdict
from dataclasses import dataclass, field
from heapq import heapify, heappop, heappush
from math import ceil, sqrt
import re
from textwrap import TextWrapper
from typing import Optional

from board_layout import CARD_H, CARD_W, Layout, _frame_layout
from process_audit import PROCESS_KINDS, flow_kind
from vocabulary import KINDS


NOTE = (142, 112)
SIZES = {"actor": (116, 82), "read-model": (142, 128), "policy": (142, 128), "hotspot": (132, 82)}
COLUMN_GAP = 76
ROW_GAP = 34
PADDING = 16
HEADING = 36
FRAGMENT_GAP = 40
SHELF_GAP = 54
MIN_SHELF_WIDTH = 1460
BACKLOG_GROUPS = {
    "event": "Events", "command": "Commands", "actor": "Actors", "read-model": "Read models",
    "policy": "Policies", "external": "External systems", "hotspot": "Hot Spots",
}


@dataclass
class ProcessLayout(Layout):
    # Edge indices are display metadata and may differ without affecting the geometry.
    flow: dict[int, str] = field(default_factory=dict, compare=False)
    resolved_ids: list[str] = field(default_factory=list)
    resolved_groups: list[tuple[str, int, int, int, int]] = field(default_factory=list)
    backlog_size: Optional[tuple[int, int]] = None
    resolved_size: Optional[tuple[int, int]] = None
    resolved_offset: int = 0


def _components(keys, neighbors):
    remaining = set(keys)
    for root in keys:
        if root not in remaining:
            continue
        remaining.remove(root)
        component = [root]
        for key in component:
            adjacent = neighbors[key] & remaining
            component.extend(sorted(adjacent))
            remaining.difference_update(adjacent)
        yield component


def _feedback_dependencies(keys, incoming, outgoing):
    """Find the external predecessors of each strongly connected component."""
    visited, order = set(), []
    for root in keys:
        stack = [(root, False)]
        while stack:
            key, expanded = stack.pop()
            if expanded:
                order.append(key)
            elif key not in visited:
                visited.add(key)
                stack.append((key, True))
                stack.extend((target, False) for target in outgoing[key] - visited)
    external = {}
    for group in _components(order[::-1], incoming):
        predecessors = set().union(*(incoming[key] for key in group)).difference(group)
        external.update(dict.fromkeys(group, predecessors))
    return external


def _layers(keys, incoming, outgoing, priority):
    """Keep the original edges and choose a deterministic order inside cycles."""
    remaining = set(keys)
    degrees = {key: len(incoming[key]) for key in keys}
    ready = [(priority(key), key) for key in keys if not degrees[key]]
    heapify(ready)
    parents, rank = {}, {}
    external = None
    for _ in keys:
        if ready:
            _, key = heappop(ready)
        else:
            # Break feedback inside a source cycle, keeping its outgoing process intact.
            if external is None:
                external = _feedback_dependencies(keys, incoming, outgoing)
            sources = (item for item in remaining if not external[item] & remaining)
            key = min(sources, key=lambda item: (not (incoming[item] & rank.keys()), priority(item)))
        remaining.remove(key)
        parents[key] = incoming[key] & rank.keys()
        rank[key] = max((rank[parent] + 1 for parent in parents[key]), default=0)
        for target in outgoing[key] & remaining:
            degrees[target] -= 1
            if not degrees[target]:
                heappush(ready, (priority(target), target))
    children = defaultdict(set)
    for key, sources in parents.items():
        for source in sources:
            children[source].add(key)
    for key, sources in parents.items():
        if not sources and children[key]:
            # Bring secondary entry points closer to the action they can start.
            rank[key] = min(rank[target] for target in children[key]) - 1
    depth = {}
    for key in reversed(rank):
        depth[key] = max((depth[child] + 1 for child in children[key]), default=0)
    return rank, parents, depth


def _subtree_cells(rank, parents, depth, outgoing, secondary_edges, priority):
    """Reserve a contiguous band for each fork of the process."""
    children, roots = defaultdict(list), []
    order = sorted(rank, key=lambda key: (rank[key], priority(key)))
    for key in order:
        if parents[key]:
            parent = min(parents[key], key=lambda source: (
                (source, key) in secondary_edges, rank[key] - rank[source], priority(source),
            ))
            children[parent].append(key)
        else:
            roots.append(key)
    spans, center_rows, child_order = {}, {}, {}
    for key in reversed(order):
        branches = sorted(children[key], key=lambda child: (-depth[child], priority(child)))
        if not branches:
            spans[key], center_rows[key] = 1, 0
            continue
        main, *branches = branches
        before, after = [], []
        before_size, after_size = 0, 0
        # A wide fan starts its main path near the top of the diagram.
        height = spans[main] + sum(spans[branch] for branch in branches)
        for branch in branches:
            if height <= 8 and before_size < after_size:
                before.append(branch)
                before_size += spans[branch]
            else:
                after.append(branch)
                after_size += spans[branch]
        child_order[key] = before[::-1] + [main] + after
        spans[key], center_rows[key] = height, before_size + center_rows[main]

    cells, taken = {}, defaultdict(set)
    secondary = [key for key in roots if not children[key] and outgoing[key]]
    row = 0
    for key in roots:
        if key in secondary:
            continue
        stack = [(key, row)]
        row += spans[key]
        while stack:
            current, start = stack.pop()
            column, anchor = rank[current], start + center_rows[current]
            cells[current] = column, anchor
            taken[column].add(anchor)
            for child in child_order.get(current, ()):
                stack.append((child, start))
                start += spans[child]
    for key in secondary:
        related = outgoing[key] & cells.keys()
        row = min((cells[target][1] for target in related), default=0)
        column = rank[key]
        cells[key] = column, _reserve_row(column, row, taken)
    return cells, taken


def _reserve_row(column, row, taken):
    if row not in taken[column]:
        taken[column].add(row)
        return row
    distance = 1
    while True:
        for candidate in (row + distance, row - distance):
            if candidate not in taken[column]:
                taken[column].add(candidate)
                return candidate
        distance += 1


def _lane_order(name):
    parts = []
    for index, part in enumerate(re.split(r"([0-9]+)", name)):
        if index % 2:
            digits = part.lstrip("0") or "0"
            parts.append((len(digits), digits))
        else:
            parts.append(part.casefold())
    return parts, name


def _note_size(card):
    kind = card["kind"]
    width, height = SIZES.get(kind, NOTE)
    limit = 3 if kind in {"actor", "hotspot"} else 9
    wrapper = TextWrapper(width=14 if kind == "actor" else 16, max_lines=limit, break_on_hyphens=False)
    lines = 0
    for paragraph in card["text"].splitlines():
        lines += max(1, len(wrapper.wrap(paragraph)))
        if lines >= limit:
            break
    # Reserve room for the ID, card type, padding and the estimated lines of body text.
    example_height = 35 if card.get("example") else 0
    return width, max(height, 49 + ceil(min(lines, limit) * 15.6)) + example_height


def _fragment(keys, incoming, outgoing, questions, cards, sizes, secondary_edges, priority):
    # A decision input with no upstream process fits naturally just above its consumer.
    inputs = {key: next(iter(outgoing[key])) for key in keys
              if cards[key]["kind"] == "read-model" and not incoming[key]
              and len(outgoing[key]) == 1
              and all(cards[target]["kind"] in {"actor", "command", "policy"} for target in outgoing[key])}
    keys = [key for key in keys if key not in inputs]
    incoming = {key: incoming[key] - inputs.keys() for key in keys}
    rank, parents, depth = _layers(keys, incoming, outgoing, priority)
    cells, taken = _subtree_cells(rank, parents, depth, outgoing, secondary_edges, priority)
    for key, target in inputs.items():
        column, row = cells[target]
        cells[key] = column, _reserve_row(column, row - 1, taken)
    for target, (column, row) in tuple(cells.items()):
        for key in questions.get(target, ()):
            cells[key] = column, _reserve_row(column, row + 1, taken)

    widths, heights = defaultdict(int), defaultdict(int)
    for key, (column, row) in cells.items():
        width, height = sizes[key]
        widths[column] = max(widths[column], width)
        heights[row] = max(heights[row], height)
    xs, ys = {}, {}
    left, top = PADDING, HEADING
    for column, width in sorted(widths.items()):
        xs[column] = left
        left += width + COLUMN_GAP
    for row, height in sorted(heights.items()):
        ys[row] = top
        top += height + ROW_GAP
    positions = {key: (xs[column] + (widths[column] - sizes[key][0]) // 2,
                       ys[row] + (heights[row] - sizes[key][1]) // 2)
                 for key, (column, row) in cells.items()}
    return positions, left - COLUMN_GAP + PADDING, top - ROW_GAP + PADDING


def _reaches(source, target, outgoing):
    seen, pending = {source}, [source]
    while pending:
        key = pending.pop()
        if key == target:
            return True
        fresh = outgoing[key] - seen
        pending.extend(fresh)
        seen.update(fresh)
    return False


def process_layout(entries, links, neighbors, *, scenario=False, include_requirements=False):
    """Lay out one process projection, keeping occurrences separate."""
    backlog_groups = dict(BACKLOG_GROUPS, requirement="Requirements") if include_requirements else BACKLOG_GROUPS
    cards = {card["id"]: card for card in entries if scenario or card["kind"] in backlog_groups}
    kinds = {key: card["kind"] for key, card in cards.items()}
    flow = {index: kind for index, edge in enumerate(links) if (kind := flow_kind(edge, kinds))}
    incoming, outgoing = defaultdict(set), defaultdict(set)
    adjacent = defaultdict(set)
    references = set()
    primary_edges, secondary_edges = set(), set()
    for index, category in flow.items():
        source, target = links[index]["from"], links[index]["to"]
        adjacent[source].add(target)
        adjacent[target].add(source)
        if source == target:
            continue
        edge = (source, target)
        if category == "flow":
            primary_edges.add(edge)
        else:
            secondary_edges.add(edge)
        if category == "reference":
            references.add(edge)
        else:
            incoming[target].add(source)
            outgoing[source].add(target)
    for source, target in sorted(references):
        # A legacy event reference can guide placement, but cannot reverse a recorded flow.
        if not _reaches(target, source, outgoing):
            incoming[target].add(source)
            outgoing[source].add(target)

    def priority(key):
        card = cards[key]
        return card.get("step", float("inf")), card.get("lane", ""), key

    active = {key for key, card in cards.items()
              if card["kind"] in PROCESS_KINDS and (scenario or key in adjacent or "step" in card)}
    questions, parked = defaultdict(list), defaultdict(list)
    resolved = []
    for key in sorted(cards, key=priority):
        card = cards[key]
        if key in active:
            continue
        if card["kind"] == "hotspot":
            if card["status"] == "resolved" and not scenario:
                resolved.append(card)
                continue
            targets = neighbors[key] & active
            if targets:
                questions[min(targets, key=priority)].append(key)
                continue
        parked[card["kind"]].append(card)

    sizes = {key: _note_size(card) for key, card in cards.items()}
    secondary_edges.difference_update(primary_edges)
    fragments = [(keys, *_fragment(keys, incoming, outgoing, questions, cards, sizes, secondary_edges, priority))
                 for keys in _components(sorted(active, key=priority), adjacent)]
    width_hint = max(MIN_SHELF_WIDTH, ceil(sqrt(sum(w * h for _, _, w, h in fragments) * 1.65)))
    positions, frames = {}, []
    left, top = PADDING, PADDING
    right, bottom = PADDING, PADDING
    for index, (keys, geometry, width, height) in enumerate(fragments, 1):
        if left > PADDING and left + width > width_hint:
            left, top = PADDING, bottom + FRAGMENT_GAP
        lanes = sorted({cards[key]["lane"] for key in keys if cards[key].get("lane")}, key=_lane_order)
        if len(lanes) > 3:
            lanes = lanes[:2] + [f"+{len(lanes) - 2} lanes"]
        if lanes or len(fragments) > 1:
            name = " / ".join(lanes) if lanes else f"Process {index}"
            frames.append((name, left, top, width, height))
        positions.update({key: (x + left, y + top) for key, (x, y) in geometry.items()})
        right, bottom = max(right, left + width), max(bottom, top + height)
        left += width + FRAGMENT_GAP

    main_size = (right + PADDING, bottom + PADDING)
    if scenario:
        if parked:
            groups = [(KINDS[kind][0], group) for kind, group in parked.items()]
            shelf = _frame_layout(groups, neighbors)
            offset = bottom + FRAGMENT_GAP if fragments else 0
            positions.update({key: (x, y + offset) for key, (x, y) in shelf.positions.items()})
            sizes.update(dict.fromkeys(shelf.positions, (CARD_W, CARD_H)))
            frames.extend((label, x, y + offset, w, h) for label, x, y, w, h in shelf.frames)
            main_size = (max(main_size[0], shelf.width), offset + shelf.height)
        return ProcessLayout(*main_size, positions, [], [], None, [], frames=frames, sizes=sizes,
                             main_size=main_size, flow=flow, backlog_size=main_size, resolved_size=main_size)

    shelf_top = bottom + SHELF_GAP if fragments else 0
    groups, resolved_groups = [], []
    backlog_y = None
    backlog_size, resolved_size = main_size, main_size
    resolved_offset = 0
    if parked:
        backlog_y = shelf_top
        shelf = _frame_layout([(label, parked[kind]) for kind, label in backlog_groups.items()], neighbors)
        y_offset = shelf_top + HEADING
        positions.update({key: (x, y + y_offset) for key, (x, y) in shelf.positions.items()})
        sizes.update(dict.fromkeys(shelf.positions, (CARD_W, CARD_H)))
        groups = [(label, x, y + y_offset, w, h) for label, x, y, w, h in shelf.frames]
        backlog_size = (max(main_size[0], shelf.width), y_offset + shelf.height)
        resolved_offset = shelf.width + FRAGMENT_GAP
    if resolved:
        shelf = _frame_layout([("Resolved Hot Spots", resolved)], neighbors)
        y_offset = shelf_top + HEADING
        positions.update({key: (x + resolved_offset, y + y_offset) for key, (x, y) in shelf.positions.items()})
        sizes.update(dict.fromkeys(shelf.positions, (CARD_W, CARD_H)))
        resolved_groups = [(label, x + resolved_offset, y + y_offset, w, h) for label, x, y, w, h in shelf.frames]
        resolved_size = (max(main_size[0], shelf.width), y_offset + shelf.height)
        resolved_width = shelf.width + resolved_offset
    else:
        resolved_width = 0
    width = max(main_size[0], backlog_size[0], resolved_width)
    height = max(main_size[1], backlog_size[1], resolved_size[1])
    return ProcessLayout(width, height, positions, [], [], backlog_y, groups, frames=frames,
                         backlog_ids=[card["id"] for group in parked.values() for card in group],
                         sizes=sizes, main_size=main_size, flow=flow,
                         resolved_ids=[card["id"] for card in resolved], resolved_groups=resolved_groups,
                         backlog_size=backlog_size, resolved_size=resolved_size,
                         resolved_offset=resolved_offset if resolved else 0)
