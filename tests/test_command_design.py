"""Contract checks for command design evidence and explicit review."""

from copy import deepcopy
import json
import re
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "board"), str(ROOT / "storm")]

from board_projection import project_board
from board_view import render
from model_validation import validate


def workshop():
    kinds = {
        "C1": "command", "C2": "command", "C3": "command",
        "G1": "aggregate", "G2": "aggregate", "G3": "aggregate",
        "V1": "read-model", "A1": "actor", "E1": "event",
        "R1": "requirement", "R2": "requirement", "I1": "invariant",
        "I2": "invariant", "H1": "hotspot", "H2": "hotspot", "D1": "decision",
    }
    cards = [dict(id=key, kind=kind, text=key, status="confirmed", source="Fictional workshop")
             for key, kind in kinds.items()]
    for card in cards:
        if card["id"] == "H1":
            card["status"] = "open"
        if card["id"] in {"G1", "G2", "I1"}:
            card["status"] = "proposed"

    def link(source, target, relation=None, status="confirmed"):
        edge = {"from": source, "to": target, "label": "Recorded workshop link", "status": status}
        if relation is not None:
            edge["relation"] = relation
        return edge

    return {
        "version": 2, "title": "Inventory reservation design", "stage": "design-level", "focus": "", "next": "",
        "cards": cards,
        "links": [
            link("V1", "A1", "informs"), link("A1", "C1", "initiates"), link("A1", "C2", "initiates"),
            link("C1", "G1", status="proposed"), link("C1", "G2", "concerns", "disputed"),
            link("G3", "C1", "concerns"), link("C2", "G3"),
            link("C1", "E1", "produces"), link("C3", "E1", "produces"), link("G3", "E1", "concerns"),
            link("C1", "R1", "constrains"), link("R2", "C1", "constrains"),
            link("G1", "I1", "constrains"), link("I2", "G3", "constrains"),
            link("H1", "C1", status="open"), link("H2", "C1"), link("D1", "G2", "concerns", "proposed"),
        ],
    }


