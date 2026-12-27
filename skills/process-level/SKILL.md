---
name: process-level
description: "Use for Process Level EventStorming to trace complete business flows, decisions, actors, and policies."
metadata:
  author: aswierc
  tags: "eventstorming, commands, policies"
---

# Process Level

Follow the [workshop guide](references/workshop.md). Read the current `model.json` and reuse confirmed Big Picture events, roles, IDs, and links. Work at stage `process-level`. Pick one business scenario and agree on its starting point and expected end state. Ask one open question per turn, then wait. Skip questions the participant has already answered.

## Trace the scenario

1. Start from an event and identify what immediately caused it. Trace the flow forward as well. Check which actions the event triggers and where each path reaches a stable outcome.
2. Name each command in the imperative and each event in the past tense. Identify who initiates the command, who decides, and who executes it. Use the same actor card for the same business role and link it to each command the role can initiate.
3. Capture the information a role or policy uses to decide as a read model. Link it to the relevant actor, command, or policy. Record accepted outcomes, important alternatives, refusals, and cases that end without a change. Use link labels or card notes for conditions.
4. For each policy, identify every confirmed triggering event, the condition, timing if relevant, and the resulting command. For scheduled work, record the time event and policy when supported. For external systems, distinguish the outside fact, delivery, and local effect.
5. Link each recorded dependency in its known direction. Use `relation` to distinguish a trigger, result, input, or known sequence from a supporting link. Keep uncertain claims proposed or disputed. Record unresolved causes and outcomes as Hot Spots. Defer aggregate design.

After each material decision, update the cards and links in the shared model. Review the impact on previously explored scenarios and add each link supported by confirmed findings. Regenerate with [workshop.py](scripts/workshop.py) and include relevant IDs and the open issue in `focus`.

## Review before finishing

Replay the scenario along its paths, including refusal and no-change cases. Run `python3 <skill-dir>/scripts/workshop.py <model.json> --audit-process` to find missing links and conflicts with recorded steps. Review warnings with the participant. Independently check whether each policy has all confirmed triggers it should apply to across scenarios. Park unresolved points and save the resume position.

For example, a deposit holder uses the current instruction to decide whether to change their payout account. If a payout is pending when the account changes, a policy can request a review.
