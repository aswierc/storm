"use strict";

const assert = require("node:assert/strict");
const { mkdirSync, readFileSync } = require("node:fs");
const { join } = require("node:path");
const { pathToFileURL } = require("node:url");

function workshop(directory, name, model, regenerate) {
  const folder = join(directory, name);
  mkdirSync(folder);
  regenerate(join(folder, "model.json"), Buffer.from(JSON.stringify(model)));
  return pathToFileURL(join(folder, "board.html")).href;
}

async function hash(page, fragment) {
  await page.waitForFunction(value => location.hash === value, fragment);
}

async function uniqueIds(page) {
  const ids = await page.locator("[id]").evaluateAll(elements => elements.map(element => element.id));
  assert.equal(new Set(ids).size, ids.length, "Every DOM ID must be unique");
}

async function checkLocalEdges(page, model, scenario) {
  const local = new Set(model.occurrences.filter(item => item.scenarioId === scenario).map(item => item.id));
  const edges = await page.locator("#connections path[data-from][data-to]").evaluateAll(nodes =>
    nodes.map(node => node.dataset.from + "→" + node.dataset.to));
  const expected = model.connections.filter(edge => local.has(edge.from) && local.has(edge.to))
    .map(edge => edge.from + "→" + edge.to);
  assert.deepEqual(edges.sort(), expected.sort(), "Draw the selected scenario's recorded local edges");
}

