"""エージェントを Agent Runtime にデプロイする。

使い方（agents/ で実行）:
    uv run python -m deployments.deploy okaki_analytics            # 内容を表示するだけ
    uv run python -m deployments.deploy okaki_analytics --execute  # 実際にデプロイする

同じ名前のエージェントがあれば更新し、無ければ新しく作る。
デプロイすると Agent Registry に自動で登録され、ほかのエージェントから見つけられるようになる。
"""

import argparse
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

AGENTS_DIR = Path(__file__).resolve().parent.parent
# エージェントの定数は import 時に環境変数を読むため、先に読み込む
load_dotenv(AGENTS_DIR / ".env.local")

import agentplatform
from agentplatform import types
from google.cloud import storage

from .const import (
    EGRESS_GATEWAY,
    ENV_KEYS_BY_AGENT,
    LOCATION,
    MAX_INSTANCES,
    MIN_INSTANCES,
    RESOURCE_LIMITS,
    STAGING_BUCKET,
)


def _show(line: str = "") -> None:
    sys.stdout.write(f"{line}\n")


def _export_requirements() -> list[str]:
    """uv.lock の版をそのまま書き出す。手元で確かめたものと同じ版を Runtime に入れるため。"""
    result = subprocess.run(
        [
            "uv",
            "export",
            "--frozen",
            "--no-dev",
            "--no-hashes",
            "--no-emit-project",
            "--no-annotate",
            "--no-header",
        ],
        cwd=AGENTS_DIR,
        check=True,
        capture_output=True,
        text=True,
    )
    return [line for line in result.stdout.splitlines() if line.strip()]


def _build_config(agent_name: str) -> dict[str, Any]:
    # 空のまま渡すと、Model Armor の検査などが無効な状態で動いてしまう
    required_keys = (*ENV_KEYS_BY_AGENT[agent_name], "STAGING_BUCKET", "EGRESS_GATEWAY")
    empty_keys = [key for key in required_keys if not os.environ.get(key)]
    if empty_keys:
        raise SystemExit(f".env.local に値がありません: {', '.join(empty_keys)}")
    return {
        "display_name": agent_name,
        "staging_bucket": STAGING_BUCKET,
        # バケットの中の置き場所。ほかのエージェントのファイルと混ざらないように分ける
        "gcs_dir_name": agent_name,
        "requirements": _export_requirements(),
        # agents/ からの相対パスで渡す。Runtime 上でも同じ配置になり、同じ import で読める
        "extra_packages": ["common", agent_name],
        "env_vars": {
            **{key: os.environ[key] for key in ENV_KEYS_BY_AGENT[agent_name]},
            # DEBUG にすると、質問とデータの中身が Cloud Logging に残る
            "LOG_LEVEL": "INFO",
        },
        "resource_limits": RESOURCE_LIMITS,
        "min_instances": MIN_INSTANCES,
        "max_instances": MAX_INSTANCES,
    }


def _build_gateway_config(project: str) -> dict[str, Any]:
    """エージェントから外への通信を Agent Gateway に通し、IAP で宛先を確認する設定。

    入口のゲートウェイは付けない。Model Armor の検査はエージェントの中で行う（common/model_armor.py）。
    """
    prefix = f"projects/{project}/locations/{LOCATION}/agentGateways"
    return {
        "agent_to_anywhere_config": {"agent_gateway": f"{prefix}/{EGRESS_GATEWAY}"},
    }


def _find_runtime(
    client: agentplatform.Client, agent_name: str
) -> types.ReasoningEngine | None:
    found = [
        runtime.api_resource
        for runtime in client.runtimes.list()
        if runtime.api_resource.display_name == agent_name
    ]
    if len(found) > 1:
        names = [runtime.name for runtime in found]
        raise RuntimeError(f"{agent_name} が複数あり、更新先を決められません: {names}")
    return found[0] if found else None


def _check_before_deploy(
    project: str, existing: types.ReasoningEngine | None, gateway_config: dict[str, Any]
) -> None:
    # 無いバケットを渡すと、SDK が黙って新しいバケットを作ってしまう
    bucket = STAGING_BUCKET.removeprefix("gs://")
    if not storage.Client(project=project).bucket(bucket).exists():
        raise RuntimeError(f"バケットがありません: {STAGING_BUCKET}")

    # 更新ではゲートウェイと ID を渡さないため、付いていない場合はここで気付けるようにする
    if existing is None:
        return
    spec = existing.spec.model_dump(exclude_none=True) if existing.spec else {}
    gateway = spec.get("deployment_spec", {}).get("agent_gateway_config")
    if (
        spec.get("identity_type") != types.IdentityType.AGENT_IDENTITY
        or gateway != gateway_config
    ):
        raise RuntimeError(
            f"既存の {existing.name} の ID かゲートウェイが想定と違います: "
            f"{spec.get('identity_type')} / {gateway}"
        )


def _show_plan(project: str, existing: str | None, config: dict[str, Any]) -> None:
    summary = {
        **config,
        "requirements": f"{len(config['requirements'])} 個（uv.lock の版で固定）",
    }
    _show(f"プロジェクト: {project} / {LOCATION}")
    _show(f"動作: {f'更新 {existing}' if existing else '新規作成'}")
    _show(json.dumps(summary, ensure_ascii=False, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("agent", choices=ENV_KEYS_BY_AGENT)
    parser.add_argument("--execute", action="store_true", help="実際にデプロイする")
    args = parser.parse_args()

    # extra_packages の相対パスは、実行した場所を基準に読まれる
    os.chdir(AGENTS_DIR)
    project = os.environ["GOOGLE_CLOUD_PROJECT"]
    client = agentplatform.Client(
        project=project, location=LOCATION, http_options={"api_version": "v1beta1"}
    )
    config = _build_config(args.agent)
    gateway_config = _build_gateway_config(project)
    existing = _find_runtime(client, args.agent)
    _check_before_deploy(project, existing, gateway_config)
    if existing is None:
        # この2つは作成時だけ渡す。更新時にゲートウェイを渡すと、以前の版がすべて保管扱いになる
        config |= {
            # エージェントごとに専用の ID を持たせる。権限はこの ID に付いている
            "identity_type": types.IdentityType.AGENT_IDENTITY,
            "agent_gateway_config": gateway_config,
        }

    _show_plan(project, existing.name if existing else None, config)
    if not args.execute:
        _show("\n表示だけで終了しました。デプロイするには --execute を付けてください。")
        return 0

    a2a_agent = importlib.import_module(f"{args.agent}.executor").build_a2a_agent()
    if existing:
        runtime = client.runtimes.update(
            name=existing.name, agent=a2a_agent, config=config
        )
    else:
        runtime = client.runtimes.create(agent=a2a_agent, config=config)

    name = runtime.api_resource.name
    _show(f"\n完了: {name}")
    _show("質問を送るには:")
    _show(
        f'  uv run python -m scripts.ask "<質問>" '
        f"--url https://{LOCATION}-aiplatform.googleapis.com/v1beta1/{name}/a2a"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
