"""Offline, read-only HTML view for a workshop board."""

import json
import re
from base64 import b64encode
from dataclasses import asdict
from hashlib import sha256
from html import escape
from pathlib import Path

from board_layout import CARD_H, CARD_W
from board_projection import project_board
from vocabulary import KINDS, STAGES, STATUS, VIEWS

_CARD_GUIDE = {
    "event": ("E", "What happened"),
    "hotspot": ("H", "A question or conflict to resolve"),
    "requirement": ("R", "A business need or rule"),
    "term": ("T", "A word with a local meaning"),
    "actor": ("A", "Who makes a decision"),
    "command": ("C", "An action someone requests"),
    "policy": ("P", "A rule that triggers an action"),
    "read-model": ("V", "Information used to decide"),
    "external": ("X", "A system outside the model"),
    "aggregate": ("G", "A boundary that enforces rules"),
    "invariant": ("I", "A condition that must hold"),
    "context": ("B", "Where a model and its terms apply"),
    "decision": ("D", "A choice and its rationale"),
}
_STATUS_GUIDE = {
    "confirmed": "Supported by evidence",
    "proposed": "Awaiting agreement",
    "open": "Still unanswered",
    "disputed": "Accounts conflict",
    "resolved": "An answer was recorded",
    "superseded": "Replaced by a later conclusion",
}

_ASSETS = Path(__file__).with_name("assets")
_ICON_PATHS = {
    "search": '<circle cx="7" cy="7" r="4.25"/><path d="m10.25 10.25 3.25 3.25"/>',
    "filters": '<path d="M2 4h12M2 8h12M2 12h12"/><path d="M5 2.5v3M11 6.5v3M7 10.5v3"/>',
    "focus": '<circle cx="8" cy="8" r="4.5"/><path d="M8 1.5v3M8 11.5v3M1.5 8h3M11.5 8h3"/>',
    "links": '<path d="M6.5 9.5l3-3m-4.9 1.2-1.6 1.6a2.6 2.6 0 0 0 3.7 3.7l1.5-1.5m-.4-7 1.5-1.5A2.6 2.6 0 1 1 13 6.7l-1.6 1.6"/>',
    "help": '<circle cx="8" cy="8" r="6"/><path d="M6.2 6a1.8 1.8 0 1 1 3.3 1c-.7.8-1.5.8-1.5 1.8m0 2.2h.01"/>',
    "legend": '<rect x="2.5" y="2.5" width="4" height="4" rx=".7"/><path d="M9 4.5h4.5"/><rect x="2.5" y="9.5" width="4" height="4" rx=".7"/><path d="M9 11.5h4.5"/>',
    "chevron": '<path d="m4 6 4 4 4-4"/>',
    "left": '<path d="m9.5 3.5-4.5 4.5 4.5 4.5"/>',
    "right": '<path d="M6.5 3.5 11 8l-4.5 4.5"/>',
    "minus": '<path d="M3.5 8h9"/>',
    "plus": '<path d="M3.5 8h9M8 3.5v9"/>',
    "fit": '<path d="M6 3H3v3m7-3h3v3m0 4v3h-3m-4 0H3v-3"/>',
    "reset": '<path d="M3 7a5 5 0 1 1 .8 4M3 3v4h4"/>',
    "backlog": '<path d="M5 3h6l3 5v4a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V8l3-5Zm-3 5h4l1 2h2l1-2h4"/>',
    "close": '<path d="m4 4 8 8m0-8-8 8"/>',
    "map": '<path d="m2 4 4-2 4 2 4-2v10l-4 2-4-2-4 2V4Zm4-2v10m4-8v10"/>',
    "person": '<circle cx="8" cy="4.25" r="2.4"/><path d="M3.3 13v-1a4.7 4.7 0 0 1 9.4 0v1"/>',
}


