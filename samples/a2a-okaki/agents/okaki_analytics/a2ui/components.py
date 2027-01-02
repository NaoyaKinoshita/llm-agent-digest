"""A2UI v1.0 カスタムカタログで使うコンポーネントの Pydantic モデル定義。

画面側のカタログ（Zod スキーマ）と
コンポーネント名・プロパティ名・制約を揃える。

docstring と Field の description は、A2UI のツールキットが LLM への指示に自動で入れる。
部品を増やすときは、クラスを足して CUSTOM_COMPONENTS に登録すればよい（プロンプトと検証の変更は不要）。
- docstring: どんなときに使うか
- dataset: データ参照の項目名は必ずこれにする。この名前を見て実データを付ける
- ColumnName 型: data_agent の結果にある列名を指定する項目。実在するかを検証する。
  部品の直下に、単体か list で使う（入れ子のモデルの中は検証されない）
- max_rows: 描画できる行数に上限があるときだけ指定する
"""

from typing import Annotated, ClassVar, Literal

from a2ui.core.schema.v1_0.common_types import DynamicString, DynamicValue
from pydantic import BaseModel, Field

from ..const import MAX_RADAR_SERIES, MIN_RADAR_METRICS


class ColumnRef:
    """結果の列名を指定する項目の目印。"""


ColumnName = Annotated[str, ColumnRef()]


class BarChartComponent(BaseModel):
    """棒グラフ（項目どうしの比較・順位）。"""

    title: DynamicString = Field(description="チャートのタイトル（日本語）")
    dataset: DynamicValue = Field(
        description='データバインディング。必ず {"@path": "/datasets/<result_id>"} を指定する'
    )
    xKey: ColumnName = Field(description="横軸に使う列名")
    yKeys: list[ColumnName] = Field(
        min_length=1, description="縦軸に使う数値の列名（1列以上）"
    )


class PieChartComponent(BaseModel):
    """円グラフ（全体に対する割合）。"""

    title: DynamicString = Field(description="チャートのタイトル（日本語）")
    dataset: DynamicValue = Field(
        description='データバインディング。必ず {"@path": "/datasets/<result_id>"} を指定する'
    )
    xKey: ColumnName = Field(description="ラベルに使う列名")
    yKeys: list[ColumnName] = Field(
        min_length=1, max_length=1, description="値に使う数値の列名（ちょうど1列）"
    )


class RadarChartComponent(BaseModel):
    """レーダーチャート（6つまでの対象を、3つ以上の指標で比較）。"""

    max_rows: ClassVar[int] = MAX_RADAR_SERIES

    title: DynamicString = Field(description="チャートのタイトル（日本語）")
    dataset: DynamicValue = Field(
        description='データバインディング。必ず {"@path": "/datasets/<result_id>"} を指定する'
    )
    xKey: ColumnName = Field(description="比較対象の名前の列名")
    yKeys: list[ColumnName] = Field(
        min_length=MIN_RADAR_METRICS,
        description=f"指標に使う数値の列名（{MIN_RADAR_METRICS}列以上）",
    )
    maxValue: float | None = Field(
        default=None,
        gt=0,
        allow_inf_nan=False,
        description="軸の最大値（5点満点なら 5）。不明なら null",
    )


class DataTableComponent(BaseModel):
    """一覧表（数値の一覧・詳細データ）。"""

    title: DynamicString = Field(description="表のタイトル（日本語）")
    dataset: DynamicValue = Field(
        description='データバインディング。必ず {"@path": "/datasets/<result_id>"} を指定する'
    )
    commaKeys: list[ColumnName] = Field(
        default_factory=list,
        description="3桁ごとにカンマを入れる数値の列名（年・ID・コードは入れない）",
    )


class KpiCardComponent(BaseModel):
    """KPI カード（データセットから1つの指標を集計・強調表示）。"""

    title: DynamicString = Field(description="指標名（日本語）")
    dataset: DynamicValue = Field(
        description='データバインディング。必ず {"@path": "/datasets/<result_id>"} を指定する'
    )
    valueKey: ColumnName = Field(description="値を読む数値の列名")
    aggregation: Literal["first", "sum", "avg", "max", "min", "count"] = Field(
        default="first",
        description="集計方法（first: 先頭行, sum: 合計, avg: 平均, max: 最大, min: 最小, count: 件数）",
    )
    labelKey: ColumnName | None = Field(
        default=None,
        description="first / max / min のとき対象行の名前として併記する列名（例: 商品名）",
    )
    unit: str = Field(
        default="", description="数値の後ろに付ける単位（例: 袋、円、点、件、%）"
    )
    subtitle: str = Field(default="", description="カード下部の短い補足説明")
    tone: Literal["default", "accent", "warm", "info"] = Field(
        default="default",
        description="強調色（default / accent / warm / info）。並べるカードごとに変える",
    )


class CalloutComponent(BaseModel):
    """画面の上に置く一言カード。結果への気持ちを鳴き声で書く。"""

    title: DynamicString = Field(description="見出し（鳴き声1つ）")
    body: DynamicString = Field(
        description="本文（鳴き声2〜4つ。数値や説明は書かない）"
    )
    tone: Literal["insight", "tip", "caution"] = Field(
        default="insight", description="種別（insight / tip / caution）"
    )


# カタログ登録とバリデーションの単一定義元（Single Source of Truth）
CUSTOM_COMPONENTS: dict[str, type[BaseModel]] = {
    "BarChart": BarChartComponent,
    "PieChart": PieChartComponent,
    "RadarChart": RadarChartComponent,
    "DataTable": DataTableComponent,
    "KpiCard": KpiCardComponent,
    "Callout": CalloutComponent,
}
