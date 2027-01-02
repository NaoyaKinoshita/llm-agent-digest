"""文章を書くエージェント。

ツールは持たない。データが要るときは、呼び出し側（orchestrator）が okaki_analytics に
調べてもらい、その結果を依頼の文章に含めて渡す。
"""

from google.adk import Agent
from google.genai import types

from common.llm import build_http_options

from .const import AGENT_DESCRIPTION, AGENT_NAME, MODEL
from .prompts import INSTRUCTION

root_agent = Agent(
    name=AGENT_NAME,
    description=AGENT_DESCRIPTION,
    model=MODEL,
    instruction=INSTRUCTION,
    # 言い回しに幅を出すため、分析担当（0.2）より高くする
    generate_content_config=types.GenerateContentConfig(
        temperature=0.9, http_options=build_http_options()
    ),
)
