"""A2A の依頼を、ADK を動かすための形に変換する。全エージェント共通。"""

from a2a.server.agent_execution import RequestContext
from a2a.utils.errors import ContentTypeNotSupportedError
from google.adk.a2a.converters.part_converter import A2APartToGenAIPartConverter
from google.adk.a2a.converters.request_converter import (
    AgentRunRequest,
    convert_a2a_request_to_agent_run_request,
)

from .const import MAX_LLM_CALLS


def to_run_request(
    request: RequestContext, part_converter: A2APartToGenAIPartConverter
) -> AgentRunRequest:
    """標準の変換に、受け付ける形の確認と、LLM の呼び出し回数の上限を足す。

    上限は、AgentTool 経由で呼ばれる内側のエージェントにも引き継がれる。
    """
    run_request = convert_a2a_request_to_agent_run_request(request, part_converter)
    # Model Armor の検査はふつうの文章しか見ない。データ・ファイル・思考の印が付いた文章は
    # 検査なしで LLM に渡ってしまうため、受け付けない
    if any(
        not part.text or part.thought for part in run_request.new_message.parts or []
    ):
        raise ContentTypeNotSupportedError("文章以外の依頼は受け付けていません。")
    run_request.run_config.max_llm_calls = MAX_LLM_CALLS
    return run_request
