"""ブログ・デモ用のオリジナル「おかき味パラメータ」データを BigQuery に投入する。

単体で実行できる（内部パッケージ依存なし）。
--dry-run を付けると、BigQuery には接続せず生成データの内容と統計だけを表示する。

使い方:
    cd backend
    uv run python ../scripts/seed_okaki_data.py --project-id <PROJECT_ID> --dry-run
    uv run python ../scripts/seed_okaki_data.py --project-id <PROJECT_ID>
    uv run python ../scripts/seed_okaki_data.py --project-id <PROJECT_ID> --dataset okaki_demo --location asia-northeast1
"""

import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
from random import Random
from typing import Any

DEFAULT_DATASET = "okaki_demo"
DEFAULT_LOCATION = "asia-northeast1"
BQ_TIMEOUT_SEC = 120
SEED = 20261231
REVIEW_COUNT = 600
REVIEW_START = date(2026, 1, 1)
REVIEW_DAYS = 365

AGE_GROUPS = ("10代", "20代", "30代", "40代", "50代", "60代以上")
AGE_WEIGHTS = (6, 18, 24, 22, 18, 12)
SCENES = ("おやつ", "おつまみ", "仕事の合間", "贈り物")

# 完全オリジナルのおかき 12 商品（5軸味パラメータ: 1.0〜5.0 の評価）
# OKK-001 は「突出したところのない王道バランス型の五角形」として設計している
PRODUCTS: list[dict[str, Any]] = [
    {
        "product_id": "OKK-001",
        "product_name": "定番ザクザクおかき",
        "flavor_category": "醤油系",
        "texture_type": "ザクザク",
        "price_yen": 280,
        "content_grams": 85,
        "calories_kcal": 342,
        "saltiness": 3.1,
        "crunchiness": 3.2,
        "aroma": 3.1,
        "umami": 3.0,
        "sweetness": 2.9,
        "monthly_sales_units": 4850,
        "notes": "5項目すべて3点前後の王道バランス型。毎日食べても飽きにくい看板商品",
        "scene_weights": (40, 20, 30, 10),
    },
    {
        "product_id": "OKK-002",
        "product_name": "極硬醤油げんこつ",
        "flavor_category": "醤油系",
        "texture_type": "堅焼き",
        "price_yen": 360,
        "content_grams": 95,
        "calories_kcal": 378,
        "saltiness": 4.2,
        "crunchiness": 4.9,
        "aroma": 4.6,
        "umami": 3.8,
        "sweetness": 1.6,
        "monthly_sales_units": 3240,
        "notes": "噛みごたえ抜群の堅焼き醤油。濃い味と香ばしさが特長",
        "scene_weights": (18, 52, 22, 8),
    },
    {
        "product_id": "OKK-003",
        "product_name": "濃厚ざらめ甘醤油おかき",
        "flavor_category": "甘味系",
        "texture_type": "堅焼き",
        "price_yen": 340,
        "content_grams": 90,
        "calories_kcal": 395,
        "saltiness": 2.4,
        "crunchiness": 4.1,
        "aroma": 3.5,
        "umami": 2.9,
        "sweetness": 4.9,
        "monthly_sales_units": 3610,
        "notes": "大粒ざらめの強い甘みと甘醤油のコクが楽しめる満足系おかき",
        "scene_weights": (55, 5, 25, 15),
    },
    {
        "product_id": "OKK-004",
        "product_name": "黒胡椒ピリ辛おかき",
        "flavor_category": "スパイス系",
        "texture_type": "ザクザク",
        "price_yen": 320,
        "content_grams": 80,
        "calories_kcal": 356,
        "saltiness": 4.4,
        "crunchiness": 3.9,
        "aroma": 4.7,
        "umami": 3.5,
        "sweetness": 1.3,
        "monthly_sales_units": 2890,
        "notes": "粗挽き黒胡椒が香り立つ大人向け。ビールなどのおつまみ需要が高い",
        "scene_weights": (12, 68, 15, 5),
    },
    {
        "product_id": "OKK-005",
        "product_name": "ふんわりえび塩おかき",
        "flavor_category": "海の幸系",
        "texture_type": "ふんわり",
        "price_yen": 330,
        "content_grams": 70,
        "calories_kcal": 318,
        "saltiness": 2.9,
        "crunchiness": 1.8,
        "aroma": 4.5,
        "umami": 4.4,
        "sweetness": 2.4,
        "monthly_sales_units": 3480,
        "notes": "口どけの軽いふんわり食感。えびの香ばしさと旨みが広がる",
        "scene_weights": (38, 15, 17, 30),
    },
    {
        "product_id": "OKK-006",
        "product_name": "だし香る昆布おかき",
        "flavor_category": "海の幸系",
        "texture_type": "サクサク",
        "price_yen": 390,
        "content_grams": 85,
        "calories_kcal": 329,
        "saltiness": 2.8,
        "crunchiness": 2.9,
        "aroma": 4.0,
        "umami": 4.9,
        "sweetness": 2.5,
        "monthly_sales_units": 2650,
        "notes": "北海道産昆布のだしを利かせた上品な旨み。贈り物にも人気",
        "scene_weights": (22, 18, 15, 45),
    },
    {
        "product_id": "OKK-007",
        "product_name": "青のりサラダおかき",
        "flavor_category": "塩系",
        "texture_type": "サクサク",
        "price_yen": 260,
        "content_grams": 80,
        "calories_kcal": 334,
        "saltiness": 3.4,
        "crunchiness": 2.8,
        "aroma": 4.1,
        "umami": 3.3,
        "sweetness": 2.0,
        "monthly_sales_units": 3120,
        "notes": "青のりの風味と程よい塩気で軽やかに食べられる定番サラダ味",
        "scene_weights": (42, 22, 28, 8),
    },
    {
        "product_id": "OKK-008",
        "product_name": "紀州うめしそおかき",
        "flavor_category": "塩系",
        "texture_type": "サクサク",
        "price_yen": 350,
        "content_grams": 75,
        "calories_kcal": 308,
        "saltiness": 3.7,
        "crunchiness": 2.7,
        "aroma": 3.8,
        "umami": 3.6,
        "sweetness": 2.2,
        "monthly_sales_units": 2410,
        "notes": "爽やかな梅の酸味としその香り。気分転換したい仕事の合間にも好まれる",
        "scene_weights": (28, 22, 42, 8),
    },
    {
        "product_id": "OKK-009",
        "product_name": "はちみつバターおかき",
        "flavor_category": "甘味系",
        "texture_type": "ふんわり",
        "price_yen": 370,
        "content_grams": 75,
        "calories_kcal": 388,
        "saltiness": 2.3,
        "crunchiness": 1.9,
        "aroma": 4.2,
        "umami": 3.4,
        "sweetness": 4.6,
        "monthly_sales_units": 2980,
        "notes": "バターのコクとはちみつのやさしい甘じょっぱさが特長",
        "scene_weights": (52, 4, 24, 20),
    },
    {
        "product_id": "OKK-010",
        "product_name": "七味唐辛子おかき",
        "flavor_category": "スパイス系",
        "texture_type": "堅焼き",
        "price_yen": 310,
        "content_grams": 80,
        "calories_kcal": 351,
        "saltiness": 4.1,
        "crunchiness": 4.3,
        "aroma": 4.4,
        "umami": 3.4,
        "sweetness": 1.5,
        "monthly_sales_units": 2190,
        "notes": "和風七味の香りとキレのある辛味。堅焼きで食べごたえあり",
        "scene_weights": (10, 72, 13, 5),
    },
    {
        "product_id": "OKK-011",
        "product_name": "黒豆しおおかき",
        "flavor_category": "塩系",
        "texture_type": "ザクザク",
        "price_yen": 380,
        "content_grams": 88,
        "calories_kcal": 362,
        "saltiness": 2.9,
        "crunchiness": 3.8,
        "aroma": 4.4,
        "umami": 4.0,
        "sweetness": 2.3,
        "monthly_sales_units": 2740,
        "notes": "焙煎黒豆を練り込んだ香ばしい塩おかき。幅広い年代に好まれる",
        "scene_weights": (30, 20, 20, 30),
    },
    {
        "product_id": "OKK-012",
        "product_name": "焦がし醤油のり巻きおかき",
        "flavor_category": "醤油系",
        "texture_type": "ザクザク",
        "price_yen": 420,
        "content_grams": 82,
        "calories_kcal": 348,
        "saltiness": 3.8,
        "crunchiness": 3.6,
        "aroma": 4.9,
        "umami": 4.5,
        "sweetness": 2.2,
        "monthly_sales_units": 3390,
        "notes": "焼きたての香ばしい焦がし醤油と海苔を巻いた満足感の高い一品",
        "scene_weights": (24, 30, 14, 32),
    },
]

