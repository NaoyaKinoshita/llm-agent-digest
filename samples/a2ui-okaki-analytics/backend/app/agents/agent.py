"""Google ADK + a2ui-adk の最小エージェント構成。

- data_agent: BigQuery のテーブル確認・SELECT 実行を行い、結果を state に退避して要約だけ返す
- composer_agent: data_agent を AgentTool として呼び出し、A2UI v1.0 Surface を返す
"""

from a2ui.adk import SendA2uiToClientToolset
from google.adk import Agent
from google.adk.tools.agent_tool import AgentTool
from google.genai import types

from ..a2ui import provide_a2ui_processor, validate_a2ui_tool_callback
from ..const import GEMINI_MODEL
from .models import QueryResultSummary
from .prompts import COMPOSER_INSTRUCTION, DATA_AGENT_INSTRUCTION
from .tools import execute_sql, get_table_info, list_tables

data_agent = Agent(
    name="data_agent",
    description="依頼された内容をBigQueryのSELECT 文にして実行し、result_idと要約を返却する",
    model=GEMINI_MODEL,
    instruction=DATA_AGENT_INSTRUCTION,
    tools=[list_tables, get_table_info, execute_sql],
    output_schema=QueryResultSummary,
    generate_content_config=types.GenerateContentConfig(temperature=0.01),
)

composer_agent = Agent(
    name="composer_agent",
    description="data_agentでBigQueryのデータを読み、A2UI v1.0でダッシュボード画面を作成する",
    model=GEMINI_MODEL,
    instruction=COMPOSER_INSTRUCTION,
    after_tool_callback=validate_a2ui_tool_callback,
    tools=[
        AgentTool(agent=data_agent),
        SendA2uiToClientToolset(
            a2ui_enabled=True,
            a2ui_processor=provide_a2ui_processor,
        ),
    ],
    generate_content_config=types.GenerateContentConfig(temperature=0.2),
)
