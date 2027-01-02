"""Agent Runtime を呼ぶときの認証。

agents/common/runtime_auth.py と同じ内容。agents/ は Agent Runtime へそのまま送る単位で、
backend とは依存もデプロイも別なので、共有せずに写している。直すときは両方を直す。
"""

import asyncio
import threading
from collections.abc import AsyncGenerator

import google.auth
import httpx
from google.auth.credentials import Credentials
from google.auth.transport.requests import Request

RUNTIME_HOST_SUFFIX = "-aiplatform.googleapis.com"


class RuntimeAuth(httpx.Auth):
    """相手が Agent Runtime のときだけ、自分の Google 認証を付ける。

    質問の送信先は Agent Card に書かれた URL になる。別のホストが書かれていてもトークンが
    渡らないよう、リクエストごとに確かめる。トークンは使い回し、期限が切れたら取り直す。
    """

    def __init__(self) -> None:
        self._credentials: Credentials | None = None
        self._lock = threading.Lock()

    async def async_auth_flow(
        self, request: httpx.Request
    ) -> AsyncGenerator[httpx.Request, httpx.Response]:
        if request.url.scheme == "https" and request.url.host.endswith(
            RUNTIME_HOST_SUFFIX
        ):
            # トークンの取得は通信が終わるまで待つので、別のスレッドで動かす
            headers = await asyncio.to_thread(self._build_headers, request)
            request.headers.update(headers)
        yield request

    def _build_headers(self, request: httpx.Request) -> dict[str, str]:
        headers: dict[str, str] = {}
        with self._lock:
            if self._credentials is None:
                self._credentials, _ = google.auth.default(
                    scopes=["https://www.googleapis.com/auth/cloud-platform"]
                )
            self._credentials.before_request(
                Request(), request.method, str(request.url), headers
            )
        return headers
