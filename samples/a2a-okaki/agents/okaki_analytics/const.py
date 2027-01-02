"""okaki_analytics の定数。"""

import os
import re

# --- モデル・BigQuery 設定 ---
# データを調べて SQL を書く data_agent のモデル
DATA_AGENT_MODEL = os.environ.get("OKAKI_DATA_AGENT_MODEL", "gemini-helium")
# 質問を読み、画面や文章を作る root_agent のモデル
ROOT_AGENT_MODEL = os.environ.get("OKAKI_ROOT_AGENT_MODEL", "gemini-helium")
GOOGLE_CLOUD_PROJECT = os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
BQ_DATASET = os.environ.get("BQ_DATASET", "").strip()
BQ_LOCATION = os.environ.get("BQ_LOCATION", "").strip()

# --- エージェントの自己紹介（ADK と Agent Card で共用） ---
AGENT_NAME = "okaki_analytics"
AGENT_DESCRIPTION = (
    "おかきの商品（価格・販売数・味の評価）とレビューのデータを調べる分析担当。"
    "グラフや表の画面を作ってユーザーに見せることも、数値を文章で答えることもできる。"
)

# --- BigQuery の上限と形式 ---
MAX_RESULT_ROWS = 1000
# 結果は state ごと Sessions に保存する。Sessions の1リクエストの上限は約10MBだが、
# 実測では約1.5MBの結果で保存に約28秒かかり、約3MBで失敗した。
# data_agent が1回の実行で出した複数の結果は、まとめて親の会話に保存されるため、1件は小さめに抑える
MAX_RESULT_BYTES = 300 * 1024
MAXIMUM_BYTES_BILLED = int(os.environ.get("BQ_MAXIMUM_BYTES_BILLED", str(10 * 1024**3)))
# BigQuery の dry_run が返す referenced_tables は最大 50 件で切り詰められるため上限を検査する
MAX_REFERENCED_TABLES = 50
QUERY_TIMEOUT_SEC = 60
PREVIEW_ROW_COUNT = 5
QUERY_RESULT_STATE_PREFIX = "query_result:"
RESULT_ID_LENGTH = 8
DATASET_PATTERN = r"[a-z][a-z0-9-]{4,28}[a-z0-9]\.[A-Za-z0-9_]{1,1024}"
TABLE_PATTERN = (
    r"[a-z][a-z0-9-]{4,28}[a-z0-9]\.[A-Za-z0-9_]{1,1024}\.[A-Za-z0-9_$-]{1,1024}"
)

# --- A2UI v1.0 定数 ---
# A2UI_CATALOG_ID と STANDARD_LAYOUT_COMPONENTS は画面側のカタログ定義と揃える
A2UI_PROTOCOL_VERSION = "1.0"
A2UI_CATALOG_ID = "urn:sample-app:analytics:v1"
A2UI_DATASET_PATH_PREFIX = "/datasets/"
A2UI_ARTIFACT_NAME = "dashboard"
A2UI_TOOL_NAME = "send_a2ui_json_to_client"
A2UI_VALIDATED_JSON_KEY = "validated_a2ui_json"
A2UI_ALLOWED_AGENT_MESSAGE_KEYS = frozenset(
    {"version", "createSurface", "updateComponents"}
)
STANDARD_LAYOUT_COMPONENTS = ("Column", "Row", "Card", "Text", "Divider", "Tabs")

MIN_RADAR_METRICS = 3
MAX_RADAR_SERIES = 6
RESULT_ID_RE = re.compile(r"^[0-9a-f]{1,32}$")
