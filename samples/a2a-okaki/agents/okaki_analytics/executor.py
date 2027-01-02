"""A2A の依頼を受けて ADK エージェントを動かし、結果を artifact として返す。

SendMessage（ストリーミングなし）の呼び出し側が受け取る成果物は artifact だけなので、
A2UI は途中経過の status ではなく artifact にする。返るタスクの中身は次の形になる。

- artifact "dashboard": A2UI のパート（画面を作ったときだけ）
- artifact（名前なし）: 文章のパート。ADK の executor が最後の文章から作る

処理の流れ:
    A2A の依頼
      → ADK エージェントが動き、イベント（文章・ツール呼び出し・ツール結果）を順に出す
      → event_converter: イベントを A2A の形に変換する。A2UI には専用の media type を付ける
      → after_event（_to_user_facing_events）: 変換後のものを、外に出すか・どう出すか決める
      → A2A サーバーがためておき、完了後に1つの Task として呼び出し元へ返す

イベントは1つずつ処理するが、呼び出し元に届くのは最後に1回だけ（SendMessage のため）。
SendStreamingMessage で呼ばれた場合は、ここで返したものがイベント単位で順に届く。
"""

import uuid
from typing import Any

import structlog
from a2a.server.events import Event as A2AEvent
from a2a.types import (
    Artifact,
    TaskArtifactUpdateEvent,
    TaskState,
    TaskStatusUpdateEvent,
)
from a2ui.a2a import create_a2ui_part, get_a2ui_data
from a2ui.adk.a2a import A2uiEventConverter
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
from common.session import build_session_service, load_state
from common.text_parts import keep_user_facing_texts

from .a2ui import (
    attach_datasets,
    get_a2ui_processor,
    validate_a2ui_against_state,
)
from .agent import root_agent
from .card import build_agent_card
from .const import (
    A2UI_ARTIFACT_NAME,
    A2UI_TOOL_NAME,
    AGENT_NAME,
)

logger = structlog.get_logger(__name__)


async def _build_dashboard_messages(
    context: ExecutorContext, messages: list[dict[str, Any]], adk_event: Event
) -> list[dict[str, Any]]:
    """実データを付けた A2UI を返す。規約に合わない A2UI なら空を返す。"""
    state = await load_state(context)
    # この画面がどちらの経路で作られたかを調べる。
    #   a. LLM が send_a2ui_json_to_client を呼んだ → イベントにそのツールの結果が入っている
    #   b. LLM が本文に直接 A2UI を書いた         → 入っていない
    # get_function_responses() は、イベントに入っているツールの結果の一覧を返す。
    # その中に send_a2ui_json_to_client の結果が1つでもあれば a とみなす
    from_tool = any(
        response.name == A2UI_TOOL_NAME
        for response in adk_event.get_function_responses()
    )
    logger.debug(
        "dashboard_build_started",
        route="a. ツール経由" if from_tool else "b. 本文に直接",
        surface_ids=[
            message["createSurface"].get("surfaceId")
            for message in messages
            if "createSurface" in message
        ],
    )
    if not from_tool:
        # a は validate_a2ui_tool_callback で検査済み。b は通っていないので、ここで検査する
        error = validate_a2ui_against_state(messages, state)
        if error:
            logger.warning("inline_a2ui_dropped", error=error)
            return []

    # 数値の書き間違いを防ぐため、実データは LLM ではなくここで付ける
    return attach_datasets(messages, state)


