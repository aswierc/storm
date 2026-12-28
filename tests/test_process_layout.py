from copy import deepcopy
from itertools import combinations
import unittest

from test_layout import card, link, stage_layouts


def relation(source, target, role):
    return dict(link(source, target), relation=role)


def process(cards, links):
    return stage_layouts(cards, links)["process"]


class ProcessLayoutTest(unittest.TestCase):
    def assert_no_collisions(self, plan):
        boxes = {key: (x, y, x + plan.sizes[key][0], y + plan.sizes[key][1])
                 for key, (x, y) in plan.positions.items()}
        for key, (x, y, right, bottom) in boxes.items():
            self.assertGreaterEqual(x, 0, key)
            self.assertGreaterEqual(y, 0, key)
            self.assertLessEqual(right, plan.width, key)
            self.assertLessEqual(bottom, plan.height, key)
        for first, second in combinations(boxes, 2):
            ax, ay, ar, ab = boxes[first]
            bx, by, br, bb = boxes[second]
            self.assertTrue(ar <= bx or br <= ax or ab <= by or bb <= ay, (first, second))

    def test_cart_update_fan_is_readable_without_steps(self):
        cards = [card(key, kind) for key, kind in [
            ("A1", "actor"), ("V1", "read-model"), ("C1", "command"), ("E1", "event"),
            ("E2", "event"), ("E3", "event"), ("P1", "policy"), ("C2", "command"),
            ("E4", "event"),
        ]]
        links = [relation(*edge) for edge in [
            ("V1", "A1", "informs"), ("A1", "C1", "initiates"), ("C1", "E1", "produces"),
            ("E1", "E2", "produces"), ("E1", "E3", "produces"), ("E1", "P1", "triggers"),
            ("P1", "C2", "initiates"), ("C2", "E4", "produces"),
        ]]
        original = deepcopy((cards, links))

        plan = process(cards, links)

        self.assertEqual((cards, links), original)
        self.assertFalse(plan.backlog_ids)
        for key in ("E2", "E3", "P1"):
            self.assertLess(plan.positions["E1"][0], plan.positions[key][0])
        self.assertEqual(len({plan.positions[key][1] for key in ("E2", "E3", "P1")}), 3)
        self.assertLess(plan.positions["V1"][1], plan.positions["A1"][1])
        path = ("A1", "C1", "E1", "P1", "C2", "E4")
        for source, target in zip(path, path[1:]):
            self.assertLess(plan.positions[source][0], plan.positions[target][0])
            self.assertEqual(plan.positions[source][1] + plan.sizes[source][1] // 2,
                             plan.positions[target][1] + plan.sizes[target][1] // 2)
        self.assertEqual(plan, process([dict(c, step=4) if c["id"] == "E1" else c for c in cards], links))

    def test_multiple_actors_outcomes_and_policies_share_cards_at_a_join(self):
        cards = [card(key, kind) for key, kind in [
            ("A1", "actor"), ("A2", "actor"), ("C1", "command"), ("C2", "command"),
            ("E1", "event"), ("E2", "event"), ("P1", "policy"), ("P2", "policy"),
            ("C3", "command"), ("E3", "event"),
        ]]
        links = [link(*edge) for edge in [
            ("A1", "C1"), ("A1", "C2"), ("A2", "C1"), ("C1", "E1"), ("C1", "E2"),
            ("E1", "P1"), ("E1", "P2"), ("E2", "P1"), ("P1", "C3"), ("P2", "C3"), ("C3", "E3"),
        ]]

        plan = process(cards, links)

        self.assertEqual(set(plan.positions), {card["id"] for card in cards})
        self.assertFalse(plan.backlog_ids)
        for edge in links:
            self.assertLess(plan.positions[edge["from"]][0], plan.positions[edge["to"]][0], edge)
        for first, second in [("A1", "A2"), ("C1", "C2"), ("E1", "E2"), ("P1", "P2")]:
            self.assertNotEqual(plan.positions[first][1], plan.positions[second][1])
        self.assertEqual(plan.flow, dict.fromkeys(range(len(links)), "flow"))
        self.assert_no_collisions(plan)

    def test_external_and_time_inputs_show_in_complete_and_partial_fragments(self):
        cards = [card(key, kind, lane=lane) for key, kind, lane in [
            ("X1", "external", "Partner"), ("E1", "event", "Intake"), ("P1", "policy", "Intake"),
            ("C1", "command", "Intake"), ("X2", "external", "Partner"), ("E2", "event", "Intake"),
            ("E3", "event", "Scheduled"), ("P2", "policy", "Scheduled"), ("C2", "command", "Scheduled"),
            ("A1", "actor", "Manual"), ("C3", "command", "Manual"), ("A2", "actor", "Unclear"),
        ]]
        paths = [("X1", "E1", "P1", "C1", "X2", "E2"), ("E3", "P2", "C2"), ("A1", "C3")]
        links = [link(source, target) for path in paths for source, target in zip(path, path[1:])]

        plan = process(cards, links)

        self.assertEqual(plan.backlog_ids, ["A2"])
        self.assertEqual(len(plan.positions), len(cards))
        self.assertEqual(len(plan.frames), 3)
        for path in paths:
            for source, target in zip(path, path[1:]):
                self.assertLess(plan.positions[source][0], plan.positions[target][0])
        self.assert_no_collisions(plan)

    def test_commandless_recording_and_non_flow_links_preserve_meaning(self):
        cards = [card("E1", step=3), card("E2", step=1), card("E3"), card("E4"), card("E5"),
                 card("V1", "read-model")]
        links = [relation("E2", "E1", "precedes"), link("E1", "E3"), link("E3", "V1"),
                 relation("E3", "E4", "concerns"), dict(link("E3", "E5"), status="superseded")]

        plan = process(cards, links)

        self.assertEqual(plan.flow, {0: "precedes", 1: "reference", 2: "flow"})
        self.assertEqual(set(plan.backlog_ids), {"E4", "E5"})
        for source, target in [("E2", "E1"), ("E1", "E3"), ("E3", "V1")]:
            self.assertLess(plan.positions[source][0], plan.positions[target][0])

    def test_feedback_edge_does_not_create_new_layers_or_change_the_link(self):
        cards = [card("E1", step=1), card("P1", "policy"), card("C1", "command")]
        links = [link("E1", "P1"), link("P1", "C1"), link("C1", "E1")]
        original = deepcopy(links)

        plan = process(cards, links)

        self.assertEqual(links, original)
        self.assertEqual(plan.flow, dict.fromkeys(range(len(links)), "flow"))
        self.assertFalse(plan.backlog_ids)
        self.assertLess(plan.main_size[0], 900)
        self.assertLess(plan.positions["E1"][0], plan.positions["P1"][0])
        self.assertLess(plan.positions["P1"][0], plan.positions["C1"][0])
        self.assertEqual(plan.positions, process(cards[::-1], links[::-1]).positions)
        self.assert_no_collisions(plan)

    def test_downstream_path_keeps_its_order_when_automation_loops(self):
        cards = [card("E2", step=3), card("P1", "policy"), card("C1", "command"),
                 card("E1", step=1), card("P0", "policy"), card("C0", "command")]
        links = [link(*edge) for edge in [
            ("E2", "P1"), ("P1", "C1"), ("C1", "E2"), ("E2", "P0"), ("P0", "C0"), ("C0", "E1"),
        ]]

        plan = process(cards, links)

        path = ("E2", "P0", "C0", "E1")
        for source, target in zip(path, path[1:]):
            self.assertLess(plan.positions[source][0], plan.positions[target][0])

    def test_legacy_reference_does_not_reverse_the_explicit_process(self):
        cards = [card("E1", step=4), card("P1", "policy"), card("C1", "command"), card("E2", step=1)]
        links = [link("E1", "P1"), link("P1", "C1"), link("C1", "E2"), link("E2", "E1")]

        plan = process(cards, links)

        self.assertEqual(plan.flow[3], "reference")
        path = ("E1", "P1", "C1", "E2")
        for source, target in zip(path, path[1:]):
            self.assertLess(plan.positions[source][0], plan.positions[target][0])

    def test_shared_actor_keeps_each_fork_close_to_its_own_trigger(self):
        cards, links = [card("A1", "actor")], []
        for index in range(15):
            command, trigger, first, second, policy, follow_up, outcome = [key + str(index) for key in "CTEFPQV"]
            lane = f"Scenario {index:02}"
            cards.extend([card(command, "command", lane=lane), card(trigger, lane=lane), card(first, lane=lane),
                          card(second, lane=lane), card(policy, "policy", lane=lane),
                          card(follow_up, "command", lane=lane), card(outcome, lane=lane)])
            links.extend([link("A1", command), link(command, trigger), relation(trigger, first, "produces"),
                          relation(trigger, second, "produces"), link(trigger, policy), link(policy, follow_up),
                          link(follow_up, outcome)])

        plan = process(cards, links)

        for index in range(15):
            trigger_y = plan.positions[f"T{index}"][1]
            for prefix in ("E", "F", "P"):
                self.assertLess(abs(trigger_y - plan.positions[f"{prefix}{index}"][1]), 300)
        self.assert_no_collisions(plan)

    def test_resolved_hotspots_have_their_own_shelf_outside_the_flow(self):
        cards = [card("A1", "actor"), card("C1", "command"), card("E1"), card("H1", "hotspot"),
                 card("H2", "hotspot"), card("H3", "hotspot"), card("E8")]
        cards[4]["status"] = "resolved"
        links = [link("A1", "C1"), link("C1", "E1"), link("H1", "C1"), link("H2", "E1")]

        plan = process(cards, links)
        without_resolved = process([c for c in cards if c["id"] != "H2"], [e for e in links if e["from"] != "H2"])

        self.assertEqual(plan.resolved_ids, ["H2"])
        self.assertEqual(set(plan.backlog_ids), {"E8", "H3"})
        self.assertEqual(plan.main_size, without_resolved.main_size)
        self.assertEqual(plan.backlog_size, without_resolved.backlog_size)
        for key in without_resolved.positions:
            self.assertEqual(plan.positions[key], without_resolved.positions[key])
        self.assertLess(plan.sizes["H1"][1], plan.sizes["C1"][1])
        x, y = plan.positions["H2"]
        width, height = plan.sizes["H2"]
        self.assertGreater(y, plan.main_size[1])
        self.assertLessEqual(x - plan.resolved_offset + width, plan.resolved_size[0])
        self.assertLessEqual(y + height, plan.resolved_size[1])
        self.assert_no_collisions(plan)

    def test_long_text_has_more_room_and_bounded_note_height(self):
        cards = [card("A1", "actor"), card("C1", "command"), card("E1"), card("E2"), card("H1", "hotspot")]
        cards[0]["text"] = "Specialist"
        cards[4]["text"] = "Refund scope?"
        links = [link("A1", "C1"), link("C1", "E1"), link("C1", "E2"), link("H1", "C1")]
        baseline = process(cards, links)
        cards[0]["text"] = "Store associate reviewing online order pickup exceptions across all stores in the region"
        cards[2]["text"] = "The shopper confirmed the revised order quantity and selected the nearest store for pickup"
        cards[3]["text"] = "VeryLongUnbrokenShipmentReference" * 50
        cards[4]["text"] = "How do we know whether every item in the order is ready for store pickup?" * 5

        plan = process(cards, links)

        for key in ("A1", "E1", "E2", "H1"):
            self.assertEqual(plan.sizes[key][0], baseline.sizes[key][0])
            self.assertGreater(plan.sizes[key][1], baseline.sizes[key][1])
        self.assertEqual(plan.sizes["C1"], baseline.sizes["C1"])
        self.assertLess(plan.sizes["A1"][1], plan.sizes["C1"][1])
        self.assertLess(plan.sizes["H1"][1], plan.sizes["C1"][1])
        self.assertLess(plan.sizes["E2"][1], 200)
        self.assert_no_collisions(plan)

    def test_lane_names_can_include_very_long_numbers(self):
        cards = [card("E1", lane="Lane " + "9" * 5000), card("C1", "command", lane="Lane 2"),
                 card("A1", "actor", lane="Lane 10"), card("V1", "read-model", lane="Lane 6")]
        links = [link("V1", "A1"), link("A1", "C1"), link("C1", "E1")]

        plan = process(cards, links)

        self.assertEqual(plan.frames[0][0], "Lane 2 / Lane 6 / +2 lanes")

    def test_many_fragments_and_cross_links_keep_positions_deterministic(self):
        cards, links = [], []
        for index in range(24):
            actor, command, event, policy, follow_up, outcome = [key + str(index) for key in "ACEPUV"]
            cards.extend([card(actor, "actor"), card(command, "command"), card(event), card(policy, "policy"),
                          card(follow_up, "command"), card(outcome)])
            for source, target in zip([actor, command, event, policy, follow_up],
                                      [command, event, policy, follow_up, outcome]):
                links.append(link(source, target))
            if index % 4 == 0:
                links.append(relation(outcome, command, "triggers"))

        plan = process(cards, links)

        self.assertEqual(len(plan.positions), 144)
        self.assertFalse(plan.backlog_ids)
        self.assertEqual(plan.positions, process(cards[::-1], links[::-1]).positions)
        self.assertEqual(plan.frames, process(cards[::-1], links[::-1]).frames)
        self.assert_no_collisions(plan)
