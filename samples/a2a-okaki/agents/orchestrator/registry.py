"""頼める相手を Agent Registry から見つける。

エージェントを Agent Runtime にデプロイすると、Agent Registry に自動で登録される。
ここで一覧を取り直すので、エージェントを増やしても orchestrator の変更や再起動は要らない。
"""

import asyncio
import time
from dataclasses import dataclass
from typing import Any

import google.auth
import httpx
import structlog
from a2a.types import AgentCard, AgentInterface
from a2a.utils.constants import TransportProtocol
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import AuthorizedSession
from google.protobuf.json_format import ParseDict, ParseError
from requests import RequestException

from common.runtime_auth import RUNTIME_HOST_SUFFIX

from .const import (
    AGENT_NAME,
    GOOGLE_CLOUD_PROJECT,
    REGISTRY_CACHE_SEC,
    REGISTRY_LOCATION,
    REGISTRY_TIMEOUT_SEC,
)

logger = structlog.get_logger(__name__)

REGISTRY_URL = (
    "https://agentregistry.googleapis.com/v1"
    f"/projects/{GOOGLE_CLOUD_PROJECT}/locations/{REGISTRY_LOCATION}/agents"
)
# 登録データの項目名。どの Agent Runtime のものかを示す印（RuntimeReference）を Google が書き込む
RUNTIME_REFERENCE_KEY = "agentregistry.googleapis.com/system/RuntimeReference"


@dataclass(frozen=True)
class RemoteAgent:
    """頼める相手。card.supported_interfaces の URL が送信先になる。"""

    name: str
    card: AgentCard


def _find_a2a_url(entry: dict[str, Any]) -> str | None:
    for protocol in entry.get("protocols", []):
        if protocol.get("type") != "A2A_AGENT":
            continue

        for interface in protocol.get("interfaces", []):
            if url := interface.get("url"):
                return url
    return None


def _is_own_runtime(entry: dict[str, Any], url: str) -> bool:
    """自分のプロジェクトの Agent Runtime にデプロイしたエージェントか。

    Registry には Google が用意したエージェント（Workspace Agent など）も載っている。質問の中身と
    認証のトークンを送る相手なので、Google が付けた印（RuntimeReference）と URL が一致するものだけを使う。

        印  //aiplatform.googleapis.com/projects/…/reasoningEngines/<番号>
        URL https://<リージョン>-aiplatform.googleapis.com/v1beta1/projects/…/reasoningEngines/<番号>/a2a

    片方だけでは足りない。
      - 印だけ: URL が別のサーバーを向いた登録も通り、質問とトークンがそこへ送られる
      - ホストだけ: Google Cloud の利用者みんなが使うホストなので、他人のエージェントも通る
    """
    reference = entry.get("attributes", {}).get(RUNTIME_REFERENCE_KEY, {}).get("uri")
    if not reference:
        return False

    resource = reference.removeprefix("//aiplatform.googleapis.com/")
    target = httpx.URL(url)
    return (
        target.scheme == "https"
        and target.host.endswith(RUNTIME_HOST_SUFFIX)
        and target.path.endswith(f"/{resource}/a2a")
    )


def _find_skip_reason(entry: dict[str, Any], url: str | None) -> str | None:
    """この登録を使わない理由。使うなら None を返す。"""
    if url is None:
        return "A2A のエージェントではない"
    if not entry.get("card", {}).get("content"):
        return "Agent Card が無い"
    if not _is_own_runtime(entry, url):
        return "自分のプロジェクトの Agent Runtime のものと確認できない"
    if entry.get("displayName") == AGENT_NAME:
        # 自分に頼むと終わらなくなる
        return "自分自身"
    return None


