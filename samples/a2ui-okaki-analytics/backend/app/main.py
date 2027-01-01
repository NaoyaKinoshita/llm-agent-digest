"""BigQuery x A2UI v1.0 の最小 FastAPI SSE サーバー。

認証・Firestore・Cloud Tasks は使わず、POST /api/chat から text/event-stream（SSE）を返す。
"""

import logging
from pathlib import Path

from dotenv import load_dotenv

# models / service の import より先に .env を読み込む（実行ディレクトリに依存しない）
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from .models import ChatRequest
from .service import stream_chat

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="A2UI Okaki Analytics (SSE Sample)")


@app.post("/api/chat")
async def chat(request: ChatRequest) -> StreamingResponse:
    return StreamingResponse(
        stream_chat(request.question, request.session_id),
        media_type="text/event-stream; charset=utf-8",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
