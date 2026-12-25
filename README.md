# Storm

A customer chooses to renew a term deposit, then requests a payout as renewal begins. **Which instruction wins?**

Storm is a set of five EventStorming skills for AI agents. Your agent asks one question at a time and updates a shared board with events, decisions and open questions.

## Where to start

Each skill works independently. Install its whole folder, including scripts and references.

- [`$domain-discovery`](skills/domain-discovery/SKILL.md) — Start here if you have a business story.
- [`$big-picture`](skills/big-picture/SKILL.md) — Put events in order and spot gaps.
- [`$process-level`](skills/process-level/SKILL.md) — Trace an event back to the action and actor behind it.
- [`$design-level`](skills/design-level/SKILL.md) — Test business rules and aggregate boundaries.
- [`$context-mapping`](skills/context-mapping/SKILL.md) — Find where terms change meaning and who owns each decision.

## Try the [fictional term deposit workshop](examples/term-deposit.json)

From the repository root, use Python 3.9+ and a fresh workshop folder.

```sh
mkdir -p architecture/term-deposit
cp -n examples/term-deposit.json architecture/term-deposit/model.json
python3 skills/domain-discovery/scripts/workshop.py architecture/term-deposit/model.json --check
python3 skills/domain-discovery/scripts/workshop.py architecture/term-deposit/model.json
```

Open `architecture/term-deposit/board.html` and find **H1**. Try this in a new session.

> $design-level Resume architecture/term-deposit/model.json at H1. Help me determine when the customer's choice becomes final.
