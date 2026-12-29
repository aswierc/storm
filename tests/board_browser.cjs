"use strict";

const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { join } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright");
const { checkScenarios, checkLargeBoard } = require("./scenarios_browser.cjs");
const { checkContextMap } = require("./context_browser.cjs");
const { checkDesignBridge, checkDesignExamples } = require("./design_browser.cjs");

const root = join(__dirname, "..");
const fixture = readFileSync(join(root, "examples", "order-pickup.json"));
const workshop = join(root, "storm", "workshop.py");

function regenerate(modelPath, bytes) {
  writeFileSync(modelPath, bytes);
  execFileSync(process.env.STORM_TEST_PYTHON || "python3", ["-B", workshop, modelPath]);
  assert.deepEqual(readFileSync(modelPath), bytes, "Generating views must not rewrite model.json");
}

async function paint(page) {
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}

async function checkFit(page, count) {
  await page.locator("#fit-board").click();
  await paint(page);
  const rectangles = await page.locator("article.note").evaluateAll(notes => notes.map(note => {
    const { left, top, right, bottom } = note.getBoundingClientRect();
    return { left, top, right, bottom };
  }));
  assert.equal(rectangles.length, count);
  const { width, height } = page.viewportSize();
  for (const [i, a] of rectangles.entries()) {
    assert(a.left >= 0 && a.top >= 0 && a.right <= width && a.bottom <= height,
      `Fit must include all cards, including Backlog (card ${i + 1})`);
    for (const b of rectangles.slice(i + 1)) {
      assert(a.right <= b.left || b.right <= a.left || a.bottom <= b.top || b.bottom <= a.top,
        `Cards must not overlap (card ${i + 1})`);
    }
  }

  await page.locator("#zoom-out").click();
  for (let i = 0; i < 3; i++) await page.keyboard.press("-");
  await page.waitForFunction(() => document.querySelector("#viewport").dataset.detail === "ids");
  const identifier = page.locator("#card-E3 .note-id");
  assert(await identifier.isVisible(), "Intermediate zoom shows card IDs");
  assert(await identifier.evaluate(id => id.scrollWidth <= id.clientWidth),
    "Intermediate zoom shows the full card ID");

  for (let i = 0; i < 7; i++) await page.keyboard.press("-");
  await page.waitForFunction(() => document.querySelector("#viewport").dataset.detail === "map");
  assert(await page.locator("#card-E3 .note-text").isHidden(), "Overview suppresses card body text");
  await page.locator("#fit-board").click();
  await page.locator("#card-E3 .note-text").waitFor();
}

async function checkCardTextDensity(page) {
  const box = page.locator("#card-P1 .note-hit");
  const checkLines = async (count, rich) => {
    const metrics = await box.evaluate((card, rich) => {
      const body = card.querySelector(".note-text");
      const original = body.textContent;
      body.textContent = "The shopper must confirm their preferred store pickup location before the order " +
        "is packed so the fulfillment team can ship it to the correct store.";
      try {
        const font = getComputedStyle(body);
        const lineHeight = parseFloat(font.lineHeight);
        const lines = Math.round(body.getBoundingClientRect().height / card.getBoundingClientRect().height *
          card.offsetHeight / lineHeight);
        const last = rich ? card.querySelector(".note-type") : body;
        return {fontSize: font.fontSize, lines,
          fits: last.getBoundingClientRect().bottom <= card.getBoundingClientRect().bottom,
          metadataVisible: getComputedStyle(card.querySelector(".note-type")).display !== "none"};
      } finally {
        body.textContent = original;
      }
    }, rich);
    assert.deepEqual(metrics, {fontSize: "14px", lines: count, fits: true, metadataVisible: rich},
      "Long card text fits with the metadata visible at high zoom");
  };

  await page.locator("#reset-view").click();
  await paint(page);
  await checkLines(5, false);
  await page.keyboard.press("+");
  await page.keyboard.press("+");
  await paint(page);
  await checkLines(4, true);
}

async function checkInspector(page) {
  await page.locator("#card-E3 .note-hit").click();
  const inspector = page.locator("#inspector");
  await inspector.waitFor();
  assert.match(await inspector.innerText(), /Pickup order released/);
  assert.match(await inspector.innerText(), /Incoming/i);
  assert.match(await inspector.innerText(), /Outgoing/i);
  const targets = await inspector.locator('a[href^="#card-"]').evaluateAll(links => links.map(link => link.hash));
  assert.deepEqual(targets.sort(), ["#card-B1", "#card-C2", "#card-E4", "#card-G1"]);
  assert.equal(await page.locator("#connections path.connection").count(), 4);
  await page.locator("#connection-mode").selectOption("off");
  assert.equal(await page.locator("#connections path.connection").count(), 0);
  await page.locator("#connection-mode").selectOption("all");
  assert.equal(await page.locator("#connections path.connection").count(), 19);
  await page.locator("#connection-mode").selectOption("selection");
  await inspector.locator('a[href="#card-B1"]').click();
  assert.match(await inspector.innerText(), /Bounded Context/);
  assert.equal(await page.locator("#card-B1 .note-hit").getAttribute("aria-pressed"), "true");
  await page.keyboard.press("Escape");
  await inspector.waitFor({ state: "hidden" });
}

