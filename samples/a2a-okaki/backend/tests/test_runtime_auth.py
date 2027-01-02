import google.auth
import httpx
import pytest

from infrastructure.runtime_auth import RuntimeAuth

pytestmark = pytest.mark.anyio


class FakeCredentials:
    def before_request(
        self, _request: object, _method: str, _url: str, headers: dict[str, str]
    ) -> None:
        headers["authorization"] = "Bearer secret"


@pytest.mark.parametrize(
    ("url", "has_token"),
    [
        ("https://asia-northeast1-aiplatform.googleapis.com/a2a", True),
        ("http://asia-northeast1-aiplatform.googleapis.com/a2a", False),
        ("https://x-aiplatform.googleapis.com.evil.example.com/a2a", False),
        ("http://127.0.0.1:8003/a2a", False),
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
