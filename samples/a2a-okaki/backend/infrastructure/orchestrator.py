"""orchestrator に A2A で質問を送る。"""

import uuid

import httpx
import structlog
from a2a.client import A2ACardResolver, Client, ClientConfig, ClientFactory
from a2a.types import Message, Part, Role, SendMessageRequest, Task
from a2a.utils.constants import TransportProtocol
from a2a.utils.errors import InvalidAgentResponseError

# Agent Runtime では、ホスト名のすぐ下ではなく A2A の URL の下に Agent Card がある
CARD_PATH = "/card"
# Card は小さいので、質問と同じ長さでは待たない（止まっていた Runtime の起動に
# 時間がかかる分は見込む）
CARD_TIMEOUT_SEC = 30

logger = structlog.get_logger(__name__)


class OrchestratorClient:
    def __init__(self, http: httpx.AsyncClient, url: str) -> None:
        self._http = http
        self._url = url
        self._client: Client | None = None

    async def send(self, text: str, context_id: str) -> Task:
        """質問を送り、終わるまで待って結果のタスクを返す。

        context_id が同じ質問は、orchestrator 側で同じ会話の続きになる。
        """
        client = await self._get_client()
        request = SendMessageRequest(
            message=Message(
                message_id=str(uuid.uuid4()),
                context_id=context_id,
                role=Role.ROLE_USER,
                parts=[Part(text=text)],
            )
        )
        # ストリーミングなしなので、届くのは最後のタスクの1つだけ
        async for response in client.send_message(request):
            if response.HasField("task"):
                return response.task
        raise InvalidAgentResponseError("orchestrator からタスクが返りませんでした")

    async def _get_client(self) -> Client:
        # 起動時ではなく最初の質問のときに読む。orchestrator が止まっていても API は起動できる
        if self._client is None:
            card = await A2ACardResolver(
                self._http, self._url, CARD_PATH
            ).get_agent_card(http_kwargs={"timeout": CARD_TIMEOUT_SEC})
            logger.info("agent_card_loaded", agent=card.name)
            self._client = ClientFactory(
                ClientConfig(
                    streaming=False,
                    httpx_client=self._http,
                    supported_protocol_bindings=[TransportProtocol.HTTP_JSON],
                )
            ).create(card)
        return self._client