async function checkControls(page) {
  await page.locator("#fit-board").click();
  const search = page.locator("#search");
  await search.fill("E1");
  await search.press("Enter");
  await page.locator("#inspector").waitFor();
  assert.match(await page.locator("#inspector").innerText(), /Pickup preference recorded/);
  await page.keyboard.press("Escape");
  await search.fill("");
  await page.locator("#fit-board").click();
  await paint(page);
  const original = await page.locator("#card-E1").boundingBox();
  await page.locator(".filters summary").click();
  await page.locator("#kind").selectOption("event");
  assert.equal(await page.locator("article.note:visible").count(), 4);
  await paint(page);
  const filtered = await page.locator("#card-E1").boundingBox();
  assert.deepEqual(filtered, original, "Filters must preserve the screen position of matching cards");
  await page.locator("#reset").click();
  await page.keyboard.press("Escape");

  assert.equal(await page.getByRole("button", {name: /compact/i}).count(), 0);
  await page.locator("#focus-mode").click();
  assert.equal(await page.locator("#focus-mode").getAttribute("aria-pressed"), "true");
  assert(await page.locator("#card-H1").isVisible());
  assert(await page.locator("#card-E1").isVisible());
  assert(!await page.locator("#card-E4").isVisible() ||
    await page.locator("#card-E4").evaluate(note => note.classList.contains("dimmed")));
  await page.locator("#focus-mode").click();
}

async function switchBoard(page, key) {
  const button = page.locator(`.board-tabs [data-board-view="${key}"]`);
  await button.click();
  assert.equal(await button.getAttribute("aria-pressed"), "true");
  assert.equal(await page.locator("#world").getAttribute("data-board-view"), key);
  await paint(page);
}

async function checkLegend(page, directory) {
  const folder = join(directory, "legend");
  mkdirSync(folder);
  const model = JSON.parse(readFileSync(join(root, "examples", "gift-box.json")));
  model.cards.push({id: "R1", kind: "requirement", text: "Each item needs a free slot", status: "confirmed",
    source: "Fictional workshop"});
  model.links.push({from: "C1", to: "R1", label: "needs", status: "confirmed"});
  const modelPath = join(folder, "model.json");
  const boardURL = pathToFileURL(join(folder, "board.html")).href;
  regenerate(modelPath, Buffer.from(JSON.stringify(model)));
  await page.goto(boardURL + "#process/scenario-S3");

  const legend = page.locator(".board-status .legend");
  const toggle = legend.locator(":scope > summary");
  const rows = legend.locator("[data-legend-kind]");
  const displayedRows = legend.locator("[data-legend-kind]:visible");
  const flyout = legend.locator(":scope > .flyout");
  const world = page.locator("#world");
  const notes = world.locator("article.note:visible");
  const events = world.locator('article.note[data-kind="event"]:visible');
  const eventRow = legend.locator('[data-legend-kind="event"]');
  const highlights = world.locator(".note.legend-highlight:visible");
  const activeKind = () => world.getAttribute("data-legend-kind");
  const assertCurrentTypes = async () => {
    const kinds = new Set(await notes.evaluateAll(cards => cards.map(card => card.dataset.kind)));
    const labels = await displayedRows.evaluateAll(buttons => buttons.map(button => button.dataset.legendKind));
    assert.deepEqual(labels.sort(), [...kinds].sort(), "The legend reflects the displayed cards");
  };
  assert.equal(await legend.getAttribute("open"), null, "The legend starts collapsed");
  await toggle.click();
  await assertCurrentTypes();
  assert.equal(await events.count(), 3);

  await eventRow.hover();
  assert.equal(await activeKind(), "event");
  assert.equal(await highlights.count(), 3, "Hover highlights all occurrences of the event type");
  assert.equal(await world.locator('.note.legend-highlight[data-kind="event"]:visible').count(), 3);
  assert(await highlights.first().locator(".note-hit").evaluate(card => {
    const style = getComputedStyle(card);
    return style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0;
  }), "Highlighted cards have a visible outline");
  await page.locator("#fit-board").hover();
  assert.equal(await activeKind(), null);
  assert.equal(await highlights.count(), 0);

  await toggle.focus();
  await page.keyboard.press("Tab");
  const focusedRow = displayedRows.first();
  assert(await focusedRow.evaluate(button => button === document.activeElement));
  assert.equal(await activeKind(), await focusedRow.getAttribute("data-legend-kind"));
  await page.locator("#search").focus();
  assert.equal(await activeKind(), null, "Moving keyboard focus away clears the preview");

  await page.locator("#fit-board").click();
  await page.locator("#occurrence-O308 .note-hit").click();
  assert(await legend.evaluate(panel => panel.open), "Selecting a card keeps the legend pinned");
  await eventRow.hover();
  assert(await page.locator("#occurrence-O308.selected").isVisible(), "Preview preserves selection");
  await page.locator("#close-inspector").click();
  await page.locator(".filters summary").click();
  await page.locator("#kind").selectOption("command");
  await assertCurrentTypes();
  await page.locator(".help summary").click();
  assert(await legend.evaluate(panel => panel.open), "The pinned legend stays open alongside Help");
  await page.locator(".help summary").click();
  await page.locator(".filters summary").click();
  await page.locator("#kind").selectOption("");
  await page.locator(".filters summary").click();

  await switchBoard(page, "design");
  await assertCurrentTypes();
  const background = element => element.evaluate(node => getComputedStyle(node).backgroundColor);
  const rule = page.locator("#card-R1.design-rule .note-hit");
  assert(await rule.isVisible());
  assert.equal(await background(legend.locator('[data-legend-kind="requirement"] code')), await background(rule),
    "The requirement swatch uses the Design card color");
  assert.equal(await activeKind(), null);
  await page.reload();
  await displayedRows.first().waitFor();
  assert(await legend.evaluate(panel => panel.open), "The legend stays expanded after refreshing");

  const desktop = page.viewportSize();
  for (const viewport of [desktop, {width: 390, height: 780}]) {
    await page.setViewportSize(viewport);
    const panel = await flyout.boundingBox();
    assert(panel && panel.x >= 0 && panel.y >= 0 &&
      panel.x + panel.width <= viewport.width && panel.y + panel.height <= viewport.height,
      "The open legend fits the screen");
    const count = await page.locator("#count").boundingBox();
    assert(count && panel.y + panel.height <= count.y, "Legend leaves the card count clear");
    const backlog = page.locator("#toggle-unassigned");
    if (await backlog.isVisible()) {
      const box = await backlog.boundingBox();
      assert(panel.y + panel.height <= box.y, "Legend leaves the Backlog control clear");
    }
  }
  await page.goto(boardURL + "#process/scenario-S3");
  await page.locator("#fit-board").click();
  await paint(page);
  const panel = await flyout.boundingBox();
  assert(panel && await notes.count() > 0);
  const inside = await notes.evaluateAll((cards, panel) => cards.map(card => card.getBoundingClientRect())
    .every(rect => rect.left >= 0 && rect.top >= 0 && rect.right <= innerWidth && rect.bottom <= innerHeight &&
      (rect.right <= panel.x || rect.left >= panel.x + panel.width ||
        rect.bottom <= panel.y || rect.top >= panel.y + panel.height)), panel);
  assert(inside, "Fit board keeps scenario cards in view and clear of the pinned legend on a phone");
  await page.setViewportSize(desktop);
  await page.locator("#fit-board").click();
  await toggle.click();
  await paint(page);
  await page.reload();
  assert.equal(await legend.getAttribute("open"), null, "Collapsing the legend persists after refreshing");

  const empty = {version: 1, title: "Gift box planning", stage: "process-level",
    focus: "", next: "", cards: [], links: []};
  regenerate(modelPath, Buffer.from(JSON.stringify(empty)));
  await page.goto(boardURL + "#overview");
  await page.reload();
  await toggle.click();
  assert(await rows.count() > 0);
  assert.equal(await displayedRows.count(), await rows.count(), "An empty board shows the complete color key");
}

