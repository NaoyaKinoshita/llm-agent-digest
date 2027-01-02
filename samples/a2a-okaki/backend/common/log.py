"""structlog の JSON ログ設定。プロセスの入口で1回だけ呼ぶ。

見た目は agents/common/log/setup.py に揃えている。
"""

import logging
import os
import sys
from datetime import datetime, timedelta, timezone

import structlog
from structlog.processors import CallsiteParameter
from structlog.typing import EventDict, WrappedLogger

JST = timezone(timedelta(hours=9))


def _add_jst_timestamp(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
    event_dict["timestamp"] = datetime.now(JST).isoformat()
    return event_dict


def _add_severity(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
    """Cloud Logging は level ではなく severity を重大度として読む。無いと失敗の絞り込みにかからない。"""
    event_dict["severity"] = event_dict["level"].upper()
    return event_dict


def _put_source_first(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
    """ログの名前と出した場所を先頭に置く。データが長くても、最初の2行で見分けられる。"""
    event = event_dict.pop("event")
    path = os.path.relpath(event_dict.pop("pathname"))
    line = event_dict.pop("lineno")
    function = event_dict.pop("func_name")
    return {
        "event": event,
        # VS Code のターミナルでは「パス:行」をクリックすると開ける
        "where": f"{path}:{line} {function}()",
        **event_dict,
    }


def configure_logging(*app_loggers: str) -> None:
    """LOG_LEVEL に従ってログを設定する。

    DEBUG にするとデータの中身を出し、読みやすいよう JSON を改行付きにする。
    ライブラリの DEBUG ログは量が多いため出さず、app_loggers（パッケージ名）だけを対象にする。
    """
    level = getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO)
    is_debug = level <= logging.DEBUG

    logging.basicConfig(
        format="%(message)s", stream=sys.stderr, level=max(level, logging.INFO)
    )
    for name in app_loggers:
        logging.getLogger(name).setLevel(level)

    # 場所を調べる処理は重いので、DEBUG のときだけ付ける
    debug_processors = (
        [
            structlog.processors.CallsiteParameterAdder(
                {
                    CallsiteParameter.PATHNAME,
                    CallsiteParameter.LINENO,
                    CallsiteParameter.FUNC_NAME,
                }
            ),
            _put_source_first,
        ]
        if is_debug
        else []
    )

    # Cloud Run の上でだけ設定される環境変数。クラウドでは JST、手元では UTC で表示する
    is_cloud = "K_SERVICE" in os.environ
    cloud_or_local_processors = (
        [_add_severity, _add_jst_timestamp]
        if is_cloud
        else [structlog.processors.TimeStamper(fmt="iso")]
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            *cloud_or_local_processors,
            structlog.processors.format_exc_info,
            *debug_processors,
            # indent=None は1行の JSON（Cloud Logging 向け）
            structlog.processors.JSONRenderer(
                ensure_ascii=False, indent=2 if is_debug else None
            ),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
