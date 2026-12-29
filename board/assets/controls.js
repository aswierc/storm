(() => {
  const {
    notes, definitions, occurrences, scenarios, definition
  } = window.stormData;
  const exactIds = new Map([...definitions.keys(), ...occurrences.keys()].map(id => [id.toLocaleLowerCase("en"), id]));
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
  const processFilterKey = settingsKey + ":process:" + window.stormData.stage;
  const world = find("world");
  const legend = document.querySelector(".legend");
  const legendKey = settingsKey + ":legend";
  const legendTypes = [...legend.querySelectorAll("[data-legend-kind]")].map(button => {
    const swatch = button.querySelector("code");
    return {button, swatch, defaultColor: swatch.style.backgroundColor};
  });
  const definitionText = new Map([...definitions.values()].map(card => [card.id,
    [card.id, card.text, card.definition, card.source, card.note, card.lane].filter(Boolean).join(" ")
  ]));
  const corpus = new Map([...definitionText, ...[...occurrences.values()].map(item => [item.id, [
    item.id, definitionText.get(item.cardId), scenarios.get(item.scenarioId).name, item.note, item.lane,
    item.example && JSON.stringify(item.example)
  ].filter(Boolean).join(" ")])].map(([id, value]) => [id, value.toLocaleLowerCase("en")]));
  const searchSummary = document.createElement("output");
  searchSummary.className = "search-summary sr-only";
  searchSummary.setAttribute("aria-live", "polite");
  searchForm.append(searchSummary);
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
  let filterScope = "shared";
  const filtersByScope = new Map();
  let visibleByKind = new Map();
  let legendHighlights = [];

  function countOf(count, singular, plural) {
    return count + " " + (count === 1 ? singular : plural);
  }

  function storage(action, fallback) {
    try {
      return action();
    } catch {
      return fallback;
    }
  }

  function showLegendKind(kind) {
    for (const note of legendHighlights) note.classList.remove("legend-highlight");
    legendHighlights = legend.open ? visibleByKind.get(kind) || [] : [];
    if (legendHighlights.length) world.dataset.legendKind = kind;
    else delete world.dataset.legendKind;
    for (const note of legendHighlights) note.classList.add("legend-highlight");
  }

  function updateLegend() {
    for (const {button, swatch, defaultColor} of legendTypes) {
      const entries = visibleByKind.get(button.dataset.legendKind) || [];
      button.closest("li").hidden = visibleByKind.size > 0 && !entries.length;
      if (!legend.open) continue;
      const sample = entries.find(note => note.classList.contains("design-rule")) ||
        entries.find(note => note.dataset.state !== "resolved") || entries[0];
      swatch.style.backgroundColor = sample
        ? getComputedStyle(sample.firstElementChild).backgroundColor : defaultColor;
    }
  }

  function saveSettings() {
    storage(() => localStorage.setItem(settingsKey, JSON.stringify({
      relationMode: sharedRelationMode,
      minimap: document.querySelector(".minimap").open,
      backlogCollapsed,
    })));
  }

  function rememberFilters() {
    const filters = {kind: kind.value, state: state.value};
    filtersByScope.set(filterScope, filters);
    if (filterScope !== "shared") {
      storage(() => localStorage.setItem(processFilterKey + ":" + filterScope, JSON.stringify(filters)));
    }
  }

  function restoreFilters() {
    const scope = views.filterScope();
    if (scope === filterScope) return;
    rememberFilters();
    filterScope = scope;
    const saved = filtersByScope.get(scope) ?? (scope === "shared" ? null
      : storage(() => JSON.parse(localStorage.getItem(processFilterKey + ":" + scope)), null));
    for (const [field, value] of [[kind, saved?.kind], [state, saved?.state]]) {
      field.value = [...field.options].some(option => option.value === value) ? value : "";
    }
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
    showLegendKind();
    visibleByKind = new Map();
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
    const exact = query && (corpus.has(query) ? query : exactIds.get(folded));
    const visible = new Set();
    timelineIds = [];
    backlogIds = [];
    matchingBacklogIds = [];
    results = [];
    let hasOutsideResults = false;
    let definitionMatches = 0, occurrenceMatches = 0;
    resultIndex = -1;
    searchForm.classList.toggle("searching", Boolean(query));
    const matchesId = id => {
      if (!query) return true;
      if (exact) return exact === id || (definitions.has(exact) && occurrences.get(id)?.cardId === exact);
      return corpus.get(id).includes(folded);
    };
    const filtered = card => (!kind.value || kind.value === card.kind) && (!state.value || state.value === card.status);
    for (const [id, note] of notes) {
      if (!members.has(id)) {
        note.hidden = true;
        continue;
      }
      const card = definition(id);
      const inBacklog = parked.has(id);
      const historical = card.kind === "hotspot" && card.status === "resolved";
      const hiddenResolved = hideResolved.checked && historical && !(process && query && resolved.has(id));
      const coverage = !views.isProcessModel() || window.stormDesign?.matches(id) !== false;
      const matches = filtered(card) && matchesId(id) && !hiddenResolved && coverage;
      const forced = revealed.has(id) || focused.has(id);
      if (inBacklog && (matches || forced)) matchingBacklogIds.push(id);
      const hiddenBySectionCollapse = sectionToggle && collapsed && inBacklog;
      const shown = !hiddenBySectionCollapse && (forced ||
        (matches && (!collapsed || !inBacklog || exact === id)));
      note.hidden = !shown;
      if (shown) {
        visible.add(id);
        if (!visibleByKind.has(card.kind)) visibleByKind.set(card.kind, []);
        visibleByKind.get(card.kind).push(note);
        (inBacklog ? backlogIds : timelineIds).push(id);
      }
    }
    if (query) {
      // Scan text across the model while only mounting the active view's notes.
      for (const id of corpus.keys()) {
        if (!matchesId(id)) continue;
        const card = definition(id);
        const historical = card.kind === "hotspot" && card.status === "resolved";
        const matches = filtered(card) && (!hideResolved.checked || !historical || (process && resolved.has(id)));
        if (members.has(id)) {
          if (!visible.has(id) && !(sectionToggle && parked.has(id) && matches)) continue;
        } else {
          if (!matches) continue;
          hasOutsideResults = true;
        }
        results.push(id);
        if (occurrences.has(id)) occurrenceMatches++;
        else definitionMatches++;
      }
    }
    const matchesSummary = countOf(definitionMatches, "definition", "definitions") + " · " +
      countOf(occurrenceMatches, "occurrence", "occurrences");
    searchSummary.textContent = query ? (scenarios.size ? matchesSummary : countOf(results.length, "card", "cards")) : "";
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
    if (scenarios.size) {
      const shown = [...visible];
      const definitionsShown = new Set(shown.map(id => definition(id).id)).size;
      const occurrencesShown = shown.filter(id => occurrences.has(id)).length;
      count.textContent = views.isOccurrenceView()
        ? `${occurrencesShown} / ${members.size} occurrences · ${definitionsShown} definitions`
        : `${definitionsShown} / ${members.size} definitions`;
      const page = views.scenarioPage();
      if (page) count.textContent += ` · Page ${page[0]} / ${page[1]}`;
      count.title = `Workshop total: ${definitions.size} definitions · ${occurrences.size} occurrences`;
    }
    const empty = find("empty");
    empty.hidden = visible.size > 0;
    const activeFilters = query || kind.value || state.value || (!process && hideResolved.checked);
    if (query && !visible.size && hasOutsideResults) {
      empty.firstElementChild.textContent = scenarios.size
        ? `${matchesSummary} match elsewhere. Press Enter to open one.`
        : "Matches in Overview. Press Enter to open one.";
    } else if (sectionToggle && collapsed && !visible.size && results.length) {
      empty.firstElementChild.textContent = `Matches in ${parkedLabel}. Press Enter to open one.`;
    } else if (views.isOccurrenceView() && !members.size) {
      empty.firstElementChild.textContent = "No occurrences in this scenario.";
    } else if (!members.size && views.isProcessModel()) {
      empty.firstElementChild.textContent = "Record confirmed general process links between definitions to build this view.";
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
    filterCount.textContent = `${visible.size} of ${members.size} ${views.isOccurrenceView() ? "occurrences" : "cards"} shown`;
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
    updateLegend();
  }

  function filtersChanged() {
    revealed.clear();
    rememberFilters();
    applyFilters();
  }

  function cycleResults(reverse) {
    if (!results.length) return;
    if (scenarios.size && resultIndex < 0 && !reverse) {
      resultIndex = results.findIndex(id => views.membership().has(id));
      if (resultIndex < 0) resultIndex = 0;
    } else {
      resultIndex = resultIndex < 0 && reverse ? results.length - 1
        : (resultIndex + (reverse ? -1 : 1) + results.length) % results.length;
    }
    const id = results[resultIndex];
    views.openCard(id, views.current(), {updateURL: scenarios.size ? true : undefined});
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

  legend.open = storage(() => localStorage.getItem(legendKey) === "open", false);
  legend.addEventListener("toggle", () => {
    storage(() => localStorage.setItem(legendKey, legend.open ? "open" : "closed"));
    if (legend.open) updateLegend();
    else showLegendKind();
  });
  for (const {button} of legendTypes) {
    const legendKind = button.dataset.legendKind;
    const show = () => showLegendKind(legendKind);
    const clear = () => {
      if (world.dataset.legendKind === legendKind) showLegendKind();
    };
    button.addEventListener("pointerenter", event => {
      if (event.pointerType !== "touch") show();
    });
    button.addEventListener("pointerleave", () => {
      if (!button.matches(":focus-visible")) clear();
    });
    button.addEventListener("focus", () => {
      if (button.matches(":focus-visible")) show();
    });
    button.addEventListener("blur", clear);
    button.addEventListener("click", show);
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
    if (views.isProcessModel()) window.stormDesign?.reset();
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
  document.addEventListener("storm:coverage", filtersChanged);

  document.addEventListener("keydown", event => {
    if (document.body.classList.contains("show-context-map") || event.defaultPrevented ||
      event.metaKey || event.ctrlKey || event.altKey || event.isComposing) return;
    if (event.key === "Escape") {
      const open = event.target.closest(".popover[open], .legend[open]") || document.querySelector(".popover[open]");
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
    restoreFilters();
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
