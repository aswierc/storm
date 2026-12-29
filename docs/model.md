# Workshop model

Storm uses one `model.json` across all five stages. Save evidence, decisions, and open questions there. The renderer projects views from the file and produces the standalone `board.html`. The workshop CLI can validate, audit, compare, migrate and write `model.md` independently of the renderer.

See the [fictional shopping cart model](../examples/shopping-cart.json) for a working example.

## Version 2

The top-level fields `version`, `title`, `stage`, `focus`, `next`, `cards` and `links` are required. Set `version` to `2`. `paused` holds optional resume notes keyed by stage. Use empty strings for an unset focus or next question. The optional arrays `scenarios`, `occurrences`, `connections` and `refinements` default to empty.

Use stable identifiers matching `[A-Za-z][A-Za-z0-9_-]*`. Cards, scenarios, occurrences and refinements share the ID namespace. Add definitions based on evidence. Verify apparent synonyms in the same context and keep distinct meanings under distinct IDs, including when names match.

| Element | Required fields | Optional fields |
| --- | --- | --- |
| Card | `id`, `kind`, `text`, `status` | `definition`, `originStage`, `source`, `note`, `contextId`, `bigPicture`, `step`, `lane`, `designStarted`, `designReviewed` |
| Scenario | `id`, `name`, `stage`, `status` | `description`, `preconditions`, `expectedOutcome`, `variant`, `relatedScenarioIds` |
| Occurrence | `id`, `cardId`, `scenarioId` | `step`, `lane`, `example`, `note`, `status` |
| Link | `from`, `to`, `label`, `status` | `relation`, `design` |
| Connection | `from`, `to`, `label`, `status` | `relation` |
| Refinement | `id`, `parentCardId`, `status` | `scenarioId`, `childCardIds`, `childOccurrenceIds`, `exampleOccurrenceId`, `note`. Supply a scenario or at least one child. |

- **Card** holds the shared meaning. Use `text` for the label and `definition` for the business meaning when more detail is useful. `originStage` records discovery and can remain unknown. `contextId` points to a different card of kind `context`. Use `bigPicture: true` to place a later discovery on the Big Picture or `bigPicture: false` to exclude it. Card `step` and `lane` provide placement on definition views.
- **Scenario** describes a concrete business story. Record `preconditions` as an array of strings and `expectedOutcome` as text. Use `variant` with `main`, `alternative`, `exception`, `correction` or `continuation`. Use `relatedScenarioIds` to identify a related story. The scenario and links inside it record the evidence for the variant. A lane provides a band for visual grouping.
- **Occurrence** refers to a card and a scenario. Add a new occurrence each time the same action or event happens in one story. Record local data in `example` as a JSON object and local comments in `note`. Keep occurrence status separate from card status. A positive integer `step` provides ordering within that scenario. Omit unknown steps. Regenerating the views resolves the current name and status from the shared card.
- **Link** connects two card definitions. Put general rules and supported dependencies here. **Connection** connects two occurrences in the same scenario. Record the condition of a link or connection in `label`. Conditions, results and triggers remain in their stated scope. There is no automatic conversion from a local example to a general rule.
- **Refinement** links a higher-level definition to recorded detail. Supply specific definition IDs or occurrence IDs when known. With a `scenarioId`, every specified child occurrence must belong to that scenario. Use only `scenarioId` when the entire scenario is the refinement. Use multiple refinements for alternate realizations of one definition. Refinements can form several levels. Their child lists express scope without adding order or causality. Cycles are validation errors. When the parent records a concrete example and a specific child occurrence uses the shared definition of the same event, record that occurrence as `exampleOccurrenceId`. It must be an event occurrence already listed in `childOccurrenceIds`. Mark the refinement confirmed only after the workshop establishes the equivalence. Other children can still describe the surrounding path.

Valid stages are `domain-discovery`, `big-picture`, `process-level`, `design-level` and `context-mapping`. Valid statuses are `confirmed`, `proposed`, `open`, `disputed`, `resolved` and `superseded`. Card kinds are `actor`, `command`, `aggregate`, `invariant`, `event`, `policy`, `read-model`, `external`, `context`, `term`, `requirement`, `decision` and `hotspot`.

Use `relation` when the connection's meaning is known.

| Relation | Meaning |
| --- | --- |
| `initiates` | Starts a command |
| `produces` | Results in an event or state |
| `triggers` | Starts a reaction to a fact |
| `informs` | Provides input for a decision |
| `precedes` | Records ordering |
| `constrains` | Records an applicable rule |
| `concerns` | Relates supporting information |
| `handled-by` | Records responsibility through a v2 definition link directed from command to aggregate |

The shopping cart demo uses `E4` for “Order placed” in both checkout scenarios. `O108` records the discounted order in `S1`. `O208` records an order at the original price after an expired coupon in `S2`. The two scenarios preserve their coupon outcomes in their local connections. The definition link from `E4` to `P1` records the shared policy to confirm each order.

To remove an occurrence, remove or explicitly revise connections and refinements that refer to its ID. To remove a shared card, first inspect its uses and explicitly revise every dependent reference. The validator reports dangling references.

## Process Model projection

Big Picture keeps the historical sequence and examples with their recorded steps and lanes. Refinements connect that history to more detailed definitions and scenarios. Each scenario shows its own occurrences, examples, and local connections. Several occurrences can refer to the same shared card, including within a single scenario.