PRODUCTS_TABLE_DESCRIPTION = (
    "おかき商品マスタ。5軸の味パラメータ（1〜5点満点）・価格・月間販売袋数を収録"
)
REVIEWS_TABLE_DESCRIPTION = "おかき試食アンケート回答。商品別の5軸味評価・食べるシーン・年代・リピート意向を収録"


def _clamp_score(value: float) -> int:
    return max(1, min(5, round(value)))


def generate_data() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """固定シードで商品12件・試食レビュー600件を生成する。"""
    rng = Random(SEED)
    product_weights = [p["monthly_sales_units"] for p in PRODUCTS]

    reviews: list[dict[str, Any]] = []
    ratings_by_product: dict[str, list[int]] = defaultdict(list)

    for idx in range(1, REVIEW_COUNT + 1):
        product = rng.choices(PRODUCTS, weights=product_weights, k=1)[0]
        reviewed_at = REVIEW_START + timedelta(days=rng.randrange(REVIEW_DAYS))
        age_group = rng.choices(AGE_GROUPS, weights=AGE_WEIGHTS, k=1)[0]
        scene = rng.choices(SCENES, weights=product["scene_weights"], k=1)[0]

        saltiness = _clamp_score(product["saltiness"] + rng.gauss(0, 0.55))
        crunchiness = _clamp_score(product["crunchiness"] + rng.gauss(0, 0.5))
        aroma = _clamp_score(product["aroma"] + rng.gauss(0, 0.55))
        umami = _clamp_score(product["umami"] + rng.gauss(0, 0.55))
        sweetness = _clamp_score(product["sweetness"] + rng.gauss(0, 0.5))

        base_rating = (
            3.25 + (product["umami"] - 3.0) * 0.25 + (product["aroma"] - 3.0) * 0.15
        )
        rating = _clamp_score(base_rating + rng.gauss(0, 0.65))
        repurchase = rng.random() < (0.25 + (rating - 1) * 0.17)

        ratings_by_product[product["product_id"]].append(rating)
        reviews.append(
            {
                "review_id": f"REV-{idx:04d}",
                "product_id": product["product_id"],
                "product_name": product["product_name"],
                "flavor_category": product["flavor_category"],
                "reviewed_at": reviewed_at.isoformat(),
                "age_group": age_group,
                "eating_scene": scene,
                "saltiness": saltiness,
                "crunchiness": crunchiness,
                "aroma": aroma,
                "umami": umami,
                "sweetness": sweetness,
                "rating": rating,
                "repurchase_intent": repurchase,
            }
        )

    products: list[dict[str, Any]] = []
    for p in PRODUCTS:
        ratings = ratings_by_product[p["product_id"]]
        overall = round(sum(ratings) / len(ratings), 2) if ratings else 3.0
        products.append(
            {
                "product_id": p["product_id"],
                "product_name": p["product_name"],
                "flavor_category": p["flavor_category"],
                "texture_type": p["texture_type"],
                "price_yen": p["price_yen"],
                "content_grams": p["content_grams"],
                "calories_kcal": p["calories_kcal"],
                "saltiness": p["saltiness"],
                "crunchiness": p["crunchiness"],
                "aroma": p["aroma"],
                "umami": p["umami"],
                "sweetness": p["sweetness"],
                "overall_score": overall,
                "monthly_sales_units": p["monthly_sales_units"],
                "notes": p["notes"],
            }
        )
    return products, reviews


