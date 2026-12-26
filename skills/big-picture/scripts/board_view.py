"""Offline, read-only HTML view for a workshop board."""

import re
from base64 import b64encode
from collections import defaultdict
from hashlib import sha256
from html import escape

KINDS = {
    "actor": ("Actor", "#fff3a7"), "command": ("Command", "#b6ddff"),
    "aggregate": ("Aggregate", "#ffed88"), "invariant": ("Invariant", "#fff4c0"),
    "event": ("Domain Event", "#ffbf7e"), "policy": ("Policy", "#dfc4ff"),
    "read-model": ("Read Model", "#b2edc7"), "external": ("External System", "#f7b7cc"),
    "context": ("Bounded Context", "#bce6e6"), "term": ("Term", "#e0e9fb"),
    "requirement": ("Requirement", "#fafafa"), "decision": ("Decision", "#d0e7dc"),
    "hotspot": ("Hot Spot", "#ff9aab"),
}
STAGES = {
    "domain-discovery": ("Domain Discovery", "event hotspot requirement term actor context decision"),
    "big-picture": ("Big Picture", "event hotspot actor external context term"),
    "process-level": ("Process Level", "event hotspot actor command policy read-model external"),
    "design-level": ("Design Level", "event command aggregate invariant policy read-model hotspot decision"),
    "context-mapping": ("Context Mapping", "context external event term hotspot decision"),
}
STATUS = {
    "confirmed": "Confirmed", "proposed": "Proposed", "open": "Open",
    "disputed": "Disputed", "resolved": "Resolved", "superseded": "Superseded",
}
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

_STYLE = """
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;color:#202e37;background:#f6f7f6;font:15px/1.45 system-ui,sans-serif;overflow-wrap:anywhere}
header,nav,main{padding-inline:clamp(16px,3vw,54px)}
header{background:white;padding-block:28px 20px;position:relative}
h1,h2,h3,h4,p{margin:0}
h1{font-size:clamp(24px,3vw,38px);letter-spacing:-.03em;line-height:1.2}
header>p,h3,.type{font-size:12px;letter-spacing:.07em;text-transform:uppercase;font-weight:700}
header>p{color:#176856;margin-bottom:8px;padding-right:98px}
.intro,nav,.type{display:flex;align-items:center;gap:10px}
.intro{align-items:flex-start;gap:24px;flex-wrap:wrap}
.intro p{margin-top:14px;max-width:65ch;white-space:pre-wrap}
.intro b{display:block;color:#54616b;font-size:13px}
.intro a,.legend code{color:inherit;border:1px solid #20304024;border-radius:5px;
  padding:2px 6px;font:600 13px ui-monospace,monospace}
.intro a{display:inline-block;text-underline-offset:2px}
.intro a:hover,.intro a:focus-visible,.legend summary:focus-visible{outline:2px solid #176856;outline-offset:2px}
nav{flex-wrap:wrap;background:white;padding-block:10px 14px;border-bottom:1px solid #d5dad9}
input,select,button{padding:9px 12px;border:1px solid #bdc9ca;border-radius:7px;background:white;
  font:inherit;font-size:14px;color:inherit;min-width:0;max-width:100%}
input{width:min(100%,320px)}
button,select{cursor:pointer}
button:enabled:hover,select:hover{background:#f3f6f6}
button:disabled{opacity:.42;cursor:default}
output{color:#506068;font-size:14px;margin-left:auto;white-space:nowrap;font-variant-numeric:tabular-nums}
main{display:flex;align-items:flex-start;gap:20px;overflow-x:auto;padding-block:22px 40px;
  background:radial-gradient(#d7dfdc .8px,transparent 1px) 0 0/16px 16px}
section{flex:0 0 290px;min-width:0}
section>h2{font-size:16px;border-bottom:2px solid #aebebd;padding-bottom:8px}
h3{margin-top:18px;color:#4b6067}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,265px),1fr));gap:14px;margin-top:12px}
main.single section{flex:auto}
article{min-width:0;align-self:start;padding:15px 16px;border-radius:3px;box-shadow:0 2px 3px #1a28361c,0 6px 12px #1a283609;
  border:1px solid #20304013;scroll-margin:22px}
article:target,article:focus-visible{outline:3px solid #0b6252;outline-offset:3px}
.type{justify-content:space-between}
.type b{font:600 13px ui-monospace,monospace;text-transform:none;letter-spacing:0}
h4{font-size:18px;line-height:1.3;margin:10px 0 12px;white-space:pre-wrap}
.meta,details,.links{font-size:13px}
.status{font-weight:600}
.status:before{content:"";display:inline-block;width:8px;height:8px;background:#62717b;border-radius:100%;margin-right:6px}
.confirmed:before,.resolved:before{background:#11604b}
.open:before,.disputed:before{background:#a5282a}
.proposed:before{background:#674094}
details,.links{margin-top:10px;border-top:1px solid #202e3730;padding-top:8px}
summary{cursor:pointer}
details p{white-space:pre-wrap;margin-top:6px}
.legend{border:0;margin:0;padding:0}
.legend summary{position:absolute;right:clamp(16px,3vw,54px);top:19px;color:#176856;
  border:1px solid #bdc9ca;border-radius:7px;padding:6px 12px;font-weight:600}
.legend summary:hover,.legend[open] summary{background:#edf6f2}
.legend h2{margin:18px 0 10px;font-size:14px}
.legend ul{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,235px),1fr));
  gap:12px 18px;list-style:none;padding:0;margin:0}
.legend li{display:flex;align-items:flex-start;gap:9px}
.legend code{min-width:36px;text-align:center;padding:5px 3px}
.legend small{display:block;color:#54616b;font:inherit}
.legend .states li{display:block}
.legend .states small{margin-left:14px}
.links a{display:block;color:inherit;text-underline-offset:3px;margin-bottom:3px}
.links a+a{margin-top:8px}
@media(max-width:680px){
  header{padding-block:20px 10px}.intro{gap:0;display:block}
  .legend summary{top:10px}
  nav{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
  input{width:100%;grid-column:1/-1}select{font-size:13px;padding:8px 4px}
  main{display:grid;grid-template-columns:100%;gap:30px}
}
@media print{
  @page{size:landscape;margin:12mm}
  body{background:white;print-color-adjust:exact}nav{display:none}
  header,main{padding:0 0 12px}main{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));overflow:visible;background:none}
  article{break-inside:avoid;box-shadow:none;border:1px solid #8a9394}
  main.single section{grid-column:1/-1}
  h2,h3{break-after:avoid}
}
"""

