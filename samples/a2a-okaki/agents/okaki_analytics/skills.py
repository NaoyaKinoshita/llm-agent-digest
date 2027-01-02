"""Agent Card に載せる skill（できることの一覧）。"""

from a2a.types import AgentSkill

SKILLS = [
    AgentSkill(
        id="visualize_okaki_data",
        name="おかきデータの可視化",
        description="売上・味・レビューを集計し、KPI カード・グラフ・表の画面にする",
        tags=["analytics", "dashboard", "okaki"],
        examples=[
            "おかき別の月間販売袋数を棒グラフで見せて",
            "ボリボリおかきの味をレーダーチャートで見せて",
        ],
    ),
    AgentSkill(
        id="answer_okaki_facts",
        name="おかきデータの質問応答",
        description="価格・販売数・順位・味の評価などの事実を文章で答える",
        tags=["analytics", "qa", "okaki"],
        examples=["一番売れているおかきはどれ？"],
    ),
]
