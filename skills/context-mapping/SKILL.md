---
name: context-mapping
description: "Use for DDD Context Mapping. Find Bounded Contexts, conflicting terms, decision owners and upstream dependencies."
metadata:
  author: aswierc
  tags: "ddd, bounded-contexts, context-mapping"
---

# Context Mapping

## Purpose

Map where business meanings change and who must adapt.

## Prerequisites

Follow the [workshop guide](references/workshop.md). Use stage `context-mapping`. Find two areas that share a word or exchange a fact.

## Instructions

1. Inspect Process Model, scenario occurrences, and Design evidence. Pick one handoff, disputed term, change in lifecycle, or change in who decides or enforces a rule. Ask one open question per turn.
2. Test the same case on both sides. Propose a `context` card when the evidence supports a distinct model. Treat teams, APIs, and deployments as clues. Verify the boundary with a concrete change in meaning or responsibility. Record what the context owns and where that authority ends. In v2, assign `contextId` when ownership is established. Keep distinct `term` cards for different meanings of the same word. Represent an outside system as `external` while its model remains unknown.
3. For each handoff, establish who defines the fact, who adapts when it changes, and who translates it. Record the agreed direction of influence with a context-to-context link. Record a specific exchange in the scenario's occurrence connections. Describe mutual influence explicitly. If both sides claim ownership, ask whose definition prevailed when they last disagreed. Record unresolved ownership in an open Hot Spot linked to the relevant contexts.
4. Link a `decision` to the affected contexts. Capture the fact, owner, effective time, guarantees, and outcome if confirmation is delayed or absent. Use a collaboration pattern only when there is evidence of how the contexts work together.
5. Replay a normal case and a variant, such as a late confirmation, refused permission, or withdrawn approval. Inspect the exact occurrences across the boundary and verify each side's interpretation. Return to Process or Design when the evidence changes a meaning or responsibility.
6. Review **Context → Map** for exchanges and **Context → Cards** for definitions. Preserve proposals and disputes alongside confirmed decisions. Update the model and regenerate the board after each agreed change.

## Evidence for collaboration patterns

- **Customer–Supplier** applies when the upstream context takes the downstream context's requirements into its planning.
- **Partnership** applies when both sides coordinate changes and depend on each other succeeding.
- **Published Language** requires a documented shared vocabulary and format that the participants use to exchange information.
- **Open Host Service** provides a defined integration protocol to multiple consumers.
- **Anti-Corruption Layer** translates upstream concepts into the downstream model and shields its rules from upstream changes.
- **Separate Ways** applies when the participants deliberately choose independent solutions without integration.

## Example

Ticketing issues admission after Seat Inventory confirms a reservation. Ask what should happen when a confirmation arrives at the hold deadline. Test the answer with both models and record a Hot Spot if the deciding timestamp remains unresolved.

## Review

Use `scripts/workshop.py <model.json> --audit-context` to review unclear responsibilities, local meanings, handoffs, and open Hot Spots. Resolve findings with workshop evidence. Use `--impact <card-id>` to inspect dependents before changing a shared definition. Use the workshop guide to validate and regenerate the board.
