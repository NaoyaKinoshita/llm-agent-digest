"""A2UI v1.0・BigQuery・SSE サンプルの共通定数。"""

import os
import re

# --- モデル・BigQuery 設定 ---
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-helium")
GOOGLE_CLOUD_PROJECT = os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
BQ_DATASET = os.environ.get("BQ_DATASET", "").strip()
BQ_LOCATION = os.environ.get("BQ_LOCATION", "").strip()
APP_NAME = "a2ui_okaki_analytics"

MAX_QUESTION_LENGTH = 1000
MAX_RESULT_ROWS = 1000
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
# A2UI_CATALOG_ID と STANDARD_LAYOUT_COMPONENTS は frontend/src/a2ui/const.ts と揃える
A2UI_PROTOCOL_VERSION = "1.0"
A2UI_CATALOG_ID = "urn:sample-app:analytics:v1"
A2UI_DATASET_PATH_PREFIX = "/datasets/"
A2UI_TOOL_NAME = "send_a2ui_json_to_client"
A2UI_VALIDATED_JSON_KEY = "validated_a2ui_json"
A2UI_ALLOWED_AGENT_MESSAGE_KEYS = frozenset(
    {"version", "createSurface", "updateComponents"}
)
STANDARD_LAYOUT_COMPONENTS = ("Column", "Row", "Card", "Text", "Divider", "Tabs")

MIN_RADAR_METRICS = 3
MAX_RADAR_SERIES = 6
RESULT_ID_RE = re.compile(r"^[0-9a-f]{1,32}$")
