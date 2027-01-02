"""エージェント・LLM・ツールが動いたことをログに出す ADK のプラグイン。

- AgentLogPlugin: どのエージェントが動いたかを INFO で出す。GCP 上でも付ける
- AgentDetailLogPlugin: 質問やデータの中身を DEBUG で出す。DEBUG のときだけ付ける

Runner に1回登録すれば、AgentTool 経由で呼ばれる内側のエージェントにも引き継がれる。

どのメソッドも None を返す。値を返すと、ADK はその値を結果として扱い、
本来のエージェント・LLM・ツールの実行を飛ばしてしまう。
"""

import json
from typing import Any

import structlog
from google.adk.agents.base_agent import BaseAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.genai import types

from ..const import MAX_LOGGED_CHARS

logger = structlog.get_logger(__name__)


def _shorten(value: Any) -> Any:
    """短ければそのまま、長ければ JSON 文字列にして先頭だけ残す。"""
    text = json.dumps(value, ensure_ascii=False, default=str)
    if len(text) <= MAX_LOGGED_CHARS:
        return value
    return f"{text[:MAX_LOGGED_CHARS]}…（全{len(text)}文字）"


def _view_content(content: types.Content | None) -> list[Any]:
    """LLM とやりとりした内容。文章・ツールの呼び出し・ツールの結果が入る。"""
    if content is None:
        return []
    dumped = content.model_dump(
        mode="json",
        exclude_none=True,
        # 署名は長いバイト列で、読んでも意味がない
        exclude={"parts": {"__all__": {"thought_signature"}}},
    )
    return [_shorten(part) for part in dumped.get("parts", [])]


class AgentLogPlugin(BasePlugin):
    """常に付けるので、例外が出うる処理（中身の変換など）は入れない。例外が出ると依頼ごと失敗する。"""

    def __init__(self) -> None:
        super().__init__(name="agent_log")

    async def before_agent_callback(
        self, *, agent: BaseAgent, callback_context: CallbackContext
    ) -> None:
        logger.info("agent_started", agent=agent.name)

    async def after_agent_callback(
        self, *, agent: BaseAgent, callback_context: CallbackContext
    ) -> None:
        logger.info("agent_finished", agent=agent.name)


class AgentDetailLogPlugin(BasePlugin):
    def __init__(self) -> None:
        super().__init__(name="agent_detail_log")

    async def before_agent_callback(
        self, *, agent: BaseAgent, callback_context: CallbackContext
    ) -> None:
        content = callback_context.user_content
        parts = (content.parts or []) if content else []
        logger.debug(
            "agent_request",
            agent=agent.name,
            request="".join(part.text or "" for part in parts),
        )

    async def before_model_callback(
        self, *, callback_context: CallbackContext, llm_request: LlmRequest
    ) -> None:
        contents = llm_request.contents
        logger.debug(
            "llm_called",
            agent=callback_context.agent_name,
            # LLM は前の会話を覚えていないので、毎回これまでのやりとりを全部渡している。
            # 全部出すと長いため、件数と、最後に加わった分だけを出す
            message_count=len(contents),
            last_message=_view_content(contents[-1]) if contents else [],
            available_tools=list(llm_request.tools_dict),
        )

    async def after_model_callback(
        self, *, callback_context: CallbackContext, llm_response: LlmResponse
    ) -> None:
        usage = llm_response.usage_metadata
        logger.debug(
            "llm_responded",
            agent=callback_context.agent_name,
            # function_call なら「このツールを使いたい」、text なら文章の回答
            response=_view_content(llm_response.content),
            input_tokens=usage.prompt_token_count if usage else None,
            output_tokens=usage.candidates_token_count if usage else None,
            thinking_tokens=usage.thoughts_token_count if usage else None,
        )

    async def before_tool_callback(
        self, *, tool: BaseTool, tool_args: dict[str, Any], tool_context: ToolContext
    ) -> None:
        logger.debug(
            "tool_called",
            agent=tool_context.agent_name,
            tool=tool.name,
            args=_shorten(tool_args),
        )

    async def after_tool_callback(
        self,
        *,
        tool: BaseTool,
        tool_args: dict[str, Any],
        tool_context: ToolContext,
        result: dict[str, Any],
    ) -> None:
        logger.debug(
            "tool_returned",
            agent=tool_context.agent_name,
            tool=tool.name,
            result=_shorten(result),
        )