def _icon(name):
    return ('<svg class="icon" viewBox="0 0 16 16" aria-hidden="true" fill="none" '
            'stroke="currentColor" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round">'
            f'{_ICON_PATHS[name]}</svg>')


def _button(key, icon, label, attrs="", text=""):
    return (f'<button type="button" id="{key}" aria-label="{label}" title="{label}" {attrs}>'
            f'{_icon(icon)}{text}</button>')


def _legend():
    types = []
    for kind, (prefix, hint) in _CARD_GUIDE.items():
        label, color = KINDS[kind]
        types.append(f'<li><button type="button" data-legend-kind="{kind}" title="{hint}">'
                     f'<code style="background:{color}" aria-hidden="true">{prefix}</code>'
                     f'<span>{label}</span></button></li>')
    states = "".join(f'<li><span class="status {key}">{label}</span>'
                     f'<small>{_STATUS_GUIDE[key]}</small></li>' for key, label in STATUS.items())
    return (f'<details class="legend panel"><summary>{_icon("legend")}<span>Legend</span>{_icon("chevron")}</summary>'
            f'<div class="flyout"><ul class="legend-types">{"".join(types)}</ul>'
            f'<details class="legend-status"><summary>Statuses {_icon("chevron")}</summary>'
            f'<ul class="states">{states}</ul></details></div></details>')


def _help():
    return (f'<details class="help popover"><summary title="Help" aria-label="Help">{_icon("help")}</summary>'
            '<div class="flyout"><h2>Navigation</h2><p>Drag the board to pan. Hold Space to drag over cards. '
            'Pinch or use Ctrl/⌘ + wheel to zoom. Press / to search, 1 to fit, 2 to fit selection, '
            '0 to reset, F for Focus, and Esc to clear selection.</p>'
            '<p class="timeline-legend">A dashed border marks a card without a step, shown near a related timeline card.</p>'
            '<p class="process-legend">Flow shows recorded process connections. A dotted gray arrow between '
            'events marks a recorded link with unspecified meaning. Dashed arrows flag unconfirmed or historical links.</p>'
            '</div></details>')


def _focus(text, by_id, scenarios, occurrences):
    """Render whole known IDs as links and keep their original wording."""
    parts, focus_ids = [], []
    for token in re.split(r"([\w-]+)", text):
        card = by_id.get(token)
        if card is None:
            scenario, occurrence = scenarios.get(token), occurrences.get(token)
            if occurrence is not None:
                scenario_id = escape(occurrence["scenarioId"])
                href = f"#process/scenario-{scenario_id}/occurrence-{escape(token)}"
            elif scenario is not None:
                href = f"#process/scenario-{escape(token)}"
            else:
                parts.append(escape(token))
                continue
            focus_ids.append(token)
            parts.append(f'<a href="{href}">{escape(token)}</a>')
            continue
        focus_ids.append(token)
        label, color = KINDS[card["kind"]]
        parts.append(f'<a href="#card-{escape(token)}" style="--paper:{color}" '
                     f'title="{label} · {escape(card["text"])}">{escape(token)}</a>')
    return "".join(parts), list(dict.fromkeys(focus_ids))


def _note(card, origin):
    key, kind, status = (escape(card[field]) for field in ("id", "kind", "status"))
    text = escape(card["text"])
    label, color = KINDS[kind]
    x, y = origin
    actor_icon = f'<span class="actor-icon">{_icon("person")}</span>' if kind == "actor" else ""
    return (f'<article class="note" id="card-{key}" data-id="{key}" data-kind="{kind}" '
            f'data-state="{status}" data-x="{x}" data-y="{y}" '
            f'style="--paper:{color};left:{x}px;top:{y}px">'
            f'<button type="button" class="note-hit" aria-pressed="false" '
            f'aria-label="{key} · {label} · {STATUS[status]} · {text}">'
            f'<span class="note-id">{key}</span><span class="status {status}" title="{STATUS[status]}"></span>'
            f'{actor_icon}'
            f'<span class="note-text">{text}</span>'
            f'<span class="note-type">{label} · {STATUS[status]}</span></button></article>')


