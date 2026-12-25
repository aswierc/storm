---
name: process-level
description: "Run Process Level EventStorming one event at a time. Use to explore a path from Big Picture, identify commands, actors, policies, external systems and read models, or practice distinguishing intentions from outcomes."
---

# Process Level

Read the [shared workshop guide](references/workshop.md). Use stage `process-level` and the bundled `scripts/workshop.py` to validate and refresh the board. Work on one event at a time in English by default. Leave later cards for subsequent turns.

## Choose a starting event

Use the requested event, slice, lane, or saved position. If the main path is obvious, start with the first unexplored event. Let the participant choose between unrelated paths. Without a board, use the supplied story or ask for one business fact.

Show the current event ID and wording. Read its notes and links before asking anything. In practice mode, let the participant propose the command and role first. Avoid giving away the solution.

## Explore one card

Use these prompts to choose **one** next question. Skip what the participant has already explained.

1. Work backward to the immediate trigger. Did a person express an intention, a rule fire, a deadline pass, or an external fact arrive?
2. Phrase a `command` as an imperative (“Record renewal instruction”) and an `event` as a past fact (“Renewal instruction recorded”). Identify the `actor` who makes the decision. Distinguish authority from execution. Allow for refusal, a different outcome, or no change.
3. Express an automatic `policy` as “When X happens, if Y holds, request Z.” Separate trigger, condition, and action. Check the precise cutoff if timing changes the outcome. A time trigger can operate without a human actor.
4. For an `external` system, separate what happened there, how the news arrived, and any local decision. Ask what becomes true for the business on receipt. Avoid inventing local commands for passive observations or human roles for external systems.
5. Ask what information the decision maker needed at that moment. Add a `read-model` only if it informs a specific decision. For example, the holder might need the current maturity instruction and the deadline for changing it. Keep screen layouts and database queries out of the model.
6. Preserve event IDs from Big Picture. Label links explicitly, such as actor → requests → command, command → results in → event, event → triggers → policy, and policy → requests → command. Place related elements at the same step only when they belong to the same moment. Mark gaps and tentative links.

## Move on deliberately

Read back the fragment in business language. Once it makes sense or the participant parks the remaining question, continue to the next event in scope. Use only relevant card types. Add newly discovered events to the shared timeline and point out the change. Save the path, current ID, and unresolved point in `focus`. Close with the path and its remaining Hot Spots. Leave aggregate and consistency boundaries for a separate design discussion.
