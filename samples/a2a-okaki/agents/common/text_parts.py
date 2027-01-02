"""A2A のパートから、見せてよい文章（空でなく、思考でもないもの）だけを選ぶ。全エージェント共通。"""

from a2a.types import Part, TaskStatusUpdateEvent

# ADK が思考の文章に付ける目印
THOUGHT_METADATA_KEY = "adk_thought"


def is_user_facing_text(part: Part) -> bool:
    # 空の文章を通すと、先に出た文章が成果物から上書きで消える
    if part.WhichOneof("content") != "text" or not part.text.strip():
        return False
    is_thought = (
        THOUGHT_METADATA_KEY in part.metadata and part.metadata[THOUGHT_METADATA_KEY]
    )
    return not is_thought


def keep_user_facing_texts(
    event: TaskStatusUpdateEvent,
) -> TaskStatusUpdateEvent | None:
    """イベントの中身を、見せてよい文章だけに減らす。1つも無ければ None を返す。

    最終回答だけでなく途中の文章も通す。ADK の executor は最後に届いた文章を成果物にするので、
    最終回答があればそちらが使われ、無ければ途中の文章が残る。
    """
    texts = [part for part in event.status.message.parts if is_user_facing_text(part)]
    if not texts:
        return None
    del event.status.message.parts[:]
    event.status.message.parts.extend(texts)
    return event
