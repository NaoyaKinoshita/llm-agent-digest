"""A2A クライアントとして質問を送り、返ってきた artifact とパートを表示する。

使い方（agents/ で実行。先に scripts.serve_local を起動しておく）:
    uv run python -m scripts.ask "おかき別の月間販売袋数をグラフで見せて"
    uv run python -m scripts.ask "その中で1位は？" --context-id <前回表示された context_id>

Agent Runtime に送るときは、deployments.deploy が最後に表示する URL を --url に渡す。
"""

import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path

import httpx
from a2a.client import A2ACardResolver, ClientConfig, ClientFactory
from a2a.types import (
    AgentCard,
    Message,
    Part,
    Role,
    SendMessageRequest,
    Task,
    TaskState,
)
from a2a.utils.constants import TransportProtocol
from dotenv import load_dotenv
from google.protobuf.json_format import MessageToDict

from common.runtime_auth import RuntimeAuth

DEFAULT_URL = "http://127.0.0.1:8001/a2a"
CARD_PATH = "/card"
TIMEOUT_SEC = 300


def _show(line: str = "") -> None:
    sys.stdout.write(f"{line}\n")


def _show_part(part: Part, *, full: bool) -> None:
    if part.WhichOneof("content") == "text":
        _show(f"  [text] {part.text}")
        return
    body = json.dumps(MessageToDict(part.data), ensure_ascii=False, indent=2)
    summary = body if full else f"{' '.join(body.split())[:160]}…"
    _show(f"  [{part.media_type}] {summary}")


async def _send_text(
    http: httpx.AsyncClient, card: AgentCard, text: str, context_id: str
) -> Task:
    client = ClientFactory(
        ClientConfig(
            streaming=False,
            httpx_client=http,
            supported_protocol_bindings=[TransportProtocol.HTTP_JSON],
        )
    ).create(card)
    request = SendMessageRequest(
        message=Message(
            message_id=str(uuid.uuid4()),
            context_id=context_id,
            role=Role.ROLE_USER,
            parts=[Part(text=text)],
        )
    )
    # ストリーミングなしなので、届くのは最後の Task の1つだけ
    async for response in client.send_message(request):
        return response.task
    raise RuntimeError("応答がありません")


async def ask(question: str, url: str, context_id: str, *, full: bool) -> int:
    async with httpx.AsyncClient(timeout=TIMEOUT_SEC, auth=RuntimeAuth()) as http:
        card = await A2ACardResolver(http, url, CARD_PATH).get_agent_card()
        _show(f"Agent Card: {card.name} — {card.description}")
        for skill in card.skills:
            _show(f"  skill: {skill.name}（{skill.description}）")

        task = await _send_text(http, card, question, context_id)
        _show(f"\nTask: {TaskState.Name(task.status.state)}")
        _show(f"context_id: {task.context_id}")
        for artifact in task.artifacts:
            _show(f"artifact: {artifact.name or '(名前なし)'}")
            for part in artifact.parts:
                _show_part(part, full=full)
        if task.status.state != TaskState.TASK_STATE_COMPLETED:
            for part in task.status.message.parts:
                _show_part(part, full=full)
            return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--context-id", default=None, help="会話を続けるときに指定")
    parser.add_argument("--full", action="store_true", help="JSON を省略せず表示")
    args = parser.parse_args()
    # Agent Runtime に送るときの認証で、課金先のプロジェクトを読む
    load_dotenv(Path(__file__).resolve().parent.parent / ".env.local")
    return asyncio.run(
        ask(
            args.question,
            args.url,
            args.context_id or str(uuid.uuid4()),
            full=args.full,
        )
    )


if __name__ == "__main__":
    sys.exit(main())
