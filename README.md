# Storm

EventStorming skills for AI agents. One question at a time.

A customer chooses to renew a term deposit. A week later, just as the deposit matures, the customer asks for a payout instead. **Which instruction applies?**

Storm helps you find the person who can answer that question, record what they say, and trace the decision through a business process. The five skills share one board. Choose a starting point and switch levels when you need a different view.

## Try the term deposit example

The [fictional workshop](examples/term-deposit.json) follows a renewal from the holder's first instruction to the opening of a new term. It leaves the last-minute change unresolved so you can explore it in a fresh session.

Run these commands from the repository root with Python 3.9 or later. The renderer uses only the standard library. Copy the example once into a new workshop folder. If you already have a workshop there, choose a different folder.

```sh
mkdir -p architecture/term-deposit
cp -n examples/term-deposit.json architecture/term-deposit/model.json
python3 skills/domain-discovery/scripts/workshop.py architecture/term-deposit/model.json --check
python3 skills/domain-discovery/scripts/workshop.py architecture/term-deposit/model.json
```

Open `architecture/term-deposit/board.html` in a browser. Filter by **Open** to find H1, then switch to **Design Level** and clear the status filter. The board distinguishes three things that are easy to conflate.

| Card | What the workshop established |
| --- | --- |
| **I1 · Confirmed invariant** | For this fictional product, the same principal cannot be both renewed and paid out for one term. |
| **G1 · Proposed aggregate** | A deposit term might be the right place to enforce the rule. The team still needs to test the boundary. |
| **H1 · Open Hot Spot** | The rule leaves a question unanswered. When does the holder's choice become final? |

Use the same model with an agent that supports `SKILL.md`. Make each selected folder under [skills](skills/) available to the agent, keeping its references and scripts together. To continue the example, try this prompt.

> $design-level Resume architecture/term-deposit/model.json at H1. Help me test what happens when the holder changes the instruction just as renewal begins. Ask one question at a time.

## Start a new workshop

A short account of a real or proposed process is enough. Each skill can work independently. Discovery creates event cards and Hot Spots as the conversation unfolds, so you can move straight to a specific event when you are ready.

| Skill | Example prompt |
| --- | --- |
| [`$domain-discovery`](skills/domain-discovery/SKILL.md) | A deposit holder can choose renewal or payout. Help me uncover how the choice takes effect. |
| [`$big-picture`](skills/big-picture/SKILL.md) | Arrange the events from recording the instruction to sending the confirmation. Where are the gaps? |
| [`$process-level`](skills/process-level/SKILL.md) | Start with “Renewal instruction recorded”. Help me identify the actor, command, and information behind that decision. |
| [`$design-level`](skills/design-level/SKILL.md) | Can two competing requests lead to both renewal and payout? Help me test the invariant. |
| [`$context-mapping`](skills/context-mapping/SKILL.md) | Who defines “renewed” for Deposit Servicing and Customer Notifications? Map the dependency. |

## Keep the workshop

The facilitator updates `architecture/<topic>/model.json` as you answer. It records card IDs, sources, relationships, open questions, and where to resume. Bring this file to a new session if your project folder is unavailable.

Each skill includes the same offline renderer. Refresh `board.html` after a change. The companion `model.md` includes the decisions, links, and a Mermaid graph. Both are generated views. Keep manual notes separately.

The instructions, board labels, and generated headings are in English. The facilitator uses English by default and preserves existing domain terms. Workshop data stays in your project unless you explicitly ask to share it. The default [ignore rules](.gitignore) exclude local workshop outputs from this repository. Check the rules in any project where you run the skills.
