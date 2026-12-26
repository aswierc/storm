# Storm

Five EventStorming skills for AI agents. Your agent asks one question at a time and updates a shared board.

## Install

Run `npx skills add aswierc/storm` in your project or copy complete [skill folders](skills/) into your agent’s skills directory. The board requires Python 3.9+.

## Usage

Start at any stage. Reuse the same `model.json` when switching skills.

- [`$domain-discovery`](skills/domain-discovery/SKILL.md) Interview me about term deposit renewals.
- [`$big-picture`](skills/big-picture/SKILL.md) Map renewal and payout as separate paths.
- [`$process-level`](skills/process-level/SKILL.md) Trace the first event back to its trigger.
- [`$design-level`](skills/design-level/SKILL.md) Test whether renewal and payout can both happen.
- [`$context-mapping`](skills/context-mapping/SKILL.md) Who defines what “renewed” means?

## Board

Swimlanes share a timeline. Cards without a step appear in **Backlog**. Try **Compact** and **Zoom → Fit** for an overview. Use **+** to expand a card.

Click an ID in **Focus** to jump to its card. For example, **H1** is a Hot Spot, a question or conflict to resolve. Expand **Legend** for colors and statuses.

- **E** Domain Event · **H** Hot Spot · **R** Requirement · **T** Term
- **A** Actor · **C** Command · **P** Policy · **V** Read Model · **X** External System
- **G** Aggregate · **I** Invariant · **B** Bounded Context · **D** Decision

## Try the [sample](examples/term-deposit.json)

From the repository root, use a fresh workshop folder.

```sh
mkdir -p architecture/term-deposit
cp -n examples/term-deposit.json architecture/term-deposit/model.json
python3 skills/domain-discovery/scripts/workshop.py architecture/term-deposit/model.json --check
python3 skills/domain-discovery/scripts/workshop.py architecture/term-deposit/model.json
```

Open `architecture/term-deposit/board.html`, click **H1** and try this prompt.

> $design-level Resume architecture/term-deposit/model.json at H1. What if the holder requests a payout as renewal begins?
