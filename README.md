# Storm

Five EventStorming skills for AI-assisted workshops. Keep a shared model of business definitions, then explore concrete scenarios, decisions, and context boundaries from the same workshop.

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
| [Domain Discovery](skills/domain-discovery/SKILL.md) | Interview me about the term deposit renewal process. |
| [Big Picture](skills/big-picture/SKILL.md) | Map renewal and payout on the timeline. |
| [Process Level](skills/process-level/SKILL.md) | Trace a partial payment and compare its outcome with a full payment. |
| [Design Level](skills/design-level/SKILL.md) | Explore the rules and consistency required for both outcomes. |
| [Context Mapping](skills/context-mapping/SKILL.md) | Who defines what “settled” means in each part of the business? |

A card carries a shared definition. Each occurrence of that card has its own example and local connections within a scenario. Use a refinement to link a broad outcome to a detailed path. See the [model reference](docs/model.md) for all fields and validation rules. Existing v1 models remain supported.

Copy the [fictional payment settlement model](examples/payment-settlement.json) to a fresh workshop folder and generate its board.

```sh
mkdir -p architecture/payment-settlement
cp -n examples/payment-settlement.json architecture/payment-settlement/model.json
python3 storm/workshop.py architecture/payment-settlement/model.json
```

The same command is available through each installed skill's `scripts/workshop.py`. Open the generated `board.html` directly from disk. All controls run offline.

## Explore the board

Use the stage tabs to switch among **Overview**, **Discovery**, **Big Picture**, **Process**, **Design**, and **Context**. Each view has its own camera. Big Picture preserves the discovery timeline, including historical examples and their refinements. Design groups commands, outcomes, and invariants around aggregate boundaries. Context groups definitions by their established context.

In **Process**, choose a perspective.

- **All processes** places each scenario in its own frame. Open a frame to isolate its geometry and read the preconditions and outcome.
- **Scenario** shows the recorded occurrences and local connections in one case. A repeated action shares its card definition and has a distinct position and example.
- **Process Model** in v2 workshops with scenarios shows each definition participating in confirmed general process relationships once. Explore **Used in** to find concrete examples, and use the audit to review incomplete definitions. See the [projection rules](docs/model.md#process-model-projection).

Select a card to inspect its definition, examples, dependencies, and refinements. Use **Show in** to switch views and **Copy link** to share a precise context. A recipient with a copy of the same board can append the fragment, such as `#process/scenario-S1/occurrence-O104`. Use search, filters, and the minimap to explore large boards. **Workshop focus** resumes the current topic. Regenerate and refresh to see changes to the model.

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
python3 storm/workshop.py architecture/payment-settlement/model.json --check
python3 storm/workshop.py architecture/payment-settlement/model.json --audit-process --scenario S1
python3 storm/workshop.py architecture/payment-settlement/model.json --impact E8
python3 storm/workshop.py architecture/payment-settlement/model.json --compare architecture/payment-settlement/previous.json
python3 storm/workshop.py architecture/term-deposit/model.json --migration-preview
python3 storm/workshop.py architecture/term-deposit/model.json --migrate-v2 --output architecture/term-deposit/model-v2.json
```

The audit reports missing steps in the recorded process and chronology conflicts within each scope. Impact shows the recorded paths through definitions, scenarios, and refinements. Comparison highlights scenarios to review when a saved model changes. The migration preview proposes candidates to inspect. Migration writes a separate v2 file and preserves known facts and identifiers.

## Develop

`storm/` contains the data model, validation, CLI, and analysis. `board/` is the optional HTML renderer. It projects the same model into views before applying layout. Each skill ships its workshop instructions and a launcher for that shared runtime.

```sh
python3 tools/sync_board.py
python3 tools/sync_board.py --check
python3 -B -m unittest discover -s tests -v
node tests/board_browser.cjs
```

The browser tests require Playwright and Chromium in the development environment. Set `STORM_TEST_BROWSER` to use an existing executable. The tests open temporary workshop boards offline.
