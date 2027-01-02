"""A2A サーバーに渡したもの（外に出すもの）を DEBUG ログに出す。全エージェント共通。"""

import structlog
from a2a.server.events import Event as A2AEvent
from a2a.types import TaskArtifactUpdateEvent

from .view import view_a2a_parts

logger = structlog.get_logger(__name__)


def log_passed_events(events: list[A2AEvent]) -> None:
    # ここで出すのは A2A サーバーに渡した時点。呼び出し元に届くのは完了後
    for event in events:
        is_artifact = isinstance(event, TaskArtifactUpdateEvent)
        sent = event.artifact if is_artifact else event.status.message
        logger.debug(
            "passed_to_server",
            passed_as="artifact" if is_artifact else "status",
            parts=view_a2a_parts(sent.parts),
        )
    if not events:
        logger.debug("not_sent", reason="内部のやりとりのため外に出さない")