def _world(plan, cards):
    timeline_end = plan.backlog_y if plan.backlog_y is not None else plan.height
    parts = [f'<div id="timeline" aria-label="Timeline" style="height:{timeline_end}px"'
             + ('' if plan.steps else ' hidden') + '>']
    for step, x, width in plan.steps:
        parts.append(f'<div class="step" data-step="{step}" data-x="{x}" data-width="{width}" '
                     f'style="left:{x}px;width:{width}px"><h2>Step {step}</h2></div>')
    for lane, y, height in plan.lanes:
        parts.append(f'<section class="lane" data-lane="{escape(lane)}" data-y="{y}" data-height="{height}" '
                     f'style="top:{y}px;height:{height}px"><h3>{escape(lane) or "Main flow"}</h3></section>')
    parts.append('</div>')
    if plan.backlog_y is not None:
        parts.append(f'<div id="backlog" aria-label="Backlog" style="top:{plan.backlog_y}px">'
                     '<h2>Backlog <span>No step assigned</span></h2></div>')
        for lane, x, y, width, height in plan.groups:
            parts.append(f'<section class="pool" style="left:{x}px;top:{y}px;'
                         f'width:{width}px;height:{height}px">'
                         f'<h3>{escape(lane) or "General"}</h3></section>')
    parts.append('<svg id="connections" role="presentation" aria-hidden="true"></svg>')
    parts.extend(_note(card, plan.positions[card["id"]]) for card in cards)
    return "".join(parts)


def _toolbar(model, show_backlog):
    title = escape(model["title"])
    stage = STAGES[model["stage"]][0]
    stage_view = STAGES[model["stage"]][1]
    tabs = []
    for key, name in VIEWS.items():
        current = (' class="current-stage" title="Current workshop stage"'
                   ' aria-label="' + name + ' (current workshop stage)"') if key == stage_view else ""
        pressed = "true" if key == "overview" else "false"
        tabs.append(f'<button type="button" data-board-view="{key}" aria-pressed="{pressed}"'
                    f'{current}>{name}</button>')
    kinds = "".join(f'<option value="{kind}">{name}</option>' for kind, (name, _) in KINDS.items())
    states = "".join(f'<option value="{state}">{name}</option>' for state, name in STATUS.items())
    scenario_select = """<label id="scenario-control" class="scenario-control" hidden>
<span>Scenario</span><select id="scenario-view" aria-label="Process scenario"></select></label>"""
    return f"""<header class="topbar">
<div class="workshop panel">
<h1 class="workshop-title" title="{title}">{title}</h1>
<p class="workshop-stage">{stage}</p>
</div>
<nav class="toolbar panel" aria-label="Board tools">
<form id="search-form" role="search">
{_icon("search")}<input id="search" type="search" placeholder="Find a card…" autocomplete="off" aria-label="Search the board">
<button type="submit" class="search-next" aria-label="Next search result" title="Next search result">{_icon("right")}</button>
</form>
<details class="filters popover"><summary title="Filters" aria-label="Filters">{_icon("filters")}<span>Filters</span><b id="filter-badge" aria-hidden="true" hidden></b></summary>
<div class="flyout">
<div class="filter-results">
<output id="filter-count" aria-live="polite"></output>
<div class="filter-jumps">
<button id="fit-filter-timeline" type="button" disabled></button>
<button id="fit-filter-backlog" type="button" disabled></button>
</div></div>
<label>Card type<select id="kind"><option value="">All types</option>{kinds}</select></label>
<label>Card status<select id="state"><option value="">All statuses</option>{states}</select></label>
<label class="checkbox"><input id="hide-resolved" type="checkbox"> Hide resolved Hot Spots</label>
<label class="checkbox" id="backlog-filter"{'' if show_backlog else ' hidden'}><input id="toggle-backlog" type="checkbox"> Collapse Backlog</label>
<button id="reset" type="button">Clear filters</button>
</div></details>
{_button("focus-mode", "focus", "Focus mode", 'aria-pressed="false"', '<span>Focus</span>')}
<label class="connection-control" title="Connections">
{_icon("links")}<select id="connection-mode" aria-label="Connections"><option value="off">Off</option>
<option value="flow" disabled hidden>Flow</option><option value="selection" selected>Selection</option>
<option value="all">All</option></select>
</label>
{_help()}
</nav>
<nav class="board-tabs panel" aria-label="Workshop views">{''.join(tabs)}</nav>
<nav id="context-navigation" class="panel" aria-label="Context perspectives" hidden>
<div class="context-perspectives" role="group" aria-label="Context perspective">
<button type="button" id="show-context-map" aria-pressed="false">Map</button>
<button type="button" id="show-context-cards" aria-pressed="false">Cards</button>
</div>
<label id="context-map-scenario-control" class="scenario-control" hidden>
<span>Scenario</span><select id="context-map-scenario" aria-label="Context scenario"></select></label>
</nav>
{scenario_select}
</header>"""


