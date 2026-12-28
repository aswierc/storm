"""Contract checks for workshop CLI and the model-to-scenario projection."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "storm"))

CLI = ROOT / "storm/workshop.py"


def gift_box_model():
    cards = [
        {"id": "A1", "kind": "actor", "text": "Shopper"},
        {"id": "C1", "kind": "command", "text": "Add product to gift box", "step": 30, "lane": "Overview"},
        {"id": "E1", "kind": "event", "text": "Product added to gift box", "originStage": "big-picture"},
        {"id": "E2", "kind": "event", "text": "Gift box sealed"},
        {"id": "P1", "kind": "policy", "text": "Seal full gift boxes"},
        {"id": "C2", "kind": "command", "text": "Seal gift box"},
        {"id": "G1", "kind": "aggregate", "text": "Gift box"},
        {"id": "I1", "kind": "invariant", "text": "Product count stays within box capacity"},
        {"id": "B1", "kind": "context", "text": "Gift box builder"},
        {"id": "B2", "kind": "context", "text": "Gift box preview"},
        {"id": "T1", "kind": "term", "text": "Slot", "contextId": "B1"},
        {"id": "T2", "kind": "term", "text": "Slot", "contextId": "B2"},
    ]

    def edge(source, target, relation, **extra):
        return dict({"from": source, "to": target}, relation=relation, label=relation, status="confirmed") | extra

    scenarios, occurrences, connections = [], [], []
    for number in range(1, 6):
        scenario_id = f"S{number}"
        scenarios.append({"id": scenario_id, "name": f"Gift box case {number}",
                          "stage": "process-level", "status": "confirmed"})
        occurrence_ids = []
        path = ["A1", "C1", "E1"]
        if number == 2:
            path.extend(["P1", "C2", "E2"])
        if number == 3:
            path.extend(["A1", "C1", "E1"])
        for step, card_id in enumerate(path, 1):
            occurrence_id = f"O{number}{step}"
            occurrences.append({"id": occurrence_id, "cardId": card_id, "scenarioId": scenario_id,
                                "step": step, "example": {"quantity": number + step}})
            occurrence_ids.append(occurrence_id)
        relations = {
            ("A1", "C1"): "initiates", ("C1", "E1"): "produces", ("P1", "C2"): "initiates",
            ("C2", "E2"): "produces", ("E1", "P1"): "triggers", ("E1", "A1"): "precedes",
        }
        for source, target, parent, child in zip(occurrence_ids, occurrence_ids[1:], path, path[1:]):
            connections.append(edge(source, target, relations[parent, child]))
    return {"version": 2, "title": "Gift box assembly", "stage": "process-level", "focus": "E1", "next": "",
            "cards": [dict(card, status="confirmed", source="Fictional facilitator") for card in cards],
            "links": [edge("C1", "G1", "concerns"), edge("G1", "I1", "constrains", status="proposed")],
            "scenarios": scenarios, "occurrences": occurrences, "connections": connections, "refinements": []}


class ModelContractTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.path = self.directory / "model.json"

    def run_cli(self, model, *args):
        data = json.dumps(model, ensure_ascii=False).encode()
        self.path.write_bytes(data)
        run = subprocess.run([sys.executable, "-B", str(CLI), str(self.path), *map(str, args)],
                             capture_output=True, text=True)
        self.assertEqual(self.path.read_bytes(), data)
        return run

    def test_projection_reads_shared_definitions_and_keeps_repeated_uses_local(self):
        from scenario import ScenarioIndex

        model = gift_box_model()
        before = deepcopy(model)
        index = ScenarioIndex(model)
        first, _ = index.project("S1")
        third, third_edges = index.project("S3")
        commands = [card for card in third if card["cardId"] == "C1"]
        self.assertEqual([card["id"] for card in commands], ["O32", "O35"])
        self.assertEqual([card["step"] for card in commands], [2, 5])
        self.assertTrue(all("lane" not in card for card in commands))
        self.assertEqual([card["example"]["quantity"] for card in commands], [5, 8])
        self.assertEqual(first[1]["example"]["quantity"], 3)
        self.assertEqual(third_edges[0]["to"], "O32")
        self.assertEqual(third_edges[3]["to"], "O35")
        self.assertEqual(model, before)

        model["cards"][1].update(text="Add a product quantity to the gift box", status="disputed")
        model["occurrences"][1].update(example={"quantity": 1}, status="confirmed")
        renamed = ScenarioIndex(model)
        for scenario in model["scenarios"]:
            cards, _ = renamed.project(scenario["id"])
            self.assertTrue(any(card["text"] == "Add a product quantity to the gift box" for card in cards))
            self.assertTrue(all(card["status"] == "disputed" for card in cards if card["cardId"] == "C1"))
        first, _ = renamed.project("S1")
        second, _ = renamed.project("S2")
        self.assertEqual(first[1]["example"], {"quantity": 1})
        self.assertEqual(first[1]["occurrenceStatus"], "confirmed")
        self.assertEqual(second[1]["example"], {"quantity": 4})

    def test_validation_preserves_context_meaning_and_checks_every_reference(self):
        model = gift_box_model()
        accepted = self.run_cli(model, "--check")
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertFalse((self.directory / "board.html").exists())

        revised = deepcopy(model)
        revised["occurrences"].append({"id": "O99", "cardId": "C1", "scenarioId": "S3"})
        self.assertEqual(self.run_cli(revised, "--check").returncode, 0)
        revised["occurrences"].pop()
        self.assertEqual(self.run_cli(revised, "--check").returncode, 0)

        bad_models = [
            ("unknown card ID C1", lambda data: data["cards"].pop(1)),
            ("unknown scenario ID S1", lambda data: data["scenarios"].pop(0)),
            ("duplicate ID A1", lambda data: data["scenarios"][0].update(id="A1")),
            ("unknown occurrence ID O99", lambda data: data["connections"][0].update(to="O99")),
            ("same scenario", lambda data: data["connections"][0].update(to="O21")),
            ("context card", lambda data: data["cards"][-1].update(contextId="E1")),
            ("unknown fields", lambda data: data["occurrences"][0].update(text="Override")),
            ("duplicate link", lambda data: data["connections"].append(data["connections"][0])),
        ]
        for message, change in bad_models:
            with self.subTest(message=message):
                revised = deepcopy(model)
                change(revised)
                run = self.run_cli(revised, "--check")
                self.assertEqual(run.returncode, 1)
                self.assertIn(message.casefold(), run.stderr.casefold())

    def test_refinements_allow_alternative_paths_and_reject_indirect_cycles(self):
        model = gift_box_model()
        model["refinements"] = [
            {"id": "F1", "parentCardId": "E2", "scenarioId": "S1", "status": "proposed"},
            {"id": "F2", "parentCardId": "E2", "scenarioId": "S3", "childOccurrenceIds": ["O33", "O36"],
             "status": "confirmed"},
            {"id": "F3", "parentCardId": "E1", "childCardIds": ["I1"], "status": "proposed"},
        ]
        run = self.run_cli(model, "--check")
        self.assertEqual(run.returncode, 0, run.stderr)

        wrong_scenario = deepcopy(model)
        wrong_scenario["refinements"][1]["childOccurrenceIds"] = ["O23"]
        run = self.run_cli(wrong_scenario, "--check")
        self.assertEqual(run.returncode, 1)
        self.assertIn("belongs to S2", run.stderr)

        model["refinements"].append({"id": "F4", "parentCardId": "I1", "status": "confirmed",
                                     "childCardIds": ["E2"]})
        run = self.run_cli(model, "--check")
        self.assertEqual(run.returncode, 1)
        self.assertIn("Cyclic refinement", run.stderr)

    def test_migration_exports_losslessly_and_never_replaces_files(self):
        legacy = json.loads((ROOT / "examples/cart-coupon.json").read_text())
        legacy["cards"][0]["lane"] = "Known lane"
        legacy["cards"][1]["lane"] = "Known lane"
        legacy["cards"].append(dict(legacy["cards"][0], id="A2"))
        preview = self.run_cli(legacy, "--migration-preview")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("Known lane", preview.stdout)
        self.assertIn("A1, A2", preview.stdout)
        self.assertEqual(list(self.directory.iterdir()), [self.path])

        output = self.directory / "model-v2.json"
        migration = self.run_cli(legacy, "--migrate-v2", "--output", output)
        self.assertEqual(migration.returncode, 0, migration.stderr)
        result = json.loads(output.read_text())
        self.assertEqual(result["version"], 2)
        self.assertFalse(any(result[name] for name in ("scenarios", "occurrences", "connections", "refinements")))
        for key in legacy.keys() - {"version"}:
            self.assertEqual(result[key], legacy[key])
        self.assertNotIn("originStage", result["cards"][0])
        before = output.read_bytes()
        refused = self.run_cli(legacy, "--migrate-v2", "--output", output)
        self.assertEqual(refused.returncode, 1)
        self.assertEqual(output.read_bytes(), before)
        refused = self.run_cli(legacy, "--migrate-v2", "--output", self.path)
        self.assertEqual(refused.returncode, 1)

    def test_audit_keeps_triggers_and_timeline_steps_local(self):
        model = gift_box_model()
        only_first = self.run_cli(model, "--audit-process", "--scenario", "S1")
        self.assertEqual(only_first.returncode, 0, only_first.stderr)
        self.assertIn("S1", only_first.stdout)
        self.assertNotIn("S2", only_first.stdout)
        self.assertNotIn("Review:", only_first.stdout)
        self.assertEqual(list(self.directory.iterdir()), [self.path])

        old = deepcopy(model)
        active = next(occ for occ in model["occurrences"] if occ["id"] == "O24")
        active["step"] = 1
        model["connections"] = [edge for edge in model["connections"]
                                if not (edge["from"] == "O25" and edge["to"] == "O26")]
        model["occurrences"].append({"id": "O99", "cardId": "I1", "scenarioId": "S3"})
        all_scopes = self.run_cli(model, "--audit-process")
        self.assertEqual(all_scopes.returncode, 0, all_scopes.stderr)
        self.assertIn("O25", all_scopes.stdout)
        self.assertIn("outcome", all_scopes.stdout)
        self.assertIn("O99", all_scopes.stdout)
        self.assertIn("steps 3 → 1", all_scopes.stdout)
        self.assertNotIn("sibling outcome", all_scopes.stdout)
        self.assertEqual(model["connections"][0], old["connections"][0])
        self.assertEqual(self.run_cli(model, "--audit-process", "--scenario", "S100").returncode, 1)

    def test_audit_review_covers_unused_process_definitions_without_global_chronology(self):
        model = gift_box_model()
        model["cards"] += [
            {"id": "C99", "kind": "command", "text": "Release gift box", "status": "proposed", "step": 9},
            {"id": "E99", "kind": "event", "text": "Gift box released", "status": "proposed", "step": 1,
             "originStage": "big-picture"},
        ]
        model["links"].append({"from": "C99", "to": "E99", "relation": "produces",
                               "label": "release completes", "status": "proposed"})
        run = self.run_cli(model, "--audit-process")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("Unplaced process definitions", run.stdout)
        self.assertIn("C99", run.stdout)
        self.assertIn("command has no recorded initiator", run.stdout)
        self.assertNotIn("E99", run.stdout)
        self.assertNotIn("conflicts with steps", run.stdout)
        scoped = self.run_cli(model, "--audit-process", "--scenario", "S2")
        self.assertNotIn("C99", scoped.stdout)

    def test_model_markdown_contains_local_and_global_evidence_without_the_board(self):
        model = gift_box_model()
        model["cards"][1]["definition"] = "Add a product to a gift box with at least one free slot."
        model["occurrences"][1]["status"] = "disputed"
        model["scenarios"][0]["preconditions"] = ["A box with 10 free slots"]
        model["scenarios"][0]["expectedOutcome"] = "Some slots remain free"
        model["refinements"] = [
            {"id": "F1", "parentCardId": "E2", "scenarioId": "S1",
             "childOccurrenceIds": ["O13"], "status": "proposed", "note": "Accepted interpretation"},
        ]
        run = self.run_cli(model, "--no-board")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertFalse((self.directory / "board.html").exists())
        document = (self.directory / "model.md").read_text()
        self.assertIn("free slot", document)
        self.assertIn("A box with 10 free slots", document)
        self.assertIn("Some slots remain free", document)
        self.assertIn("occurrence Disputed", document)
        self.assertIn("quantity", document)
        self.assertIn("O12 → O13", document)
        self.assertIn("E2 · Proposed", document)
        self.assertIn("Accepted interpretation", document)
        self.assertIn("O13 · E1", document)
