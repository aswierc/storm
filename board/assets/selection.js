(() => {
  const {
    notes, focusIds, kinds, statuses, definition, definitions: byId, occurrences, scenarios,
    usedIn, childrenOf, parentsOf, local, global, cardsByContext, exampleText,
    scenarioContext = {}, stageLabels = {}, refinementsResolved = {}, designExamples = {}, designExampleRefinementIds = []
  } = window.stormData;

  function edgesById(id) {
    return occurrences.has(id) ? local : global;
  }

  function relatedTo(ids) {
    const near = new Set(ids);
    for (const id of ids) {
      const edges = edgesById(id);
      for (const edge of edges.incoming.get(id) || []) near.add(edge.from);
      for (const edge of edges.outgoing.get(id) || []) near.add(edge.to);
    }
    return near;
  }

  const views = window.stormViews;
  const camera = window.stormViewport;
  const connections = window.stormConnections;
  const viewport = document.getElementById("viewport");
  const inspector = document.getElementById("inspector");
  const content = document.getElementById("inspector-body");
  const heading = document.getElementById("inspector-title");
  const copyLink = document.getElementById("copy-card-link");
  const copyLabel = copyLink.querySelector("span");
  const linkFallback = document.getElementById("card-link-fallback");
  const linkAddress = document.getElementById("card-link-address");
  const linkStatus = document.getElementById("card-link-status");
  const showIn = document.getElementById("show-in-view");
  const focusMode = document.getElementById("focus-mode");
  const seeds = new Set(focusIds);
  let selected = null;
  let selectedAggregate = null;
  let previousView = null;
  let copyAttempt = 0;
  let copyTimer;

  function resetCopyLink() {
    copyAttempt++;
    clearTimeout(copyTimer);
    copyLabel.textContent = "Copy link";
    linkStatus.textContent = "";
    linkFallback.hidden = true;
    linkAddress.value = "";
  }

  function updateCardFragment(previous, next) {
    const key = views.current();
    const previousLink = key === "design" && selectedAggregate
      ? views.designFragment(previous, selectedAggregate)
      : views.fragment(key, previous);
    if (previous && location.hash === previousLink) {
      views.withFragment(key, next, "replaceState");
    }
  }

  showIn.addEventListener("change", () => {
    if (selected && showIn.value) views.openCard(definition(selected).id, showIn.value, {updateURL: true});
  });

  copyLink.addEventListener("click", async () => {
    if (selected === null) return;
    resetCopyLink();
    const attempt = copyAttempt;
    const url = new URL(location.href);
    url.hash = selectedAggregate && views.current() === "design"
      ? views.designFragment(selected, selectedAggregate)
      : views.fragment(views.current(), selected);
    url.username = url.password = url.search = "";
    try {
      await navigator.clipboard.writeText(url.href);
    } catch {
      if (attempt !== copyAttempt) return;
      linkFallback.hidden = false;
      linkAddress.value = url.href;
      linkAddress.focus();
      linkAddress.select();
      return;
    }
    if (attempt !== copyAttempt) return;
    copyLabel.textContent = "Copied";
    linkStatus.textContent = "Card link copied";
    copyTimer = setTimeout(resetCopyLink, 1800);
  });

  function element(tag, text, className) {
    const node = document.createElement(tag);
    node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function listSection(title, items, className = "") {
    if (!items.length) return;
    const list = element("ul", "", className);
    list.append(...items);
    content.append(element("h3", title), list);
  }

  function definitionLink(id, view = views.current()) {
    const card = definition(id);
    const text = card.id;
    const link = element("a", text);
    const key = views.cardView(view, id);
    link.href = views.fragment(key, id);
    link.title = card.text;
    link.dataset.linkCard = id;
    link.dataset.linkView = key;
    return link;
  }

  function scenarioLink(id) {
    const scenario = scenarios.get(id);
    const link = element("a", id + " · " + scenario.name);
    link.href = views.fragment("process", null, id);
    link.dataset.openScenario = id;
    return link;
  }

  function relationList(id, edges, direction, prefix = "", title = "") {
    const items = (edges || []).map(edge => {
      const other = edge[direction];
      const item = element("li");
      const link = definitionLink(other);
      const shortId = definition(id).id;
      if (direction === "from") item.append(link, " → " + shortId);
      else item.append(shortId + " → ", link);
      const occurrence = occurrences.get(other);
      const relation = (scenarios.size || views.current() === "process") ? edge.relation : "";
      if (occurrence) {
        item.append(element("span", occurrence.step ? "Step " + occurrence.step : occurrence.id, "relation-occurrence"));
      }
      item.append(element("small", [edge.label, relation, statuses[edge.status]].filter(Boolean).join(" · ")));
      return item;
    });
    listSection(title || prefix + (direction === "from" ? "Incoming relations" : "Outgoing relations"), items);
  }

  function field(fields, name, value) {
    if (value === undefined || !String(value).trim()) return;
    fields.append(element("dt", name), element("dd", String(value)));
  }

  function occurrenceDetails(occurrence) {
    const title = element("h3", "Current occurrence");
    const context = element("p", "", "occurrence-context");
    context.append(scenarioLink(occurrence.scenarioId));
    const fields = element("dl");
    field(fields, "Occurrence", occurrence.id);
    field(fields, "Local status", statuses[occurrence.status]);
    field(fields, "Swimlane", occurrence.lane);
    field(fields, "Step", occurrence.step);
    field(fields, "Local note", occurrence.note);
    content.append(title, context, fields);
    const examples = exampleText(occurrence.example);
    if (examples.length) {
      const table = element("dl", "", "example-data");
      for (const [label, value] of examples) field(table, label, value === "" ? '""' : value);
      content.append(element("h3", "Local example"), table);
    }
  }

  const exampleRefinements = new Set(designExampleRefinementIds);

  function isBusinessExample(refinement, definitionId) {
    return exampleRefinements.has(refinement.id) &&
      occurrences.get(refinement.exampleOccurrenceId)?.cardId === definitionId;
  }

  function appendUsedIn(card, currentOccurrence, designCommand, designEvent = false) {
    const items = usedIn.get(card.id) || [];
    if (!items.length) return;
    const groups = new Map();
    for (const occurrence of items) {
      if (!groups.has(occurrence.scenarioId)) groups.set(occurrence.scenarioId, []);
      groups.get(occurrence.scenarioId).push(occurrence);
    }
    const originalExamples = new Map();
    if (designEvent) {
      for (const refinement of parentsOf.get(card.id) || []) {
        if (!isBusinessExample(refinement, card.id)) continue;
        const occurrenceId = refinement.exampleOccurrenceId;
        if (!originalExamples.has(occurrenceId)) originalExamples.set(occurrenceId, new Set());
        originalExamples.get(occurrenceId).add(refinement.parentCardId);
      }
    }
    const rows = [];
    for (const [id, occurrences] of groups) {
      const item = element("li");
      const list = element("ul");
      for (const occurrence of occurrences) {
        const row = element("li", "", "used-in-occurrence");
        const caption = [occurrence.step ? "Step " + occurrence.step : "", occurrence.id].filter(Boolean).join(" · ");
        const link = definitionLink(occurrence.id);
        link.textContent = caption;
        if (occurrence.id === currentOccurrence?.id) link.setAttribute("aria-current", "true");
        row.append(link);
        if (designEvent && occurrence.status) row.append(element("small", statuses[occurrence.status]));
        if (designCommand || designEvent) {
          const values = exampleText(occurrence.example);
          const summary = Object.entries(occurrence.example || {}).find(([key, value]) =>
            /^(summary|caption)$/i.test(key) && typeof value === "string" && value.trim());
          const example = summary?.[1] || values.slice(0, 2).map(([name, value]) => name + " · " + value).join(" · ");
          if (example) row.append(element("small", example, "occurrence-example"));
        }
        if (occurrence.note) row.append(element("small", occurrence.note));
        for (const parentId of originalExamples.get(occurrence.id) || []) {
          const parent = byId.get(parentId);
          const link = definitionLink(parentId, "big-picture");
          link.textContent = parentId + " · " + parent.text;
          const representation = views.hasCard("big-picture", parentId) ? "Big Picture" : "Overview";
          const original = element("small", representation + " · ", "historical-example");
          original.append(link, " · " + statuses[parent.status]);
          row.append(original);
        }
        list.append(row);
      }
      const scenario = scenarios.get(id);
      const count = occurrences.length;
      item.append(scenarioLink(id), element("small", designEvent ? statuses[scenario.status] :
        [stageLabels[scenario.stage] || scenario.stage, count + (count === 1 ? " occurrence" : " occurrences")].join(" · ")), list);
      rows.push(item);
    }
    const title = designEvent ? "Business examples" : designCommand ? "Used in scenarios" : "Used in";
    listSection(title, rows, designEvent ? "business-examples" : "used-in");
  }

  function appendRefinement(refinement, parent) {
    const item = element("li");
    if (parent) {
      const link = definitionLink(refinement.parentCardId);
      link.textContent += " · " + byId.get(refinement.parentCardId).text;
      item.append(link);
    } else if (refinement.scenarioId) item.append(scenarioLink(refinement.scenarioId));
    else item.append(element("strong", refinement.id));
    const caption = [refinement.id, statuses[refinement.status], refinement.note].filter(Boolean).join(" · ");
    item.append(element("small", caption));
    const namedChildren = [...(refinement.childCardIds || []), ...(refinement.childOccurrenceIds || [])];
    const members = namedChildren.length ? namedChildren : refinementsResolved[refinement.id] || [];
    if (!parent && members.length) {
      const list = element("ul");
      for (const id of members) {
        const row = element("li");
        const link = definitionLink(id);
        const card = definition(id);
        link.textContent = [card.id, card.text, occurrences.has(id) ? id : ""].filter(Boolean).join(" · ");
        row.append(link);
        list.append(row);
      }
      item.append(list);
    }
    return item;
  }

  function refinementApplies(refinement, occurrence) {
    if (!occurrence) return true;
    if (refinement.scenarioId && refinement.scenarioId !== occurrence.scenarioId) return false;
    const scoped = (refinement.childOccurrenceIds || []).some(id => occurrences.get(id).cardId === occurrence.cardId);
    return !scoped || refinement.childOccurrenceIds.includes(occurrence.id) ||
      (refinement.childCardIds || []).includes(occurrence.cardId);
  }

  function relatedRules(card) {
    const uniqueRules = new Map();
    const ruleKinds = new Set(["requirement", "invariant", "decision"]);
    const neighbors = relatedTo([card.id]);
    for (const id of neighbors) {
      if (id !== card.id && ruleKinds.has(byId.get(id)?.kind)) uniqueRules.set(id, new Set());
    }
    for (const id of neighbors) {
      if (id === card.id || byId.get(id)?.kind !== "aggregate") continue;
      for (const candidate of relatedTo([id])) {
        if (candidate === card.id || !ruleKinds.has(byId.get(candidate)?.kind)) continue;
        if (!uniqueRules.has(candidate)) uniqueRules.set(candidate, new Set());
        uniqueRules.get(candidate).add(id);
      }
    }
    const items = [...uniqueRules].map(([id, via]) => {
      const row = element("li");
      row.append(definitionLink(id), " " + byId.get(id).text,
        element("small", [statuses[byId.get(id).status], via.size && "via " + [...via].join(", ")]
          .filter(Boolean).join(" · ")));
      return row;
    });
    listSection("Related rules and decisions", items);
  }

  function linkedScenarios(card) {
    const related = new Set();
    if (card.kind === "aggregate") {
      for (const id of relatedTo([card.id])) {
        for (const item of usedIn.get(id) || []) related.add(item.scenarioId);
      }
    }
    if (card.kind === "context") {
      for (const definition of cardsByContext.get(card.id) || []) {
        for (const item of usedIn.get(definition.id) || []) related.add(item.scenarioId);
      }
    }
    const items = [...related].map(id => {
      const row = element("li");
      row.append(scenarioLink(id));
      return row;
    });
    listSection("Related scenarios", items);
    if (card.kind !== "context") return;
    const crossings = [];
    for (const [id, edges] of Object.entries(scenarioContext)) {
      for (const edge of edges) {
        if (edge.fromContextId !== card.id && edge.toContextId !== card.id) continue;
        const row = element("li");
        row.append(scenarioLink(id), element("small",
          [byId.get(edge.fromContextId).text + " → " + byId.get(edge.toContextId).text,
            edge.label, statuses[edge.status]].filter(Boolean).join(" · ")));
        crossings.push(row);
      }
    }
    listSection("Context crossings", crossings);
  }

  function showDetails(id) {
    const card = definition(id);
    const occurrence = occurrences.get(id);
    const [kindLabel, color] = kinds[card.kind];
    const type = notes.get(id).classList.contains("design-rule") ? "Business Rule" : kindLabel;
    const chip = element("code", card.id);
    chip.style.setProperty("--paper", color);
    chip.title = card.id;
    heading.replaceChildren(chip, type);
    const status = element("span", statuses[card.status], "status " + card.status);
    const fields = element("dl");
    fields.append(element("dt", "Status"), element("dd", "", "card-state"));
    fields.lastElementChild.append(status);
    if (!occurrence) {
      field(fields, "Swimlane", card.lane);
      field(fields, "Step", card.step);
    }
    field(fields, "Origin", stageLabels[card.originStage] || card.originStage);
    field(fields, "Source", card.source);
    field(fields, "Notes", card.note);
    content.replaceChildren(element("p", card.text, "full-text"));
    if (card.kind === "context") {
      const location = window.stormContext.nodeLink(card.id);
      if (location) {
        const mapLink = element("a", "View on context map ↗", "context-card-map-link");
        mapLink.href = location;
        content.append(mapLink);
      }
    }
    if (card.contextId) {
      const link = element("a", byId.get(card.contextId).text);
      link.href = views.fragment("context", card.contextId);
      fields.append(element("dt", "Context"), element("dd"));
      fields.lastElementChild.append(link);
    }
    const designCommand = scenarios.size && card.kind === "command" && views.current() === "design";
    const designEvent = card.kind === "event" && views.current() === "design";
    const processCommand = card.kind === "command" && views.current() === "process"
      && (occurrence || views.isProcessModel());
    let designSection = null;
    if (processCommand) {
      designSection = window.stormDesign?.designSection(card.id, {occurrence: Boolean(occurrence)});
      if (designSection) content.append(designSection);
    }
    if (designCommand) {
      const processSection = window.stormDesign?.processSection(card.id);
      if (processSection) content.append(processSection);
    }
    if (card.definition) content.append(element("p", card.definition, "card-definition"));
    if (designCommand) appendUsedIn(card, occurrence, true);
    content.append(fields);
    if (occurrence) {
      occurrenceDetails(occurrence);
      relationList(id, local.incoming.get(id), "from", "Local · ");
      relationList(id, local.outgoing.get(id), "to", "Local · ");
    }
    if (!designCommand) appendUsedIn(card, occurrence, false, designEvent);
    if (designCommand) {
      designSection = window.stormDesign?.designSection(card.id, {inDesign: true});
      if (designSection) content.append(designSection);
    }
    linkedScenarios(card);
    const refinements = (childrenOf.get(card.id) || []).map(item => appendRefinement(item, false));
    listSection("Refinements", refinements);
    const parents = (parentsOf.get(card.id) || [])
      .filter(item => (!designEvent || !isBusinessExample(item, card.id)) && refinementApplies(item, occurrence))
      .map(item => appendRefinement(item, true));
    listSection("Refines", parents);
    if (scenarios.size && !designSection) relatedRules(card);
    for (const [direction, byDirection] of [["from", global.incoming], ["to", global.outgoing]]) {
      const edges = byDirection.get(card.id) || [];
      if (views.current() === "design") {
        const isHistorical = edge => Object.hasOwn(designExamples, edge[direction]);
        relationList(card.id, edges.filter(edge => !isHistorical(edge)), direction);
        relationList(card.id, edges.filter(isHistorical), direction, "",
          direction === "from" ? "From historical examples" : "To historical examples");
      } else {
        relationList(card.id, edges, direction, occurrence ? "Global · " : "");
      }
    }
    const options = [new Option("Show in…", "")];
    for (const key of views.viewsFor(card.id)) {
      if (key !== views.current() || (key === "process" && occurrence)) {
        const label = key === "process" && scenarios.size ? "Process Model" : views.viewNames[key];
        options.push(new Option(label, key));
      }
    }
    showIn.replaceChildren(...options);
    showIn.parentElement.hidden = options.length === 1;
    inspector.hidden = false;
    content.scrollTop = 0;
  }

  function updateHighlights() {
    const context = window.stormDesign?.contextFor(selected, selectedAggregate);
    const selectedRelated = context?.cards || (selected ? relatedTo([selected]) : new Set());
    for (const boundary of viewport.querySelectorAll(".aggregate-boundary")) {
      boundary.classList.toggle("design-context", boundary.dataset.aggregateId === context?.aggregateId);
    }
    const activeFocus = focusMode.getAttribute("aria-pressed") === "true";
    const highlighted = selected || activeFocus;
    const focusSeeds = activeFocus ? boardSeeds() : new Set();
    const focusRelated = activeFocus ? onBoardFocus() : new Set();
    const bright = new Set([...selectedRelated, ...focusRelated]);
    for (const [id, note] of notes) {
      note.classList.toggle("selected", id === selected);
      note.classList.toggle("related", selectedRelated.has(id) && id !== selected);
      note.classList.toggle("focus-seed", activeFocus && focusSeeds.has(id));
      note.classList.toggle("dimmed", Boolean(highlighted && !bright.has(id)));
      note.classList.toggle("outside-focus", activeFocus && !bright.has(id));
      note.firstElementChild.setAttribute("aria-pressed", String(id === selected));
    }
    camera.setFitSelection(selected ? selectedRelated : activeFocus ? focusRelated : new Set());
    connections.setSelection(selected ? new Set([selected, ...(context?.aggregateId ? [context.aggregateId] : [])])
      : focusSeeds);
  }

  function bridgeFit(id, context) {
    if (!context?.aggregateId) return [id];
    const frame = [id, context.aggregateId];
    const bounds = key => {
      const note = notes.get(key);
      const x = Number(note.dataset.x), y = Number(note.dataset.y);
      return [x, y, x + note.offsetWidth, y + note.offsetHeight];
    };
    for (const invariant of context.invariants) {
      if (notes.get(invariant)?.hidden) continue;
      const areas = [...frame, invariant].map(bounds);
      const width = Math.max(...areas.map(rect => rect[2])) - Math.min(...areas.map(rect => rect[0]));
      const height = Math.max(...areas.map(rect => rect[3])) - Math.min(...areas.map(rect => rect[1]));
      if (width <= 850 && height <= 540) frame.push(invariant);
    }
    return frame;
  }

  function select(id, {jump = false, focus = false, reveal = true, syncURL = true,
                       aggregateId = null, fitDesign = false} = {}) {
    if (!views.membership().has(id)) return;
    const context = window.stormDesign?.contextFor(id, aggregateId);
    const toReveal = [id];
    if (fitDesign && context?.aggregateId) toReveal.push(context.aggregateId);
    const hidden = toReveal.filter(key => notes.get(key)?.hidden);
    if (hidden.length) document.dispatchEvent(new CustomEvent("storm:reveal", {detail: hidden}));
    if (selected !== id || selectedAggregate !== aggregateId) resetCopyLink();
    if (syncURL) updateCardFragment(selected, id);
    selected = id;
    selectedAggregate = context?.aggregateId === aggregateId ? aggregateId : null;
    views.recordOccurrence(id);
    showDetails(id);
    updateHighlights();
    if (fitDesign && context?.aggregateId) camera.fitCards(bridgeFit(id, context));
    else if (jump) camera.jumpTo(id);
    else if (reveal) camera.revealCard(id);
    if (focus) document.getElementById("close-inspector").focus({preventScroll: true});
  }

  function clearSelection(restoreFocus = false, syncURL = true) {
    if (selected === null) return false;
    const note = notes.get(selected);
    if (syncURL) updateCardFragment(selected, null);
    selected = null;
    selectedAggregate = null;
    resetCopyLink();
    inspector.hidden = true;
    updateHighlights();
    if (restoreFocus && note && !note.hidden) note.firstElementChild.focus({preventScroll: true});
    return true;
  }

  function boardSeeds() {
    const members = views.membership();
    const exact = [...seeds].filter(id => occurrences.has(id) && members.has(id));
    if (exact.length) return new Set(exact);
    const candidates = new Set();
    for (const id of members) {
      if (seeds.has(id) || seeds.has(occurrences.get(id)?.cardId)) candidates.add(id);
    }
    if (candidates.size) return candidates;
    for (const id of members) {
      if (seeds.has(occurrences.get(id)?.scenarioId)) candidates.add(id);
    }
    return candidates;
  }

  function onBoardFocus() {
    const visibleSeeds = boardSeeds();
    const related = relatedTo(visibleSeeds);
    if (views.current() === "process" && views.processResolvedHidden()) {
      for (const id of views.processResolved()) {
        if (!visibleSeeds.has(id)) related.delete(id);
      }
    }
    return related;
  }

  function goToFocus() {
    document.getElementById("context-panel").open = false;
    if (!onBoardFocus().size) {
      const explicitOccurrence = [...seeds].find(id => occurrences.has(id));
      if (explicitOccurrence) return views.openCard(explicitOccurrence, "process", {updateURL: true});
      const scenario = [...seeds].find(id => scenarios.has(id));
      if (scenario) return views.openScenario(scenario);
      const card = [...seeds].find(id => byId.has(id));
      if (card) views.openCard(card, "overview");
      return;
    }
    clearSelection();
    const focus = [...onBoardFocus()];
    document.dispatchEvent(new CustomEvent("storm:reveal", {detail: focus}));
    camera.fitCards(focus);
  }

  function setFocus(active) {
    if (active && !onBoardFocus().size) return false;
    if (active) {
      previousView = camera.getView();
      focusMode.setAttribute("aria-pressed", "true");
      clearSelection();
      updateHighlights();
      document.dispatchEvent(new CustomEvent("storm:focus", {detail: [...onBoardFocus()]}));
      camera.fitCards(onBoardFocus());
    } else {
      focusMode.setAttribute("aria-pressed", "false");
      document.dispatchEvent(new CustomEvent("storm:focus", {detail: []}));
      updateHighlights();
      if (previousView) camera.setView(previousView);
      previousView = null;
    }
    return true;
  }

  function updateFocusButton() {
    focusMode.disabled = !onBoardFocus().size;
  }
  document.addEventListener("storm:board", () => {
    if (focusMode.getAttribute("aria-pressed") === "true") {
      previousView = null;
      setFocus(false);
    }
    updateFocusButton();
  });
  updateFocusButton();
  focusMode.addEventListener("click", () => setFocus(focusMode.getAttribute("aria-pressed") !== "true"));
  document.getElementById("go-focus")?.addEventListener("click", goToFocus);
  document.getElementById("close-inspector").addEventListener("click", () => clearSelection(true));
  document.addEventListener("click", event => {
    const anchor = event.target.closest('a[data-link-card], .focus-text a[href^="#card-"]');
    if (!anchor && event.target.closest(".focus-text a")) document.getElementById("context-panel").open = false;
    if (!anchor || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const context = anchor.closest("#context-panel");
    if (context) context.open = false;
    const id = anchor.dataset.linkCard || anchor.hash.slice(6);
    const currentOccurrence = occurrences.get(selected);
    if (occurrences.has(id) && currentOccurrence?.scenarioId === occurrences.get(id).scenarioId &&
        views.membership().has(id)) {
      select(id, {jump: true, focus: event.detail === 0, syncURL: false});
      views.withFragment("process", id, "pushState");
      return;
    }
    views.openCard(id, anchor.dataset.linkView || views.current(), {focus: event.detail === 0, updateURL: scenarios.size ? true : undefined});
  });
  viewport.addEventListener("click", event => {
    const button = event.target.closest(".note-hit");
    if (button && !viewport.classList.contains("space-pan")) {
      const id = button.parentElement.dataset.id;
      if (scenarios.size && views.current() === "design") {
        views.openCard(id, "design", {updateURL: true, jump: false, focus: event.detail === 0,
          aggregateId: id === selected ? selectedAggregate : null});
        return;
      }
      const occurrence = occurrences.has(id);
      select(id, {focus: event.detail === 0, syncURL: !occurrence});
      if (occurrence) views.withFragment("process", id, "pushState");
    } else if (!button && !viewport.classList.contains("space-pan")) {
      clearSelection();
    }
  });
  viewport.addEventListener("focusin", event => {
    const note = event.target.closest(".note");
    if (note && !viewport.classList.contains("dragging") && event.target.matches(":focus-visible")) {
      camera.revealCard(note.dataset.id);
    }
  });

  window.stormSelection = {
    select, clearSelection, setFocus,
    getSelected: () => selected,
    getAggregateId: () => selectedAggregate,
  };
})();
