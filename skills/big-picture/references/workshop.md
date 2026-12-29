# Workshop guide

## Each turn

- Default to English. Honor language requests and preserve the participant's terms. In practice mode, let the participant try first.
- Record evidence as it arrives. Separate current practice from proposals in distinct scenarios or models. Cite sources for confirmed facts. Code is evidence of current behavior.
- Show the changed IDs and statuses. Ask one open question about the most important gap, then wait. Skip known answers and test vague claims with a concrete case.
- Turn unresolved questions into open Hot Spots. For conflicts, keep both accounts, flag disputed claims, and revisit dependent scenarios and decisions.

## Save and resume

Use the supplied model or `architecture/<topic>/model.json`. Read it before editing and merge intervening changes. Update only the selected workshop and its generated views. Keep workshop material local unless the participant asks to share it.

Include relevant definition, scenario, and occurrence IDs as separate words in `focus`, for example `Checkout · S1 · O104 · E1`. Record the pending question in `next` and leave it blank when complete. Switch stages only on request. Store unfinished work in `paused`, keyed by stage. Remove a reminder when resumed.

Run `python3 <skill-dir>/scripts/workshop.py <model.json> --check` to validate. Drop `--check` to generate `board.html` and `model.md`. These commands use the shared Storm runtime with Python 3.9 or later. Use `--no-board` to write the Markdown view without a renderer. If the runtime is unavailable, preserve the JSON and show a text view. Renderers can consume the same validated JSON.

On pause, export, or completion, summarize decisions, open issues, resume point, and files. Without storage, track changes in chat and return the full JSON at handoff.

## Model v2

Start new workshops with version 2. Existing v1 workshops can continue as-is. Use `--migration-preview` to review an existing model and `--migrate-v2 --output <new-file>` to create a separate v2 copy. Establish scenarios, shared meanings, and stages of discovery with the participant.

A minimal model for a new workshop has the following shape.

```json
{
  "version": 2,
  "title": "Shopping cart checkout",
  "stage": "domain-discovery",
  "focus": "",
  "next": "",
  "cards": [],
  "links": [],
  "scenarios": [],
  "occurrences": [],
  "connections": [],
  "refinements": []
}
```

- **Card** records a stable `id`, `kind`, `text`, and `status`. Add a `definition`, `source`, and `note` when known. Set `originStage` for newly discovered concepts. Include `contextId` when ownership by a known context is established. Use `bigPicture` to explicitly include or exclude a definition on the Big Picture timeline. Legacy definition `lane` and `step` are available for the global timeline.
- **Scenario** records `id`, `name`, `stage`, and `status`. Describe the story with `description`, `preconditions`, and `expectedOutcome`. Use `variant` (`main`, `alternative`, `exception`, `correction`, or `continuation`) and `relatedScenarioIds` to record relationships established in the workshop.
- **Occurrence** records `id`, `cardId`, and `scenarioId`. Store local `step`, `lane`, `example` (an object), `status`, or `note` here. Reuse the same card ID for repeated actions with the same meaning. Give each action its own occurrence ID.
- **Links** connect definition IDs. **Connections** connect occurrence IDs within one scenario. Both use `from`, `to`, `label`, `status`, and optional `relation`. Record shared dependencies only when established across contexts or scenarios where they apply. Record conditions in the label or an occurrence note.
- **Refinement** records `id`, `parentCardId`, and `status`. Identify a scenario with `scenarioId`, a set of definitions with `childCardIds`, or selected actions with `childOccurrenceIds`. A scenario on its own describes the full path. Record alternatives as separate refinements. Record chronology and causality as explicit connections.

Use unique IDs matching `[A-Za-z][A-Za-z0-9_-]*`. Keep existing IDs. Suggested new prefixes are E event, H hotspot, R requirement, T term, A actor, C command, P policy, V read-model, X external, G aggregate, I invariant, B context, D decision, S scenario, O occurrence, and F refinement.

Valid stages are `domain-discovery`, `big-picture`, `process-level`, `design-level`, and `context-mapping`. Use `confirmed` for evidence, `proposed` for interpretations, `open` for unknowns, `disputed` for conflicts, `resolved` for answers, and `superseded` for replacements.

Known link relations are `initiates`, `produces`, `triggers`, `informs`, `precedes`, `constrains`, and `concerns`. For v2 definition links, use `handled-by` from command to aggregate to record responsibility. Record `designReviewed: true` on a v2 command only after the participant explicitly accepts its design. A step starts at 1 and records known sequence within its scope. A lane describes placement. A scenario describes a business case. Put conditions for general relationships in the definition link's `label`. Keep variant-specific relationships in the scenario's connections.

Use `--impact <card-id>` before changes to a shared definition or its dependencies. Check dependent scenarios with the participant before confirming the revised meaning.

## Read the board

Open `board.html` from disk. Drag to pan, pinch to zoom, and select cards for details. Use **Workshop focus** to resume. In **Process**, choose **Scenarios** to open all scenarios or one case, or **Process Model** to inspect shared behavior. From either perspective, use **View in Design Level** on a command to inspect the recorded design. From Design, use **View in Process Model** or **Used in scenarios** to revisit the command and its concrete examples. Follow **Used in** and refinement links from the inspector to compare details. Use **Show in** to switch views and **Copy link** to share a precise position in a local copy. Refresh after regenerating.

Use the views in either direction as the workshop learns more. Keep historical examples, steps, and lanes in Big Picture. Use a refinement to trace an example to the detailed scenario and its occurrences. Each occurrence refers to a shared definition and carries its own local example. In v2 with scenarios, Process Model shows definitions that participate in confirmed general process links. A historical card qualifies through its own general process link, and its status follows the workshop evidence. Review gaps with `--audit-process`.

Record `designStarted: true` when a v2 command enters design analysis. Annotate definition links with `design: true` when their rule, question, or decision was analyzed as part of the design. Keep earlier business knowledge accessible. Record `designReviewed: true` only after participant acceptance. In Design Level, use shared definitions to represent outcomes and link to concrete examples through scenarios. If a parent event records a specific example of a shared event, mark its exact child occurrence with `exampleOccurrenceId` in the refinement. Use **Design coverage** and `--audit-design` to review the design before closing the stage.

In **Context → Map**, select a context or an arrow to review responsibilities, local meanings, decisions, open questions, and recorded exchanges. Use the scenario selector to highlight the handoffs observed in one case, then follow the evidence to the exact occurrences. **Context → Cards** opens the detailed definitions. A context-to-context link can record the agreed direction of influence. A scenario crossing follows its occurrence connection. Check both directions with the participant before assigning responsibility. Review potential gaps with `--audit-context`.
