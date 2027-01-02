"""エージェントを手元の A2A サーバーとして動かす。

使い方（agents/ で実行）:
    uv run python -m scripts.serve_local                # okaki_analytics（8001番）
    uv run python -m scripts.serve_local postcard_writer     # postcard_writer（8002番）
    uv run python -m scripts.serve_local orchestrator   # orchestrator（8003番）
"""

import argparse
import importlib
from pathlib import Path

from dotenv import load_dotenv

# エージェントの定数は import 時に環境変数を読むため、先に読み込む
load_dotenv(Path(__file__).resolve().parent.parent / ".env.local")

import uvicorn
from starlette.applications import Starlette

HOST = "127.0.0.1"
# 同時に動かせるよう、エージェントごとに番号を分ける
PORT_BY_AGENT = {"okaki_analytics": 8001, "postcard_writer": 8002, "orchestrator": 8003}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "agent", nargs="?", choices=PORT_BY_AGENT, default="okaki_analytics"
    )
    agent_name = parser.parse_args().agent
    port = PORT_BY_AGENT[agent_name]

    a2a_agent = importlib.import_module(f"{agent_name}.executor").build_a2a_agent()
    a2a_agent.set_up()
    # set_up() は Agent Runtime の URL を書き込むので、手元の URL に戻す
    a2a_agent.agent_card.supported_interfaces[0].url = f"http://{HOST}:{port}/a2a"
    uvicorn.run(Starlette(routes=a2a_agent.rest_routes), host=HOST, port=port)


if __name__ == "__main__":
    main()