async function checkStageFeedback(page, modelPath) {
  const model = JSON.parse(fixture);
  delete model.cards.find(card => card.id === "C1").step;
  model.cards.push({ id: "H2", kind: "hotspot", status: "open", text: "Confirm the fallback delivery option" });
  regenerate(modelPath, Buffer.from(JSON.stringify(model)));
  await page.reload();

  const geometry = () => page.locator("#card-E1").getAttribute("style");
  const overviewGeometry = await geometry();
  await switchBoard(page, "process");
  assert(await page.locator("#card-D1").isHidden());
  assert(await page.locator("#card-C1").isVisible());
  const processGeometry = await geometry();
  assert.notEqual(processGeometry, overviewGeometry, "Process arranges event and command cards around their links");
  await page.locator("#fit-board").click();
  await page.locator("#zoom-out").click();
  await paint(page);
  const processPosition = await page.locator("#card-E1").boundingBox();
  const processZoom = await page.locator("#zoom-level").innerText();
  await switchBoard(page, "overview");
  await page.locator("#reset-view").click();
  await switchBoard(page, "process");
  assert.equal(await page.locator("#zoom-level").innerText(), processZoom);
  assert.deepEqual(await page.locator("#card-E1").boundingBox(), processPosition);
  await page.reload();
  await paint(page);
  assert.equal(await page.locator("#world").getAttribute("data-board-view"), "process");
  assert.deepEqual(await page.locator("#card-E1").boundingBox(), processPosition);

  const filters = page.locator(".filters summary");
  const total = page.locator("#filter-count");
  const backlog = page.locator("#fit-filter-backlog");
  await filters.click();
  assert.equal(await backlog.innerText(), "Backlog 1", "An attached command is outside the backlog");
  await backlog.click();
  assert.equal(await page.locator(".filters").getAttribute("open"), null);
  await paint(page);
  assert(await page.locator("#card-H2").evaluate(card => {
    const rect = card.getBoundingClientRect();
    return rect.left >= 0 && rect.top >= 0 && rect.right <= innerWidth && rect.bottom <= innerHeight;
  }), "Jumping to Backlog brings matching cards into the viewport");

  await filters.click();
  await page.locator("#kind").selectOption("event");
  assert.match(await total.innerText(), /^4 of /);
  assert(await backlog.isDisabled());
  assert(await page.locator("#go-backlog").isDisabled());
  await page.locator("#toggle-backlog").check();
  await page.locator("#reset").click();
  assert.equal(await page.locator("#toggle-backlog").isChecked(), false);
  assert(await page.locator("#filter-badge").isHidden());
  await page.keyboard.press("Escape");

  await switchBoard(page, "context");
  await page.locator("#context-map").waitFor();
  assert(await page.locator("#context-map-scenario-control").isHidden(), "A legacy workshop has no scenario overlay");
  await page.locator("#show-context-cards").click();
  assert(await page.locator("#card-B1").isVisible());
  assert(await page.locator("#card-C1").isHidden());
  const edges = page.locator("#connections path.connection");
  assert.equal(await edges.count(), 1, "Cards shows the direct relationship between bounded contexts in Selection mode");
  assert.equal(await edges.first().locator("title").textContent(), "defines the meaning of pickup readiness for");
  const frameRoute = await edges.first().evaluate(path => {
    const bounds = node => {
      const px = property => parseFloat(node.style[property]);
      return [px("left"), px("top"), px("left") + px("width"), px("top") + px("height")];
    };
    const frames = [...document.querySelectorAll(".stage-frame")].map(bounds);
    const contains = ([left, top, right, bottom], x, y) => x > left && x < right && y > top && y < bottom;
    const length = path.getTotalLength();
    const points = Array.from({length: 21}, (_, n) => path.getPointAtLength(n * length / 20));
    const nearFrame = (id, point) => {
      const [x, y] = bounds(document.querySelector("#card-" + id));
      const [left, top, right, bottom] = frames.find(frame => contains(frame, x, y));
      return Math.min(Math.abs(point.x - left), Math.abs(point.x - right),
                       Math.abs(point.y - top), Math.abs(point.y - bottom)) <= 3;
    };
    return nearFrame("B1", points[0]) && nearFrame("B2", points.at(-1))
      && points.every(point => !frames.some(frame => contains(frame, point.x, point.y)));
  });
  assert(frameRoute, "The arrow connects the two frame boundaries without crossing a frame");
  await page.locator("#connection-mode").selectOption("all");
  assert((await edges.count()) > 1, "All mode still shows card relationships outside the default map");
  await page.locator("#connection-mode").selectOption("off");
  assert.equal(await page.locator("#connections path.connection").count(), 0);
  await page.locator("#connection-mode").selectOption("selection");
  const search = page.locator("#search");
  await search.fill("C1");
  await search.press("Enter");
  await page.locator("#card-C1.selected").waitFor();
  await search.fill("");
  await page.locator("#show-in-view").selectOption("process");
  assert.equal(await page.locator("#world").getAttribute("data-board-view"), "process");
  await page.locator("#card-C1.selected").waitFor();
  await page.keyboard.press("Escape");
  assert(await page.locator("#inspector").isHidden());
}

