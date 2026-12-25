---
name: design-level
description: "Facilitate Software Design EventStorming for a process or rule. Use to discover invariants, test consistency and aggregate boundaries, and reason about refusal, concurrent decisions, or temporary states. Produce an architecture model and rationale."
---

# Design Level

Read the [shared workshop guide](references/workshop.md). Use stage `design-level` and the bundled `scripts/workshop.py` to validate and refresh the board. Explore one business decision at a time in English by default. Keep technology, storage, and deployment choices out of the workshop.

## Start with a decision

1. Select the requested command, its trigger, and a possible outcome. Preserve links to the process. Given a rule alone, identify the action that could violate it. Ask for a concrete case if the scope is unclear.
2. Discover when the decision must be refused. Test “always”, “never”, “only one”, and “must” with concrete examples. Establish what the constraint applies to and when it must hold. Distinguish business requirements from current practice and response-time targets. Ask one question per turn.
3. Express a candidate `invariant` in business language. State its scope and evaluation point. In `note`, record the starting state, action, permitted result, and forbidden result. Identify who has authoritative evidence.

## Test the boundary

- If simultaneous requests could violate the rule, try a concrete collision. For a term deposit, ask “What should happen if the holder changes the instruction just as maturity processing begins?” If the participant only wants the main path, park this test and mark the unverified part as a hypothesis.
- Distinguish the safety rule from the decision that resolves the race. A rule forbidding both renewal and payout of the same principal for one term leaves the cutoff and precedence open. Keep those questions separate.
- Explore temporary states when they affect the model. If delay is acceptable, establish the deadline, owner, completion signal, and failure response one at a time. Capture reactions as a `policy` and identify which local rule must hold throughout. The word “must” alone does not establish atomicity.
- Seek the smallest boundary containing the behavior and knowledge needed to enforce the rule. Test identity, lifecycle, and independent changes. A noun, table, process, external system, or Bounded Context alone is insufficient evidence for an aggregate.
- When authority is split, check who guarantees the condition and how long a confirmation remains valid. Flag unresolved risk as a `hotspot`. A prior read or event alone cannot establish global consistency.

## Record the reasoning

Keep an `aggregate` proposed until its boundary is agreed. Capture identity, responsibility, minimum state, and allowed transitions in `note`. Link the command to the aggregate and the aggregate to the invariant and outcome. Confirming a rule leaves the design open for review.

Record significant choices, rejected alternatives, and consequences in a `decision` with a status and source. Give one allowed and one forbidden example for an accepted rule. Label invented examples for validation. Avoid inventing a refusal event when nothing changes. Preserve open boundary questions for the next discussion.
