(() => {
  const {commandDesign = {}, definitions, statuses, notes, usedIn} = window.stormData;
  const views = window.stormViews;
  const evidenceFor = id => Object.hasOwn(commandDesign, id) ? commandDesign[id] : null;
  const labels = {
    "not-explored": "Not explored",
    "in-progress": "In progress",
    reviewed: "Reviewed",
    questions: "With open questions",
  };
  const groups = [
    ["aggregates", "Related aggregates"],
    ["questions", "Open design questions"],
    ["rules", "Business rules"],
    ["businessQuestions", "Open business or unclassified questions"],
    ["invariants", "Invariants"],
    ["decisions", "Related decisions"],
  ];

  function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function action(text, view, id, aggregateId) {
    const anchor = element("a", text, "design-action");
    anchor.href = aggregateId ? views.designFragment(id, aggregateId) : views.fragment(view, id);
    Object.assign(anchor.dataset, {bridgeCard: id, bridgeView: view});
    if (aggregateId) anchor.dataset.bridgeAggregate = aggregateId;
    return anchor;
  }

  function aggregates(evidence) {
    return [...new Set(evidence?.aggregates.map(link => link.id))].filter(id => views.hasCard("design", id));
  }

  function contextFor(id, requestedAggregate) {
    const evidence = evidenceFor(id);
    if (!evidence || views.current() !== "design") return null;
    const choices = aggregates(evidence);
    const aggregateId = choices.includes(requestedAggregate) ? requestedAggregate :
      (choices.length === 1 ? choices[0] : null);
    const cards = new Set([id]);
    for (const [group] of [...groups, ["events"]]) {
      if (group === "businessQuestions") continue;
      for (const link of evidence[group] || []) {
        if (group === "aggregates" && link.id !== aggregateId) continue;
        if (link.via && link.via !== aggregateId) continue;
        cards.add(link.id);
      }
    }
    const invariants = [...new Set(evidence.invariants.filter(link => !link.via || link.via === aggregateId)
      .map(link => link.id))].filter(id => views.membership().has(id));
    return {aggregateId, cards, invariants};
  }

  function appendEvidence(section, evidence, group, title) {
    if (!evidence[group]?.length) return;
    const list = element("ul", "", "design-evidence");
    for (const link of evidence[group]) {
      const row = element("li");
      const card = definitions.get(link.id);
      const title = card.id + " · " + card.text;
      const anchor = action(title, "design", card.id);
      anchor.title = title;
      row.append(anchor);
      const evidenceText = [statuses[card.status]];
      if (group === "aggregates") {
        evidenceText.push(link.relation === "handled-by" && link.status === "confirmed"
          ? "Handles command" : "Related aggregate");
        evidenceText.push("Link " + statuses[link.status]);
      } else if (link.status !== card.status) evidenceText.push("Link " + statuses[link.status]);
      if (link.via) {
        evidenceText.push("Via " + link.via + (link.viaStatus ? " · " + statuses[link.viaStatus] : ""));
      }
      if (link.from && link.to) evidenceText.push(link.from + " → " + link.to);
      row.append(element("small", evidenceText.join(" · ")));
      list.append(row);
    }
    section.append(element("h4", title), list);
  }

  function designSection(id, {occurrence = false, inDesign = false} = {}) {
    const evidence = evidenceFor(id);
    if (!evidence) return null;
    const section = element("section", "", "design-inspector-section");
    section.append(element("h3", "Design"));
    const label = evidence.state === "not-explored" ? "Not explored yet" : labels[evidence.state];
    section.append(element("strong", label));
    if (evidence.reason) section.append(element("p", evidence.reason, "coverage-reason"));

    if (evidence.state === "not-explored") {
      const ruleCount = new Set(evidence.rules.map(link => link.id)).size;
      const scenarioCount = new Set((usedIn.get(id) || []).map(item => item.scenarioId)).size;
      const eventCount = new Set(evidence.events.filter(link => link.from === id).map(link => link.id)).size;
      const counts = [[ruleCount, "business rule"], [scenarioCount, "scenario"], [eventCount, "linked event"]]
        .filter(([count]) => count > 0)
        .map(([count, noun]) => count + " " + noun + (count === 1 ? "" : "s"));
      if (counts.length) section.append(element("h4", "Available business knowledge"), element("p", counts.join(" · ")));
    }

    const choices = aggregates(evidence);
    if ((!inDesign || choices.length > 1) && views.hasCard("design", id)) {
      const group = element("div", "", "bridge-actions");
      if (choices.length > 1) {
        group.append(element("p", "Choose an aggregate interpretation."));
        for (const aggregateId of choices) {
          const aggregate = definitions.get(aggregateId);
          const title = "View in Design Level · " + aggregateId + " " + aggregate.text;
          const link = action(title, "design", id, aggregateId);
          if (window.stormSelection?.getAggregateId() === aggregateId) link.setAttribute("aria-current", "true");
          group.append(link);
        }
      } else {
        group.append(action("View in Design Level →", "design", id, choices[0]));
      }
      section.append(group);
    }
    const recorded = groups.filter(([group]) => evidence[group]?.length);
    if (recorded.length) {
      const detail = element("details", "", "design-details");
      detail.open = !occurrence && !inDesign;
      const questions = evidence.questions.length;
      const caption = questions ? "Design evidence · " + questions + " open" :
        evidence.state === "not-explored" ? "Related knowledge" : "Design evidence";
      detail.append(element("summary", caption));
      for (const [group, title] of recorded) appendEvidence(detail, evidence, group, title);
      section.append(detail);
    }
    return section;
  }

  function processSection(id) {
    if (!evidenceFor(id)) return null;
    const section = element("section", "", "design-inspector-section");
    section.append(element("h3", "Process"));
    const group = element("div", "", "bridge-actions");
    if (views.hasCard("process", id)) group.append(action("View in Process Model →", "process", id));
    const previous = views.returnOccurrence?.(id);
    if (previous) group.append(action("Return to occurrence · " + previous, "process", previous));
    if (group.childElementCount) section.append(group);
    return section;
  }

  document.addEventListener("click", event => {
    const anchor = event.target.closest("a[data-bridge-card]");
    if (!anchor || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.defaultPrevented) return;
    event.preventDefault();
    const {bridgeCard, bridgeView, bridgeAggregate} = anchor.dataset;
    const context = bridgeView === "design" ? evidenceFor(bridgeCard) : null;
    views.openCard(bridgeCard, bridgeView, {
      updateURL: true, focus: event.detail === 0,
      aggregateId: bridgeAggregate, fitDesign: Boolean(context),
    });
  });

  // Coverage is a presentation filter. It never writes to the workshop model.
  let enabled = false;
  let filter = "";
  let toggle, select, summary;
  const world = document.getElementById("world");
  const storageKey = "storm:design-coverage:" + location.pathname + ":" + window.stormData.stage;
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    enabled = saved?.enabled === true;
    filter = Object.hasOwn(labels, saved?.filter) ? saved.filter : "";
  } catch {
    // The control still works when local storage is unavailable.
  }

  function syncCoverage() {
    const active = views.isProcessModel() && enabled;
    world.classList.toggle("show-design-coverage", active);
    if (!toggle) return;
    toggle.setAttribute("aria-pressed", String(enabled));
    select.hidden = summary.hidden = !active;
    select.value = filter;
    if (!active) return;

    const counts = {"not-explored": 0, "in-progress": 0, reviewed: 0, questions: 0};
    for (const id of views.membership()) {
      const evidence = evidenceFor(id);
      if (!evidence) continue;
      counts[evidence.state]++;
      if (evidence.questions.length) counts.questions++;
      const note = notes.get(id);
      if (!note || note.querySelector(".coverage-badge")) continue;
      const badge = element("span", {reviewed: "✓", "in-progress": "◐", "not-explored": "○"}[evidence.state],
        "coverage-badge");
      badge.dataset.state = evidence.state;
      badge.title = labels[evidence.state];
      badge.setAttribute("role", "img");
      if (evidence.questions.length) {
        badge.append(element("span", "?", "coverage-question"));
        badge.title += " · " + evidence.questions.length + " open design question" +
          (evidence.questions.length === 1 ? "" : "s");
      }
      badge.setAttribute("aria-label", badge.title);
      note.append(badge);
    }
    summary.textContent = [
      counts["not-explored"] + counts["in-progress"] + counts.reviewed + " commands",
      counts["not-explored"] + " not explored",
      counts["in-progress"] + " in progress",
      counts.reviewed + " reviewed",
      counts.questions + " with open questions",
    ].join(" · ");
  }

  function changeCoverage() {
    try {
      localStorage.setItem(storageKey, JSON.stringify({enabled, filter}));
    } catch {
      // The control still works when local storage is unavailable.
    }
    syncCoverage();
    document.dispatchEvent(new Event("storm:coverage"));
  }

  function mountCoverage() {
    const slot = document.getElementById("coverage-slot");
    if (!slot || toggle) return;
    toggle = element("button", "Design coverage");
    toggle.type = "button";
    toggle.addEventListener("click", () => {
      enabled = !enabled;
      changeCoverage();
    });
    select = element("select");
    select.setAttribute("aria-label", "Filter design coverage");
    select.append(new Option("All commands", ""));
    for (const [state, label] of Object.entries(labels)) select.append(new Option(label, state));
    select.addEventListener("change", () => {
      filter = select.value;
      changeCoverage();
    });
    summary = element("output", "", "coverage-summary");
    summary.setAttribute("aria-live", "polite");
    slot.append(toggle, select, summary);
  }

  document.addEventListener("storm:board", () => {
    mountCoverage();
    syncCoverage();
  });

  window.stormDesign = {
    contextFor, designSection, processSection,
    matches(id) {
      const evidence = evidenceFor(id);
      if (!views.isProcessModel() || !enabled || !filter || !evidence) return true;
      return filter === "questions" ? evidence.questions.length > 0 : evidence.state === filter;
    },
    reset() {
      filter = "";
      changeCoverage();
    },
  };
})();