async function checkRefresh(page, modelPath) {
  const hasStorage = await page.evaluate(() => {
    try {
      localStorage.setItem("storm-test-storage", "ok");
      localStorage.removeItem("storm-test-storage");
      return true;
    } catch {
      return false;
    }
  });
  if (!hasStorage) {
    console.warn("Skipping camera restoration because local file storage is unavailable.");
    return;
  }

  const search = page.locator("#search");
  await search.fill("E4");
  await search.press("Enter");
  await page.locator("#inspector").waitFor();
  await page.locator("#zoom-in").click();
  await page.locator("#zoom-in").click();
  const anchorKey = "storm-camera-v1:" + new URL(page.url()).pathname;
  await page.waitForFunction(key => JSON.parse(localStorage.getItem(key))?.anchor?.id === "E4", anchorKey);

  const anchor = page.locator("#card-E4");
  const position = await anchor.boundingBox();
  const oldX = Number(await anchor.getAttribute("data-x"));
  const oldZoom = await page.locator("#zoom-level").innerText();

  const updated = JSON.parse(fixture);
  for (let index = 1; index <= 18; index++) {
    updated.cards.push({ id: `R${index}`, kind: "requirement", text: "Confirm the pickup preference",
      status: "proposed", step: 1 });
  }
  regenerate(modelPath, Buffer.from(JSON.stringify(updated)));
  await page.reload();
  assert(Number(await anchor.getAttribute("data-x")) > oldX, "The added cards must shift the anchor in board coordinates");
  const restored = await anchor.boundingBox();
  assert.equal(await page.locator("#zoom-level").innerText(), oldZoom);
  assert(Math.abs(restored.x - position.x) < 1 && Math.abs(restored.y - position.y) < 1,
    "The same card must remain at the same screen position after regeneration");
}

