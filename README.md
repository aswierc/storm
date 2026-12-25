# Storm

EventStorming skills for AI agents. One question at a time.

Storm helps you explore a business process, capture what people agree on and flag what still needs an answer. Each skill works on the same board. You choose when to change the level of detail.

## Start a workshop

Use the skill folders under [skills](skills/) with an agent that supports `SKILL.md`. Keep each folder intact so the agent can read its references and run the board generator. The instructions and board labels are in Polish. The facilitator follows the language of the conversation.

Try this in a project folder where the agent can write files.

> $domain-discovery Prowadzę pracownię ceramiczną. Ludzie zgłaszają się na zajęcia, a prowadzący potwierdza miejsca. Pomóż mi odkryć, co dzieje się po drodze.

Continue with the same model whenever you want to explore one event in detail.

> $process-level Weźmy potwierdzenie miejsca. Przejdźmy przez ten fragment po jednej karteczce.

## Pick a skill

| Skill | Question it helps answer |
| --- | --- |
| [`$domain-discovery`](skills/domain-discovery/SKILL.md) | What happened, what matters and what remains unclear? |
| [`$big-picture`](skills/big-picture/SKILL.md) | Which events follow each other, overlap or split into separate paths? |
| [`$process-level`](skills/process-level/SKILL.md) | Who made a decision, what informed it and what followed? |
| [`$design-level`](skills/design-level/SKILL.md) | Which rules must hold, and what boundary can protect them? |
| [`$context-mapping`](skills/context-mapping/SKILL.md) | Where do meanings and decision ownership change? |

## Keep the workshop

The facilitator updates `architecture/<topic>/model.json` as you answer. It records card IDs, relationships, open questions and the next point to explore. Bring that file to a new session if your project folder is unavailable.

Each skill includes the same offline renderer. With Python 3.9 or later and its standard library, you can reproduce the views from the repository root.

```sh
python3 skills/domain-discovery/scripts/workshop.py architecture/ceramika/model.json --check
python3 skills/domain-discovery/scripts/workshop.py architecture/ceramika/model.json
```

Open `board.html` beside the model to filter the cards. Refresh after a change. The companion `model.md` includes the decisions, links and a Mermaid graph. Both views are generated from the JSON file. Keep manual notes separately.

Workshop outputs may contain sensitive information. The default ignore rules exclude them from this repository. Check the rules in any project where you run the skills.
