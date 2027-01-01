"""API リクエストモデル定義。"""

from pydantic import BaseModel, Field, field_validator

from .const import MAX_QUESTION_LENGTH


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION_LENGTH)
    session_id: str | None = None

    @field_validator("question")
    @classmethod
    def validate_question_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("質問を入力してください。")
        return cleaned