async function checkCardLinks(page, boardURL) {
  const freshTab = await page.context().newPage();
  try {
    await freshTab.goto(boardURL + "#process/card-C1");
    assert.equal(await freshTab.locator("#world").getAttribute("data-board-view"), "process");
    assert(await freshTab.locator("#card-C1").evaluate(card => card.classList.contains("selected")));
  } finally {
    await freshTab.close();
  }
  await page.evaluate(() => {
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: {
      writeText: async url => { window.copiedCardURL = url; }
    }});
  });
  await page.goto(boardURL + "#card-E1");
  assert.equal(await page.locator("#world").getAttribute("data-board-view"), "overview");
  await page.locator("#card-E1.selected").waitFor();
  await page.locator("#copy-card-link").click();
  assert.equal(await page.evaluate(() => window.copiedCardURL), boardURL + "#card-E1");
  assert.match(await page.locator("#copy-card-link").innerText(), /Copied/);

  await page.evaluate(() => {
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: {
      writeText: async () => { throw new Error("Clipboard unavailable"); }
    }});
  });
  await page.click(".filters summary");
  await page.selectOption("#kind", "event");
  if (await page.locator("#toggle-backlog").count()) await page.check("#toggle-backlog");
  assert(await page.locator("#card-C1").isHidden());
  await page.goto(boardURL + "#card-C1");
  await page.waitForFunction(() => document.getElementById("card-C1").classList.contains("selected"));
  assert(await page.locator("#card-C1").isVisible());
  await page.locator("#copy-card-link").click();
  const fallback = page.locator("#card-link-address");
  assert.equal(await fallback.inputValue(), boardURL + "#card-C1");
  assert(await fallback.evaluate(input =>
    document.activeElement === input && input.selectionStart === 0 && input.selectionEnd === input.value.length));
  await page.locator("#close-inspector").click();
  assert.equal(new URL(page.url()).hash, "");
  await page.goto(boardURL + "#card-Missing");
  await page.locator("#inspector").waitFor({ state: "hidden" });
  assert.equal(await page.locator("article.note.selected").count(), 0);
}

async function checkDesign(page, directory) {
  const designDirectory = join(directory, "design");
  mkdirSync(designDirectory);
  const designModel = join(designDirectory, "model.json");
  const sample = readFileSync(join(root, "examples", "order-fulfillment.json"));
  const boardURL = pathToFileURL(join(designDirectory, "board.html")).href;
  regenerate(designModel, sample);
  await page.goto(boardURL + "#design");

  const aggregate = page.locator("#card-G1");
  const command = page.locator("#card-C1");
  const event = page.locator("#card-E1");
  const policy = page.locator("#card-P1");
  const secondCommand = page.locator("#card-C6");
  assert(await page.locator('.aggregate-boundary[data-aggregate-id="G1"][data-state="confirmed"]').count());
  assert(await page.locator('.aggregate-boundary[data-aggregate-id="G2"][data-state="proposed"]').count());
  assert(await page.locator("#card-R1.design-rule").isVisible());
  const x = async card => Number(await card.getAttribute("data-x"));
  assert(await x(command) < await x(aggregate) && await x(aggregate) < await x(event));
  assert(await x(event) < await x(policy) && await x(policy) < await x(secondCommand));

  const paths = page.locator("#connections path.connection");
  const connectionMode = page.locator("#connection-mode");
  assert.equal(await paths.count(), 2, "Selection mode starts with the explicit cross-aggregate policy links");
  await connectionMode.selectOption("all");
  assert.equal(await paths.count(), JSON.parse(sample).links.length);
  const clearTracks = await paths.evaluateAll(edges => {
    const boxes = new Map([...document.querySelectorAll(".note:not([hidden])")].map(note => {
      const x = Number(note.dataset.x), y = Number(note.dataset.y);
      return [note.dataset.id, {x, y, right: x + note.offsetWidth, bottom: y + note.offsetHeight}];
    }));
    const byEdge = edge => {
      const {from, to} = edge.dataset;
      const coords = edge.getAttribute("d").match(/-?\d+(?:\.\d+)?/g).map(Number);
      const points = [];
      for (let i = 0; i < coords.length; i += 2) points.push(coords.slice(i, i + 2));
      const touches = ([x, y], bounds) =>
        x >= bounds.x - 3 && x <= bounds.right + 3 && y >= bounds.y - 3 && y <= bounds.bottom + 3;
      if (!touches(points[0], boxes.get(from)) || !touches(points.at(-1), boxes.get(to))) return false;
      for (let i = 1; i < points.length; i++) {
        const [ax, ay] = points[i - 1], [bx, by] = points[i];
        if (ax !== bx && ay !== by) return false;
        for (const box of boxes.values()) {
          if (ax === bx && ax > box.x && ax < box.right &&
            Math.min(ay, by) < box.bottom && Math.max(ay, by) > box.y) return false;
          if (ay === by && ay > box.y && ay < box.bottom &&
            Math.min(ax, bx) < box.right && Math.max(ax, bx) > box.x) return false;
        }
      }
      return edge.getAttribute("marker-end") === "url(#storm-arrow)";
    };
    return edges.filter(edge => !byEdge(edge)).map(edge => edge.dataset.from + "→" + edge.dataset.to);
  });
  assert.deepEqual(clearTracks, [], "Design paths follow link direction and avoid all visible cards");
  await connectionMode.selectOption("off");
  assert.equal(await paths.count(), 0);
  await connectionMode.selectOption("selection");
  await page.goto(boardURL + "#design/card-G1");
  await page.locator("#card-G1.selected").waitFor();
  assert.equal(await paths.count(), 12, "Selection draws each of the aggregate's explicit relations");
  await paint(page);
  const labelLayout = await page.locator("#connections text.connection-label:visible").evaluateAll(labels => {
    const boxes = labels.filter(label => getComputedStyle(label).visibility === "visible")
      .map(label => ({text: label.textContent, box: label.getBBox()}));
    const collisions = [];
    for (const [index, a] of boxes.entries()) {
      for (const b of boxes.slice(index + 1)) {
        if (a.box.x < b.box.x + b.box.width && b.box.x < a.box.x + a.box.width &&
            a.box.y < b.box.y + b.box.height && b.box.y < a.box.y + a.box.height) {
          collisions.push([a.text, b.text]);
        }
      }
    }
    return {visible: boxes.length, collisions};
  });
  assert(labelLayout.visible > 0, "The selected aggregate has readable on-board labels");
  assert.deepEqual(labelLayout.collisions, [], "Visible SVG relation labels do not collide");
  await switchBoard(page, "overview");
  await page.locator("#card-G1.selected").waitFor();
  await switchBoard(page, "design");
  await page.locator("#card-G1.selected").waitFor();
  await page.locator("#close-inspector").click();

  const toggle = page.locator("#toggle-unassigned");
  assert.equal(await toggle.getAttribute("aria-expanded"), "false");
  assert(await page.locator("#card-E7").isHidden());
  await toggle.click();
  assert.equal(await toggle.getAttribute("aria-expanded"), "true");
  assert(await page.locator("#card-E7").isVisible());
  await toggle.click();
  await page.goto(boardURL + "#design/card-E7");
  await page.locator("#card-E7.selected").waitFor();
  assert(await page.locator("#card-E7").isVisible());
  await toggle.click();
  assert.equal(await toggle.getAttribute("aria-expanded"), "false");
  assert(await page.locator("#card-E7").isHidden());
  assert.equal(await page.locator("#card-E7.selected").count(), 0);
  assert.equal(new URL(page.url()).hash, "#design");

  await toggle.click();
  await paint(page);
  const position = await page.locator("#card-E7").boundingBox();
  await page.reload();
  await paint(page);
  assert.equal(await toggle.getAttribute("aria-expanded"), "true");
  assert.deepEqual(await page.locator("#card-E7").boundingBox(), position);

  const discovery = JSON.parse(sample);
  const aggregates = new Set(discovery.cards.filter(card => card.kind === "aggregate").map(card => card.id));
  discovery.cards = discovery.cards.filter(card => !aggregates.has(card.id));
  discovery.links = discovery.links.filter(edge => !aggregates.has(edge.from) && !aggregates.has(edge.to));
  regenerate(designModel, Buffer.from(JSON.stringify(discovery)));
  await page.goto(boardURL + "#design");
  await page.reload();
  assert.equal(await page.locator(".aggregate-boundary").count(), 0);
  assert(await page.locator(".stage-frame").count() > 0);
  assert(await page.locator("#card-C4").isVisible());
  assert(await page.locator("#card-R1").isVisible());
  assert(await page.locator("#card-E4").isVisible());
}

