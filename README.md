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

Open `board.html` directly from disk. The board is read-only and works offline. Regenerate existing v1 workshops with the same command and refresh the browser.

- Switch between **Overview**, **Discovery**, **Big Picture**, **Process**, **Design**, and **Context** in the top navigation. Each view arranges the same model for a different workshop task and remembers its own camera.
- Drag empty space to pan, or hold **Space** and drag over a card. Scroll with two fingers to pan. Pinch or use **Ctrl/⌘ + wheel** to zoom around the pointer.
- Select a card for its full text, source, notes and incoming and outgoing connections. Select a connected ID to jump to that card. Use **Connections** to switch between selection, all and off. Use **Show in** to open the same card in another view, and **Copy link** to share its current location. For local files, recipients can append the fragment (such as `#process/card-E1`) to their own copy’s address.
- Use **Filters** by card type, status or resolved Hot Spots. Search by card ID or text. Press Enter to cycle through matches, including cards in Overview. Filters preserve card positions. Select the **Timeline** or **Backlog** result count to fit those cards on screen.
- Expand **Workshop focus** to read the next question or jump to its linked cards. Use **Focus** to emphasize the current topic and its direct connections.
- The board automatically shows less text as you zoom out. On large boards, click the map to jump to an area.

| Key | Action |
| --- | --- |
| `+` / `−` | Zoom |
| `1` / `2` / `0` | Fit board / fit selection / reset view |
| `/` | Search |
| `Enter` / `Shift + Enter` | Next / previous search result |
| `F` | Toggle Focus |
| `Esc` | Clear selection |

Swimlanes share a timeline based on explicit steps. The layout places directly linked cards near one another within the same step and lane where space permits. In Overview, cards without a step stay in grouped **Backlog** space. Big Picture places explicitly linked cards near timeline anchors and marks these cards with dashed borders. Discovery uses thematic frames and Context maps explicit links between bounded contexts. View preferences can be restored after refresh when the browser permits storage for local files.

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

## Process Level

Generate the [fictional transaction assignment example](examples/transaction-assignment.json) in a workshop folder using `skills/process-level/scripts/workshop.py`. Open the generated `board.html` at `#process`. Follow the flow from the information and employee's decision to the assignment, its possible outcomes, and the policy that refreshes suggestions.

Process maps connected fragments left to right from the model's directed links. Steps and named lanes help organize the result. Shared actors, policies, and other cards appear once with all recorded connections available. Partial flows stay on the canvas. Use **Backlog** for disconnected material. Resolved Hot Spots are hidden by default. Change the filter, search for a card, or follow its link from the inspector to review it.

Use **Flow** to see process links, **Selection** for links around a selected card, **All** for every recorded link between visible cards, and **Off** to hide arrows. Legacy links can omit `relation`. The board derives flow categories from specific pairs of card types, such as actor → command and event → policy. Untyped event → event links show a neutral directed reference, and `precedes` denotes chronology alone. Explicit `relation` values describe the model author's intent. Labels remain descriptive text.

Run `python3 skills/process-level/scripts/workshop.py <model.json> --audit-process` for an advisory review. It reports structural gaps, disconnected fragments sharing a lane, possible missing policy triggers among outcomes of the same command, and flow paths that run against numbered steps. The facilitator checks the business meaning of each warning and reviews whether confirmed triggers recur in other scenarios.

## Design Level

Generate the [fictional card settlement example](examples/card-settlement.json) in a workshop folder using `skills/design-level/scripts/workshop.py`. Open the generated `board.html` at `#design`.

Design arranges command inputs, business rules and invariants, aggregate cards, and output events from left to right. A command and outcome share a row when a directional link connects them. Storm uses the card types and endpoints of recorded links and displays their labels as written. For example, command → aggregate places an input, aggregate → event places an output, and event → policy → command can place a policy between aggregates. A requirement linked from a command or aggregate can appear as a business rule.

Before aggregates are known, Design groups commands with their linked rules and outcomes. Shared cards appear once. Expand **Unassigned** from the navigation controls to inspect material without a clear placement. Aggregate frames show responsibility boundaries. Use **Context** for bounded contexts.

## Develop

Edit the shared board files in `skills/big-picture/` and synchronize the other standalone skills before testing.

```sh
python3 tools/sync_board.py
python3 -B -m unittest discover -s tests -v
```

To exercise the generated board in a browser, make Playwright and its Chromium
browser available in your development environment, then run
`node tests/board_browser.cjs`. Set `STORM_TEST_BROWSER` to use an existing
Chromium executable. The check opens a temporary workshop offline.
