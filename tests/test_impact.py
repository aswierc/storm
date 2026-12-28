"""Impact and comparison through the CLI against recorded workshop facts."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from test_model_v2 import CLI, gift_box_model


class ImpactTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def cli(self, model, *args):
        model_path = self.directory / "model.json"
        original = json.dumps(model).encode()
        model_path.write_bytes(original)
        run = subprocess.run([sys.executable, "-B", str(CLI), str(model_path), *map(str, args)],
                             capture_output=True, text=True)
        self.assertEqual(model_path.read_bytes(), original)
        self.assertFalse((self.directory / "model.md").exists())
        self.assertFalse((self.directory / "board.html").exists())
        return run

    def test_impact_traces_shared_definitions_and_local_uses(self):
        model = gift_box_model()
        model["occurrences"][1]["status"] = "disputed"
        model["scenarios"][0]["status"] = "proposed"
        model["refinements"] = [
            {"id": "F1", "parentCardId": "E2", "scenarioId": "S1",
             "childOccurrenceIds": ["O13"], "status": "proposed"},
        ]
        run = self.cli(model, "--impact", "C1")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("C1 · Add product to gift box", run.stdout)
        for scenario in model["scenarios"]:
            self.assertIn(f"{scenario['id']} · {scenario['name']}", run.stdout)
        self.assertIn("O32", run.stdout)
        self.assertIn("O35", run.stdout)
        self.assertIn("O12 · occurrence Disputed", run.stdout)
        self.assertIn("Gift box case 1 [Proposed]", run.stdout)
        self.assertIn("G1 · Gift box", run.stdout)
        self.assertIn("I1 · Product count stays within box capacity", run.stdout)
        self.assertIn("constrains [Proposed]", run.stdout)
        first = run.stdout.split("S1 · Gift box case 1", 1)[1].split("S2 · Gift box case 2", 1)[0]
        self.assertNotIn("O24", first)
        self.assertNotIn("Seal gift box", first)
        self.assertIn("O24 · P1 · Seal full gift boxes", run.stdout)

        refined = self.cli(model, "--impact", "E2")
        self.assertEqual(refined.returncode, 0, refined.stderr)
        self.assertIn("F1", refined.stdout)
        self.assertIn("O13", refined.stdout)
        self.assertIn("Proposed", refined.stdout)
        unknown = self.cli(model, "--impact", "missing")
        self.assertEqual(unknown.returncode, 1)
        self.assertIn("Unknown card ID missing", unknown.stderr)

    def test_comparison_keeps_local_example_changes_local(self):
        model = gift_box_model()
        baseline = self.directory / "previous.json"
        baseline.write_text(json.dumps(model))
        revised = deepcopy(model)
        revised["occurrences"][0]["example"]["quantity"] = 1
        run = self.cli(revised, "--compare", baseline)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("S1 · Gift box case 1", run.stdout)
        self.assertNotIn("S2", run.stdout)
        self.assertIn("occurrence", run.stdout)

        revised["cards"][1]["text"] = "Add the requested quantity to the gift box"
        run = self.cli(revised, "--compare", baseline)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("C1", run.stdout)
        self.assertIn("S5 · Gift box case 5", run.stdout)
        self.assertIn("review", run.stdout.casefold())

    def test_scoped_refinements_stay_on_the_authored_occurrences(self):
        model = gift_box_model()
        model["cards"].append({"id": "E100", "kind": "event", "text": "Gift box packed", "status": "proposed"})
        model["refinements"] = [
            {"id": "F1", "parentCardId": "E100", "scenarioId": "S1",
             "childOccurrenceIds": ["O13"], "status": "proposed"},
            {"id": "F2", "parentCardId": "E1", "scenarioId": "S1",
             "childOccurrenceIds": ["O12"], "status": "confirmed"},
        ]
        run = self.cli(model, "--impact", "E100")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("F1 · E100 [Proposed] · S1", run.stdout)
        self.assertIn("F2 · E1 [Confirmed] · S1", run.stdout)
        self.assertIn("S1 / O13", run.stdout)
        self.assertNotIn("O23", run.stdout)
        self.assertNotIn("S3", run.stdout)

        previous = self.directory / "previous.json"
        previous.write_text(json.dumps(model))
        model["refinements"][0]["status"] = "confirmed"
        run = self.cli(model, "--compare", previous)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("S1 · Gift box case 1", run.stdout)
        self.assertNotIn("S2", run.stdout)

    def test_context_impact_lists_linked_definitions_and_their_scenarios(self):
        model = gift_box_model()
        model["occurrences"] += [
            {"id": "O98", "cardId": "T1", "scenarioId": "S1", "status": "disputed"},
            {"id": "O99", "cardId": "T2", "scenarioId": "S2"},
        ]
        run = self.cli(model, "--impact", "B1")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("T1 · Slot", run.stdout)
        self.assertIn("S1 · Gift box case 1", run.stdout)
        self.assertIn("O98 · occurrence Disputed", run.stdout)
        self.assertNotIn("T2", run.stdout)
        self.assertNotIn("S2", run.stdout)