async function checkLongDesignText(page, directory) {
  const longTextDirectory = join(directory, "design-long-text");
  mkdirSync(longTextDirectory);
  const modelPath = join(longTextDirectory, "model.json");
  const boardURL = pathToFileURL(join(longTextDirectory, "board.html")).href;
  const model = JSON.parse(readFileSync(join(root, "examples", "order-fulfillment.json")));
  const name = "Customer Order Packing and Split Shipment Eligibility for Items Held Across Regional Warehouses";
  const rule = "Pack only items with stock reserved for this order. Keep the packed quantities within the " +
    "ordered quantities, even if a second packing request arrives while the first is in progress. " +
    "Reject a repeated request once packing begins.";
  const aggregate = model.cards.find(card => card.id === "G1");
  aggregate.text = name;
  aggregate.status = "disputed";
  model.cards.find(card => card.id === "R1").text = rule;
  regenerate(modelPath, Buffer.from(JSON.stringify(model)));
  await page.goto(boardURL + "#design");
  await page.locator("#fit-board").click();
  await paint(page);

  const boundary = page.locator('.aggregate-boundary[data-aggregate-id="G1"][data-state="disputed"]');
  assert.equal(await boundary.locator(".aggregate-state").textContent(), "Disputed");
  assert.equal(await boundary.locator(".aggregate-name").textContent(), name);
  assert(await boundary.evaluate(frame => {
    const title = frame.querySelector(".aggregate-name");
    const header = frame.querySelector("h3").getBoundingClientRect();
    const status = frame.querySelector(".aggregate-state").getBoundingClientRect();
    const box = frame.getBoundingClientRect();
    return title.scrollWidth > title.clientWidth && getComputedStyle(title).textOverflow === "ellipsis" &&
      header.left >= box.left && status.right <= box.right && status.bottom <= header.bottom;
  }), "The full title is retained and ellipsized without displacing the status");

  const fits = await page.locator("#world").evaluate(world => {
    const cards = [...world.querySelectorAll(".note:not([hidden])")].map(note => note.getBoundingClientRect());
    const frames = [...world.querySelectorAll(".aggregate-boundary")].map(frame => frame.getBoundingClientRect());
    const allFit = [...cards, ...frames].every(box =>
      box.left >= 0 && box.top >= 0 && box.right <= innerWidth && box.bottom <= innerHeight);
    const overlap = boxes => boxes.some((a, index) => boxes.slice(index + 1).some(b =>
      a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom));
    return allFit && !overlap(cards) && !overlap(frames);
  });
  assert(fits, "Long names and descriptions fit the viewport without overlapping cards or boundaries");

  for (const [id, text] of [["G1", name], ["R1", rule]]) {
    await page.goto(boardURL + "#design/card-" + id);
    await page.locator("#card-" + id + ".selected").waitFor();
    assert.equal(await page.locator("#inspector .full-text").textContent(), text);
  }
}

