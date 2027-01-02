"""Agent Registry で見つけた相手を、LLM が呼べるツールにする。

相手1つがツール1つになる。LLM は、ツールの説明（相手の Agent Card の自己紹介と skill）を
読んで、どの相手に何を頼むかを決める。

A2A の通信と失敗の処理は、ADK の RemoteA2aAgent と AgentTool に任せる。

ADK は AgentTool より sub_agents の mode="single_turn" を勧めているが、RemoteA2aAgent は
それに対応していない。また、sub_agents は起動時に固定され、後から増えた相手を使えない。
AgentTool では、相手が利用者への確認を求めて止まると再開できず、エラーになる。
"""

import re
import time
from collections import Counter
from collections.abc import Iterable
from typing import Any

import httpx
import structlog
from a2a.client import ClientConfig, ClientFactory
from a2a.types import AgentCard, Artifact, Message, Part, Task, TaskState
from a2a.utils.constants import TransportProtocol
from google.adk.a2a.agent.config import A2aRemoteAgentConfig, RequestInterceptor
from google.adk.agents.invocation_context import InvocationContext
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent
from google.adk.events.event import Event
from google.adk.tools.agent_tool import AgentTool
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.base_toolset import BaseToolset
from google.adk.tools.tool_context import ToolContext

from common.runtime_auth import RuntimeAuth
from common.text_parts import is_user_facing_text

from .const import REQUEST_TIMEOUT_SEC
from .part_relay import PartRelay, extract_non_text
from .registry import AgentDirectory, RemoteAgent

logger = structlog.get_logger(__name__)

# 呼び出しの ID を、返事を受け取る _receive へ伝えるための state のキー。
# temp: で始まるものは、その質問の間だけ使われ、会話には保存されない
CALL_ID_KEY = "temp:a2a_call_id"

# LLM に渡す決まった文章
ATTACHMENTS_NOTE = "（画面などの成果物は、すでに利用者に表示されています）"
FAILED_NOTE = "（相手の処理は失敗したか、途中で止まりました。最後まで終わっていません）"
EMPTY_ANSWER = "（相手の答えは空でした）"
UNREACHABLE_ANSWER = "エラー: 相手につながらないか、時間内に返事がありませんでした。"
INVALID_REQUEST_ANSWER = "エラー: request に依頼文を文字列で書いてください。"


def _describe(card: AgentCard) -> str:
    lines = [card.description, "", "できること:"]
    for skill in card.skills:
        lines.append(f"- {skill.name}: {skill.description}")
        lines.extend(f"  - 依頼の例: {example}" for example in skill.examples)
    return "\n".join(lines)


def _join_texts(parts: Iterable[Part]) -> str:
    """文章のパートをつなぐ。相手の LLM の思考は除く。"""
    return "\n".join(part.text for part in parts if is_user_facing_text(part))


def _to_tool_names(agents: list[RemoteAgent]) -> list[str]:
    """相手の名前から、ADK と Gemini が受け付けるツール名を作る。"""
    names = [re.sub(r"[^A-Za-z0-9_]", "_", agent.name) for agent in agents]
    # 空の名前と数字で始まる名前は使えない。user は ADK が利用者を表すのに使っている
    names = [
        f"agent_{name}" if not name or name[0].isdigit() or name == "user" else name
        for name in names
    ]
    # 名前が重なると片方しか呼べないので、重なったものには Runtime の ID を付ける
    counts = Counter(names)
    return [
        f"{name}_{_runtime_id(agent)}" if counts[name] > 1 else name
        for name, agent in zip(names, agents, strict=True)
    ]


def _runtime_id(agent: RemoteAgent) -> str:
    # URL は .../reasoningEngines/<ID>/a2a の形（registry.py で確認済み）
    return agent.card.supported_interfaces[0].url.split("/")[-2]


