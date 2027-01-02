"""DEBUG ログに載せるため、ADK と A2A のデータを読みやすい dict に直す。"""

from collections.abc import Iterable
from typing import Any

from a2a.types import Part
from google.adk.events.event import Event
from google.protobuf.json_format import MessageToDict

from ..const import MAX_LOGGED_ROWS


def _shorten_rows(value: Any) -> Any:
    """BigQuery の行データだけを先頭数行に縮める。画面の定義などはそのまま残す。"""
    if isinstance(value, dict):
        return {
            key: [*item[:MAX_LOGGED_ROWS], f"…ほか {len(item) - MAX_LOGGED_ROWS} 行"]
            if key == "rows" and isinstance(item, list) and len(item) > MAX_LOGGED_ROWS
            else _shorten_rows(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_shorten_rows(item) for item in value]
    return value


def view_adk_event(event: Event) -> dict[str, Any]:
    """ADK のイベント（変換前）の中身。"""
    content = (
        event.content.model_dump(
            mode="json",
            exclude_none=True,
            # 署名は長いバイト列で、読んでも意味がない
            exclude={"parts": {"__all__": {"thought_signature"}}},
        )
        if event.content
        else {}
    )
    return {"author": event.author, "parts": _shorten_rows(content.get("parts", []))}


def view_a2a_parts(parts: Iterable[Part]) -> list[dict[str, Any]]:
    """A2A のパート（変換後）の中身。mediaType で種類が分かる。"""
    return [_shorten_rows(MessageToDict(part)) for part in parts]
