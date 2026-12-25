---
name: big-picture
description: "Facilitate Big Picture EventStorming. Use to arrange domain events on a timeline, reveal missing steps, explore parallel or alternative paths, locate pivotal events and Hot Spots, or choose a slice for a closer look. Accept existing cards, notes, or a new story."
---

# Big Picture

Read the [shared workshop guide](references/workshop.md). Use stage `big-picture` and the bundled `scripts/workshop.py` to validate and refresh the board. Keep the story understandable to a business participant. Ask one question per turn in English by default.

1. Read existing events and Hot Spots. When working from notes, distinguish stated facts from hypotheses. On an empty board, ask for one significant event. Accept events in any order.
2. Trace one current or intended case from its starting point to the result. Split a card when it describes several independently meaningful facts. Check whether two teams mean the same moment before merging apparent synonyms. Preserve IDs and references.
3. Assign `step` where the order is known. Allow concurrent events to share a step. Use `lane` for alternatives or different perspectives. Leave uncertain events unplaced. Label tentative links as proposals. Keep alternatives separate and distinguish sequence from causation.
4. Pick the most consequential gap. In a term deposit workshop, ask “What happens between recording the renewal instruction and opening the new term?” Link each conflict or pain point to its part of the story as a Hot Spot. Park exceptions outside the agreed scope. Retain any existing commands and aggregates without bringing them into this view.
5. Mark potential pivotal events in `note` where responsibility, goals, or vocabulary change. Explore the consequences. For example, reaching maturity might shift who can act on the instruction. Check the evidence before proposing a context boundary.
6. Replay the story forward, then work backward from one outcome to find missing conditions. Agree on a specific slice to explore, such as E1 through E3 in the renewal lane. Save it in `focus` and let the participant decide when to switch stages.
