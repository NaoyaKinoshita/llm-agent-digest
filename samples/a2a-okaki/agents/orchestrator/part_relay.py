"""相手が返した文章以外の成果物（画面など）を、LLM を通さずに呼び出し元へ渡す。

LLM に渡すと、長いデータを読ませる無駄があるうえ、書き写すときに中身が変わるおそれがある。
そこで、ツールが受け取った成果物をここに預け、executor が取り出して外へ送る。

    ツール（remote_agents.py）--- 文章 ---> LLM
             └--- 文章以外 ---> PartRelay ---> executor ---> 呼び出し元

中身が何か（A2UI の画面か、画像か）はここでは見ない。種類はパートの media type に
書かれているので、そのまま渡せば、受け取った画面側が見分けられる。
"""

import time
import uuid

import structlog
from a2a.types import Artifact, TaskArtifactUpdateEvent, TaskStatusUpdateEvent

from .const import ATTACHMENTS_KEEP_SEC

logger = structlog.get_logger(__name__)


def _summarize(artifacts: list[Artifact]) -> list[dict[str, object]]:
    return [
        {"name": item.name, "media_types": [part.media_type for part in item.parts]}
        for item in artifacts
    ]


class PartRelay:
    def __init__(self) -> None:
        # ツールの呼び出し1回ごとの ID で分ける。同時に複数の質問が来ても混ざらない
        self._artifacts_by_call: dict[str, list[Artifact]] = {}
        self._held_at: dict[str, float] = {}

    def hold(self, call_id: str, artifacts: list[Artifact]) -> None:
        self._drop_expired()
        self._artifacts_by_call[call_id] = artifacts
        self._held_at[call_id] = time.monotonic()
        logger.debug("parts_held", call_id=call_id, artifacts=_summarize(artifacts))

    def take(self, call_id: str) -> list[Artifact]:
        """預かったものを渡し、手元からは消す。"""
        self._held_at.pop(call_id, None)
        artifacts = self._artifacts_by_call.pop(call_id, [])
        if artifacts:
            logger.debug(
                "parts_taken", call_id=call_id, artifacts=_summarize(artifacts)
            )
        return artifacts

    def _drop_expired(self) -> None:
        """質問が途中で取り消され、取り出されなかったものを捨てる。"""
        limit = time.monotonic() - ATTACHMENTS_KEEP_SEC
        for call_id in [key for key, at in self._held_at.items() if at < limit]:
            del self._held_at[call_id]
            del self._artifacts_by_call[call_id]


def extract_non_text(artifacts: list[Artifact], agent_name: str) -> list[Artifact]:
    """成果物から文章以外のパートだけを取り出す。成果物の区切りと名前は保つ。"""
    extracted: list[Artifact] = []
    for artifact in artifacts:
        parts = [
            part for part in artifact.parts if part.WhichOneof("content") != "text"
        ]
        if not parts:
            continue

        kept = Artifact(
            # 別々のエージェントの成果物が同じ ID にならないよう、付け直す
            artifact_id=str(uuid.uuid4()),
            name=artifact.name,
            parts=parts,
        )
        # 誰が作ったものかを、画面側で表示できるようにする
        kept.metadata.update({"agent": agent_name})
        extracted.append(kept)
    return extracted


def to_artifact_event(
    artifact: Artifact, source: TaskStatusUpdateEvent
) -> TaskArtifactUpdateEvent:
    return TaskArtifactUpdateEvent(
        task_id=source.task_id,
        context_id=source.context_id,
        artifact=artifact,
        last_chunk=True,
    )
