import google.auth
import httpx
import pytest

from common.runtime_auth import RuntimeAuth

from ..fake_credentials import FakeCredentials

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize(
    ("url", "has_token"),
    [
        ("https://asia-northeast1-aiplatform.googleapis.com/a2a", True),
        ("http://asia-northeast1-aiplatform.googleapis.com/a2a", False),
        ("https://evil.example.com/a2a", False),
        ("https://x-aiplatform.googleapis.com.evil.example.com/a2a", False),
        ("http://127.0.0.1:8001/a2a", False),
    ],
)
async def test_トークンはAgentRuntimeにだけ送る(
    monkeypatch: pytest.MonkeyPatch, url: str, has_token: bool
) -> None:
    monkeypatch.setattr(google.auth, "default", lambda **_: (FakeCredentials(), "p"))
    sent: list[httpx.Request] = []

    def reply(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(reply), auth=RuntimeAuth()
    ) as http:
        await http.get(url)
    assert ("authorization" in sent[0].headers) is has_token


async def test_認証情報は1回だけ読み_使い回す(monkeypatch: pytest.MonkeyPatch) -> None:
    loaded: list[FakeCredentials] = []

    def load(**_: object) -> tuple[FakeCredentials, str]:
        loaded.append(FakeCredentials())
        return loaded[-1], "p"

    monkeypatch.setattr(google.auth, "default", load)
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200)),
        auth=RuntimeAuth(),
    ) as http:
        for _ in range(2):
            await http.get("https://asia-northeast1-aiplatform.googleapis.com/a2a")
    assert len(loaded) == 1
