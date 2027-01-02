"""デプロイの設定。"""

import os

LOCATION = "asia-northeast1"

# どちらも先に用意しておくもの。デプロイのときだけ使うので .env.local から読む
STAGING_BUCKET = os.environ.get("STAGING_BUCKET", "")
EGRESS_GATEWAY = os.environ.get("EGRESS_GATEWAY", "")

RESOURCE_LIMITS = {"cpu": "2", "memory": "2Gi"}
# 使われていない間は 0 台にする
MIN_INSTANCES = 0
# 学習用で、同時に使う人がほぼいないため
MAX_INSTANCES = 1

# エージェントごとに、.env.local から Agent Runtime へ渡す環境変数。
# GOOGLE_CLOUD_PROJECT などは Runtime が自動で設定する予約名で、渡すと SDK に拒否される
ENV_KEYS_BY_AGENT = {
    "okaki_analytics": (
        "OKAKI_DATA_AGENT_MODEL",
        "OKAKI_ROOT_AGENT_MODEL",
        "GOOGLE_CLOUD_LOCATION",
        "BQ_DATASET",
        "MODEL_ARMOR_TEMPLATE",
    ),
    "postcard_writer": (
        "POSTCARD_WRITER_MODEL",
        "GOOGLE_CLOUD_LOCATION",
        "MODEL_ARMOR_TEMPLATE",
    ),
    "orchestrator": (
        "ORCHESTRATOR_MODEL",
        "GOOGLE_CLOUD_LOCATION",
        "MODEL_ARMOR_TEMPLATE",
    ),
}
