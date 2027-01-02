"""data_agent 用の BigQuery ツール（dry-run 付き SELECT 専用）。

問い合わせ結果は全行を tool_context.state["query_result:<result_id>"] に保存し、
LLM には result_id・列名・先頭5行（preview_rows）だけを返す。
"""

import asyncio
import base64
import json
import math
import re
import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

import structlog
from google.adk.tools import ToolContext
from google.api_core import exceptions as gapi_exceptions
from google.auth import exceptions as auth_exceptions
from google.cloud import bigquery

from ..const import (
    BQ_DATASET,
    BQ_LOCATION,
    DATASET_PATTERN,
    GOOGLE_CLOUD_PROJECT,
    MAXIMUM_BYTES_BILLED,
    MAX_REFERENCED_TABLES,
    MAX_RESULT_BYTES,
    MAX_RESULT_ROWS,
    PREVIEW_ROW_COUNT,
    QUERY_RESULT_STATE_PREFIX,
    QUERY_TIMEOUT_SEC,
    RESULT_ID_LENGTH,
    TABLE_PATTERN,
)

logger = structlog.get_logger(__name__)


class _Unavailable(Exception):
    """BigQuery のデータセット設定が無い・形が違う。"""


def _error(message: str) -> dict[str, Any]:
    return {"status": "ERROR", "error_message": message}


def _dataset() -> str:
    raw = BQ_DATASET.strip()
    if not raw:
        raise _Unavailable(
            "データセットが設定されていません（.env.local の BQ_DATASET を確認してください）。"
        )
    dataset = (
        raw
        if "." in raw or not GOOGLE_CLOUD_PROJECT
        else f"{GOOGLE_CLOUD_PROJECT}.{raw}"
    )
    if not re.fullmatch(DATASET_PATTERN, dataset):
        raise _Unavailable(
            "BQ_DATASET は '<project_id>.<dataset_id>' の形式で指定してください。"
        )
    return dataset


def _client(project: str) -> bigquery.Client:
    return bigquery.Client(project=project, location=BQ_LOCATION or None)


def _project_of(dataset: str) -> str:
    return dataset.split(".", 1)[0]


def _allowed(table: str, dataset: str) -> bool:
    return table.rsplit(".", 1)[0] == dataset


# BigQuery のクライアントは同期 I/O のため、他の依頼を止めないよう別スレッドで動かす
async def list_tables() -> dict[str, Any]:
    """読めるテーブルの一覧（完全修飾名と説明）を返す。"""
    return await asyncio.to_thread(_list_tables)


def _list_tables() -> dict[str, Any]:
    try:
        dataset = _dataset()
        client = _client(_project_of(dataset))
        tables = []
        for item in client.list_tables(dataset, timeout=QUERY_TIMEOUT_SEC):
            full_name = f"{dataset}.{item.table_id}"
            info = client.get_table(full_name, timeout=QUERY_TIMEOUT_SEC)
            tables.append(
                {
                    "table": full_name,
                    "type": item.table_type,
                    "description": info.description or "",
                }
            )
    except _Unavailable as e:
        logger.warning("bigquery_config_error", error=str(e))
        return _error(str(e))
    except (gapi_exceptions.GoogleAPIError, auth_exceptions.GoogleAuthError) as e:
        logger.warning("list_tables_failed", error_type=type(e).__name__)
        return _error(f"テーブルの一覧を読めませんでした: {e}")
    return {"status": "SUCCESS", "tables": tables}


async def get_table_info(table: str) -> dict[str, Any]:
    """テーブルの列（名前・型・説明）と行数を返す。"""
    return await asyncio.to_thread(_get_table_info, table)


def _get_table_info(table: str) -> dict[str, Any]:
    try:
        dataset = _dataset()
        if not re.fullmatch(TABLE_PATTERN, table) or not _allowed(table, dataset):
            return _error(
                f"「{table}」は読めません。list_tables が返したテーブル名を使ってください。"
            )
        client = _client(_project_of(dataset))
        info = client.get_table(table, timeout=QUERY_TIMEOUT_SEC)
    except _Unavailable as e:
        logger.warning("bigquery_config_error", error=str(e))
        return _error(str(e))
    except (gapi_exceptions.GoogleAPIError, auth_exceptions.GoogleAuthError) as e:
        logger.warning("get_table_info_failed", error_type=type(e).__name__)
        return _error(f"テーブルの情報を読めませんでした: {e}")
    return {
        "status": "SUCCESS",
        "table": table,
        "description": info.description or "",
        "num_rows": info.num_rows,
        "columns": [
            {
                "name": field.name,
                "type": field.field_type,
                "mode": field.mode,
                "description": field.description or "",
            }
            for field in info.schema
        ],
    }


