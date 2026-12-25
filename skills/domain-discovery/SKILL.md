---
name: domain-discovery
description: "Use for business requirements interviews. Discover domain events, terms and Hot Spots one question at a time."
metadata:
  author: aswierc
  tags: "eventstorming, requirements, discovery"
---

# Domain Discovery

## Purpose

Discover the problem behind a proposed solution. Let the participant supply the requirements.

## Prerequisites

Follow the [workshop guide](references/workshop.md). Use stage `domain-discovery`. Begin with a business problem or an interview fragment.

## Instructions

1. Identify who is affected and why. For a topic alone, ask “Can you walk me through the last time this happened?” For a new service, start with the desired outcome.
2. Follow the story from trigger to outcome. After each answer, add past facts as `event`, goals and rules as `requirement`, local meanings as `term`, and gaps as `hotspot`.
3. Show the changes. Ask one question and wait. Probe a vague word or challenge “always” with one in-scope counterexample.
4. Read back the needs, separating current practice from desired changes. Invite corrections. Let the participant choose the next stage.

## Examples

“Holders may renew” grants permission. “A reminder was sent” records a fact. Neither proves the holder chose renewal.

## Limitations

Defer commands, aggregates and implementation. Keep intentions separate from outcomes.

## Available Scripts

Use `scripts/workshop.py` to validate the model and render the interview notes.

## Troubleshooting

When someone suggests a reminder, probe the need first. “What happened the last time a holder missed the deadline?”
