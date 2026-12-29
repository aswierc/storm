(() => {
  "use strict";

  const viewport = document.getElementById("viewport");
  const world = document.getElementById("world");
  const overview = document.getElementById("minimap");
  const inspector = document.getElementById("inspector");
  const zoomLevel = document.getElementById("zoom-level");
  const previous = document.getElementById("previous-step");
  const next = document.getElementById("next-step");
  const {notes: allNotes} = window.stormData;
  let width, height, notes, steps;
  let suppressedIds = new Set();
  const svgNS = "http://www.w3.org/2000/svg";
  const maximumZoom = 4;
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  // Storage is local to this generated file, even when a browser shares a file: origin.
  const storagePrefix = "storm-camera-v1:" + location.pathname;
  const boardViews = new Map();
  let activeBoard = "overview";
  let cameraScope = "";
  const storageKey = () => {
    const board = activeBoard === "overview" ? storagePrefix : storagePrefix + "#" + activeBoard;
    return cameraScope ? board + "/" + cameraScope : board;
  };
  const pointers = new Map();

  let view = {x: 24, y: 92, scale: 1};
  let visibleIds;
  let selectionIds = [];
  let overviewNodes;
  let frame = 0;
  let animation = null;
  let animationTarget;
  let saveTimer;
  let space = false;
  let spaceDragged = false;
  let gesture;
  let safariPinch;
  let suppressClick = false;

  function point(event, element = viewport) {
    const bounds = element.getBoundingClientRect();
    return {
      x: Number.isFinite(event.clientX) ? event.clientX - bounds.left : bounds.width / 2,
      y: Number.isFinite(event.clientY) ? event.clientY - bounds.top : bounds.height / 2
    };
  }

  function detail(scale) {
    if (scale < 0.25) return "map";
    if (scale < 0.55) return "ids";
    return scale <= 1.25 ? "text" : "rich";
  }

  function updateStepButtons() {
    const left = Math.max(steps[0] ?? 0, (28 - view.x) / view.scale);
    const tolerance = 2 / view.scale;
    const earlier = steps.filter(x => x < left - tolerance);
    const later = steps.find(x => x > left + tolerance);
    if (previous) previous.disabled = !earlier.length;
    if (next) next.disabled = later === undefined;
    return {earlier, later};
  }

  function render() {
    frame = 0;
    world.style.transform = `translate(${view.x}px, ${view.y}px) scale(${view.scale})`;
    const gridSize = 20 * view.scale * Math.max(1, 2 ** Math.ceil(Math.log2(0.5 / view.scale)));
    viewport.style.setProperty("--grid-size", `${gridSize}px`);
    viewport.style.setProperty("--grid-offset-x", `${view.x % gridSize}px`);
    viewport.style.setProperty("--grid-offset-y", `${view.y % gridSize}px`);
    if (cameraScope.startsWith("page/")) {
      world.style.setProperty("--scenario-caption-scale", Math.max(1, Math.min(8, 0.9 / view.scale)));
    }
    const level = detail(view.scale);
    if (cameraScope === "model" && (level === "map" || level === "ids")) {
      world.style.setProperty("--process-model-id-size", `${Math.min(48, 10 / view.scale)}px`);
    }
    if (viewport.dataset.detail !== level) viewport.dataset.detail = level;
    const percentage = Math.round(view.scale * 100);
    const label = percentage < 1 ? "<1%" : percentage + "%";
    if (zoomLevel.textContent !== label) zoomLevel.textContent = label;
    updateStepButtons();
    updateOverview();
    viewport.dispatchEvent(new CustomEvent("storm:view", {detail: {...view}}));
  }

  function scheduleRender() {
    if (!frame) frame = requestAnimationFrame(render);
  }

  function settle() {
    scheduleRender();
    clearTimeout(saveTimer);
    saveTimer = setTimeout(saveCameraAndHistory, 180);
  }

  function setView(target, smooth = true) {
    if (animation) cancelAnimationFrame(animation);
    animation = null;
    clearTimeout(saveTimer);
    if (!smooth || reducedMotion.matches) {
      view = {...target};
      settle();
      return;
    }
    animationTarget = {...target};
    const start = {...view};
    const startTime = performance.now();
    const update = time => {
      const progress = Math.min(1, Math.max(0, (time - startTime) / 230));
      const easing = 1 - (1 - progress) ** 3;
      view = {
        x: start.x + (target.x - start.x) * easing,
        y: start.y + (target.y - start.y) * easing,
        scale: start.scale + (target.scale - start.scale) * easing
      };
      render();
      animation = progress < 1 ? requestAnimationFrame(update) : null;
      if (!animation) settle();
    };
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
    animation = requestAnimationFrame(update);
  }

  function usableArea(reserveInspector = true) {
    const top = document.querySelector(".topbar");
    const viewportRect = viewport.getBoundingClientRect();
    const topInset = top ? top.getBoundingClientRect().bottom - viewportRect.top + 16 : 82;
    let area = {
      left: 28,
      top: Math.max(28, topInset),
      right: viewport.clientWidth - 28,
      bottom: viewport.clientHeight - 76
    };
    if (reserveInspector && inspector && !inspector.hidden) {
      const rect = inspector.getBoundingClientRect();
      if (rect.width > viewport.clientWidth * 0.6) {
        area.bottom = Math.min(area.bottom, rect.top - viewportRect.top - 16);
      } else {
        area.right = Math.min(area.right, rect.left - viewportRect.left - 16);
      }
    }
    return {
      ...area,
      w: Math.max(80, area.right - area.left),
      h: Math.max(80, area.bottom - area.top)
    };
  }

  function centerAt(x, y, scale, area = usableArea()) {
    return {x: area.left + area.w / 2 - x * scale, y: area.top + area.h / 2 - y * scale, scale};
  }

  function fit(bounds, maximum = 1, overviewFit = false, reserveLegend = false) {
    let area = usableArea();
    const scaleToFit = area => Math.min(maximum, area.w / bounds.w, area.h / bounds.h);
    let scale = scaleToFit(area);
    if (overviewFit && scale < .55 && area.w > 480) {
      area.left = 112;
      area.w = area.right - area.left;
      scale = scaleToFit(area);
    }
    const legend = reserveLegend && document.querySelector(".legend[open] .flyout");
    if (legend) {
      const rect = legend.getBoundingClientRect();
      const viewportRect = viewport.getBoundingClientRect();
      const top = rect.top - viewportRect.top;
      const right = rect.right - viewportRect.left;
      const target = centerAt(bounds.x + bounds.w / 2, bounds.y + bounds.h / 2, scale, area);
      const overlapsLegend = [...visibleIds].some(id => {
        const card = notes.get(id);
        return target.x + card.x * scale < right && target.y + (card.y + card.h) * scale > top;
      });
      if (overlapsLegend) {
        const above = {...area, bottom: top - 12, h: top - 12 - area.top};
        const beside = {...area, left: right + 12, w: area.right - right - 12};
        const best = [above, beside]
          .filter(candidate => candidate.w >= 80 && candidate.h >= 80)
          .sort((a, b) => scaleToFit(b) - scaleToFit(a))[0];
        if (best) {
          area = best;
          scale = scaleToFit(area);
        }
      }
    }
    setView(centerAt(bounds.x + bounds.w / 2, bounds.y + bounds.h / 2, scale, area));
  }

  function fitAll(reserveLegend = false) {
    fit({x: 0, y: 0, w: width, h: height}, 1, true, reserveLegend);
  }

  function fitIfOffscreen() {
    if (!visibleIds.size) return;
    const area = usableArea();
    const inView = [...visibleIds].some(id => {
      const card = notes.get(id);
      const x = view.x + card.x * view.scale, y = view.y + card.y * view.scale;
      return x < area.right && y < area.bottom && x + card.w * view.scale > area.left &&
        y + card.h * view.scale > area.top;
    });
    if (!inView) fitAll();
  }

  function fitCards(ids) {
    const cards = [...ids].filter(id => visibleIds.has(id)).map(id => notes.get(id));
    if (!cards.length) return;
    const x = Math.min(...cards.map(card => card.x)) - 40;
    const y = Math.min(...cards.map(card => card.y)) - 40;
    const right = Math.max(...cards.map(card => card.x + card.w)) + 40;
    const bottom = Math.max(...cards.map(card => card.y + card.h)) + 40;
    fit({x, y, w: right - x, h: bottom - y}, 1.2);
  }

  function jumpTo(id) {
    const card = notes.get(id);
    if (card) setView(centerAt(card.x + card.w / 2, card.y + card.h / 2, Math.max(0.9, view.scale)));
  }

  function revealCard(id) {
    const card = notes.get(id);
    if (!card) return;
    const area = usableArea();
    const x = view.x + card.x * view.scale;
    const y = view.y + card.y * view.scale;
    if (x < area.left || x + card.w * view.scale > area.right ||
        y < area.top || y + card.h * view.scale > area.bottom) jumpTo(id);
  }

  function minimumZoom() {
    return Math.min(0.05, viewport.clientWidth / width * 0.65, viewport.clientHeight / height * 0.65);
  }

  function zoomTarget(base, factor, anchor, origin = anchor) {
    const scale = Math.max(minimumZoom(), Math.min(maximumZoom, base.scale * factor));
    const ratio = scale / base.scale;
    return {x: anchor.x - (origin.x - base.x) * ratio, y: anchor.y - (origin.y - base.y) * ratio, scale};
  }

  function zoomBy(factor) {
    const area = usableArea();
    setView(zoomTarget(view, factor, {x: area.left + area.w / 2, y: area.top + area.h / 2}));
  }

  function initialView(fitSmallBoard = false) {
    const area = usableArea(false);
    const fitScale = Math.min(1, area.w / width, area.h / height);
    const fitThreshold = activeBoard === "design" || activeBoard === "process" ? 0.55 : 0.76;
    if (fitSmallBoard && fitScale >= fitThreshold) return centerAt(width / 2, height / 2, fitScale, area);
    const scale = activeBoard === "overview" ? 1 : Math.max(0.82, Math.min(1, area.w / width));
    return {x: area.left - (steps[0] ?? 0) * scale, y: area.top, scale};
  }

  function anchorInView() {
    const area = usableArea();
    const center = {x: area.left + area.w / 2, y: area.top + area.h / 2};
    let nearest;
    let bestDistance = Infinity;
    for (const id of visibleIds) {
      const card = notes.get(id);
      if (!card) continue;
      const x = view.x + (card.x + card.w / 2) * view.scale;
      const y = view.y + (card.y + card.h / 2) * view.scale;
      if (x < area.left || x > area.right || y < area.top || y > area.bottom) continue;
      const distance = (x - center.x) ** 2 + (y - center.y) ** 2;
      if (distance < bestDistance) {
        nearest = {id, x: x / viewport.clientWidth, y: y / viewport.clientHeight};
        bestDistance = distance;
      }
    }
    return nearest;
  }

  function save() {
    const saved = {view: {...view}, anchor: anchorInView()};
    boardViews.set(storageKey(), saved);
    try {
      localStorage.setItem(storageKey(), JSON.stringify(saved));
    } catch {
      // Some browsers disable storage for directly opened files.
    }
  }

  function saveCameraAndHistory() {
    save();
    document.dispatchEvent(new CustomEvent("storm:save-camera", {detail: {...view}}));
  }

  function restore() {
    if (boardViews.has(storageKey())) {
      const saved = boardViews.get(storageKey());
      if (activeBoard === "process" && saved.anchor &&
          (!notes.has(saved.anchor.id) || suppressedIds.has(saved.anchor.id))) return false;
      view = {...saved.view};
      return true;
    }
    try {
      const record = JSON.parse(localStorage.getItem(storageKey()));
      if (!record || !record.view) return false;
      const {x, y, scale} = record.view;
      if (![x, y, scale].every(Number.isFinite) || scale <= 0 || scale > maximumZoom) return false;
      const anchor = record.anchor;
      if (activeBoard === "process" && anchor &&
          (!notes.has(anchor.id) || suppressedIds.has(anchor.id))) return false;
      const card = anchor && notes.get(anchor.id);
      if (card && [anchor.x, anchor.y].every(Number.isFinite)) {
        view = {
          x: anchor.x * viewport.clientWidth - (card.x + card.w / 2) * scale,
          y: anchor.y * viewport.clientHeight - (card.y + card.h / 2) * scale,
          scale
        };
      } else {
        view = {x, y, scale};
      }
      return true;
    } catch {
      return false;
    }
  }

  function svgNode(name, attributes) {
    const node = document.createElementNS(svgNS, name);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    return node;
  }

  function setUpOverview() {
    if (!overview) return;
    // Use the entire viewport so clicks in aspect-ratio letterboxing remain well-defined.
    const mapWidth = 166, mapHeight = 94;
    const scale = Math.min((mapWidth - 10) / width, (mapHeight - 10) / height);
    const offsetX = (mapWidth - width * scale) / 2;
    const offsetY = (mapHeight - height * scale) / 2;
    overview.setAttribute("viewBox", `0 0 ${mapWidth} ${mapHeight}`);
    overview.setAttribute("preserveAspectRatio", "none");
    const content = svgNode("g", {id: "minimap-content"});
    const noteNodes = new Map();
    for (const [id, card] of notes) {
      if (suppressedIds.has(id)) continue;
      const rect = svgNode("rect", {
        x: offsetX + card.x * scale, y: offsetY + card.y * scale,
        width: Math.max(0.5, card.w * scale), height: Math.max(0.5, card.h * scale),
        rx: 0.5, fill: card.node.style.getPropertyValue("--paper") || getComputedStyle(card.node).backgroundColor
      });
      content.append(rect);
      noteNodes.set(id, rect);
    }
    const marker = svgNode("rect", {id: "minimap-viewport", class: "minimap-viewport"});
    overview.replaceChildren(content, marker);
    overviewNodes = {marker, noteNodes, offsetX, offsetY, scale, mapWidth, mapHeight};

  }

  function goToPoint(event) {
    if (!overviewNodes) return;
    const {mapWidth, mapHeight, offsetX, offsetY, scale} = overviewNodes;
    const p = point(event, overview);
    const rect = overview.getBoundingClientRect();
    const x = (p.x * mapWidth / rect.width - offsetX) / scale;
    const y = (p.y * mapHeight / rect.height - offsetY) / scale;
    setView(centerAt(Math.max(0, Math.min(width, x)), Math.max(0, Math.min(height, y)), view.scale), false);
  }

  overview?.addEventListener("pointerdown", event => {
    if (event.button !== 0) return;
    overview.setPointerCapture(event.pointerId);
    goToPoint(event);
  });
  overview?.addEventListener("pointermove", event => {
    if (overview.hasPointerCapture(event.pointerId)) goToPoint(event);
  });

  function updateOverview() {
    if (!overviewNodes) return;
    const {marker, mapWidth, mapHeight, offsetX, offsetY, scale} = overviewNodes;
    const cameraRect = {
      x: offsetX - view.x * scale / view.scale,
      y: offsetY - view.y * scale / view.scale,
      width: viewport.clientWidth * scale / view.scale,
      height: viewport.clientHeight * scale / view.scale
    };
    const x = Math.max(0, Math.min(mapWidth, cameraRect.x));
    const y = Math.max(0, Math.min(mapHeight, cameraRect.y));
    marker.setAttribute("x", x);
    marker.setAttribute("y", y);
    marker.setAttribute("width", Math.max(0, Math.min(mapWidth, cameraRect.x + cameraRect.width) - x));
    marker.setAttribute("height", Math.max(0, Math.min(mapHeight, cameraRect.y + cameraRect.height) - y));
  }

  function setVisible(ids) {
    visibleIds = new Set(ids);
    if (!overviewNodes) return;
    for (const [id, node] of overviewNodes.noteNodes) {
      node.setAttribute("opacity", visibleIds.has(id) ? "1" : "0.12");
    }
  }

  function setFitSelection(ids) {
    selectionIds = [...ids];
    if (!overviewNodes) return;
    const selection = new Set(selectionIds);
    for (const [id, node] of overviewNodes.noteNodes) {
      node.setAttribute("stroke", selection.has(id) ? "#264440" : "none");
      node.setAttribute("stroke-width", "0.8");
    }
  }

  function pinchGeometry() {
    const [a, b] = pointers.values();
    return {center: {x: (a.x + b.x) / 2, y: (a.y + b.y) / 2}, span: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y))};
  }

  function startPointer(event) {
    if (event.button !== 0 && event.button !== 1) return;
    if (!space && event.pointerType !== "touch" && event.button !== 1 && event.target.closest(".note")) return;
    if (event.target.closest("button, a, input, select") && !event.target.closest(".note")) return;
    const p = point(event);
    if (!pointers.size) suppressClick = false;
    pointers.set(event.pointerId, p);
    if (pointers.size === 1) {
      gesture = {origin: p, start: {...view}, dragging: false};
    } else if (pointers.size === 2) {
      gesture = {...pinchGeometry(), start: {...view}, dragging: true};
      suppressClick = true;
      viewport.classList.add("dragging");
    }
    // Capturing on the original target lets ordinary taps activate notes.
    event.target.setPointerCapture(event.pointerId);
    if (space || event.button === 1) event.preventDefault();
  }

  function movePointer(event) {
    if (!pointers.has(event.pointerId)) return;
    const p = point(event);
    pointers.set(event.pointerId, p);
    if (pointers.size >= 2 && gesture.center) {
      const {center, span} = pinchGeometry();
      setView(zoomTarget(gesture.start, span / gesture.span, center, gesture.center), false);
      return;
    }
    const dx = p.x - gesture.origin.x, dy = p.y - gesture.origin.y;
    if (!gesture.dragging && Math.hypot(dx, dy) < 4) return;
    gesture.dragging = true;
    if (space) spaceDragged = true;
    suppressClick = true;
    viewport.classList.add("dragging");
    setView({...gesture.start, x: gesture.start.x + dx, y: gesture.start.y + dy}, false);
  }

  function endPointer(event) {
    if (!pointers.delete(event.pointerId)) return;
    if (pointers.size >= 2) gesture = {...pinchGeometry(), start: {...view}, dragging: true};
    else if (pointers.size === 1) gesture = {origin: pointers.values().next().value, start: {...view}, dragging: true};
    else viewport.classList.remove("dragging");
  }

  function wheel(event) {
    event.preventDefault();
    if (safariPinch) return;
    const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? viewport.clientHeight : 1;
    const deltaY = event.deltaY * unit, deltaX = event.deltaX * unit;
    if (event.ctrlKey || event.metaKey) {
      setView(zoomTarget(view, Math.exp(-deltaY * 0.01), point(event)), false);
    } else {
      const horizontal = event.shiftKey && !deltaX;
      setView({...view, x: view.x - (horizontal ? deltaY : deltaX), y: view.y - (horizontal ? 0 : deltaY)}, false);
    }
  }

  function moveStep(direction) {
    const {earlier, later} = updateStepButtons();
    const x = direction < 0 ? earlier[earlier.length - 1] : later;
    if (x !== undefined) setView({...view, x: 28 - x * view.scale});
  }

  function bind(id, action) {
    document.getElementById(id)?.addEventListener("click", action);
  }

  bind("zoom-in", () => zoomBy(1.25));
  bind("zoom-out", () => zoomBy(1 / 1.25));
  bind("fit-board", () => fitAll(true));
  bind("fit-selection", () => fitCards(selectionIds));
  bind("reset-view", () => setView(initialView()));
  bind("previous-step", () => moveStep(-1));
  bind("next-step", () => moveStep(1));

  viewport.addEventListener("pointerdown", startPointer);
  viewport.addEventListener("pointermove", movePointer);
  viewport.addEventListener("pointerup", endPointer);
  viewport.addEventListener("pointercancel", endPointer);
  viewport.addEventListener("lostpointercapture", endPointer);
  viewport.addEventListener("pointerdown", () => { if (!pointers.size) suppressClick = false; }, true);
  viewport.addEventListener("click", event => {
    if (!suppressClick || !event.detail) return;
    suppressClick = false;
    event.preventDefault();
    event.stopImmediatePropagation();
  }, true);
  viewport.addEventListener("wheel", wheel, {passive: false});

  viewport.addEventListener("gesturestart", event => {
    event.preventDefault();
    safariPinch = {view: {...view}, anchor: point(event)};
  }, {passive: false});
  viewport.addEventListener("gesturechange", event => {
    if (!safariPinch) return;
    event.preventDefault();
    if (Number.isFinite(event.scale)) setView(zoomTarget(safariPinch.view, event.scale, safariPinch.anchor), false);
  }, {passive: false});
  viewport.addEventListener("gestureend", event => {
    event.preventDefault();
    safariPinch = null;
  }, {passive: false});

  function releaseSpace() {
    space = false;
    viewport.classList.remove("space-pan");
  }

  document.addEventListener("keydown", event => {
    if (document.body.classList.contains("show-context-map") ||
        event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey || event.isComposing ||
        event.target.closest("input, select, textarea, [contenteditable=true]")) return;
    const key = event.key;
    if (key === " ") {
      if (event.target === viewport || event.target === document.body || spaceDragged) event.preventDefault();
      if (!space) spaceDragged = false;
      space = true;
      viewport.classList.add("space-pan");
      return;
    }
    const shortcut = {
      "+": () => zoomBy(1.25), "=": () => zoomBy(1.25), "-": () => zoomBy(1 / 1.25),
      "0": () => setView(initialView()), "1": () => fitAll(true), "2": () => fitCards(selectionIds)
    }[key];
    if (shortcut) {
      event.preventDefault();
      shortcut();
    } else if (event.target === viewport || event.target === overview) {
      const delta = {ArrowLeft: [72, 0], ArrowRight: [-72, 0], ArrowUp: [0, 72], ArrowDown: [0, -72]}[key];
      if (delta) {
        event.preventDefault();
        setView({...view, x: view.x + delta[0], y: view.y + delta[1]}, false);
      }
    }
  });
  document.addEventListener("keyup", event => {
    if (event.key === " ") {
      if (spaceDragged) event.preventDefault();
      spaceDragged = false;
      releaseSpace();
    }
  });
  window.addEventListener("blur", releaseSpace);
  window.addEventListener("resize", scheduleRender);
  window.addEventListener("pagehide", saveCameraAndHistory);

  function updateExtent(suppressed = [], moved = []) {
    suppressedIds = new Set(suppressed);
    for (const id of moved) {
      const card = notes.get(id);
      if (card) card.x = Number(card.node.dataset.x);
    }
    width = Number(world.dataset.width);
    height = Number(world.dataset.height);
    setUpOverview();
    setVisible(visibleIds);
    setFitSelection(selectionIds);
    scheduleRender();
  }

  function setBoard(key, ids, suppressed = [], scope = "") {
    if (frame) cancelAnimationFrame(frame);
    if (animation) cancelAnimationFrame(animation);
    clearTimeout(saveTimer);
    frame = 0;
    animation = null;
    if (notes) save();
    activeBoard = key;
    cameraScope = scope;
    notes = new Map();
    for (const id of ids) {
      const node = allNotes.get(id);
      if (node) {
        notes.set(id, {
          node, x: Number(node.dataset.x), y: Number(node.dataset.y),
          w: parseFloat(node.style.width) || node.offsetWidth,
          h: parseFloat(node.style.height) || node.offsetHeight,
        });
      }
    }
    steps = [...world.querySelectorAll(".step")].map(node => Number(node.dataset.x));
    visibleIds = new Set(notes.keys());
    selectionIds = [];
    updateExtent(suppressed);
    if (!restore()) {
      view = initialView(true);
      if (scope) {
        const area = usableArea(false);
        view = centerAt(width / 2, height / 2, Math.min(1, area.w / width, area.h / height), area);
      }
    }
    render();
  }

  setBoard("overview", allNotes.keys());

  window.stormViewport = {
    fitAll, fitCards, fitIfOffscreen, jumpTo, revealCard, getView: () => ({...view}),
    getHistoryView: () => ({...(animation ? animationTarget : view)}),
    setBoard, setView, updateExtent, setVisible, setFitSelection, save
  };
})();