async def _to_user_facing_events(
    context: ExecutorContext, a2a_event: A2AEvent, adk_event: Event
) -> A2AEvent | list[A2AEvent]:
    """変換後の A2A イベントを、外に出すものだけに絞る（ExecuteInterceptor の after_event）。

    ADK エージェントがイベントを1つ出すたびに呼ばれる。戻り値は A2A サーバーに渡り、
    空のリストを返すと何も送られない。

    送るかどうかは、ツールを使ったかではなく、イベントの中身で決める。

    - A2UI の画面: 実データを付け、artifact に変えて送る。
      send_a2ui_json_to_client の結果と、LLM が本文に直接書いた A2UI の両方が対象
    - 文章: そのまま送る。ツールの呼び出しと同じイベントに入っていれば、文章だけを取り出す
    - 失敗: そのまま送る（呼び出し元が気付けるように）
    - それ以外（data_agent の呼び出しと結果、send_a2ui_json_to_client の呼び出し、
      LLM の思考、空の文章）: 内部のやりとりなので送らない

    Args:
        context: 実行中のセッションを特定する情報。BigQuery の結果を state から読むのに使う
        a2a_event: event_converter が変換した後のイベント。ここから送るものを選ぶ
        adk_event: 変換前の元のイベント。A2UI がツール経由で作られたかを見分けるのに使う
    """
    # 加工するのは途中経過（status）だけ。失敗の通知は中身を変えずに通す
    if (
        not isinstance(a2a_event, TaskStatusUpdateEvent)
        or a2a_event.status.state == TaskState.TASK_STATE_FAILED
    ):
        return a2a_event

    # 1つのイベントに画面と文章の両方が入ることがあるため、別々に取り出して両方送る
    # --- 画面 ---
    parts = list(a2a_event.status.message.parts)
    logger.debug(
        "event_converted",
        adk_event=view_adk_event(adk_event),
        a2a_parts=view_a2a_parts(parts),
    )
    messages = [data for part in parts if (data := get_a2ui_data(part)) is not None]
    if messages:
        messages = await _build_dashboard_messages(context, messages, adk_event)

    # 検証で捨てられて空になることがあるため、もう一度確かめる
    events: list[A2AEvent] = []
    if messages:
        events.append(
            TaskArtifactUpdateEvent(
                task_id=a2a_event.task_id,
                context_id=a2a_event.context_id,
                artifact=Artifact(
                    artifact_id=str(uuid.uuid4()),
                    name=A2UI_ARTIFACT_NAME,
                    parts=[create_a2ui_part(message) for message in messages],
                ),
                last_chunk=True,
            )
        )

    # --- 文章 ---
    if text_event := keep_user_facing_texts(a2a_event):
        events.append(text_event)
    log_passed_events(events)
    return events


def build_executor() -> A2aAgentExecutor:
    # A2aAgent.set_up() から呼ばれるので、手元でも Agent Runtime でも起動時に必ず通る。
    # 設定しないと structlog の既定の動作になり、DEBUG ログ（質問とデータの中身）まで出る
    configure_logging("common", "okaki_analytics")
    return A2aAgentExecutor(
        runner=Runner(
            agent=root_agent,
            app_name=AGENT_NAME,
            plugins=build_plugins(),
            session_service=build_session_service(),
        ),
        config=A2aAgentExecutorConfig(
            request_converter=to_run_request,
            # ADK の標準の変換は A2UI を知らず、ただのツール結果として扱う。
            # 画面だと見分けられる media type を付けるため、A2UI 対応の変換に差し替える。
            # processor（部品の一覧と記法の読み取り）は、LLM が本文に直接書いた A2UI を読むのに使う
            event_converter=A2uiEventConverter(a2ui_processor=get_a2ui_processor()),
            # A2A サーバーの処理の途中に自前の処理を挟む仕組み。挟める場所は次の3つ
            #   before_agent: エージェントを動かす前（依頼の確認・書き換え）← ログを出すだけ
            #   after_event : イベントを1つ変換するたび（差し替え・追加・破棄）← 本体
            #   after_agent : 最後の完了・失敗の通知を送る前 ← 使っていない
            execute_interceptors=[
                ExecuteInterceptor(
                    before_agent=log_request, after_event=_to_user_facing_events
                )
            ],
        ),
        # ADK には依頼を処理する実装が2つあり、呼び出し元が「新しい方式で」と印を付けてくると
        # 新しいほうに切り替わる。新しいほうは上の event_converter を見ないため、画面が届かなくなる。
        # 印があっても従来の実装で動くように固定する。
        #
        # 新しいほうの設定項目（adk_event_converter）に A2uiEventConverter を渡すこともできない。
        # 変換の関数が受け取る引数が従来と違い、a2ui-adk 0.5.0 は従来の形にしか対応していないため。
        # 自分で変換を書けば使えるが、今は利点が少ないので、ライブラリが対応したら見直す
        use_legacy=True,
    )


def build_a2a_agent() -> A2aAgent:
    """手元のサーバーと Agent Runtime へのデプロイの両方で使う A2A アプリ。"""
    return A2aAgent(
        agent_card=build_agent_card(), agent_executor_builder=build_executor
    )
