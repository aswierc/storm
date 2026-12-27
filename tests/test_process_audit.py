import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/big-picture/scripts"
EXAMPLE = ROOT / "examples/transaction-assignment.json"


class ProcessAuditTest(unittest.TestCase):
    def run_workshop(self, model, flag):
        return subprocess.run([sys.executable, "-B", SCRIPTS / "workshop.py", model, flag],
                              text=True, capture_output=True)

    def audit(self, sample):
        with TemporaryDirectory() as directory:
            model = Path(directory) / "model.json"
            model.write_text(json.dumps(sample))
            run = self.run_workshop(model, "--audit-process")
            self.assertEqual(run.returncode, 0, run.stderr)
            return run.stdout

    def test_optional_relation_preserves_version_one_and_audits_without_writing(self):
        with TemporaryDirectory() as directory:
            model = Path(directory) / "model.json"
            original = EXAMPLE.read_bytes()
            model.write_bytes(original)
            for flag in ("--check", "--audit-process"):
                run = self.run_workshop(model, flag)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(model.read_bytes(), original)
                self.assertEqual(list(model.parent.iterdir()), [model])
            self.assertIn("No structural process warnings.", run.stdout)

    def test_validation_rejects_misspelled_relation(self):
        with TemporaryDirectory() as directory:
            model = Path(directory) / "model.json"
            sample = json.loads(EXAMPLE.read_text())
            sample["links"][0]["relation"] = "inform"
            model.write_text(json.dumps(sample))
            run = self.run_workshop(model, "--audit-process")
            self.assertEqual(run.returncode, 1)
            self.assertIn("Unknown relation", run.stderr)

    def test_incomplete_flow_reports_review_items_without_blocking_generation(self):
        sample = json.loads(EXAMPLE.read_text())
        sample["links"] = [
            {"from": "V1", "to": "A1", "label": "related", "status": "confirmed",
             "relation": "concerns"},
            {"from": "C1", "to": "E1", "label": "superseded outcome", "status": "superseded"},
            {"from": "E2", "to": "E3", "label": "produces", "status": "confirmed"},
        ]
        with TemporaryDirectory() as directory:
            model = Path(directory) / "model.json"
            original = json.dumps(sample).encode()
            model.write_bytes(original)
            run = self.run_workshop(model, "--audit-process")
            self.assertEqual(run.returncode, 0, run.stderr)
            for warning in (
                "C1 — command has no recorded initiator",
                "C1 — command has no recorded outcome event",
                "A1 — actor has no linked command",
                "V1 — read model has no linked decision",
                "P1 — policy has no recorded triggering event",
                "P1 — policy has no resulting command",
                "E4 — no recorded process connection",
            ):
                with self.subTest(warning=warning):
                    self.assertIn(warning, run.stdout)
            self.assertEqual(model.read_bytes(), original)
            self.assertEqual(list(model.parent.iterdir()), [model])
            generate = self.run_workshop(model, "--")
            self.assertEqual(generate.returncode, 0, generate.stderr)
            self.assertTrue(model.with_name("board.html").exists())
            self.assertEqual(model.read_bytes(), original)

    def test_audit_flags_indirect_step_conflict_and_disconnected_fragments(self):
        cards = [
            {"id": key, "kind": kind, "text": key, "status": "proposed", "lane": "Assignment", **extra}
            for key, kind, extra in [
                ("A1", "actor", {}), ("C1", "command", {"step": 3}), ("E1", "event", {}),
                ("P1", "policy", {}), ("C2", "command", {}), ("E2", "event", {"step": 1}),
                ("A2", "actor", {}), ("C3", "command", {}),
            ]
        ]
        links = [{"from": a, "to": b, "label": "related", "status": "proposed"} for a, b in [
            ("A1", "C1"), ("C1", "E1"), ("E1", "P1"), ("P1", "C2"), ("C2", "E2"), ("A2", "C3"),
        ]]
        sample = dict(version=1, title="Assignment", stage="process-level",
                      focus="", next="", cards=cards, links=links)
        report = self.audit(sample)
        self.assertIn("C1 → E2 — flow conflicts with steps 3 → 1", report)
        self.assertIn("Assignment — disconnected process fragments", report)
        self.assertIn("A2", report)
        self.assertEqual(report, self.audit(dict(sample, links=links[::-1], cards=cards[::-1])))

    def test_audit_suggests_reviewing_sibling_outcomes_for_policy_coverage(self):
        sample = json.loads(EXAMPLE.read_text())
        sample["links"].append({"from": "C1", "to": "E2", "label": "decreases available amount",
                                "status": "confirmed", "relation": "produces"})
        report = self.audit(sample)
        self.assertIn("P1, C1, E2 — review whether this sibling outcome should trigger the policy", report)
        self.assertNotIn("P1, C1, E3", report)

    def test_explicit_sequence_is_distinguished_from_an_untyped_event_reference(self):
        sample = json.loads(EXAMPLE.read_text())
        cards = {card["id"]: card for card in sample["cards"]}
        cards["E1"].update(step=2, lane="Assignment")
        cards["E2"].update(step=1, lane="Balance")
        link = next(edge for edge in sample["links"] if edge["to"] == "E2")
        link["label"] = "Precedes according to an unconfirmed account"
        del link["relation"]
        self.assertNotIn("flow conflicts", self.audit(sample))
        link["relation"] = "precedes"
        self.assertIn("E1 → E2 — flow conflicts with steps 2 → 1", self.audit(sample))

    def test_temporal_and_external_entry_points_need_no_human_actor(self):
        kinds = [
            ("E1", "event", "Scheduled settlement time reached"),
            ("P1", "policy", "Settle eligible transactions at closing"),
            ("C1", "command", "Request settlement"),
            ("X1", "external", "Settlement service"),
            ("E2", "event", "Settlement completed"),
        ]
        cards = [{"id": key, "kind": kind, "text": text, "status": "proposed"} for key, kind, text in kinds]
        links = [{"from": a, "to": b, "label": "related", "status": "proposed"}
                 for a, b in [("E1", "P1"), ("P1", "C1"), ("C1", "X1"), ("X1", "E2")]]
        sample = dict(version=1, title="Closing settlement", stage="process-level",
                      focus="", next="", cards=cards, links=links)
        self.assertIn("No structural process warnings.", self.audit(sample))
