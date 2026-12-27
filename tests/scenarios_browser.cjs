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
  assert.equal(await scope.inputValue(), ":model");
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
  assert.equal(await page.locator("#scenario-view option").count(), 102);
  await uniqueIds(page);
  await page.getByRole("button", {name: "Next scenario page"}).click();
  await hash(page, "#process/page-2");
  assert(await page.locator(".scenario-frame[data-scenario-id='S6']").isVisible());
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
