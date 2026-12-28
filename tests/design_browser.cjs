"use strict";

const assert = require("node:assert/strict");
const {mkdirSync, readFileSync} = require("node:fs");
const {join} = require("node:path");
const {pathToFileURL} = require("node:url");

async function checkDesignBridge(page, directory, regenerate) {
  const model = JSON.parse(readFileSync(join(__dirname, "..", "examples", "gift-box.json")));
  model.cards.push(
    {id: "G2", kind: "aggregate", text: "Box Capacity", status: "proposed"},
    {id: "H2", kind: "hotspot", text: "Concurrent additions to the box", status: "open"},
    {id: "H3", kind: "hotspot", text: "When is the box preview shown?", status: "open", originStage: "process-level"},
    {id: "R3", kind: "requirement", text: "Refresh the visible box preview", status: "confirmed", source: "Fictional workshop", originStage: "process-level"},
    {id: "R2", kind: "requirement", text: "Check product eligibility", status: "confirmed", source: "Fictional workshop"},
  );
  for (const edge of model.links) {
    if (edge.from === "C1" && edge.to === "G1") edge.relation = "handled-by";
  }
  model.links.push(
    {from: "C1", to: "G2", relation: "handled-by", label: "proposed responsibility", status: "proposed"},
    {from: "H2", to: "C1", relation: "concerns", design: true, label: "consider concurrent box updates", status: "open"},
    {from: "H3", to: "C3", relation: "concerns", label: "display timing", status: "open"},
    {from: "C3", to: "R3", relation: "concerns", label: "refresh timing", status: "confirmed"},
    {from: "C1", to: "R2", relation: "concerns", label: "product eligibility check", status: "confirmed"},
  );
  model.cards.find(card => card.id === "C2").designReviewed = true;
  model.cards.find(card => card.id === "C4").designStarted = true;
  const folder = join(directory, "process-design");
  mkdirSync(folder);
  const modelPath = join(folder, "model.json");
  const url = pathToFileURL(join(folder, "board.html")).href;
  const render = () => regenerate(modelPath, Buffer.from(JSON.stringify(model)));
  const hash = async expected => {
    await page.waitForFunction(value => location.hash === value, expected);
  };
  const inspector = page.locator("#inspector-body");
  const selected = id => page.locator(".note.selected[data-id='" + id + "']");
  const designPanel = inspector.locator(".design-inspector-section").filter({has: page.getByRole("heading", {name: "Design", exact: true})});
  const occurrenceLink = id => inspector.locator(".used-in a[data-link-card='" + id + "']");

  render();
  await page.goto(url + "#process/scenario-S3/occurrence-O307");
  assert(await selected("O307").isVisible());
  assert.equal(await page.locator(".occurrence-note:not([hidden])[data-card-id='C1']").count(), 3);
  assert.match(await designPanel.innerText(), /In progress/);
  await designPanel.locator("summary").click();
  assert.match(await designPanel.innerText(), /Handles command.*C1 → G1/);
  assert.match(await designPanel.innerText(), /Related aggregate.*Link Proposed.*C1 → G2/);
  assert.match(await designPanel.innerText(), /Via G1.*G1 → I1/);
  assert.match(await designPanel.innerText(), /Open design questions\s+H2 · Concurrent additions to the box/);
  assert.match(await designPanel.innerText(), /Business rules\s+R2 · Check product eligibility/);
  const choices = designPanel.getByRole("link", {name: /^View in Design Level · G/});
  assert.equal(await choices.count(), 2);
  await choices.filter({hasText: "G2"}).click();
  await hash("#design/card-C1/aggregate-G2");
  assert(await selected("C1").isVisible());
  assert.equal(await page.locator(".aggregate-boundary.design-context[data-aggregate-id='G2']").count(), 1);
  assert.equal(await page.locator(".aggregate-boundary.design-context[data-aggregate-id='G1']").count(), 0);
  assert.match(await occurrenceLink("O307").locator("..").innerText(), /2 items/);
  assert(await occurrenceLink("O103").isVisible(), "Uses in other scenarios are available");
  assert(await inspector.getByRole("link", {name: "Return to occurrence · O307"}).isVisible());
  await page.locator("#card-G2 .note-hit").click();
  await hash("#design/card-G2");
  assert(await selected("G2").isVisible());
  await page.goBack();
  await hash("#design/card-C1/aggregate-G2");
  assert(await selected("C1").isVisible());
  await page.goBack();
  await hash("#process/scenario-S3/occurrence-O307");
  assert(await selected("O307").isVisible());
  await page.goForward();
  await hash("#design/card-C1/aggregate-G2");
  assert(await selected("C1").isVisible());
  await inspector.getByRole("link", {name: "Return to occurrence · O307"}).click();
  await hash("#process/scenario-S3/occurrence-O307");
  assert(await selected("O307").isVisible());

  await page.goto(url + "#design/card-C1");
  assert.equal(await page.locator(".aggregate-boundary.design-context").count(), 0);
  await inspector.getByRole("link", {name: "View in Process Model →"}).click();
  await hash("#process/model/card-C1");
  assert(await selected("C1").isVisible());
  await designPanel.getByRole("link", {name: "H2 · Concurrent additions to the box"}).click();
  await hash("#design/card-H2");
  assert(await selected("H2").isVisible());
  await page.goBack();
  await hash("#process/model/card-C1");
  assert(await selected("C1").isVisible());

  const toggle = page.getByRole("button", {name: "Design coverage", exact: true});
  const filter = page.getByRole("combobox", {name: "Filter design coverage"});
  assert.equal(await toggle.getAttribute("aria-pressed"), "false");
  assert(await filter.isHidden());
  await toggle.click();
  const badge = id => page.locator("#card-" + id + " .coverage-badge");
  assert.match(await badge("C1").getAttribute("aria-label"), /In progress.*open design question/);
  assert.equal(await badge("C2").getAttribute("aria-label"), "Reviewed");
  assert.equal(await badge("C3").getAttribute("aria-label"), "Not explored");
  assert.equal(await badge("C4").getAttribute("aria-label"), "In progress");
  for (const [value, visible] of [["reviewed", ["C2"]], ["not-explored", ["C3", "C5"]], ["questions", ["C1"]]]) {
    await filter.selectOption(value);
    assert.deepEqual(await page.locator(".note:not([hidden])[data-kind='command']").evaluateAll(nodes =>
      nodes.map(node => node.dataset.id)), visible);
  }
  await filter.selectOption("");
  await page.goto(url + "#process/model/card-C3");
  assert.match(await designPanel.innerText(), /Not explored yet/);
  assert.match(await designPanel.innerText(), /Available business knowledge\s+1 business rule/);
  assert.match(await designPanel.innerText(), /Business rules\s+R3 · Refresh the visible box preview/);
  assert.match(await designPanel.innerText(), /Open business or unclassified questions\s+H3/);
  assert.equal(await designPanel.getByRole("heading", {name: "Open design questions"}).count(), 0);
  await designPanel.getByRole("link", {name: "View in Design Level →"}).click();
  await hash("#design/card-C3");
  assert(await selected("C3").isVisible(), "Commands without a design can be selected in Design");
  assert(await toggle.isHidden());
  assert.match(await designPanel.innerText(), /Not explored yet/);

  const newName = "Add a selected product to the gift box";
  model.cards.find(card => card.id === "C1").text = newName;
  render();
  await page.reload();
  await page.goto(url + "#design/card-C1");
  assert.equal(await inspector.locator(".full-text").innerText(), newName);
  await occurrenceLink("O307").click();
  await hash("#process/scenario-S3/occurrence-O307");
  assert.equal(await inspector.locator(".full-text").innerText(), newName);
  assert.match(await inspector.innerText(), /2 items/);
  await page.goto(url + "#process/model/card-C1");
  assert.equal(await inspector.locator(".full-text").innerText(), newName);

  const viewport = page.viewportSize();
  await page.setViewportSize({width: 390, height: 780});
  await page.goto(url + "#process/model");
  for (const control of [toggle, filter, page.locator(".coverage-summary")]) {
    const bounds = await control.boundingBox();
    assert(bounds && bounds.x >= 0 && bounds.x + bounds.width <= 390, "Coverage fits a narrow screen");
  }
  await page.setViewportSize(viewport);
}