async function assertProcessRoutes(paths, expectedLinks) {
  const tracks = await paths.evaluateAll(edges => {
    const notes = new Map([...document.querySelectorAll(".note:not([hidden])")].map(note => {
      const {x, y} = note.dataset;
      const left = Number(x), top = Number(y);
      return [note.dataset.id, {left, top, right: left + note.offsetWidth, bottom: top + note.offsetHeight}];
    }));
    const closeTo = (point, box) => box && point.x >= box.left - 4 && point.y >= box.top - 4 &&
      point.x <= box.right + 4 && point.y <= box.bottom + 4;
    const inside = (point, box) => point.x > box.left + 0.25 && point.y > box.top + 0.25 &&
      point.x < box.right - 0.25 && point.y < box.bottom - 0.25;
    return edges.map(path => {
      const {from, to} = path.dataset;
      const length = path.getTotalLength(), samples = Math.ceil(length / 2);
      let avoidsCards = true;
      for (let i = 1; i < samples && avoidsCards; i++) {
        const point = path.getPointAtLength(i * length / samples);
        avoidsCards = ![...notes.values()].some(box => inside(point, box));
      }
      return {
        from, to, avoidsCards, arrow: Boolean(path.getAttribute("marker-end")),
        correctDirection: closeTo(path.getPointAtLength(0), notes.get(from)) &&
          closeTo(path.getPointAtLength(length), notes.get(to))
      };
    });
  });
  const actual = tracks.map(({from, to}) => from + "→" + to).sort();
  assert.deepEqual(actual, expectedLinks.map(({from, to}) => from + "→" + to).sort());
  for (const track of tracks) {
    assert(track.correctDirection && track.avoidsCards && track.arrow,
      `Process route must connect ${track.from} to ${track.to} without crossing cards`);
  }
}

async function checkProcess(page, directory) {
  const path = join(directory, "process");
  mkdirSync(path);
  const modelPath = join(path, "model.json");
  const boardURL = pathToFileURL(join(path, "board.html")).href;
  const sample = JSON.parse(readFileSync(join(root, "examples", "cart-coupon.json")));
  const card = id => page.locator("#card-" + id);
  const mode = page.locator("#connection-mode");
  const paths = page.locator("#connections path.connection");
  const x = async id => Number(await card(id).getAttribute("data-x"));
  const y = async id => Number(await card(id).getAttribute("data-y"));
  for (const steps of [true, false]) {
    if (!steps) for (const item of sample.cards) delete item.step;
    regenerate(modelPath, Buffer.from(JSON.stringify(sample)));
    await page.goto(boardURL + "#process");
    await page.reload();
    assert.equal(await mode.inputValue(), "flow");
    for (const {id} of sample.cards) assert(await card(id).isVisible(), id + " is part of the modeled flow");
    assert(await page.locator("#toggle-backlog").isHidden());
    assert(await y("V1") < await y("A1"), "Decision input sits above its actor");
    const path = ["A1", "C1", "E1", "P1", "C2", "E4"];
    const origins = await Promise.all(path.map(x));
    for (let i = 1; i < origins.length; i++) assert(origins[i - 1] < origins[i], "The primary path reads left to right");
    const branches = await Promise.all(["E2", "E3", "P1"].map(y));
    assert.equal(new Set(branches).size, branches.length, "Sibling branches are visually distinct");
    const actor = await card("A1").boundingBox(), command = await card("C1").boundingBox();
    assert(actor.width < command.width && actor.height < command.height);
    assert(await card("A1").locator(".actor-icon").isVisible());
    await assertProcessRoutes(paths, sample.links);
    await page.locator("#fit-board").click();
    await paint(page);
    const labels = await page.locator("#connections text.connection-label:visible").allTextContents();
    assert(labels.some(label => label === "if minimum subtotal is met"), "Flow shows an outcome condition inline");
  }

  const expanded = {
    ...sample, cards: [...sample.cards,
      { id: "H1", kind: "hotspot", status: "resolved", text: "When is the coupon code checked?", note: "Before applying it to the cart." },
      { id: "H2", kind: "hotspot", status: "open", text: "When is a retry useful?" },
      { id: "H3", kind: "hotspot", status: "open", text: "Which request starts checkout?" },
      { id: "G1", kind: "aggregate", status: "proposed", text: "Shopping cart" }],
    links: [...sample.links,
      { from: "H1", to: "C1", relation: "concerns", label: "coupon code check", status: "confirmed" },
      { from: "H2", to: "P1", relation: "concerns", label: "retry", status: "open" },
      { from: "C1", to: "G1", label: "handled by", status: "proposed" }],
  };
  regenerate(modelPath, Buffer.from(JSON.stringify(expanded)));
  await page.reload();
  assert(await card("H2").isVisible());
  assert(await card("H1").isHidden());
  assert(await card("H3").isHidden());
  assert.equal(await paths.count(), 8);

  const filters = page.locator(".filters summary");
  await filters.click();
  assert(await page.locator("#hide-resolved").isChecked());
  await page.locator("#hide-resolved").uncheck();
  assert(await card("H1").isVisible());
  await page.locator("#hide-resolved").check();
  assert(await card("H1").isHidden());
  await page.locator("#toggle-backlog").uncheck();
  assert(await card("H3").isVisible());
  await page.locator("#toggle-backlog").check();
  assert(await card("H3").isHidden());
  await filters.click();

  const search = page.locator("#search");
  await search.fill("coupon code checked");
  await search.press("Enter");
  await page.locator("#card-H1.selected").waitFor();
  await page.keyboard.press("Escape");
  await search.fill("");
  await page.goto(boardURL + "#process/card-H1");
  await page.locator("#card-H1.selected").waitFor();
  await page.locator("#inspector a[data-link-card='C1']").click();
  await page.locator("#card-C1.selected").waitFor();
  assert.equal(await mode.inputValue(), "flow", "Selection does not disable the process flow");
  await mode.selectOption("selection");
  assert((await paths.count()) > 0 && (await paths.count()) < 8);
  await mode.selectOption("all");
  assert((await paths.count()) > 8, "All also draws visible links to Hot Spots");
  await mode.selectOption("off");
  assert.equal(await paths.count(), 0);
  await mode.selectOption("flow");
  await switchBoard(page, "design");
  await page.locator("#card-C1.selected").waitFor();
  assert.equal(await mode.inputValue(), "selection");
  await switchBoard(page, "process");
  await page.locator("#card-C1.selected").waitFor();
  assert.equal(await mode.inputValue(), "flow");
  await page.locator("#show-in-view").selectOption("design");
  await page.locator("#card-C1.selected").waitFor();
  assert.equal(await page.locator("#world").getAttribute("data-board-view"), "design");
}