def _to_remote_agent(entry: dict[str, Any]) -> RemoteAgent | None:
    """登録データを、頼める相手に直す。使わないものなら None を返す。"""
    name = entry.get("displayName", "")
    url = _find_a2a_url(entry)
    skip_reason = _find_skip_reason(entry, url)
    logger.debug(
        "registry_entry_checked",
        agent=name,
        used=skip_reason is None,
        skip_reason=skip_reason,
        types=[protocol.get("type") for protocol in entry.get("protocols", [])],
        a2a_url=url,
        runtime_reference=entry.get("attributes", {}).get(RUNTIME_REFERENCE_KEY),
    )
    if url is None or skip_reason:
        return None
    content = entry["card"]["content"]

    card = ParseDict(content, AgentCard(), ignore_unknown_fields=True)
    if not card.supported_interfaces:
        raise ValueError("card に supportedInterfaces がありません")

    # 登録された card の送信先は http://localhost:9999/ のままなので、本当の URL に差し替える。
    # Runtime の番号はデプロイするまで決まらないため、SDK の create_agent_card がこの仮の値を入れる。
    # 起動時に本当の URL に直るのは Runtime が返す card だけで、Registry の card は直らない
    # 仮の値を残すと、そちらへ送るおそれがあるので消す（protobuf の一覧は = [] で代入できない）
    version = card.supported_interfaces[0].protocol_version
    del card.supported_interfaces[:]
    card.supported_interfaces.append(
        AgentInterface(
            url=url,
            protocol_binding=TransportProtocol.HTTP_JSON,
            protocol_version=version,
        )
    )
    return RemoteAgent(name=name, card=card)


def _to_remote_agents(entries: list[dict[str, Any]]) -> list[RemoteAgent]:
    agents = []
    for entry in entries:
        try:
            agent = _to_remote_agent(entry)
        except (ParseError, httpx.InvalidURL, ValueError) as error:
            # 壊れた登録が1件あっても、ほかの相手には頼めるようにする
            logger.warning(
                "registry_entry_invalid",
                agent=entry.get("displayName"),
                error=f"{type(error).__name__}: {error}",
            )
            continue
        if agent:
            agents.append(agent)
    return agents


def _fetch_entries() -> list[dict[str, Any]]:
    """Registry の登録を全部取る。通信の間は待つので、別のスレッドで動かすこと。"""
    credentials, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    entries: list[dict[str, Any]] = []
    params: dict[str, str] = {}
    with AuthorizedSession(credentials) as session:
        while True:
            logger.debug("registry_request_sent", url=REGISTRY_URL, params=params)
            response = session.get(
                REGISTRY_URL, params=params, timeout=REGISTRY_TIMEOUT_SEC
            )
            response.raise_for_status()
            page = response.json()
            entries.extend(page.get("agents", []))
            logger.debug(
                "registry_page_received",
                elapsed_sec=round(response.elapsed.total_seconds(), 2),
                agents=[agent.get("displayName") for agent in page.get("agents", [])],
                has_next_page="nextPageToken" in page,
            )
            if not (page_token := page.get("nextPageToken")):
                return entries

            params = {"pageToken": page_token}


class AgentDirectory:
    """頼める相手の一覧。少しの間だけ覚えておき、質問のたびに Registry を呼ばないようにする。"""

    def __init__(self) -> None:
        self._agents: list[RemoteAgent] = []
        self._expires_at = 0.0

    async def list_agents(self) -> list[RemoteAgent]:
        remaining_sec = self._expires_at - time.monotonic()
        if remaining_sec > 0:
            logger.debug(
                "registry_cache_used",
                agents=[agent.name for agent in self._agents],
                remaining_sec=round(remaining_sec),
            )
            return self._agents

        try:
            entries = await asyncio.to_thread(_fetch_entries)
        except (RequestException, GoogleAuthError) as error:
            # 前に取った一覧があれば、それで続ける
            logger.warning(
                "registry_unavailable",
                error=f"{type(error).__name__}: {error}",
                known_agents=[agent.name for agent in self._agents],
            )
            return self._agents

        self._agents = _to_remote_agents(entries)
        self._expires_at = time.monotonic() + REGISTRY_CACHE_SEC
        logger.debug(
            "registry_loaded",
            agents=[agent.name for agent in self._agents],
            used_count=len(self._agents),
            # 使わない登録（自分自身や A2A でないものなど）も含めた、Registry 全体の数
            registry_total_count=len(entries),
            cache_sec=REGISTRY_CACHE_SEC,
        )
        return self._agents