async function checkDesignExamples(page, directory, regenerate) {
  const model = JSON.parse(readFileSync(join(__dirname, "..", "examples", "gift-box.json")));
  model.cards.push(
    {id: "E901", kind: "event", text: "Added 2 jars of jam to the gift box", status: "confirmed",
      source: "Fictional workshop", bigPicture: true, step: 20},
    {id: "E902", kind: "event", text: "The assortment was selected", status: "proposed", bigPicture: true, step: 21},
  );
  model.links.find(edge => edge.from === "G1" && edge.to === "E8").status = "proposed";
  model.links.push({from: "G1", to: "E901", relation: "concerns", label: "example under discussion", status: "proposed"});
  model.refinements.push(
    {id: "F101", parentCardId: "E901", scenarioId: "S3", childOccurrenceIds: ["O307", "O308"],
      status: "confirmed", exampleOccurrenceId: "O308"},
    {id: "F102", parentCardId: "E902", scenarioId: "S3", childOccurrenceIds: ["O307", "O308"], status: "confirmed"},
  );
  model.occurrences.find(item => item.id === "O308").status = "proposed";
  const folder = join(directory, "design-examples");
  mkdirSync(folder);
  regenerate(join(folder, "model.json"), Buffer.from(JSON.stringify(model)));
  const url = pathToFileURL(join(folder, "board.html")).href;
  const inspector = page.locator("#inspector-body");
  const examples = inspector.locator(".business-examples");
  const selected = id => page.locator(".note.selected[data-id='" + id + "']");
  await page.goto(url + "#design/card-E8");
  assert(await selected("E8").isVisible());
  assert(await page.locator("#card-E901").isHidden());
  assert.match(await examples.innerText(), /Step 6 · O308\s+Proposed\s+[^\n]*2 items[\s\S]*E901 · Added 2 jars of jam/);
  assert.equal(await examples.locator("a[data-link-card='E901']").count(), 1);
  assert.equal(await inspector.getByRole("heading", {name: "Used in", exact: true}).count(), 0);
  assert.equal(await inspector.getByRole("heading", {name: "Business examples"}).count(), 1);
  assert.match(await inspector.innerText(), /Refines[\s\S]*E902/);
  assert.doesNotMatch(await inspector.innerText(), /Refines[\s\S]*E901/);

  await examples.locator("a[data-link-card='O308']").click();
  await page.waitForFunction(() => location.hash === "#process/scenario-S3/occurrence-O308");
  assert(await selected("O308").isVisible());
  await page.goBack();
  assert(await selected("E8").isVisible());
  await examples.locator("a[data-link-card='E901']").click();
  assert.equal(await page.locator("#world").getAttribute("data-board-view"), "big-picture");
  assert(await selected("E901").isVisible());
  await page.goto(url + "#design/card-E901");
  await page.waitForFunction(() => location.hash === "#big-picture/card-E901");
  assert(await selected("E901").isVisible());
  await page.goto(url + "#design/card-G1");
  const outgoing = inspector.getByRole("heading", {name: "Outgoing relations"}).locator("+ ul");
  assert.doesNotMatch(await outgoing.innerText(), /E901/);
  assert.match(await outgoing.innerText(), /G1 → E8\s+records · concerns · Proposed/);
  const historical = inspector.getByRole("heading", {name: "To historical examples"}).locator("+ ul");
  assert.match(await historical.innerText(), /G1 → E901\s+example under discussion · concerns · Proposed/);
  await page.goto(url + "#design/card-E902");
  assert(await selected("E902").isVisible(), "An unexplained refinement is still available in Design");

  async function fitSnapshot() {
    await page.goto(url + "#design");
    await page.locator("#fit-board").click();
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    const world = page.locator("#world");
    return [
      await world.getAttribute("style"),
      await page.locator("#minimap-content").innerHTML(),
      await page.locator("#zoom-level").innerText(),
    ];
  }
  const fitted = await fitSnapshot();
  model.cards.push({id: "E903", kind: "event", text: "Added 3 biscuit packs to the gift box", status: "confirmed",
    source: "Fictional workshop", bigPicture: true, step: 22});
  model.refinements.push({id: "F103", parentCardId: "E903", scenarioId: "S3",
    childOccurrenceIds: ["O312"], exampleOccurrenceId: "O312", status: "confirmed"});
  regenerate(join(folder, "model.json"), Buffer.from(JSON.stringify(model)));
  await page.reload();
  assert.deepEqual(await fitSnapshot(), fitted, "An added example preserves Design geometry, minimap and fit");

  model.refinements.push({id: "F104", parentCardId: "E901", scenarioId: "S2",
    childOccurrenceIds: ["O210"], exampleOccurrenceId: "O210", status: "confirmed"});
  regenerate(join(folder, "model.json"), Buffer.from(JSON.stringify(model)));
  await page.reload();
  await page.goto(url + "#design/card-E8");
  assert.doesNotMatch(await examples.innerText(), /E901/);
  assert.match(await inspector.innerText(), /Refines[\s\S]*E901/);
  await page.goto(url + "#design/card-E901");
  assert(await selected("E901").isVisible(), "Conflicting example annotations preserve the Design definition");
}

module.exports = {checkDesignBridge, checkDesignExamples};
