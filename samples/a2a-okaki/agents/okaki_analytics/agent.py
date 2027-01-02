"""おかきデータの分析エージェント。

- data_agent: BigQuery のテーブル確認・SELECT 実行を行い、結果を state に退避して要約だけ返す
- okaki_analytics（root_agent）: data_agent を使い、文章だけ、または A2UI の画面＋文章で答える
"""

from a2ui.adk import SendA2uiToClientToolset
from google.adk import Agent
from google.adk.tools.agent_tool import AgentTool
from google.genai import types

from common.llm import build_http_options

from .a2ui import provide_a2ui_processor, validate_a2ui_tool_callback
from .const import AGENT_DESCRIPTION, AGENT_NAME, DATA_AGENT_MODEL, ROOT_AGENT_MODEL
from .models import QueryResultSummary
from .prompts import DATA_AGENT_INSTRUCTION, ROOT_INSTRUCTION
from .tools import execute_sql, get_table_info, list_tables

data_agent = Agent(
    name="data_agent",
    description="依頼された内容をBigQueryのSELECT 文にして実行し、result_idと要約を返却する",
    model=DATA_AGENT_MODEL,
    instruction=DATA_AGENT_INSTRUCTION,
    tools=[list_tables, get_table_info, execute_sql],
    output_schema=QueryResultSummary,
    generate_content_config=types.GenerateContentConfig(
        temperature=0.01, http_options=build_http_options()
    ),
)

root_agent = Agent(
    name=AGENT_NAME,
    description=AGENT_DESCRIPTION,
    model=ROOT_AGENT_MODEL,
    instruction=ROOT_INSTRUCTION,
    after_tool_callback=validate_a2ui_tool_callback,
    tools=[
        AgentTool(agent=data_agent),
        # LLM に send_a2ui_json_to_client というツールを渡す。呼ぶかどうかは LLM が決め、文章だけで答えるときは呼ばれない。
        # 名前は「送る」だが、するのは LLM が書いた画面を JSON に変換して検査するところまで。
        # この後 validate_a2ui_tool_callback が実データと照合し、executor.py が実際に送る
        SendA2uiToClientToolset(
            a2ui_enabled=True,
            a2ui_processor=provide_a2ui_processor,
        ),
    ],
    generate_content_config=types.GenerateContentConfig(
        temperature=0.2, http_options=build_http_options()
    ),
)
