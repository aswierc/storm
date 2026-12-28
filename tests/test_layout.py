from copy import deepcopy
from itertools import combinations
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "board"), str(ROOT / "storm")]
from board_layout import CARD_H, CARD_W, layout, stage_layouts


def card(key, kind="event", *, lane=None, step=None):
    entry = {"id": key, "kind": kind, "status": "proposed", "text": "Pickup preference recorded"}
    if lane is not None:
        entry["lane"] = lane
    if step is not None:
        entry["step"] = step
    return entry


def link(source, target):
    return {"from": source, "to": target, "label": "concerns", "status": "confirmed"}


class LayoutTest(unittest.TestCase):
    def test_explicit_steps_align_across_lanes_and_preserve_numbering(self):
        cards = [
            card("E1", lane="Pickup", step=20),
            card("E2", lane="Delivery", step=20),
            card("E3", step=3),
            card("E4", lane="Delivery", step=3),
        ]
        before = deepcopy(cards)
        plan = layout(cards, [link("E1", "E4")])
        self.assertEqual(cards, before)
        self.assertEqual(plan, layout(cards, [link("E1", "E4")]))
        self.assertEqual([step for step, _, _ in plan.steps], [3, 20])
        self.assertEqual(plan.positions["E1"][0], plan.positions["E2"][0])
        self.assertEqual(plan.positions["E3"][0], plan.positions["E4"][0])
        self.assertLess(plan.positions["E4"][0], plan.positions["E2"][0])
        self.assertNotEqual(plan.positions["E1"][1], plan.positions["E2"][1])
        self.assertIsNone(plan.backlog_y)

    def test_append_fills_available_space_without_moving_existing_cards(self):
        cards = [
            card("E1", step=1),
            card("C1", "command", step=1),
            card("E2", step=2),
            card("G1", "aggregate", step=2),
            card("I1", "invariant", step=2),
            card("E3", lane="Delivery", step=1),
            card("C2", "command", lane="Delivery", step=1),
            card("H2", "hotspot", lane="Delivery", step=1),
        ]
        original = layout(cards, [])
        updated = layout(cards + [card("H1", "hotspot", step=1)], [link("E1", "H1")])
        self.assertEqual(original.positions, {
            key: updated.positions[key] for key in original.positions
        })
        event, hotspot = updated.positions["E1"], updated.positions["H1"]
        self.assertEqual(event[0], hotspot[0])
        self.assertLess(hotspot[1] - event[1], 2 * CARD_H)

    def test_dense_steps_use_multiple_columns_without_collisions(self):
        cards = [card(f"E{i}", step=1) for i in range(60)]
        cards.extend([card("E100", step=2), card("E101", lane="Delivery", step=2)])
        plan = layout(cards, [])
        positions = [position for key, position in plan.positions.items() if key not in {"E100", "E101"}]
        self.assertGreater(len({x for x, _ in positions}), 1)
        self.assertLessEqual(len({y for _, y in positions}), 6)
        self.assertEqual(plan.positions["E100"][0], plan.positions["E101"][0])
        for (x1, y1), (x2, y2) in combinations(plan.positions.values(), 2):
            self.assertTrue(abs(x1 - x2) >= CARD_W or abs(y1 - y2) >= CARD_H)
        for x, y in plan.positions.values():
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(x + CARD_W, plan.width)
            self.assertLessEqual(y + CARD_H, plan.height)

    def test_unordered_card_stays_in_backlog_even_with_a_timeline_link(self):
        cards = [
            card("E1", lane="Pickup", step=1),
            card("H1", "hotspot", lane="Pickup"),
            card("H2", "hotspot", lane="Pickup"),
            card("B1", "context"),
        ]
        links = [link("H1", "E1"), link("H2", "H1"), link("H1", "H2")]
        state = deepcopy((cards, links))
        plan = layout(cards, links)
        self.assertEqual((cards, links), state)
        self.assertGreater(plan.backlog_y, plan.positions["E1"][1] + CARD_H)
        self.assertEqual([lane for lane, *_ in plan.groups], ["Pickup", ""])
        self.assertEqual(plan.positions["H1"][1], plan.positions["H2"][1])
        self.assertNotEqual(plan.positions["H1"][0], plan.positions["H2"][0])

    def test_backlog_only_and_empty_boards_have_finite_bounds(self):
        empty = layout([], [])
        self.assertGreater(empty.width, 0)
        self.assertGreater(empty.height, 0)
        self.assertFalse(empty.steps or empty.lanes or empty.positions)
        self.assertIsNone(empty.backlog_y)
        plan = layout([card(f"E{i}") for i in range(30)], [])
        self.assertFalse(plan.steps or plan.lanes)
        self.assertIsNotNone(plan.backlog_y)
        self.assertGreater(len({x for x, _ in plan.positions.values()}), 1)
        self.assertGreater(len({y for _, y in plan.positions.values()}), 1)

    def test_hotspot_stays_near_its_event_in_a_dense_step(self):
        cards = [card(f"E{i}", step=1) for i in range(24)]
        cards.append(card("H1", "hotspot", step=1))
        plan = layout(cards, [link("H1", "E0")])
        ex, ey = plan.positions["E0"]
        hx, hy = plan.positions["H1"]
        self.assertLessEqual(abs(ex - hx), CARD_W * 1.1)
        self.assertLessEqual(abs(ey - hy), CARD_H * 1.1)

    def test_large_backlog_fans_out_into_compact_groups(self):
        cards = [card(f"E{i}") for i in range(300)]
        plan = layout(cards, [])
        self.assertGreater(len({x for x, _ in plan.positions.values()}), 12)
        self.assertLess(len({y for _, y in plan.positions.values()}), 20)
        self.assertEqual(len(plan.positions), 300)

    def test_process_links_organize_fragments_without_changing_big_picture(self):
        cards = [
            card("E1", lane="Pickup", step=3),
            card("E2", lane="Delivery", step=7),
            card("C1", "command", lane="Intake"),
            card("H1", "hotspot"),
            card("E3"),
        ]
        links = [link("C1", "E1"), link("H1", "C1"), link("E3", "E1")]
        original = deepcopy((cards, links))

        plans = stage_layouts(cards, links)
        process, big_picture = plans["process"], plans["big-picture"]

        self.assertEqual((cards, links), original)
        self.assertFalse(process.steps)
        self.assertFalse(process.backlog_ids)
        self.assertEqual(process.flow, {0: "flow", 2: "reference"})
        self.assertEqual([step for step, _, _ in big_picture.steps], [3, 7])
        self.assertEqual(big_picture.backlog_ids, ["H1", "E3"])
        ex, ey = process.positions["E1"]
        cx, cy = process.positions["C1"]
        self.assertLess(cx, ex)
        self.assertEqual(cy + process.sizes["C1"][1] // 2, ey + process.sizes["E1"][1] // 2)

    def test_design_frames_include_direct_links_and_set_shared_cards_apart(self):
        cards = [
            card("G1", "aggregate"),
            card("G2", "aggregate"),
            card("I1", "invariant"),
            card("I2", "invariant"),
            card("I3", "invariant"),
            card("C1", "command", step=3),
        ]
        links = [link("G1", "I1"), link("I3", "G1"), link("G2", "I3"), link("I1", "C1")]
        design = stage_layouts(cards, links)["design"]

        def contains(frame, key):
            px, py = design.positions[key]
            x, y, w, h = frame
            return x <= px < x + w and y <= py < y + h

        self.assertTrue(contains(design.boundaries["G1"], "I1"))
        self.assertFalse(contains(design.boundaries["G2"], "I1"))
        self.assertEqual(set(design.backlog_ids), {"I2", "C1"})
        self.assertTrue(any(label == "Shared rules" and contains(frame, "I3")
                            for label, *frame in design.frames))
        self.assertFalse(design.steps or design.lanes)

    def test_design_aligns_explicit_outcomes_and_places_policy_between_aggregates(self):
        cards = [
            card("G2", "aggregate"), card("G1", "aggregate"), card("C1", "command", step=20),
            card("E2"), card("E1", step=1), card("C2", "command"), card("P1", "policy"),
            card("R1", "requirement"), card("I1", "invariant"), card("E3"),
        ]
        links = [link(a, b) for a, b in [
            ("C1", "G1"), ("G1", "E1"), ("C1", "E1"), ("E1", "P1"), ("P1", "C2"),
            ("C2", "G2"), ("G2", "E2"), ("C2", "E2"), ("C1", "R1"), ("G1", "I1"),
        ]]
        original = deepcopy((cards, links))
        design = stage_layouts(cards, links)["design"]
        self.assertEqual((cards, links), original)
        self.assertEqual(design.rules, ["R1"])
        self.assertEqual(design.backlog_ids, ["E3"])
        points = design.positions
        chain = ["C1", "R1", "G1", "E1", "P1", "C2", "G2", "E2"]
        self.assertEqual([points[key][0] for key in chain], sorted({points[key][0] for key in chain}))
        self.assertEqual(points["C1"][1], points["E1"][1])
        def center_y(key):
            return points[key][1] + design.sizes[key][1] // 2

        self.assertEqual(center_y("C1"), center_y("R1"))
        self.assertEqual(center_y("E1"), center_y("P1"))
        self.assertEqual(center_y("P1"), center_y("C2"))
        self.assertGreater(design.sizes["G1"][0], design.sizes["C1"][0])
        self.assertLess(design.main_size[1], design.backlog_y)

    def test_design_without_aggregates_groups_command_rules_and_outcomes(self):
        cards = [card("C1", "command"), card("C2", "command"), card("E1"),
                 card("E2"), card("I1", "invariant"), card("R1", "requirement")]
        links = [link(a, b) for a, b in [
            ("C1", "E1"), ("C1", "R1"), ("C1", "I1"), ("C2", "I1"), ("E2", "C1"),
        ]]
        design = stage_layouts(cards, links)["design"]
        self.assertFalse(design.boundaries)
        self.assertEqual(design.backlog_ids, ["E2"])
        self.assertEqual(design.positions["C1"][1], design.positions["E1"][1])
        self.assertLess(design.positions["C1"][0], design.positions["R1"][0])
        self.assertLess(design.positions["R1"][0], design.positions["E1"][0])
        self.assertEqual(len(design.frames), 3)

    def test_design_reserves_shelf_space_for_connected_groups(self):
        cards = [card(f"C{i}", "command") for i in range(6)]
        cards += [card(f"E{i}") for i in range(6)]
        cards += [card("P1", "policy"), card("R1", "requirement")]
        links = [link(f"C{i}", f"E{i}") for i in range(6)]
        links += [link("C3", "R1"), link("E3", "P1"), link("P1", "C5")]
        design = stage_layouts(cards, links)["design"]

        def center(key):
            x, y = design.positions[key]
            return x, y + design.sizes[key][1] // 2

        event, policy, command = (center(key) for key in ("E3", "P1", "C5"))
        self.assertLess(event[0], policy[0])
        self.assertLess(policy[0], command[0])
        self.assertEqual(event[1], policy[1])
        self.assertEqual(policy[1], command[1])

    def test_design_large_independent_groups_use_more_than_one_column(self):
        cards, links = [], []
        for index in range(14):
            root = f"G{index}"
            cards.append(card(root, "aggregate"))
            for ordinal in range(7):
                prefix = f"{index}_{ordinal}"
                command, rule, event = "C" + prefix, "R" + prefix, "E" + prefix
                cards.extend([card(command, "command"), card(rule, "requirement"), card(event)])
                links.extend([link(command, root), link(root, event), link(command, rule), link(command, event)])
                cards.extend([card("A" + prefix, "actor"), card("X" + prefix, "external")])
                links.extend([link("A" + prefix, command), link(event, "X" + prefix)])
        design = stage_layouts(cards, links)["design"]
        self.assertGreater(len({x for x, _, _, _ in design.boundaries.values()}), 1)
        self.assertLess(design.main_size[1], 3 * design.main_size[0])

    def test_design_cycles_keep_every_card_once(self):
        cards = [card(key, kind) for key, kind in [
            ("G1", "aggregate"), ("G2", "aggregate"), ("C1", "command"), ("C2", "command"),
            ("E1", "event"), ("E2", "event"), ("P1", "policy"), ("P2", "policy"),
        ]]
        links = [link(a, b) for a, b in [
            ("C1", "G1"), ("G1", "E1"), ("E1", "P1"), ("P1", "C2"),
            ("C2", "G2"), ("G2", "E2"), ("E2", "P2"), ("P2", "C1"),
        ]]
        design = stage_layouts(cards, links)["design"]
        self.assertEqual(design, stage_layouts(cards, links[::-1])["design"])
        self.assertEqual(set(design.positions), {card["id"] for card in cards})
        self.assertFalse(design.backlog_ids)

    def test_design_keeps_input_and_output_roles_when_labels_or_timeline_fields_change(self):
        cards = [
            card("G1", "aggregate"), card("C1", "command", lane="Pickup", step=20),
            card("E1", step=1), card("X1", "external"), card("X2", "external"),
            card("A1", "actor"), card("V1", "read-model"),
        ]
        links = [link(a, b) for a, b in [
            ("C1", "G1"), ("G1", "E1"), ("X1", "E1"), ("E1", "X2"),
            ("V1", "A1"), ("A1", "C1"), ("E1", "V1"),
        ]]
        design = stage_layouts(cards, links)["design"]
        self.assertLess(design.positions["X1"][0], design.positions["C1"][0])
        self.assertLess(design.positions["E1"][0], design.positions["X2"][0])
        self.assertLess(design.positions["A1"][0], design.positions["C1"][0])
        self.assertLess(design.positions["V1"][0], design.positions["C1"][0])
        self.assertGreater(design.sizes["V1"][1], design.sizes["C1"][1])
        updated_cards = [dict(card, lane="Changed", step=9) for card in cards]
        updated_links = [dict(edge, label="A different workshop wording") for edge in links]
        self.assertEqual(design, stage_layouts(updated_cards, updated_links)["design"])

    def test_design_keeps_a_rule_only_boundary_centered_and_non_overlapping(self):
        cards = [card("G1", "aggregate")] + [card(f"I{i}", "invariant") for i in range(13)]
        links = [link("G1", rule["id"]) for rule in cards[1:]]
        design = stage_layouts(cards, links)["design"]
        self.assertEqual(len(design.positions), len(cards))
        self.assertEqual(design.backlog_ids, [])
        self.assertLess(design.positions["I5"][1], design.positions["G1"][1])
        self.assertLess(design.positions["G1"][1], design.positions["I6"][1])
        x, y, width, height = design.boundaries["G1"]
        for key, (px, py) in design.positions.items():
            w, h = design.sizes[key]
            self.assertTrue(x < px < px + w < x + width)
            self.assertTrue(y < py < py + h < y + height)

    def test_context_view_has_no_content_without_a_bounded_context(self):
        cards = [card("X1", "external"), card("T1", "term"), card("E1", step=3)]
        self.assertFalse(stage_layouts(cards, [])["context"].positions)
        cards.append(card("B1", "context"))
        context = stage_layouts(cards, [link("B1", "X1")])["context"]
        self.assertEqual(set(context.positions), {"B1", "X1", "T1"})
        self.assertFalse(context.steps or context.lanes)

    def test_discovery_groups_themes_and_separates_resolved_hot_spots(self):
        cards = [
            card("H1", "hotspot"), card("H2", "hotspot"),
            card("R1", "requirement"), card("T1", "term"), card("E1", step=3),
        ]
        cards[1]["status"] = "resolved"
        discovery = stage_layouts(cards, [link("H1", "R1")])["discovery"]
        self.assertEqual(set(discovery.positions), {"H1", "H2", "R1", "T1"})
        self.assertEqual({name for name, *_ in discovery.frames},
                         {"Hot Spots to review", "Resolved Hot Spots", "Requirements", "Domain terms"})
        self.assertFalse(discovery.steps or discovery.backlog_ids)

    def test_stage_layouts_remain_deterministic_and_do_not_overlap_on_a_large_board(self):
        kinds = ["event", "command", "actor", "policy", "read-model", "external", "aggregate",
                 "invariant", "hotspot", "requirement", "term", "decision", "context"]
        cards = [card(f"K{i}", kinds[i % len(kinds)], lane=f"Lane {i % 5}",
                      step=(i % 7) + 1 if i % 3 == 0 else None)
                 for i in range(300)]
        links = [link(f"K{i}", f"K{(i * 3 + 5) % 300}") for i in range(300)]
        plans = stage_layouts(cards, links)
        self.assertEqual(plans["overview"], layout(cards, links))
        self.assertEqual(plans, stage_layouts(cards, list(reversed(links))))

        for name, plan in plans.items():
            with self.subTest(view=name):
                self.assertTrue(plan.positions)
                self.assertFalse(set(plan.backlog_ids) & set(plan.companions))
                rects = [(x, y, *getattr(plan, "sizes", {}).get(key, (CARD_W, CARD_H)))
                         for key, (x, y) in plan.positions.items()]
                for (x1, y1, w1, h1), (x2, y2, w2, h2) in combinations(rects, 2):
                    self.assertTrue(x1 + w1 <= x2 or x2 + w2 <= x1 or y1 + h1 <= y2 or y2 + h2 <= y1)
                for x, y, width, height in rects:
                    self.assertLessEqual(x + width, plan.width)
                    self.assertLessEqual(y + height, plan.height)
                frames = [tuple(rect) for _, *rect in plan.frames + plan.groups]
                frames.extend(plan.boundaries.values())
                for (x1, y1, w1, h1), (x2, y2, w2, h2) in combinations(frames, 2):
                    self.assertTrue(x1 + w1 <= x2 or x2 + w2 <= x1 or y1 + h1 <= y2 or y2 + h2 <= y1)
