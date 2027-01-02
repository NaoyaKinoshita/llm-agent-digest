"""質問を orchestrator に送り、返ってきたタスクを画面向けのイベントに変える。"""

import asyncio
import time
import uuid
from collections.abc import AsyncIterator, Iterator

import structlog
from a2a.client.errors import A2AClientTimeoutError
from a2a.types import Artifact, TaskState
from a2a.utils.errors import A2AError
from google.auth.exceptions import GoogleAuthError
from google.protobuf.json_format import MessageToDict

from infrastructure.orchestrator import OrchestratorClient

from .const import FAILED_MESSAGE, RUNTIME_CUTOFF_SEC, TIMEOUT_MESSAGE
from .schema import (
    ChatEvent,
    ChatRequest,
    DoneEvent,
    ErrorEvent,
    PartEvent,
    StartedEvent,
    TextEvent,
)

logger = structlog.get_logger(__name__)


async def answer(
    request: ChatRequest, orchestrator: OrchestratorClient
) -> AsyncIterator[ChatEvent]:
    context_id = str(request.context_id or uuid.uuid4())
    logger.info(
        "question_received", context_id=context_id, text_length=len(request.text)
    )
    logger.debug("question_text", context_id=context_id, text=request.text)
    # 会話 ID は、答えを待つ前に渡す。この後で時間切れや失敗になっても、画面は同じ会話の
    # 続きとして次の質問を送れる
    yield StartedEvent(context_id=context_id)

    started_at = time.monotonic()
    try:
        task = await orchestrator.send(request.text, context_id)
        events = [event for item in task.artifacts for event in _to_events(item)]
    except asyncio.CancelledError:
        logger.info(
            "client_disconnected",
            context_id=context_id,
            elapsed_sec=_elapsed(started_at),
        )
        raise
    except Exception as error:  # noqa: BLE001
        # SSE を始めた後に例外が外へ出ると、画面には理由なく接続が切れて見える。
        # SDK は A2AError のほかに ValueError なども投げるので、ここですべて受ける
        yield _to_error_event(error, context_id, _elapsed(started_at))
        return

    is_completed = task.status.state == TaskState.TASK_STATE_COMPLETED
    if not is_completed:
        logger.warning(
            "answer_not_completed",
            context_id=context_id,
            task_id=task.id,
            state=TaskState.Name(task.status.state),
        )
    logger.info(
        "answer_received",
        context_id=context_id,
        events=[event.name for event in events],
        agents=sorted({e.agent for e in events if isinstance(e, PartEvent)}),
        elapsed_sec=_elapsed(started_at),
    )
    # 失敗したときも、できあがっている画面があれば見せる
    for event in events:
        logger.debug("event_sent", name=event.name, body=event.model_dump())
        yield event
    # 完了でも中身が空のことがあり、そのまま終えると画面に何も出ない
    if is_completed and events:
        yield DoneEvent()
    else:
        yield ErrorEvent(message=FAILED_MESSAGE)


def _to_error_event(
    error: Exception, context_id: str, elapsed_sec: float
) -> ErrorEvent:
    timed_out = (
        isinstance(error, A2AClientTimeoutError) or elapsed_sec >= RUNTIME_CUTOFF_SEC
    )
    # 想定外の例外は、文章に答えの一部が入ることがあるので種類だけを残す
    is_known = isinstance(error, (A2AError, GoogleAuthError))
    logger.error(
        "orchestrator_timeout" if timed_out else "orchestrator_failed",
        context_id=context_id,
        error_type=type(error).__name__,
        error=str(error) if is_known else None,
        elapsed_sec=elapsed_sec,
    )
    return ErrorEvent(message=TIMEOUT_MESSAGE if timed_out else FAILED_MESSAGE)


def _to_events(artifact: Artifact) -> Iterator[TextEvent | PartEvent]:
    for part in artifact.parts:
        kind = part.WhichOneof("content")
        if kind == "text":
            if part.text:
                yield TextEvent(text=part.text)
        elif kind == "data":
            yield PartEvent(
                artifact_id=artifact.artifact_id,
                artifact_name=artifact.name,
                agent=MessageToDict(artifact.metadata).get("agent", ""),
                media_type=part.media_type,
                data=MessageToDict(part.data),
            )
        else:
            # ファイル（raw / url）を返すエージェントはまだ無い
            logger.warning("part_skipped", kind=kind, media_type=part.media_type)


def _elapsed(started_at: float) -> float:
    return round(time.monotonic() - started_at, 1)
