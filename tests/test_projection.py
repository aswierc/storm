"""Geometry and view membership checks for definition and scenario projections."""
import json
from itertools import combinations
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "board"), str(ROOT / "storm")]
from board_projection import project_board
from impact_analysis import impact_report
from process_audit import audit_model_process


def card(key, kind="event", **fields):
    return {"id": key, "kind": kind, "text": key, "status": "confirmed", **fields}


def scenario(key, stage="process-level"):
    return {"id": key, "name": "Scenario " + key, "status": "confirmed", "stage": stage}


def edge(source, target, status="confirmed"):
    return {"from": source, "to": target, "label": "Produces", "relation": "produces", "status": status}


def occurrence(key, definition, scenario_id, **fields):
    return {"id": key, "cardId": definition, "scenarioId": scenario_id, **fields}


def workshop(cards, scenarios=(), occurrences=(), connections=(), links=(), refinements=()):
    return {"version": 2, "title": "Cart scenario testing", "focus": "", "next": "", "stage": "process-level",
            "cards": list(cards), "scenarios": list(scenarios), "occurrences": list(occurrences),
            "connections": list(connections), "links": list(links), "refinements": list(refinements)}


class ProjectionTest(unittest.TestCase):
    def assert_no_collisions(self, plan):
        rectangles = [(x, y, *plan["sizes"][key]) for key, (x, y) in plan["positions"].items()]
        for (x, y, w, h), (other_x, other_y, other_w, other_h) in combinations(rectangles, 2):
            self.assertTrue(x + w <= other_x or other_x + other_w <= x
                            or y + h <= other_y or other_y + other_h <= y)

    def test_examples_do_not_expand_the_general_process(self):
        definitions = [card("C1", "command"), card("E1", text="Product added to cart")]
        example_ids = ["E2", "E3", "E4"]
        examples = [card(key, step=step, lane="Workshop examples", originStage="big-picture")
                    for step, key in enumerate(example_ids, 1)]
        scenarios = [scenario("S1"), scenario("S2")]
        occurrences = [
            occurrence("O1", "E1", "S1", step=1, example={"quantity": 10}),
            occurrence("O2", "E1", "S2", step=1, example={"quantity": 20}),
            occurrence("O3", "E1", "S2", step=2, example={"quantity": 30}),
        ]
        connections = [dict(edge("O2", "O3"), relation="precedes", label="Add another product")]
        refinements = [
            {"id": f"F{number}", "parentCardId": parent, "childOccurrenceIds": [use["id"]],
             "scenarioId": use["scenarioId"], "status": "confirmed"}
            for number, (parent, use) in enumerate(zip(example_ids, occurrences), 1)
        ]
        links = [edge("C1", "E1"),
                 dict(edge("E2", "E3"), relation="precedes", label="Next workshop example",
                      status="confirmed")]
        model = workshop(definitions + examples, scenarios, occurrences, connections, links, refinements)
        original = json.dumps(model)
        baseline = workshop(definitions, scenarios, occurrences, connections, links[:1])

        views, meta = project_board(model)
        baseline_views, baseline_meta = project_board(baseline)
        self.assertEqual(set(views["process"].positions), {"C1", "E1"})
        self.assertEqual(views["process"], baseline_views["process"])
        self.assertEqual(meta["viewLinks"]["process"], links[:1])
        self.assertEqual(set(views["big-picture"].positions), set(example_ids))
        self.assertEqual(meta["scenarioViews"], baseline_meta["scenarioViews"])
        self.assertEqual(meta["allProcesses"], baseline_meta["allProcesses"])
        self.assertEqual(set(meta["scenarioViews"]["S2"]["positions"]), {"O2", "O3"})
        self.assertEqual(meta["refinementsResolved"], {"F1": ("E1",), "F2": ("E1",), "F3": ("E1",)})
        self.assertIn("S1 / O1 · E1 · Product added to cart", impact_report(model, "E2"))
        self.assertEqual(json.dumps(model), original)

    def test_confirmed_flow_preserves_big_picture_roles_and_conditions(self):
        definitions = [
            card("C1", "command"), card("C2", "command", step=90),
            card("E1", originStage="big-picture", step=2, lane="Discovery"),
            card("E2", step=1), card("E3", bigPicture=True), card("E4"), card("E5"),
            dict(card("E6"), status="superseded"),
        ]
        global_links = [
            {"from": "C1", "to": "E1", "label": "Cart update accepted", "status": "confirmed"},
            dict(edge("E1", "E2"), label="Only when the last slot is filled"),
            dict(edge("C1", "E2"), relation="precedes", label="Existing process order"),
        ]
        other_links = [
            edge("C1", "E3", status="proposed"),
            dict(edge("E1", "E4"), relation="precedes"),
            {"from": "E1", "to": "E5", "label": "Same workshop", "status": "confirmed"},
            edge("C1", "E6"),
        ]
        model = workshop(definitions, [scenario("S1")], links=global_links + other_links,
                         refinements=[{"id": "F1", "parentCardId": "E1", "childCardIds": ["E2"],
                                       "status": "confirmed"}])
        views, meta = project_board(model)
        process = views["process"]
        self.assertEqual(set(process.positions), {"C1", "E1", "E2"})
        self.assertEqual(meta["viewLinks"]["process"], global_links)
        self.assertEqual(process.flow, {0: "flow", 1: "flow", 2: "precedes"})
        self.assertIn("E1", views["big-picture"].positions)
        self.assertEqual(process.frames, [])
        self.assertLess(process.positions["E1"][0], process.positions["E2"][0])
        self.assertTrue(any("C2 — command has no recorded outcome event" in findings
                            for _, findings in audit_model_process(model)))
        adjusted = {**model, "cards": [{**item, "step": 800, "lane": "Updated timeline"}
                                      for item in definitions]}
        self.assertEqual(project_board(adjusted)[0]["process"], process)

    def test_general_process_keeps_only_directly_linked_supporting_cards(self):
        definitions = [card("C1", "command"), card("E1"), card("E2", step=2)]
        supporting = [dict(card("H1", "hotspot"), status="open"),
                      dict(card("H2", "hotspot"), status="resolved"),
                      card("R1", "requirement")]
        unrelated = [
            card("H3", "hotspot"), card("R2", "requirement"),
            card("H4", "hotspot"), dict(card("H5", "hotspot"), status="superseded"),
        ]
        qualifying = [
            edge("C1", "E1"),
            dict(edge("E1", "H1"), relation="concerns", label="Open issue"),
            dict(edge("H2", "C1"), relation="concerns", label="Resolved issue"),
            dict(edge("R1", "C1"), relation="constrains", label="Cart item limit"),
        ]
        other_links = [
            dict(edge("H3", "E2"), relation="concerns"),
            dict(edge("H4", "H1"), relation="concerns"),
            dict(edge("R2", "E1", status="proposed"), relation="constrains"),
            dict(edge("H5", "E1"), relation="concerns"),
        ]
        model = workshop(definitions + supporting + unrelated, [scenario("S1")],
                         links=qualifying + other_links)
        views, meta = project_board(model)
        process = views["process"]
        self.assertEqual(set(process.positions), {"C1", "E1", "H1", "H2", "R1"})
        self.assertEqual(process.backlog_ids, ["R1"])
        self.assertEqual(process.resolved_ids, ["H2"])
        self.assertEqual(meta["viewLinks"]["process"], qualifying)

    def test_scenarios_have_independent_geometry_and_retain_local_connections(self):
        cards = [card("C1", "command", step=42), card("E1"), card("E2"), card("G1", "aggregate")]
        scenarios = [scenario("S1"), scenario("S2"), scenario("S3"), scenario("S4")]
        occurrences = [
            occurrence("O1", "C1", "S1"), occurrence("O2", "E1", "S1"),
            occurrence("O3", "C1", "S2"), occurrence("O4", "E2", "S2"),
            occurrence("O5", "C1", "S2", example={"quantity": 20}),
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
            occurrence("O6", "E6", "S2", step=3, lane="Store pickup"), occurrence("O7", "E7", "S2"),
        ]
        views, _ = project_board(workshop(cards, scenarios, occurrences))
        big_picture = views["big-picture"]
        self.assertEqual(set(big_picture.positions), {"E2", "E3", "E4", "E6"})
        self.assertEqual([step for step, *_ in big_picture.steps], [3])
        self.assertEqual([lane for lane, *_ in big_picture.lanes], ["Store pickup"])
        self.assertNotIn("step", cards[-2])
        self.assertNotIn("E1", views["process"].positions)

    def test_context_projection_shows_explicit_membership_and_local_crossing_evidence(self):
        cards = [
            card("B1", "context"), card("B2", "context"),
            card("C1", "command", contextId="B1"), card("E1", contextId="B2"),
            card("T1", "term", text="Order", contextId="B1"),
            card("T2", "term", text="Order", contextId="B2"),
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
        self.assertEqual(meta["viewLinks"]["process"], [])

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
