(() => {
  const data = JSON.parse(document.getElementById("board-data").textContent);
  const world = document.getElementById("world");
  const notes = new Map([...world.querySelectorAll(".note")].map(node => [node.dataset.id, node]));
  const definitions = new Map(data.cards.map(card => [card.id, card]));
  const occurrences = new Map((data.occurrences || []).map(item => [item.id, item]));
  const scenarios = new Map((data.scenarios || []).map(item => [item.id, item]));

  function index(items, field) {
    const groups = new Map();
    for (const item of items) {
      const key = item[field];
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(item);
    }
    return groups;
  }

  const usedIn = index(occurrences.values(), "cardId");
  const scenarioOccurrences = index(occurrences.values(), "scenarioId");
  const cardsByContext = index(definitions.values(), "contextId");
  const global = {incoming: index(data.links, "to"), outgoing: index(data.links, "from")};
  const localLinks = data.connections || [];
  const local = {incoming: index(localLinks, "to"), outgoing: index(localLinks, "from")};
  const childrenOf = index(data.refinements || [], "parentCardId");
  const parentsOf = new Map();
  for (const refinement of data.refinements || []) {
    const resolved = data.refinementsResolved?.[refinement.id];
    const children = resolved || [
      ...(refinement.childCardIds || []),
      ...(refinement.childOccurrenceIds || []).map(id => occurrences.get(id).cardId),
    ];
    for (const id of new Set(children)) {
      if (!parentsOf.has(id)) parentsOf.set(id, []);
      parentsOf.get(id).push(refinement);
    }
  }

  function definition(id) {
    return definitions.get(occurrences.get(id)?.cardId || id);
  }

  function exampleText(example) {
    return Object.entries(example || {}).map(([key, value]) => {
      const label = key.replace(/([a-z0-9])([A-Z])/g, "$1 $2").replace(/[_-]/g, " ");
      return [label.charAt(0).toUpperCase() + label.slice(1).toLowerCase(), typeof value === "string" ? value : JSON.stringify(value)];
    });
  }

  function badge(text, title) {
    const node = document.createElement("span");
    node.className = "note-badge";
    node.textContent = text;
    node.title = title;
    node.setAttribute("aria-label", title);
    return node;
  }

  for (const [id, note] of notes) {
    const list = childrenOf.get(id);
    if (!list?.length) continue;
    const mark = badge("↳", `${list.length} ${list.length === 1 ? "refinement" : "refinements"}`);
    mark.classList.add("refinement-badge");
    note.firstElementChild.append(mark);
  }

  function mountOccurrences(ids) {
    for (const [id, node] of notes) {
      if (!occurrences.has(id)) continue;
      node.remove();
      notes.delete(id);
    }
    const group = document.createDocumentFragment();
    for (const id of ids) {
      const occurrence = occurrences.get(id);
      if (!occurrence) continue;
      const card = definition(id);
      const note = notes.get(card.id).cloneNode(true);
      note.id = "occurrence-" + id;
      note.className = "note occurrence-note";
      Object.assign(note.dataset, {id, cardId: card.id, scenarioId: occurrence.scenarioId});
      const button = note.firstElementChild;
      button.setAttribute("aria-pressed", "false");
      const status = [data.statuses[card.status], occurrence.status && "occurrence " + data.statuses[occurrence.status]]
        .filter(Boolean);
      button.setAttribute("aria-label", [card.id, data.kinds[card.kind][0], card.text,
        scenarios.get(occurrence.scenarioId).name, occurrence.id, ...status].join(" · "));
      const count = usedIn.get(card.id).length;
      if (count > 1) button.append(badge("↗ " + count, `${count} occurrences across the model`));
      const items = exampleText(occurrence.example);
      if (items.length) {
        const example = document.createElement("span");
        example.className = "note-example";
        // Keep the summary short. The complete example is always in the inspector.
        const summary = Object.entries(occurrence.example).find(([key]) =>
          /^(?:summary|caption)$/i.test(key) && typeof occurrence.example[key] === "string");
        for (const text of summary ? [summary[1]] : items.slice(0, 2).map(([key, value]) => key + " · " + value)) {
          const line = document.createElement("span");
          line.textContent = text;
          example.append(line);
        }
        button.querySelector(".note-type").before(example);
        note.classList.add("has-example");
      }
      group.append(note);
      notes.set(id, note);
    }
    world.append(group);
  }

  if (occurrences.size) {
    const legend = document.querySelector(".process-legend");
    if (legend) legend.append(" ↗ counts occurrences of the same definition across the model.");
  }

  window.stormData = {
    ...data, notes, definitions, occurrences, scenarios, usedIn, scenarioOccurrences,
    cardsByContext, global, local, localLinks, childrenOf, parentsOf, definition,
    exampleText, mountOccurrences
  };
})();
