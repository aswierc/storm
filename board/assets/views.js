(() => {
  const {
    notes, definitions: byId, kinds, statuses, views, viewNames, scenarios,
    occurrences, usedIn, stage, scenarioViews = {}, allProcesses, scenarioContext = {}, designExamples = {}
  } = window.stormData;
  const world = document.getElementById("world");
  const tabs = [...document.querySelectorAll(".board-tabs button")];
  const scenarioControl = document.getElementById("scenario-control");
  const scenarioView = document.getElementById("scenario-view");
  const scenarioContextPanel = document.getElementById("scenario-context");
  const scenarioSummary = document.getElementById("scenario-summary");
  const scenarioBody = document.getElementById("scenario-body");
  const keys = Object.keys(viewNames);
  const storageKey = "storm:view:v1:" + location.pathname;
  const processKey = storageKey + ":process:" + stage;
  const preferredScope = ["design-level", "context-mapping"].includes(stage) ? ":model" : ":all";
  let activeKey = "overview";
  let contextMapActive = false;
  let activePlan = views.overview;
  let processScope = scenarios.size ? ":all" : null;
  let allPage = 0;
  let members = new Set(notes.keys());
  let backlog = new Set(activePlan.backlog_ids);
  let scenarioFrames = [];
  let resolved = new Set();
  const lastOccurrence = new Map();
  let processPerspective = preferredScope;
  let scenarioScope = ":all";
  let scenarioPageIndex = 0;
  let designReturn = null;

  const design = views.design;
  const process = views.process;
  const hasProcessCore = process.backlog_ids.length + (process.resolved_ids || []).length
    < Object.keys(process.positions).length;
  const pages = [];
  if (allProcesses) {
    // Limit the number of active DOM nodes. Keep small workspaces on one canvas.
    let page = [], count = 0;
    for (const bounds of allProcesses.frames) {
      const size = Object.keys(scenarioViews[bounds[0]].positions).length;
      if (page.length && (count + size > 300 || page.length >= 12)) {
        pages.push(page);
        page = [];
        count = 0;
      }
      page.push(bounds);
      count += size;
    }
    if (page.length) pages.push(page);
  }

  function readStorage(key) {
    try {
      return JSON.parse(localStorage.getItem(key));
    } catch {
      return null;
    }
  }

  function writeStorage(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      // Local file viewers may disable persistent storage.
    }
  }

  function validPage(page) {
    return Number.isInteger(page) ? Math.min(Math.max(0, page), Math.max(0, pages.length - 1)) : 0;
  }

  if (scenarios.size) {
    const saved = readStorage(processKey);
    if (saved?.perspective === ":model" || saved?.perspective === ":all") processPerspective = saved.perspective;
    if (scenarios.has(saved?.scenario)) scenarioScope = saved.scenario;
    scenarioPageIndex = validPage(saved?.page);
    processScope = processPerspective === ":model" ? ":model" : scenarioScope;
    allPage = scenarioPageIndex;
  }

  function processShelvesKey() {
    if (!scenarios.size) return storageKey + ":process-shelves";
    return processKey + ":shelves:" + (processScope === ":model" ? "model" : "scenarios");
  }

  let processBacklogCollapsed = hasProcessCore;
  let processResolvedHidden = true;
  function loadProcessShelves() {
    const saved = readStorage(processShelvesKey());
    processBacklogCollapsed = hasProcessCore && saved?.backlogCollapsed !== false;
    processResolvedHidden = saved?.resolvedHidden !== false;
  }
  loadProcessShelves();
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

  const pager = element("div", "scenario-pager");
  pager.setAttribute("aria-label", "Scenario pages");
  const previous = heading(pager, "button", "‹");
  previous.type = "button";
  previous.setAttribute("aria-label", "Previous scenario page");
  const pageNumber = heading(pager, "span", "");
  pageNumber.setAttribute("aria-live", "polite");
  const next = heading(pager, "button", "›");
  next.type = "button";
  next.setAttribute("aria-label", "Next scenario page");
  pager.hidden = true;
  const processNavigation = element("nav", "process-navigation panel");
  processNavigation.setAttribute("aria-label", "Process perspectives");
  processNavigation.hidden = true;
  const perspectives = element("div", "process-perspectives");
  perspectives.setAttribute("role", "group");
  perspectives.setAttribute("aria-label", "Process perspective");
  const scenariosButton = heading(perspectives, "button", "Scenarios");
  scenariosButton.id = "show-scenarios";
  scenariosButton.type = "button";
  const modelButton = heading(perspectives, "button", "Process Model");
  modelButton.id = "show-process-model";
  modelButton.type = "button";
  const scenarioNavigation = element("div", "scenario-navigation");
  const coverageSlot = element("div", "coverage-slot");
  coverageSlot.id = "coverage-slot";
  if (scenarioControl) {
    scenarioControl.before(processNavigation);
    scenarioNavigation.append(scenarioControl, pager);
    processNavigation.append(perspectives, scenarioNavigation, coverageSlot);
  }

  function isOccurrenceView() {
    return activeKey === "process" && processScope !== null && processScope !== ":model";
  }

  function suppressedIds() {
    if (activeKey === "design" && unassignedCollapsed) return backlog;
    if (activeKey !== "process") return [];
    return [...(processBacklogCollapsed ? backlog : []), ...(processResolvedShown ? [] : resolved)];
  }

  function processBounds(plan) {
    if (processScope === ":all") return null;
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
    world.dataset.processScope = activeKey === "process" ? processScope || "" : "";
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
    return processScope !== ":all" && processBacklogCollapsed ? activePlan.resolved_offset || 0 : 0;
  }

  function saveProcessShelves() {
    writeStorage(processShelvesKey(), {backlogCollapsed: processBacklogCollapsed, resolvedHidden: processResolvedHidden});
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
    applyBounds(activePlan);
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

  function cardView(key, id) {
    if (occurrences.has(id)) return "process";
    if (hasCard(key, id)) return key;
    const preferHistory = (key === "process" && scenarios.size) || (key === "design" && Object.hasOwn(designExamples, id));
    if (preferHistory && hasCard("big-picture", id)) return "big-picture";
    return "overview";
  }

  function designFragment(id, aggregateId) {
    return "#design/card-" + id + (aggregateId ? "/aggregate-" + aggregateId : "");
  }

  function fragment(key, id, scope = processScope, page = allPage) {
    const occurrence = occurrences.get(id);
    if (key === "process" && occurrence) {
      return "#process/scenario-" + occurrence.scenarioId + "/occurrence-" + id;
    }
    if (key === "process" && scenarios.size) {
      if (id) return "#process/model/card-" + id;
      if (scope === ":model") return "#process/model";
      if (scenarios.has(scope)) return "#process/scenario-" + scope;
      if (page > 0) return "#process/page-" + (page + 1);
      return "#process/scenarios";
    }
    if (!id) {
      if (key === "context" && window.stormContext.available) {
        return contextMapActive ? window.stormContext.fragment() : "#context/cards";
      }
      return key === "overview" ? "" : "#" + key;
    }
    return key === "overview" ? "#card-" + id : "#" + key + "/card-" + id;
  }

  function currentFragment(key, id) {
    if (key === "design" && id) return designFragment(id, window.stormSelection.getAggregateId?.());
    return fragment(key, id);
  }

  function historyEntry(camera) {
    return {
      camera, stage,
      returnOccurrence: activeKey === "design" ? designReturn : null,
      allPage: activeKey === "process" && processScope === ":all" ? allPage : null,
    };
  }

  function withFragment(key, id, method, camera = window.stormViewport.getHistoryView()) {
    const url = new URL(location.href);
    url.hash = currentFragment(key, id);
    if (url.href === location.href && method === "pushState") return;
    try {
      history[method]({...history.state, stormEntry: historyEntry(camera)}, "", url.href);
    } catch {
      // The board still switches when the local viewer restricts history updates.
    }
  }

  function saveEntry() {
    if (!scenarios.size || contextMapActive) return;
    withFragment(activeKey, window.stormSelection.getSelected(), "replaceState", window.stormViewport.getView());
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

  function allPlan(page) {
    const source = allProcesses.plan;
    if (pages.length <= 1) return [source, allProcesses.frames];
    const visibleFrames = pages[page];
    const positions = {}, sizes = {}, frames = [], flow = {};
    let x = 20, y = 16, rowHeight = 0, right = 0, bottom = 0;
    const targetWidth = Math.max(1750, Math.sqrt(visibleFrames.reduce(
      (area, [, , , w, h]) => area + w * h, 0) * 2));
    const translate = ([label, left, top, width, height], dx, dy) =>
      [label, left + dx, top + dy, width, height];
    for (const [id, sourceX, sourceY, width, height] of visibleFrames) {
      if (x > 20 && x + width > targetWidth) {
        x = 20;
        y += rowHeight + 40;
        rowHeight = 0;
      }
      const dx = x - sourceX, dy = y - sourceY;
      for (const cardId of Object.keys(scenarioViews[id].positions)) {
        const [left, top] = source.positions[cardId];
        positions[cardId] = [left + dx, top + dy];
        if (source.sizes[cardId]) sizes[cardId] = source.sizes[cardId];
      }
      Object.assign(flow, scenarioViews[id].flow);
      frames.push([id, x, y, width, height]);
      right = Math.max(right, x + width);
      bottom = Math.max(bottom, y + height);
      rowHeight = Math.max(rowHeight, height);
      x += width + 40;
    }
    const within = ([, x, y]) => visibleFrames.find(([, left, top, width, height]) =>
      x >= left && y >= top && x < left + width && y < top + height);
    const translateGroups = groups => (groups || []).flatMap(group => {
      const origin = within(group);
      if (!origin) return [];
      const target = frames.find(([id]) => origin[0] === id);
      return [translate(group, target[1] - origin[1], target[2] - origin[2])];
    });
    return [{
      ...source, positions, sizes, flow, width: right + 20, height: bottom + 20,
      backlog_ids: source.backlog_ids.filter(id => id in positions),
      resolved_ids: (source.resolved_ids || []).filter(id => id in positions),
      frames: translateGroups(source.frames), groups: translateGroups(source.groups),
      resolved_groups: translateGroups(source.resolved_groups)
    }, frames];
  }

  function scenarioFrame([id, x, y, width, height]) {
    const scenario = scenarios.get(id);
    const node = frame([scenario.name, x, y, width, height], "scenario-frame");
    node.dataset.scenarioId = id;
    node.dataset.state = scenario.status;
    const title = node.firstChild;
    title.textContent = "";
    const button = heading(title, "button", "");
    button.type = "button";
    button.dataset.openScenario = id;
    button.title = "Open " + scenario.name;
    heading(button, "span", id).className = "scenario-id";
    heading(button, "span", scenario.name).className = "scenario-frame-name";
    heading(button, "span", "↗").setAttribute("aria-hidden", "true");
    heading(title, "span", statuses[scenario.status]).className = "scenario-status";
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
    scenarioFrames.forEach(bounds => scaffold.append(scenarioFrame(bounds)));
    plan.frames.forEach(group => scaffold.append(frame(group, "stage-frame")));
    for (const [id, bounds] of Object.entries(plan.boundaries || {})) scaffold.append(aggregateBoundary(id, bounds));
    world.querySelectorAll("#timeline, #backlog, .pool, .stage-frame, .aggregate-boundary, .scenario-frame").forEach(node => node.remove());
    world.prepend(scaffold);

    const companions = new Set(plan.companions);
    const rules = new Set(plan.rules || []);
    for (const [id, node] of notes) {
      const position = members.has(id) && plan.positions[id];
      node.hidden = !position;
      node.classList.toggle("companion", companions.has(id));
      node.classList.toggle("design-rule", rules.has(id));
      const button = node.firstElementChild;
      const card = window.stormData.definition(id);
      const type = rules.has(id) ? "Business Rule" : kinds[card.kind][0];
      const compact = activeKey === "design" || activeKey === "process";
      button.querySelector(".note-type").textContent = compact ? type : type + " · " + statuses[card.status];
      if (compact) button.title = type + " · " + statuses[card.status] + " · " + card.text;
      else button.removeAttribute("title");
      const size = plan.sizes?.[id];
      node.style.width = size ? size[0] + "px" : "";
      node.style.height = size ? size[1] + "px" : "";
      const lineBudget = activeKey === "process" ? (node.classList.contains("has-example") ? 78 : 43) : 47;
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

  function scenarioLink(id) {
    const scenario = scenarios.get(id);
    const link = element("a");
    link.href = fragment("process", null, id);
    link.dataset.openScenario = id;
    link.textContent = scenario.id + " · " + scenario.name;
    return link;
  }

  function updateScenarioControls() {
    if (!scenarioControl) return;
    const process = activeKey === "process" && scenarios.size > 0;
    const model = processScope === ":model";
    processNavigation.hidden = !process;
    scenarioNavigation.hidden = !process || model;
    scenarioControl.hidden = !process || model;
    coverageSlot.hidden = !process || !model;
    scenariosButton.setAttribute("aria-pressed", String(process && !model));
    modelButton.setAttribute("aria-pressed", String(process && model));
    scenarioView.value = scenarioScope;
    pager.hidden = !process || processScope !== ":all" || pages.length <= 1;
    previous.disabled = allPage === 0;
    next.disabled = allPage >= pages.length - 1;
    pageNumber.textContent = (allPage + 1) + " / " + Math.max(1, pages.length);
    const scenario = process && scenarios.get(processScope);
    scenarioContextPanel.hidden = !scenario;
    scenarioContextPanel.open = false;
    scenarioBody.replaceChildren();
    if (!scenario) return;
    scenarioSummary.textContent = "Scenario details";
    const title = heading(scenarioBody, "h2", scenario.name);
    title.title = scenario.name;
    heading(scenarioBody, "p", [scenario.id, statuses[scenario.status], scenario.variant].filter(Boolean).join(" · "));
    if (scenario.description) heading(scenarioBody, "p", scenario.description);
    if (scenario.preconditions?.length) {
      heading(scenarioBody, "h3", "Preconditions");
      const list = element("ul");
      for (const item of scenario.preconditions) heading(list, "li", item);
      scenarioBody.append(list);
    }
    if (scenario.expectedOutcome) {
      heading(scenarioBody, "h3", "Expected outcome");
      heading(scenarioBody, "p", scenario.expectedOutcome);
    }
    const related = scenario.relatedScenarioIds || [];
    if (related.length) {
      heading(scenarioBody, "h3", "Related scenarios");
      const list = element("ul");
      for (const id of related) heading(list, "li", "").append(scenarioLink(id));
      scenarioBody.append(list);
    }
    const crossings = scenarioContext[scenario.id] || [];
    if (crossings.length) {
      heading(scenarioBody, "h3", "Context crossings");
      const list = element("ul");
      for (const crossing of crossings) {
        const item = heading(list, "li", crossing.label + " · " + statuses[crossing.status] + " ");
        for (const [index, id] of [crossing.fromContextId, crossing.toContextId].entries()) {
          if (index) item.append(" → ");
          const link = heading(item, "a", byId.get(id).text);
          link.href = fragment("context", id);
        }
      }
      scenarioBody.append(list);
    }
  }

  function activate(key, {updateURL = true, keepSelection = false,
                         contextMap = key === "context" && window.stormContext.available,
                         scope = processPerspective === ":model" ? ":model" : scenarioScope,
                         page = scenarioPageIndex} = {}) {
    if (!hasView(key)) return;
    const selection = window.stormSelection;
    const selected = selection.getSelected();
    const previousKey = activeKey;
    const occurrence = occurrences.get(selected);
    const cardId = occurrence?.cardId || selected;
    const preferred = designReturn && occurrences.get(designReturn)?.cardId === cardId
      ? designReturn : lastOccurrence.get(cardId);
    if (!scenarios.size) scope = null;
    page = validPage(page);
    const changedScope = key === "process" && (scope !== processScope || (scope === ":all" && page !== allPage));
    if (key === activeKey && !changedScope && contextMap === contextMapActive) return;
    if (updateURL) saveEntry();
    selection.clearSelection(false, false);

    activeKey = key;
    contextMapActive = contextMap;
    designReturn = key === "design" ? occurrence?.id ?? null : null;
    activePlan = views[key];
    scenarioFrames = [];
    if (key === "process") {
      processScope = scope;
      allPage = page;
      if (scenarios.size) {
        processPerspective = scope === ":model" ? ":model" : ":all";
        if (scope !== ":model") scenarioScope = scope;
        if (scope === ":all") scenarioPageIndex = page;
        writeStorage(processKey, {perspective: processPerspective, scenario: scenarioScope, page: scenarioPageIndex});
        loadProcessShelves();
      }
      processResolvedShown = !processResolvedHidden;
      if (scope === ":all" && allProcesses) [activePlan, scenarioFrames] = allPlan(page);
      else if (scenarios.has(scope)) activePlan = scenarioViews[scope];
    }
    members = new Set(Object.keys(activePlan.positions));
    backlog = new Set(activePlan.backlog_ids);
    resolved = new Set(activePlan.resolved_ids || []);
    window.stormData.mountOccurrences(members);
    renderPlan(activePlan);
    updateTabs(key);
    updateScenarioControls();
    window.stormContext.show(key === "context", contextMapActive);
    let cameraScope = "";
    if (isOccurrenceView()) cameraScope = scope === ":all" ? "page/" + allPage : "scenario/" + scope;
    else if (key === "process" && scope === ":model") cameraScope = "model";
    window.stormViewport.setBoard(key, members, suppressedIds(), cameraScope);
    window.stormConnections.setBoard(key, members, activePlan.flow, isOccurrenceView());
    document.dispatchEvent(new CustomEvent("storm:board"));
    let retained = null;
    if (!contextMap && keepSelection && selected && (scenarios.size || (previousKey === "design" || key === "design"))) {
      if (members.has(selected)) retained = selected;
      else if (members.has(cardId)) retained = cardId;
      else if (members.has(preferred)) retained = preferred;
      else if (scenarios.size) {
        const local = (usedIn.get(cardId) || []).filter(item => members.has(item.id));
        if (local.length === 1) retained = local[0].id;
      }
      if (retained) selection.select(retained, {reveal: key === "process" && previousKey !== "process", syncURL: false});
    }
    if (updateURL) withFragment(key, retained, "pushState");
    try {
      localStorage.setItem(storageKey, key === "process" ? "#process" : fragment(key, null));
    } catch {
      // Some local viewers disable persistent storage.
    }
  }

  function openCard(id, key = activeKey, options = {}) {
    const selection = window.stormSelection;
    if (occurrences.has(id)) {
      const scope = occurrences.get(id).scenarioId;
      const switching = activeKey !== "process" || scope !== processScope;
      const update = options.updateURL ?? switching;
      if (update) saveEntry();
      activate("process", {updateURL: false, scope});
      selection.select(id, {jump: true, ...options, syncURL: false});
      if (update) withFragment("process", id, "pushState");
      return;
    }
    if (!byId.has(id)) return;
    const target = cardView(key, id);
    const scope = target === "process" && scenarios.size ? ":model" : processScope;
    const switching = contextMapActive || target !== activeKey || (target === "process" && scope !== processScope);
    const update = options.updateURL ?? switching;
    const returning = options.returnOccurrence !== undefined ? options.returnOccurrence
      : occurrences.get(selection.getSelected())?.id ?? designReturn;
    if (update) saveEntry();
    if (switching) activate(target, {updateURL: false, scope, contextMap: false});
    if (target === "design") designReturn = returning;
    selection.select(id, {jump: true, ...options, syncURL: !scenarios.size && options.syncURL !== false});
    if (update) withFragment(target, id, "pushState");
  }

  function route(initial = false) {
    let hash = location.hash;
    if (!hash && initial) {
      try {
        const saved = localStorage.getItem(storageKey);
        hash = saved && (saved.startsWith("#") ? saved : "#" + saved) || "";
        if (scenarios.size && hash.startsWith("#process/")) hash = "#process";
      } catch {
        // Start in Overview when local storage is unavailable.
      }
    }
    const selection = window.stormSelection;
    const camera = window.stormViewport;
    const contextRoute = window.stormContext.resolve(hash);
    if (contextRoute) {
      window.stormContext.setScope(contextRoute);
      activate("context", {updateURL: false, contextMap: true});
      return;
    }
    if (hash === "#context/cards" || hash === "#context/map") {
      activate("context", {updateURL: false, contextMap: false});
      selection.clearSelection(false, false);
      return;
    }
    const state = history.state?.stormEntry;
    const entry = scenarios.size && state?.stage === stage ? state : null;
    const saved = entry?.camera;
    const restored = saved && [saved.x, saved.y, saved.scale].every(Number.isFinite) &&
      saved.scale > 0 && saved.scale <= 4;
    const selectOptions = {jump: !restored, reveal: !restored, syncURL: false};
    const restoreCamera = () => { if (restored) camera.setView(saved, false); };
    const scenario = /^#process\/scenario-([a-zA-Z][a-zA-Z0-9_-]*)(?:\/occurrence-([a-zA-Z][a-zA-Z0-9_-]*))?$/.exec(hash);
    if (scenario && scenarios.has(scenario[1])) {
      const savedPage = Number.isInteger(entry?.allPage) ? validPage(entry.allPage) : null;
      const inPage = scenario[2] && pages[savedPage]?.some(([id]) => id === scenario[1]);
      activate("process", {updateURL: false, scope: inPage ? ":all" : scenario[1],
        page: inPage ? savedPage : scenarioPageIndex});
      if (scenario[2] && occurrences.get(scenario[2])?.scenarioId === scenario[1]) {
        selection.select(scenario[2], selectOptions);
      } else selection.clearSelection(false, false);
      restoreCamera();
      return;
    }
    const card = /^#(?:(process)\/model\/|(?:([a-z-]+)\/)?)card-([a-zA-Z][a-zA-Z0-9_-]*)(?:\/aggregate-([a-zA-Z][a-zA-Z0-9_-]*))?$/.exec(hash);
    const requested = card && (card[1] || card[2] || "overview");
    if (card && hasView(requested) && byId.has(card[3])) {
      const [, , , id, aggregateId] = card;
      const target = cardView(requested, id);
      openCard(id, target, {updateURL: false, ...selectOptions, aggregateId,
        fitDesign: Boolean(aggregateId && !restored && target === "design"),
        returnOccurrence: entry?.returnOccurrence ?? null});
      if (target === requested) restoreCamera();
      if (target !== requested && (requested === "process" || Object.hasOwn(designExamples, id))) {
        withFragment(target, id, "replaceState");
      }
      return;
    }
    const processPage = /^#process\/page-(\d+)$/.exec(hash);
    if (hash === "#process/model" && scenarios.size) {
      activate("process", {updateURL: false, scope: ":model"});
    } else if ((processPage || hash === "#process/scenarios") && scenarios.size) {
      const page = validPage(Number(processPage?.[1] || 1) - 1);
      activate("process", {updateURL: false, scope: ":all", page});
    } else if (hasView(hash.slice(1))) {
      activate(hash.slice(1), {updateURL: false});
    } else if (!hash) {
      activate("overview", {updateURL: false});
    }
    selection.clearSelection(false, false);
    restoreCamera();
  }

  function openScenario(id) {
    if (scenarios.has(id) || id === ":all") activate("process", {scope: id});
  }

  function start() {
    if (scenarioView && scenarios.size) {
      scenarioView.replaceChildren(new Option("All scenarios", ":all"),
        ...[...scenarios.values()].map(item => new Option(item.id + " · " + item.name, item.id)));
      scenariosButton.addEventListener("click", () => activate("process", {scope: scenarioScope, keepSelection: true}));
      modelButton.addEventListener("click", () => activate("process", {scope: ":model", keepSelection: true}));
      scenarioView.addEventListener("change", () => openScenario(scenarioView.value));
      previous.addEventListener("click", () => activate("process", {scope: ":all", page: allPage - 1}));
      next.addEventListener("click", () => activate("process", {scope: ":all", page: allPage + 1}));
      document.addEventListener("click", event => {
        const node = event.target.closest("[data-open-scenario]");
        if (!node || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        openScenario(node.dataset.openScenario);
      });
    }
    route(true);
    window.addEventListener("hashchange", () => route());
    document.addEventListener("storm:save-camera", ({detail}) => {
      if (!scenarios.size || contextMapActive) return;
      try {
        history.replaceState({...history.state, stormEntry: historyEntry(detail)}, "");
      } catch {
        // The camera is still saved in storage where available.
      }
    });
    window.addEventListener("resize", () => updateTabs(activeKey));
    for (const tab of tabs) tab.addEventListener("click", () => activate(tab.dataset.boardView, {keepSelection: true}));
  }

  window.stormViews = {
    start, openCard, openScenario, fragment, withFragment, designFragment, viewNames, hasCard, cardView,
    openContextMap: () => activate("context", {contextMap: true}),
    openContextCards: () => activate("context", {contextMap: false}),
    returnOccurrence(cardId) {
      return activeKey === "design" && occurrences.get(designReturn)?.cardId === cardId ? designReturn : null;
    },
    filterScope: () => !scenarios.size || activeKey !== "process" ? "shared" : processScope === ":model" ? "model" : "scenarios",
    recordOccurrence(id) {
      const item = occurrences.get(id);
      if (item) lastOccurrence.set(item.cardId, id);
    },
    current: () => activeKey,
    membership: () => members,
    backlog: () => backlog,
    isOccurrenceView,
    isProcessModel: () => activeKey === "process" && processScope === ":model",
    scenario: () => scenarios.get(processScope),
    scenarioPage: () => activeKey === "process" && processScope === ":all" && pages.length > 1
      ? [allPage + 1, pages.length] : null,
    unassignedCollapsed: () => unassignedCollapsed,
    setUnassignedCollapsed,
    processBacklogCollapsed: () => processBacklogCollapsed,
    processResolvedHidden: () => processResolvedHidden,
    processResolved: () => resolved,
    setProcessBacklogCollapsed, setProcessResolvedHidden, updateProcessShelves,
    hasTimeline: () => activePlan.steps.length > 0,
    viewsFor: id => keys.filter(key => hasCard(key, id)),
  };
})();
