"""全エージェント共通で Runner に登録するプラグインの一覧。

Runner に登録したものは、AgentTool 経由で呼ばれる内側のエージェントにも引き継がれる。
"""

import logging

import structlog
from google.adk.plugins.base_plugin import BasePlugin

from .log.plugin import AgentDetailLogPlugin, AgentLogPlugin
from .model_armor import build_model_armor_plugins


def build_plugins() -> list[BasePlugin]:
    """登録する順に並べて返す。ログの設定を見るため、configure_logging の後に呼ぶ。"""
    # 検査で差し替えが起きると後ろのプラグインは呼ばれないため、ログ用を先に置く
    plugins: list[BasePlugin] = [AgentLogPlugin()]
    # 中身を読みやすい形に直す途中で例外が出ると依頼ごと失敗するため、DEBUG のときだけ付ける
    if structlog.get_logger().is_enabled_for(logging.DEBUG):
        plugins.append(AgentDetailLogPlugin())
    plugins.extend(build_model_armor_plugins())
    return plugins
