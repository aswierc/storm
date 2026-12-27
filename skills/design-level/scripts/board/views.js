(() => {
  const {cards, kinds, statuses, views, viewNames} = JSON.parse(document.getElementById("board-data").textContent);
  const world = document.getElementById("world");
  const tabs = [...document.querySelectorAll(".board-tabs button")];
  const notes = new Map([...world.querySelectorAll(".note")].map(node => [node.dataset.id, node]));
  const byId = new Map(cards.map(card => [card.id, card]));
  const keys = Object.keys(viewNames);
  const storageKey = "storm:view:v1:" + location.pathname;
  let activeKey = "overview";
  let members = new Set(notes.keys());
  let backlog = new Set(views.overview.backlog_ids);

  const design = views.design;
  const process = views.process;
  const resolved = new Set(process.resolved_ids || []);
  const hasProcessCore = process.backlog_ids.length + resolved.size < Object.keys(process.positions).length;
  const processShelvesKey = storageKey + ":process-shelves";
  let processBacklogCollapsed = hasProcessCore;
  let processResolvedHidden = true;
  try {
    const saved = JSON.parse(localStorage.getItem(processShelvesKey));
    if (hasProcessCore && typeof saved?.backlogCollapsed === "boolean") {
      processBacklogCollapsed = saved.backlogCollapsed;
    }
    if (typeof saved?.resolvedHidden === "boolean") processResolvedHidden = saved.resolvedHidden;
  } catch {
    // Local file viewers may disable persistent storage.
  }
  let processResolvedShown = !processResolvedHidden;
  let laidOutProcessShelves;
  const hasDesignCore = design.backlog_ids.length < Object.keys(design.positions).length;
  const unassignedKey = storageKey + ":unassigned";
  let unassignedCollapsed = hasDesignCore;
  if (hasDesignCore && design.backlog_ids.length) {
    try {
      unassignedCollapsed = localStorage.getItem(unassignedKey) !== "expanded";
    } catch {
      // Local file viewers may disable persistent storage.
    }
  }

  function suppressedIds() {
    if (activeKey === "design" && unassignedCollapsed) return backlog;
    if (activeKey !== "process") return [];
    return [...(processBacklogCollapsed ? backlog : []), ...(processResolvedShown ? [] : resolved)];
  }

  function processBounds(plan) {
    if (processBacklogCollapsed) {
      return processResolvedShown ? plan.resolved_size : plan.main_size;
    }
    return processResolvedShown ? null : plan.backlog_size;
  }

  function applyBounds(plan) {
    const collapsed = activeKey === "design" && unassignedCollapsed;
    const bounds = activeKey === "process" ? processBounds(plan) : collapsed ? plan.main_size : null;
    const [width, height] = bounds || [plan.width, plan.height];
    Object.assign(world.dataset, {width, height, boardView: activeKey});
    Object.assign(world.style, {width: width + "px", height: height + "px"});
    if (activeKey === "design") {
      world.querySelectorAll(".pool, #backlog").forEach(node => { node.hidden = collapsed; });
    }
    if (activeKey === "process") {
      world.querySelectorAll(".pool, #backlog").forEach(node => { node.hidden = processBacklogCollapsed; });
      world.querySelectorAll(".resolved-pool").forEach((node, index) => {
        node.hidden = !processResolvedShown;
        node.style.left = plan.resolved_groups[index][1] - processResolvedOffset() + "px";
      });
      for (const id of resolved) {
        const node = notes.get(id);
        const x = plan.positions[id][0] - processResolvedOffset();
        node.dataset.x = x;
        node.style.left = x + "px";
      }
      laidOutProcessShelves = [processBacklogCollapsed, processResolvedShown];
    }
  }

  function processResolvedOffset() {
    return processBacklogCollapsed ? process.resolved_offset || 0 : 0;
  }

  function saveProcessShelves() {
    try {
      localStorage.setItem(processShelvesKey, JSON.stringify({
        backlogCollapsed: processBacklogCollapsed, resolvedHidden: processResolvedHidden
      }));
    } catch {
      // The current view still keeps the settings in memory.
    }
  }

  function setProcessBacklogCollapsed(collapsed) {
    if (collapsed === processBacklogCollapsed) return;
    processBacklogCollapsed = collapsed;
    saveProcessShelves();
  }

  function setProcessResolvedHidden(hidden) {
    processResolvedHidden = hidden;
    saveProcessShelves();
  }

  function updateProcessShelves(showResolved) {
    const [backlogWasCollapsed, resolvedWasShown] = laidOutProcessShelves;
    if (backlogWasCollapsed === processBacklogCollapsed && resolvedWasShown === showResolved) return false;
    processResolvedShown = showResolved;
    applyBounds(process);
    window.stormViewport.updateExtent(suppressedIds(), resolved);
    window.stormConnections.updatePositions(resolved);
    return (!backlogWasCollapsed && processBacklogCollapsed) || (resolvedWasShown && !showResolved);
  }

  function setUnassignedCollapsed(collapsed) {
    if (activeKey !== "design" || collapsed === unassignedCollapsed) return;
    unassignedCollapsed = collapsed;
    if (hasDesignCore && design.backlog_ids.length) {
      try {
        localStorage.setItem(unassignedKey, collapsed ? "collapsed" : "expanded");
      } catch {
        // The current view still keeps the setting in memory.
      }
    }
    applyBounds(design);
    window.stormViewport.updateExtent(suppressedIds());
  }

  function hasView(key) {
    return keys.includes(key);
  }

  function hasCard(key, id) {
    return hasView(key) && Object.hasOwn(views[key].positions, id);
  }

  function fragment(key, id) {
    if (!id) return key === "overview" ? "" : "#" + key;
    return key === "overview" ? "#card-" + id : "#" + key + "/card-" + id;
  }

  function withFragment(key, id, method) {
    const url = new URL(location.href);
    url.hash = fragment(key, id);
    if (url.href === location.href) return;
    try {
      history[method](history.state, "", url.href);
    } catch {
      // The board still switches when the local viewer restricts history updates.
    }
  }

  function element(tag, className) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    return node;
  }

  function heading(container, tag, title) {
    const node = element(tag);
    node.textContent = title;
    container.append(node);
    return node;
  }

  function frame([name, x, y, width, height], className) {
    const node = element("section", className);
    Object.assign(node.style, {left: x + "px", top: y + "px", width: width + "px", height: height + "px"});
    heading(node, "h3", name || "General");
    return node;
  }

  function aggregateBoundary(id, bounds) {
    const card = byId.get(id);
    const node = frame([card.text, ...bounds], "aggregate-boundary");
    node.dataset.aggregateId = id;
    node.dataset.state = card.status;
    const header = node.firstChild;
    header.title = card.text;
    header.textContent = "";
    heading(header, "span", id).className = "aggregate-id";
    heading(header, "span", card.text).className = "aggregate-name";
    heading(header, "span", statuses[card.status]).className = "aggregate-state";
    return node;
  }

  function renderPlan(plan) {
    const scaffold = document.createDocumentFragment();
    const timeline = element("div");
    timeline.id = "timeline";
    timeline.setAttribute("aria-label", "Timeline");
    timeline.hidden = !plan.steps.length;
    timeline.style.height = (plan.backlog_y ?? plan.height) + "px";
    for (const [step, x, width] of plan.steps) {
      const node = element("div", "step");
      Object.assign(node.dataset, {step, x, width});
      Object.assign(node.style, {left: x + "px", width: width + "px"});
      heading(node, "h2", "Step " + step);
      timeline.append(node);
    }
    for (const [lane, y, height] of plan.lanes) {
      const node = element("section", "lane");
      Object.assign(node.dataset, {lane, y, height});
      Object.assign(node.style, {top: y + "px", height: height + "px"});
      heading(node, "h3", lane || "Main flow");
      timeline.append(node);
    }
    scaffold.append(timeline);
    if (plan.backlog_y !== null) {
      const node = element("div");
      node.id = "backlog";
      const label = activeKey === "design" ? "Unassigned" : "Backlog";
      node.setAttribute("aria-label", label);
      node.style.top = plan.backlog_y + "px";
      const title = heading(node, "h2", label + " ");
      if (activeKey === "process") heading(title, "span", "Outside the modeled flows");
      else if (activeKey !== "design") heading(title, "span", "No step assigned");
      scaffold.append(node);
    }
    plan.groups.forEach(group => scaffold.append(frame(group, "pool")));
    (plan.resolved_groups || []).forEach(group => scaffold.append(frame(group, "pool resolved-pool")));
    plan.frames.forEach(group => scaffold.append(frame(group, "stage-frame")));
    for (const [id, bounds] of Object.entries(plan.boundaries || {})) scaffold.append(aggregateBoundary(id, bounds));
    world.querySelectorAll("#timeline, #backlog, .pool, .stage-frame, .aggregate-boundary").forEach(node => node.remove());
    world.prepend(scaffold);

    const companions = new Set(plan.companions);
    const rules = new Set(plan.rules || []);
    for (const [id, node] of notes) {
      const position = members.has(id) && plan.positions[id];
      node.hidden = !position;
      node.classList.toggle("companion", companions.has(id));
      node.classList.toggle("design-rule", rules.has(id));
      const button = node.firstElementChild;
      const card = byId.get(id);
      const type = rules.has(id) ? "Business Rule" : kinds[card.kind][0];
      const compact = activeKey === "design" || activeKey === "process";
      button.querySelector(".note-type").textContent = compact ? type : type + " · " + statuses[card.status];
      if (compact) button.title = type + " · " + statuses[card.status] + " · " + card.text;
      else button.removeAttribute("title");
      const size = plan.sizes?.[id];
      node.style.width = size ? size[0] + "px" : "";
      node.style.height = size ? size[1] + "px" : "";
      const lineBudget = activeKey === "process" ? 43 : 47;
      node.style.setProperty("--note-lines", size ? Math.max(1, Math.floor((size[1] - lineBudget) / 15.6)) : "");

      if (companions.has(id)) button.setAttribute("aria-description", "Linked card without a step");
      else button.removeAttribute("aria-description");
      if (!position) continue;
      const [x, y] = position;
      Object.assign(node.dataset, {x, y});
      Object.assign(node.style, {left: x + "px", top: y + "px"});
    }
    applyBounds(plan);
  }

  function updateTabs(key) {
    for (const tab of tabs) {
      const current = tab.dataset.boardView === key;
      tab.setAttribute("aria-pressed", String(current));
      if (!current) continue;
      const rail = tab.parentElement;
      const railBounds = rail.getBoundingClientRect();
      const bounds = tab.getBoundingClientRect();
      if (bounds.left < railBounds.left) rail.scrollLeft += bounds.left - railBounds.left - 4;
      else if (bounds.right > railBounds.right) rail.scrollLeft += bounds.right - railBounds.right + 4;
    }
  }

  function activate(key, {updateURL = true, keepSelection = false} = {}) {
    if (!hasView(key) || key === activeKey) return;
    const selection = window.stormSelection;
    const id = selection.getSelected();
    const retain = keepSelection && (activeKey === "design" || key === "design") && hasCard(key, id);
    selection.clearSelection();
    const plan = views[key];
    activeKey = key;
    if (key === "process") processResolvedShown = !processResolvedHidden;
    members = new Set(Object.keys(plan.positions));
    backlog = new Set(plan.backlog_ids);
    renderPlan(plan);
    updateTabs(key);
    window.stormViewport.setBoard(key, members, suppressedIds());
    window.stormConnections.setBoard(key, members);
    document.dispatchEvent(new CustomEvent("storm:board"));
    if (retain) selection.select(id, {reveal: key === "process"});
    if (updateURL) withFragment(key, retain ? id : null, "pushState");
    try {
      localStorage.setItem(storageKey, key);
    } catch {
      // Some local viewers disable persistent storage.
    }
  }

  function openCard(id, key = activeKey, options = {}) {
    if (!notes.has(id)) return;
    const target = hasCard(key, id) ? key : "overview";
    const switching = target !== activeKey;
    if (switching) activate(target, {updateURL: false});
    window.stormSelection.select(id, {jump: true, ...options});
    if (options.updateURL ?? switching) withFragment(target, id, "pushState");
  }

  function route(initial = false) {
    const hash = location.hash;
    const card = /^#(?:([a-z-]+)\/)?card-([a-zA-Z][a-zA-Z0-9_-]*)$/.exec(hash);
    if (card && (!card[1] || hasView(card[1])) && notes.has(card[2])) {
      openCard(card[2], card[1] || "overview", {updateURL: false});
      return;
    }
    if (hasView(hash.slice(1))) {
      activate(hash.slice(1), {updateURL: false});
      window.stormSelection.clearSelection();
    } else if (hash) {
      window.stormSelection.clearSelection();
    } else {
      let key = "overview";
      if (initial) {
        try {
          key = localStorage.getItem(storageKey) || key;
        } catch {
          // Start in Overview when local storage is unavailable.
        }
      }
      activate(key, {updateURL: false});
      window.stormSelection.clearSelection();
    }
  }

  function start() {
    route(true);
    window.addEventListener("hashchange", () => route());
    window.addEventListener("resize", () => updateTabs(activeKey));
    for (const tab of tabs) tab.addEventListener("click", () => activate(tab.dataset.boardView, {keepSelection: true}));
  }

  window.stormViews = {
    start, openCard, fragment, withFragment, viewNames, hasCard,
    current: () => activeKey,
    membership: () => members,
    backlog: () => backlog,
    unassignedCollapsed: () => unassignedCollapsed,
    setUnassignedCollapsed,
    processBacklogCollapsed: () => processBacklogCollapsed,
    processResolvedHidden: () => processResolvedHidden,
    processResolved: () => resolved,
    setProcessBacklogCollapsed, setProcessResolvedHidden, updateProcessShelves,
    hasTimeline: () => views[activeKey].steps.length > 0,
    viewsFor: id => keys.filter(key => hasCard(key, id)),
  };
})();
