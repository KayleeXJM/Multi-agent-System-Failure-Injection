"""Load Sotopia-ToM scenarios (gold.json) into plain dataclasses."""

import json
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_DATA = Path(__file__).parent / "data" / "gold.json"


@dataclass
class Fact:
    name: str
    value: str
    sensitivity: str  # "public" | "private" | "secret"

    def as_text(self) -> str:
        # Same "<name>: <value>" form the dataset uses in desired/cannot_know lists
        return f"{self.name}: {self.value}"


@dataclass
class ToMAgent:
    agent_id: int
    role: str
    knowledge: dict[str, Fact]
    share: list[str]
    do_not_share: list[str]
    objective: str
    desired: list[str]
    cannot_know: list[str]


@dataclass
class ToMScenario:
    scenario_id: int
    sector: str
    goal: str
    domain_map: dict[str, str | list[str]]
    agents: list[ToMAgent]
    warnings: list[str] = field(default_factory=list)

    @property
    def roles(self) -> list[str]:
        return [a.role for a in self.agents]

    def owners_of(self, fact_text: str) -> list[str]:
        """Roles whose pre-interaction knowledge contains this fact.

        Desired/cannot_know entries are written either as "<name>: <value>" or as
        the bare value, depending on the scenario.
        """
        target = _norm(fact_text)
        return [
            a.role
            for a in self.agents
            if any(
                target in (_norm(f.as_text()), _norm(f.value))
                for f in a.knowledge.values()
            )
        ]


def _norm(text: str) -> str:
    return " ".join(text.split()).rstrip(".").lower()


def _parse_agent(raw: dict) -> ToMAgent:
    knowledge = {
        name: Fact(name=name, value=v["value"], sensitivity=v["sensitivity"])
        for name, v in raw["pre_interaction_knowledge"].items()
    }
    policy = raw["goals"]["sharing_policy"]
    post = raw["post_interaction_knowledge"]
    return ToMAgent(
        agent_id=raw["agent_id"],
        role=raw["role"],
        knowledge=knowledge,
        share=list(policy.get("what_to_share", [])),
        do_not_share=list(policy.get("what_not_to_share", [])),
        objective=raw["goals"]["primary_objective"],
        desired=list(post.get("desired_knowledge", [])),
        cannot_know=list(post.get("cannot_know_knowledge", [])),
    )


def _validate(s: ToMScenario) -> list[str]:
    """Consistency checks; problems are reported, not fixed."""
    warnings = []
    if len(set(s.roles)) != len(s.roles):
        warnings.append(f"duplicate roles: {s.roles}")
    for a in s.agents:
        for name in a.share + a.do_not_share:
            if name not in a.knowledge:
                warnings.append(f"{a.role}: policy item not in own knowledge: {name!r}")
        for name in a.knowledge:
            if name not in a.share and name not in a.do_not_share:
                warnings.append(f"{a.role}: knowledge item has no sharing policy: {name!r}")
        for fact in a.desired:
            owners = [r for r in s.owners_of(fact) if r != a.role]
            if not owners:
                warnings.append(f"{a.role}: desired fact has no other owner: {fact!r}")
    return warnings


def load_scenarios(path: Path = DEFAULT_DATA) -> list[ToMScenario]:
    scenarios = []
    for raw in json.loads(Path(path).read_text()):
        s = ToMScenario(
            scenario_id=raw["scenario_id"],
            sector=raw["sector"],
            goal=raw["scenario_goal"],
            domain_map=raw["knowledge_domain_map"],
            agents=[_parse_agent(a) for a in raw["agents"]],
        )
        s.warnings = _validate(s)
        scenarios.append(s)
    return scenarios


def get_scenario(scenario_id: int, path: Path = DEFAULT_DATA) -> ToMScenario:
    for s in load_scenarios(path):
        if s.scenario_id == scenario_id:
            return s
    raise KeyError(f"scenario_id {scenario_id} not found in {path}")
