"""Agent Card（A2A の自己紹介）。

URL は Agent Runtime 上で A2aAgent.set_up() が実際の値に書き換える。
"""

from a2a.types import AgentCapabilities, AgentCard
from agentplatform.frameworks.a2a import create_agent_card

from .const import AGENT_DESCRIPTION, AGENT_NAME
from .skills import SKILLS


def build_agent_card() -> AgentCard:
    return create_agent_card(
        agent_name=AGENT_NAME,
        description=AGENT_DESCRIPTION,
        skills=SKILLS,
        # 文章のほかに、相手が作った成果物もそのまま渡す。種類は相手しだいなので書ききれない
        default_output_modes=["text/plain"],
        capabilities=AgentCapabilities(streaming=False),
    )
