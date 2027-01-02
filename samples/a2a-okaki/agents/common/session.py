"""会話と state の保存先を選び、state を読む。全エージェント共通。"""

import os
from typing import Any

from google.adk.a2a.executor.executor_context import ExecutorContext
from google.adk.sessions.base_session_service import (
    BaseSessionService,
    GetSessionConfig,
)
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.adk.sessions.vertex_ai_session_service import VertexAiSessionService


def build_session_service() -> BaseSessionService:
    """会話と state（SQL の結果など）の保存先を選ぶ。

    Agent Runtime は1台の中で複数のプロセスを動かし、メモリは共有されない。メモリに置くと、
    続きの質問が別のプロセスに届いたときに会話が分からなくなるため、外の Sessions に保存する。
    """
    # Agent Runtime の上でだけ設定される環境変数。手元ではメモリに置く
    runtime_id = os.environ.get("GOOGLE_CLOUD_AGENT_ENGINE_ID")
    if runtime_id is None:
        return InMemorySessionService()
    return VertexAiSessionService(
        project=os.environ["GOOGLE_CLOUD_PROJECT"],
        # GOOGLE_CLOUD_LOCATION は Gemini の呼び出し先（global）なので使わない
        location=os.environ["GOOGLE_CLOUD_AGENT_ENGINE_LOCATION"],
        agent_engine_id=runtime_id,
    )


async def load_state(context: ExecutorContext) -> dict[str, Any]:
    """実行中のセッションの state を、保存先から読み直して返す。"""
    session = await context.runner.session_service.get_session(
        app_name=context.app_name,
        user_id=context.user_id,
        session_id=context.session_id,
        # 使うのは state だけなので、会話のイベントは読まない
        config=GetSessionConfig(num_recent_events=0),
    )
    if session is None:
        raise RuntimeError(f"session not found: {context.session_id}")
    return session.state
