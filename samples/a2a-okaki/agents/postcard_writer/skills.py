"""Agent Card に載せる skill（できることの一覧）。"""

from a2a.types import AgentSkill

SKILLS = [
    AgentSkill(
        id="write_postcard_message",
        name="応募ハガキのメッセージ作成",
        description="懸賞の応募ハガキに載せる、商品への気持ちを込めた短いメッセージを書く",
        tags=["writing", "postcard"],
        examples=["「ボリボリおかき」の懸賞ハガキに載せるメッセージを書いて"],
    ),
    AgentSkill(
        id="rewrite_postcard_message",
        name="メッセージの書き直し",
        description="渡されたメッセージを、指定された長さや雰囲気に合わせて書き直す",
        tags=["writing", "rewrite"],
        examples=["このメッセージを、もう少し元気な感じにして"],
    ),
]
