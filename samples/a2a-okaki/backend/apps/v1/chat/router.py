from collections.abc import AsyncIterable
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent

from infrastructure.orchestrator import OrchestratorClient

from . import service
from .schema import ChatRequest

router = APIRouter(prefix="/chat", tags=["chat"])


def get_orchestrator(request: Request) -> OrchestratorClient:
    """起動時に main.py の lifespan が作ったクライアントを取り出す。

    app.state は、アプリ全体で使い回すものを置く FastAPI の場所。
    """
    return request.app.state.orchestrator


@router.post("/messages", response_class=EventSourceResponse)
async def send_message(
    body: ChatRequest,
    orchestrator: Annotated[OrchestratorClient, Depends(get_orchestrator)],
) -> AsyncIterable[ServerSentEvent]:
    """質問を送り、答えを SSE で受け取る。

    答えが出るまで2分ほどかかることがある。待つ間は FastAPI が15秒ごとに
    コメント行（ping）を送るので、途中の中継で接続を切られにくい。
    """
    async for event in service.answer(body, orchestrator):
        yield ServerSentEvent(event=event.name, data=event)
