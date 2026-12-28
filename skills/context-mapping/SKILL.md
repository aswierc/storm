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

1. Pick one handoff or disputed term. Ask one question at a time. Test meanings, rules and lifecycles on both sides with the same case.
2. Propose each `context` from evidence. Note responsibilities and limits of authority. Keep distinct definitions when the same name has different meanings in two contexts. In v2, set `contextId` where the definition's owning context is established. Keep unknown outside models `external`.
3. For one exchange, find who defines its meaning, who must adapt and who translates. Link upstream → downstream with the subject and influence. Describe mutual influence explicitly. If unclear, link a Hot Spot to both sides.
4. Link a `decision` to both contexts. Capture the fact, owner, effective time, guarantees and impact of missing confirmation. Name collaboration patterns only with evidence.
5. Replay the relationship from each side. Open the scenarios that cross a context boundary and inspect their local connections. Capture who translated the meaning, which guarantees apply, and where the translation fails. Distinguish current dependencies from proposed boundaries.

Move between **Process Model**, scenario occurrences, and Design evidence to test the context boundary against recurring behavior, concrete examples, and consistency rules. Revisit earlier views when a boundary changes the meaning or responsibility of a shared definition.

## Examples

Customer Notifications asks Order Fulfillment whether an order is ready for pickup. If Fulfillment defines “ready for pickup” and Notifications must adapt, draw Order Fulfillment → Customer Notifications, even though the query travels the other way.

## Limitations

Call direction cannot prove model ownership. A team, API or deployment alone cannot establish a context.

## Available Scripts

Use `scripts/workshop.py` with the shared runtime to validate the model and render the context map.

## Troubleshooting

If both teams claim ownership, ask whose definition prevailed the last time they disagreed. Keep the direction open until then.
