(() => {
  const {cards, links, focusIds, kinds, statuses} = JSON.parse(document.getElementById("board-data").textContent);
  const byId = new Map(cards.map(card => [card.id, card]));
  const notes = new Map([...document.querySelectorAll(".note")].map(note => [note.dataset.id, note]));
  const incoming = new Map(cards.map(({id}) => [id, []]));
  const outgoing = new Map(cards.map(({id}) => [id, []]));
  links.forEach(edge => {
    incoming.get(edge.to).push(edge);
    outgoing.get(edge.from).push(edge);
  });
  const relatedTo = ids => {
    const near = new Set(ids);
    for (const id of ids) {
      incoming.get(id).forEach(edge => near.add(edge.from));
      outgoing.get(id).forEach(edge => near.add(edge.to));
    }
    return near;
  };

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
  const focusRelated = relatedTo(seeds);
  let selected = null;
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
    if (previous && location.hash === views.fragment(key, previous)) {
      views.withFragment(key, next, "replaceState");
    }
  }

  showIn.addEventListener("change", () => {
    if (selected && showIn.value) views.openCard(selected, showIn.value, {updateURL: true});
  });

  copyLink.addEventListener("click", async () => {
    if (selected === null) return;
    resetCopyLink();
    const attempt = copyAttempt;
    const url = new URL(location.href);
    url.hash = views.fragment(views.current(), selected);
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

  function relationList(id, edges, direction) {
    if (!edges.length) return;
    const list = document.createElement("ul");
    for (const edge of edges) {
      const other = edge[direction];
      const item = document.createElement("li");
      const link = element("a", other);
      const key = views.hasCard(views.current(), other) ? views.current() : "overview";
      link.href = views.fragment(key, other);
      link.dataset.linkCard = other;
      link.title = byId.get(other).text;
      if (direction === "from") item.append(link, " → " + id);
      else item.append(id + " → ", link);
      const relation = views.current() === "process" && edge.relation;
      item.append(element("small", [edge.label, relation, statuses[edge.status]].filter(Boolean).join(" · ")));
      list.append(item);
    }
    content.append(element("h3", direction === "from" ? "Incoming relations" : "Outgoing relations"), list);
  }

  function showDetails(id) {
    const card = byId.get(id);
    const [kindLabel, color] = kinds[card.kind];
    const type = notes.get(id).classList.contains("design-rule") ? "Business Rule" : kindLabel;
    const chip = element("code", id);
    chip.style.setProperty("--paper", color);
    chip.title = id;
    heading.replaceChildren(chip, type);
    const status = element("span", statuses[card.status], "status " + card.status);
    const fields = document.createElement("dl");
    fields.append(element("dt", "Status"), Object.assign(document.createElement("dd"), {className: "card-state"}));
    fields.lastElementChild.append(status);
    for (const [key, label] of [["lane", "Swimlane"], ["step", "Step"], ["source", "Source"], ["note", "Notes"]]) {
      if (card[key] !== undefined && String(card[key]).trim()) {
        fields.append(element("dt", label), element("dd", String(card[key])));
      }
    }
    content.replaceChildren(element("p", card.text, "full-text"), fields);
    relationList(id, incoming.get(id), "from");
    relationList(id, outgoing.get(id), "to");
    const options = [new Option("Show in…", "")];
    for (const key of views.viewsFor(id)) {
      if (key !== views.current()) options.push(new Option(views.viewNames[key], key));
    }
    showIn.replaceChildren(...options);
    showIn.parentElement.hidden = options.length === 1;
    content.scrollTop = 0;
    inspector.hidden = false;
  }

  function updateHighlights() {
    const selectedRelated = selected ? relatedTo([selected]) : new Set();
    const activeFocus = focusMode.getAttribute("aria-pressed") === "true";
    const highlighted = selected || activeFocus;
    const bright = new Set([...selectedRelated, ...(activeFocus ? focusRelated : [])]);
    for (const [id, note] of notes) {
      note.classList.toggle("selected", id === selected);
      note.classList.toggle("related", selectedRelated.has(id) && id !== selected);
      note.classList.toggle("focus-seed", activeFocus && seeds.has(id));
      note.classList.toggle("dimmed", Boolean(highlighted && !bright.has(id)));
      note.classList.toggle("outside-focus", activeFocus && !bright.has(id));
      note.firstElementChild.setAttribute("aria-pressed", String(id === selected));
    }
    camera.setFitSelection(selected ? selectedRelated : activeFocus ? focusRelated : new Set());
    connections.setSelection(selected ? new Set([selected]) : activeFocus ? seeds : new Set());
  }

  function select(id, {jump = false, focus = false, reveal = true} = {}) {
    if (!views.membership().has(id)) return;
    if (notes.get(id).hidden) {
      document.dispatchEvent(new CustomEvent("storm:reveal", {detail: id}));
    }
    if (selected !== id) resetCopyLink();
    updateCardFragment(selected, id);
    selected = id;
    showDetails(id);
    updateHighlights();
    if (jump) camera.jumpTo(id);
    else if (reveal) camera.revealCard(id);
    if (focus) document.getElementById("close-inspector").focus({preventScroll: true});
  }

  function clearSelection(restoreFocus = false) {
    if (selected === null) return false;
    const note = notes.get(selected);
    updateCardFragment(selected, null);
    selected = null;
    resetCopyLink();
    inspector.hidden = true;
    updateHighlights();
    if (restoreFocus && !note.hidden) note.firstElementChild.focus({preventScroll: true});
    return true;
  }

  function onBoardFocus() {
    const inBoard = [...seeds].filter(id => views.membership().has(id));
    const related = relatedTo(inBoard);
    if (views.current() === "process" && views.processResolvedHidden()) {
      for (const id of views.processResolved()) {
        if (!seeds.has(id)) related.delete(id);
      }
    }
    return related;
  }

  function goToFocus() {
    if (!onBoardFocus().size) {
      const first = seeds.values().next().value;
      if (first) views.openCard(first, "overview");
      document.getElementById("context-panel").open = false;
      return;
    }
    clearSelection();
    document.getElementById("context-panel").open = false;
    document.dispatchEvent(new CustomEvent("storm:reveal", {detail: [...onBoardFocus()]}));
    camera.fitCards(onBoardFocus());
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
    if (!anchor || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const context = anchor.closest("#context-panel");
    if (context) context.open = false;
    const id = anchor.dataset.linkCard || anchor.hash.slice(6);
    views.openCard(id, views.current(), {focus: event.detail === 0});
  });
  viewport.addEventListener("click", event => {
    const button = event.target.closest(".note-hit");
    if (button && !viewport.classList.contains("space-pan")) {
      select(button.parentElement.dataset.id, {focus: event.detail === 0});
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

  window.stormSelection = {select, clearSelection, setFocus, getSelected: () => selected};
})();
