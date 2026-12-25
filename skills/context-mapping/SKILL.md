---
name: context-mapping
description: "Run a DDD Context Mapping workshop. Use to explore Bounded Contexts, conflicting meanings, decision ownership, upstream and downstream relationships, and the business meaning of integration contracts. Start from any stage or a standalone case."
---

# Context Mapping

Read the [shared workshop guide](references/workshop.md). Use stage `context-mapping` and the bundled `scripts/workshop.py` to validate and refresh the board. Start with one boundary, change of vocabulary, or pair of areas. Ask one question at a time in English by default. No previous design workshop is required.

## Explore meaning and authority

1. Look for pivotal events, different definitions, separate lifecycles, and conflicting rules. Find where decision authority changes. Ask about the most important ambiguity, e.g. “Who decides when a deposit can be described as renewed?”
2. Test the proposed boundary against one case. Check whether a shared word has the same meaning on both sides, which changes are independent, and who sets the rules. Where meanings differ, create separate `term` cards with local definitions and link each to its context.
3. For each `context`, capture responsibilities, vocabulary, who makes decisions, and known limits of authority in `note`. Support the proposal with process evidence. Avoid inferring a context from a team, directory, deployment, application, subdomain, or aggregate alone. Keep an outside system as `external` while its model remains unknown.

## Explore a relationship

- Pick one exchange. Ask who can change the meaning of the contract, then establish who must adapt. Skip known answers. Separate influence on the model from the direction of a call or message.
- For example, Customer Notifications may ask Deposit Servicing whether a new term has opened. If Deposit Servicing defines that fact and Customer Notifications must adapt, the model dependency runs from Deposit Servicing to Customer Notifications. Verify both conditions before drawing the arrow.
- Link upstream to downstream and name the subject and influence in `label`. Describe a mutual relationship explicitly. Where direction is uncertain, connect a Hot Spot to both sides and leave it open.
- Establish who translates terms, negotiates changes, and bears the consequences of mismatches. Use patterns such as Anti-Corruption Layer, Conformist, Customer/Supplier, Partnership, or Published Language only with supporting evidence. An API alone proves none of them. Separate current collaboration from any proposed change.
- Record the agreed semantics in a `decision` linked to both sides. Include the fact exchanged, when it takes effect, who owns it, and any known consequences of missing confirmation. When a rule crosses a boundary, check who can guarantee it and when. Keep unresolved requirements as Hot Spots.
- Read one relationship back from both perspectives. Show the map, distinguishing established dependencies from proposed boundaries. Keep deployment decisions outside this workshop.