def _print_summary(
    products: list[dict[str, Any]], reviews: list[dict[str, Any]]
) -> None:
    scene_counts = Counter(r["eating_scene"] for r in reviews)
    review_counts = Counter(r["product_id"] for r in reviews)
    print(f"生成件数: 商品 {len(products)} 件 / 試食レビュー {len(reviews)} 件")
    print("\n--- 商品マスタ（5軸味パラメータ: 1.0〜5.0） ---")
    for p in products:
        print(
            f"{p['product_id']} {p['product_name']} "
            f"[塩:{p['saltiness']:.1f} 歯:{p['crunchiness']:.1f} 香:{p['aroma']:.1f} "
            f"旨:{p['umami']:.1f} 甘:{p['sweetness']:.1f}] "
            f"総合:{p['overall_score']:.2f} 販売:{p['monthly_sales_units']:,}袋 "
            f"レビュー:{review_counts[p['product_id']]}件"
        )
    print("\n--- 食べるシーン内訳 ---")
    for scene, count in scene_counts.most_common():
        print(f"{scene}: {count}件 ({count / len(reviews) * 100:.1f}%)")
    print("\n--- レビュー先頭3件 ---")
    for row in reviews[:3]:
        print(row)


def _load_table(
    client: Any,
    table_id: str,
    schema: list[Any],
    rows: list[dict[str, Any]],
    description: str,
) -> None:
    from google.cloud import bigquery

    job_config = bigquery.LoadJobConfig(
        schema=schema,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
    )
    job = client.load_table_from_json(
        rows, table_id, job_config=job_config, timeout=BQ_TIMEOUT_SEC
    )
    job.result(timeout=BQ_TIMEOUT_SEC)
    table = client.get_table(table_id, timeout=BQ_TIMEOUT_SEC)
    table.description = description
    client.update_table(table, ["description"], timeout=BQ_TIMEOUT_SEC)
    print(f"Loaded {table_id}: {len(rows)} rows")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="おかき味パラメータのサンプルデータを BigQuery に投入する。"
    )
    parser.add_argument(
        "--project-id", required=True, help="投入先の GCP プロジェクト ID"
    )
    parser.add_argument(
        "--dataset",
        default=DEFAULT_DATASET,
        help=f"投入先の BigQuery データセット ID（既定: {DEFAULT_DATASET}）",
    )
    parser.add_argument(
        "--location",
        default=DEFAULT_LOCATION,
        help=f"データセット作成時のリージョン（既定: {DEFAULT_LOCATION}）",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="BigQuery に書き込まず、生成データの確認だけを行う",
    )
    args = parser.parse_args()

    products, reviews = generate_data()
    if args.dry_run:
        _print_summary(products, reviews)
        return

    from google.cloud import bigquery

    products_schema = [
        bigquery.SchemaField(
            "product_id", "STRING", mode="REQUIRED", description="商品ID"
        ),
        bigquery.SchemaField(
            "product_name", "STRING", mode="REQUIRED", description="商品名"
        ),
        bigquery.SchemaField(
            "flavor_category",
            "STRING",
            mode="REQUIRED",
            description="味の系統（醤油系/塩系/甘味系/スパイス系/海の幸系）",
        ),
        bigquery.SchemaField(
            "texture_type",
            "STRING",
            mode="REQUIRED",
            description="食感タイプ（ザクザク/堅焼き/サクサク/ふんわり）",
        ),
        bigquery.SchemaField(
            "price_yen", "INT64", mode="REQUIRED", description="希望小売価格（税込・円）"
        ),
        bigquery.SchemaField(
            "content_grams", "INT64", mode="REQUIRED", description="内容量（g）"
        ),
        bigquery.SchemaField(
            "calories_kcal",
            "INT64",
            mode="REQUIRED",
            description="1袋あたり熱量（kcal）",
        ),
        bigquery.SchemaField(
            "saltiness",
            "FLOAT64",
            mode="REQUIRED",
            description="しょっぱさ（1.0〜5.0の5点満点）",
        ),
        bigquery.SchemaField(
            "crunchiness",
            "FLOAT64",
            mode="REQUIRED",
            description="歯ごたえ（1.0〜5.0の5点満点）",
        ),
        bigquery.SchemaField(
            "aroma",
            "FLOAT64",
            mode="REQUIRED",
            description="香ばしさ（1.0〜5.0の5点満点）",
        ),
        bigquery.SchemaField(
            "umami", "FLOAT64", mode="REQUIRED", description="旨み（1.0〜5.0の5点満点）"
        ),
        bigquery.SchemaField(
            "sweetness",
            "FLOAT64",
            mode="REQUIRED",
            description="甘み（1.0〜5.0の5点満点）",
        ),
        bigquery.SchemaField(
            "overall_score",
            "FLOAT64",
            mode="REQUIRED",
            description="総合満足度スコア（試食アンケート平均・1.0〜5.0）",
        ),
        bigquery.SchemaField(
            "monthly_sales_units",
            "INT64",
            mode="REQUIRED",
            description="月間販売袋数（袋）",
        ),
        bigquery.SchemaField("notes", "STRING", mode="REQUIRED", description="商品の特長"),
    ]
    reviews_schema = [
        bigquery.SchemaField(
            "review_id", "STRING", mode="REQUIRED", description="レビューID"
        ),
        bigquery.SchemaField(
            "product_id", "STRING", mode="REQUIRED", description="商品ID"
        ),
        bigquery.SchemaField(
            "product_name", "STRING", mode="REQUIRED", description="商品名"
        ),
        bigquery.SchemaField(
            "flavor_category", "STRING", mode="REQUIRED", description="味の系統"
        ),
        bigquery.SchemaField(
            "reviewed_at", "DATE", mode="REQUIRED", description="回答日（2026年）"
        ),
        bigquery.SchemaField(
            "age_group", "STRING", mode="REQUIRED", description="年代（10代〜60代以上）"
        ),
        bigquery.SchemaField(
            "eating_scene",
            "STRING",
            mode="REQUIRED",
            description="食べるシーン（おやつ/おつまみ/仕事の合間/贈り物）",
        ),
        bigquery.SchemaField(
            "saltiness",
            "INT64",
            mode="REQUIRED",
            description="しょっぱさ評価（1〜5の整数）",
        ),
        bigquery.SchemaField(
            "crunchiness",
            "INT64",
            mode="REQUIRED",
            description="歯ごたえ評価（1〜5の整数）",
        ),
        bigquery.SchemaField(
            "aroma", "INT64", mode="REQUIRED", description="香ばしさ評価（1〜5の整数）"
        ),
        bigquery.SchemaField(
            "umami", "INT64", mode="REQUIRED", description="旨み評価（1〜5の整数）"
        ),
        bigquery.SchemaField(
            "sweetness", "INT64", mode="REQUIRED", description="甘み評価（1〜5の整数）"
        ),
        bigquery.SchemaField(
            "rating", "INT64", mode="REQUIRED", description="総合評価（1〜5の整数）"
        ),
        bigquery.SchemaField(
            "repurchase_intent",
            "BOOL",
            mode="REQUIRED",
            description="また買いたいか（TRUE/FALSE）",
        ),
    ]

    client = bigquery.Client(project=args.project_id)
    dataset_ref = bigquery.Dataset(f"{args.project_id}.{args.dataset}")
    dataset_ref.location = args.location
    dataset_ref.description = "データ分析（A2UI）デモ用のおかき味パラメータデータ"
    client.create_dataset(dataset_ref, exists_ok=True, timeout=BQ_TIMEOUT_SEC)

    _load_table(
        client,
        f"{args.project_id}.{args.dataset}.okaki_products",
        products_schema,
        products,
        PRODUCTS_TABLE_DESCRIPTION,
    )
    _load_table(
        client,
        f"{args.project_id}.{args.dataset}.okaki_reviews",
        reviews_schema,
        reviews,
        REVIEWS_TABLE_DESCRIPTION,
    )
    print(f"Completed: {args.project_id}.{args.dataset}")


if __name__ == "__main__":
    main()
