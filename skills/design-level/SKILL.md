---
name: design-level
description: "Use for Design Level EventStorming. Discover business rules and test consistency and races before proposing aggregate responsibilities."
metadata:
  author: aswierc
  tags: "eventstorming, ddd, invariants, aggregates"
---

# Design Level

Follow the [workshop guide](references/workshop.md) and work at stage `design-level`. Read the existing `model.json` before asking a question. Reuse confirmed Big Picture and Process Level facts, IDs, and links. Ask one open question per turn and skip questions that already have confirmed answers. After each material decision, save the model, regenerate the board with [workshop.py](scripts/workshop.py), and link the relevant cards in Focus.

## From decisions to boundaries

1. Open **Process → Process Model** and identify commands that might change the same business state. Choose a command or group, keep their definition IDs, and use **View in Design Level**. When design analysis begins, record `designStarted: true` on the selected v2 commands. Use `--impact <card-id>` or **Used in scenarios** to examine the relevant occurrences, including repeated uses within the same scenario. Compare the conditions and outcomes across variants. Ask for a concrete case where the command must be refused. Capture what distinguishes acceptance from refusal and what the business expects to happen in either case. Leave uncertain outcomes open, including whether a refusal produces an event.
2. Record a command-specific check as a `requirement` linked from its command. Record a condition that must hold across changes as an `invariant`. For a v2 rule, question, or decision analyzed as part of the design, mark its definition link with `design: true`. Keep the discovery stage of any reused card. Capture scope, authoritative data, and the point at which the condition must be enforced. Use a local connection to record a requirement that applies within a particular variant. Use the note to keep one allowed example and one forbidden example.
3. Check consistency and concurrency, including corrections and retries where they matter. Try two simultaneous requests that both seem valid against the same starting state. Ask what must hold after both requests finish. If delayed coordination is acceptable, identify the owner, deadline, completion signal, and failure response. A prior read alone cannot guarantee consistency. When two owners must agree, test what each can prevent while the other is unavailable.
4. Group the rules and state that need a shared consistency boundary. Propose the smallest aggregate that can enforce them, and test it against several commands, including independent changes. Verify the same identities, lifecycle, responsibilities, and invariants against multiple scenarios. Give the boundary a business name after this comparison. Keep the proposal status until there is evidence.
5. Link commands to their aggregate, the aggregate to its events and invariants, and a command to its specific outcome where the workshop has verified that relationship. In v2, use `handled-by` on a definition link from a command to an aggregate when recording responsibility. Use shared event definitions in the design. Keep specific executions and values as scenario occurrences. When a historical Big Picture event is an example of a shared event, record the corresponding child occurrence as `exampleOccurrenceId` in the refinement and confirm the mapping with the participant. Keep competing proposals and their statuses visible until the participant resolves them. Record cross-boundary communication with links such as event → policy → command. Document alternatives, consequences, and unresolved trade-offs as decisions or Hot Spots. Keep links directional and evidence-based. Set `designReviewed: true` on a v2 command only after the participant explicitly accepts its design. Keep supporting decisions and open questions, and revisit the review when the design changes. Return through **Process Model** or **Used in scenarios** to validate any affected shared behavior and examples.

## When inspecting an existing system

Trace how the code handles the command today and record the implemented behavior as AS-IS with a source. Identify the existing responsibilities and enforcement points. Capture TO-BE requirements in separate scenarios or a separate model, then compare designs and record conflicts. A code path establishes current behavior. A proposed guarantee needs its own evidence.

Before closing Design Level, check **Design coverage** in Process Model and run `python3 <skill-dir>/scripts/workshop.py <model.json> --audit-design`. Review missing evidence, unclear refinements, open design questions and any review that warrants follow-up with the participant. Keep the workshop focused on domain modeling. Defer implementation code. The Design board can group commands, checks, and outcomes before any aggregate is defined. The layout uses recorded links. Keep candidate boundaries open until the participants have established which rules must hold together.

## Example

An order can go to store pickup or be shipped. Test a request to switch to shipping just as the store releases the order for pickup. Record the shared condition and its enforcement point before deciding which aggregate should own the behavior.
