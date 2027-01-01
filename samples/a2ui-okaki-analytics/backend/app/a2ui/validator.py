"""A2UI v1.0 封筒検証・参照抽出・セッション state 整合検証コールバック。

Pydantic スキーマ（型・Enum・必須項目・maxValue 等）は a2ui-adk 側が検証するため、
ここではランタイム固有の制約（updateDataModel 禁止・$/datasets/<id> 実在・列名実在・
RadarChart の系列数上限）だけを検査する。
"""

import logging
from collections.abc import Iterator, Mapping
from typing import Any

from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext

from ..const import (
    A2UI_ALLOWED_AGENT_MESSAGE_KEYS,
    A2UI_CATALOG_ID,
    A2UI_DATASET_PATH_PREFIX,
    A2UI_PROTOCOL_VERSION,
    A2UI_TOOL_NAME,
    A2UI_VALIDATED_JSON_KEY,
    MAX_RADAR_SERIES,
    QUERY_RESULT_STATE_PREFIX,
    RESULT_ID_RE,
)
from .components import CUSTOM_COMPONENTS

logger = logging.getLogger(__name__)


def _is_str_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def extract_dataset_result_id(dataset: Any) -> str | None:
    """dataset が厳密に {"@path": "/datasets/<hex>"} 形式であれば result_id を返す。"""
    if not isinstance(dataset, dict) or len(dataset) != 1:
        return None
    path = dataset.get("@path")
    if not isinstance(path, str) or not path.startswith(A2UI_DATASET_PATH_PREFIX):
        return None
    result_id = path.removeprefix(A2UI_DATASET_PATH_PREFIX)
    return result_id if RESULT_ID_RE.fullmatch(result_id) else None


def iter_surface_components(
    messages: list[dict[str, Any]],
) -> Iterator[dict[str, Any]]:
    """createSurface.components（Express インライン形式）と updateComponents.components を列挙する。"""
    for message in messages:
        if not isinstance(message, dict):
            continue
        for key in ("createSurface", "updateComponents"):
            body = message.get(key)
            if not isinstance(body, dict):
                continue
            components = body.get("components")
            if not isinstance(components, list):
                continue
            for comp in components:
                if isinstance(comp, dict):
                    yield comp


def extract_dataset_result_ids(messages: list[dict[str, Any]]) -> list[str]:
    """A2UIメッセージ列から参照されているresult_idを重複排除・出現順で返す。"""
    result_ids: list[str] = []
    seen_ids: set[str] = set()
    for comp in iter_surface_components(messages):
        rid = extract_dataset_result_id(comp.get("dataset"))
        if rid is not None and rid not in seen_ids:
            seen_ids.add(rid)
            result_ids.append(rid)
    return result_ids


def validate_agent_a2ui_envelope(messages: Any) -> str | None:
    """エージェント出力A2UIメッセージ列の封筒を検証する。"""
    if not isinstance(messages, list) or not messages:
        return "A2UIメッセージが空です。"

    surface_ids: set[str] = set()
    for message in messages:
        if not isinstance(message, dict):
            return "A2UIメッセージの形式が不正です。"
        extra_keys = set(message) - A2UI_ALLOWED_AGENT_MESSAGE_KEYS
        if extra_keys:
            return (
                "許可されていないA2UIメッセージ種別です（updateDataModel 等は使わず、"
                "createSurface / updateComponents と $/datasets/<result_id> 参照のみ使ってください）。"
            )
        if message.get("version") != A2UI_PROTOCOL_VERSION:
            return f"A2UI の version は {A2UI_PROTOCOL_VERSION} にしてください。"
        create = message.get("createSurface")
        if create is not None:
            if not isinstance(create, dict):
                return "createSurface の形式が不正です。"
            surface_id = create.get("surfaceId")
            catalog_id = create.get("catalogId")
            if not isinstance(surface_id, str) or not surface_id.strip():
                return "createSurface の surfaceId を指定してください。"
            if catalog_id != A2UI_CATALOG_ID:
                return (
                    f"createSurface の catalogId は {A2UI_CATALOG_ID} にしてください。"
                )
            surface_ids.add(surface_id)
        update_comp = message.get("updateComponents")
        if update_comp is not None:
            if not isinstance(update_comp, dict):
                return "updateComponents の形式が不正です。"
            surface_id = update_comp.get("surfaceId")
            if not isinstance(surface_id, str) or surface_id not in surface_ids:
                return "updateComponents の surfaceId は先に createSurface で作成したものを指定してください。"

    if not surface_ids:
        return "createSurface メッセージが1つ以上必要です。"
    return None


