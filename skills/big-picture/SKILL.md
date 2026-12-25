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

1. Reuse events and Hot Spots. If empty, ask for one meaningful event. Accept facts in any order. Split distinct outcomes and check apparent synonyms before merging.
2. Trace one case. Assign known `step` values, sharing a step for concurrent events. Leave uncertain order unset. Use `lane` for alternative paths.
3. Link a Hot Spot to each gap, conflict or pain point. Ask one question about the most important gap, then wait.
4. Flag possible pivotal events in `note` when goals, ownership or language shift. Explore what changes.
5. Replay forward, then work backward from one outcome. Agree on a slice and save the lane and event IDs in `focus`.

## Examples

After “Deposit matured”, the timeline forks into “New term opened” and “Principal paid out”. Ask “What happened just before the paths diverged?”

## Limitations

Keep existing commands and aggregates off this view. A handoff alone cannot establish a context boundary.

## Available Scripts

Use `scripts/workshop.py` to validate the model and render the timeline.

## Troubleshooting

If witnesses disagree on timing, omit `step` and record both accounts in one Hot Spot.
