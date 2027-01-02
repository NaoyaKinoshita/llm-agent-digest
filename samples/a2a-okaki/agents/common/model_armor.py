"""Model Armor の検査を、全エージェント共通のプラグインとして組み立てる。

ゲートウェイの Model Armor は、A2A の呼び出しでは検査の記録が出ない。また、ツールが読んだ文章は
LLM に渡る前には見られない。そのため、エージェントの中でも次の3か所を検査する。
  依頼の文章       : LLM を呼ぶ前
  ツールの結果     : LLM に渡す前（BigQuery のレビュー本文など、外から来た文章を含む）
  LLM が書いた文章 : 呼び出し元に返す前
"""

from typing import Any

import structlog
from google.adk.agents.callback_context import CallbackContext
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.genai import types

from .const import (
    INPUT_BLOCKED_MESSAGE,
    MODEL_ARMOR_TEMPLATE,
    OUTPUT_BLOCKED_MESSAGE,
)

logger = structlog.get_logger(__name__)


def _drop_blocked_turns(contents: list[types.Content]) -> list[types.Content]:
    """止めた依頼（ユーザーの文章から、お断りの文章まで）を会話の履歴から除く。"""
    kept: list[types.Content] = []
    for content in contents:
        is_blocked_reply = content.role == "model" and any(
            part.text == INPUT_BLOCKED_MESSAGE for part in content.parts or []
        )
        if not is_blocked_reply:
            kept.append(content)
            continue
        # ツールの結果も role は user なので、文章を持つものまで戻って除く
        while kept:
            removed = kept.pop()
            if removed.role == "user" and any(p.text for p in removed.parts or []):
                break
    return kept


class _GuardPlugin(ModelArmorPlugin):
    """標準のプラグインで足りない2点を補う。"""

    async def before_model_callback(
        self, *, callback_context: CallbackContext, llm_request: LlmRequest
    ) -> LlmResponse | None:
        # 標準の検査は最新の文章だけを見る。止めた依頼も会話には残るため、除かないと
        # 次の依頼のときに、履歴として検査なしで LLM に渡ってしまう
        llm_request.contents = _drop_blocked_turns(llm_request.contents)
        return await super().before_model_callback(
            callback_context=callback_context, llm_request=llm_request
        )

    async def after_tool_callback(
        self,
        *,
        tool: BaseTool,
        tool_args: dict[str, Any],
        tool_context: ToolContext,
        result: dict[str, Any],
    ) -> dict[str, Any] | None:
        blocked = await super().after_tool_callback(
            tool=tool, tool_args=tool_args, tool_context=tool_context, result=result
        )
        if blocked is not None:
            # 画面を作るツールは、成功すると LLM の続きを省く印を付ける。止めたときに
            # 印が残っていると、何も返さないまま「完了」になる
            tool_context.actions.skip_summarization = False
        return blocked


def build_model_armor_plugins() -> list[ModelArmorPlugin]:
    """テンプレートが設定されていれば検査用のプラグインを返す。手元では省略できる。"""
    if not MODEL_ARMOR_TEMPLATE:
        logger.warning("model_armor_disabled", reason="MODEL_ARMOR_TEMPLATE が未設定")
        return []
    return [
        _GuardPlugin(
            config=ModelArmorConfig(
                prompt_template_name=MODEL_ARMOR_TEMPLATE,
                response_template_name=MODEL_ARMOR_TEMPLATE,
                tool_output_template_name=MODEL_ARMOR_TEMPLATE,
                input_blocked_message=INPUT_BLOCKED_MESSAGE,
                output_blocked_message=OUTPUT_BLOCKED_MESSAGE,
                tool_output_blocked_message=(
                    "安全性の検査により、ツールの結果を利用できません。"
                    "同じ呼び出しを繰り返さず、利用できないことを伝えてください。"
                ),
                # 検査できなかったものは通さない（権限不足や障害のときも止まる）
                block_on_screening_failure=True,
            )
        )
    ]
