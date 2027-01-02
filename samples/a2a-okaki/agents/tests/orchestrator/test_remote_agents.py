"""相手の HTTP の返事だけを偽物にし、ADK の Runner・AgentTool・RemoteA2aAgent は本物を通す。"""

import json
from collections.abc import AsyncGenerator, Callable
from functools import partial
from typing import Any

import google.auth
import httpx
import pytest
from a2a.types import (
    Message,
    Part,
    Role,
    TaskArtifactUpdateEvent,
    TaskState,
    TaskStatus,
    TaskStatusUpdateEvent,
)
from google.adk import Agent
from google.adk.events.event import Event
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from google.adk.runners import InMemoryRunner
from google.genai import types
from structlog.testing import capture_logs

from orchestrator import executor, registry, remote_agents
from orchestrator.const import REQUEST_TIMEOUT_SEC
from orchestrator.part_relay import PartRelay
from orchestrator.remote_agents import (
    ATTACHMENTS_NOTE,
    EMPTY_ANSWER,
    FAILED_NOTE,
    INVALID_REQUEST_ANSWER,
    UNREACHABLE_ANSWER,
    RemoteAgentToolset,
)

from ..fake_credentials import FakeCredentials
from .registry_entry import build_entry

pytestmark = pytest.mark.anyio

SCREEN = {"data": {"screen": 1}, "mediaType": "application/a2ui+json"}
Reply = Callable[[httpx.Request], httpx.Response]


class _ScriptedLlm(BaseLlm):
    """1回目に calls のツールをすべて同時に呼び、2回目に「終わり」と答える。"""

    calls: list[tuple[str, Any]]

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse]:
        is_answered = any(
            part.function_response
            for content in llm_request.contents
            for part in content.parts or []
        )
        parts = (
            [types.Part(text="終わり")]
            if is_answered
            else [
                types.Part(
                    function_call=types.FunctionCall(name=n, args={"request": text})
                )
                for n, text in self.calls
            ]
        )
        yield LlmResponse(content=types.Content(role="model", parts=parts))


def _task(
    *parts: dict[str, Any],
    state: str = "TASK_STATE_COMPLETED",
    reasons: tuple[str, ...] = (),
) -> httpx.Response:
    status: dict[str, Any] = {"state": state}
    if reasons:
        status["message"] = {
            "messageId": "m",
            "role": "ROLE_AGENT",
            "parts": [{"text": reason} for reason in reasons],
        }
    task: dict[str, Any] = {"id": "t", "contextId": "c", "status": status}
    if parts:
        task["artifacts"] = [
            {"artifactId": "a", "name": "dashboard", "parts": list(parts)}
        ]
    return httpx.Response(200, json={"task": task})


async def _ask(
    monkeypatch: pytest.MonkeyPatch,
    reply: Reply,
    calls: list[tuple[str, Any]] | None = None,
    plugins: list[BasePlugin] | None = None,
) -> tuple[dict[str, Any], list[TaskArtifactUpdateEvent], PartRelay]:
    """質問を1つ流し、ツールの結果（名前ごと）と、外へ出た成果物を返す。"""
    monkeypatch.setattr(
        registry,
        "_fetch_entries",
        lambda: [build_entry("analyst", "111"), build_entry("writer", "222")],
    )
    monkeypatch.setattr(google.auth, "default", lambda **_: (FakeCredentials(), "p"))
    monkeypatch.setattr(
        remote_agents.httpx,
        "AsyncClient",
        partial(httpx.AsyncClient, transport=httpx.MockTransport(reply)),
    )
    relay = PartRelay()
    monkeypatch.setattr(executor, "part_relay", relay)

    agent = Agent(
        name="orchestrator",
        model=_ScriptedLlm(model="fake", calls=calls or [("analyst", "調べて")]),
        tools=[RemoteAgentToolset(relay)],
    )
    runner = InMemoryRunner(agent=agent, app_name="test", plugins=plugins)
    session = await runner.session_service.create_session(app_name="test", user_id="u")
    results: dict[str, Any] = {}
    sent: list[TaskArtifactUpdateEvent] = []
    async for event in runner.run_async(
        user_id="u",
        session_id=session.id,
        new_message=types.Content(role="user", parts=[types.Part(text="質問")]),
    ):
        for response in event.get_function_responses():
            results[response.name] = response.response
        sent.extend(await _send_out(event))
    return results, sent, relay


async def _send_out(event: Event) -> list[TaskArtifactUpdateEvent]:
    status = TaskStatusUpdateEvent(
        task_id="t",
        context_id="c",
        status=TaskStatus(
            state=TaskState.TASK_STATE_WORKING,
            message=Message(
                message_id="m", role=Role.ROLE_AGENT, parts=[Part(text="")]
            ),
        ),
    )
    events = await executor._to_user_facing_events(None, status, event)
    return [item for item in events if isinstance(item, TaskArtifactUpdateEvent)]


