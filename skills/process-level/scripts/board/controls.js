(() => {
  const {cards} = JSON.parse(document.getElementById("board-data").textContent);
  const byId = new Map(cards.map(card => [card.id, card]));
  const notes = new Map([...document.querySelectorAll(".note")].map(note => [note.dataset.id, note]));
  const find = id => document.getElementById(id);
  const viewport = find("viewport");
  const camera = window.stormViewport;
  const connections = window.stormConnections;
  const selection = window.stormSelection;
  const search = find("search");
  const searchForm = find("search-form");
  const views = window.stormViews;
  const kind = find("kind");
  const state = find("state");
  const hideResolved = find("hide-resolved");
  const reset = find("reset");
  const filterBadge = find("filter-badge");
  const filterCount = find("filter-count");
  const timelineResults = find("fit-filter-timeline");
  const backlogResults = find("fit-filter-backlog");
  const filterMenu = timelineResults.closest("details");
  const goBacklog = find("go-backlog");
  const toggleUnassigned = find("toggle-unassigned");
  const relationMode = find("connection-mode");
  const backlogToggle = find("toggle-backlog");
  const settingsKey = "storm:tools:v1:" + location.pathname;
  const corpus = new Map(cards.map(card => [card.id,
    [card.id, card.text, card.source, card.note, card.lane].filter(Boolean).join(" ").toLocaleLowerCase("en")
  ]));
  const revealed = new Set();
  let focused = new Set();
  let results = [];
  let resultIndex = -1;
  let backlogCollapsed = false;
  let hideResolvedElsewhere = false;
  let sharedRelationMode = relationMode.value;
  let timelineIds = [];
  let backlogIds = [];
  let matchingBacklogIds = [];

  function storage(action, fallback) {
    try {
      return action();
    } catch {
      return fallback;
    }
  }

  function saveSettings() {
    storage(() => localStorage.setItem(settingsKey, JSON.stringify({
      relationMode: sharedRelationMode,
      minimap: document.querySelector(".minimap").open,
      backlogCollapsed,
    })));
  }

  function setBacklogCollapsed(collapsed) {
    backlogCollapsed = collapsed;
    if (backlogToggle) backlogToggle.checked = collapsed;
    document.querySelectorAll(".pool").forEach(pool => { pool.hidden = collapsed; });
  }

  function isDesign() {
    return views.current() === "design";
  }

  function isProcess() {
    return views.current() === "process";
  }

  function isCollapsed() {
    if (isDesign()) return views.unassignedCollapsed();
    return isProcess() ? views.processBacklogCollapsed() : backlogCollapsed;
  }

  function toggleBacklog(collapsed) {
    if (isDesign()) views.setUnassignedCollapsed(collapsed);
    else if (isProcess()) views.setProcessBacklogCollapsed(collapsed);
    else setBacklogCollapsed(collapsed);
  }

  function applyFilters() {
    const query = search.value.trim();
    const folded = query.toLocaleLowerCase("en");
    const members = views.membership();
    const parked = views.backlog();
    const design = isDesign();
    const process = isProcess();
    const resolved = views.processResolved();
    const sectionToggle = design || process;
    const collapsed = isCollapsed();
    const parkedLabel = design ? "Unassigned" : "Backlog";
    const exact = query && (byId.has(query) ? query : cards.find(card => card.id.toLocaleLowerCase("en") === folded)?.id);
    const visible = new Set();
    timelineIds = [];
    backlogIds = [];
    matchingBacklogIds = [];
    results = [];
    let hasOutsideResults = false;
    resultIndex = -1;
    searchForm.classList.toggle("searching", Boolean(query));
    for (const card of cards) {
      const matchesFilters = (!kind.value || kind.value === card.kind)
        && (!state.value || state.value === card.status);
      const matchesSearch = !query || (exact ? exact === card.id : corpus.get(card.id).includes(folded));
      const inBacklog = parked.has(card.id);
      const historical = card.kind === "hotspot" && card.status === "resolved";
      const hiddenResolved = hideResolved.checked && historical && !(process && query && resolved.has(card.id));
      const matches = matchesFilters && matchesSearch && !hiddenResolved;
      if (!members.has(card.id)) {
        notes.get(card.id).hidden = true;
        if (query && matches) {
          results.push(card.id);
          hasOutsideResults = true;
        }
        continue;
      }
      const forced = revealed.has(card.id) || focused.has(card.id);
      if (inBacklog && (matches || forced)) matchingBacklogIds.push(card.id);
      const hiddenBySectionCollapse = sectionToggle && collapsed && inBacklog;
      const shown = !hiddenBySectionCollapse && (forced ||
        (matches && (!collapsed || !inBacklog || exact === card.id)));
      notes.get(card.id).hidden = !shown;
      if (shown) {
        visible.add(card.id);
        (inBacklog ? backlogIds : timelineIds).push(card.id);
      }
      if (query && matchesSearch && (shown || (sectionToggle && inBacklog && matches))) results.push(card.id);
    }
    const selected = selection.getSelected();
    if (selected && !visible.has(selected)) selection.clearSelection();
    if (process) backlogToggle.checked = collapsed;
    const shelvesShrank = process && views.updateProcessShelves([...resolved].some(id => visible.has(id)));
    camera.setVisible(visible);
    if (shelvesShrank) camera.fitIfOffscreen();
    connections.setVisible(visible);
    const count = find("count");
    count.textContent = focused.size ? `${[...focused].filter(id => visible.has(id)).length} in focus · ${members.size} cards`
      : `${visible.size} / ${members.size} cards`;
    const empty = find("empty");
    empty.hidden = visible.size > 0;
    const activeFilters = query || kind.value || state.value || (!process && hideResolved.checked);
    if (query && !visible.size && hasOutsideResults) {
      empty.firstElementChild.textContent = "Matches in Overview. Press Enter to open one.";
    } else if (sectionToggle && collapsed && !visible.size && results.length) {
      empty.firstElementChild.textContent = `Matches in ${parkedLabel}. Press Enter to open one.`;
    } else if (!members.size) {
      empty.firstElementChild.textContent = views.current() === "context"
        ? "Add a bounded context to map its connections here."
        : "This view has no cards yet.";
    } else if (process && members.size === resolved.size && hideResolved.checked && !activeFilters) {
      empty.firstElementChild.textContent = "Only resolved Hot Spots are available. Show them in Filters.";
    } else {
      empty.firstElementChild.textContent = collapsed && !activeFilters
        ? parkedLabel + " is collapsed." : "No cards match these filters.";
    }
    filterCount.textContent = `${visible.size} of ${members.size} cards shown`;
    filterBadge.textContent = String(visible.size);
    filterBadge.hidden = !(activeFilters || (!sectionToggle && collapsed && parked.size));
    timelineResults.textContent = `${process ? "Flow" : views.hasTimeline() ? "Timeline" : "Board"} ${timelineIds.length}`;
    timelineResults.disabled = !timelineIds.length;
    const backlogMatches = process ? matchingBacklogIds.length : backlogIds.length;
    backlogResults.textContent = `${parkedLabel} ${backlogMatches}`;
    backlogResults.disabled = !backlogMatches;
    goBacklog.disabled = !matchingBacklogIds.length;
    goBacklog.hidden = find("backlog-filter").hidden = design || !parked.size;
    toggleUnassigned.hidden = !sectionToggle || !parked.size;
    toggleUnassigned.setAttribute("aria-expanded", String(!collapsed));
    toggleUnassigned.querySelector("span").textContent = parkedLabel + " " + parked.size;
  }

  function filtersChanged() {
    revealed.clear();
    applyFilters();
  }

  function cycleResults(reverse) {
    if (!results.length) return;
    resultIndex = resultIndex < 0 && reverse ? results.length - 1
      : (resultIndex + (reverse ? -1 : 1) + results.length) % results.length;
    const id = results[resultIndex];
    views.openCard(id);
    resultIndex = results.indexOf(id);
  }

  const settings = storage(() => JSON.parse(localStorage.getItem(settingsKey)), null);
  if (settings) {
    if (["off", "selection", "all"].includes(settings.relationMode)) {
      sharedRelationMode = relationMode.value = settings.relationMode;
      relationMode.dispatchEvent(new Event("change"));
    }
    if (typeof settings.minimap === "boolean") document.querySelector(".minimap").open = settings.minimap;
    setBacklogCollapsed(settings.backlogCollapsed === true);
  }

  searchForm.addEventListener("submit", event => {
    event.preventDefault();
    cycleResults(false);
  });
  search.addEventListener("keydown", event => {
    if (event.key === "Enter" && event.shiftKey) {
      event.preventDefault();
      cycleResults(true);
    }
  });
  search.addEventListener("input", filtersChanged);
  [kind, state].forEach(field => field.addEventListener("change", filtersChanged));
  hideResolved.addEventListener("change", () => {
    if (isProcess()) views.setProcessResolvedHidden(hideResolved.checked);
    else hideResolvedElsewhere = hideResolved.checked;
    filtersChanged();
  });
  reset.addEventListener("click", () => {
    search.value = kind.value = state.value = "";
    if (isProcess()) {
      hideResolved.checked = true;
      views.setProcessResolvedHidden(true);
      toggleBacklog(false);
    } else {
      hideResolvedElsewhere = hideResolved.checked = false;
    }
    if (!isDesign() && !isProcess() && backlogCollapsed) {
      toggleBacklog(false);
      saveSettings();
    }
    filtersChanged();
  });
  relationMode.addEventListener("change", () => {
    if (!isProcess()) sharedRelationMode = relationMode.value;
    saveSettings();
  });
  document.querySelector(".minimap").addEventListener("toggle", saveSettings);
  function fitFilterResults(ids) {
    camera.fitCards(ids);
    filterMenu.open = false;
    filterMenu.firstElementChild.focus({preventScroll: true});
  }
  timelineResults.addEventListener("click", () => fitFilterResults(timelineIds));
  backlogResults.addEventListener("click", () => {
    if (isProcess() && isCollapsed()) {
      toggleBacklog(false);
      applyFilters();
    }
    fitFilterResults(backlogIds);
  });
  toggleUnassigned.addEventListener("click", () => {
    const collapsed = !isCollapsed();
    if (collapsed) for (const id of views.backlog()) revealed.delete(id);
    toggleBacklog(collapsed);
    applyFilters();
    if (collapsed) camera.fitAll();
    else if (backlogIds.length) camera.fitCards(backlogIds);
  });
  goBacklog.addEventListener("click", () => {
    toggleBacklog(false);
    applyFilters();
    camera.fitCards(backlogIds);
    saveSettings();
  });
  backlogToggle?.addEventListener("change", () => {
    toggleBacklog(backlogToggle.checked);
    filtersChanged();
    saveSettings();
  });
  document.addEventListener("storm:focus", ({detail}) => {
    focused = new Set(detail);
    if ((isDesign() || isProcess()) && detail.some(id => views.backlog().has(id))) toggleBacklog(false);
    applyFilters();
  });
  document.addEventListener("storm:reveal", ({detail}) => {
    const ids = typeof detail === "string" ? [detail] : detail;
    if (ids.some(id => views.backlog().has(id))) toggleBacklog(false);
    for (const id of ids) revealed.add(id);
    applyFilters();
  });

  document.addEventListener("keydown", event => {
    if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey || event.isComposing) return;
    if (event.key === "Escape") {
      const open = event.target.closest(".popover[open]") || document.querySelector(".popover[open]");
      if (selection.clearSelection(true)) event.preventDefault();
      else if (open) {
        open.open = false;
        open.firstElementChild.focus({preventScroll: true});
      } else if (find("focus-mode").getAttribute("aria-pressed") === "true") {
        selection.setFocus(false);
      } else if (search.value && document.activeElement === search) {
        search.value = "";
        filtersChanged();
      }
      return;
    }
    if (event.target.closest("input,textarea,select,[contenteditable]")) return;
    if (event.key === "/") {
      event.preventDefault();
      search.focus();
    } else if (event.key.toLowerCase() === "f") {
      find("focus-mode").click();
    }
  });
  const popovers = [...document.querySelectorAll(".popover")];
  for (const popover of popovers) {
    popover.addEventListener("toggle", () => {
      if (popover.open) {
        for (const other of popovers) if (other !== popover) other.open = false;
      }
    });
  }
  document.addEventListener("pointerdown", event => {
    for (const popover of popovers) {
      if (popover.open && !popover.contains(event.target) && popover.id !== "context-panel") {
        popover.open = false;
      }
    }
  });
  const guide = find("board-guide");
  let lanes = [], steps = [];
  function rebuildGuide() {
    guide.replaceChildren();
    lanes = [...document.querySelectorAll(".lane")].map(node => ({
      y: Number(node.dataset.y), height: Number(node.dataset.height),
      label: node.dataset.lane || "Main flow",
    }));
    const backlog = find("backlog");
    if (backlog && !isDesign() && !isProcess()) {
      lanes.push({y: Number.parseFloat(backlog.style.top), height: 32, label: "Backlog"});
    }
    steps = [...document.querySelectorAll(".step")].map(node => ({
      x: Number(node.dataset.x), width: Number(node.dataset.width),
      label: "Step " + node.dataset.step,
    }));
    for (const [items, name] of [[lanes, "lane-tag"], [steps, "step-tag"]]) {
      for (const item of items) {
        item.tag = document.createElement("span");
        item.tag.textContent = item.label;
        item.tag.className = name;
        guide.append(item.tag);
      }
    }
  }

  function showGuide({x, y, scale}) {
    const narrow = innerWidth <= 700;
    const top = document.querySelector(".topbar").getBoundingClientRect().bottom + 8;
    const labels = scale < .55;
    const showLanes = labels || (!narrow && x < 5);
    const showSteps = labels || (!narrow && y < top);
    viewport.classList.toggle("guide-steps", showSteps);
    viewport.classList.toggle("guide-lanes", showLanes);
    const useGutter = x >= 106 && labels;
    let lastY = -Infinity;
    for (const lane of lanes) {
      const row = y + lane.y * scale;
      const rowEnd = row + lane.height * scale;
      const position = Math.max(row, top + (showSteps ? 20 : 0));
      lane.tag.hidden = !showLanes || position >= rowEnd || position > innerHeight - 78 || position - lastY < 16;
      if (!lane.tag.hidden) {
        lane.tag.style.transform = `translate(${useGutter ? Math.max(12, x - 100) : 10}px, ${position}px)`;
        lastY = position;
      }
    }
    let lastX = -Infinity;
    for (const step of steps) {
      const column = x + step.x * scale;
      const right = column + step.width * scale;
      const labelX = Math.max(column, 8);
      const text = step.width * scale < 57 ? step.label.replace("Step ", "") : step.label;
      step.tag.hidden = !showSteps || right <= labelX || labelX > innerWidth - 28
        || labelX - lastX < 31;
      if (!step.tag.hidden) {
        if (step.tag.textContent !== text) step.tag.textContent = text;
        step.tag.style.transform = `translate(${labelX}px, ${Math.max(y - (labels ? 10 : 0), top)}px)`;
        lastX = labelX;
      }
    }
  }
  viewport.addEventListener("storm:view", event => showGuide(event.detail));
  document.addEventListener("storm:board", () => {
    revealed.clear();
    hideResolved.checked = isProcess() ? views.processResolvedHidden() : hideResolvedElsewhere;
    if (!isDesign() && !isProcess()) setBacklogCollapsed(backlogCollapsed);
    rebuildGuide();
    showGuide(camera.getView());
    applyFilters();
  });
  rebuildGuide();
  showGuide(camera.getView());
  applyFilters();
  views.start();
})();
