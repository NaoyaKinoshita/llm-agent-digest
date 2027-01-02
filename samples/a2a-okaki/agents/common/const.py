"""全エージェント共通の定数。"""

import os

# DEBUG ログに出すツールの引数・結果の長さ。A2UI の JSON は数千文字になるため切り詰める
MAX_LOGGED_CHARS = 500

# DEBUG ログに出す BigQuery の行数
MAX_LOGGED_ROWS = 3

# エージェントの1回の実行で LLM を呼べる回数。普段は多くても4回ほど。
# okaki_analytics の data_agent のような内側のエージェントは、呼ばれるたびに0から数え直すため、
# 依頼全体の上限ではない。
# まれに同じ処理を繰り返して止まらなくなるため、上限で失敗にする（ADK の既定は 500 回）
MAX_LLM_CALLS = 10

# Gemini を1回呼ぶときの上限。2回とも時間切れでも約2分で、Agent Runtime の A2A が
# 呼び出し元にエラーを返す約3分に収まる（1つの質問で何度も呼ぶエージェントは超えることがある）
LLM_TIMEOUT_SEC = 60
# Gemini 側の期限。手元側より短くする理由は llm.py
LLM_SERVER_TIMEOUT_SEC = 55
# 最初の1回を含む回数
LLM_ATTEMPTS = 2

# projects/{project}/locations/{location}/templates/{template}。空なら検査しない（手元用）
MODEL_ARMOR_TEMPLATE = os.environ.get("MODEL_ARMOR_TEMPLATE", "")

# 検査で止めたときに、答えの代わりに返す文章。orchestrator の LLM は「安全性の検査により」で
# 止められたことを見分けるので、変えるときは orchestrator/prompts.py も合わせる
INPUT_BLOCKED_MESSAGE = "安全性の検査により、この依頼にはお答えできません。"
OUTPUT_BLOCKED_MESSAGE = "安全性の検査により、回答を表示できません。"
