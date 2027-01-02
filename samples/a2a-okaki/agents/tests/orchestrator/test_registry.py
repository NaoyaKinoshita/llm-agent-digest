from collections.abc import Callable
from typing import Any

import pytest
from requests import ConnectionError as RequestsConnectionError

from orchestrator import registry
from orchestrator.const import AGENT_NAME
from orchestrator.registry import AgentDirectory

from .registry_entry import build_entry

pytestmark = pytest.mark.anyio


def _set_url(entry: dict[str, Any], url: str) -> None:
    entry["protocols"][0]["interfaces"][0]["url"] = url


def _replace_in_url(old: str, new: str) -> Callable[[dict[str, Any]], None]:
    def mutate(entry: dict[str, Any]) -> None:
        url = entry["protocols"][0]["interfaces"][0]["url"]
        _set_url(entry, url.replace(old, new))

    return mutate


async def _list_names(
    monkeypatch: pytest.MonkeyPatch, entries: list[dict[str, Any]]
) -> list[str]:
    monkeypatch.setattr(registry, "_fetch_entries", lambda: entries)
    return [agent.name for agent in await AgentDirectory().list_agents()]


async def test_送信先を本当のURLの1件だけに差し替える(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(registry, "_fetch_entries", lambda: [build_entry("writer")])
    (agent,) = await AgentDirectory().list_agents()
    urls = [item.url for item in agent.card.supported_interfaces]
    assert urls == [
        (
            "https://asia-northeast1-aiplatform.googleapis.com/v1beta1/projects/1"
            "/locations/asia-northeast1/reasoningEngines/111/a2a"
        )
    ]


@pytest.mark.parametrize(
    "mutate",
    [
        pytest.param(
            _replace_in_url(
                "asia-northeast1-aiplatform.googleapis.com", "evil.example.com"
            ),
            id="別のホスト",
        ),
        pytest.param(_replace_in_url("/111/", "/999/"), id="印と違うRuntime"),
        pytest.param(_replace_in_url("https://", "http://"), id="暗号化なし"),
        pytest.param(lambda entry: entry.pop("attributes"), id="印が無い"),
        pytest.param(lambda entry: entry.pop("card"), id="cardが無い"),
        pytest.param(
            lambda entry: entry["protocols"][0].update(type="CUSTOM"), id="A2Aでない"
        ),
        pytest.param(lambda entry: entry.update(displayName=AGENT_NAME), id="自分自身"),
        pytest.param(
            lambda entry: entry["card"]["content"].pop("supportedInterfaces"),
            id="送信先の欄が無い",
        ),
        pytest.param(
            lambda entry: entry["card"]["content"].update(skills="x"), id="型が違う"
        ),
        pytest.param(lambda entry: _set_url(entry, "https://a:bad/"), id="不正なURL"),
    ],
)
async def test_使えない登録だけを除き_ほかの相手は残す(
    monkeypatch: pytest.MonkeyPatch, mutate: Callable[[dict[str, Any]], None]
) -> None:
    bad = build_entry("bad")
    mutate(bad)
    assert await _list_names(monkeypatch, [bad, build_entry("good", "222")]) == ["good"]


async def test_Registryの障害中は前の一覧を使い_復旧したら取り直す(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail() -> list[dict[str, Any]]:
        raise RequestsConnectionError("down")

    now = 1000.0
    monkeypatch.setattr(registry.time, "monotonic", lambda: now)
    directory = AgentDirectory()

    async def names() -> list[str]:
        return [agent.name for agent in await directory.list_agents()]

    monkeypatch.setattr(registry, "_fetch_entries", fail)
    assert await names() == []

    monkeypatch.setattr(registry, "_fetch_entries", lambda: [build_entry("a")])
    assert await names() == ["a"]

    # 覚えている間は取りに行かない
    monkeypatch.setattr(
        registry, "_fetch_entries", lambda: [build_entry("a"), build_entry("b", "222")]
    )
    assert await names() == ["a"]

    now += registry.REGISTRY_CACHE_SEC + 1
    monkeypatch.setattr(registry, "_fetch_entries", fail)
    assert await names() == ["a"]

    monkeypatch.setattr(
        registry, "_fetch_entries", lambda: [build_entry("a"), build_entry("b", "222")]
    )
    assert await names() == ["a", "b"]
