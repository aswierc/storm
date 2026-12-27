(() => {
  "use strict";

  const svg = document.getElementById("connections");
  const mode = document.getElementById("connection-mode");
  const {
    links: definitionLinks, localLinks, views, viewLinks, notes: allNotes, definition
  } = window.stormData;
  let links = definitionLinks, flow = new Map(), edgesByCard, pairedEdges;
  const flowOption = mode.querySelector('[value="flow"]');
  const processModeKey = "storm:connections:v1:" + location.pathname + "#process";
  let processMode = "flow";
  let sharedMode = mode.value;
  try {
    const saved = localStorage.getItem(processModeKey);
    if (["flow", "selection", "all", "off"].includes(saved)) processMode = saved;
  } catch {
    // View settings remain available in memory.
  }
  const namespace = "http://www.w3.org/2000/svg";
  function indexLinks(edges) {
    const byCard = new Map(), pairs = new Map();
    for (const edge of edges) {
      for (const id of [edge.from, edge.to]) {
        if (!byCard.has(id)) byCard.set(id, new Set());
        byCard.get(id).add(edge);
      }
      const pair = [edge.from, edge.to].sort().join(" ");
      if (!pairs.has(pair)) pairs.set(pair, []);
      pairs.get(pair).push(edge);
    }
    return [byCard, pairs];
  }

  const [definitionEdges, definitionPairs] = indexLinks(definitionLinks);
  const isKind = (id, kind) => definition(id)?.kind === kind;
  const designBridges = new Set();
  for (const edge of definitionLinks) {
    if (isKind(edge.from, "aggregate") && isKind(edge.to, "aggregate")) designBridges.add(edge);
    if (!isKind(edge.from, "event") || !isKind(edge.to, "policy")) continue;
    const upstream = new Set([...(definitionEdges.get(edge.from) || [])].filter(link =>
      link.to === edge.from && isKind(link.from, "aggregate")).map(link => link.from));
    if (!upstream.size) continue;
    for (const reaction of definitionEdges.get(edge.to) || []) {
      if (reaction.from !== edge.to || !isKind(reaction.to, "command")) continue;
      const downstream = [...(definitionEdges.get(reaction.to) || [])].some(link =>
        link.from === reaction.to && isKind(link.to, "aggregate") && !upstream.has(link.to));
      if (downstream) {
        designBridges.add(edge);
        designBridges.add(reaction);
      }
    }
  }

  let selected = new Set();
  let board;
  let notes;
  let visible;
  let positionsChanged = false;
  let contextFrames = new Map(), frameBounds = [];

  function element(name, attributes) {
    const node = document.createElementNS(namespace, name);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    return node;
  }

  const definitions = element("defs", {});
  function addMarker(id, color, size) {
    const marker = element("marker", {
      id, viewBox: "0 0 10 10", refX: 9, refY: 5,
      markerWidth: size, markerHeight: size, orient: "auto"
    });
    marker.append(element("path", {d: "M0 0 L10 5 0 10 2.5 5 Z", fill: color}));
    definitions.append(marker);
  }
  addMarker("storm-arrow", "#287068", 4.5);
  addMarker("process-arrow", "#287068", 6);
  addMarker("process-arrow-reference", "#596970", 5);
  addMarker("process-arrow-proposed", "#705a85", 6);
  addMarker("process-arrow-disputed", "#a04155", 6);
  const paths = element("g", {});
  const labels = element("g", {});
  svg.replaceChildren(definitions, paths, labels);

  function route(edge, offset, geometry = notes) {
    const from = geometry.get(edge.from), to = geometry.get(edge.to);
    if (edge.from === edge.to) {
      // Draw a loop outside the sticky note for a self-reference.
      const x = from.x + from.halfW, y = from.y;
      const bend = 34 + Math.abs(offset);
      return {
        d: `M${x + 2} ${y - 19} C${x + bend} ${y - 45}, ${x + bend} ${y + 45}, ${x + 4} ${y + 19}`,
        x: x + bend * 0.8, y: y - 10
      };
    }

    const dx = to.x - from.x, dy = to.y - from.y;
    const horizontal = Math.abs(dx) / (from.halfW + to.halfW) >= Math.abs(dy) / (from.halfH + to.halfH);
    // Offset parallel and reciprocal edges so their arrows can be read separately.
    const spacing = Math.max(-28, Math.min(28, offset));
    const direction = horizontal ? Math.sign(dx) : Math.sign(dy);
    const ax = horizontal ? from.x + direction * (from.halfW + 1) : from.x + spacing;
    const bx = horizontal ? to.x - direction * (to.halfW + 2) : to.x + spacing;
    const ay = horizontal ? from.y + spacing : from.y + direction * (from.halfH + 1);
    const by = horizontal ? to.y + spacing : to.y - direction * (to.halfH + 2);
    const reach = direction * (horizontal ? Math.abs(bx - ax) : Math.abs(by - ay)) * 0.48;
    const c1x = horizontal ? ax + reach : ax;
    const c2x = horizontal ? bx - reach : bx;
    const c1y = horizontal ? ay : ay + reach;
    const c2y = horizontal ? by : by - reach;
    return {
      d: `M${ax} ${ay} C${c1x} ${c1y}, ${c2x} ${c2y}, ${bx} ${by}`,
      x: (ax + bx) / 2, y: (ay + by) / 2 - 5,
      curve: [[ax, ay], [c1x, c1y], [c2x, c2y], [bx, by]]
    };
  }

  function noteBounds(id) {
    const {x, y, halfW, halfH} = notes.get(id);
    return {id, left: x - halfW, right: x + halfW, top: y - halfH, bottom: y + halfH};
  }

  function segmentBoundsCrossNote(a, b, bounds) {
    const left = Math.min(a[0], b[0]), right = Math.max(a[0], b[0]);
    const top = Math.min(a[1], b[1]), bottom = Math.max(a[1], b[1]);
    return bounds.some(note =>
      left < note.right && right > note.left && top < note.bottom && bottom > note.top
    );
  }

  function curveCrossesNote(edge, curve, bounds) {
    const [a, b, c, d] = curve;
    // The control points define a bounding box around the curve. Inspect only nearby notes.
    const candidates = bounds.filter(note => note.id !== edge.from && note.id !== edge.to &&
      Math.min(a[0], d[0]) < note.right && Math.max(a[0], d[0]) > note.left &&
      Math.min(a[1], d[1]) < note.bottom && Math.max(a[1], d[1]) > note.top);
    if (!candidates.length) return false;
    const steps = Math.ceil(Math.hypot(d[0] - a[0], d[1] - a[1]) / 14);
    let last = a;
    for (let i = 1; i <= steps; i++) {
      const t = i / steps, u = 1 - t;
      const point = [0, 1].map(axis =>
        u ** 3 * a[axis] + 3 * u ** 2 * t * b[axis] + 3 * u * t ** 2 * c[axis] + t ** 3 * d[axis]);
      if (segmentBoundsCrossNote(last, point, candidates)) return true;
      last = point;
    }
    return false;
  }

  function ports(note, spacing, end) {
    const gap = end ? 2 : 1;
    const stem = end ? 8 : 5;
    const {x, y, halfW, halfH} = note;
    return [
      [[x + spacing, y - halfH - gap], [x + spacing, y - halfH - stem]],
      [[x + spacing, y + halfH + gap], [x + spacing, y + halfH + stem]],
      [[x - halfW - gap, y + spacing], [x - halfW - stem, y + spacing]],
      [[x + halfW + gap, y + spacing], [x + halfW + stem, y + spacing]]
    ];
  }

  function channels(axis, from, to, bounds, taken) {
    const middle = (from[axis] + to[axis]) / 2;
    const near = axis === 0 ? ["left", "right"] : ["top", "bottom"];
    const offsets = [5, 7];
    const candidates = new Set([middle]);
    for (const note of bounds) {
      for (const delta of offsets) {
        candidates.add(note[near[0]] - delta);
        candidates.add(note[near[1]] + delta);
      }
    }
    const distance = value => Math.abs(value - middle);
    const closest = [...candidates].sort((a, b) => distance(a) - distance(b)).slice(0, 10);
    // Always include gutters by the endpoints even when the middle of the route is dense.
    const endGutters = [from[axis], to[axis]];
    const nearbyTaken = taken.filter(segment => segment[0][axis] === segment[1][axis] &&
      Math.abs(segment[0][axis] - middle) < 14).map(segment => segment[0][axis] + 4);
    return new Set([...closest, ...endGutters, ...nearbyTaken]);
  }

  function overlap(a, b, taken) {
    const along = a[1] === b[1] ? 0 : 1, across = 1 - along;
    let cost = 0;
    for (const [c, d] of taken) {
      if (c[across] !== d[across] || Math.abs(c[across] - a[across]) > 2) continue;
      const shared = Math.min(Math.max(a[along], b[along]), Math.max(c[along], d[along])) -
        Math.max(Math.min(a[along], b[along]), Math.min(c[along], d[along]));
      if (shared > 0) cost += shared * 0.6;
    }
    return cost;
  }

  function designCollisionCheck(bounds) {
    const horizontal = new Map(), vertical = new Map();
    return (a, b) => {
      const alongX = a[1] === b[1];
      const coordinate = alongX ? a[1] : a[0];
      const cache = alongX ? horizontal : vertical;
      if (!cache.has(coordinate)) {
        const boxes = alongX
          ? bounds.filter(box => box.top < coordinate && box.bottom > coordinate)
          : bounds.filter(box => box.left < coordinate && box.right > coordinate);
        cache.set(coordinate, boxes);
      }
      return segmentBoundsCrossNote(a, b, cache.get(coordinate));
    };
  }

  function routeViaGutter(edge, offset, bounds, taken, geometry = notes, designCollision) {
    const from = geometry.get(edge.from), to = geometry.get(edge.to);
    const limit = 48;
    const nearby = bounds.filter(note =>
      note.left < Math.max(from.x + from.halfW, to.x + to.halfW) + limit &&
      note.right > Math.min(from.x - from.halfW, to.x - to.halfW) - limit &&
      note.top < Math.max(from.y + from.halfH, to.y + to.halfH) + limit &&
      note.bottom > Math.min(from.y - from.halfH, to.y - to.halfH) - limit);
    const side = from.y < to.y || (from.y === to.y && from.x < to.x) ? -1 : 1;
    const spacing = designCollision ? Math.max(-27, Math.min(27, offset))
      : Math.max(-36, Math.min(36, offset + 14 * side));
    const starts = ports(from, spacing, false), ends = ports(to, spacing, true);
    let best;
    let lowestCost = Infinity;

    for (const [a, start] of starts) {
      for (const [b, end] of ends) {
        for (const axis of [0, 1]) {
          const across = (point, channel) => axis === 0 ? [channel, point[1]] : [point[0], channel];
          const gutters = channels(axis, start, end, nearby, taken);
          for (const channel of gutters) {
            const points = [a, start, across(start, channel), across(end, channel), end, b];
            const segments = [];
            // Prefer the facing sides of cards that read from left to right.
            let cost = designCollision && to.x > from.x ? (a[0] <= from.x ? 26 : 0) +
              (b[0] >= to.x ? 26 : 0) : 0;
            for (let i = 1; i < points.length; i++) {
              const first = points[i - 1], second = points[i];
              const length = Math.abs(first[0] - second[0]) + Math.abs(first[1] - second[1]);
              if (length === 0) continue;
              if (designCollision ? designCollision(first, second) : segmentBoundsCrossNote(first, second, nearby)) {
                cost = Infinity;
                break;
              }
              cost += length + overlap(first, second, taken) + 10;
              if (cost >= lowestCost) break;
              segments.push([first, second]);
            }
            if (cost < lowestCost) {
              lowestCost = cost;
              best = {d: "M" + points.map(point => point.join(" ")).join(" L"), segments};
            }
          }
        }
      }
    }
    if (!best) return null;
    return recordRoute(best, taken);
  }

  function recordRoute(best, taken) {
    taken.push(...best.segments);
    best.labelPoints = best.segments.filter(([a, b]) => a[1] === b[1] && Math.abs(a[0] - b[0]) >= 36)
      .sort(([a, b], [c, d]) => Math.abs(d[0] - c[0]) - Math.abs(b[0] - a[0]))
      .flatMap(([a, b]) => [0.5, 0.3, 0.7].map(fraction => ({
        x: a[0] + (b[0] - a[0]) * fraction, y: a[1] - 5,
        width: Math.abs(a[0] - b[0])
      })));
    return best;
  }

  function processRoute(edge, offset, bounds, taken, crosses, trunks) {
    if (edge.from === edge.to) return designLoop(edge.from, offset, crosses, taken);
    const from = notes.get(edge.from), to = notes.get(edge.to);
    const spacing = Math.max(-27, Math.min(27, offset));
    const start = ports(from, spacing, false), end = ports(to, spacing, true);
    const leftToRight = start[3][1][0] <= end[2][1][0];
    const rightToLeft = start[2][1][0] >= end[3][1][0];
    const topToBottom = start[1][1][1] <= end[0][1][1];
    const bottomToTop = start[0][1][1] >= end[1][1][1];
    const candidates = [];
    if (leftToRight) candidates.push([3, 2, 0]);
    else if (rightToLeft) candidates.push([2, 3, 0]);
    if (topToBottom) candidates.push([1, 0, 1]);
    else if (bottomToTop) candidates.push([0, 1, 1]);

    // Try the space between the facing sides first. Branches can share the
    // first segment and then turn toward destinations above or below it.
    for (const [source, target, axis] of candidates) {
      const [a, aStem] = start[source], [b, bStem] = end[target];
      const crossAxis = 1 - axis;
      const center = (aStem[axis] + bStem[axis]) / 2;
      const low = Math.min(aStem[axis], bStem[axis]), high = Math.max(aStem[axis], bStem[axis]);
      const top = Math.min(a[crossAxis], b[crossAxis]), bottom = Math.max(a[crossAxis], b[crossAxis]);
      const straight = top === bottom;
      const offsets = straight ? [0] : [0, -8, 8, -16, 16, -24, 24];
      for (const delta of offsets) {
        const channel = center + delta;
        if (channel < low || channel > high) continue;
        if (!straight && trunks.some(trunk => trunk.axis === axis && Math.abs(trunk.channel - channel) < 6
          && trunk.top < bottom && top < trunk.bottom && trunk.from !== edge.from && trunk.to !== edge.to)) continue;
        const corners = axis === 0 ? [[channel, a[1]], [channel, b[1]]] : [[a[0], channel], [b[0], channel]];
        const points = straight ? [a, b] : [a, ...corners, b];
        const segments = points.slice(1).map((next, index) => [points[index], next]);
        if (segments.some(([first, last]) => crosses(first, last))) continue;
        if (!straight) trunks.push({axis, channel, top, bottom, from: edge.from, to: edge.to});
        return recordRoute({d: "M" + points.map(point => point.join(" ")).join(" L"), segments}, taken);
      }
    }

    return routeViaGutter(edge, offset, bounds, taken, notes, crosses) ||
      routeOnGrid(edge, offset, bounds, taken, crosses);
  }

  function designLoop(id, offset, crosses, taken) {
    const card = notes.get(id);
    const spread = Math.max(12, Math.min(20, card.halfW / 2, card.halfH / 2));
    const spacing = Math.max(-12, Math.min(12, offset));
    for (const gap of [18, 12, 8]) {
      for (const [axis, direction] of [[0, 1], [1, 1], [0, -1], [1, -1]]) {
        const face = axis === 0 ? card.x + direction * card.halfW : card.y + direction * card.halfH;
        const center = (axis === 0 ? card.y : card.x) + spacing;
        const point = (main, cross) => axis === 0 ? [main, cross] : [cross, main];
        const outer = face + gap * direction;
        const points = [point(face + direction, center - spread), point(outer, center - spread),
          point(outer, center + spread), point(face + 2 * direction, center + spread)];
        const segments = points.slice(1).map((next, index) => [points[index], next]);
        if (segments.some(([a, b]) => crosses(a, b))) continue;
        return recordRoute({d: "M" + points.map(p => p.join(" ")).join(" L"), segments}, taken);
      }
    }
    return null;
  }

  // Fall back to a Manhattan search over the card-edge coordinates. The local
  // gutter search handles ordinary links. This grid handles cases that need
  // more bends, including links back across several aggregate columns.
  function routeOnGrid(edge, offset, bounds, taken, crosses) {
    const from = notes.get(edge.from), to = notes.get(edge.to);
    const spacing = Math.max(-27, Math.min(27, offset));
    const starts = ports(from, spacing, false), ends = ports(to, spacing, true);
    const xs = new Set(), ys = new Set();
    function addPoint([x, y]) {
      xs.add(x);
      ys.add(y);
    }
    for (const box of bounds) {
      addPoint([box.left - 4, box.top - 4]);
      addPoint([box.right + 4, box.bottom + 4]);
    }
    for (const [, stem] of [...starts, ...ends]) addPoint(stem);
    const x = [...xs].sort((a, b) => a - b), y = [...ys].sort((a, b) => a - b);
    const width = x.length;
    const keyOf = ([px, py]) => x.indexOf(px) + width * y.indexOf(py);
    const pointOf = key => [x[key % width], y[Math.floor(key / width)]];
    const targets = new Map(ends.filter(([a, b]) => !crosses(a, b))
      .map(([b, stem]) => [keyOf(stem), b]));
    const targetsCoordinates = [...targets.keys()].map(pointOf);
    if (!targets.size) return null;
    const cost = new Map(), routeFrom = new Map(), roots = new Map(), queue = new Map();
    function distance(a, b) {
      return Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]);
    }
    function visit(key, value, previous) {
      if (value >= (cost.get(key) ?? Infinity)) return;
      cost.set(key, value);
      routeFrom.set(key, previous);
      const point = pointOf(key);
      queue.set(key, value + Math.min(...targetsCoordinates.map(target => distance(point, target))));
    }
    for (const [a, stem] of starts) {
      if (crosses(a, stem)) continue;
      const key = keyOf(stem);
      roots.set(key, a);
      visit(key, distance(a, stem), null);
    }

    // Stop searching an unusually dense graph after a bounded amount of work.
    for (let visited = 0; queue.size && visited < 3000; visited++) {
      let key, best = Infinity;
      for (const [candidate, estimate] of queue) {
        if (estimate < best) {
          key = candidate;
          best = estimate;
        }
      }
      queue.delete(key);
      if (targets.has(key)) {
        const points = [targets.get(key), pointOf(key)];
        let previous = routeFrom.get(key);
        while (previous !== null) {
          key = previous;
          points.push(pointOf(key));
          previous = routeFrom.get(key);
        }
        points.push(roots.get(key));
        points.reverse();
        const segments = points.slice(1).map((point, index) => [points[index], point]);
        return recordRoute({d: "M" + points.map(point => point.join(" ")).join(" L"), segments}, taken);
      }
      const col = key % width, row = Math.floor(key / width), here = pointOf(key);
      const neighbors = [
        col > 0 ? key - 1 : null, col < width - 1 ? key + 1 : null,
        row > 0 ? key - width : null, row < y.length - 1 ? key + width : null,
      ];
      for (const next of neighbors) {
        if (next === null) continue;
        const there = pointOf(next);
        if (!crosses(here, there)) {
          visit(next, cost.get(key) + distance(here, there) + overlap(here, there, taken), key);
        }
      }
    }
    return null;
  }

  function roomForLabel(edge, path, bounds) {
    const halfWidth = Math.max(12, edge.label.length * 3) + 4;
    return !bounds.some(box =>
      path.x + halfWidth > box.left && path.x - halfWidth < box.right &&
      path.y + 4 > box.top && path.y - 14 < box.bottom
    );
  }

  function processLabelPoints(path) {
    const points = path.labelPoints || [];
    const last = path.segments.at(-1), previous = path.segments.at(-2);
    if (!last) return points;
    const [start, end] = last;
    if (previous && start[1] === end[1] && previous[0][0] === previous[1][0]) {
      // Put the condition on the destination side of the final turn, on
      // the side of the horizontal line which is clear of the vertical stem.
      const descends = previous[0][1] < start[1];
      return [{x: end[0], y: end[1] + (descends ? 16 : -7),
        align: Math.sign(start[0] - end[0])}, ...points];
    }
    if (path.segments.length === 1 && start[0] === end[0]) {
      return [{x: start[0], y: (start[1] + end[1]) / 2 + 3, align: 1}, ...points];
    }
    return points;
  }

  function placeLabels(pending, bounds, fitSegment = false) {
    // All labels start at the origin. Read their SVG boxes before writing positions.
    const measured = pending.map(({label, points}) => ({label, points, box: label.getBBox()}));
    const occupied = [...bounds];
    for (const {label, points, box} of measured) {
      const roomAt = ({x, y}) => ({
        left: x + box.x - 4,
        right: x + box.x + box.width + 4,
        top: y + box.y - 2,
        bottom: y + box.y + box.height + 2
      });
      const position = points.map(point => point.align
        ? {...point, x: point.x + point.align * (box.width / 2 + 7)} : point).find(point => {
        if (fitSegment && point.width !== undefined && box.width > point.width + 28) return false;
        const area = roomAt(point);
        return !occupied.some(other => area.left < other.right && area.right > other.left &&
          area.top < other.bottom && area.bottom > other.top);
      });
      if (!position) {
        label.remove();
        continue;
      }
      label.setAttribute("x", position.x);
      label.setAttribute("y", position.y);
      occupied.push(roomAt(position));
    }
  }

  function render() {
    const active = mode.value;
    const design = board === "design";
    const process = board === "process";
    const routed = design || process;
    const showDesignBridges = design && active === "selection" && !selected.size;
    const showMapLinks = board === "context" && active === "selection" && !selected.size;
    const edges = active === "all" ? links : showMapLinks
      ? links.filter(edge => edge.from !== edge.to && contextFrames.has(edge.from) && contextFrames.has(edge.to))
      : showDesignBridges ? designBridges
      : process && active === "flow" ? flow.keys()
      : active === "selection" ? new Set([...selected].flatMap(id => [...(edgesByCard.get(id) || [])])) : [];
    const pathGroup = document.createDocumentFragment(), labelGroup = document.createDocumentFragment();
    const pending = [];
    const drawSelection = active === "selection" && !showMapLinks;
    const bounds = showMapLinks ? frameBounds : routed || drawSelection ? [...visible].map(noteBounds) : [];
    const geometry = showMapLinks ? contextFrames : notes;
    const routingBounds = process ? bounds.map(box => ({
      ...box, left: box.left - .75, right: box.right + .75,
      top: box.top - .75, bottom: box.bottom + .75
    })) : bounds;
    const crosses = routed ? designCollisionCheck(routingBounds) : null;
    const taken = [], trunks = [];
    for (const edge of edges) {
      if (!visible.has(edge.from) || !visible.has(edge.to)) continue;
      const parallel = pairedEdges.get([edge.from, edge.to].sort().join(" "));
      const offset = (parallel.indexOf(edge) - (parallel.length - 1) / 2) * 13;
      let path;
      if (process) {
        path = processRoute(edge, offset, bounds, taken, crosses, trunks);
        if (!path) continue;
      } else if (design) {
        path = edge.from === edge.to ? designLoop(edge.from, offset, crosses, taken)
          : routeViaGutter(edge, offset, bounds, taken, geometry, crosses) ||
            routeOnGrid(edge, offset, bounds, taken, crosses);
        if (!path) continue;
      } else {
        const direct = route(edge, offset, geometry);
        const needsDetour = direct.curve && curveCrossesNote(edge, direct.curve, bounds);
        const detour = needsDetour ? routeViaGutter(edge, offset, bounds, taken, geometry) : null;
        if (showMapLinks && needsDetour && !detour) continue;
        path = detour || direct;
      }
      const processType = flow.get(edge);
      const processStyle = processType === "reference" || processType === "precedes" ? "reference"
        : edge.status === "disputed" ? "disputed" : edge.status !== "confirmed" ? "proposed" : "";
      const arrow = !process ? "storm-arrow" : "process-arrow" + (processStyle ? "-" + processStyle : "");
      const stroke = element("path", {
        d: path.d, class: "connection" + (edge.status === "confirmed" ? "" : " connection-unconfirmed"),
        "marker-end": `url(#${arrow})`
      });
      if (routed) {
        stroke.dataset.from = edge.from;
        stroke.dataset.to = edge.to;
      }
      if (process) {
        stroke.dataset.flowKind = processType || "other";
        stroke.dataset.status = edge.status;
        if (processStyle) stroke.classList.add("process-connection-" + processStyle);
      }
      pathGroup.append(stroke);
      // The inspector keeps labels available regardless of zoom or intervening notes.
      if (active === "all" && !routed) continue;
      const title = element("title", {});
      title.textContent = edge.label;
      stroke.style.pointerEvents = "stroke";
      stroke.append(title);
      if (active === "all") continue;
      const points = process ? processLabelPoints(path) : path.labelPoints || [path];
      if (!points.length) continue;
      const position = routed ? {x: 0, y: 0} : points.find(point => roomForLabel(edge, point, bounds));
      if (!position) continue;
      const label = element("text", {x: position.x, y: position.y, class: "connection-label", "text-anchor": "middle"});
      label.textContent = edge.label;
      if (process) {
        label.dataset.from = edge.from;
        label.dataset.to = edge.to;
      }
      labelGroup.append(label);
      if (routed) pending.push({label, points});
    }
    paths.replaceChildren(pathGroup);
    labels.replaceChildren(labelGroup);
    if (pending.length) placeLabels(pending, bounds, process);
    if (process) highlightProcessSelection();
  }

  function highlightProcessSelection() {
    for (const node of [...paths.children, ...labels.children]) {
      node.classList.toggle("connection-muted", selected.size > 0 &&
        !selected.has(node.dataset.from) && !selected.has(node.dataset.to));
    }
  }

  function readFrames() {
    contextFrames = new Map();
    frameBounds = [];
    if (board !== "context") return;
    frameBounds = [...document.querySelectorAll(".stage-frame")].map(frame => {
      const px = property => parseFloat(frame.style[property]);
      const left = px("left"), top = px("top");
      return {left, top, right: left + px("width"), bottom: top + px("height")};
    });
    for (const [id, {x, y}] of notes) {
      if (allNotes.get(id).dataset.kind !== "context") continue;
      const bounds = frameBounds.find(box => x > box.left && x < box.right && y > box.top && y < box.bottom);
      if (!bounds) continue;
      const {left, top, right, bottom} = bounds;
      bounds.id = id;
      contextFrames.set(id, {
        x: (left + right) / 2, y: (top + bottom) / 2,
        halfW: (right - left) / 2, halfH: (bottom - top) / 2
      });
    }
  }

  function setBoard(key, ids, classifications = views[key].flow, local = false) {
    if (board !== "process") sharedMode = mode.value;
    board = key;
    flowOption.hidden = flowOption.disabled = key !== "process";
    mode.value = key === "process" ? processMode : sharedMode;
    const source = local ? localLinks : viewLinks?.[key] || definitionLinks;
    const membership = new Set(ids);
    flow = new Map(Object.entries(classifications || {}).flatMap(([index, type]) => {
      const edge = source[index];
      return edge && membership.has(edge.from) && membership.has(edge.to) ? [[edge, type]] : [];
    }));
    if (source === definitionLinks) {
      links = definitionLinks;
      edgesByCard = definitionEdges;
      pairedEdges = definitionPairs;
    } else {
      links = source.filter(edge => membership.has(edge.from) && membership.has(edge.to));
      [edgesByCard, pairedEdges] = indexLinks(links);
    }
    notes = new Map();
    for (const id of membership) {
      const node = allNotes.get(id);
      if (node) {
        const halfW = (parseFloat(node.style.width) || node.offsetWidth) / 2;
        const halfH = (parseFloat(node.style.height) || node.offsetHeight) / 2;
        notes.set(id, {
          x: Number(node.dataset.x) + halfW,
          y: Number(node.dataset.y) + halfH,
          halfW, halfH
        });
      }
    }
    readFrames();
    selected = new Set();
    visible = key === "process" ? new Set() : new Set(notes.keys());
    positionsChanged = true;
    render();
  }

  mode.addEventListener("change", () => {
    if (board === "process") {
      processMode = mode.value;
      try {
        localStorage.setItem(processModeKey, processMode);
      } catch {
        // View settings remain available in memory.
      }
    }
    render();
  });
  window.stormConnections = {
    setBoard,
    setSelection(ids) {
      selected = new Set(ids);
      if (board === "process" && mode.value !== "selection") highlightProcessSelection();
      else render();
    },
    setVisible(ids) {
      const next = new Set([...ids].filter(id => notes.has(id)));
      if (board === "process" && !positionsChanged && visible.size === next.size &&
        [...next].every(id => visible.has(id))) return;
      positionsChanged = false;
      visible = next;
      render();
    },
    updatePositions(ids) {
      for (const id of ids) {
        const note = notes.get(id);
        if (note) note.x = Number(allNotes.get(id).dataset.x) + note.halfW;
      }
      positionsChanged = true;
    }
  };
  setBoard("overview", allNotes.keys());
})();
