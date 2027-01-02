"""orchestrator の定数。"""

import os

MODEL = os.environ.get("ORCHESTRATOR_MODEL", "gemini-helium")
GOOGLE_CLOUD_PROJECT = os.environ.get("GOOGLE_CLOUD_PROJECT", "")

# --- エージェントの自己紹介（ADK と Agent Card で共用） ---
AGENT_NAME = "orchestrator"
AGENT_DESCRIPTION = (
    "利用者の質問を最初に受ける窓口。質問に合う担当のエージェントに頼み、"
    "返ってきた内容をまとめて答える。"
)

# --- 相手の発見（Agent Registry） ---
# エージェントをデプロイしたリージョン。登録もここに入る
REGISTRY_LOCATION = os.environ.get("AGENT_REGISTRY_LOCATION", "asia-northeast1")
REGISTRY_TIMEOUT_SEC = 10
# 新しいエージェントをデプロイしてから、使えるようになるまでの最長の時間になる
REGISTRY_CACHE_SEC = 60

# --- 相手への依頼 ---
# orchestrator 自身も Agent Runtime に約3分で打ち切られる。相手が固まったときに
# 「できなかった」と答える時間を残すため、それより短くする
REQUEST_TIMEOUT_SEC = 120
# 預かった画面などを捨てるまでの時間。ふだんはすぐ取り出すので、質問が途中で取り消されたときだけ効く。
# 1つの質問は約3分で打ち切られるため、それより十分長くする
ATTACHMENTS_KEEP_SEC = 600
