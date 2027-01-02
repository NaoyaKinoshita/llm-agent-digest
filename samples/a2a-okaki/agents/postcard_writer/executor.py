"""A2A の依頼を受けて postcard_writer を動かし、文章を artifact として返す。

返すのは文章だけなので、イベントの変換は ADK の標準のまま使う。
okaki_analytics の executor にあるような、画面の変換や外に出すものの選別は要らない。
"""

from agentplatform.frameworks.a2a import A2aAgent
from google.adk.a2a.executor.a2a_agent_executor import A2aAgentExecutor
from google.adk.a2a.executor.config import A2aAgentExecutorConfig, ExecuteInterceptor
from google.adk.runners import Runner

from common.log.request import log_request
from common.log.setup import configure_logging
from common.plugins import build_plugins
from common.run_request import to_run_request
from common.session import build_session_service

from .agent import root_agent
from .card import build_agent_card
from .const import AGENT_NAME


def build_executor() -> A2aAgentExecutor:
    # A2aAgent.set_up() から呼ばれるので、手元でも Agent Runtime でも起動時に必ず通る
    configure_logging("common", AGENT_NAME)
    return A2aAgentExecutor(
        runner=Runner(
            agent=root_agent,
            app_name=AGENT_NAME,
            plugins=build_plugins(),
            session_service=build_session_service(),
        ),
        config=A2aAgentExecutorConfig(
            request_converter=to_run_request,
            execute_interceptors=[ExecuteInterceptor(before_agent=log_request)],
        ),
        # ADK には依頼を処理する実装が2つあり、呼び出し元が「新しい方式で」と印を付けてくると
        # 新しいほうに切り替わる。新しいほうは、to_run_request が依頼を断ったときに
        # 失敗したタスクを返せず HTTP 500 になるため、従来の実装に固定する
        use_legacy=True,
    )


def build_a2a_agent() -> A2aAgent:
    """手元のサーバーと Agent Runtime へのデプロイの両方で使う A2A アプリ。"""
    return A2aAgent(
        agent_card=build_agent_card(), agent_executor_builder=build_executor
    )
