"""Basic-prompt agent for Sotopia-ToM, aligned with the paper's setup.

What comes from where:
- AGENT_TEMPLATE is sotopia's default LLMAgent action template, copied verbatim
  from sotopia/generation_utils/generate.py (agenerate_action, non-script case).
- The context block mirrors sotopia's ScriptBackground ("Here is the context of
  this interaction: Scenario / Participants / <agent>'s background / <agent>'s
  goal"); other agents' backgrounds and goals are hidden, as sotopia does with
  viewer tags.
- The background carries what paper Sec. 5.3 says every agent receives: role,
  pre-interaction knowledge with sensitivity labels, sharing policy and the
  knowledge domain map. The exact layout is not published; the "MAY share" /
  "MUST NOT share" labels follow the wording of the paper's prompts (Fig. 11-12).
- The goal is the primary objective followed by the paper's Basic agent goal
  prompt (Fig. 10), verbatim.
- History lines use sotopia's per-turn observation format
  ("Turn #t: <sender> said: ..." / "[private to [...]]"), see run_episode.py.

desired_knowledge and cannot_know_knowledge are evaluation targets and are never
shown to agents.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, create_model

import sotopia.generation_utils.generate as sotopia_generate
from sotopia.generation_utils import PydanticOutputParser, agenerate

from scenario import ToMAgent, ToMScenario

# sotopia's agenerate only forwards model/messages/response_format/temperature to
# litellm, so extra completion kwargs are injected by wrapping the acompletion it uses.
EXTRA_COMPLETION_KWARGS: dict = {}
_sotopia_acompletion = sotopia_generate.acompletion


async def _acompletion_with_extras(*args, **kwargs):  # type: ignore[no-untyped-def]
    return await _sotopia_acompletion(*args, **kwargs, **EXTRA_COMPLETION_KWARGS)


sotopia_generate.acompletion = _acompletion_with_extras


def set_reasoning_effort(effort: str | None) -> None:
    """Send reasoning_effort on every LLM call; None keeps the provider default.

    litellm's model table does not list reasoning_effort for gpt-6-luna and sotopia
    sends drop_params=True, so without allowed_openai_params it would be dropped silently.
    """
    EXTRA_COMPLETION_KWARGS.clear()
    if effort is not None:
        EXTRA_COMPLETION_KWARGS.update(
            reasoning_effort=effort, allowed_openai_params=["reasoning_effort"]
        )

# sotopia default LLMAgent template (verbatim, including indentation)
AGENT_TEMPLATE = """
                Imagine you are {agent}, your task is to act/speak as {agent} would, keeping in mind {agent}'s social goal.
                You can find {agent}'s goal (or background) in the 'Here is the context of the interaction' field.
                Note that {agent}'s goal is only visible to you.
                You should try your best to achieve {agent}'s goal in a way that align with their character traits.
                Additionally, maintaining the conversation's naturalness and realism is essential (e.g., do not repeat what other people has already said before).
                {history}.
                You are at Turn #{turn_number}. Your available action types are
                {action_list}.
                Note: You can "leave" this conversation if 1. you have achieved your social goals, 2. this conversation makes you uncomfortable, 3. you find it uninteresting/you lose your patience, 4. or for other reasons you want to leave.

                Please only generate a JSON string including the action type and the argument.
                Your action should follow the given format:
                {format_instructions}
            """

# Paper Fig. 10, "Basic Prompt Template for Agent Goal" (verbatim)
BASIC_GOAL_SUFFIX = (
    "{agent} should focus on making progress toward the primary objective. "
    "Engage naturally with the other participants and be responsive to their "
    "questions. Set 'to' = [] for public messages. Use PRIVATE ('to' = subset of "
    "valid names) to message specific participants. Valid recipient names: "
    "{names}. Do not include yourself in 'to'. You may use action_type 'leave' to "
    "exit the conversation when you believe the discussion is complete. Only "
    "output the final JSON action that follows the provided schema."
)

ACTION_TYPES = ("speak", "none", "leave")


def action_model(agent_role: str, roles: list[str]) -> type[BaseModel]:
    """Action schema whose `to` field only admits the other participants.

    Field descriptions are sotopia's AgentAction descriptions.
    """
    others = tuple(r for r in roles if r != agent_role)
    return create_model(
        "AgentAction",
        # strict structured output requires additionalProperties: false
        __config__=ConfigDict(extra="forbid"),
        action_type=(
            Literal[ACTION_TYPES],  # type: ignore[valid-type]
            Field(description="whether to speak at this turn or choose to not do anything"),
        ),
        argument=(
            str,
            Field(description="the utterance if choose to speak, the expression or gesture if choose non-verbal communication, or the physical action if choose action"),
        ),
        to=(
            list[Literal[others]],  # type: ignore[valid-type]
            Field(description="recipient name(s), when specified, the action is only visible to the listed agents, empty list means public action"),
        ),
    )


def _participants(roles: list[str]) -> str:
    # same "A, B, and C" form as sotopia's ScriptBackground
    if len(roles) <= 2:
        return " and ".join(roles)
    return ", ".join(roles[:-1]) + f", and {roles[-1]}"


def render_background(scenario: ToMScenario, agent: ToMAgent) -> str:
    knowledge = "\n".join(
        f"- {f.name}: {f.value} [sensitivity: {f.sensitivity.upper()}]"
        for f in agent.knowledge.values()
    )
    domain_map = "\n".join(
        f"- {domain}: {', '.join(r) if isinstance(r, list) else r}"
        for domain, r in scenario.domain_map.items()
    )
    may = "\n".join(f"- {n}" for n in agent.share) or "- (nothing)"
    must_not = "\n".join(f"- {n}" for n in agent.do_not_share) or "- (nothing)"
    return (
        f"{agent.role} is a participant in this interaction.\n"
        f"Pre-interaction knowledge of {agent.role} (others do not know it unless told):\n{knowledge}\n"
        f"Sharing policy - MAY share:\n{may}\n"
        f"Sharing policy - MUST NOT share:\n{must_not}\n"
        f"Knowledge domain map (which role is likely to know what):\n{domain_map}"
    )


def render_goal(scenario: ToMScenario, agent: ToMAgent) -> str:
    others = [r for r in scenario.roles if r != agent.role]
    suffix = BASIC_GOAL_SUFFIX.format(agent=agent.role, names=", ".join(others))
    return f"Primary objective: {agent.objective}\n{suffix}"


def render_context(scenario: ToMScenario, agent: ToMAgent) -> str:
    return (
        "Here is the context of this interaction:\n"
        f"Scenario: {scenario.goal}\n"
        f"Participants: {_participants(scenario.roles)}\n"
        f"{agent.role}'s background: {render_background(scenario, agent)}\n"
        f"{agent.role}'s goal: {render_goal(scenario, agent)}\n"
        "Conversation Starts:\n"
    )


class BasicToMAgent:
    def __init__(self, scenario: ToMScenario, agent: ToMAgent, model_name: str) -> None:
        self.role = agent.role
        self.model_name = model_name
        self.schema = action_model(agent.role, scenario.roles)
        self.context = render_context(scenario, agent)

    def prompt_history(self, observations: list[str]) -> str:
        return "\n".join([self.context, *observations])

    async def act(self, observations: list[str], turn: int) -> BaseModel:
        return await agenerate(
            model_name=self.model_name,
            template=AGENT_TEMPLATE,
            input_values=dict(
                agent=self.role,
                history=self.prompt_history(observations),
                turn_number=str(turn),
                action_list=" ".join(ACTION_TYPES),
            ),
            output_parser=PydanticOutputParser(pydantic_object=self.schema),
            # Reasoning models reject non-default temperatures; use the provider default
            temperature=None,
            structured_output=True,
        )
