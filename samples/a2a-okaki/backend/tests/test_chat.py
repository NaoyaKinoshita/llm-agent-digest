"""質問の受付から SSE までを、orchestrator の HTTP の返事だけを差し替えて確かめる。"""

import json
import uuid
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from google.auth.exceptions import RefreshError

from apps.v1.chat import service
from apps.v1.chat.const import (
    FAILED_MESSAGE,
    MAX_TEXT_LENGTH,
    RUNTIME_CUTOFF_SEC,
    TIMEOUT_MESSAGE,
)
from apps.v1.chat.router import get_orchestrator
from infrastructure.orchestrator import OrchestratorClient
from infrastructure.runtime_auth import RuntimeAuth
from main import REQUEST_TIMEOUT_SEC, app, build_http_client

URL = "http://orchestrator.test/a2a"
CARD = {
    "name": "orchestrator",
    "description": "窓口",
    "version": "1",
    "supportedInterfaces": [
        {"url": URL, "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0"}
    ],
    "capabilities": {},
    "defaultInputModes": ["text/plain"],
    "defaultOutputModes": ["text/plain"],
    "skills": [],
}
SCREEN = {
    "artifactId": "a1",
    "name": "dashboard",
    "metadata": {"agent": "okaki_analytics"},
    "parts": [
        {"data": {"createSurface": {"surfaceId": "s"}}, "mediaType": "x/ui"},
        {"data": {"updateDataModel": {"rows": [1, 2]}}, "mediaType": "x/ui"},
    ],
}
TEXT = {"artifactId": "a2", "parts": [{"text": "答えです"}]}

Reply = Callable[[httpx.Request], httpx.Response]


def _task(state: str, *artifacts: dict[str, Any]) -> Reply:
    body = {
        "task": {
            "id": "t",
            "contextId": "c",
            "status": {"state": state},
            "artifacts": list(artifacts),
        }
    }
    return lambda _: httpx.Response(200, json=body)


class Api:
    """差し替えた orchestrator と、API を呼ぶ口。"""

    def __init__(self, client: TestClient) -> None:
        self.reply: Reply = _task("TASK_STATE_COMPLETED", TEXT)
        self.sent: list[dict[str, Any]] = []
        self.card_count = 0
        self._client = client

    def handle(self, request: httpx.Request) -> httpx.Response:
        if str(request.url) == f"{URL}/card":
            self.card_count += 1
            return httpx.Response(200, json=CARD)
        body = json.loads(request.content)
        # 完了を待たない指定を付けると、答えの無いタスクが返ってしまう
        assert not body.get("configuration", {}).get("returnImmediately")
        self.sent.append(body["message"])
        return self.reply(request)

    def post(self, **body: object) -> httpx.Response:
        return self._client.post("/api/v1/chat/messages", json=body)

    def ask(self, **body: object) -> list[tuple[str, dict[str, Any]]]:
        response = self.post(**({"text": "質問"} | body))
        assert response.headers["content-type"].startswith("text/event-stream")
        events = []
        for block in response.text.strip().split("\n\n"):
            fields = dict(line.split(": ", 1) for line in block.splitlines())
            events.append((fields["event"], json.loads(fields["data"])))
        return events


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> Iterator[Api]:
    monkeypatch.setenv("ORCHESTRATOR_URL", URL)
    # 手元の .env.local で DEBUG にしていても、結果が変わらないようにする
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    with TestClient(app) as client:
        fake = Api(client)
        orchestrator = OrchestratorClient(
            httpx.AsyncClient(transport=httpx.MockTransport(fake.handle)), URL
        )
        app.dependency_overrides[get_orchestrator] = lambda: orchestrator
        yield fake
        app.dependency_overrides.clear()


def test_画面と文章を種類ごとのイベントで返す(api: Api) -> None:
    api.reply = _task("TASK_STATE_COMPLETED", SCREEN, TEXT)
    events = api.ask()
    assert [name for name, _ in events] == ["started", "part", "part", "text", "done"]
    assert events[2][1] == {
        "artifact_id": "a1",
        "artifact_name": "dashboard",
        "agent": "okaki_analytics",
        "media_type": "x/ui",
        "data": {"updateDataModel": {"rows": [1, 2]}},
    }
    assert events[3][1] == {"text": "答えです"}


