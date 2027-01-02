import logging
from types import SimpleNamespace

import pytest
import structlog
from google.adk.agents.base_agent import BaseAgent
from google.genai import types
from structlog.testing import capture_logs

from common import plugins
from common.log.plugin import AgentDetailLogPlugin, AgentLogPlugin


@pytest.mark.anyio
async def test_動いたエージェントは名前だけをINFOで出す() -> None:
    plugin = AgentLogPlugin()
    agent = BaseAgent(name="postcard_writer")
    content = types.Content(parts=[types.Part(text="秘密の質問")])
    context = SimpleNamespace(user_content=content)

    with capture_logs() as logs:
        await plugin.before_agent_callback(agent=agent, callback_context=context)
        await plugin.after_agent_callback(agent=agent, callback_context=context)

    assert logs == [
        {"event": "agent_started", "agent": "postcard_writer", "log_level": "info"},
        {"event": "agent_finished", "agent": "postcard_writer", "log_level": "info"},
    ]


@pytest.mark.parametrize(
    ("level", "expected"),
    [
        (logging.INFO, [AgentLogPlugin]),
        (logging.DEBUG, [AgentLogPlugin, AgentDetailLogPlugin]),
    ],
)
def test_中身を出すプラグインはDEBUGのときだけ付ける(
    monkeypatch: pytest.MonkeyPatch, level: int, expected: list[type]
) -> None:
    monkeypatch.setattr(plugins, "build_model_armor_plugins", list)
    # 設定を書き換えるとほかのテストに残るため、ロガーだけを差し替える
    bound = structlog.make_filtering_bound_logger(level)(None, [], {})
    monkeypatch.setattr(plugins.structlog, "get_logger", lambda: bound)

    assert [type(plugin) for plugin in plugins.build_plugins()] == expected
