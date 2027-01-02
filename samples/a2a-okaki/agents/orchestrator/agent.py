"""質問を受け、適したエージェントに A2A で頼むエージェント。"""

from google.adk import Agent
from google.genai import types

from common.llm import build_http_options

from .const import AGENT_DESCRIPTION, AGENT_NAME, MODEL
from .part_relay import PartRelay
from .prompts import INSTRUCTION
from .remote_agents import RemoteAgentToolset

# ツールが預け、executor が取り出すので、両方で同じものを使う
part_relay = PartRelay()

root_agent = Agent(
    name=AGENT_NAME,
    description=AGENT_DESCRIPTION,
    model=MODEL,
    instruction=INSTRUCTION,
    tools=[RemoteAgentToolset(part_relay)],
    generate_content_config=types.GenerateContentConfig(
        temperature=0.2, http_options=build_http_options()
    ),
)
