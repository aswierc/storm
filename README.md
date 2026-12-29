# Storm

**Storm turns your AI agent into an EventStorming facilitator.**

Discover your business domain through guided conversations, explore real-world scenarios, and design aggregate boundaries and bounded contexts.

Storm maintains a shared domain model and automatically generates an interactive offline whiteboard and Markdown documentation as your workshop evolves.

**You bring the domain knowledge. Your agent facilitates. Storm organizes the board.**

![Storm EventStorming board showing a fictional shopping cart process with coupons and order confirmation](docs/images/storm-board.png)

Explore [workshop examples](examples/README.md) with JSON models and ready-to-open boards for retail, theater and media.

## Install

Storm requires Python 3.9 or later and uses the standard library. Run the installer from a checkout.

```sh
python3 tools/install_skills.py --dest ~/.codex/skills
```

Name individual skills at the end of the command to install a subset. Add `--prefix aswierc-storm-` to use names such as `$aswierc-storm-process-level`. The installer puts one shared runtime in the target directory under `.storm-runtime`. Add `--no-board` to skip installing the HTML renderer.

For an existing installation, use the same destination and prefix. The installer preserves unrelated files and reports conflicts with local edits. To upgrade v1 folders copied before this installer, move those folders to a backup location outside the skills directory or choose a fresh destination.

Skills installed separately, including with `npx skills add aswierc/storm`, can use the runtime in a separate checkout. Set `STORM_HOME` to the absolute path of that checkout before running their `scripts/workshop.py` launcher. The model format remains available to other renderers. Use `--no-board` on the workshop command to generate just Markdown.

## Run a workshop

Start at any stage. Reuse the same `model.json` when switching skills.

| Skill | Example request |
| --- | --- |
| [Domain Discovery](skills/domain-discovery/SKILL.md) | Interview me about how shoppers build a cart and check out. |
| [Big Picture](skills/big-picture/SKILL.md) | Map the events from adding the first item to receiving an order confirmation. |
| [Process Level](skills/process-level/SKILL.md) | Trace checkout with a valid coupon and compare it with an expired coupon. |
| [Design Level](skills/design-level/SKILL.md) | Explore when a discount is valid and which price an order records. |
| [Context Mapping](skills/context-mapping/SKILL.md) | Who owns the cart, the placed order, and the delivery status? |

A card carries a shared definition. Each occurrence of that card has its own example and local connections within a scenario. Use a refinement to link a broad outcome to a detailed path. See the [model reference](docs/model.md) for all fields and validation rules. Existing v1 models remain supported.

Copy the [fictional shopping cart model](examples/shopping-cart.json) to a fresh workshop folder and generate its board.

```sh
mkdir -p architecture/shopping-cart
cp -n examples/shopping-cart.json architecture/shopping-cart/model.json
python3 storm/workshop.py architecture/shopping-cart/model.json
```

The same command is available through each installed skill's `scripts/workshop.py`. Open the generated `board.html` directly from disk. Select **Process → Process Model** to see the view in the screenshot. All controls run offline.

## Explore the board

Use the stage tabs to switch among **Overview**, **Discovery**, **Big Picture**, **Process**, **Design**, and **Context**. Each view has its own camera. Big Picture preserves the discovery timeline, including historical examples and their refinements. Design groups commands, outcomes, and invariants around aggregate boundaries. Context maps responsibilities and exchanges between bounded contexts.

In v2 workshops with scenarios, **Process** has two perspectives.

