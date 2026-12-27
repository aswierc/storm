"""Geometry and view membership checks for definition and scenario projections."""
import json
from itertools import combinations
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "board"), str(ROOT / "storm")]
from board_projection import project_board


def card(key, kind="event", **fields):
    return {"id": key, "kind": kind, "text": key, "status": "confirmed", **fields}


def scenario(key, stage="process-level"):
    return {"id": key, "name": "Scenario " + key, "status": "confirmed", "stage": stage}


def edge(source, target, status="confirmed"):
    return {"from": source, "to": target, "label": "Produces", "relation": "produces", "status": status}


def occurrence(key, definition, scenario_id, **fields):
    return {"id": key, "cardId": definition, "scenarioId": scenario_id, **fields}


def workshop(cards, scenarios=(), occurrences=(), connections=(), links=(), refinements=()):
    return {"version": 2, "title": "Payment testing", "focus": "", "next": "", "stage": "process-level",
            "cards": list(cards), "scenarios": list(scenarios), "occurrences": list(occurrences),
            "connections": list(connections), "links": list(links), "refinements": list(refinements)}


class ProjectionTest(unittest.TestCase):
    def assert_no_collisions(self, plan):
        rectangles = [(x, y, *plan["sizes"][key]) for key, (x, y) in plan["positions"].items()]
        for (x, y, w, h), (other_x, other_y, other_w, other_h) in combinations(rectangles, 2):
            self.assertTrue(x + w <= other_x or other_x + other_w <= x
                            or y + h <= other_y or other_y + other_h <= y)

    def test_scenarios_have_independent_geometry_and_retain_local_connections(self):
        cards = [card("C1", "command", step=42), card("E1"), card("E2"), card("G1", "aggregate")]
        scenarios = [scenario("S1"), scenario("S2"), scenario("S3"), scenario("S4")]
        occurrences = [
            occurrence("O1", "C1", "S1"), occurrence("O2", "E1", "S1"),
            occurrence("O3", "C1", "S2"), occurrence("O4", "E2", "S2"),
            occurrence("O5", "C1", "S2", example={"amount": 20}),
            occurrence("O6", "E2", "S2"), occurrence("O7", "G1", "S2"),
            occurrence("O8", "C1", "S4"),
        ]
        connections = [edge("O1", "O2"), edge("O3", "O4"), edge("O4", "O5"), edge("O5", "O6")]
        links = [edge("C1", "E1"), edge("C1", "E2", status="proposed")]
        model = workshop(cards, scenarios, occurrences, connections, links)
        source = json.dumps(model)
        views, meta = project_board(model)
        one, two, empty, singleton = (meta["scenarioViews"][key] for key in ("S1", "S2", "S3", "S4"))
        all_processes = meta["allProcesses"]

        self.assertEqual(json.dumps(model), source)
        self.assertEqual(meta["viewLinks"]["process"], links[:1])
        self.assertEqual(views["process"].flow, {0: "flow"})
        self.assertEqual(set(one["positions"]), {"O1", "O2"})
        self.assertEqual(set(two["positions"]), {"O3", "O4", "O5", "O6", "O7"})
        self.assertEqual(list(one["flow"]), [0])
        self.assertEqual(list(two["flow"]), [1, 2, 3])
        self.assertEqual(empty["positions"], {})
        self.assertEqual(set(singleton["positions"]), {"O8"})
        self.assertFalse(any(plan["backlog_ids"] for plan in [one, two, empty, singleton]))
        self.assertGreater(two["sizes"]["O5"][1], two["sizes"]["O3"][1])
        self.assertEqual(set(all_processes["plan"]["positions"]), {item["id"] for item in occurrences})
        self.assertEqual(set(all_processes["plan"]["flow"]), set(range(len(connections))))
        self.assert_no_collisions(all_processes["plan"])
        for scenario_id, x, y, width, height in all_processes["frames"]:
            plan = meta["scenarioViews"][scenario_id]
            offsets = set()
            for id_, (left, top) in plan["positions"].items():
                placed_x, placed_y = all_processes["plan"]["positions"][id_]
                w, h = plan["sizes"][id_]
                self.assertGreaterEqual(placed_x, x)
                self.assertGreaterEqual(placed_y, y)
                self.assertLessEqual(placed_x + w, x + width)
                self.assertLessEqual(placed_y + h, y + height)
                offsets.add((placed_x - left, placed_y - top))
            self.assertLessEqual(len(offsets), 1)
        self.assertEqual(meta, project_board(model)[1])

    def test_big_picture_uses_explicit_membership_and_unambiguous_placement(self):
        cards = [
            card("E1", originStage="process-level"),
            card("E2", originStage="design-level", bigPicture=True),
            card("E3", originStage="big-picture"),
            card("E4"),
            card("E5"),
            card("E6", originStage="design-level"),
            card("E7", bigPicture=False),
        ]
        scenarios = [scenario("S1"), scenario("S2", "big-picture")]
        occurrences = [
            occurrence("O1", "E1", "S1"), occurrence("O5", "E5", "S1"),
            occurrence("O6", "E6", "S2", step=3, lane="Bank"), occurrence("O7", "E7", "S2"),
        ]
        views, _ = project_board(workshop(cards, scenarios, occurrences))
        big_picture = views["big-picture"]
        self.assertEqual(set(big_picture.positions), {"E2", "E3", "E4", "E6"})
        self.assertEqual([step for step, *_ in big_picture.steps], [3])
        self.assertEqual([lane for lane, *_ in big_picture.lanes], ["Bank"])
        self.assertNotIn("step", cards[-2])
        self.assertIn("E1", views["process"].positions)

    def test_context_projection_shows_explicit_membership_and_local_crossing_evidence(self):
        cards = [
            card("B1", "context"), card("B2", "context"),
            card("C1", "command", contextId="B1"), card("E1", contextId="B2"),
            card("T1", "term", text="Payment", contextId="B1"),
            card("T2", "term", text="Payment", contextId="B2"),
        ]
        scenarios = [scenario("S1"), scenario("S2")]
        occurrences = [
            occurrence("O1", "C1", "S1"), occurrence("O2", "E1", "S1"),
            occurrence("O3", "C1", "S2"), occurrence("O4", "E1", "S2"),
        ]
        local = edge("O1", "O2", status="proposed")
        association = {**edge("T1", "B2"), "relation": "concerns", "label": "Translated by"}
        model = workshop(cards, scenarios, occurrences, [local], [association])
        views, meta = project_board(model)
        context = views["context"]
        self.assertEqual(set(context.positions), {item["id"] for item in cards})
        self.assertEqual(meta["scenarioContext"], {"S1": [dict(local, fromContextId="B1", toContextId="B2")],
                                                   "S2": []})
        self.assertNotEqual(context.positions["T1"], context.positions["T2"])
        _, left, top, width, height = next(frame for frame in context.frames if frame[0].startswith("Context B1"))
        x, y = context.positions["T1"]
        self.assertTrue(left <= x < left + width and top <= y < top + height)
        self.assertEqual(model["links"], [association])
        self.assertEqual(meta["viewLinks"]["process"], [association])

    def test_v1_projection_and_additive_migration_have_equal_definition_geometry(self):
        cards = [card("C1", "command"), card("E1", step=1), card("H1", "hotspot")]
        v2 = workshop(cards, links=[edge("C1", "E1")])
        v1 = {**v2, "version": 1}
        self.assertEqual(project_board(v1)[0], project_board(v2)[0])

    def test_large_projections_cover_every_occurrence_and_do_not_mix_edges(self):
        cards = [card(f"E{index}") for index in range(500)]
        scenarios, occurrences, connections = [], [], []
        for number in range(100):
            key = f"S{number}"
            scenarios.append(scenario(key))
            for position in range(50):
                index = number * 50 + position
                occurrences.append(occurrence(f"O{index}", f"E{index % 500}", key))
                if position:
                    connections.append(edge(f"O{index - 1}", f"O{index}"))
        _, meta = project_board(workshop(cards, scenarios, occurrences, connections))
        self.assertEqual(len(meta["allProcesses"]["frames"]), 100)
        self.assertEqual(len(meta["allProcesses"]["plan"]["positions"]), 5000)
        self.assertEqual(len(meta["allProcesses"]["plan"]["flow"]), 4900)
        for key, plan in meta["scenarioViews"].items():
            self.assertEqual(len(plan["positions"]), 50)
            self.assert_no_collisions(plan)
            for position in plan["flow"]:
                link = connections[position]
                self.assertIn(link["from"], plan["positions"], key)
                self.assertIn(link["to"], plan["positions"], key)
