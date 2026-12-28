---
name: process-level
description: "Use for Process Level EventStorming to trace business scenarios, decisions, actors, and policies."
metadata:
  author: aswierc
  tags: "eventstorming, commands, policies, scenarios"
---

# Process Level

Follow the [workshop guide](references/workshop.md). Read the current model, its definitions, and any scenarios. Work at stage `process-level`. Open **Process → Scenarios** and select one scenario with the participant. Establish its starting conditions and expected outcome. Ask one open question per turn and skip questions that already have confirmed answers.

## Trace the scenario

1. Identify the actor, their decision, and the information it requires. Use an imperative for each command and past tense for each event. Explore refusals, different outcomes, and cases that end without a change.
2. Check for an existing definition with the same meaning. In v2, create an occurrence for each use and record its local examples and notes. For example, adding one notebook and adding three notebooks can use the same “Item added to cart” definition in separate occurrences. Use a new card for a distinct meaning and use refinement for a more detailed path. Confirm equivalence against evidence.
3. Link the recorded occurrences in order. Separate the initiator from the decision maker and executor. For automation, record the triggering event, condition, timing, and resulting command. Review each trigger individually. Use time events for scheduled work and describe what becomes true on an external message.
4. Save the observed variant separately when its conditions or results differ. Record its local flow as occurrence connections. Compare relevant scenarios for recurring mechanisms. When evidence supports a general dependency, confirm a link between shared definitions, put any condition in its label, and check that the relevant scenario examples fit it. In a v1 workshop, use card links and keep scope in the notes. Defer aggregate design. Record requirements, scenarios, and future design topics as process evidence. Set `designStarted` only when design analysis actually begins.
5. Regenerate after each material change. Save the scenario, relevant occurrence IDs, and open question in `focus`.

## Review before finishing

Compare the scenario with **Process Model**, which shows the shared definitions participating in confirmed general process links. Use a refinement to trace a historical Big Picture example to its detailed scenario or occurrences. Keep the historical card and its recorded status. The general relationship belongs in a definition link, and the particular sequence belongs in scenario connections.

Replay the path with the participant. Review Process Model for recurring commands, operations on the same business state, and possible rule conflicts. Record the questions to bring into Design Level. Follow an occurrence into an existing Design sketch when it helps clarify a rule, then return to the exact case. Check that actors, policies, and read models are linked where they apply. Run `python3 <skill-dir>/scripts/workshop.py <model.json> --audit-process --scenario S1` for a single v2 scenario or omit `--scenario` for the whole model. Use `--impact <card-id>` to review where a shared definition is used. Park unresolved points and suggest the next scenario based on the confirmed gaps.
