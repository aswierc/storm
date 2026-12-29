"""Run from the repository root with python3 -m unittest discover -s tests."""
from base64 import b64encode
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.etree.ElementTree import TreeBuilder

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
INSTALLER = ROOT / "tools/install_skills.py"
sys.path[:0] = [str(ROOT / "board"), str(ROOT / "storm")]
NO_STORM_HOME = {key: value for key, value in os.environ.items() if key != "STORM_HOME"}
from board_view import KINDS, STATUS, render


PICKUP_ORDERS = r'''{
  "version": 1, "title": "Order pickup", "stage": "process-level",
  "focus": "H1 · E2", "next": "Who sets the limit?",
  "cards": [
    {"id":"E2","kind":"event","text":"Pickup order released","status":"proposed","lane":"Pickup","step":10},
    {"id":"H1","kind":"hotspot","text":"Cart quantity < 5 items? 📦","status":"open","lane":"Pickup"},
    {"id":"E1","kind":"event","text":"Pickup preference recorded","status":"proposed","lane":"Pickup","step":2},
    {"id":"E3","kind":"event","text":"Parcel shipped","status":"proposed","lane":"Delivery & <Parcel> \"EU\"","step":10},
    {"id":"C1","kind":"command","text":"Release pickup order","status":"proposed","lane":"Pickup","step":10},
    {"id":"A1","kind":"actor","text":"Shopper","status":"proposed","step":2},
    {"id":"T1","kind":"term","text":"Pickup window","status":"proposed"}
  ],
  "links": [{"from":"H1","to":"E2","label":"concerns","status":"open"}]
}'''


class BoardHTML(HTMLParser):
    """Keep the rendered structure without depending on attribute order."""

    def __init__(self, page):
        super().__init__()
        self.tree = TreeBuilder()
        self.feed(page)
        self.close()
        self.root = self.tree.close()

    def handle_starttag(self, tag, attrs):
        self.tree.start(tag, dict(attrs))
        if tag in ("area", "base", "br", "col", "embed", "hr", "img", "input", "link",
                   "meta", "param", "source", "track", "wbr"):
            self.tree.end(tag)

    def handle_startendtag(self, tag, attrs):
        self.tree.start(tag, dict(attrs))
        self.tree.end(tag)

    def handle_endtag(self, tag):
        self.tree.end(tag)

    def handle_data(self, text):
        self.tree.data(text)


def by_class(node, name, tag=None):
    return [e for e in node.iter(tag) if name in e.get("class", "").split()]


