"""A2UI v1.0 封筒検証・参照抽出・セッション state 整合検証コールバック。

Pydantic スキーマ（型・Enum・必須項目・maxValue 等）は a2ui-adk 側が検証するため、
ここではランタイム固有の制約（updateDataModel 禁止・$/datasets/<id> 実在・列名実在・
行数の上限）だけを検査する。
"""

from collections.abc import Iterator, Mapping
from typing import Any, get_args

import structlog
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from pydantic import BaseModel
from pydantic.fields import FieldInfo

from ..const import (
    A2UI_ALLOWED_AGENT_MESSAGE_KEYS,
    A2UI_CATALOG_ID,
    A2UI_DATASET_PATH_PREFIX,
    A2UI_PROTOCOL_VERSION,
    A2UI_TOOL_NAME,
    A2UI_VALIDATED_JSON_KEY,
    QUERY_RESULT_STATE_PREFIX,
    RESULT_ID_RE,
)
from .components import CUSTOM_COMPONENTS, ColumnRef

logger = structlog.get_logger(__name__)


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


def attach_datasets(
    messages: list[dict[str, Any]], state: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """画面ごとに、その画面が参照している BigQuery の結果だけを付けて返す。

    対応付けは surfaceId と result_id で行い、messages の並び順には頼らない。
    updateDataModel は対象の画面ができた後に届く必要があるため、必ず末尾に付ける。
    """
    # dict を順序付きの集合として使い、同じ画面が同じ結果を何度参照しても1回だけ付ける
    result_ids_by_surface: dict[str, dict[str, None]] = {}
    for message in messages:
        body = message.get("createSurface") or message.get("updateComponents")
        for comp in iter_surface_components([message]):
            result_id = extract_dataset_result_id(comp.get("dataset"))
            if result_id is not None:
                result_ids_by_surface.setdefault(body["surfaceId"], {})[result_id] = (
                    None
                )

    data_messages = []
    for surface_id, result_ids in result_ids_by_surface.items():
        for result_id in result_ids:
            result = state[f"{QUERY_RESULT_STATE_PREFIX}{result_id}"]
            data_messages.append(
                {
                    "version": A2UI_PROTOCOL_VERSION,
                    "updateDataModel": {
                        "surfaceId": surface_id,
                        "path": f"{A2UI_DATASET_PATH_PREFIX}{result_id}",
                        "value": {
                            "columns": result["columns"],
                            "rows": result["rows"],
                            "truncated": result["truncated"],
                        },
                    },
                }
            )
    return [*messages, *data_messages]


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


def _has_column_ref(annotation: Any) -> bool:
    """list[ColumnName] や ColumnName | None のような入れ子の中の目印も探す。"""
    return any(
        isinstance(arg, ColumnRef) or _has_column_ref(arg)
        for arg in get_args(annotation)
    )


def _is_column_field(field: FieldInfo) -> bool:
    # Pydantic は最も外側の Annotated の目印を annotation から metadata に移す
    return any(isinstance(m, ColumnRef) for m in field.metadata) or _has_column_ref(
        field.annotation
    )


def _validate_custom_component(
    name: str,
    model: type[BaseModel],
    comp: dict[str, Any],
    state: Mapping[str, Any],
) -> str | None:
    if "dataset" not in model.model_fields:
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

    columns = result["columns"]
    for field_name, field in model.model_fields.items():
        value = comp.get(field_name)
        if value is None or not _is_column_field(field):
            continue
        names = value if isinstance(value, list) else [value]
        missing = [n for n in names if n not in columns]
        if missing:
            return f"{name} の {field_name} に、結果に無い列が指定されています: {missing}。使える列: {columns}"

    max_rows = getattr(model, "max_rows", None)
    if max_rows is not None and len(result["rows"]) > max_rows:
        return f"{name} で表示できるのは {max_rows} 行までです。行を絞るか、別の部品にしてください。"
    return None


def validate_a2ui_against_state(messages: Any, state: Mapping[str, Any]) -> str | None:
    """検証済みA2UIメッセージ列が、stateのBigQuery結果と規約に適合するか検査する。"""
    envelope_error = validate_agent_a2ui_envelope(messages)
    if envelope_error:
        return envelope_error

    for comp in iter_surface_components(messages):
        name = comp.get("component")
        model = CUSTOM_COMPONENTS.get(name)
        if model is not None:
            error = _validate_custom_component(name, model, comp, state)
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

    # ツールが付けた skip_summarization=True を戻す。成功時は呼び出し元が読む文章を、
    # 失敗時は修正した画面を、続けて LLM に出させるため
    tool_context.actions.skip_summarization = False

    messages = tool_response[A2UI_VALIDATED_JSON_KEY]
    error = validate_a2ui_against_state(messages, tool_context.state)
    if error:
        logger.info("a2ui_validation_failed", error=error)
        return {"error": error}
    return None