def _validate_custom_component(
    comp: dict[str, Any], state: Mapping[str, Any]
) -> str | None:
    name = str(comp.get("component") or "")
    if name == "Callout":
        return None

    result_id = extract_dataset_result_id(comp.get("dataset"))
    if result_id is None:
        return (
            f"{name} の dataset には生データではなく、data_agent の result_id を使った"
            "パス参照（$/datasets/<result_id>）だけを指定してください。"
        )

    result = state.get(f"{QUERY_RESULT_STATE_PREFIX}{result_id}")
    if not isinstance(result, dict):
        return f"result_id={result_id} の結果がありません。data_agent が返した result_id を使ってください。"

    columns = list(result.get("columns") or [])
    rows = list(result.get("rows") or [])

    if name == "KpiCard":
        value_key = comp.get("valueKey")
        if not isinstance(value_key, str) or not value_key:
            return "KpiCardにはvalueKey（列名）が必要です。"
        if value_key not in columns:
            return f"結果に無い列が valueKey に指定されています: {value_key}。使える列: {columns}"
        label_key = comp.get("labelKey")
        if label_key is not None:
            if not isinstance(label_key, str) or not label_key:
                return "KpiCardのlabelKeyは列名（または null）にしてください。"
            if label_key not in columns:
                return f"結果に無い列がlabelKeyに指定されています: {label_key}。使える列: {columns}"
        return None

    if name == "DataTable":
        comma_keys = comp.get("commaKeys", [])
        if not _is_str_list(comma_keys):
            return "DataTableのcommaKeysは文字列のリストにしてください。"
        missing = [k for k in comma_keys if k not in columns]
        if missing:
            return f"結果に無い列がcommaKeysに指定されています: {missing}。使える列: {columns}"
        return None

    x_key = comp.get("xKey")
    y_keys = comp.get("yKeys")
    if not isinstance(x_key, str) or not x_key:
        return f"{name} にはxKey（列名）が必要です。"
    if not _is_str_list(y_keys) or not y_keys:
        return f"{name} にはyKeys（数値列名のリスト）が1つ以上必要です。"

    missing = [k for k in (x_key, *y_keys) if k not in columns]
    if missing:
        return f"結果に無い列が指定されています: {missing}。使える列: {columns}"

    if name == "RadarChart" and len(rows) > MAX_RADAR_SERIES:
        return f"RadarChartで比べる対象は{MAX_RADAR_SERIES}つまでです。行を絞るか、別の種類のチャートにしてください。"

    return None


def validate_a2ui_against_state(messages: Any, state: Mapping[str, Any]) -> str | None:
    """検証済みA2UIメッセージ列が、stateのBigQuery結果と規約に適合するか検査する。"""
    envelope_error = validate_agent_a2ui_envelope(messages)
    if envelope_error:
        return envelope_error

    for comp in iter_surface_components(messages):
        name = comp.get("component")
        if name in CUSTOM_COMPONENTS and name != "Callout":
            error = _validate_custom_component(comp, state)
            if error:
                return error
    return None


def validate_a2ui_tool_callback(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
    tool_response: dict[str, Any],
) -> dict[str, Any] | None:
    """send_a2ui_json_to_clientの出力をstateと突き合わせて検査するafter_tool_callback。"""
    del args
    if tool.name != A2UI_TOOL_NAME:
        return None
    if (
        not isinstance(tool_response, dict)
        or A2UI_VALIDATED_JSON_KEY not in tool_response
    ):
        return None

    messages = tool_response[A2UI_VALIDATED_JSON_KEY]
    error = validate_a2ui_against_state(messages, tool_context.state)
    if error:
        # ツール側が付けた skip_summarization=True を戻し、LLM に修正再試行させる
        tool_context.actions.skip_summarization = False
        logger.info("a2ui validation failed: %s", error)
        return {"error": error}
    return None
