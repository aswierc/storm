# Workshop guide

## Each turn

- Default to English. Honor language requests and preserve existing terms. In practice mode, let the participant try first, then explain corrections.
- Capture all new facts, even out of order. Separate AS-IS and TO-BE by lane or model. Code only shows current behavior.
- Save changes before asking. Show just the changed cards and links with IDs and status. Ask **one open question** about the most important gap, then wait. Skip known answers. Test vague claims with a concrete case.
- Turn unknowns into open Hot Spots. Park skipped topics with any named owner and move on. For conflicts, keep both accounts, flag disputed claims and revisit dependent links and decisions.

## Save and resume

Use the supplied model or `architecture/<topic>/model.json`. If several fit, ask which. If none exists, start from the story. Read before editing and merge intervening changes. Only update the selected model and its generated views. Keep workshops local unless explicitly asked to share. Produce architecture documentation only.

Include relevant IDs as separate words in `focus` (e.g. `Renewal · E1 · H1`) to link to cards. Save the pending question in `next` (empty when complete). Resume there. Switch stages only on request. Store unfinished work in `paused`, keyed by stage, e.g. `{"process-level":"E1 · Who decides?"}`. Remove a reminder when resumed.

After changes run `python3 <skill-dir>/scripts/workshop.py <model.json>` (Python 3.9+, standard library). Add `--check` to validate only. Fix validation errors and retry. Verify `board.html` and `model.md`, then share the first board. Without Python, keep JSON and show a text board.

On pause, export or completion, give decisions, open issues, resume point and files. End the turn there. Without storage, say so, track changes in chat and return full JSON at handoff.

## Read the board

Open `board.html` directly from disk. Drag the background to pan, pinch to zoom, and select cards for details and connections. Use **Workshop focus** to jump to relevant IDs. Switch among the stage views using the top navigation. Use **Show in** to find the same card in another view and **Copy link** to return to its location. In **Overview**, cards without an explicit step stay in **Backlog**. In **Big Picture**, some appear near related timeline cards with dashed borders. **Process** arranges directed flows from the recorded links, including fragments with no steps. Refresh the board after each update to see new cards. View settings are kept separately when browser storage is available.

## Model v1

Format example only. Never import sample facts.

```json
{
  "version": 1, "title": "Term deposit renewal", "stage": "domain-discovery",
  "focus": "E1", "next": "When does the choice become final?",
  "cards": [
    {"id":"E1","kind":"event","text":"Renewal instruction recorded","status":"confirmed","source":"Holder interview","step":1},
    {"id":"H1","kind":"hotspot","text":"Cutoff for changes","status":"open"}
  ],
  "links": [{"from":"H1","to":"E1","label":"concerns","status":"confirmed"}]
}
```

- Stages — `domain-discovery`, `big-picture`, `process-level`, `design-level`, `context-mapping`.
- Cards require `id` (stable, unique, `[A-Za-z][A-Za-z0-9_-]*`), `kind`, `text`, `status`. Optional fields are `source`, `note`, `lane` and `step` (positive integer for known order).
- Reuse the same `lane` name across a scenario. Each swimlane shares the same step columns. Omit `step` when order is unknown. Those cards appear in the Overview Backlog.
- Use these ID prefixes for new cards. Keep existing IDs. E `event`, H `hotspot`, R `requirement`, T `term`, A `actor`, C `command`, P `policy`, V `read-model`, X `external`, G `aggregate`, I `invariant`, B `context`, D `decision`.
- Links require existing IDs, a precise label and independent status as shown. Avoid duplicates. Sequence alone never proves causation.
- Use the optional link field `relation` when the dependency is known. `initiates` records who or what starts a command, `produces` names a resulting event or state, `triggers` connects a cause to the response it starts, and `informs` identifies input to a decision. `precedes` records order alone, `constrains` records a rule or limit, and `concerns` records what supporting material is about. Keep any condition or rationale in the label or note. Existing version 1 links can omit the field.
- Use `confirmed` for evidence (cite a brief non-sensitive source on cards), `proposed` for interpretations, `open` for unknowns, `disputed` for conflicts, `resolved` for answers (explain in `note`), `superseded` for replacements (link both cards). Silence never confirms a proposal.
