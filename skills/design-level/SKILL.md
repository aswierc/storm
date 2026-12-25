---
name: design-level
description: "Use for Design Level EventStorming. Test business invariants, races and consistency to find aggregate boundaries."
metadata:
  author: aswierc
  tags: "eventstorming, ddd, invariants, aggregates"
---

# Design Level

## Purpose

Find the smallest boundary that can enforce one business rule.

## Prerequisites

Follow the [workshop guide](references/workshop.md). Use stage `design-level` for one decision or rule.

## Instructions

1. Pick a command and outcome, or an action that could break the rule. Ask one question per turn. Start with a concrete refusal.
2. Write an `invariant` with scope, enforcement point and source of truth. In `note`, record starting state, action and one allowed and one forbidden outcome.
3. Try simultaneous requests if in scope. Separate the safety rule from who wins. Mark untested claims as proposals.
4. If delay is acceptable, identify the deadline, owner, completion signal and failure response. Capture the `policy` and what must hold throughout. Across boundaries, ask who guarantees the condition and for how long.
5. Propose an `aggregate` around the necessary behavior and state. Test identity, lifecycle and independent changes. Link command → aggregate → outcome and aggregate → invariant. Record alternatives and consequences in a `decision`.

## Examples

One term cannot both renew and pay out the same principal. Ask “What happens if the holder requests payout as renewal starts?” The cutoff remains open.

## Limitations

Rule acceptance leaves the aggregate open for review. A prior read cannot guarantee consistency. Avoid inventing refusal events or generating implementation code.

## Available Scripts

Use `scripts/workshop.py` to validate the model and render the invariant and aggregate links.

## Troubleshooting

If two owners must agree, test what each can prevent while the other is unavailable. Leave any unproven guarantee open.
