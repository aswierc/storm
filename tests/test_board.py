"""Run from the repository root with python3 -m unittest discover -s tests."""
from base64 import b64encode
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from shutil import copytree
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.etree.ElementTree import TreeBuilder

SKILLS = Path(__file__).resolve().parents[1] / "skills"
sys.path.insert(0, str(SKILLS / "big-picture" / "scripts"))
from board_view import KINDS, STATUS, render


RENEWALS = r'''{
  "version": 1, "title": "Term deposit renewal", "stage": "process-level",
  "focus": "H1 · E2", "next": "Who sets the limit?",
  "cards": [
    {"id":"E2","kind":"event","text":"Deposit renewed","status":"proposed","lane":"Renewal","step":10},
    {"id":"H1","kind":"hotspot","text":"Limit < €50?","status":"open","lane":"Renewal"},
    {"id":"E1","kind":"event","text":"Instruction recorded","status":"proposed","lane":"Renewal","step":2},
    {"id":"E3","kind":"event","text":"Interest credited","status":"proposed","lane":"Interest & <FX> \"EU\"","step":10},
    {"id":"C1","kind":"command","text":"Renew deposit","status":"proposed","lane":"Renewal","step":10},
    {"id":"A1","kind":"actor","text":"Holder","status":"proposed","step":2},
    {"id":"T1","kind":"term","text":"Maturity","status":"proposed"}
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
        cards = [dict(id=key, kind="event", text="A term opened", status="proposed")
                 for key in ids]
        return render(dict(title="Renewals", stage="big-picture", cards=cards,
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
        model = json.loads(RENEWALS)
        model["title"] = 'Renewals & early payouts <pilot> "A"'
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
        model = json.loads(RENEWALS)
        root = BoardHTML(render(model)).root
        self.assertEqual(model, json.loads(RENEWALS))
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
        self.assertEqual(set(by_lane), {"Renewal", 'Interest & <FX> "EU"', ""})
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
        model = json.loads(RENEWALS)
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

    def test_every_standalone_skill_regenerates_identical_views_without_rewriting_v1_json(self):
        expected = None
        with TemporaryDirectory() as work:
            for skill in sorted(SKILLS.glob("*/SKILL.md")):
                with self.subTest(skill=skill.parent.name):
                    standalone = Path(work) / skill.parent.name
                    copytree(skill.parent, standalone)
                    model = standalone / "model.json"
                    model.write_bytes(RENEWALS.encode())
                    script = standalone / "scripts/workshop.py"
                    subprocess.run([sys.executable, "-B", script, model, "--check"], check=True,
                                   stdout=subprocess.DEVNULL)
                    self.assertFalse(model.with_name("board.html").exists())
                    for _ in range(2):
                        subprocess.run([sys.executable, "-B", script, model], check=True,
                                       stdout=subprocess.DEVNULL)
                        self.assertEqual(model.read_bytes(), RENEWALS.encode())
                        views = tuple(model.with_name(name).read_bytes() for name in ("board.html", "model.md"))
                        if expected is None:
                            expected = views
                        self.assertEqual(views, expected)
                        self.assertIn(b"```mermaid", views[1])

    def test_legend_also_works_on_an_empty_board(self):
        page = self.board("")
        root = BoardHTML(page).root
        legend, = by_class(root, "legend", "details")
        self.assertIn("Legend", "".join(legend.find("summary").itertext()))
        self.assertNotIn("hidden", root.find(".//*[@id='empty']").attrib)
        self.assertIn("hidden", root.find(".//*[@id='go-backlog']").attrib)
        legend_text = "".join(legend.itertext())
        colors = {code.get("style") for code in legend.iter("code")}
        for label, color in KINDS.values():
            self.assertIn(label, legend_text)
            self.assertIn(f"background:{color}", colors)
        for status in STATUS.values():
            self.assertIn(status, legend_text)

    def test_standalone_skills_share_one_board_implementation(self):
        tool = SKILLS.parent / "tools/sync_board.py"
        subprocess.run([sys.executable, "-B", tool, "--check"], check=True)
