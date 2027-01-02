"""A2A の依頼を受けて orchestrator を動かし、答えと相手の成果物を返す。

orchestrator は、利用者側から見ると A2A の「受ける側」、okaki_analytics などから見ると
「頼む側」になる。ここは受ける側の処理で、頼む側は remote_agents.py にある。

返るタスクの中身は次の形になる。
- artifact（相手が付けた名前）: 相手が作った文章以外の成果物。あるときだけ
- artifact（名前なし）        : orchestrator の答え
"""

import structlog
from a2a.server.events import Event as A2AEvent
from a2a.types import TaskState, TaskStatusUpdateEvent
from agentplatform.frameworks.a2a import A2aAgent
from google.adk.a2a.executor.a2a_agent_executor import A2aAgentExecutor
from google.adk.a2a.executor.config import A2aAgentExecutorConfig, ExecuteInterceptor
from google.adk.a2a.executor.executor_context import ExecutorContext
from google.adk.events.event import Event
from google.adk.runners import Runner

from common.log.request import log_request
from common.log.response import log_passed_events
from common.log.setup import configure_logging
from common.log.view import view_a2a_parts, view_adk_event
from common.plugins import build_plugins
from common.run_request import to_run_request
from common.session import build_session_service
from common.text_parts import keep_user_facing_texts

from .agent import part_relay, root_agent
from .card import build_agent_card
from .const import AGENT_NAME
from .part_relay import to_artifact_event

logger = structlog.get_logger(__name__)


def _take_attachments(
    a2a_event: TaskStatusUpdateEvent, adk_event: Event
) -> list[A2AEvent]:
    """このイベントにツールの結果が入っていれば、預けてある成果物を取り出す。"""
    events: list[A2AEvent] = []
    for response in adk_event.get_function_responses():
        artifacts = part_relay.take(response.id)
        # 相手の答えは result に入る。検査で止まると {"error": お断りの文章} に差し替わるので、
        # そのときは成果物も見せない
        if "result" in (response.response or {}):
            events.extend(to_artifact_event(item, a2a_event) for item in artifacts)
    return events


async def _to_user_facing_events(
    context: ExecutorContext, a2a_event: A2AEvent, adk_event: Event
) -> A2AEvent | list[A2AEvent]:
    """外に出すものだけを選ぶ（ExecuteInterceptor の after_event）。

    - 相手の成果物（画面など）: 中身を見ずに、そのまま artifact として送る
    - 文章: そのまま送る
    - 失敗: そのまま送る
    - それ以外（ツールの呼び出しと結果、思考）: 内部のやりとりなので送らない
    """
    if (
        not isinstance(a2a_event, TaskStatusUpdateEvent)
        or a2a_event.status.state == TaskState.TASK_STATE_FAILED
    ):
        return a2a_event

    logger.debug(
        "event_converted",
        adk_event=view_adk_event(adk_event),
        a2a_parts=view_a2a_parts(a2a_event.status.message.parts),
    )
    events = _take_attachments(a2a_event, adk_event)
    if text_event := keep_user_facing_texts(a2a_event):
        events.append(text_event)
    log_passed_events(events)
    return events


def build_executor() -> A2aAgentExecutor:
    # A2aAgent.set_up() から呼ばれるので、手元でも Agent Runtime でも起動時に必ず通る
    configure_logging("common", AGENT_NAME)
    return A2aAgentExecutor(
        runner=Runner(
            agent=root_agent,
            app_name=AGENT_NAME,
            plugins=build_plugins(),
            session_service=build_session_service(),
        ),
        config=A2aAgentExecutorConfig(
            request_converter=to_run_request,
            execute_interceptors=[
                ExecuteInterceptor(
                    before_agent=log_request, after_event=_to_user_facing_events
                )
            ],
        ),
        # 新しい実装では、依頼を断ったときに失敗したタスクを返せず、イベントの形も変わるため、
        # 従来の実装に固定する（詳しくは okaki_analytics と postcard_writer の executor.py）
        use_legacy=True,
    )


def build_a2a_agent() -> A2aAgent:
    """手元のサーバーと Agent Runtime へのデプロイの両方で使う A2A アプリ。"""
    return A2aAgent(
        agent_card=build_agent_card(), agent_executor_builder=build_executor
    )