class RemoteAgentTool(AgentTool):
    """相手1つに A2A で頼むツール。

    通信は RemoteA2aAgent が行い、返事が届くと _receive が呼ばれる。AgentTool が返す結果は
    使わず、_receive で作った文章を LLM に渡す。通信に失敗したときの ADK のエラー文には、
    相手の URL（プロジェクト番号や Runtime の ID）が入っているため。
    """

    def __init__(
        self,
        name: str,
        agent: RemoteAgent,
        client_factory: ClientFactory,
        relay: PartRelay,
    ) -> None:
        super().__init__(
            RemoteA2aAgent(
                name=name,
                description=_describe(agent.card),
                agent_card=agent.card,
                a2a_client_factory=client_factory,
                config=A2aRemoteAgentConfig(
                    request_interceptors=[
                        RequestInterceptor(after_request=self._receive)
                    ]
                ),
            ),
            # 検査とログは、ツールの結果に対して orchestrator 側で1回行えば足りる
            include_plugins=False,
        )
        self._relay = relay
        self._answers_by_call: dict[str, str] = {}

    async def run_async(
        self, *, args: dict[str, Any], tool_context: ToolContext
    ) -> str:
        request = args.get("request")
        if not isinstance(request, str) or not request.strip():
            return INVALID_REQUEST_ANSWER

        call_id = tool_context.function_call_id
        # AgentTool は state を相手用の会話に写すので、_receive で読める
        tool_context.state[CALL_ID_KEY] = call_id
        logger.debug("agent_asked", to=self.name, request=request)
        started_at = time.monotonic()
        try:
            await super().run_async(
                args={"request": request}, tool_context=tool_context
            )
        finally:
            # _receive が呼ばれていなければ、返事が届いていない（理由は ADK がログに出す）
            answer = self._answers_by_call.pop(call_id, UNREACHABLE_ANSWER)
        logger.debug(
            "agent_answered",
            by=self.name,
            elapsed_sec=round(time.monotonic() - started_at, 1),
            result=answer,
        )
        return answer

    async def _receive(
        self,
        ctx: InvocationContext,
        response: tuple[Task, Any] | Message,
        event: Event,
    ) -> Event:
        """届いた返事を、LLM に渡す文章と、外へ渡す画面などに分ける。

        A2A の返事は、処理の状態を持つ Task か、状態を持たない Message で届く。
        """
        call_id = ctx.session.state[CALL_ID_KEY]
        if isinstance(response, Message):
            artifacts = [Artifact(parts=response.parts)]
            is_completed = True
            reason = ""
        else:
            task = response[0]
            artifacts = list(task.artifacts)
            is_completed = task.status.state == TaskState.TASK_STATE_COMPLETED
            reason = _join_texts(task.status.message.parts)

        lines = [_join_texts(artifact.parts) for artifact in artifacts]
        if not is_completed:
            self._log_failure(task.status.state, reason)
            lines += [reason, FAILED_NOTE]
        if attachments := extract_non_text(artifacts, self.name):
            self._relay.hold(call_id, attachments)
            lines.append(ATTACHMENTS_NOTE)

        self._answers_by_call[call_id] = "\n".join(filter(None, lines)) or EMPTY_ANSWER
        return event

    def _log_failure(self, state: TaskState, reason: str) -> None:
        logger.warning(
            "agent_failed",
            by=self.name,
            state=TaskState.Name(state),
            # 利用者への聞き返しなどには質問の中身が入りうるので、失敗の理由だけを残す
            reason=reason if state == TaskState.TASK_STATE_FAILED else None,
        )


class RemoteAgentToolset(BaseToolset):
    """頼める相手の一覧を、質問が来るたびにツールの一覧として ADK に渡す。

    Agent(tools=[...]) にツールを直接並べると起動時に固定される。Toolset にすると、ADK が
    質問ごとに get_tools を呼ぶので、後から増えたエージェントも使える。
    """

    def __init__(self, relay: PartRelay) -> None:
        super().__init__()
        self._directory = AgentDirectory()
        self._relay = relay
        self._client_factory = ClientFactory(
            ClientConfig(
                streaming=False,
                httpx_client=httpx.AsyncClient(
                    timeout=REQUEST_TIMEOUT_SEC, auth=RuntimeAuth()
                ),
                supported_protocol_bindings=[TransportProtocol.HTTP_JSON],
            )
        )

    async def get_tools(
        self, readonly_context: ReadonlyContext | None = None
    ) -> list[BaseTool]:
        agents = await self._directory.list_agents()
        tools: list[BaseTool] = [
            RemoteAgentTool(name, agent, self._client_factory, self._relay)
            for name, agent in zip(_to_tool_names(agents), agents, strict=True)
        ]
        logger.debug(
            "tools_offered",
            tools=[
                {"name": tool.name, "description": tool.description} for tool in tools
            ],
        )
        return tools
