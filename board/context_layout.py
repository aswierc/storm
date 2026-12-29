"""Place context cards and their handoff labels on the map."""

from bisect import bisect_right, insort
from collections import defaultdict

from process_layout import _layers


NODE_WIDTH = 244
NODE_HEIGHT = 94
LABEL_WIDTH = 170
LABEL_HEIGHT = 72
COLUMN_GAP = 232
ROW_GAP = 98
PADDING = 52
ROUTE_TRACK = LABEL_HEIGHT + 22


def _label_y(desired, reserved):
    """Find a free slot for a handoff label in the gap between columns."""
    nearby = bisect_right(reserved, desired - ROUTE_TRACK)
    if nearby == len(reserved) or reserved[nearby] >= desired + ROUTE_TRACK:
        return desired
    before = after = nearby
    while before > 0 and reserved[before] - reserved[before - 1] < 2 * ROUTE_TRACK:
        before -= 1
    while after + 1 < len(reserved) and reserved[after + 1] - reserved[after] < 2 * ROUTE_TRACK:
        after += 1
    low, high = reserved[before] - ROUTE_TRACK, reserved[after] + ROUTE_TRACK
    return low if desired - low <= high - desired else high


def _ports(edges, nodes):
    """Space arrowheads along each side of a card in neighboring card order."""
    groups = defaultdict(list)
    for index, edge in enumerate(edges):
        source, target = nodes[edge["from"]], nodes[edge["to"]]
        forward = target["x"] > source["x"]
        groups[(edge["from"], forward)].append((target["y"], index, "from"))
        groups[(edge["to"], not forward)].append((source["y"], index, "to"))
    positions = {}
    for (node_id, _), group in groups.items():
        spacing = min(16, 60 / max(1, len(group) - 1))
        y = nodes[node_id]["y"] + NODE_HEIGHT // 2 - (len(group) - 1) * spacing / 2
        for offset, (_, index, role) in enumerate(sorted(group)):
            positions[index, role] = y + offset * spacing
    return positions


def _position_edge(edge, nodes, sy, ty, corridor=None, route_row=None):
    source, target = nodes[edge["from"]], nodes[edge["to"]]
    forward = target["x"] > source["x"]
    if forward:
        sx, tx = source["x"] + NODE_WIDTH, target["x"]
    else:
        sx, tx = source["x"], target["x"] + NODE_WIDTH
    label_x = (sx + tx) // 2
    if corridor is not None:
        label_y = _label_y(int((sy + ty) / 2), corridor)
        insort(corridor, label_y)
        points = [(sx, sy), (sx + 22, sy), (sx + 22, label_y),
                  (tx - 22, label_y), (tx - 22, ty), (tx, ty)]
    else:
        # Skip intermediate columns and route feedback above the cards.
        label_y = route_row
        direction = 1 if forward else -1
        points = [(sx, sy), (sx + 22 * direction, sy), (sx + 22 * direction, route_row),
                  (tx - 22 * direction, route_row), (tx - 22 * direction, ty), (tx, ty)]
    return dict(edge, points=points, x=label_x - LABEL_WIDTH // 2, y=label_y - LABEL_HEIGHT // 2,
                w=LABEL_WIDTH, h=LABEL_HEIGHT, labelX=label_x, labelY=label_y)


def context_layout(mapping):
    """A wider gap between columns accommodates the clickable relationship labels."""
    keys = [node["id"] for node in mapping["nodes"]]
    priority = {key: index for index, key in enumerate(keys)}
    incoming, outgoing = defaultdict(set), defaultdict(set)
    for edge in mapping["edges"]:
        source, target = edge["from"], edge["to"]
        outgoing[source].add(target)
        incoming[target].add(source)
    ranks, _, _ = _layers(keys, incoming, outgoing, priority.__getitem__)
    columns = defaultdict(list)
    for key in keys:
        columns[ranks[key]].append(key)

    height = max(map(len, columns.values())) * (NODE_HEIGHT + ROW_GAP) - ROW_GAP
    nodes = {}
    by_id = {node["id"]: node for node in mapping["nodes"]}
    for column, keys_in_column in columns.items():
        column_height = len(keys_in_column) * (NODE_HEIGHT + ROW_GAP) - ROW_GAP
        for row, key in enumerate(keys_in_column):
            nodes[key] = dict(by_id[key], x=PADDING + column * (NODE_WIDTH + COLUMN_GAP),
                              y=(height - column_height) // 2 + row * (NODE_HEIGHT + ROW_GAP),
                              w=NODE_WIDTH, h=NODE_HEIGHT)

    corridors = defaultdict(list)
    edges = {}
    detours = []
    ports = _ports(mapping["edges"], nodes)
    for index, edge in enumerate(mapping["edges"]):
        source_rank = ranks[edge["from"]]
        sy, ty = ports[index, "from"], ports[index, "to"]
        if ranks[edge["to"]] == source_rank + 1:
            edges[index] = _position_edge(edge, nodes, sy, ty, corridor=corridors[source_rank])
        else:
            detours.append((index, edge, sy, ty))
    route_row = min(0, min((edge["y"] for edge in edges.values()), default=0)) - ROUTE_TRACK
    for index, edge, sy, ty in detours:
        edges[index] = _position_edge(edge, nodes, sy, ty, route_row=route_row)
        route_row -= ROUTE_TRACK
    edges = [edges[index] for index in range(len(edges))]

    min_y = min((edge["y"] for edge in edges), default=0)
    offset = PADDING - min(0, min_y)
    for node in nodes.values():
        node["y"] += offset
    for edge in edges:
        edge["y"] += offset
        edge["labelY"] += offset
        edge["points"] = [(x, y + offset) for x, y in edge["points"]]
    width = max(node["x"] + NODE_WIDTH for node in nodes.values()) + PADDING
    height = max([height + offset, *(edge["y"] + LABEL_HEIGHT for edge in edges)]) + PADDING
    return dict(mapping, width=width, height=height, nodes=[nodes[key] for key in keys], edges=edges)
