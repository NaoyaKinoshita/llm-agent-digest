"""InMemoryRunner の実行と SSE イベント変換を行うチャットサービス。"""

import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from google.adk.runners import InMemoryRunner
from google.genai import types

from .a2ui import extract_dataset_result_ids
from .agents import composer_agent
from .const import (
    A2UI_DATASET_PATH_PREFIX,
    A2UI_PROTOCOL_VERSION,
    A2UI_TOOL_NAME,
    A2UI_VALIDATED_JSON_KEY,
    APP_NAME,
    QUERY_RESULT_STATE_PREFIX,
)

logger = logging.getLogger(__name__)

DEMO_USER_ID = "demo-user"

runner = InMemoryRunner(agent=composer_agent, app_name=APP_NAME)


def _sse(event: str, data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"


def _data_model_messages(
    messages: list[dict[str, Any]], datasets: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """BigQuery の結果を各 Surface の /datasets/<result_id> に入れる updateDataModel を作る。"""
    surface_ids = [
        message["createSurface"]["surfaceId"]
        for message in messages
        if "createSurface" in message
    ]
    return [
        {
            "version": A2UI_PROTOCOL_VERSION,
            "updateDataModel": {
                "surfaceId": surface_id,
                "path": f"{A2UI_DATASET_PATH_PREFIX}{result_id}",
                "value": {
                    "columns": data["columns"],
                    "rows": data["rows"],
                    "truncated": data["truncated"],
                },
            },
        }
        for surface_id in surface_ids
        for result_id, data in datasets.items()
    ]


async def _ensure_session(session_id: str | None):
    if session_id:
        existing = await runner.session_service.get_session(
            app_name=APP_NAME, user_id=DEMO_USER_ID, session_id=session_id
        )
        if existing is not None:
            return existing
    return await runner.session_service.create_session(
        app_name=APP_NAME,
        user_id=DEMO_USER_ID,
    )


async def stream_chat(question: str, session_id: str | None) -> AsyncIterator[str]:
    """質問を composer_agent で処理し、phase / a2ui / text / done / error の SSE 文字列を流す。"""
    has_a2ui = False
    results: dict[str, dict[str, Any]] = {}
    texts: list[str] = []
    phase = "reading"

    try:
        session = await _ensure_session(session_id)
        yield _sse("phase", {"phase": phase})

        message = types.Content(role="user", parts=[types.Part(text=question.strip())])
        async for event in runner.run_async(
            user_id=DEMO_USER_ID,
            session_id=session.id,
            new_message=message,
        ):
            delta = (event.actions.state_delta if event.actions else None) or {}
            for key, value in delta.items():
                if key.startswith(QUERY_RESULT_STATE_PREFIX) and isinstance(
                    value, dict
                ):
                    results[key.removeprefix(QUERY_RESULT_STATE_PREFIX)] = value

            parts = (event.content.parts if event.content else None) or []
            for part in parts:
                fn_call = part.function_call
                if fn_call is not None:
                    next_phase = (
                        "fetching"
                        if fn_call.name == "data_agent"
                        else "charting"
                        if fn_call.name == A2UI_TOOL_NAME
                        else None
                    )
                    if next_phase and next_phase != phase:
                        phase = next_phase
                        yield _sse("phase", {"phase": phase})

                fn_resp = part.function_response
                if (
                    fn_resp is not None
                    and fn_resp.name == "data_agent"
                    and phase != "charting"
                ):
                    phase = "charting"
                    yield _sse("phase", {"phase": phase})

                if fn_resp is not None and fn_resp.name == A2UI_TOOL_NAME:
                    payload = fn_resp.response
                    if not isinstance(payload, dict) or "error" in payload:
                        continue

                    raw_messages = payload.get(A2UI_VALIDATED_JSON_KEY)
                    if not isinstance(raw_messages, list) or not raw_messages:
                        continue

                    ref_ids = extract_dataset_result_ids(raw_messages)

                    # 今ターンの state_delta に無い場合のみセッション state を取得する（過去結果の再利用）
                    session_state: dict[str, Any] = {}
                    if any(rid not in results for rid in ref_ids):
                        latest_session = await runner.session_service.get_session(
                            app_name=APP_NAME,
                            user_id=DEMO_USER_ID,
                            session_id=session.id,
                        )
                        session_state = latest_session.state if latest_session else {}

                    resolved: dict[str, dict[str, Any]] = {}
                    missing_ids: list[str] = []
                    for rid in ref_ids:
                        data = results.get(rid) or session_state.get(
                            f"{QUERY_RESULT_STATE_PREFIX}{rid}"
                        )
                        if isinstance(data, dict):
                            resolved[rid] = data
                        else:
                            missing_ids.append(rid)
                    if missing_ids:
                        logger.warning("missing dataset ids: %s", missing_ids)
                        continue

                    # 数値の書き間違いを防ぐため、実データは LLM ではなくここで付ける
                    data_messages = _data_model_messages(raw_messages, resolved)
                    yield _sse("a2ui", {"messages": [*raw_messages, *data_messages]})
                    has_a2ui = True
                    continue

                if part.text and not part.thought:
                    texts.append(part.text.strip())

        if not has_a2ui and texts:
            yield _sse("text", {"text": "\n\n".join(t for t in texts if t)})
        yield _sse("done", {"session_id": session.id})
    except Exception as e:
        logger.exception("chat stream failed: %s", type(e).__name__)
        yield _sse(
            "error",
            {"message": "処理に失敗しました。設定（.env）とログを確認してください。"},
        )