- **Scenarios** shows all scenarios or one case. Each occurrence has its own local connections and example, including repeated uses of the same definition.
- **Process Model** shows each definition participating in confirmed general process relationships once. See the [projection rules](docs/model.md#process-model-projection).

On first entry, Process opens **Scenarios** during Domain Discovery, Big Picture, or Process Level. During Design Level or Context Mapping, it opens **Process Model**. An explicit link takes priority, and each perspective restores its own camera and filters.

Open a command in Process to inspect its **Design** evidence, then use **View in Design Level** to see it alongside related aggregate proposals, rules, and open questions. In Design, use **View in Process Model** or **Used in scenarios** to revisit shared behavior or a specific occurrence. Enable **Design coverage** in Process Model to find commands by review status or open questions. Business knowledge remains visible before design exploration begins. **In progress** requires recorded design evidence or an explicit start. **Reviewed** requires explicit workshop acceptance. Open design questions are counted independently.

A confirmed `exampleOccurrenceId` can move a historical example out of the Design canvas and into the shared event's business examples. A historical card that still has an independent role remains in Design. All original links and Big Picture cards remain available.

Use **Show in** to switch views and **Copy link** to share a precise context. A recipient with a copy of the same board can append a fragment such as `#process/model/card-C1` or `#process/scenario-S1/occurrence-O104`. Use search, filters, and the minimap to explore large boards. **Workshop focus** resumes the current topic. Regenerate and refresh to see changes to the model.

**Context → Map** shows bounded contexts and their recorded relationships. Select a context to inspect its responsibilities and definitions. Select an arrow to review decisions, questions, and evidence from scenarios. Choose a scenario to highlight the handoffs it uses, and follow an occurrence link to trace the exchange in Process. **Context → Cards** groups the detailed definitions. Try the [Podcast release example](examples/podcast-release.html#context) and compare release with and without promotion.

Open **Legend** in the lower left and hover or focus a card type to highlight its cards. The board remembers whether the legend is open.

| Key or gesture | Action |
| --- | --- |
| Drag, Space + drag, or two-finger scroll | Pan |
| Pinch, Ctrl/⌘ + wheel, or `+` / `−` | Zoom |
| `1` / `2` / `0` | Fit board / fit selection / reset view |
| `/` | Search |
| `Enter` / `Shift + Enter` | Next / previous search result |
| `F` / `Esc` | Toggle Focus / clear selection |

## Audit, impact, and migration

From the repository root, run one of these commands with your workshop model.

```sh
python3 storm/workshop.py architecture/shopping-cart/model.json --check
python3 storm/workshop.py architecture/shopping-cart/model.json --audit-process --scenario S1
python3 storm/workshop.py architecture/shopping-cart/model.json --audit-design
python3 storm/workshop.py examples/podcast-release.json --audit-context
python3 storm/workshop.py architecture/shopping-cart/model.json --impact E4
python3 storm/workshop.py architecture/shopping-cart/model.json --compare architecture/shopping-cart/previous.json
```

To try migration, copy the [v1 order pickup example](examples/order-pickup.json) to a workshop folder.

```sh
mkdir -p architecture/order-pickup
cp -n examples/order-pickup.json architecture/order-pickup/model.json
python3 storm/workshop.py architecture/order-pickup/model.json --migration-preview
python3 storm/workshop.py architecture/order-pickup/model.json --migrate-v2 --output architecture/order-pickup/model-v2.json
```

The process audit reports missing steps and chronology conflicts within each scope. The Design audit suggests checks for example mappings, open questions, ambiguous aggregate responsibilities, and reviews. Add `--previous path/to/model.json` to a Design audit to look for changed evidence on reviewed commands. The Context audit flags potential gaps in responsibilities and handoffs, competing local meanings, and open questions. Impact shows the recorded paths through definitions, scenarios, and refinements. Comparison highlights scenarios to review when a saved model changes. The migration preview proposes candidates to inspect. Migration writes a separate v2 file and preserves known facts and identifiers.

## Develop

`storm/` contains the data model, validation, CLI, and analysis. `board/` is the optional HTML renderer. It projects the same model into views before applying layout. Each skill ships its workshop instructions and a launcher for that shared runtime.

```sh
python3 tools/sync_board.py
python3 tools/sync_board.py --check
python3 -B -m unittest discover -s tests -v
node tests/board_browser.cjs
```

The browser tests require Playwright and Chromium in the development environment. Set `STORM_TEST_BROWSER` to use an existing executable. The tests open temporary workshop boards offline.
