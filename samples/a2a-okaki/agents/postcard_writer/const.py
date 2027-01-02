"""postcard_writer の定数。"""

import os

MODEL = os.environ.get("POSTCARD_WRITER_MODEL", "gemini-helium")

# --- エージェントの自己紹介（ADK と Agent Card で共用） ---
AGENT_NAME = "postcard_writer"
AGENT_DESCRIPTION = (
    "懸賞の応募ハガキに載せる、気持ちを込めた短いメッセージを書く担当。"
    "データは調べられず、グラフも描けない。商品名は依頼に含めて渡す必要がある。"
)