async function checkProcessReturn(page, directory) {
  const path = join(directory, "process-return");
  mkdirSync(path);
  const modelPath = join(path, "model.json");
  const sample = JSON.parse(readFileSync(join(root, "examples", "cart-coupon.json")));
  const legacy = sample.links.find(edge => edge.from === "E1" && edge.to === "E2");
  delete legacy.relation;
  legacy.label = "related";
  sample.cards.find(card => card.id === "E4").step = 2;
  sample.links.push({ from: "E4", to: "C1", label: "when reviewed again", status: "disputed", relation: "triggers" });
  regenerate(modelPath, Buffer.from(JSON.stringify(sample)));
  await page.goto(pathToFileURL(join(path, "board.html")).href + "#process");
  const paths = page.locator("#connections path.connection");
  assert.equal(await paths.count(), 9);
  const neutral = page.locator("#connections path[data-from='E1'][data-to='E2']");
  const back = page.locator("#connections path[data-from='E4'][data-to='C1']");
  assert.equal(await neutral.getAttribute("data-flow-kind"), "reference");
  assert.equal(await back.getAttribute("data-status"), "disputed");
  assert.notEqual(await neutral.getAttribute("marker-end"), await back.getAttribute("marker-end"));
  await assertProcessRoutes(paths, sample.links);
}

async function main() {
  const directory = mkdtempSync(join(tmpdir(), "storm-board-"));
  let browser;
  try {
    const model = join(directory, "model.json");
    regenerate(model, fixture);
    browser = await chromium.launch({ executablePath: process.env.STORM_TEST_BROWSER || undefined });
    const context = await browser.newContext({ offline: true, reducedMotion: "reduce",
      viewport: { width: 1440, height: 900 } });
    context.setDefaultTimeout(5000);
    const page = await context.newPage();
    const errors = [], externalRequests = [];
    page.on("pageerror", error => errors.push(error.message));
    page.on("console", message => { if (message.type() === "error") errors.push(message.text()); });
    page.on("request", request => { if (!request.url().startsWith("file:")) externalRequests.push(request.url()); });
    await page.goto(pathToFileURL(join(directory, "board.html")).href);
    await checkFit(page, JSON.parse(fixture).cards.length);
    await checkCardTextDensity(page);
    await page.locator("#fit-board").click();
    await checkInspector(page);
    await checkControls(page);
    await checkRefresh(page, model);
    await checkStageFeedback(page, model);
    await checkCardLinks(page, pathToFileURL(join(directory, "board.html")).href);
    await checkDesign(page, directory);
    await checkLongDesignText(page, directory);
    await checkProcess(page, directory);
    await checkProcessReturn(page, directory);
    await checkScenarios(page, directory, regenerate);
    await checkContextMap(page, directory, regenerate);
    await checkDesignBridge(page, directory, regenerate);
    await checkDesignExamples(page, directory, regenerate);
    await checkLargeBoard(page, directory, regenerate);
    await checkLegend(page, directory);
    assert.deepEqual(errors, []);
    assert.deepEqual(externalRequests, []);
    console.log("Offline board browser checks passed.");
  } finally {
    try {
      await browser?.close();
    } finally {
      rmSync(directory, { recursive: true, force: true });
    }
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