In v2 workshops with scenarios, Process Model selects actors, commands, events, policies, read models, and external systems from confirmed general process links between current definitions. Each eligible definition appears once. A link qualifies its endpoints when it records `initiates`, `produces`, `triggers`, or `informs`. For older links where `relation` is omitted, recognized pairs such as command → event can establish the flow. Confirmed ordering and reference links can appear between definitions that already qualify. Process Model membership comes only from the general process links. Historical steps, lanes, discovery stage, occurrences, refinements, and supporting associations retain their separate uses.

Record a relationship that applies across cases as a confirmed link between definitions. Put any condition in its `label`. A local connection records what happened in a particular variant. A refinement records how an example or broader outcome is represented in greater detail. The renderer uses the authored general links for Process Model and the authored local connections for scenarios.

Keep historical examples and their refinements in the source model, including their original statuses. When a historical card has its own confirmed general process link, it also appears in Process Model. Otherwise, use search or the Big Picture timeline to revisit the example. Directly attached requirements and Hot Spots with confirmed links to the displayed process are available through the backlog, on the canvas, or in the inspector, according to their type and status. Review unplaced or incomplete process definitions with `--audit-process`.

Version 1 and version 2 without scenarios use the legacy Process view. This includes workshops with only a technical migration to v2.

## Command design and review

Use the same command definition in all perspectives. A v2 command can use the optional boolean `designStarted: true` when the facilitator begins design analysis for that command. Mark `designReviewed: true` after the participant explicitly accepts the design. Keep supporting decisions or notes and clear the review marker when the design changes enough to require another review.

Without explicit review, proposed or confirmed `handled-by` links and recorded design evidence can establish **In progress**. Evidence includes a linked invariant, a design question, a design decision, or a requirement analyzed during Design Level. The inspector traces evidence through a linked aggregate only when the responsibility link supports that path. An older, untyped proposed or confirmed command-to-aggregate link paired with a linked invariant can establish **In progress**. Other legacy associations remain available as candidate context.

Use `design: true` on a v2 definition link to record that its rule, question or decision was analyzed as part of this design. This annotation also works for a card discovered in an earlier stage. For these linked artifacts, `originStage: "design-level"` is recognized as design evidence when the link has no explicit `design` value. The boolean `design: false` marks a link as ordinary workshop context even when its card originated in Design Level.

Business requirements, events, scenario examples, and unclassified questions stay accessible for **Not explored** commands. Open design questions are counted independently of review, so they can coexist with **Reviewed**. Open questions without sufficient design metadata remain available separately for review.

Run `--audit-design` to review design evidence and refinements before closing the stage. Its findings help the facilitator clarify recorded relationships and review coverage without writing to the model.

## Context mapping

Describe each context's responsibilities and decision authority on its `context` card. Assign definitions with `contextId` where ownership has been established. Give each local meaning its own `term` definition. Link a decision or Hot Spot to the affected contexts to preserve evidence and mark open questions.

Use a direct link between context cards to record a relationship. When the relationship describes strategic influence, put the context that defines the meaning upstream and explain who adapts in the label or a linked decision. A scenario crossing follows the recorded connection between two occurrences assigned to different contexts. A crossing can have a different direction from strategic influence. It records an exchange specific to that scenario.

**Context → Map** shows links and scenario crossings with their recorded direction. Its scenario selector highlights exchanges in the selected case. **Context → Cards** retains the detailed view for inspecting definitions. The map uses the existing model fields. Older workshops without scenario assignments can still show their recorded context links.

Run `--audit-context` to review unclear responsibilities, potentially conflicting local meanings, and scenario crossings without direct context links. Findings are advisory and leave the model unchanged.

## Check, inspect and compare

From a repository checkout run the CLI with the path to your workshop model.

```sh
python3 storm/workshop.py model.json --check
python3 storm/workshop.py model.json --audit-process
python3 storm/workshop.py model.json --audit-process --scenario S2
python3 storm/workshop.py model.json --audit-context
python3 storm/workshop.py model.json --impact E8
python3 storm/workshop.py model.json --compare previous-model.json
python3 storm/workshop.py model.json --no-board
```

Validation errors exit unsuccessfully. The audit reports potential gaps and business review questions. It checks each scenario against its own occurrences, edges and steps. Its optional section for unplaced process definitions uses general links. Legacy models retain the whole-model audit. Audit, validation, impact and comparison are read-only. `--no-board` writes `model.md`.

Impact shows exact uses, recorded local connections and representative shortest paths through definition links. Each path includes the recorded link statuses. Scoped refinements appear with their own scenario and occurrence IDs, including when they form several levels. A bounded context report also lists definitions assigned to the context and their uses. Use `--compare` to identify scenarios to review after model changes. Ask whether a change affects business meaning before revising other scenarios or their confirmation status.

## Migrate a v1 workshop

Version 1 works with the same CLI. Its existing steps, lanes, statuses and links continue to drive the legacy views. To start adding explicit scenarios to a copy, preview and export the model.

```sh
python3 storm/workshop.py model.json --migration-preview
python3 storm/workshop.py model.json --migrate-v2 --output model-v2.json
python3 storm/workshop.py model-v2.json --check
```

Export preserves IDs and original data and fills only the version number and the new, empty arrays. An existing output path is rejected. Preview highlights lanes and matching labels to review. Participants determine story boundaries, whether meanings can be shared, and the evidence for origin stages. Use a separate workshop directory to generate and compare views of the migrated copy.
