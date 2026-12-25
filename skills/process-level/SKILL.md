---
name: process-level
description: "Use for Process Level EventStorming to trace one event to its command, actor or policy."
metadata:
  author: aswierc
  tags: "eventstorming, commands, policies"
---

# Process Level

## Purpose

Trace a single outcome back to the intent, decision maker and information they relied on.

## Prerequisites

Follow the [workshop guide](references/workshop.md). Use stage `process-level`. Choose one event or a slice of the timeline.

## Instructions

1. Show the selected event by ID and wording. Otherwise take the first unexplored event in scope or ask for one. Preserve existing links.
2. Ask one question at a time and wait. Start with the immediate trigger. In practice mode, let the participant name the command and role first.
3. Link only supported steps. An `actor` requests a `command` (imperative). It may yield an `event` (past tense), be refused or change nothing. Separate authority from execution.
4. For automation, link the triggering event to a `policy` and the policy to its command. Establish the condition and any deadline. Add a `read-model` only for information used in that decision.
5. For an `external` source, separate the outside fact, delivery and local effect. Ask what becomes true on receipt.
6. Replay the fragment. Save path, ID and open issue in `focus`. Move on only once understood or parked.

## Examples

Holder → Change payout account → Payout account changed. Policy — when the account changes, if a payout is pending, request a review.

## Limitations

Never invent a human for a timer or a command for a passive observation. Defer aggregate design.

## Available Scripts

Use `scripts/workshop.py` to validate the model and render the decision flow.

## Troubleshooting

“Rate published” describes an outside fact. Ask what, if anything, the recipient must do next.