def _json_value(value: Any) -> Any:
    """state（JSON）に入れられる形にする。NUMERIC は桁落ち防止のため文字列のままにする。"""
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, Decimal):
        return str(value) if value.is_finite() else None
    if isinstance(value, datetime | date | time):
        return value.isoformat()
    if isinstance(value, bytes):
        return base64.b64encode(value).decode()
    if isinstance(value, dict):
        return {k: _json_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_value(v) for v in value]
    return str(value)


def _check_query(job: bigquery.QueryJob, dataset: str) -> str | None:
    if job.statement_type != "SELECT":
        return "SELECT 文だけを実行できます（データの書き換え・テーブルの作成はできません）。"
    if len(job.referenced_tables) >= MAX_REFERENCED_TABLES:
        return f"一度に参照するテーブルは {MAX_REFERENCED_TABLES - 1} 個までにしてください。"
    denied = sorted(
        f"{t.project}.{t.dataset_id}.{t.table_id}"
        for t in job.referenced_tables
        if not _allowed(f"{t.project}.{t.dataset_id}.{t.table_id}", dataset)
    )
    if denied:
        return f"読めないテーブルを参照しています: {denied}。対象データセットのテーブルだけを使ってください。"
    return None


def _run_select(query: str) -> dict[str, Any]:
    job = None
    try:
        dataset = _dataset()
        client = _client(_project_of(dataset))
        dry_run = client.query(
            query,
            job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False),
            timeout=QUERY_TIMEOUT_SEC,
        )
        problem = _check_query(dry_run, dataset)
        if problem:
            return _error(problem)

        estimated_bytes = dry_run.total_bytes_processed or 0
        if estimated_bytes > MAXIMUM_BYTES_BILLED:
            return _error(
                f"この問い合わせは読む量が上限（{MAXIMUM_BYTES_BILLED // 1024**3:,}GB）を超えます。"
            )

        job = client.query(
            query,
            job_config=bigquery.QueryJobConfig(
                maximum_bytes_billed=MAXIMUM_BYTES_BILLED
            ),
            timeout=QUERY_TIMEOUT_SEC,
        )
        iterator = job.result(timeout=QUERY_TIMEOUT_SEC, max_results=MAX_RESULT_ROWS)
        columns = [field.name for field in iterator.schema]
        rows = [{k: _json_value(v) for k, v in row.items()} for row in iterator]
        truncated = (iterator.total_rows or 0) > len(rows)
    except _Unavailable as e:
        logger.warning("bigquery_config_error", error=str(e))
        return _error(str(e))
    except (
        gapi_exceptions.GoogleAPIError,
        auth_exceptions.GoogleAuthError,
        TimeoutError,
    ) as e:
        logger.warning("execute_sql_failed", error_type=type(e).__name__)
        if job is not None and job.state != "DONE":
            try:
                job.cancel(timeout=QUERY_TIMEOUT_SEC)
            except Exception as cancel_err:  # noqa: BLE001
                logger.warning(
                    "job_cancel_failed", error_type=type(cancel_err).__name__
                )
        if isinstance(e, TimeoutError):
            return _error(
                "問い合わせに時間がかかりすぎたので止めました。集計を粗くして再実行してください。"
            )
        return _error(
            f"問い合わせに失敗しました。SQL を直して実行し直してください: {e}"
        )

    result_bytes = len(json.dumps(rows, ensure_ascii=False).encode())
    if result_bytes > MAX_RESULT_BYTES:
        logger.warning("query_result_too_large", result_bytes=result_bytes)
        return _error(
            f"結果が大きすぎます（{result_bytes // 1024:,}KB。上限は {MAX_RESULT_BYTES // 1024:,}KB）。"
            "列を減らすか、集計を粗くするか、LIMIT を付けて再実行してください。"
        )

    return {
        "status": "SUCCESS",
        "query": query,
        "columns": columns,
        "rows": rows,
        "truncated": truncated,
    }


async def execute_sql(query: str, tool_context: ToolContext) -> dict[str, Any]:
    """SELECT 文を実行し、結果を state に退避して LLM にはプレビューだけ返す。"""
    result = await asyncio.to_thread(_run_select, query)
    if result.pop("status") != "SUCCESS":
        return _error(result["error_message"])

    # 数字だけの ID は A2UI のデータモデルで配列の添字と解釈され失敗し得るため、英字で始める
    result_id = f"a{uuid.uuid4().hex[: RESULT_ID_LENGTH - 1]}"
    tool_context.state[f"{QUERY_RESULT_STATE_PREFIX}{result_id}"] = result
    logger.debug(
        "bigquery_result",
        result_id=result_id,
        query=query,
        columns=result["columns"],
        row_count=len(result["rows"]),
        preview_rows=result["rows"][:PREVIEW_ROW_COUNT],
    )
    return {
        "status": "SUCCESS",
        "result_id": result_id,
        "row_count": len(result["rows"]),
        "columns": result["columns"],
        "preview_rows": result["rows"][:PREVIEW_ROW_COUNT],
        "result_is_truncated": result["truncated"],
    }