async function checkScenarios(page, directory, regenerate) {
  const model = JSON.parse(readFileSync(join(__dirname, "..", "examples", "payment-settlement.json")));
  const hostile = '</script><img src="https://invalid.example/">';
  model.occurrences.find(item => item.id === "O308").example.importReference = hostile;
  const url = workshop(directory, "scenarios", model, regenerate);
  const scope = page.locator("#scenario-view");
  const count = page.locator("#count");
  const inspector = page.locator("#inspector-body");
  const world = page.locator("#world");
  const active = page.locator(".occurrence-note:not([hidden])");
  const size = () => world.evaluate(element => [Number(element.dataset.width), Number(element.dataset.height)]);
  await page.goto(url + "#process");
  assert.equal(await scope.inputValue(), ":all");
  assert.equal(await page.locator("#show-scenarios").getAttribute("aria-pressed"), "true");
  assert.equal(await scope.locator("option").first().innerText(), "All scenarios");
  assert.equal(await scope.locator('option[value=":model"]').count(), 0);
  assert.equal(await page.locator(".scenario-frame").count(), 5);
  assert.equal(await active.count(), model.occurrences.length);
  assert.match(await count.innerText(), /43 \/ 43 occurrences · 14 definitions/);
  const allSize = await size();
  await uniqueIds(page);

  await page.locator('button[data-open-scenario="S1"]').click();
  await hash(page, "#process/scenario-S1");
  assert.equal(await active.count(), 7);
  assert((await size())[0] < allSize[0], "A scenario uses its own extent");
  await checkLocalEdges(page, model, "S1");
  await page.locator("#scenario-context summary").click();
  await page.locator("#scenario-body").getByText("900 PLN remains available.").waitFor();
  await page.locator("#scenario-body").getByText("1,000 PLN available. Suggestions enabled.").waitFor();
  await page.locator("#scenario-context summary").click();

  await page.locator("#zoom-in").click();
  await page.waitForFunction(() => window.stormViewport.getView().scale > 1);
  const s1Scale = await page.evaluate(() => window.stormViewport.getView().scale);
  await scope.selectOption("S2");
  await hash(page, "#process/scenario-S2");
  assert.equal(await active.count(), 10);
  await checkLocalEdges(page, model, "S2");
  await scope.selectOption("S1");
  assert.equal(await page.evaluate(() => window.stormViewport.getView().scale), s1Scale);
  await scope.selectOption("S3");
  await page.locator("#occurrence-O308 .note-hit").click();
  await hash(page, "#process/scenario-S3/occurrence-O308");
  assert.equal(await active.locator(".note-id").getByText("E8", {exact: true}).count(), 3);
  assert.match(await inspector.innerText(), /Used in/);
  const example = inspector.locator(".example-data");
  assert.match(await example.innerText(), /200 PLN/);
  assert.match(await example.innerText(), /900 PLN/);
  assert((await example.innerText()).includes(hostile), "Example markup is parsed as text");
  assert.equal(await page.locator('img[src*="invalid.example"]').count(), 0);
  assert.equal(await inspector.locator('.used-in a[data-link-card^="O"]').count(), 5);
  assert.doesNotMatch(await inspector.innerText(), /F1 ·|F3 ·/, "Show parent refinements for this occurrence's scope");
  await inspector.locator('a[data-link-card="O204"]').click();
  await hash(page, "#process/scenario-S2/occurrence-O204");
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  assert.equal(await inspector.evaluate(node => node.scrollTop), 0);
  assert.match(await inspector.innerText(), /F1 · Confirmed/);
  assert.match(await inspector.innerText(), /Related rules and decisions/);
  assert.match(await inspector.innerText(), /via G1/);
  await page.goBack();
  await hash(page, "#process/scenario-S3/occurrence-O308");
  assert(await page.locator("#occurrence-O308.selected").isVisible());
  await page.reload();
  assert(await page.locator("#occurrence-O308.selected").isVisible());
  await page.locator('.board-tabs [data-board-view="design"]').click();
  await hash(page, "#design/card-E8");
  assert(await page.locator("#card-E8.selected").isVisible());
  await page.locator('.board-tabs [data-board-view="process"]').click();
  await hash(page, "#process/scenario-S3/occurrence-O308");
  assert(await page.locator("#occurrence-O308.selected").isVisible());
  await uniqueIds(page);

  await page.locator("#show-in-view").selectOption("overview");
  await hash(page, "#card-E8");
  assert(await page.locator("#card-E8.selected").isVisible());
  await page.goto(url + "#process/card-E8");
  assert(await scope.isHidden());
  assert.equal(await page.locator("#show-process-model").getAttribute("aria-pressed"), "true");
  assert.equal(await active.count(), 0);
  assert(await page.locator("#card-E8.selected").isVisible());
  assert.equal(await inspector.locator('.used-in a[data-link-card^="O"]').count(), 5);
  await page.goto(url + "#big-picture/card-E100");
  assert(await page.locator("#card-E100 .refinement-badge").isVisible());
  assert(await page.locator("#card-E101").isVisible(), "A definition added in Design can be placed in Big Picture");
  assert(await page.locator("#card-E8").isHidden(), "Do not put process detail on the Big Picture timeline");
  await inspector.locator('a[data-link-card="O507"]').click();
  await hash(page, "#process/scenario-S5/occurrence-O507");
  await page.goto(url + "#design/card-G1");
  await inspector.locator('a[data-open-scenario="S4"]').click();
  await hash(page, "#process/scenario-S4");
  await page.goto(url + "#context/card-B1");
  assert.match(await inspector.innerText(), /Context crossings/);
  assert.match(await inspector.innerText(), /Payment allocation → Statement reporting/);
  assert(await page.locator("#card-T1").isVisible());
  assert(await page.locator("#card-T2").isVisible());

  const search = page.locator("#search");
  await search.fill("O312");
  await search.press("Enter");
  await hash(page, "#process/scenario-S3/occurrence-O312");
  assert.match(await inspector.locator(".example-data").innerText(), /300 PLN/);
  await search.fill("E8");
  assert.match(await page.locator(".search-summary").textContent(), /1 definition · 5 occurrences/);
  await search.fill("");
  await page.locator(".filters summary").click();
  await page.locator("#kind").selectOption("command");
  assert.equal(await active.count(), 3);
  await page.locator("#kind").selectOption("");
  await page.locator(".filters summary").click();
  await page.locator("#context-panel summary").click();
  await page.locator('.focus-text a[href$="/occurrence-O104"]').click();
  await hash(page, "#process/scenario-S1/occurrence-O104");
  await page.locator("#occurrence-O104.selected").waitFor();

  await checkProcessModel(page, directory, regenerate);
  await checkPerspectives(page, directory, regenerate);
}