async def test_文章はLLMに_画面は外に渡す(monkeypatch: pytest.MonkeyPatch) -> None:
    results, sent, relay = await _ask(
        monkeypatch, lambda _: _task(SCREEN, {"text": "1位は A"})
    )
    assert results["analyst"] == {"result": f"1位は A\n{ATTACHMENTS_NOTE}"}
    (event,) = sent
    assert event.artifact.name == "dashboard"
    assert event.artifact.metadata["agent"] == "analyst"
    assert [part.media_type for part in event.artifact.parts] == [SCREEN["mediaType"]]
    assert relay._artifacts_by_call == {}


async def test_依頼文だけを_新しい会話として送る(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[httpx.Request] = []

    def reply(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return _task({"text": "はい"})

    await _ask(monkeypatch, reply)
    (request,) = requests
    message = json.loads(request.content)["message"]
    assert "/reasoningEngines/111/" in str(request.url)
    assert [part["text"] for part in message["parts"]] == ["調べて"]
    assert not message.get("contextId")
    assert request.headers["authorization"] == "Bearer secret"
    assert request.extensions["timeout"]["read"] == REQUEST_TIMEOUT_SEC


async def test_同時に頼んでも画面が混ざらない(monkeypatch: pytest.MonkeyPatch) -> None:
    def reply(request: httpx.Request) -> httpx.Response:
        name = "analyst" if "/111/" in str(request.url) else "writer"
        return _task(
            {"data": {"by": name}, "mediaType": "x/y"}, {"text": f"{name} の答え"}
        )

    results, sent, _ = await _ask(
        monkeypatch, reply, [("analyst", "調べて"), ("writer", "書いて")]
    )
    assert results["analyst"]["result"].startswith("analyst の答え")
    assert results["writer"]["result"].startswith("writer の答え")
    made_by = {
        event.artifact.metadata["agent"]: event.artifact.parts[0]
        .data.struct_value.fields["by"]
        .string_value
        for event in sent
    }
    assert made_by == {"analyst": "analyst", "writer": "writer"}


@pytest.mark.parametrize(
    "state",
    [
        "TASK_STATE_FAILED",
        "TASK_STATE_CANCELED",
        "TASK_STATE_REJECTED",
        "TASK_STATE_INPUT_REQUIRED",
        "TASK_STATE_WORKING",
    ],
)
@pytest.mark.parametrize("parts", [(), (SCREEN,), ({"text": "途中の文章"}, SCREEN)])
async def test_完了でなければ_理由と終わっていないことをLLMに伝える(
    monkeypatch: pytest.MonkeyPatch, state: str, parts: tuple[dict[str, Any], ...]
) -> None:
    results, sent, _ = await _ask(
        monkeypatch, lambda _: _task(*parts, state=state, reasons=("理由", "補足"))
    )
    answer = results["analyst"]["result"]
    assert answer.count("理由\n補足") == 1
    assert answer.count("理由") == 1
    assert FAILED_NOTE in answer
    # それまでに作った画面は見せる
    assert len(sent) == (1 if parts else 0)


@pytest.mark.parametrize(
    ("state", "expected"),
    [("TASK_STATE_FAILED", "理由"), ("TASK_STATE_INPUT_REQUIRED", None)],
)
async def test_失敗の警告に_答えや聞き返しの中身を残さない(
    monkeypatch: pytest.MonkeyPatch, state: str, expected: str | None
) -> None:
    with capture_logs() as logs:
        await _ask(
            monkeypatch,
            lambda _: _task({"text": "売上は100"}, state=state, reasons=("理由",)),
        )
    (warning,) = [log for log in logs if log["log_level"] == "warning"]
    assert warning["event"] == "agent_failed"
    assert warning["reason"] == expected
    assert "売上は100" not in str(warning)


async def test_同じ相手に同時に2回頼んでも混ざらない(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def reply(request: httpx.Request) -> httpx.Response:
        text = json.loads(request.content)["message"]["parts"][0]["text"]
        return _task({"text": f"{text}の答え"})

    tools: list[remote_agents.RemoteAgentTool] = []
    original = remote_agents.RemoteAgentTool.run_async
    answers: dict[str, str] = {}

    async def spy(self: Any, *, args: dict[str, Any], tool_context: Any) -> str:
        tools.append(self)
        answer = await original(self, args=args, tool_context=tool_context)
        answers[args["request"]] = answer
        return answer

    monkeypatch.setattr(remote_agents.RemoteAgentTool, "run_async", spy)
    await _ask(monkeypatch, reply, [("analyst", "一"), ("analyst", "二")])
    assert answers == {"一": "一の答え", "二": "二の答え"}
    # 渡し終えた答えを持ち続けない
    assert [tool._answers_by_call for tool in tools] == [{}, {}]


async def test_相手の思考はLLMに渡さない(monkeypatch: pytest.MonkeyPatch) -> None:
    thought = {"text": "考え中", "metadata": {"adk_thought": True}}
    results, _, _ = await _ask(monkeypatch, lambda _: _task({"text": "答え"}, thought))
    assert results["analyst"] == {"result": "答え"}


async def test_思考だけなら空の答えとして扱う(monkeypatch: pytest.MonkeyPatch) -> None:
    thought = {"text": "考え中", "metadata": {"adk_thought": True}}
    results, _, _ = await _ask(monkeypatch, lambda _: _task(thought))
    assert results["analyst"] == {"result": EMPTY_ANSWER}


async def test_状態を持たないMessageの返事も扱う(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    message = {
        "messageId": "m",
        "role": "ROLE_AGENT",
        "parts": [{"text": "答え"}, SCREEN],
    }
    results, sent, _ = await _ask(
        monkeypatch, lambda _: httpx.Response(200, json={"message": message})
    )
    assert results["analyst"] == {"result": f"答え\n{ATTACHMENTS_NOTE}"}
    assert len(sent) == 1


async def test_答えが空なら_空だと伝える(monkeypatch: pytest.MonkeyPatch) -> None:
    results, _, _ = await _ask(monkeypatch, lambda _: _task())
    assert results["analyst"] == {"result": EMPTY_ANSWER}


@pytest.mark.parametrize("request_arg", ["", " ", 123, ["a"], None])
async def test_依頼文が正しくなければ_相手に送らない(
    monkeypatch: pytest.MonkeyPatch, request_arg: Any
) -> None:
    requests: list[httpx.Request] = []

    def reply(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return _task({"text": "はい"})

    results, _, _ = await _ask(monkeypatch, reply, [("analyst", request_arg)])
    assert results["analyst"] == {"result": INVALID_REQUEST_ANSWER}
    assert requests == []


async def test_orchestratorのプラグインを_相手用の会話で二重に動かさない(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    started: list[str] = []

    class Record(BasePlugin):
        async def before_agent_callback(self, *, agent: Any, **_: Any) -> None:
            started.append(agent.name)

    await _ask(
        monkeypatch, lambda _: _task({"text": "はい"}), plugins=[Record(name="r")]
    )
    assert started == ["orchestrator"]


def _raise_timeout(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("timeout", request=request)


@pytest.mark.parametrize(
    "reply",
    [
        pytest.param(_raise_timeout, id="時間切れ"),
        pytest.param(lambda _: httpx.Response(400, json={"error": {}}), id="400"),
        pytest.param(lambda _: httpx.Response(401, text="<html>"), id="401"),
        pytest.param(lambda _: httpx.Response(403, json={"error": {}}), id="403"),
        pytest.param(lambda _: httpx.Response(500, text="x"), id="500"),
        pytest.param(lambda _: httpx.Response(200, json={}), id="200で空"),
        pytest.param(lambda _: httpx.Response(200, json=[]), id="200で配列"),
        pytest.param(lambda _: httpx.Response(200, text="<html>"), id="200でHTML"),
    ],
)
async def test_つながらなくても質問全体は止まらず_失敗が伝わる(
    monkeypatch: pytest.MonkeyPatch, reply: Reply
) -> None:
    results, sent, _ = await _ask(monkeypatch, reply)
    # ADK のエラー文をそのまま渡すと、相手の URL が LLM と利用者に見える
    assert results["analyst"] == {"result": UNREACHABLE_ANSWER}
    assert sent == []


async def test_検査でツールの結果が止まったら_画面も出さない(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Block(BasePlugin):
        async def after_tool_callback(self, **_: Any) -> dict[str, Any]:
            return {"error": "止めた"}

    results, sent, relay = await _ask(
        monkeypatch,
        lambda _: _task(SCREEN, {"text": "答え"}),
        plugins=[Block(name="block")],
    )
    assert results["analyst"] == {"error": "止めた"}
    assert sent == []
    assert relay._artifacts_by_call == {}


async def test_使えない名前や重なった名前でも_相手ごとに別のツールになる(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    names = ["a-b", "a_b", "3d", "", "user", "ok"]
    entries = [build_entry(name, str(i)) for i, name in enumerate(names)]
    monkeypatch.setattr(registry, "_fetch_entries", lambda: entries)
    tools = await RemoteAgentToolset(PartRelay()).get_tools()
    assert [tool.name for tool in tools] == [
        "a_b_0",
        "a_b_1",
        "agent_3d",
        "agent_",
        "agent_user",
        "ok",
    ]
    assert "得意なこと: 何かをする" in tools[-1].description
    assert "依頼の例: これをして" in tools[-1].description