class BoardTest(unittest.TestCase):
    def board(self, focus, ids=()):
        cards = [dict(id=key, kind="event", text="An order was packed", status="proposed")
                 for key in ids]
        return render(dict(title="Pickups", stage="big-picture", cards=cards,
                           links=[], focus=focus, next="Who decides?"))

    def test_focus_links_only_complete_known_ids(self):
        page = self.board("E1 · E10, X-2_a / E1 · E100 XE1 E1_more", ["E10", "E1", "X-2_a"])
        root = BoardHTML(page).root
        context = root.find(".//*[@id='context-panel']")
        links = [(a.get("href"), a.text) for a in context.iter("a")]
        self.assertEqual(links, [("#card-E1", "E1"), ("#card-E10", "E10"),
                                 ("#card-X-2_a", "X-2_a"), ("#card-E1", "E1")])
        for anchor, key in links:
            self.assertEqual(root.find(f".//*[@id='{anchor[1:]}']").get("data-id"), key)
        self.assertEqual(json.loads(root.find(".//*[@id='board-data']").text)["focusIds"],
                         ["E1", "E10", "X-2_a"])

    def test_unmatched_text_is_preserved_and_escaped(self):
        text = 'No match · H5 & <b>"test"</b>'
        self.assertIn(escape(text), self.board(text))

    def test_workshop_header_displays_only_the_title_and_current_stage(self):
        model = json.loads(PICKUP_ORDERS)
        model["title"] = 'Pickup & early delivery <pilot> "A"'
        model["paused"] = {"design-level": "Revisit the notification rule"}
        root = BoardHTML(render(model)).root
        workshop, = by_class(root, "workshop")
        self.assertEqual(workshop.tag, "div")
        self.assertEqual(
            [(child.get("class"), child.text, len(child)) for child in workshop],
            [("workshop-title", model["title"], 0), ("workshop-stage", "Process Level", 0)],
        )

    def test_view_controls_and_offline_script_on_an_unscheduled_board(self):
        page = self.board("E1", ["E1", "E2"])
        root = BoardHTML(page).root
        self.assertIn("hidden", root.find(".//*[@id='timeline']").attrib)
        self.assertCountEqual([note.get("data-id") for note in by_class(root, "note", "article")],
                              ["E1", "E2"])
        self.assertIsNotNone(root.find(".//*[@id='backlog']"))
        self.assertNotIn("hidden", root.find(".//*[@id='go-backlog']").attrib)
        self.assertEqual(root.find(".//*[@id='zoom-level']").text, "100%")
        for button in ("zoom-in", "zoom-out", "fit-board", "reset-view", "go-focus"):
            self.assertEqual(root.find(f".//*[@id='{button}']").tag, "button")
        self.assertIsNone(root.find(".//*[@id='compact']"))
        self.assertEqual(root.find(".//*[@id='focus-mode']").get("aria-pressed"), "false")
        self.assertEqual(root.find(".//*[@id='hide-resolved']").get("type"), "checkbox")
        data, script = root.findall(".//script")
        self.assertEqual(data.get("type"), "application/json")
        self.assertTrue(all("src" not in tag.attrib for tag in (data, script)))
        self.assertFalse(root.findall(".//link"))
        digest = b64encode(sha256(script.text.encode()).digest()).decode()
        csp = root.find(".//meta[@http-equiv='Content-Security-Policy']").get("content")
        self.assertIn("default-src 'none'", csp)
        self.assertIn(f"script-src 'sha256-{digest}'", csp)

    def test_v1_cards_keep_their_lanes_and_explicit_steps(self):
        model = json.loads(PICKUP_ORDERS)
        root = BoardHTML(render(model)).root
        self.assertEqual(model, json.loads(PICKUP_ORDERS))
        payload = json.loads(root.find(".//*[@id='board-data']").text)
        self.assertEqual(payload["cards"], model["cards"])
        self.assertEqual(payload["links"], model["links"])
        notes = {note.get("data-id"): note for note in by_class(root, "note", "article")}
        self.assertEqual(set(notes), {card["id"] for card in model["cards"]})

        def pixel(element, property_name):
            return int(re.search(rf"(?:^|;){property_name}:(\d+)px", element.get("style"))[1])

        by_step = {int(step.get("data-step")): step for step in by_class(root, "step")}
        self.assertEqual(list(by_step), [2, 10])
        by_lane = {lane.get("data-lane"): lane for lane in by_class(root, "lane")}
        self.assertEqual(set(by_lane), {"Pickup", 'Delivery & <Parcel> "EU"', ""})
        backlog_top = pixel(root.find(".//*[@id='backlog']"), "top")
        for card in model["cards"]:
            note = notes[card["id"]]
            x, y = int(note.get("data-x")), int(note.get("data-y"))
            if "step" in card:
                step = by_step[card["step"]]
                lane = by_lane[card.get("lane", "")]
                self.assertLessEqual(pixel(step, "left"), x)
                self.assertLess(x, pixel(step, "left") + pixel(step, "width"))
                self.assertLessEqual(pixel(lane, "top"), y)
                self.assertLess(y, pixel(lane, "top") + pixel(lane, "height"))
                self.assertLess(y, backlog_top)
            else:
                self.assertGreater(y, backlog_top)

    def test_hostile_text_remains_data_in_html_and_in_payload(self):
        value = '</ScRiPt><script>alert("fiction")</script><img src=x>'
        model = json.loads(PICKUP_ORDERS)
        for field in ("title", "focus", "next"):
            model[field] = value
        model["paused"] = {"design-level": value}
        model["cards"][0].update(text=value, note=value, source=value, lane=value)
        model["links"][0]["label"] = value
        page = render(model)
        root = BoardHTML(page).root
        self.assertEqual(len(root.findall(".//script")), 2)
        self.assertEqual(root.findall(".//img"), [])
        self.assertEqual(root.find(".//title").text, value)
        payload = json.loads(root.find(".//*[@id='board-data']").text)
        self.assertEqual(payload["cards"], model["cards"])
        self.assertEqual(payload["links"], model["links"])

    def test_every_installed_skill_regenerates_identical_views_without_rewriting_v1_json(self):
        expected = None
        with TemporaryDirectory() as work:
            installation = Path(work) / "installation"
            subprocess.run([sys.executable, "-B", INSTALLER, "--dest", installation], cwd=work,
                           check=True, stdout=subprocess.DEVNULL)
            renderer = installation / ".storm-runtime/board/board_view.py"
            original = renderer.read_bytes()
            subprocess.run([sys.executable, "-B", INSTALLER, "--dest", installation, "--no-board",
                            "process-level"], cwd=work, check=True, stdout=subprocess.DEVNULL)
            self.assertEqual(renderer.read_bytes(), original)
            self.assertEqual(len(list(installation.rglob("board_view.py"))), 1)
            for skill in sorted(SKILLS.glob("*/SKILL.md")):
                with self.subTest(skill=skill.parent.name):
                    installed = installation / skill.parent.name
                    workshop = Path(work) / skill.parent.name
                    workshop.mkdir()
                    model = workshop / "model.json"
                    model.write_bytes(PICKUP_ORDERS.encode())
                    script = installed / "scripts/workshop.py"
                    subprocess.run([sys.executable, "-B", script, model, "--check"], cwd=work,
                                   env=NO_STORM_HOME, check=True, stdout=subprocess.DEVNULL)
                    self.assertFalse(model.with_name("board.html").exists())
                    for _ in range(2):
                        subprocess.run([sys.executable, "-B", script, model], cwd=work, env=NO_STORM_HOME,
                                       check=True, stdout=subprocess.DEVNULL)
                        self.assertEqual(model.read_bytes(), PICKUP_ORDERS.encode())
                        views = tuple(model.with_name(name).read_bytes() for name in ("board.html", "model.md"))
                        if expected is None:
                            expected = views
                        self.assertEqual(views, expected)
                        self.assertIn(b"```mermaid", views[1])

    def test_legend_also_works_on_an_empty_board(self):
        page = self.board("")
        root = BoardHTML(page).root
        legend, = by_class(root, "legend", "details")
        status, = by_class(root, "board-status")
        toolbar, = by_class(root, "toolbar", "nav")
        help_panel, = by_class(toolbar, "help", "details")
        self.assertIn(legend, list(status.iter("details")))
        self.assertNotIn(legend, list(toolbar.iter("details")))
        self.assertNotIn("open", legend.attrib)
        self.assertIn("Legend", "".join(legend.find("summary").itertext()))
        self.assertEqual(help_panel.find("summary").get("aria-label"), "Help")
        self.assertIn("Drag the board to pan", "".join(help_panel.itertext()))
        self.assertNotIn("hidden", root.find(".//*[@id='empty']").attrib)
        self.assertIn("hidden", root.find(".//*[@id='go-backlog']").attrib)
        legend_text = "".join(legend.itertext())
        kinds = {button.get("data-legend-kind"): button for button in legend.iter("button")}
        self.assertEqual(set(kinds), set(KINDS))
        for kind, (label, color) in KINDS.items():
            self.assertIn(label, legend_text)
            self.assertEqual(kinds[kind].find("code").get("style"), f"background:{color}")
        for status in STATUS.values():
            self.assertIn(status, legend_text)

    def test_prefix_and_core_install_work_without_html_renderer(self):
        with TemporaryDirectory() as work:
            installation = Path(work) / "skills"
            command = [sys.executable, "-B", INSTALLER, "--dest", installation,
                       "--prefix", "example-", "--no-board"]
            subprocess.run([*command, "process-level"], cwd=work, check=True, stdout=subprocess.DEVNULL)
            installed = installation / "example-process-level"
            self.assertIn("name: example-process-level", (installed / "SKILL.md").read_text())
            self.assertIn("$example-process-level", (installed / "agents/openai.yaml").read_text())
            self.assertFalse((installation / ".storm-runtime/board").exists())
            self.assertFalse((installation / "example-big-picture").exists())

            model = Path(work) / "model.json"
            model.write_text(PICKUP_ORDERS, encoding="utf-8")
            script = installed / "scripts/workshop.py"
            for args in [["--check"], ["--audit-process"], ["--no-board"]]:
                subprocess.run([sys.executable, "-B", script, model, *args], cwd=work, env=NO_STORM_HOME,
                               check=True, stdout=subprocess.DEVNULL)
            self.assertTrue(model.with_name("model.md").exists())
            self.assertFalse(model.with_name("board.html").exists())
            self.assertEqual(model.read_bytes(), PICKUP_ORDERS.encode())

            subprocess.run([*command, "big-picture"], cwd=work, check=True, stdout=subprocess.DEVNULL)
            self.assertTrue((installation / "example-big-picture/SKILL.md").exists())
            self.assertTrue(script.exists())

    def test_installation_preserves_unmanaged_files_and_refuses_changed_managed_files(self):
        with TemporaryDirectory() as work:
            installation = Path(work)
            command = [sys.executable, "-B", INSTALLER, "--dest", installation, "process-level"]
            subprocess.run(command, cwd=work, check=True, stdout=subprocess.DEVNULL)
            skill = installation / "process-level"
            custom_file = skill / "custom.md"
            custom_file.write_text("Personal note", encoding="utf-8")
            subprocess.run(command, cwd=work, check=True, stdout=subprocess.DEVNULL)
            self.assertEqual(custom_file.read_text(), "Personal note")

            manifest = installation / ".storm-runtime/installed.json"
            snapshot = manifest.read_bytes()
            guide = skill / "SKILL.md"
            guide.write_text("Custom instructions", encoding="utf-8")
            result = subprocess.run(command, cwd=work, text=True, capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("Local file has changes", result.stderr)
            self.assertEqual(guide.read_text(), "Custom instructions")
            self.assertEqual(manifest.read_bytes(), snapshot)

    def test_installed_skills_share_one_board_implementation(self):
        tool = SKILLS.parent / "tools/sync_board.py"
        subprocess.run([sys.executable, "-B", tool, "--check"], check=True)