async function checkPerspectives(page, directory, regenerate) {
  const model = JSON.parse(readFileSync(join(__dirname, "..", "examples", "payment-settlement.json")));
  const process = page.locator('.board-tabs [data-board-view="process"]');
  const scenarios = page.locator("#show-scenarios");
  const general = page.locator("#show-process-model");
  const dropdown = page.locator("#scenario-view");
  const kind = page.locator("#kind");
  const filter = page.locator(".filters summary");
  const start = "design-level";
  const designUrl = workshop(directory, "entry-design", {...model, stage: start}, regenerate);

  for (const stage of ["domain-discovery", "big-picture", "process-level", "context-mapping"]) {
    const url = workshop(directory, "entry-" + stage, {...model, stage}, regenerate);
    await page.goto(url);
    await process.click();
    const preferModel = stage === "context-mapping";
    await hash(page, preferModel ? "#process/model" : "#process/scenarios");
    assert.equal(await (preferModel ? general : scenarios).getAttribute("aria-pressed"), "true");
  }

  await page.goto(designUrl + "#design");
  assert(await scenarios.isHidden());
  assert(await general.isHidden());
  await process.click();
  await hash(page, "#process/model");
  assert(await dropdown.isHidden());
  assert.equal(await general.getAttribute("aria-pressed"), "true");
  await page.goto(designUrl + "#process/scenario-S3/occurrence-O308");
  assert(await page.locator("#occurrence-O308.selected").isVisible());
  assert.equal(await dropdown.inputValue(), "S3");
  assert.equal(await scenarios.getAttribute("aria-pressed"), "true");
  await page.goto(designUrl + "#process/model/card-E8");
  assert(await page.locator("#card-E8.selected").isVisible());
  assert(await dropdown.isHidden());
  await page.locator("#close-inspector").click();
  await hash(page, "#process/model");

  const setCamera = async view => {
    await page.evaluate(value => window.stormViewport.setView(value, false), view);
  };
  const camera = () => page.evaluate(() => window.stormViewport.getView());
  await filter.click();
  await kind.selectOption("command");
  await filter.click();
  const modelCamera = {x: 41, y: 198, scale: 0.63};
  await setCamera(modelCamera);
  await scenarios.click();
  await hash(page, "#process/scenario-S3");
  assert.equal(await kind.inputValue(), "", "Process Model filters are scoped");
  await filter.click();
  await kind.selectOption("event");
  await filter.click();
  const scenarioCamera = {x: 29, y: 191, scale: 0.82};
  await setCamera(scenarioCamera);
  await general.click();
  await hash(page, "#process/model");
  assert.deepEqual(await camera(), modelCamera);
  assert.equal(await kind.inputValue(), "command");
  await page.goBack();
  await hash(page, "#process/scenario-S3");
  assert.deepEqual(await camera(), scenarioCamera);
  assert.equal(await kind.inputValue(), "event");
  await page.goForward();
  await hash(page, "#process/model");
  assert.deepEqual(await camera(), modelCamera);

  await scenarios.click();
  await hash(page, "#process/scenario-S3");
  await page.goto(designUrl + "#process");
  assert.equal(await dropdown.inputValue(), "S3", "The last explicit perspective overrides the stage default");
  await page.reload();
  assert.equal(await dropdown.inputValue(), "S3");
  assert.equal(await kind.inputValue(), "event");
  assert.equal(await page.locator(".workshop-stage").innerText(), "Design Level");

  await page.goto(designUrl + "#process/scenarios");
  assert.equal(await dropdown.inputValue(), ":all");
  await page.locator("#occurrence-O308 .note-hit").click();
  await hash(page, "#process/scenario-S3/occurrence-O308");
  const allCamera = await camera();
  await page.locator('.board-tabs [data-board-view="design"]').click();
  await hash(page, "#design/card-E8");
  await page.goBack();
  await hash(page, "#process/scenario-S3/occurrence-O308");
  assert.equal(await dropdown.inputValue(), ":all", "Back restores the full scenario page for its selection");
  assert(await page.locator("#occurrence-O308.selected").isVisible());
  assert.deepEqual(await camera(), allCamera);
  await page.goto(designUrl + "#process/scenarios");
  await page.goto(designUrl + "#process/scenario-S3/occurrence-O308");
  assert.equal(await dropdown.inputValue(), "S3", "Explicit occurrence links open their own scenario");

  await page.goto(designUrl + "#process/scenario-S3/occurrence-O307");
  await page.getByRole("link", {name: "View in Design Level →", exact: true}).click();
  await hash(page, "#design/card-C1/aggregate-G1");
  const commandContext = await camera();
  await page.goBack();
  await hash(page, "#process/scenario-S3/occurrence-O307");
  await page.goForward();
  await hash(page, "#design/card-C1/aggregate-G1");
  assert.deepEqual(await camera(), commandContext, "Forward keeps the aggregate framing after a quick return");
  assert(await page.locator('.aggregate-boundary.design-context[data-aggregate-id="G1"]').isVisible());

  const viewport = page.viewportSize();
  await page.setViewportSize({width: 390, height: 780});
  await page.goto(designUrl + "#process/scenarios");
  const navigationBounds = await page.locator(".process-navigation").boundingBox();
  assert(navigationBounds.x >= 0 && navigationBounds.x + navigationBounds.width <= 390,
    "Process perspective and scenario controls fit a narrow screen");
  for (const control of [scenarios, general, dropdown]) assert(await control.isVisible());
  await page.setViewportSize(viewport);
}