_SCRIPT = """
const board=document.querySelector('main'), search=document.querySelector('input'),
      phase=document.querySelector('#phase'), state=document.querySelector('#state'),
      count=document.querySelector('output'), reset=document.querySelector('button'),
      prev=document.querySelector('#prev'), next=document.querySelector('#next'),
      cards=Array.from(board.querySelectorAll('article'));
function navigation(){
  const end=board.scrollWidth-board.clientWidth;
  prev.hidden=next.hidden=end<2;
  prev.disabled=board.scrollLeft<1;
  next.disabled=board.scrollLeft>=end-1;
}
function move(direction){
  const cols=board.querySelectorAll('section:not([hidden])');
  if(cols.length>1) board.scrollLeft+=direction*(cols[1].offsetLeft-cols[0].offsetLeft);
}
prev.onclick=()=>move(-1);
next.onclick=()=>move(1);
board.onscroll=window.onresize=navigation;
function filter(){
  const q=search.value.trim().toLocaleLowerCase('en'), kinds=phase.value.split(' ');
  let visible=0, columns=0;
  for(const card of cards){
    const text=card.parentElement.dataset.lane+' '+card.textContent;
    card.hidden=(phase.value && !kinds.includes(card.dataset.kind)) ||
        (state.value && state.value!==card.dataset.state) || !text.toLocaleLowerCase('en').includes(q);
    if(!card.hidden) visible++;
  }
  for(const group of board.querySelectorAll('.group,section')){
    group.hidden=!group.querySelector('article:not([hidden])');
    if(!group.hidden && group.tagName==='SECTION') columns++;
  }
  board.classList.toggle('single',columns===1);
  count.textContent='Showing '+visible+' of '+cards.length+(cards.length===1?' card':' cards');
  reset.hidden=!q && !phase.value && !state.value;
  board.querySelector('#empty').hidden=visible>0;
  board.scrollLeft=0;
  navigation();
}
function clearFilters(){search.value=phase.value=state.value='';filter();}
search.oninput=phase.onchange=state.onchange=filter;
reset.onclick=clearFilters;
document.addEventListener('click',e=>{
  const link=e.target.closest('a[href^="#card-"]');
  if(link && document.getElementById(link.hash.slice(1))?.hidden) clearFilters();
});
filter();
"""


def _legend():
    types = []
    for kind, (prefix, hint) in _CARD_GUIDE.items():
        label, color = KINDS[kind]
        types.append(f'<li><code style="background:{color}">{prefix}1</code>'
                     f'<div><strong>{label}</strong><small>{hint}</small></div></li>')
    states = "".join(f'<li><span class="status {key}">{label}</span>'
                     f'<small>{_STATUS_GUIDE[key]}</small></li>' for key, label in STATUS.items())
    return ('<details class="legend"><summary>Legend</summary>'
            f'<h2>Card types and example IDs</h2><ul>{"".join(types)}</ul>'
            f'<h2>Statuses</h2><ul class="states">{states}</ul></details>')


