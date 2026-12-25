# Shared workshop guide · model version 1

## Facilitate the conversation

- Use English by default for questions, cards, notes, decisions, links, and summaries. Honor explicit language preferences. Preserve the participant's terms, including original names that would lose meaning in translation. Never silently translate or rewrite an existing workshop.
- Keep the conversation short and concrete. Let the participant supply the business knowledge. Use everyday language. In practice mode, let them name the card first, then explain any correction to its type or wording.
- Capture relevant information even when it arrives out of order. Distinguish current behavior (AS-IS) from desired behavior (TO-BE) in separate lanes or models. Treat code as evidence of current behavior only.
- Update the board before asking the next question. Show only what changed, such as “🟧 E1 · Renewal instruction recorded (confirmed)” or “🟥 H1 · The cutoff for changes is unknown (open)”. Label proposals explicitly. Skip the recap when nothing changed.
- Ask **one question about one issue per turn**, then wait. Choose the gap that matters most for the current decision. Start with an open question. Test ambiguous terms with an example or counterexample. Avoid leading questions, questionnaires, and requests to reconfirm every fact.
- On “I don't know”, add an open Hot Spot. On “skip this”, “no edge cases”, or “park it”, record a short note and move on. Include an owner if one was named. Leave unrelated work unblocked.
- When accounts conflict, retain both sources and flag the disputed item. Review dependent cards, links, and decisions. Change a status only when its supporting evidence has changed. After resolution, record the reason and link any replacement to the old card. Keep IDs stable for wording fixes.
- Change stages only at the participant's request. On pause, export, or completion, summarize decisions, open issues, where to resume, and available artifacts. Stop without asking another question. Keep the scope to architecture and documentation. Do not generate application code, database schemas, or implementation tickets.

## Resume and save

1. Use the specified project or model. Look for an existing `architecture/<topic>/model.json`, an attached model, or a clearly identified workshop in the conversation. If multiple workshops fit, ask which to use. Each skill can start independently.
2. Read the current model before editing it. Preserve all unrelated cards and IDs. On resume, pick up `next` unless the participant already answered it. When switching stages, save unfinished work in `paused` under the previous stage. Restore the selected stage's pending point if relevant. Without a model, reconstruct only what the supplied evidence supports, label interpretations as proposals, and ask for one missing starting point if needed.
3. After each substantive change, save the model, current `focus`, and the next question in `next`. Merge intervening edits before writing. Use a dedicated folder such as `architecture/term-deposit/`. Preserve unrelated formats, other workshops, and handwritten notes.
4. When file access is available, run the bundled renderer from the project directory. Substitute the actual paths in `python3 "<skill-directory>/scripts/workshop.py" "architecture/<topic>/model.json"`. Keep `board_view.py` next to the script. It requires Python 3.9+ with the standard library. Use `--check` for validation only. Correct structural errors and verify output before reporting success.
5. Regenerate `board.html` and `model.md` from JSON. Treat both as read-only views. Share the first board and provide paths or files on pause, export, and completion. Refresh the local HTML after changes. Keep workshop data local unless the participant explicitly asks to publish or send it elsewhere.
6. To resume without a shared folder, transfer the latest `model.json`. If persistent storage is unavailable, say so once, maintain the board in the conversation, and return complete portable JSON on pause or export. If only the renderer is unavailable, save JSON and show a text view.

## Model contract

The following fictional example shows the file format. Use it only when requested. Never seed an unrelated workshop with its facts or assumptions.

```json
{
  "version": 1,
  "title": "Term deposit renewal · AS-IS",
  "stage": "domain-discovery",
  "focus": "E1 · Changing a maturity instruction",
  "next": "When does the customer's choice become final?",
  "cards": [
    {"id":"E1","kind":"event","text":"Renewal instruction recorded","status":"confirmed","source":"Fictional workshop participant","step":1},
    {"id":"H1","kind":"hotspot","text":"Cutoff for changing the instruction","status":"open","note":"Check with the deposit servicing team.","step":1}
  ],
  "links": [
    {"from":"H1","to":"E1","label":"concerns","status":"confirmed"}
  ]
}
```

- Set `version` to 1. Set `stage` to `domain-discovery`, `big-picture`, `process-level`, `design-level`, or `context-mapping`. Use a short description or ID for `focus`. Set `next` to an empty string after completion. Optional `paused` stores a reminder per stage, e.g. `{"process-level":"E1 · Who may change the instruction?"}`. Remove a reminder when consumed.
- Give every card an `id`, `kind`, `text`, and `status`. Use stable, unique IDs beginning with an ASCII letter followed by ASCII letters, digits, hyphens, or underscores. Use these exact kinds with optional ID prefixes — E `event`, H `hotspot`, R `requirement`, T `term`, A `actor`, C `command`, P `policy`, V `read-model`, X `external`, G `aggregate`, I `invariant`, B `context`, D `decision`.
- Add a brief, non-sensitive `source` for confirmed statements. Use `note` for reasoning, examples, or exceptions. Use `lane` for a variant, area, or perspective. Use a positive integer `step` for a known position on the timeline. Related items at the same moment can share a step. Omit the field for unknown timing.
- Give each link existing card IDs in `from` and `to`, a short `label`, and its own `status`. Distinguish “precedes”, “causes”, “informs”, “concerns”, and “supersedes”. Avoid duplicates. Adjacent cards alone provide no evidence of causation.
- Use `confirmed` for explicit evidence or agreement, `proposed` for interpretations, `open` for unknowns, `disputed` for conflicting accounts, `resolved` for answered questions with the resolution in `note`, and `superseded` for replaced conclusions. Silence, stage changes, and working code do not establish acceptance of a proposed rule.
