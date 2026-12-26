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
body{--inset:clamp(16px,2.4vw,48px)}
header,nav,main{padding-inline:var(--inset)}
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
.intro a{display:inline-block;max-width:100%;text-underline-offset:2px}
.intro a:hover,.intro a:focus-visible,.legend summary:focus-visible{outline:2px solid #176856;outline-offset:2px}
nav{flex-wrap:wrap;gap:8px;background:white;padding-block:8px 12px;border-bottom:1px solid #d5dad9}
input,select,button{padding:9px 12px;border:1px solid #bdc9ca;border-radius:7px;background:white;
  font:inherit;font-size:14px;color:inherit;min-width:0;max-width:100%}
input{width:clamp(160px,17vw,310px)}
nav select,nav input,nav button{font-size:13px;height:37px;padding:7px 10px}
nav button[aria-pressed=true]{color:white;background:#176856;border-color:#176856}
nav button[aria-pressed=true]:hover{background:#105344}
.tools,.arrows{display:flex;align-items:center;gap:6px}
.tools{margin-left:auto}
.tools label{display:flex;align-items:center;gap:7px;font-size:13px;color:#42535d}
.tools select{width:92px}
.arrows button{font-size:17px;line-height:1;width:38px;height:32px;padding:0}
button,select{cursor:pointer}
button:enabled:hover,select:hover{background:#f3f6f6}
button:disabled{opacity:.42;cursor:default}
output{color:#506068;font-size:13px;font-variant-numeric:tabular-nums}
main{--w:260px;--gap:12px;--scale:1;padding-block:13px 40px;
  background:radial-gradient(#d7dfdc .8px,transparent 1px) 0 0/16px 16px}
.board-info{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:10px;min-height:32px}
#timeline{overflow:auto;max-height:72vh;border:1px solid #cbd9d5;border-radius:10px;
  background:#ffffff75;scroll-padding-top:calc(42px * var(--scale))}
#timeline.pannable{cursor:grab}
#timeline.dragging{cursor:grabbing;user-select:none}
#matrix,.pile{zoom:var(--scale)}
#matrix{width:max-content;min-width:100%;padding-inline:14px}
.axis,.row{display:grid;grid-template-columns:var(--tracks);column-gap:18px}
.axis{position:sticky;top:0;z-index:2;background:#e6efec;border-bottom:1px solid #b8cfca;
  margin-inline:-14px;padding-inline:14px}
.axis h2{color:#254c44;font-size:14px;padding:9px 0;position:relative}
.axis h2:before{content:"";position:absolute;inset:0 auto 0 -9px;border-left:1px solid #b8cfca}
.lane{padding-block:12px 18px}
.lane+.lane{border-top:1px solid #c3d3cf}
h3{color:#31534b;margin-bottom:10px;font-size:12px;letter-spacing:.055em}
.lane h3{position:sticky;left:12px;width:fit-content;max-width:min(75vw,680px);
  border-left:3px solid #338977;padding-left:9px}
.cell,.pile{display:grid;align-content:start;gap:var(--gap);min-width:0}
.cell{grid-template-columns:repeat(var(--slots,1),var(--w));position:relative}
.cell:before{content:"";position:absolute;inset:0 auto 0 -9px;border-left:1px dashed #cbd9d5}
.pile{grid-template-columns:repeat(auto-fill,minmax(min(100%,var(--w)),1fr))}
#backlog{border-top:0;padding:0;margin:20px 0 0}
#backlog>summary{font-size:16px;font-weight:700;color:#254c44}
#backlog>summary span{font-size:13px;font-weight:400;color:#506068;margin-left:8px}
.pool{margin-top:16px}
article{cursor:auto;min-width:0;align-self:start;padding:13px 14px;border-radius:5px;
  box-shadow:0 2px 3px #1a28361c,0 5px 10px #1a283609;border:1px solid #20304018;scroll-margin:14px}
article:target,article:focus-visible{outline:3px solid #0b6252;outline-offset:3px}
.type{justify-content:space-between}
.type b{font:600 13px ui-monospace,monospace;text-transform:none;letter-spacing:0;min-width:0}
h4{font-size:16px;line-height:1.35;margin:8px 0 10px;white-space:pre-wrap}
.peek{display:none}
.compact{--w:202px;--gap:9px}
.compact article{padding:9px 11px}
.compact .peek{display:block;font:600 15px/1 system-ui;padding:3px 6px;background:#ffffff61;border:0}
.compact article:not(.expanded) :is(.type span,.meta,details,.links){display:none}
.compact h4{font-size:14px;margin:5px 0 0}
.compact .expanded .meta{margin-top:8px}
.compact .expanded .type{flex-wrap:wrap}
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
.legend summary{position:absolute;right:var(--inset);top:19px;color:#176856;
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
@media(max-width:780px){
  header{padding-block:20px 10px}.intro{gap:0;display:block}
  .legend summary{top:10px}
  nav{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}
  input{width:100%;grid-column:1/-1}nav select,nav button{padding-inline:4px;font-size:12px}nav button{height:auto;min-height:37px}
  .tools{grid-column:1/-1;margin-left:0;justify-content:space-between}
  .tools button,.tools label,.tools select{font-size:12px}
  .tools select{width:66px}
  .tools{gap:4px}
  #reset{grid-column:1/-1}
  main{--w:min(253px,78vw)}
}
@media print{
  @page{size:landscape;margin:12mm}
  body{background:white;print-color-adjust:exact}nav,.arrows,.legend,.axis,.peek{display:none!important}
  header,main{padding:0 0 12px;background:none}
  #timeline{max-height:none;overflow:visible;border:0}
  #matrix,.pile{zoom:1;width:100%;padding:0}
  .row,.pile{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
  .cell{display:block;grid-column:auto!important}
  .cell:before{content:"Step " attr(data-step);font-weight:bold;position:static;border:0}
  .lane h3{position:static}
  .cell article{margin-top:10px}
  article{break-inside:avoid;box-shadow:none;border:1px solid #8a9394}
  h2,h3{break-after:avoid}
}
"""

_SCRIPT = """
const $=id=>document.getElementById(id);
const board=document.querySelector('main'), search=document.querySelector('input'),
      phase=$('phase'), state=$('state'), zoom=$('zoom'), timeline=$('timeline'),
      matrix=$('matrix'), backlog=$('backlog'), prev=$('prev'), next=$('next'),
      cards=[...board.querySelectorAll('article')], heads=[...matrix.querySelectorAll('h2')],
      cells=[...matrix.querySelectorAll('.cell')];
const seeds=new Set([...document.querySelectorAll('.intro a')].map(a=>a.hash.slice(1)));
const related=new Set(seeds);
for(const link of board.querySelectorAll('.links a')){
  const from=link.closest('article').id, to=link.hash.slice(1);
  if(seeds.has(from)) related.add(to);
  if(seeds.has(to)) related.add(from);
}
$('focus-mode').disabled=!seeds.size;
function toggle(id,action){
  const button=$(id);
  button.onclick=()=>{
    const active=button.getAttribute('aria-pressed')!=='true';
    button.setAttribute('aria-pressed',String(active));
    action(active);
  };
}
function navigation(){
  const end=timeline.scrollWidth-timeline.clientWidth;
  $('arrows').hidden=end<2;
  timeline.classList.toggle('pannable',end>=2 || timeline.scrollHeight>timeline.clientHeight);
  prev.disabled=timeline.scrollLeft<1;
  next.disabled=timeline.scrollLeft>=end-1;
}
function move(direction){
  const visible=heads.filter(h=>!h.hidden);
  if(!visible.length) return;
  const start=visible[0].getBoundingClientRect().left;
  const offsets=visible.map(h=>h.getBoundingClientRect().left-start);
  const distances=offsets.map(x=>(x-timeline.scrollLeft)*direction).filter(d=>d>1);
  timeline.scrollLeft+=direction*Math.min(timeline.clientWidth*.9,...distances);
}
function resize(){
  let scale=Number(zoom.value)/100;
  if(zoom.value==='fit'){
    board.style.setProperty('--scale',1);
    scale=timeline.hidden ? 1 : Math.min(1,Math.max(1,timeline.clientWidth-2)/matrix.offsetWidth);
  }
  board.style.setProperty('--scale',scale);
  navigation();
}
prev.onclick=()=>move(-1);
next.onclick=()=>move(1);
timeline.onscroll=navigation;
window.onresize=zoom.onchange=resize;
toggle('compact',active=>{
  board.classList.toggle('compact',active);
  resize();
});
board.addEventListener('click',e=>{
  const button=e.target.closest('.peek');
  if(!button) return;
  const open=button.closest('article').classList.toggle('expanded');
  button.setAttribute('aria-expanded',String(open));
  button.textContent=open?'−':'+';
  navigation();
});
// Each step uses the same width in every lane, with up to three rows per cell.
function layout(){
  const widths=new Map(), positions=new Map(), tracks=[];
  for(const cell of cells){
    const step=cell.dataset.step, total=cell.querySelectorAll('article:not([hidden])').length;
    cell.hidden=!total;
    widths.set(step,Math.max(widths.get(step)||0,Math.ceil(total/3)));
  }
  for(const head of heads){
    const step=head.dataset.step, slots=widths.get(step);
    head.hidden=!slots;
    if(!slots) continue;
    tracks.push('calc(var(--w) * '+slots+' + var(--gap) * '+(slots-1)+')');
    positions.set(step,tracks.length);
  }
  for(const cell of cells){
    if(cell.hidden) continue;
    cell.style.gridColumn=positions.get(cell.dataset.step);
    cell.style.setProperty('--slots',widths.get(cell.dataset.step));
  }
  matrix.style.setProperty('--tracks',tracks.join(' '));
  timeline.hidden=!tracks.length;
  for(const group of board.querySelectorAll('.lane,.pool')){
    group.hidden=!group.querySelector('article:not([hidden])');
  }
  const pending=backlog.querySelectorAll('article:not([hidden])').length;
  backlog.hidden=!pending;
  $('pending').textContent=pending;
}
function filter(){
  const q=search.value.trim().toLocaleLowerCase('en'), kinds=phase.value.split(' '),
        hide=$('hide-resolved').getAttribute('aria-pressed')==='true',
        focus=$('focus-mode').getAttribute('aria-pressed')==='true';
  let visible=0;
  for(const card of cards){
    const {kind,state:status}=card.dataset;
    const text=q ? card.closest('[data-lane]').dataset.lane+' '+card.textContent : '';
    card.hidden=(phase.value && !kinds.includes(kind)) || (state.value && state.value!==status) ||
        (hide && kind==='hotspot' && status==='resolved') || (focus && !related.has(card.id)) ||
        (q && !text.toLocaleLowerCase('en').includes(q));
    if(!card.hidden) visible++;
  }
  layout();
  if(timeline.hidden && visible) backlog.open=true;
  $('count').textContent='Showing '+visible+' of '+cards.length+(cards.length===1?' card':' cards');
  $('reset').hidden=!q && !phase.value && !state.value && !hide && !focus;
  $('empty').hidden=visible>0;
  timeline.scrollLeft=timeline.scrollTop=0;
  resize();
}
function clearFilters(){
  search.value=phase.value=state.value='';
  for(const id of ['hide-resolved','focus-mode']) $(id).setAttribute('aria-pressed','false');
  filter();
}
toggle('hide-resolved',filter);
toggle('focus-mode',filter);
search.oninput=phase.onchange=state.onchange=filter;
$('reset').onclick=clearFilters;
document.addEventListener('click',e=>{
  const link=e.target.closest('a[href^="#card-"]');
  if(!link) return;
  const target=$(link.hash.slice(1));
  if(target.hidden) clearFilters();
  if(backlog.contains(target)) backlog.open=true;
});
// Leave text selection, links, scrollbars and native touch scrolling alone.
let drag;
timeline.onpointerdown=e=>{
  if(e.pointerType!=='mouse' || e.button!==0 || e.target.closest('article') ||
     !timeline.classList.contains('pannable') || e.target===timeline) return;
  timeline.setPointerCapture(e.pointerId);
  timeline.classList.add('dragging');
  drag={x:e.clientX+timeline.scrollLeft,y:e.clientY+timeline.scrollTop};
};
timeline.onpointermove=e=>{
  if(!drag || !timeline.hasPointerCapture(e.pointerId)) return;
  timeline.scrollLeft=drag.x-e.clientX;
  timeline.scrollTop=drag.y-e.clientY;
};
timeline.onlostpointercapture=()=>{
  drag=null;
  timeline.classList.remove('dragging');
};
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
      <div class="type"><span>{label}</span> <b>{escape(key)}</b>
        <button type="button" class="peek" aria-expanded="false" aria-label="Toggle details for {escape(key)}">+</button></div>
      <h4>{escape(card["text"])}</h4>
      <div class="meta"><span class="status {escape(state)}">{STATUS[state]}</span></div>
      {extra}</article>"""


def _layout(cards, anchors, links):
    """Align the explicit steps across lanes. Keep unscheduled cards off the axis."""
    lanes = defaultdict(lambda: defaultdict(list))
    backlog = defaultdict(list)
    steps = sorted({card["step"] for card in cards if "step" in card})
    columns = {step: i for i, step in enumerate(steps, 1)}
    order = {kind: i for i, kind in enumerate(KINDS)}
    for card in cards:
        lane = card.get("lane", "")
        group = lanes[lane][card["step"]] if "step" in card else backlog[lane]
        group.append(card)

    def render_group(group):
        return "".join(_card(card, anchors, links[card["id"]])
                       for card in sorted(group, key=lambda c: order[c["kind"]]))

    parts = [
        f'<div id="timeline" tabindex="0" role="region" aria-label="Timeline"{"" if steps else " hidden"}>',
        f'<div id="matrix" style="--tracks:repeat({max(1, len(steps))},var(--w))">',
        '<div class="axis">',
    ]
    for step in steps:
        parts.append(f'<h2 data-step="{step}">Step {step}</h2>')
    parts.append('</div>')
    for lane, row in lanes.items():
        parts.append(f'<section class="lane" data-lane="{escape(lane)}">'
                     f'<h3>{escape(lane) or "Main flow"}</h3><div class="row">')
        for step, group in sorted(row.items()):
            parts.append(f'<div class="cell" data-step="{step}" style="grid-column:{columns[step]}">'
                         f'{render_group(group)}</div>')
        parts.append('</div></section>')
    parts.append('</div></div>')
    pending = sum(map(len, backlog.values()))
    parts.append(f'<details id="backlog" open{"" if pending else " hidden"}>'
                 f'<summary>Backlog <span><b id="pending">{pending}</b> · No step assigned</span></summary>')
    for lane, group in backlog.items():
        parts.append(f'<section class="pool" data-lane="{escape(lane)}">'
                     f'<h3>{escape(lane) or "General"}</h3><div class="pile">{render_group(group)}</div></section>')
    parts.append('</details>')
    return "".join(parts)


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
<button id="hide-resolved" aria-pressed="false">Hide resolved Hot Spots</button>
<button id="focus-mode" aria-pressed="false" title="Focus cards and their direct links">Focus + linked</button>
<button id="reset" hidden>Clear filters</button>
<div class="tools"><button id="compact" aria-pressed="false">Compact</button>
<label>Zoom <select id="zoom">
<option value="25">25%</option><option value="50">50%</option><option value="75">75%</option>
<option value="100" selected>100%</option><option value="125">125%</option><option value="150">150%</option>
<option value="fit">Fit</option></select></label></div></nav>
<main><div class="board-info"><output id="count" aria-live="polite"></output>
<div class="arrows" id="arrows" hidden><button id="prev" aria-label="Previous step">←</button>
<button id="next" aria-label="Next step">→</button></div></div>
{_layout(cards, anchors, links)}<p id="empty"{' hidden' if cards else ''}>{empty}</p></main>
<script>{_SCRIPT}</script></body></html>"""
