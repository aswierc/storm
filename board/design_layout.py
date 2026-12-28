"""Arrange aggregate responsibilities from directed links between known card types."""

from collections import defaultdict
from dataclasses import dataclass
from math import ceil, sqrt

from board_layout import CARD_H, CARD_W, Layout, _frame_layout
from command_design import is_aggregate_candidate

NOTE = (146, 108)
AGGREGATE = (178, 126)
ACTOR = (108, 72)
RULE = (146, 124)
POLICY = (146, 132)
COLUMN_GAP = 28
ROW_GAP = 20
INSET = 16
HEADING = 46
BRIDGE_GAP = 62
SHELF_GAP = 80
SHELF_WIDTH = 1850

DESIGN_KINDS = {
    "actor": "Actors", "read-model": "Read models", "command": "Commands",
    "requirement": "Requirements", "invariant": "Invariants", "aggregate": "Aggregates",
    "event": "Events", "policy": "Policies", "external": "External systems",
    "hotspot": "Hot Spots", "decision": "Decisions",
}

RULE_KINDS = {"requirement", "invariant"}


@dataclass
class Group:
    positions: dict[str, tuple[int, int]]
    width: int
    height: int
    boundary: dict[str, tuple[int, int, int, int]]
    frames: list[tuple[str, int, int, int, int]]


def _responsibilities(cards, out, incoming, neighbors, roots, draft):
    """Deduce placement from explicit links, keeping ambiguous cards shared."""
    kind = {key: card["kind"] for key, card in cards.items()}
    owned = {key: {key} for key in roots}
    command_ids = [key for key, value in kind.items() if value == "command"]
    for key in command_ids:
        if not draft:
            owned[key] = out[key] & roots

    for key, value in kind.items():
        if value == "event":
            direct = incoming[key] & roots if not draft else set()
            owners = set().union(*(owned[cmd] for cmd in incoming[key] & owned.keys()
                                   if kind[cmd] == "command"))
            owned[key] = direct | owners

    for key, value in kind.items():
        if value in RULE_KINDS:
            # Explicit attachments work in both directions for invariants, as in v1.
            direct = neighbors[key] & roots if value == "invariant" else incoming[key] & roots
            command_links = neighbors[key] if value == "invariant" else incoming[key]
            owned[key] = direct | set().union(*(owned[cmd] for cmd in command_links & owned.keys()
                                               if kind[cmd] == "command"))
        elif value in {"actor", "read-model", "external", "policy", "hotspot", "decision"}:
            anchors = {
                "actor": out[key], "read-model": incoming[key] | out[key],
                "external": neighbors[key], "policy": incoming[key] | out[key],
                "hotspot": neighbors[key], "decision": neighbors[key],
            }[value]
            primary = {"command", "event", "aggregate"} if value != "policy" else {"event", "command"}
            owned[key] = set().union(*(owned[anchor] for anchor in anchors & owned.keys()
                                       if kind[anchor] in primary))

    for key in kind:
        if kind[key] == "read-model":
            actor_owners = set().union(*(owned[actor] for actor in out[key] & owned.keys()
                                         if kind[actor] == "actor"))
            owned[key].update(actor_owners)
    return owned


def _root_order(roots, dependencies):
    """Prefer source groups. Break cycles in original card order."""
    pending = dict.fromkeys(roots)
    parents = defaultdict(set)
    for source, target in dependencies:
        if source != target:
            parents[target].add(source)
    result = []
    while pending:
        ready = [key for key in pending if not parents[key] & pending.keys()]
        follows_previous = next((key for key in ready if result and result[-1] in parents[key]), None)
        root = follows_previous or (ready[0] if ready else next(iter(pending)))
        result.append(root)
        del pending[root]
    return result


