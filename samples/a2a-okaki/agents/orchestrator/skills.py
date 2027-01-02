"""Agent Card に載せる skill（できることの一覧）。"""

from a2a.types import AgentSkill

SKILLS = [
    AgentSkill(
        id="answer_with_agents",
        name="担当のエージェントへの取り次ぎ",
        description="質問に合う担当のエージェントに頼み、結果をまとめて答える",
        tags=["orchestration"],
        examples=[
            "ボリボリおかきの懸賞に応募するハガキを作って",
            "ボリボリおかきの味をグラフで見せて",
        ],
    ),
]