class CommandDesignTest(unittest.TestCase):
    def test_design_sections_follow_direct_links_and_one_aggregate_hop(self):
        model = workshop()
        next(edge for edge in model["links"] if edge["from"] == "H1")["design"] = True
        original = deepcopy(model)
        _, data = project_board(model)
        design = data["commandDesign"]["C1"]
        self.assertEqual([item["id"] for item in design["aggregates"]], ["G1", "G2"])
        self.assertEqual([item["status"] for item in design["aggregates"]], ["proposed", "disputed"])
        self.assertEqual([(item["id"], item["from"], item["to"]) for item in design["rules"]],
                         [("R1", "C1", "R1"), ("R2", "R2", "C1")])
        self.assertEqual(design["invariants"], [
            dict(id="I1", **{"from": "G1", "to": "I1"}, relation="constrains",
                 status="confirmed", via="G1", viaStatus="proposed"),
        ])
        self.assertEqual([item["id"] for item in design["questions"]], ["H1"])
        self.assertEqual([(item["id"], item["via"]) for item in design["decisions"]], [("D1", "G2")])
        self.assertEqual([item["id"] for item in design["events"]], ["E1"])
        self.assertEqual(design["state"], "in-progress")
        self.assertEqual(data["commandDesign"]["C3"]["state"], "not-explored")
        self.assertEqual(model, original)

    def test_business_knowledge_alone_does_not_start_design(self):
        model = workshop()
        model["links"] += [
            dict(**{"from": "R1", "to": "C3"}, label="Business rule", status="confirmed"),
            dict(**{"from": "H1", "to": "C3"}, label="Business question", status="open"),
            dict(**{"from": "C3", "to": "G2"}, label="Other domain knowledge",
                 relation="concerns", status="confirmed"),
            dict(**{"from": "G2", "to": "I1"}, label="Aggregate invariant", status="proposed"),
        ]
        for number in (1, 2):
            model.setdefault("scenarios", []).append(
                dict(id=f"S{number}", name="Reserve inventory twice", stage="process-level", status="confirmed"))
            model.setdefault("occurrences", []).append(dict(id=f"O{number}", cardId="C3", scenarioId=f"S{number}"))
        validate(model)
        _, data = project_board(model)
        design = data["commandDesign"]["C3"]
        self.assertEqual(design["state"], "not-explored")
        self.assertEqual([item["id"] for item in design["rules"]], ["R1"])
        self.assertEqual([item["id"] for item in design["events"]], ["E1"])
        self.assertEqual([item["id"] for item in design["businessQuestions"]], ["H1"])
        self.assertEqual(design["questions"], [])

    def test_explicit_start_counts_without_design_links(self):
        model = workshop()
        model["cards"][2]["designStarted"] = True
        validate(model)
        _, data = project_board(model)
        self.assertEqual(data["commandDesign"]["C3"]["state"], "in-progress")

    def test_proposed_handled_by_is_design_evidence(self):
        model = workshop()
        model["links"].append(dict(**{"from": "C3", "to": "G2"}, label="Proposed responsibility",
                                   relation="handled-by", status="proposed"))
        validate(model)
        _, data = project_board(model)
        self.assertEqual(data["commandDesign"]["C3"]["state"], "in-progress")

    def test_prior_business_rule_can_be_reviewed_during_design(self):
        model = workshop()
        rule = next(card for card in model["cards"] if card["id"] == "R1")
        rule["originStage"] = "process-level"
        model["links"].append(dict(**{"from": "R1", "to": "C3"}, label="Reviewed consistency",
                                   design=True, status="confirmed"))
        validate(model)
        _, data = project_board(model)
        self.assertEqual(data["commandDesign"]["C3"]["state"], "in-progress")

    def test_design_origin_qualifies_direct_questions_and_respects_link_metadata(self):
        model = workshop()
        question = next(card for card in model["cards"] if card["id"] == "H1")
        question["originStage"] = "design-level"
        direct_link = dict(**{"from": "H1", "to": "C3"}, label="Design question", status="open")
        model["links"].append(direct_link)
        validate(model)
        _, data = project_board(model)
        design = data["commandDesign"]["C3"]
        self.assertEqual(design["state"], "in-progress")
        self.assertEqual([item["id"] for item in design["questions"]], ["H1"])
        direct_link["design"] = False
        validate(model)
        _, data = project_board(model)
        self.assertEqual(data["commandDesign"]["C3"]["state"], "not-explored")
        self.assertEqual([item["id"] for item in data["commandDesign"]["C3"]["businessQuestions"]], ["H1"])

    def test_design_annotations_require_v2_and_boolean_values(self):
        model = workshop()
        model["cards"][0]["designStarted"] = "yes"
        with self.assertRaisesRegex(ValueError, "designStarted must be a boolean"):
            validate(model)
        model["cards"][0].pop("designStarted")
        model["links"][0]["design"] = "yes"
        with self.assertRaisesRegex(ValueError, "design must be a boolean"):
            validate(model)
        model["links"][0]["design"] = True
        model["version"] = 1
        with self.assertRaisesRegex(ValueError, "unknown fields.*design"):
            validate(model)

    def test_example_must_reference_a_child_event_occurrence(self):
        model = workshop()
        model["cards"].append(dict(id="E2", text="Shared event", kind="event", status="proposed"))
        model["scenarios"] = [dict(id="S1", name="Reserve inventory", stage="process-level", status="confirmed")]
        model["occurrences"] = [dict(id="O1", cardId="C1", scenarioId="S1"),
                                dict(id="O2", cardId="E2", scenarioId="S1")]
        model["refinements"] = [dict(id="F1", parentCardId="E1", status="confirmed", scenarioId="S1",
                                     childOccurrenceIds=["O1", "O2"], exampleOccurrenceId="O2")]
        validate(model)
        model["refinements"][0]["exampleOccurrenceId"] = "O1"
        with self.assertRaisesRegex(ValueError, "must link an event to another event definition"):
            validate(model)
        model["refinements"][0]["exampleOccurrenceId"] = "O3"
        with self.assertRaisesRegex(ValueError, "unknown child occurrence ID O3"):
            validate(model)

    def test_design_layout_only_groups_supported_aggregate_candidates(self):
        model = workshop()
        model["links"] += [
            {"from": "C3", "to": "G1", "status": "superseded", "label": "Former responsibility"},
            {"from": "C3", "to": "G3", "status": "confirmed", "relation": "precedes",
             "label": "Prior sequence"},
        ]
        views, data = project_board(model)
        self.assertIn("C3", views["design"].backlog_ids)
        self.assertEqual(data["commandDesign"]["C3"]["aggregates"], [])

    def test_explicit_review_and_open_questions_are_independent(self):
        model = workshop()
        next(edge for edge in model["links"] if edge["from"] == "H1")["design"] = True
        model["cards"][0]["designReviewed"] = True
        model["cards"][1]["designReviewed"] = False
        validate(model)
        _, data = project_board(model)
        first = data["commandDesign"]["C1"]
        self.assertEqual(first["state"], "reviewed")
        self.assertEqual([item["id"] for item in first["questions"]], ["H1"])
        self.assertEqual(data["commandDesign"]["C2"]["state"], "in-progress")

    def test_review_flag_is_a_boolean_on_v2_command_definitions(self):
        model = workshop()
        model["cards"][0]["designReviewed"] = "true"
        with self.assertRaisesRegex(ValueError, "designReviewed must be a boolean"):
            validate(model)
        model["cards"][0].pop("designReviewed")
        model["cards"][3]["designReviewed"] = True
        with self.assertRaisesRegex(ValueError, "designReviewed is only allowed on command cards"):
            validate(model)
        model["cards"][3].pop("designReviewed")
        model["cards"][0]["designReviewed"] = True
        model["version"] = 1
        with self.assertRaisesRegex(ValueError, "unknown fields.*designReviewed"):
            validate(model)

    def test_handled_by_records_explicit_definition_responsibility_in_v2(self):
        model = workshop()
        link = next(edge for edge in model["links"] if (edge["from"], edge["to"]) == ("C1", "G1"))
        link["relation"] = "handled-by"
        validate(model)
        _, data = project_board(model)
        self.assertEqual(data["commandDesign"]["C1"]["aggregates"][0]["relation"], "handled-by")
        model["version"] = 1
        with self.assertRaisesRegex(ValueError, "Unknown relation"):
            validate(model)
        model["version"] = 2
        link["from"], link["to"] = link["to"], link["from"]
        with self.assertRaisesRegex(ValueError, "handled-by must link a command to an aggregate"):
            validate(model)

    def test_handled_by_is_not_a_local_connection(self):
        model = workshop()
        model["scenarios"] = [dict(id="S1", name="Reserve inventory", stage="process-level", status="confirmed")]
        model["occurrences"] = [dict(id="O1", cardId="C1", scenarioId="S1"),
                                dict(id="O2", cardId="G1", scenarioId="S1")]
        model["connections"] = [{"from": "O1", "to": "O2", "relation": "handled-by",
                                 "label": "Responsibility", "status": "confirmed"}]
        with self.assertRaisesRegex(ValueError, "Unknown relation"):
            validate(model)

    def test_explicit_null_is_rejected_as_a_relation(self):
        for version in (1, 2):
            with self.subTest(version=version):
                model = workshop()
                model["version"] = version
                model["links"][0]["relation"] = None
                with self.assertRaisesRegex(ValueError, "relation must be a non-empty string"):
                    validate(model)

    def test_board_payload_keeps_shared_name_and_exact_occurrence_ids(self):
        model = workshop()
        model["scenarios"] = [dict(id="S1", name="Reserve inventory twice", stage="process-level", status="confirmed")]
        model["occurrences"] = [dict(id="O1", cardId="C1", scenarioId="S1", step=1),
                                dict(id="O2", cardId="C1", scenarioId="S1", step=2)]
        model["cards"][0]["text"] = 'Reserve stock </script><script> on command'
        validate(model)
        original = deepcopy(model)
        board = render(model)
        payload = re.search(r'<script id="board-data" type="application/json">(.*?)</script>', board, re.S)
        data = json.loads(payload[1])
        self.assertIn(r'Reserve stock \u003c/script>', payload[1])
        self.assertEqual(data["stage"], "design-level")
        self.assertEqual({card["text"] for card in data["cards"] if card["id"] == "C1"}, {model["cards"][0]["text"]})
        self.assertEqual(data["occurrences"], model["occurrences"])
        self.assertIn("C1", data["views"]["process"]["positions"])
        self.assertIn("C1", data["views"]["design"]["positions"])
        self.assertEqual(set(data["scenarioViews"]["S1"]["positions"]), {"O1", "O2"})
        self.assertEqual(model, original)


if __name__ == "__main__":
    unittest.main()
