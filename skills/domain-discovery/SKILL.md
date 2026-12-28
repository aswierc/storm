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
2. Follow the story from trigger to outcome. Capture past facts as `event`, goals and rules as `requirement`, local meanings as `term`, and gaps as `hotspot`. Read the existing definitions before adding cards. Ask about possible synonyms and conflicting meanings in context. Record each source and mark new v2 cards with `originStage: "domain-discovery"`.
3. Show the changes. Ask one question and wait. Probe a vague word or challenge “always” with one in-scope counterexample.
4. Read back the needs. Keep separate accounts of current practice and desired changes. Record a named scenario when a participant can describe a concrete case. Invite corrections and let the participant choose the next stage.

Use the same facts and questions when moving from Big Picture to Scenarios, Process Model, or Design. Revisit discovery when a later design exposes an unresolved meaning or business need.

## Examples

“Shoppers may collect orders in store” grants permission. “A pickup reminder was sent” records a fact. To establish whether a shopper collected the order, look for evidence of the handoff.

## Limitations

Defer commands, aggregates and implementation. Keep intentions separate from outcomes.

## Available Scripts

Use `scripts/workshop.py` with the shared runtime to validate the model and render the interview notes.

## Troubleshooting

When someone suggests a reminder, probe the need first. “What happened the last time a shopper missed their pickup window?”
