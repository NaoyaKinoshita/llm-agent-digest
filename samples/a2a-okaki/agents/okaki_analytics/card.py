"""Agent Card（A2A の自己紹介）。

呼び出し側の LLM は、この説明と skills だけを見て依頼するかどうかを決める。
URL は Agent Runtime 上で A2aAgent.set_up() が実際の値に書き換える。
"""

from a2a.types import AgentCapabilities, AgentCard
from a2ui.a2a import A2UI_MIME_TYPE, get_a2ui_agent_extension
from agentplatform.frameworks.a2a import create_agent_card

from .const import (
    A2UI_CATALOG_ID,
    A2UI_PROTOCOL_VERSION,
    AGENT_DESCRIPTION,
    AGENT_NAME,
)
from .skills import SKILLS


def build_agent_card() -> AgentCard:
    return create_agent_card(
        agent_name=AGENT_NAME,
        description=AGENT_DESCRIPTION,
        skills=SKILLS,
        default_output_modes=["text/plain", A2UI_MIME_TYPE],
        capabilities=AgentCapabilities(
            streaming=False,
            extensions=[
                get_a2ui_agent_extension(
                    A2UI_PROTOCOL_VERSION, supported_catalog_ids=[A2UI_CATALOG_ID]
                )
            ],
        ),
    )
