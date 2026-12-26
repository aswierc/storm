"""Run from the repository root with python3 -m unittest discover -s tests."""
from base64 import b64encode
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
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


def card_ids(node):
    return sorted(by_class(card, "type")[0].find(".//b").text for card in node.iter("article"))


class BoardTest(unittest.TestCase):
    def board(self, focus, ids=()):
        cards = [dict(id=key, kind="event", text="A term opened", status="proposed")
                 for key in ids]
        return render(dict(title="Renewals", stage="big-picture", cards=cards,
                           links=[], focus=focus, next="Who decides?"))

    def test_focus_links_only_complete_known_ids(self):
        page = self.board("E1 · E10, X-2_a / E1 · E100 XE1 E1_more", ["E10", "E1", "X-2_a"])
        intro = page.split("</header>")[0]
        links = re.findall(r'<a href="#([^"]+)"[^>]*>([^<]+)</a>', intro)
        self.assertEqual([key for _, key in links], ["E1", "E10", "X-2_a", "E1"])
        for anchor, key in links:
            card = page.split(f'<article id="{anchor}"')[1].split("</article>")[0]
            self.assertIn(f"<b>{key}</b>", card)

    def test_unmatched_text_is_preserved_and_escaped(self):
        text = 'No match · H5 & <b>"test"</b>'
        self.assertIn(escape(text), self.board(text))

    def test_view_controls_and_offline_script_on_an_unscheduled_board(self):
        page = self.board("E1", ["E1", "E2"])
        root = BoardHTML(page).root
        self.assertIn("hidden", root.find(".//*[@id='timeline']").attrib)
        self.assertEqual(card_ids(root.find(".//*[@id='backlog']")), ["E1", "E2"])
        options = root.findall(".//select[@id='zoom']/option")
        self.assertEqual([o.get("value") for o in options if "selected" in o.attrib], ["100"])
        self.assertTrue({"25", "50", "75", "fit"} <= {o.get("value") for o in options})
        for button in ("compact", "focus-mode", "hide-resolved"):
            self.assertEqual(root.find(f".//button[@id='{button}']").get("aria-pressed"), "false")
        script = root.find(".//script")
        self.assertNotIn("src", script.attrib)
        digest = b64encode(sha256(script.text.encode()).digest()).decode()
        self.assertIn(f"script-src 'sha256-{digest}'", page)

    def test_v1_cards_keep_their_lanes_and_explicit_steps(self):
        model = json.loads(RENEWALS)
        root = BoardHTML(render(model)).root
        self.assertEqual(model, json.loads(RENEWALS))
        self.assertEqual(card_ids(root), sorted(c["id"] for c in model["cards"]))
        backlog = root.find(".//*[@id='backlog']")
        self.assertIsNotNone(backlog)
        self.assertEqual(card_ids(backlog), ["H1", "T1"])

        interest = 'Interest & <FX> "EU"'
        timeline = root.find(".//*[@id='timeline']")
        self.assertIsNotNone(timeline)
        self.assertEqual(card_ids(timeline), ["A1", "C1", "E1", "E2", "E3"])
        lanes = by_class(timeline, "lane", "section")
        self.assertCountEqual([lane.get("data-lane") for lane in lanes], ["Renewal", interest, ""])
        cells = {}
        for lane in lanes:
            name = lane.get("data-lane")
            headings = ["".join(h.itertext()).strip() for h in lane.iter() if h.tag in ("h2", "h3")]
            self.assertTrue(any(text and name in text for text in headings), name)
            cells[name] = [(cell.get("data-step"), card_ids(cell)) for cell in by_class(lane, "cell")]
        self.assertEqual(cells, {
            "Renewal": [("2", ["E1"]), ("10", ["C1", "E2"])],
            interest: [("10", ["E3"])],
            "": [("2", ["A1"])],
        })

    def test_cli_regenerates_views_without_rewriting_v1_json(self):
        script = SKILLS / "big-picture" / "scripts" / "workshop.py"
        with TemporaryDirectory() as work:
            model = Path(work) / "model.json"
            model.write_bytes(RENEWALS.encode())
            for _ in range(2):
                subprocess.run([sys.executable, "-B", script, model], check=True, stdout=subprocess.DEVNULL)
                self.assertEqual(model.read_bytes(), RENEWALS.encode())
            self.assertTrue(model.with_name("board.html").is_file())
            self.assertTrue(model.with_name("model.md").is_file())

    def test_legend_also_works_on_an_empty_board(self):
        page = self.board("")
        self.assertIn('<details class="legend"><summary>Legend</summary>', page)
        legend = page.split("<summary>Legend</summary>")[1].split("</details>")[0]
        for label, color in KINDS.values():
            self.assertIn(label, legend)
            self.assertIn(color, legend)
        for status in STATUS.values():
            self.assertIn(status, legend)

    def test_standalone_skills_share_one_board_format(self):
        for relative in ("scripts/board_view.py", "references/workshop.md"):
            expected = (SKILLS / "big-picture" / relative).read_bytes()
            for skill in SKILLS.glob("*/SKILL.md"):
                self.assertEqual((skill.parent / relative).read_bytes(), expected, skill.parent.name)
