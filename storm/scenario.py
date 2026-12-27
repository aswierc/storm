"""Resolve scenario references into a view of one local process graph."""

from collections import defaultdict


class ScenarioIndex:
    def __init__(self, model):
        self.cards = {card["id"]: card for card in model["cards"]}
        self.scenarios = {scenario["id"]: scenario for scenario in model.get("scenarios", ())}
        self.occurrences = {occurrence["id"]: occurrence for occurrence in model.get("occurrences", ())}
        self.occurrences_by_scenario = defaultdict(list)
        self.occurrences_by_card = defaultdict(list)
        self.connections_by_scenario = defaultdict(list)
        for occurrence in self.occurrences.values():
            self.occurrences_by_scenario[occurrence["scenarioId"]].append(occurrence)
            self.occurrences_by_card[occurrence["cardId"]].append(occurrence)
        for edge in model.get("connections", ()):
            source = self.occurrences[edge["from"]]
            self.connections_by_scenario[source["scenarioId"]].append(edge)

    def project(self, scenario_id):
        """Use occurrence IDs for local edges and read all shared fields from cards."""
        if scenario_id not in self.scenarios:
            raise ValueError(f"Unknown scenario ID {scenario_id}")
        cards = []
        for occurrence in self.occurrences_by_scenario[scenario_id]:
            definition = self.cards[occurrence["cardId"]]
            card = {key: value for key, value in definition.items() if key not in {"step", "lane"}}
            card.update(id=occurrence["id"], cardId=definition["id"], scenarioId=scenario_id)
            for local, projected in (
                ("step", "step"), ("lane", "lane"), ("example", "example"),
                ("note", "occurrenceNote"), ("status", "occurrenceStatus"),
            ):
                if local in occurrence:
                    card[projected] = occurrence[local]
            cards.append(card)
        return cards, list(self.connections_by_scenario[scenario_id])


def project_scenario(model, scenario_id):
    return ScenarioIndex(model).project(scenario_id)


def refinement_occurrences(refinement, index):
    """Return the explicitly selected occurrences, or all uses for a whole-scenario refinement."""
    if refinement.get("childCardIds") or refinement.get("childOccurrenceIds"):
        return tuple(index.occurrences[key] for key in refinement.get("childOccurrenceIds", ()))
    return tuple(index.occurrences_by_scenario.get(refinement.get("scenarioId"), ()))


def refinement_children(refinement, index):
    children = list(refinement.get("childCardIds", ()))
    children.extend(occurrence["cardId"] for occurrence in refinement_occurrences(refinement, index))
    return tuple(dict.fromkeys(children))