async function checkProcessModel(page, directory, regenerate) {
  const model = JSON.parse(readFileSync(join(__dirname, "..", "examples", "payment-settlement.json")));
  Object.assign(model.cards.find(card => card.id === "E9"), {
    originStage: "big-picture", lane: "Discovery notes", step: 20,
  });
  model.cards.push({id: "R201", kind: "requirement", text: "Check the deposit currency",
    status: "confirmed", source: "Fictional workshop"});
  model.links.push({from: "R201", to: "C1", relation: "constrains",
    label: "same currency required", status: "confirmed"});
  const examples = [
    ["E201", "Assigned 100 PLN to a deposit", "S1", "O104"],
    ["E202", "Assigned 200 PLN to a deposit", "S3", "O308"],
    ["E203", "Assigned 300 PLN to a deposit", "S3", "O312"],
  ];
  const baseline = workshop(directory, "shared-process", model, regenerate);
  for (const [index, [id, text, scenarioId, occurrenceId]] of examples.entries()) {
    model.cards.push({id, text, kind: "event", status: "confirmed", source: "Fictional workshop",
      originStage: "big-picture", lane: "Discovery notes", step: index + 21});
    model.refinements.push({id: `F${201 + index}`, parentCardId: id, scenarioId, status: "confirmed",
      childOccurrenceIds: [occurrenceId]});
  }
  const url = workshop(directory, "shared-process-with-history", model, regenerate);

  async function fitModel(board, fragment = "#process/model") {
    await page.goto(board + fragment);
    await page.locator("#fit-board").click();
    return page.locator("#world").evaluate(world => ({
      size: [world.dataset.width, world.dataset.height],
      scale: window.stormViewport.getView().scale,
      notes: [...world.querySelectorAll(".note:not([hidden])")].map(note => note.dataset.id),
      backlog: [...window.stormViews.backlog()],
      minimap: [...document.querySelectorAll("#minimap-content rect")].map(rect => rect.outerHTML),
      fragments: [...world.querySelectorAll(".stage-frame")].map(frame => frame.outerHTML),
    }));
  }

  const original = await fitModel(baseline);
  await page.goto(url + "#process/model");
  await page.evaluate(() => {
    const storageKey = "storm-camera-v1:" + location.pathname + "#process";
    localStorage.setItem(storageKey, JSON.stringify({view: {x: 24, y: 92, scale: 0.17}}));
  });
  await page.reload();
  assert.notEqual(await page.evaluate(() => window.stormViewport.getView().scale), 0.17,
    "Process Model uses a dedicated camera after regeneration");
  assert.deepEqual(await fitModel(url), original, "Historical examples do not change the Process Model extent or fit");
  assert(await page.locator("#card-E8").isVisible());
  assert(await page.locator("#card-E9").isVisible(), "A Big Picture refinement parent with a general role stays");
  assert.equal(await page.locator(".occurrence-note").count(), 0);
  assert.equal(await page.locator('#connections path[data-from="E8"][data-to="V1"]').count(), 0,
    "Local occurrence links stay within their scenario");
  assert(original.backlog.includes("R201"), "A requirement related to the process is in its backlog");
  const search = page.locator("#search");
  await search.fill("R201");
  await search.press("Enter");
  await hash(page, "#process/model/card-R201");
  assert(await page.locator("#card-R201.selected").isVisible());
  await search.fill("");
  await page.goto(url + "#process/card-E8");
  assert.equal(await page.locator("#inspector-body .example-data").count(), 0);
  assert.equal(await page.locator("#inspector-body .used-in a[data-link-card^='O']").count(), 5);
  assert(await page.locator("#inspector-body a[data-link-card='E202'][href='#big-picture/card-E202']").isVisible());

  await page.goto(url + "#process/card-T1");
  await hash(page, "#card-T1");
  assert(await page.locator("#card-T1.selected").isVisible(), "A definition outside both views opens in Overview");
  await page.goto(url + "#process/model");
  await search.fill("E201");
  assert(await page.locator("#card-E201").isHidden());
  assert.match(await page.locator("#empty").innerText(), /match elsewhere/);
  await search.press("Enter");
  await hash(page, "#big-picture/card-E201");
  assert(await page.locator("#card-E201.selected").isVisible());
  await search.fill("");

  await page.goto(url + "#process/card-E202");
  await hash(page, "#big-picture/card-E202");
  assert(await page.locator("#card-E202.selected").isVisible());
  assert(await page.locator("#card-E203").isVisible());
  await page.locator("#inspector-body a[data-link-card='O308']").click();
  await hash(page, "#process/scenario-S3/occurrence-O308");
  assert.equal(await page.locator(".occurrence-note:not([hidden])[data-card-id='E8']").count(), 3);
  assert.match(await page.locator("#inspector-body .example-data").innerText(), /200 PLN/);
  await checkLocalEdges(page, model, "S3");
  await page.locator("#show-process-model").click();
  assert(await page.locator("#card-E8.selected").isVisible(), "Switching perspective retains the shared definition");
  assert.equal(await page.locator(".note:not([hidden])[data-id='E8']").count(), 1);
  await uniqueIds(page);

  const zoom = async (scale) => {
    await page.evaluate(value => {
      const camera = window.stormViewport;
      camera.setView({...camera.getView(), scale: value}, false);
    }, scale);
    const percent = Math.round(scale * 100) + "%";
    await page.waitForFunction(value => document.getElementById("zoom-level").textContent === value, percent);
  };
  const id = page.locator("#card-E8 .note-id");
  for (const scale of [0.24, 0.34]) {
    await zoom(scale);
    assert(await id.isVisible(), "Process Model keeps card IDs visible when zoomed out");
    const size = await id.evaluate(node => parseFloat(getComputedStyle(node).fontSize) * window.stormViewport.getView().scale);
    assert(size >= 9 && size <= 11, "Short IDs remain legible on screen");
  }
  await page.locator("#show-scenarios").click();
  await page.locator("#scenario-view").selectOption("S3");
  await zoom(0.24);
  assert(await page.locator("#occurrence-O304 .note-id").isHidden(), "Scenario map zoom keeps the existing level of detail");

  const noGeneralLinks = workshop(directory, "local-process-only", {...model, links: []}, regenerate);
  await page.goto(noGeneralLinks + "#process/model");
  assert.match(await page.locator("#empty").innerText(), /Record confirmed general process links between definitions/);
  await page.locator("#show-scenarios").click();
  await page.locator("#scenario-view").selectOption("S3");
  await checkLocalEdges(page, model, "S3");

  const legacy = JSON.parse(readFileSync(join(__dirname, "..", "examples", "transaction-assignment.json")));
  legacy.cards.push({id: "E301", kind: "event", text: "Recorded a historical payment",
    status: "confirmed", source: "Fictional workshop", step: 30, lane: "Discovery notes"});
  const v1 = workshop(directory, "legacy-process", legacy, regenerate);
  const v2 = workshop(directory, "migrated-process", {
    ...legacy, version: 2, scenarios: [], occurrences: [], connections: [], refinements: [],
  }, regenerate);
  const legacyPlan = await fitModel(v1, "#process");
  assert(legacyPlan.notes.includes("E301"), "Legacy step-only events stay visible");
  assert.deepEqual(await fitModel(v2, "#process"), legacyPlan, "Technical migration preserves the legacy Process view");
  assert(await page.locator("#scenario-view").isHidden());
}

