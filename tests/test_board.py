"""Run from the repository root with python3 -m unittest discover -s tests."""
from html import escape
from pathlib import Path
import re
import sys
import unittest

SKILLS = Path(__file__).resolve().parents[1] / "skills"
sys.path.insert(0, str(SKILLS / "big-picture" / "scripts"))
from board_view import KINDS, STATUS, render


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
