"""画面とやりとりする形。

答えは SSE のイベントで、次の順に送る。

    started → (part | text) が0個以上 → done か error のどちらか1つ
"""

from typing import Annotated, Any, ClassVar
from uuid import UUID

from pydantic import BaseModel, StringConstraints

from .const import MAX_TEXT_LENGTH


class ChatRequest(BaseModel):
    text: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=MAX_TEXT_LENGTH
        ),
    ]
    # 会話を続けるときに、前回の started で届いた値を送る
    context_id: UUID | None = None


class StartedEvent(BaseModel):
    """質問を受け付けた。"""

    name: ClassVar[str] = "started"
    context_id: str


class TextEvent(BaseModel):
    """orchestrator の答えの文章。"""

    name: ClassVar[str] = "text"
    text: str


class PartEvent(BaseModel):
    """文章以外の成果物の1パート。中身の種類は media_type で見分ける。"""

    name: ClassVar[str] = "part"
    # 1つの画面は複数のパートに分かれて届く。同じ ID のものをまとめて1つの画面として描く。
    # 1回の答えに画面が複数あり、A2UI の surfaceId が重なることもあるので、ID で分ける
    artifact_id: str
    artifact_name: str
    # 作ったエージェントの名前
    agent: str
    media_type: str
    data: Any


class DoneEvent(BaseModel):
    """最後まで答えた。"""

    name: ClassVar[str] = "done"


class ErrorEvent(BaseModel):
    """答えられなかった。message はそのまま利用者に見せてよい文章。"""

    name: ClassVar[str] = "error"
    message: str


ChatEvent = StartedEvent | TextEvent | PartEvent | DoneEvent | ErrorEvent