def _focus(text, anchors, cards):
    """Link whole IDs in the original text, escaping all other content."""
    by_id = {card["id"]: card for card in cards}
    parts = []
    for token in re.split(r"([\w-]+)", text):
        if token not in by_id:
            parts.append(escape(token))
            continue
        card = by_id[token]
        label, color = KINDS[card["kind"]]
        parts.append(f'<a href="#{anchors[token]}" style="background:{color}" '
                     f'title="{label} · {escape(card["text"])}">{escape(token)}</a>')
    return "".join(parts)


def _card(card, anchors, links):
    kind, state, key = card["kind"], card["status"], card["id"]
    label, color = KINDS[kind]
    extra = ""
    if card.get("note") or card.get("source"):
        extra = '<details><summary>Details</summary>'
        if card.get("note"):
            extra += f'<p>{escape(card["note"])}</p>'
        if card.get("source"):
            extra += f'<p>Source · {escape(card["source"])}</p>'
        extra += '</details>'
    if links:
        extra += '<div class="links">' + "".join(links) + '</div>'
    return f"""<article id="{anchors[key]}" tabindex="-1" data-kind="{escape(kind)}"
      data-state="{escape(state)}" style="background:{color}">
      <div class="type">{label} <b>{escape(key)}</b></div>
      <h4>{escape(card["text"])}</h4>
      <div class="meta"><span class="status {escape(state)}">{STATUS[state]}</span></div>
      {extra}</article>"""


def render(model: dict) -> str:
    """Return a self-contained HTML page for a validated v1 board."""
    cards = model["cards"]
    anchors = {card["id"]: f"card-{i}" for i, card in enumerate(cards)}
    links = defaultdict(list)
    for link in model["links"]:
        target = link["to"]
        links[link["from"]].append(
            f'<a href="#{anchors[target]}">{escape(link["label"])} → <b>{escape(target)}</b>'
            f' · {STATUS[link["status"]]}</a>')
    steps = defaultdict(lambda: defaultdict(list))
    for card in cards:
        steps[card.get("step")][card.get("lane", "")].append(card)
    parts = []
    order = {kind: i for i, kind in enumerate(KINDS)}
    for step in sorted(steps, key=lambda n: (n is None, n)):
        heading = f"Step {step}" if step is not None else "No step assigned"
        parts.append(f'<section><h2>{heading}</h2>')
        for lane, group in steps[step].items():
            parts.append('<div class="group">')
            if lane:
                parts.append(f'<h3>{escape(lane)}</h3>')
            parts.append(f'<div class="cards" data-lane="{escape(lane)}">')
            for card in sorted(group, key=lambda c: order[c["kind"]]):
                parts.append(_card(card, anchors, links[card["id"]]))
            parts.append('</div></div>')
        parts.append('</section>')
    phases = "".join(f'<option value="{kinds}">{name}</option>' for name, kinds in STAGES.values())
    states = "".join(f'<option value="{key}">{name}</option>' for key, name in STATUS.items())
    title = escape(model["title"])
    intro = ""
    if model.get("focus"):
        intro = f'<p><b>Focus</b>{_focus(model["focus"], anchors, cards)}</p>'
    if model.get("next"):
        intro += f'<p><b>Next step</b>{escape(model["next"])}</p>'
    paused = "".join(f'<p><b>{STAGES[stage][0]}</b> · {escape(note)}</p>'
                     for stage, note in model.get("paused", {}).items())
    if paused:
        paused = f'<details><summary>Paused stages</summary>{paused}</details>'
    empty = "No cards match these filters." if cards else "This board is empty."
    digest = b64encode(sha256(_SCRIPT.encode()).digest()).decode()
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{digest}';
 style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{title}</title><style>{_STYLE}</style></head>
<body><header><p>{STAGES[model["stage"]][0]}</p><h1>{title}</h1><div class="intro">{intro}</div>{paused}{_legend()}</header>
<nav aria-label="Board filters">
<input type="search" placeholder="Search the board…" aria-label="Search the board">
<select id="phase" aria-label="Stage view"><option value="">Entire board</option>{phases}</select>
<select id="state" aria-label="Card status"><option value="">All statuses</option>{states}</select>
<button hidden>Clear filters</button><output aria-live="polite"></output>
<button id="prev" hidden aria-label="Previous step">←</button>
<button id="next" hidden aria-label="Next step">→</button></nav>
<main tabindex="0" aria-label="Timeline">{''.join(parts)}<p id="empty"{' hidden' if cards else ''}>{empty}</p></main>
<script>{_SCRIPT}</script></body></html>"""