def _navigation(show_minimap, show_backlog):
    return f"""<nav class="navigation" aria-label="Board navigation">
<details class="minimap panel"{' open' if show_minimap else ''}>
<summary title="Map">{_icon("map")}<span>Map</span>{_icon("chevron")}</summary>
<svg id="minimap" tabindex="0" role="group" aria-label="Board minimap"></svg>
</details>
<div class="panel zoom-controls">
{_button("previous-step", "left", "Previous step")}
{_button("next-step", "right", "Next step")}
{_button("go-backlog", "backlog", "Go to Backlog", "" if show_backlog else "hidden")}
{_button("zoom-out", "minus", "Zoom out")}
<output id="zoom-level" aria-label="Zoom level">100%</output>
{_button("zoom-in", "plus", "Zoom in")}
{_button("fit-board", "fit", "Fit to screen")}
{_button("reset-view", "reset", "Reset view")}
</div></nav>"""


def _context_map():
    return f"""<main id="context-map" aria-label="Context map" hidden>
<section class="context-map-surface panel" aria-labelledby="context-map-title">
<header class="context-map-top">
<div><h2 id="context-map-title">Context map</h2>
<p>Follow a handoff or select a context to inspect its evidence.</p></div>
<output id="context-map-count" aria-live="polite"></output>
</header>
<div id="context-map-viewport" tabindex="0" role="region" aria-label="Context graph. Drag to pan. Press 1 to fit.">
<div id="context-map-scaler"><div id="context-map-graph"></div></div>
</div>
<footer class="context-map-footer">
<p>Solid for confirmed links, dashed for other statuses, and dotted for scenario crossings.</p>
<div class="zoom-controls">
{_button("context-map-zoom-out", "minus", "Zoom out on context map")}
<output id="context-map-zoom" aria-label="Context map zoom"></output>
{_button("context-map-zoom-in", "plus", "Zoom in on context map")}
{_button("context-map-fit", "fit", "Fit context map")}
</div></footer>
</section>
<aside id="context-map-inspector" class="panel" aria-labelledby="context-map-detail-title">
<header class="inspector-header"><h2 id="context-map-detail-title"></h2>
{_button("context-map-close", "close", "Clear context selection")}</header>
<div id="context-map-detail"></div>
</aside>
</main>"""


