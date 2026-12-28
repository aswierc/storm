---
name: big-picture
description: "Use for Big Picture EventStorming. Order domain events, find gaps and pivotal moments, and select a slice to explore."
metadata:
  author: aswierc
  tags: "eventstorming, timeline, big-picture"
---

# Big Picture

## Purpose

Reconstruct the timeline, including branches and gaps in time.

## Prerequisites

Follow the [workshop guide](references/workshop.md). Use stage `big-picture`. Start with unordered events or a single outcome.

## Instructions

1. Reuse shared event definitions and Hot Spots. Accept facts in any order. Split distinct outcomes and check potential synonyms against their business meaning. Record `originStage: "big-picture"` for newly discovered v2 definitions.
2. Trace one case. Assign known `step` values and share a step for concurrent events. Leave uncertain order unset. Use `lane` for presentation. In v2, record examples and their local placement as occurrences in an explicit Big Picture scenario.
3. Link a Hot Spot to each gap, conflict or pain point. Ask one question about the most important gap, then wait.
4. Flag possible pivotal events in `note` when goals, ownership or language shift. Explore what changes.
5. Replay forward, then work backward from one outcome. Save the selected slice and its IDs in `focus`. When a scenario develops an earlier example, keep the example with its original placement and status. Use a refinement to trace it to the scenario, shared definitions, or specific occurrences. Set `bigPicture: true` on a later-stage definition when participants want it on this timeline.

Follow a refinement from the timeline into **Process → Scenarios**, then compare cases in **Process Model**. When Design work reveals an earlier missing fact, revisit this timeline and check the affected examples with the participant.

## Examples

After “Order placed”, the timeline forks into “Order prepared for pickup” and “Order shipped”. Ask “What happened just before the paths diverged?”

## Limitations

Keep existing commands and aggregates off this view. A handoff alone cannot establish a context boundary.

## Available Scripts

Use `scripts/workshop.py` with the shared runtime to validate the model and render the timeline.

## Troubleshooting

If witnesses disagree on timing, omit `step` and record both accounts in one Hot Spot.