def test_会話IDを渡すと同じ会話として送る(api: Api) -> None:
    context_id = str(uuid.uuid4())
    events = api.ask(text="続き", context_id=context_id)
    assert events[0] == ("started", {"context_id": context_id})
    assert api.sent[0]["contextId"] == context_id
    assert api.sent[0]["parts"] == [{"text": "続き"}]


def test_会話IDが無ければ質問ごとに新しく作る(api: Api) -> None:
    first, second = (api.ask()[0][1]["context_id"] for _ in range(2))
    assert first != second
    assert [message["contextId"] for message in api.sent] == [first, second]


def test_AgentCardは1回だけ読む(api: Api) -> None:
    api.ask()
    api.ask()
    assert api.card_count == 1


def test_失敗しても_できた画面は見せてからエラーにする(api: Api) -> None:
    api.reply = _task("TASK_STATE_FAILED", SCREEN)
    events = api.ask()
    assert [name for name, _ in events] == ["started", "part", "part", "error"]


def test_完了でも中身が空ならエラーにする(api: Api) -> None:
    api.reply = _task("TASK_STATE_COMPLETED")
    assert api.ask()[1:] == [("error", {"message": FAILED_MESSAGE})]


def test_通信の失敗は理由を画面に出さない(api: Api) -> None:
    api.reply = lambda _: httpx.Response(403, text="secret-project")
    assert api.ask()[1:] == [("error", {"message": FAILED_MESSAGE})]


def test_時間切れは専用の案内にする(api: Api) -> None:
    def time_out(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout")

    api.reply = time_out
    assert api.ask()[1:] == [("error", {"message": TIMEOUT_MESSAGE})]


@pytest.mark.parametrize(
    "body",
    [
        {"text": "  "},
        {"text": "あ" * (MAX_TEXT_LENGTH + 1)},
        {"text": "質問", "context_id": "../other"},
    ],
)
def test_形の合わない質問は送らずに断る(api: Api, body: dict[str, str]) -> None:
    assert api.post(**body).status_code == 422
    assert api.sent == []


def _raise(error: Exception) -> Reply:
    def reply(_: httpx.Request) -> httpx.Response:
        raise error

    return reply


@pytest.mark.parametrize(
    "reply",
    [
        lambda _: httpx.Response(200, json={}),
        lambda _: httpx.Response(200, json={"task": "壊れた形"}),
        lambda _: httpx.Response(200, content=b"\xff"),
        _raise(RefreshError("認証切れ")),
    ],
    ids=["空の返事", "形の違う返事", "読めない文字", "認証切れ"],
)
def test_想定外の失敗でも_SSEを切らずにエラーを返す(api: Api, reply: Reply) -> None:
    api.reply = reply
    events = api.ask()
    assert [name for name, _ in events] == ["started", "error"]
    assert events[1][1] == {"message": FAILED_MESSAGE}


def test_Runtimeの打ち切りは時間切れとして案内する(
    api: Api, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(service, "_elapsed", lambda _: RUNTIME_CUTOFF_SEC)
    api.reply = lambda _: httpx.Response(400)
    assert api.ask()[1:] == [("error", {"message": TIMEOUT_MESSAGE})]


def test_質問と答えの中身はINFOのログに出さない(
    api: Api, caplog: pytest.LogCaptureFixture
) -> None:
    api.ask(text="秘密の質問")
    assert "answer_received" in caplog.text
    assert "秘密の質問" not in caplog.text
    assert "答えです" not in caplog.text


def test_本番の通信は認証を付け_Runtimeの打ち切りより長く待つ() -> None:
    http = build_http_client()
    assert isinstance(http.auth, RuntimeAuth)
    assert http.timeout.read == REQUEST_TIMEOUT_SEC > RUNTIME_CUTOFF_SEC