def render(model: dict) -> str:
    """Return a self-contained HTML page for a validated workshop model."""
    cards = model["cards"]
    views, projections = project_board(model)
    plan = views["overview"]
    focus, focus_ids = _focus(
        model.get("focus", ""), {card["id"]: card for card in cards},
        {scenario["id"]: scenario for scenario in model.get("scenarios", ())},
        {occurrence["id"]: occurrence for occurrence in model.get("occurrences", ())},
    )
    context = ""
    if focus or model.get("next"):
        next_step = escape(model.get("next", ""))
        jump = _button("go-focus", "focus", "Go to Focus", "", "<span>Go to Focus</span>") if focus_ids else ""
        context = f"""<details class="panel popover" id="context-panel">
<summary>{_icon("focus")}<span>Workshop focus</span>{_icon("chevron")}</summary>
<div class="flyout">
{'<h2>Focus</h2><p class="focus-text">' + focus + '</p>' if focus else ''}
{'<h2>Next step</h2><p>' + next_step + '</p>' if next_step else ''}
{jump}</div></details>"""
    payload = json.dumps({"cards": cards, "links": model["links"], "focusIds": focus_ids,
                          "kinds": KINDS, "statuses": STATUS, "viewNames": VIEWS, "stage": model["stage"],
                          "views": {key: asdict(value) for key, value in views.items()}, **projections})
    # The payload is inert and '<' cannot begin a closing script tag in raw text.
    payload = payload.replace("<", r"\u003c")
    script = "\n".join((_ASSETS / asset).read_text(encoding="utf-8")
                       for asset in ("registry.js", "views.js", "viewport.js", "connections.js",
                                     "design.js", "selection.js", "context.js", "controls.js"))
    style = "\n".join((_ASSETS / asset).read_text(encoding="utf-8")
                      for asset in ("board.css", "design.css", "context.css"))
    digest = b64encode(sha256(script.encode()).digest()).decode()
    empty = "No cards match these filters." if cards else "This board is empty."
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{digest}';
 style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{escape(model["title"])}</title><style>{style}</style></head>
<body>
{_toolbar(model, plan.backlog_y is not None)}
<header class="print-heading"><h1>{escape(model["title"])}</h1><p>{STAGES[model["stage"]][0]}</p></header>
<main id="viewport" tabindex="0" aria-label="EventStorming board">
<div id="world" data-board-view="overview" data-width="{plan.width}" data-height="{plan.height}" style="width:{plan.width}px;
 height:{plan.height}px;--note-width:{CARD_W}px;--note-height:{CARD_H}px">
{_world(plan, cards)}
</div><div id="board-guide" aria-hidden="true"></div></main>
{_context_map()}
<div id="empty" class="panel empty"{' hidden' if cards else ''}><p>{empty}</p></div>
<details class="panel popover" id="scenario-context" hidden>
<summary><span id="scenario-summary"></span>{_icon("chevron")}</summary>
<div class="flyout" id="scenario-body"></div></details>
{context}
<div class="board-status"><output id="count" aria-live="polite"></output>
<div class="board-status-controls">
<button id="toggle-unassigned" class="panel" type="button" aria-expanded="false" hidden>
{_icon("backlog")}<span>Unassigned</span>{_icon("chevron")}</button>
{_legend()}</div></div>
{_navigation(len(cards) >= 60, plan.backlog_y is not None)}
<aside id="inspector" class="panel" aria-labelledby="inspector-title" hidden>
<header class="inspector-header"><h2 id="inspector-title">Card details</h2>
{_button("close-inspector", "close", "Close details")}</header>
<div id="inspector-body"></div>
<footer><label id="card-link-fallback" hidden>Copy this card link
<input id="card-link-address" type="text" readonly></label>
<div class="inspector-actions">
<label id="show-in-control" hidden><span class="sr-only">Show in view</span>
<select id="show-in-view"></select></label>
{_button("copy-card-link", "links", "Copy link", "", "<span>Copy link</span>")}
{_button("fit-selection", "fit", "Fit selection", "", "<span>Fit selection</span>")}
</div><span id="card-link-status" class="sr-only" role="status"></span></footer>
</aside>
<script id="board-data" type="application/json">{payload}</script>
<script>{script}</script></body></html>"""
