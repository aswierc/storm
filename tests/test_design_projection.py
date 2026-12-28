"""Regression coverage for examples, shared Design geometry and advisory audit."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_projection import card, edge, occurrence, project_board, scenario, workshop

from design_audit import audit_model_design


ROOT = Path(__file__).resolve().parents[1]


def fixture():
    cards = [
        card("G1", "aggregate"), card("C1", "command"),
        card("E1", bigPicture=False), card("E2", bigPicture=True, step=1),
    ]
    linked_example = dict(edge("G1", "E2", "proposed"), label="Early sketch")
    linked_example.pop("relation")
    links = [
        dict(edge("C1", "G1", "proposed"), relation="handled-by"),
        edge("C1", "E1"),
        dict(edge("G1", "E1", "proposed"), relation="concerns", label="Candidate outcome"),
        linked_example,
    ]
    refinements = [
        dict(id="F1", parentCardId="E2", scenarioId="S1", status="confirmed",
             childOccurrenceIds=["O1", "O2"], exampleOccurrenceId="O2"),
    ]
    return workshop(cards, [scenario("S1")], [occurrence("O1", "C1", "S1"), occurrence("O2", "E1", "S1")],
                    links=links, refinements=refinements)


class DesignProjectionTest(unittest.TestCase):
    def test_explicit_example_does_not_duplicate_an_aggregate_event(self):
        model = fixture()
        original = deepcopy(model)
        views, metadata = project_board(model)
        self.assertIn("E2", views["big-picture"].positions)
        self.assertNotIn("E2", views["design"].positions)
        self.assertIn("E1", views["design"].positions)
        self.assertEqual(metadata["designExamples"], {"E2": "E1"})
        self.assertEqual(metadata["designExampleRefinementIds"], ["F1"])
        self.assertEqual(metadata["viewLinks"]["design"], original["links"][:3])
        self.assertEqual(model, original)


    def test_examples_do_not_shift_geometry_or_other_views(self):
        model = fixture()
        baseline = deepcopy(model)
        baseline["refinements"][0].pop("exampleOccurrenceId")
        reduced = deepcopy(model)
        reduced["cards"].pop()
        reduced["links"].pop()
        reduced["refinements"].clear()
        views, metadata = project_board(model)
        previous, previous_metadata = project_board(baseline)
        minimal, _ = project_board(reduced)
        self.assertEqual(views["design"], minimal["design"])
        self.assertEqual({key: value for key, value in views.items() if key != "design"},
                         {key: value for key, value in previous.items() if key != "design"})
        self.assertEqual(metadata["scenarioViews"], previous_metadata["scenarioViews"])
        model["cards"].append(card("E3", bigPicture=True, step=2))
        model["links"].append(dict(model["links"][-1], to="E3"))
        model["refinements"].append(dict(model["refinements"][0], id="F2", parentCardId="E3"))
        self.assertEqual(project_board(model)[0]["design"], minimal["design"])

    def test_implicit_or_disputed_example_does_not_remove_history(self):
        model = fixture()
        refinement = model["refinements"][0]
        refinement.pop("exampleOccurrenceId")
        model["cards"].append(card("E3", bigPicture=False))
        model["occurrences"].append(occurrence("O3", "E3", "S1"))
        refinement["childOccurrenceIds"].append("O3")
        self.assertIn("E2", project_board(model)[0]["design"].positions)
        refinement.update(status="proposed", exampleOccurrenceId="O2")
        self.assertIn("E2", project_board(model)[0]["design"].positions)
        refinement["status"] = "confirmed"
        model["refinements"].append(dict(refinement, id="F2", exampleOccurrenceId="O3"))
        views, metadata = project_board(model)
        self.assertIn("E2", views["design"].positions)
        self.assertEqual(metadata["designExampleRefinementIds"], [])

    def test_explicit_example_keeps_independent_design_role(self):
        model = fixture()
        model["links"].append(edge("C1", "E2"))
        self.assertIn("E2", project_board(model)[0]["design"].positions)
        model["links"].pop()
        model["links"][-1]["relation"] = "produces"
        self.assertIn("E2", project_board(model)[0]["design"].positions)

    def test_audit_reports_ambiguous_refinement_and_duplicate_links_without_writes(self):
        model = fixture()
        model["refinements"][0].pop("exampleOccurrenceId")
        model["cards"][1]["designReviewed"] = True
        model["links"] = model["links"][1:]
        model["cards"].append(dict(card("H1", "hotspot"), status="open"))
        model["links"].append(dict(edge("H1", "C1", "open"), relation="concerns"))
        for definition in model["cards"]:
            definition["source"] = "Workshop"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.json"
            original = json.dumps(model)
            path.write_text(original, encoding="utf-8")
            output = subprocess.run([sys.executable, "-B", str(ROOT / "storm/workshop.py"),
                                     str(path), "--audit-design"], text=True, capture_output=True, check=True).stdout
            self.assertIn("F1", output)
            self.assertIn("G1 → E2", output)
            self.assertIn("G1 → E1", output)
            self.assertIn("C1 is Reviewed", output)
            self.assertIn("H1", output)
            self.assertEqual(path.read_text(encoding="utf-8"), original)
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_audit_compares_recorded_design_and_ignores_earlier_requirements(self):
        previous = fixture()
        previous["cards"][1].update(designReviewed=True, definition="Reserve the selected item")
        previous["cards"].extend([
            card("R1", "requirement", definition="Keep the shopper cart"),
            card("R2", "requirement", definition="Create one reservation per item"),
            dict(card("H1", "hotspot"), status="open"),
        ])
        previous["links"].extend([
            dict(edge("C1", "R1"), relation="constrains"),
            dict(edge("C1", "R2"), relation="constrains", design=True),
            dict(edge("H1", "C1", "open"), relation="concerns", design=False),
        ])

        current = deepcopy(previous)
        current["cards"][-3]["definition"] = "Empty the shopper cart"
        findings = audit_model_design(current, previous)
        self.assertFalse(any("review still applies" in finding or "H1" in finding for finding in findings))
        current["links"][-2]["design"] = False
        self.assertTrue(any("review still applies" in finding for finding in audit_model_design(current, previous)))

        current = deepcopy(previous)
        current["cards"][1]["definition"] = "Reserve the selected item at the pickup store"
        self.assertTrue(any("review still applies" in finding for finding in audit_model_design(current, previous)))


if __name__ == "__main__":
    unittest.main()