def _column(items, preferences, sizes):
    """Keep the first eligible item in each command row, appending other items."""
    slots, remaining = {}, []
    for key in items:
        row = preferences.get(key)
        if row is not None and row not in slots:
            slots[row] = key
        else:
            remaining.append(key)

    # Additional items keep a compact column without changing matched rows.
    row = 0
    for key in remaining:
        while row in slots:
            row += 1
        slots[row] = key

    width = max((sizes[key][0] for key in items), default=0)
    return width, slots


def _group(root, members, cards, sizes, out, incoming, neighbors, draft):
    kind = lambda key: cards[key]["kind"]
    commands = [key for key in members if kind(key) == "command"]
    events = [key for key in members if kind(key) == "event"]
    rules = [key for key in members if kind(key) in RULE_KINDS]
    command_rows = {key: index for index, key in enumerate(commands)}

    def align(keys):
        return min((command_rows[key] for key in keys & command_rows.keys()), default=None)

    def preferences(items, related):
        return {key: align(related(key)) for key in items}

    specific = [key for key in rules if align(neighbors[key] if kind(key) == "invariant"
                                             else incoming[key]) is not None]
    central = [key for key in rules if key not in specific]
    sources = [key for key in members if kind(key) in {"actor", "read-model"}
               or (kind(key) == "external" and out[key] & set(events))]
    aftermath = [key for key in members if kind(key) in {"policy", "external"} and key not in sources]
    questions = [key for key in members if kind(key) in {"hotspot", "decision"}]
    columns = [
        _column(sources, preferences(sources, lambda key: out[key]), sizes),
        _column(commands, command_rows, sizes),
        _column(specific, preferences(specific, lambda key: neighbors[key] if kind(key) == "invariant"
                                      else incoming[key]), sizes),
        # Aggregate-wide rules sit below the aggregate, within the same boundary.
        _column(([root] if not draft else []) + central, {}, sizes),
        _column(events, preferences(events, lambda key: incoming[key]), sizes),
        _column(aftermath, preferences(aftermath, lambda key: out[key]), sizes),
        _column(questions, {}, sizes),
    ]
    content_rows = max((max(slots, default=-1) + 1 for _, slots in columns), default=0)
    if not draft:
        middle = max(0, (content_rows - 1) // 2)
        before = min(middle, len(central) // 2)
        ordered = central[:before] + [root] + central[before:]
        width, _ = columns[3]
        first = middle - before
        columns[3] = width, dict(enumerate(ordered, start=first))

    content_rows = max(max(slots, default=-1) + 1 for _, slots in columns)
    row_heights = [max((sizes[slots[row]][1] for _, slots in columns if row in slots), default=0)
                   for row in range(content_rows)]
    row_positions = []
    y = HEADING
    for height in row_heights:
        row_positions.append(y)
        y += height + ROW_GAP

    positions, boundaries = {}, {}
    x = INSET
    for index, (width, slots) in enumerate(columns):
        if index == 2:
            boundary_left = x - INSET
        if width:
            for row, key in slots.items():
                # Keep command, rule, and event centers aligned despite tall aggregate cards.
                positions[key] = (x + (width - sizes[key][0]) // 2,
                                  row_positions[row] + (row_heights[row] - sizes[key][1]) // 2)
            x += width + COLUMN_GAP
        if index == 3 and not draft:
            boundary_right = x - COLUMN_GAP + INSET
            boundaries[root] = (boundary_left, 0, boundary_right - boundary_left, y - ROW_GAP + INSET)

    w, h = x - COLUMN_GAP + INSET, y - ROW_GAP + INSET
    frames = [(f"{root} · {cards[root]['text']}", 0, 0, w, h)] if draft else []
    return Group(positions, w, h, boundaries, frames)


def _translated(rect, x, y):
    return rect[0] + x, rect[1] + y, *rect[2:]


def _bridges(cards, out, incoming, owners, root_order):
    """Use event-policy-command edges to locate policies between responsibilities."""
    rank = {key: index for index, key in enumerate(root_order)}
    lanes, chosen = defaultdict(list), {}
    for key, card in cards.items():
        if card["kind"] != "policy":
            continue
        emitters = set().union(*(owners[source] for source in incoming[key] & owners.keys()
                                 if cards[source]["kind"] == "event"))
        handlers = set().union(*(owners[target] for target in out[key] & owners.keys()
                                 if cards[target]["kind"] == "command"))
        if len(emitters) == len(handlers) == 1 and emitters != handlers:
            source, target = next(iter(emitters)), next(iter(handlers))
            if abs(rank[source] - rank[target]) == 1:
                earlier = min((source, target), key=rank.get)
                lanes[earlier].append(key)
                chosen[key] = (source, target)
    return lanes, chosen


def design_layout(entries, links, neighbors, *, strict_responsibilities=False):
    cards = {card["id"]: card for card in entries if card["kind"] in DESIGN_KINDS}
    role_sizes = {"aggregate": AGGREGATE, "actor": ACTOR, "requirement": RULE,
                  "invariant": RULE, "read-model": RULE, "policy": POLICY}
    sizes = {}
    for key, card in cards.items():
        width, height = role_sizes.get(card["kind"], NOTE)
        if card["kind"] in RULE_KINDS | {"policy"} and len(card["text"]) > 120:
            height += 28
        sizes[key] = (width, height)
    out, incoming = defaultdict(set), defaultdict(set)
    for edge in links:
        source, target = edge["from"], edge["to"]
        if source not in cards or target not in cards or source == target:
            continue
        source_card, target_card = cards[source], cards[target]
        if (strict_responsibilities and source_card["kind"] == "command" and target_card["kind"] == "aggregate"
                and not is_aggregate_candidate(edge, source_card, target_card)):
            continue
        out[source].add(target)
        incoming[target].add(source)

    roots = [key for key, card in cards.items() if card["kind"] == "aggregate"]
    draft = not roots
    if draft:
        roots = [key for key, card in cards.items() if card["kind"] == "command"]
    owners = _responsibilities(cards, out, incoming, neighbors, set(roots), draft)
    dependencies = set()
    for source, targets in out.items():
        if cards[source]["kind"] == "aggregate":
            dependencies.update((source, target) for target in targets if target in roots)
        if cards[source]["kind"] == "event":
            for policy in targets:
                if cards[policy]["kind"] == "command":
                    dependencies.update((first, second) for first in owners[source]
                                        for second in owners[policy])
                if cards[policy]["kind"] == "policy":
                    for cmd in out[policy]:
                        if cards[cmd]["kind"] == "command":
                            dependencies.update((first, second) for first in owners[source]
                                                for second in owners[cmd])
    roots = _root_order(roots, dependencies)
    bridges, bridge_sources = _bridges(cards, out, incoming, owners, roots)
    members, shared, parked = defaultdict(list), defaultdict(list), defaultdict(list)
    for key, card in cards.items():
        if key in bridge_sources:
            continue
        responsibility = owners.get(key, set())
        if len(responsibility) == 1:
            members[next(iter(responsibility))].append(key)
        elif responsibility:
            category = "rules" if card["kind"] in RULE_KINDS else DESIGN_KINDS[card["kind"]].lower()
            shared[category].append(card)
        else:
            parked[card["kind"]].append(card)

    groups_by_root = {root: _group(root, members[root], cards, sizes, out, incoming, neighbors, draft)
                      for root in roots}
    bridge_width = NOTE[0] + 2 * BRIDGE_GAP
    area = sum((group.width + (bridge_width if bridges[root] else SHELF_GAP)) * group.height
               for root, group in groups_by_root.items())
    # Grow in whole shelves so small edits rarely change row breaks elsewhere.
    shelf_width = SHELF_WIDTH * max(1, ceil(sqrt(area * 1.65) / SHELF_WIDTH))
    reserve = {}
    next_root = None
    for root in reversed(roots):
        width = groups_by_root[root].width
        reserve[root] = width
        if bridges[root]:
            chain_width = width + bridge_width + reserve[next_root]
            pair_width = width + bridge_width + groups_by_root[next_root].width
            reserve[root] = chain_width if chain_width + INSET <= shelf_width else pair_width
        next_root = root

    positions, frames, boundaries = {}, [], {}
    x = y = right = bottom = INSET
    previous = None
    for root in roots:
        grouped = groups_by_root[root]
        width = grouped.width
        # A previous group's bridge is already on this shelf. Preserve that placement
        # when this group fits, even if its own successor needs a new shelf.
        if not bridges[previous] and reserve[root] + INSET <= shelf_width:
            width = reserve[root]
        if x > INSET and x + width > shelf_width:
            x, y = INSET, bottom + SHELF_GAP
            previous = None
        top = y
        for key in bridges[previous]:
            source, target = bridge_sources[key]
            if target == root:
                commands = out[key] & grouped.positions.keys()
                if commands:
                    command = min(commands, key=lambda command: grouped.positions[command])
                    target_y = grouped.positions[command][1] + sizes[command][1] // 2
                    policy_y = positions[key][1] + sizes[key][1] // 2
                    top = max(y, policy_y - target_y)
                    break
        positions.update({key: _translated(pos, x, top) for key, pos in grouped.positions.items()})
        boundaries.update({key: _translated(rect, x, top) for key, rect in grouped.boundary.items()})
        frames.extend((name, *_translated(rect, x, top)) for name, *rect in grouped.frames)
        bottom = max(bottom, top + grouped.height)
        x += grouped.width
        if bridges[root]:
            x += BRIDGE_GAP
            bridge_top = top + INSET
            for key in bridges[root]:
                source, _ = bridge_sources[key]
                anchors = (incoming[key] if source == root else out[key]) & grouped.positions.keys()
                preferred = min((positions[anchor][1] + sizes[anchor][1] // 2 for anchor in anchors),
                                default=bridge_top)
                bridge_top = max(bridge_top, preferred - sizes[key][1] // 2)
                positions[key] = (x, bridge_top)
                bridge_top += sizes[key][1] + ROW_GAP
            bottom = max(bottom, bridge_top - ROW_GAP)
            x += NOTE[0] + BRIDGE_GAP
        right = max(right, x)
        x += SHELF_GAP if not bridges[root] else 0
        previous = root

    def append_shelves(labels, y_offset, destinations, min_width=0):
        shelf = _frame_layout(labels, neighbors, min_width)
        sizes.update(dict.fromkeys(shelf.positions, (CARD_W, CARD_H)))
        positions.update({key: _translated(pos, 0, y_offset) for key, pos in shelf.positions.items()})
        destinations.extend((name, *_translated(rect, 0, y_offset)) for name, *rect in shelf.frames)
        return shelf.width, shelf.height

    if shared:
        top = bottom + ROW_GAP
        width, height = append_shelves([(f"Shared {name}", items) for name, items in shared.items()],
                                       top, frames, min_width=right - INSET)
        right, bottom = max(right, width), top + height

    main_size = (right + INSET, bottom + INSET)
    backlog_y, groups = None, []
    if parked:
        backlog_y = main_size[1] + ROW_GAP
        top = backlog_y + HEADING
        width, height = append_shelves([(label, parked[kind]) for kind, label in DESIGN_KINDS.items()
                                        if kind in parked], top, groups)
        right, bottom = max(right, width), top + height

    # These are display hints. The cards and stored edges retain their original types and labels.
    rule_ids = [key for key, card in cards.items() if card["kind"] == "requirement" and owners[key]]
    return Layout(right + INSET, bottom + INSET, positions, [], [], backlog_y, groups, frames=frames,
                  backlog_ids=[card["id"] for items in parked.values() for card in items],
                  sizes=sizes, boundaries=boundaries, main_size=main_size, rules=rule_ids)
