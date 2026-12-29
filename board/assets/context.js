(() => {
  const {contextMap, definitions, scenarios, occurrences, scenarioOccurrences, statuses,
    definition, exampleText} = window.stormData;
  const get = id => document.getElementById(id);
  const navigation = get("context-navigation");
  const mapButton = get("show-context-map");
  const cardsButton = get("show-context-cards");
  const scopeControl = get("context-map-scenario-control");
  const picker = get("context-map-scenario");
  const map = get("context-map");
  const topbar = navigation.closest(".topbar");
  const available = !!contextMap?.nodes.length;
  const defaultScope = {scenarioId: "", nodeId: "", from: "", to: ""};
  const comparedTerms = new Set(contextMap?.terms.flat());
  let scope = {...defaultScope};
  const nodeById = new Map((contextMap?.nodes || []).map(node => [node.id, node]));
  const edgeByPair = new Map((contextMap?.edges || []).map(edge => [pair(edge.from, edge.to), edge]));
  const viewport = get("context-map-viewport");
  const scaler = get("context-map-scaler");
  const graph = get("context-map-graph");
  let scale = 1;
  let followFit = true;
  let drag = null;

  function pair(from, to) {
    return from + "/" + to;
  }

  function fragment(next = scope) {
    if (!next.scenarioId && !next.nodeId && !next.from) return "#context";
    const route = ["#context/map"];
    if (next.scenarioId) route.push("scenario-" + next.scenarioId);
    if (next.nodeId) route.push("node-" + next.nodeId);
    if (next.from) route.push("from-" + next.from, "to-" + next.to);
    return route.join("/");
  }

  function resolve(hash) {
    if (!available) return null;
    const match = /^#context(?:\/map(?:\/scenario-([\w-]+))?(?:\/node-([\w-]+)|\/from-([\w-]+)\/to-([\w-]+))?)?$/.exec(hash);
    if (!match) return null;
    const [, scenarioId, nodeId, from, to] = match;
    return {
      scenarioId: scenarios.has(scenarioId) ? scenarioId : "",
      nodeId: nodeById.has(nodeId) ? nodeId : "",
      from: edgeByPair.has(pair(from, to)) ? from : "",
      to: edgeByPair.has(pair(from, to)) ? to : "",
    };
  }

  function element(tag, text = "", className) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function link(label, location) {
    const node = element("a", label);
    node.href = location;
    return node;
  }

  function badge(text) {
    return element("code", text, "context-map-id");
  }

  function statusBadge(status) {
    return element("span", statuses[status], "status " + status);
  }

  function cardLink(id, view = "context", label) {
    const card = definition(id);
    return link(label || card.id + " · " + card.text, window.stormViews.fragment(view, id));
  }

  function position(node, bounds) {
    Object.assign(node.style, {
      left: bounds.x + "px", top: bounds.y + "px",
      width: bounds.w + "px", height: bounds.h + "px",
    });
  }

  function change(next) {
    const hash = fragment(next);
    if (location.hash === hash) return;
    location.hash = hash;
  }

  function crossings(edge) {
    return scope.scenarioId ? edge.crossings.filter(item => item.scenarioId === scope.scenarioId) : edge.crossings;
  }

  function recordsLabel(edge) {
    if (!edge.links.length) return "Scenario crossing";
    if (edge.links.length === 1) return statuses[edge.links[0].status];
    return edge.links.length + " recorded links";
  }

  function edgeLabel(edge) {
    return edge.links[0]?.label || edge.crossings[0]?.label || "Context handoff";
  }

  const svgNamespace = "http://www.w3.org/2000/svg";
  function svg(tag, attributes = {}) {
    const node = document.createElementNS(svgNamespace, tag);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    return node;
  }

  function buildWires() {
    const wires = svg("svg", {class: "context-map-wires", "aria-hidden": "true",
      viewBox: `0 0 ${contextMap.width} ${contextMap.height}`});
    return [wires, contextMap.edges.map(edge => {
      const confirmed = edge.links.some(item => item.status === "confirmed");
      const mode = !edge.links.length ? "observed" : confirmed ? "confirmed" : "unconfirmed";
      const tip = edge.points.at(-1);
      const before = edge.points.at(-2);
      const length = Math.hypot(tip[0] - before[0], tip[1] - before[1]) || 1;
      const dx = (tip[0] - before[0]) / length;
      const dy = (tip[1] - before[1]) / length;
      const base = [tip[0] - dx * 10, tip[1] - dy * 10];
      const arrow = svg("polygon", {
        points: [tip, [base[0] + dy * 4, base[1] - dx * 4], [base[0] - dy * 4, base[1] + dx * 4]]
          .map(point => point.join(",")).join(" "),
      });
      const wire = svg("g", {class: "context-map-wire " + mode});
      const points = edge.points.map(point => point.join(",")).join(" ");
      const hit = svg("polyline", {points, class: "context-map-wire-hit"});
      hit.addEventListener("click", () => change({...scope, nodeId: "", from: edge.from, to: edge.to}));
      wire.append(svg("polyline", {points}), arrow, hit);
      wires.append(wire);
      return wire;
    })];
  }

  function mountGraph() {
    const [wires, wireGroups] = buildWires();
    graph.append(wires);
    const nodes = contextMap.nodes.map(data => {
      const card = definitions.get(data.id);
      const button = element("button", "", "context-map-node");
      button.type = "button";
      button.dataset.contextId = data.id;
      button.dataset.state = card.status;
      const meta = element("span", "", "context-map-meta");
      meta.append(badge(data.id), statusBadge(card.status));
      button.append(meta, element("strong", card.text));
      if (card.definition) button.append(element("small", card.definition));
      button.title = [card.text, card.definition].filter(Boolean).join(" · ");
      button.addEventListener("click", () => change({...scope, nodeId: data.id, from: "", to: ""}));
      position(button, data);
      graph.append(button);
      return button;
    });
    const edges = contextMap.edges.map((data, index) => {
      const button = element("button", "", "context-map-edge");
      button.type = "button";
      Object.assign(button.dataset, {from: data.from, to: data.to});
      const caption = element("strong", edgeLabel(data));
      const info = element("small");
      button.append(caption, info);
      position(button, data);
      button.addEventListener("click", () => change({...scope, nodeId: "", from: data.from, to: data.to}));
      graph.append(button);
      return {button, wire: wireGroups[index], caption, info};
    });
    graph.style.width = contextMap.width + "px";
    graph.style.height = contextMap.height + "px";
    return {nodes, edges};
  }

  function section(container, title) {
    const block = element("section", "", "context-map-detail-section");
    block.append(element("h3", title));
    container.append(block);
    return block;
  }

  function cardsSection(container, ids, title, view = "context") {
    if (!ids.length) return;
    const list = element("ul", "", "context-map-records");
    for (const id of ids) {
      const card = definitions.get(id);
      const item = element("li");
      item.append(cardLink(id, view), statusBadge(card.status));
      if (card.definition || card.note) item.append(element("p", card.definition || card.note));
      list.append(item);
    }
    section(container, title).append(list);
  }

  function renderTerms(container, contextIds) {
    const visible = contextMap.terms.filter(ids => {
      const owners = new Set(ids.map(id => definitions.get(id).contextId).filter(id => contextIds.includes(id)));
      return contextIds.length < 2 ? owners.size === 1 : owners.size > 1;
    });
    if (!visible.length) return;
    const glossary = section(container, "Terminology across contexts");
    for (const ids of visible) {
      const details = element("details", "", "context-map-terms");
      details.open = visible.length < 3;
      details.append(element("summary", definitions.get(ids[0]).text));
      for (const id of ids) {
        const card = definitions.get(id);
        const description = definitions.get(card.contextId)?.text + " · " + (card.definition || card.note || "Definition pending");
        details.append(element("p", description), cardLink(id, "context", "View " + id + " ↗"));
      }
      glossary.append(details);
    }
  }

  function renderEvidence(container, edge) {
    const evidence = crossings(edge);
    if (!edge.crossings.length && !scope.scenarioId) return;
    const block = section(container, "Scenario evidence");
    if (!evidence.length) {
      block.append(element("p", "No crossing is recorded for this handoff in the selected scenario."));
      return;
    }
    const byScenario = new Map();
    for (const crossing of evidence) {
      if (!byScenario.has(crossing.scenarioId)) byScenario.set(crossing.scenarioId, []);
      byScenario.get(crossing.scenarioId).push(crossing);
    }
    for (const [id, items] of byScenario) {
      const scenario = scenarios.get(id);
      const example = element("div", "", "context-map-evidence");
      example.append(link(scenario.id + " · " + scenario.name, "#process/scenario-" + id));
      for (const crossing of items) {
        const flow = element("div", "", "context-map-example-flow");
        flow.append(element("p", crossing.label), statusBadge(crossing.status));
        const trail = element("p");
        for (const [index, endpoint] of [crossing.from, crossing.to].entries()) {
          if (index) trail.append(" → ");
          trail.append(cardLink(endpoint, "process", definition(endpoint).text + " ↗"));
        }
        flow.append(trail);
        for (const endpoint of [crossing.from, crossing.to]) {
          const values = exampleText(occurrences.get(endpoint)?.example);
          if (values.length) {
            flow.append(element("small", definition(endpoint).id + " · " +
              values.map(([label, value]) => label + " " + value).join(" · ")));
          }
        }
        example.append(flow);
      }
      block.append(example);
    }
  }

  function renderRelated(container, ids) {
    cardsSection(container, ids.filter(id => definitions.get(id)?.kind === "decision"), "Decisions");
    cardsSection(container, ids.filter(id => definitions.get(id)?.kind === "hotspot"), "Hot Spots");
  }

  function renderEdge(container, edge) {
    const [source, target] = [edge.from, edge.to].map(id => definitions.get(id));
    const direction = element("p", "", "context-map-direction");
    direction.append(link(source.text, fragment({...scope, nodeId: source.id, from: "", to: ""})),
      " → ", link(target.text, fragment({...scope, nodeId: target.id, from: "", to: ""})));
    container.append(direction);
    if (edge.links.length) {
      const facts = section(container, "Recorded links");
      for (const fact of edge.links) {
        const row = element("div", "", "context-map-fact");
        row.append(element("p", fact.label), statusBadge(fact.status));
        facts.append(row);
      }
    } else {
      container.append(element("p", "The model records a scenario crossing for this pair."));
    }
    renderEvidence(container, edge);
    renderRelated(container, edge.related);
    renderTerms(container, [source.id, target.id]);
  }

  function renderNode(container, node) {
    const card = definitions.get(node.id);
    container.append(statusBadge(card.status));
    if (card.definition || card.note) {
      section(container, "Responsibility").append(element("p", card.definition || card.note));
    }
    if (card.source) container.append(element("p", card.source, "context-map-source"));
    container.append(cardLink(card.id, "context", "View context card ↗"));
    const neighbors = contextMap.edges.filter(edge => edge.from === node.id || edge.to === node.id);
    if (neighbors.length) {
      const list = element("ul", "", "context-map-records");
      for (const edge of neighbors) {
        const source = definitions.get(edge.from);
        const target = definitions.get(edge.to);
        const item = element("li");
        item.append(link(source.text + " → " + target.text,
          fragment({...scope, from: source.id, to: target.id, nodeId: ""})), element("p", edgeLabel(edge)));
        list.append(item);
      }
      section(container, "Handoffs").append(list);
    }
    renderRelated(container, node.related);
    cardsSection(container, node.members.filter(id => ["aggregate", "invariant"].includes(definitions.get(id)?.kind)),
      "Design", "design");
    cardsSection(container, node.members.filter(id => definitions.get(id)?.kind === "term" && !comparedTerms.has(id)),
      "Local terms");
    renderTerms(container, [node.id]);
  }

  function renderInspector() {
    const container = get("context-map-detail");
    const title = get("context-map-detail-title");
    const node = nodeById.get(scope.nodeId);
    const edge = edgeByPair.get(pair(scope.from, scope.to));
    container.replaceChildren();
    title.replaceChildren();
    get("context-map-close").hidden = !node && !edge;
    if (node) {
      const card = definitions.get(node.id);
      title.append(badge(node.id), element("span", card.text));
      renderNode(container, node);
    } else if (edge) {
      title.append(badge(edge.from + " → " + edge.to), element("span", "Handoff"));
      renderEdge(container, edge);
    } else {
      title.textContent = "Explore the map";
      container.append(element("p", "Select a context for its responsibilities. Select a handoff for recorded links and scenario evidence."));
      renderTerms(container, contextMap.nodes.map(item => item.id));
    }
    container.scrollTop = 0;
  }

  const mounted = available ? mountGraph() : null;

  function updateGraph() {
    let count = 0;
    const activeNodes = new Set((scenarioOccurrences.get(scope.scenarioId) || []).map(occurrence => {
      const card = definition(occurrence.id);
      return card.contextId ?? (card.kind === "context" ? card.id : null);
    }));
    contextMap.edges.forEach((edge, index) => {
      const {button, wire, caption, info} = mounted.edges[index];
      const local = crossings(edge);
      const outside = Boolean(scope.scenarioId && !local.length);
      const selected = edge.from === scope.from && edge.to === scope.to;
      if (!outside) {
        count++;
        activeNodes.add(edge.from);
        activeNodes.add(edge.to);
      }
      button.setAttribute("aria-pressed", String(selected));
      button.classList.toggle("is-outside-scenario", outside);
      wire.classList.toggle("is-outside-scenario", outside);
      wire.classList.toggle("is-selected", selected);
      const label = !edge.links.length && local.length ? local[0].label : edgeLabel(edge);
      caption.textContent = label;
      info.textContent = outside ? "Outside this scenario" : recordsLabel(edge);
      button.title = label;
      button.setAttribute("aria-label", [definitions.get(edge.from).text + " → " + definitions.get(edge.to).text,
        label, info.textContent].join(" · "));
    });
    contextMap.nodes.forEach((node, index) => {
      const button = mounted.nodes[index];
      button.setAttribute("aria-pressed", String(node.id === scope.nodeId));
      button.classList.toggle("is-outside-scenario", Boolean(scope.scenarioId && !activeNodes.has(node.id)));
    });
    get("context-map-count").textContent = count + (count === 1 ? " handoff" : " handoffs") + " in scope";
  }

  function setScope(next) {
    scope = next;
    picker.value = next.scenarioId;
    updateGraph();
    renderInspector();
  }

  function applyZoom(value, fit = false) {
    if (!viewport.clientWidth || !viewport.clientHeight) return;
    const old = scale;
    const centeredX = Math.max(0, (viewport.clientWidth - contextMap.width * old) / 2);
    const centeredY = Math.max(0, (viewport.clientHeight - contextMap.height * old) / 2);
    const centerX = (viewport.scrollLeft + viewport.clientWidth / 2 - centeredX) / old;
    const centerY = (viewport.scrollTop + viewport.clientHeight / 2 - centeredY) / old;
    scale = Math.max(.02, Math.min(2, value));
    graph.style.transform = "scale(" + scale + ")";
    scaler.style.width = Math.ceil(contextMap.width * scale) + "px";
    scaler.style.height = Math.ceil(contextMap.height * scale) + "px";
    viewport.scrollLeft = fit ? Math.max(0, (contextMap.width * scale - viewport.clientWidth) / 2)
      : centerX * scale - viewport.clientWidth / 2;
    viewport.scrollTop = fit ? Math.max(0, (contextMap.height * scale - viewport.clientHeight) / 2)
      : centerY * scale - viewport.clientHeight / 2;
    get("context-map-zoom").textContent = Math.round(scale * 100) + "%";
    get("context-map-zoom-in").disabled = scale === 2;
    get("context-map-zoom-out").disabled = scale === .02;
  }

  function fit() {
    followFit = true;
    const fitted = Math.min(1, (viewport.clientWidth - 16) / contextMap.width,
      (viewport.clientHeight - 16) / contextMap.height);
    applyZoom(fitted, true);
  }

  function zoom(factor) {
    followFit = false;
    applyZoom(scale * factor);
  }

  function show(context, active) {
    const alreadyVisible = !map.hidden;
    navigation.hidden = !context || !available;
    mapButton.setAttribute("aria-pressed", String(active));
    cardsButton.setAttribute("aria-pressed", String(context && !active));
    scopeControl.hidden = !active || !scenarios.size;
    map.hidden = !active;
    document.body.classList.toggle("show-context-map", active);
    positionPane();
    if (active && !alreadyVisible) {
      if (!get("context-map-zoom").textContent) fit();
    }
  }

  function positionPane() {
    if (navigation.hidden) return;
    document.body.style.setProperty("--context-content-top", topbar.getBoundingClientRect().bottom + 10 + "px");
  }

  if (available) {
    picker.append(new Option("All scenarios", ""), ...[...scenarios.values()].map(item =>
      new Option(item.id + " · " + item.name, item.id)));
    setScope(scope);
    new ResizeObserver(positionPane).observe(topbar);
    new ResizeObserver(() => {
      if (!map.hidden && followFit) fit();
    }).observe(viewport);
    mapButton.addEventListener("click", () => window.stormViews.openContextMap());
    cardsButton.addEventListener("click", () => window.stormViews.openContextCards());
    picker.addEventListener("change", () => change({...scope, scenarioId: picker.value}));
    const clearSelection = () => {
      const button = map.querySelector('[aria-pressed="true"]');
      change({...scope, nodeId: "", from: "", to: ""});
      (button || viewport).focus({preventScroll: true});
    };
    get("context-map-close").addEventListener("click", clearSelection);
    get("context-map-zoom-in").addEventListener("click", () => zoom(1.25));
    get("context-map-zoom-out").addEventListener("click", () => zoom(.8));
    get("context-map-fit").addEventListener("click", () => fit());
    viewport.addEventListener("wheel", event => {
      if (!event.ctrlKey && !event.metaKey) return;
      event.preventDefault();
      zoom(Math.exp(-event.deltaY * .006));
    }, {passive: false});
    viewport.addEventListener("pointerdown", event => {
      if (event.button !== 0 || event.pointerType === "touch" ||
          event.target.closest("button, .context-map-wire-hit")) return;
      drag = {x: event.clientX, y: event.clientY, left: viewport.scrollLeft, top: viewport.scrollTop};
      viewport.setPointerCapture(event.pointerId);
      viewport.classList.add("dragging");
    });
    viewport.addEventListener("pointermove", event => {
      if (!drag) return;
      viewport.scrollLeft = drag.left + drag.x - event.clientX;
      viewport.scrollTop = drag.top + drag.y - event.clientY;
    });
    viewport.addEventListener("lostpointercapture", () => {
      drag = null;
      viewport.classList.remove("dragging");
    });
    document.addEventListener("keydown", event => {
      if (map.hidden || event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey || event.isComposing
        || event.target.closest("input,textarea,select,[contenteditable]")) return;
      const action = {
        Escape: clearSelection, "0": fit, "1": fit,
        "+": () => zoom(1.25), "=": () => zoom(1.25), "-": () => zoom(.8),
      }[event.key];
      if (!action) return;
      event.preventDefault();
      action();
    }, true);
  }

  window.stormContext = {
    available, fragment, resolve, setScope, show,
    nodeLink: id => nodeById.has(id) ? fragment({...defaultScope, nodeId: id}) : null,
  };
})();
