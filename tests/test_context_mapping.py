"""Context maps preserve the distinction between influence and scenario evidence."""

from copy import deepcopy
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "board"), str(ROOT / "storm")]
from board_projection import project_board
from context_mapping import audit_model_context
from model_validation import validate


def card(key, kind, **fields):
    return {"id": key, "kind": kind, "text": key, "status": "confirmed",
            "source": "Fictional workshop", **fields}


def link(source, target, label, **fields):
    return {"from": source, "to": target, "label": label, "status": "confirmed", **fields}


def model(cards, links=(), *, version=2, **fields):
    return {"version": version, "title": "Explore context boundaries", "stage": "context-mapping",
            "focus": "", "next": "", "cards": list(cards), "links": list(links), **fields}


def scenario(key):
    return {"id": key, "name": key, "stage": "process-level", "status": "confirmed"}


def occurrence(key, card_id, scenario_id):
    return {"id": key, "cardId": card_id, "scenarioId": scenario_id}


class ContextMappingTest(unittest.TestCase):
    def assert_geometry(self, layout):
        rectangles = [*layout["nodes"], *layout["edges"]]
        for rectangle in rectangles:
            x, y, width, height = (rectangle[key] for key in ("x", "y", "w", "h"))
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(x + width, layout["width"])
            self.assertLessEqual(y + height, layout["height"])
        for left, right in combinations(rectangles, 2):
            self.assertTrue(left["x"] + left["w"] <= right["x"] or right["x"] + right["w"] <= left["x"]
                            or left["y"] + left["h"] <= right["y"] or right["y"] + right["h"] <= left["y"])

    def test_map_keeps_explicit_dependencies_and_local_flow_separate(self):
        declared = [
            link("B1", "B2", "Define availability", relation="concerns", status="proposed"),
            link("B1", "B2", "Hold conditions apply", relation="concerns"),
        ]
        forward = link("O1", "O2", "Show seats that can be held", relation="informs")
        reverse = link("O3", "O4", "Requests availability", relation="initiates", status="proposed")
        unassigned = link("O5", "O2", "Guest chooses a seat")
        source = model([
            card("B1", "context", text="Seat Inventory"), card("B2", "context", text="Ticketing"),
            card("E1", "event", contextId="B1"), card("C1", "command", contextId="B2"), card("A1", "actor"),
            card("T1", "term", text="Booking", contextId="B1", definition="A seat reservation"),
            card("T2", "term", text=" booking ", contextId="B2", definition="An admission record"),
            card("H1", "hotspot", status="open"), card("D1", "decision"),
        ], [*declared, link("H1", "B1", "Time of expiration", status="open"),
            link("B1", "D1", "Records confirmation"), link("D1", "B2", "Uses confirmation"),
            link("A1", "B1", "May reserve seats")],
            scenarios=[scenario("S1"), scenario("S2")],
            occurrences=[occurrence("O1", "E1", "S1"), occurrence("O2", "C1", "S1"),
                         occurrence("O3", "C1", "S2"), occurrence("O4", "E1", "S2"),
                         occurrence("O5", "A1", "S1")],
            connections=[forward, reverse, unassigned])
        validate(source)
        original = deepcopy(source)
        views, metadata = project_board(source)
        self.assertEqual(source, original)
        layout = metadata["contextMap"]
        self.assertEqual(layout, project_board(source)[1]["contextMap"])
        self.assert_geometry(layout)
        self.assertEqual(layout["terms"], [["T1", "T2"]])
        self.assertIn("A1", views["overview"].positions)
        self.assertNotIn("A1", views["context"].positions)
        first, second = layout["nodes"]
        self.assertEqual(first["members"], ["E1", "T1"])
        self.assertEqual(second["members"], ["C1", "T2"])
        self.assertEqual(first["related"], ["D1", "H1"])
        self.assertEqual(second["related"], ["D1"])
        outbound, inbound = layout["edges"]
        outbound_evidence = dict(forward, fromContextId="B1", toContextId="B2")
        inbound_evidence = dict(reverse, fromContextId="B2", toContextId="B1")
        self.assertEqual(outbound["links"], declared)
        self.assertEqual(outbound["crossings"], [dict(outbound_evidence, scenarioId="S1")])
        self.assertEqual(outbound["related"], ["D1"])
        self.assertEqual(inbound["links"], [])
        self.assertEqual(inbound["crossings"], [dict(inbound_evidence, scenarioId="S2")])
        self.assertEqual(metadata["scenarioContext"], {"S1": [outbound_evidence], "S2": [inbound_evidence]})
        for edge in (inbound, outbound):
            by_id = {node["id"]: node for node in layout["nodes"]}
            start, end = by_id[edge["from"]], by_id[edge["to"]]
            self.assertIn(edge["points"][0][0], {start["x"], start["x"] + start["w"]})
            self.assertIn(edge["points"][-1][0], {end["x"], end["x"] + end["w"]})

    def test_legacy_and_context_free_workshops(self):
        legacy = model([card("B1", "context"), card("B2", "context")],
                       [link("B1", "B2", "Confirmed seats")], version=1)
        validate(legacy)
        _, metadata = project_board(legacy)
        self.assertEqual(metadata["contextMap"]["edges"][0]["links"], legacy["links"])
        self.assertEqual(metadata["contextMap"]["nodes"][0]["members"], [])
        self.assertNotIn("contextMap", project_board(model([card("E1", "event")]))[1])

    def test_explicit_parent_context_applies_to_occurrences_of_context_cards(self):
        source = model([
            card("B1", "context"), card("B2", "context"), card("B3", "context", contextId="B1"),
        ], scenarios=[scenario("S1")], occurrences=[occurrence("O1", "B3", "S1"), occurrence("O2", "B2", "S1")],
            connections=[link("O1", "O2", "Confirms seat availability")])
        validate(source)
        _, metadata = project_board(source)
        handoff, = metadata["contextMap"]["edges"]
        self.assertEqual((handoff["from"], handoff["to"]), ("B1", "B2"))
        self.assertEqual(handoff["crossings"][0]["from"], "O1")

    def test_geometry_packs_branches_and_routes_nonadjacent_links(self):
        source = model([card(f"B{number}", "context") for number in range(1, 7)], [
            link("B1", "B2", "First handoff"), link("B2", "B3", "Second handoff"),
            link("B1", "B3", "Skips a context"), link("B3", "B1", "Returns to an earlier context"),
            link("B1", "B4", "Illustrates a fan out"), link("B4", "B5", "Another handoff"),
            link("B5", "B6", "Last handoff"), link("B6", "B2", "Feedback"),
        ])
        validate(source)
        self.assert_geometry(project_board(source)[1]["contextMap"])

    def test_advisory_audit_does_not_render_or_mutate(self):
        source = model([
            card("B1", "context", definition="Determines available seats"), card("B2", "context"),
            card("E1", "event", contextId="B1"), card("C1", "command", contextId="B2"),
        ], scenarios=[scenario("S1")], occurrences=[occurrence("O1", "E1", "S1"), occurrence("O2", "C1", "S1")],
            connections=[link("O1", "O2", "Check admission")])
        self.assertTrue(any("B1 → B2 crosses contexts in S1" in finding for finding in audit_model_context(source)))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.json"
            original = json.dumps(source)
            path.write_text(original)
            result = subprocess.run([sys.executable, "-B", str(ROOT / "storm" / "workshop.py"), str(path),
                                     "--audit-context"], capture_output=True, text=True, check=True)
            self.assertIn("B2 · B2 has no recorded responsibility", result.stdout)
            self.assertIn("without a current context-to-context link", result.stdout)
            self.assertEqual(list(path.parent.iterdir()), [path])
            self.assertEqual(path.read_text(), original)
