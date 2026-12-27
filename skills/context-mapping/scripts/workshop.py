"""Validate one v1 workshop. Produce local, disposable HTML and Markdown views."""
import argparse
import json
from pathlib import Path
import re
import sys
import tempfile

sys.dont_write_bytecode = True
from board_view import KINDS, STAGES, STATUS, render
from process_audit import RELATIONS, audit_process

MARK = '<!-- eventstorming-workshop-v1 -->'


def need(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def fields(obj, context, required, optional=()):
    need(isinstance(obj, dict), f"{context} must be a JSON object")
    for key in required:
        need(key in obj, f"{context} — missing required field {key}")
    extra = set(obj).difference(required, optional)
    need(not extra, f"{context} — unknown fields {sorted(extra)}")


def string(value, field, blank=False):
    need(isinstance(value, str) and (blank or value.strip()),
         f"{field} must be a string" if blank else f"{field} must be a non-empty string")
    need(not re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]', value),
         f"{field} contains invalid characters")


def validate(data):
    fields(data, "model", ["version", "title", "stage", "focus", "next", "cards", "links"], ["paused"])
    need(type(data["version"]) is int and data["version"] == 1, "Model version 1 is required")
    for key in ("title", "stage", "focus", "next"):
        string(data[key], key, key in ("focus", "next"))
    need(data["stage"] in STAGES, "Unknown stage")
    paused = data.get("paused", {})
    need(isinstance(paused, dict), "paused must be a JSON object")
    for stage, resume in paused.items():
        need(stage in STAGES, f"Unknown stage in paused: {stage}")
        string(resume, stage)
    need(isinstance(data["cards"], list) and isinstance(data["links"], list), "cards and links must both be arrays")
    ids, edges, warnings = set(), set(), []
    for i, card in enumerate(data["cards"]):
        ctx = f"cards[{i}]"
        fields(card, ctx, ["id", "kind", "status", "text"], ["step", "lane", "note", "source"])
        for key in card.keys() - {"step"}:
            string(card[key], f"{ctx}.{key}", key in ("lane", "note", "source"))
        name = card["id"]
        need(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]*", name), f"{ctx} — invalid card ID {name}")
        need(name not in ids, f"Duplicate card ID {name}")
        ids.add(name)
        need(card["kind"] in KINDS and card["status"] in STATUS, f"{name} — unknown card kind or status")
        step = card.get("step", 1)
        need(type(step) is int and step >= 1, f"{name} — step must be a positive integer")
        if card["status"] == "confirmed" and not card.get("source", "").strip():
            warnings.append(f"{name} — confirmed card has no source")
        if card["status"] == "resolved" and not card.get("note", "").strip():
            warnings.append(f"{name} — no resolution recorded")
    for i, edge in enumerate(data["links"]):
        ctx = f"links[{i}]"
        fields(edge, ctx, ["from", "to", "label", "status"], ["relation"])
        for key in edge:
            string(edge[key], f"{ctx}.{key}")
        a, b = edge["from"], edge["to"]
        need(a in ids and b in ids, f"{ctx} — unknown card ID in {a} → {b}")
        need(edge["status"] in STATUS, f"{ctx} — unknown status")
        if "relation" in edge:
            need(edge["relation"] in RELATIONS, f"{ctx} — Unknown relation {edge['relation']!r}")
        identity = (a, b, edge["label"].strip().casefold())
        need(identity not in edges, f"{ctx} — duplicate link")
        edges.add(identity)
    return warnings


def clean(text):
    return re.sub(r'([\\`*_{}\[\]<>|~!#$])', r'\\\1', ' '.join(text.split()))


def label(text):
    # Mermaid quoted labels accept decimal character entities. Keep syntax out of user text.
    return ''.join(c if c.isalnum() or c in ' .,?!–—' else f'#{ord(c)};' for c in ' '.join(text.split()))


def document(model):
    out = [MARK, '# ' + clean(model["title"]), '', '**Stage** · ' + STAGES[model["stage"]][0]]
    for key, title in [("focus", "Focus"), ("next", "Next step")]:
        if model[key]:
            out.extend(['', f'**{title}** · ' + clean(model[key])])
    for stage, resume in model.get("paused", {}).items():
        out.extend(['', f'**{STAGES[stage][0]}** · ' + clean(resume)])
    cards = sorted(model["cards"], key=lambda c: ("step" not in c, c.get("step", 0)))
    for kind, (name, color) in KINDS.items():
        group = [c for c in cards if c["kind"] == kind]
        if not group:
            continue
        out.extend(['', '## ' + name])
        for card in group:
            meta = [STATUS[card["status"]]]
            if "step" in card:
                meta.append('step ' + str(card["step"]))
            if card.get("lane"):
                meta.append(clean(card["lane"]))
            out.extend(['', f'- **{clean(card["id"])}** · {clean(card["text"])} ({" · ".join(meta)})'])
            for key, prefix in [("note", ""), ("source", "Source · ")]:
                if card.get(key):
                    out.append('  - ' + prefix + clean(card[key]))
    if model["links"]:
        out.extend(['', '## Links', ''])
        for e in model["links"]:
            relation = f' · {e["relation"]}' if "relation" in e else ""
            out.append(f'- {clean(e["from"])} → {clean(e["to"])} · {clean(e["label"])}{relation} ({STATUS[e["status"]]})')
    if cards:
        out.extend(['', '## Workshop graph', '', 'Dashed lines show unconfirmed or historical links.',
                    '', '```mermaid', 'flowchart LR'])
        nodes = {c['id']: f'n{i}' for i, c in enumerate(cards)}
        for card in cards:
            node = nodes[card["id"]]
            caption = ' · '.join([card["id"], card["text"], STATUS[card["status"]]])
            out.append(f'  {node}["{label(caption)}"]')
            out.append(f'  style {node} fill:{KINDS[card["kind"]][1]},color:#172735,stroke:#64748b')
        for e in model["links"]:
            arrow = '-->' if e["status"] == "confirmed" else '-.->'
            out.append(f'  {nodes[e["from"]]} {arrow}|"{label(e["label"])}"| {nodes[e["to"]]}')
        out.extend(['```', ''])
    return '\n'.join(out) + '\n'


def count_label(items, noun):
    count = len(items)
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Validate the model without generating files")
    mode.add_argument("--audit-process", action="store_true", help="Report process gaps without generating files")
    args = parser.parse_args()
    path = args.model
    try:
        model = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
        for warning in validate(model):
            print("Warning:", warning, file=sys.stderr)
        if args.audit_process:
            findings = audit_process(model["cards"], model["links"])
            for finding in findings:
                print("Review:", finding)
            if not findings:
                print("No structural process warnings.")
        elif not args.check:
            work = path.parent
            outputs = {work / "board.html": render(model) + '\n' + MARK + '\n',
                       work / "model.md": document(model)}
            for target in outputs:
                need(not target.is_symlink() and (not target.exists() or
                     MARK in target.read_text(encoding="utf-8").splitlines()),
                     f"Cannot overwrite {target}. Use a separate directory.")
                need(target.resolve() != path.resolve(), "The model path conflicts with a generated view")
            with tempfile.TemporaryDirectory(dir=work) as temporary:
                for target, content in outputs.items():
                    (Path(temporary) / target.name).write_text(content, encoding="utf-8")
                for target in outputs:
                    (Path(temporary) / target.name).replace(target)
                    print(target)
        print(f'OK · {count_label(model["cards"], "card")} · {count_label(model["links"], "link")}')
    except (OSError, ValueError, RecursionError) as exc:
        parser.exit(1, f"Workshop error: {exc}\n")


if __name__ == "__main__":
    main()
