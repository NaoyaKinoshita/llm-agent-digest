"""API の入口。起動方法は README.md を参照。"""

import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI

from apps.v1.chat.router import router as chat_router
from common.log import configure_logging
from infrastructure.orchestrator import OrchestratorClient
from infrastructure.runtime_auth import RuntimeAuth

# Agent Runtime は約3分で打ち切って 400 を返す。その返事を受け取れるよう、少し長く待つ
REQUEST_TIMEOUT_SEC = 200


def build_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SEC, auth=RuntimeAuth())


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    load_dotenv(Path(__file__).resolve().parent / ".env.local")
    configure_logging("apps", "infrastructure")
    async with build_http_client() as http:
        # 全部の質問で使い回す。取り出すのは chat/router.py の get_orchestrator
        app.state.orchestrator = OrchestratorClient(
            http, os.environ["ORCHESTRATOR_URL"]
        )
        yield


app = FastAPI(title="A2A おかきサンプル API", lifespan=lifespan)
app.include_router(chat_router, prefix="/api/v1")