function largeModel() {
  const model = {
    version: 2, title: "Payment settlement scale test", stage: "process-level", focus: "", next: "",
    cards: [], links: [], scenarios: [], occurrences: [], connections: [], refinements: [],
  };
  const path = ["actor", "command", "event", "policy", "command"];
  const relations = ["initiates", "produces", "triggers", "initiates"];
  for (let index = 0; index < 500; index++) {
    model.cards.push({id: "C" + index, kind: path[index % path.length], text: "Payment entry " + index,
      status: "confirmed", source: "Fictional scale test"});
  }
  for (let index = 0; index < 100; index++) {
    const scenarioId = "S" + index;
    model.scenarios.push({id: scenarioId, name: "Settlement scenario " + index, stage: "process-level", status: "proposed"});
    for (let step = 0; step < 50; step++) {
      const id = "O" + index + "_" + step;
      model.occurrences.push({id, scenarioId, cardId: "C" + (index % 10 * 50 + step), step: step + 1,
        example: {amount: (step + 1) + " PLN"}});
      if (step % path.length) {
        model.connections.push({from: "O" + index + "_" + (step - 1), to: id,
          relation: relations[step % path.length - 1], label: "settlement", status: "confirmed"});
      }
    }
  }
  return model;
}

async function checkLargeBoard(page, directory, regenerate) {
  const ready = performance.now();
  const url = workshop(directory, "large-scenario-board", largeModel(), regenerate);
  const generation = Math.round(performance.now() - ready);
  const loadStart = performance.now();
  await page.goto(url + "#process");
  const loaded = Math.round(performance.now() - loadStart);
  const occurrences = page.locator(".occurrence-note");
  assert.equal(await occurrences.count(), 300);
  assert.equal(await page.locator("#scenario-view option").count(), 101);
  await uniqueIds(page);
  await page.getByRole("button", {name: "Next scenario page"}).click();
  await hash(page, "#process/page-2");
  assert(await page.locator(".scenario-frame[data-scenario-id='S6']").isVisible());
  await page.locator("#show-process-model").click();
  await page.locator("#show-scenarios").click();
  await hash(page, "#process/page-2");
  assert(await page.locator(".scenario-frame[data-scenario-id='S6']").isVisible(), "Scenarios remembers its page");
  const search = page.locator("#search");
  const searchStart = performance.now();
  await search.fill("O99_49");
  await search.press("Enter");
  await hash(page, "#process/scenario-S99/occurrence-O99_49");
  assert(await page.locator("#occurrence-O99_49.selected").isVisible());
  assert.equal(await occurrences.count(), 50);
  await uniqueIds(page);
  const searched = Math.round(performance.now() - searchStart);
  assert(Math.max(generation, loaded, searched) < 15000, "Large model remains usable offline");
  console.log(`500 definitions, 100 scenarios, 5000 occurrences. Generate ${generation} ms, load ${loaded} ms, search ${searched} ms.`);
}

module.exports = {checkScenarios, checkLargeBoard};
