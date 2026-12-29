"use strict";

const assert = require("node:assert/strict");
const { mkdirSync, readFileSync } = require("node:fs");
const { join } = require("node:path");
const { pathToFileURL } = require("node:url");

function workshop(directory, fixture, regenerate) {
  const folder = join(directory, fixture);
  const bytes = readFileSync(join(__dirname, "..", "examples", fixture + ".json"));
  mkdirSync(folder);
  regenerate(join(folder, "model.json"), bytes);
  return pathToFileURL(join(folder, "board.html")).href;
}

async function hash(page, fragment) {
  await page.waitForFunction(value => location.hash === value, fragment);
}

async function checkPodcast(page, directory, regenerate) {
  const url = workshop(directory, "podcast-release", regenerate);
  const map = page.locator("#context-map");
  const nodes = map.locator(".context-map-node");
  const edges = map.locator(".context-map-edge");
  const scenario = page.locator("#context-map-scenario");
  const inspector = page.locator("#context-map-inspector");
  const distribution = map.locator('.context-map-edge[data-from="B1"][data-to="B2"]');
  const promotion = map.locator('.context-map-edge[data-from="B1"][data-to="B3"]');
  const distributionFragment = "#context/map/scenario-S2/from-B1/to-B2";

  await page.goto(url + "#context");
  await map.waitFor();
  assert.equal(await nodes.count(), 3);
  assert.equal(await edges.count(), 2);
  assert.equal(await scenario.locator('option[value="S2"]').count(), 1);
  assert(await page.locator("#card-B1").isHidden());
  const zoom = map.locator("#context-map-zoom");
  const fitted = await zoom.innerText();
  await map.locator("#context-map-zoom-in").click();
  assert(parseFloat(await zoom.innerText()) > parseFloat(fitted));
  await map.locator("#context-map-fit").click();
  assert.equal(await zoom.innerText(), fitted);

  await map.locator('.context-map-node[data-context-id="B1"]').click();
  await hash(page, "#context/map/node-B1");
  await inspector.locator('a[href="#design/card-G1"]').waitFor();
  assert.match(await inspector.innerText(), /Owns the approved audio revision/);
  await promotion.click();
  await hash(page, "#context/map/from-B1/to-B3");
  await inspector.locator('a[href="#process/scenario-S1/occurrence-O104"]').waitFor();
  assert.match(await inspector.innerText(), /Editorial supplies permission to promote the episode/);
  assert(await inspector.locator('a[href="#context/card-D1"]').isVisible());

  await scenario.selectOption("S2");
  await hash(page, "#context/map/scenario-S2/from-B1/to-B3");
  await inspector.getByText("No crossing is recorded for this handoff in the selected scenario.").waitFor();
  assert.equal(await edges.count(), 2, "An unused branch remains in the map");
  assert(await promotion.evaluate(edge => edge.classList.contains("is-outside-scenario")));
  assert(!await distribution.evaluate(edge => edge.classList.contains("is-outside-scenario")));
  assert.equal(await inspector.locator('a[href^="#process/scenario-S1/occurrence-"]').count(), 0);

  await distribution.click();
  await hash(page, distributionFragment);
  await inspector.locator('a[href="#process/scenario-S2/occurrence-O204"]').waitFor();
  assert.match(await inspector.innerText(), /Tuesday 09:00 UTC/);
  assert(await inspector.locator('a[href="#context/card-H1"]').isVisible());
  await inspector.locator('a[href="#process/scenario-S2/occurrence-O204"]').click();
  await hash(page, "#process/scenario-S2/occurrence-O204");
  await page.locator("#occurrence-O204.selected").waitFor();
  await page.goBack();
  await hash(page, distributionFragment);
  await inspector.locator('a[href="#process/scenario-S2/occurrence-O204"]').waitFor();
  assert.equal(await scenario.inputValue(), "S2");
  await page.goForward();
  await hash(page, "#process/scenario-S2/occurrence-O204");
  await page.locator("#occurrence-O204.selected").waitFor();

  await page.goto(url + distributionFragment);
  await inspector.locator('a[href="#context/card-H1"]').waitFor();
  assert.equal(await scenario.inputValue(), "S2");
  await inspector.locator('a[href="#context/card-H1"]').click();
  await hash(page, "#context/card-H1");
  await page.locator("#card-H1.selected").waitFor();
  assert(await map.isHidden());
  assert.match(await page.locator("#inspector").innerText(), /approval was withdrawn/);
  await page.locator("#show-context-map").click();
  await map.waitFor();
  await page.locator("#show-context-cards").click();
  await hash(page, "#context/cards");
  assert(await page.locator("#card-B1").isVisible());
}

async function checkTheater(page, directory, regenerate) {
  const url = workshop(directory, "theater-seats", regenerate);
  const inspector = page.locator("#context-map-inspector");
  await page.goto(url + "#context/map/from-B1/to-B2");
  await inspector.locator('a[href="#process/scenario-S1/occurrence-O105"]').waitFor();
  const details = await inspector.innerText();
  assert.match(details, /Defines confirmed seat reservations for ticket issuance/);
  assert.match(details, /Only confirmed reservations can authorize admission/);
  assert.match(details, /Which timestamp decides a confirmation at the deadline/);
  assert.match(details, /A confirmed claim on one seat for one performance/);
  assert.match(details, /A patron's admission record containing the issued ticket/);
  for (const id of ["T1", "T2"]) {
    assert(await inspector.locator(`a[href="#context/card-${id}"]`).isVisible());
  }
  const scenario = page.locator("#context-map-scenario");
  await scenario.selectOption("S2");
  await hash(page, "#context/map/scenario-S2/from-B1/to-B2");
  await page.locator(".context-map-edge.is-outside-scenario").waitFor();
  const outsideContexts = await page.locator(".context-map-node.is-outside-scenario").evaluateAll(nodes =>
    nodes.map(node => node.dataset.contextId));
  assert.deepEqual(outsideContexts, ["B2"], "The hold can expire entirely inside Seat Inventory");
  await scenario.selectOption("S1");
  await inspector.locator('a[href="#process/scenario-S1/occurrence-O105"]').click();
  await hash(page, "#process/scenario-S1/occurrence-O105");
  await page.locator("#occurrence-O105.selected").waitFor();
  assert.match(await page.locator("#inspector .example-data").innerText(), /RS-101/);
}

async function checkWithoutContexts(page, directory, regenerate) {
  const url = workshop(directory, "cart-coupon", regenerate);
  await page.goto(url + "#context");
  assert(await page.locator("#context-map").isHidden());
  assert(await page.locator("#context-map-scenario-control").isHidden());
  assert.equal(await page.locator("#world").getAttribute("data-board-view"), "context");
}

async function checkContextMap(page, directory, regenerate) {
  await checkPodcast(page, directory, regenerate);
  await checkTheater(page, directory, regenerate);
  await checkWithoutContexts(page, directory, regenerate);
}

module.exports = { checkContextMap };
