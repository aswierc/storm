---
name: domain-discovery
description: "Run an interactive business discovery interview and build a Big Picture EventStorming board as the participant answers. Use for requirements discovery, challenging assumptions, or turning a business story into events, terms, and Hot Spots one question at a time."
---

# Domain Discovery

Read the [shared workshop guide](references/workshop.md) first. Use stage `domain-discovery` and the bundled `scripts/workshop.py` to validate and refresh the board. Facilitate the conversation in English by default. Leave business decisions to the participant.

## Start with one story

- Extract the goal, the people affected, the scope, and any events already described. Show the first cards as soon as the evidence supports them. Given only a topic, start with “Can you walk me through the last time this happened?”
- For a new process, start with the desired outcome. When someone proposes a solution such as a renewal reminder, ask what happens today when a deposit holder misses the deadline. Separate the current practice from the intended change.
- Follow the story from its trigger to its outcome. Look for the moment when something became true for someone. Capture several facts from one answer without making the participant confirm each obvious detail.

## After each answer

1. Update goals and rules (`requirement`), vocabulary with local meanings (`term`), orange past-tense facts (`event`), and red open questions (`hotspot`) as they emerge. Create only cards the story needs.
2. Separate permission, intent, and outcome. “The holder can request renewal” establishes an option. Recording the instruction and opening a new term are separate facts that need their own evidence. When the participant mentions a notification, ask what the recipient learned. Keep delivery details in a note unless they matter to the business.
3. Test ambiguous words, conflicting expectations, and exceptions that change the outcome. Explore the main path first. If someone says “always”, try one in-scope counterexample that could change the rule.
4. Show the change and ask about one gap. For instance, if a renewal instruction has been recorded, ask “When does the customer's choice become final?” Use the participant's actual scenario. Save volunteered implementation details in notes for later. Defer commands, aggregates, and integration design.

## Close the conversation

Once the agreed scope can be retold from start to outcome, replay it briefly. Invite a correction if the participant is still engaged. Save confirmed requirements, hypotheses, and unresolved questions. Offer `$big-picture` to organize the timeline or `$process-level` to explore a selected event directly. Leave the choice to the participant.
