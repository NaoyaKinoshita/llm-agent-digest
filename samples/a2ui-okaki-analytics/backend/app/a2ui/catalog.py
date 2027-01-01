"""A2UI v1.0 カスタムカタログ・few-shot 例・A2uiRequestProcessor プロバイダー。"""

import functools
from typing import Any

from a2ui.core.basic_catalog.v1_0 import BasicCatalog, ModelComponentApi
from a2ui.inference_formats import ExpressFormatFactory, to_message_models
from a2ui.processor import A2uiRequestProcessor
from google.adk.agents.readonly_context import ReadonlyContext

from ..const import (
    A2UI_CATALOG_ID,
    A2UI_PROTOCOL_VERSION,
    STANDARD_LAYOUT_COMPONENTS,
)
from .components import CUSTOM_COMPONENTS


def build_analytics_catalog():
    """標準レイアウト6種＋カスタムダッシュボード部品6種からなる A2UI v1.0 カタログを構築する。"""
    basic = BasicCatalog()
    return basic.derive(
        catalog_id=A2UI_CATALOG_ID,
        components=[
            *STANDARD_LAYOUT_COMPONENTS,
            *(
                ModelComponentApi(model, name=name)
                for name, model in CUSTOM_COMPONENTS.items()
            ),
        ],
    )


def build_a2ui_examples() -> list[list[Any]]:
    """Express 形式の few-shot 例（Callout + KpiCard Row + チャート/Tabs）。"""
    example_radar = [
        {
            "version": A2UI_PROTOCOL_VERSION,
            "createSurface": {"surfaceId": "okaki-radar", "catalogId": A2UI_CATALOG_ID},
        },
        {
            "version": A2UI_PROTOCOL_VERSION,
            "updateComponents": {
                "surfaceId": "okaki-radar",
                "components": [
                    {
                        "id": "root",
                        "component": "Column",
                        "children": ["insight", "kpis", "radar1"],
                    },
                    {
                        "id": "insight",
                        "component": "Callout",
                        "title": "味バランスのポイント",
                        "body": "定番ザクザクおかきは5項目すべて3点前後でバランスのよい味わいです。",
                        "tone": "insight",
                    },
                    {
                        "id": "kpis",
                        "component": "Row",
                        "children": ["kpi1", "kpi2", "kpi3"],
                    },
                    {
                        "id": "kpi1",
                        "component": "KpiCard",
                        "title": "歯ごたえ",
                        "dataset": {"@path": "/datasets/a1b2c3d4"},
                        "valueKey": "歯ごたえ",
                        "aggregation": "first",
                        "unit": "点",
                        "subtitle": "5点満点",
                        "tone": "accent",
                    },
                    {
                        "id": "kpi2",
                        "component": "KpiCard",
                        "title": "塩味",
                        "dataset": {"@path": "/datasets/a1b2c3d4"},
                        "valueKey": "塩味",
                        "aggregation": "first",
                        "unit": "点",
                        "subtitle": "5点満点",
                        "tone": "warm",
                    },
                    {
                        "id": "kpi3",
                        "component": "KpiCard",
                        "title": "醤油の香ばしさ",
                        "dataset": {"@path": "/datasets/a1b2c3d4"},
                        "valueKey": "醤油の香ばしさ",
                        "aggregation": "first",
                        "unit": "点",
                        "subtitle": "5点満点",
                        "tone": "info",
                    },
                    {
                        "id": "radar1",
                        "component": "RadarChart",
                        "title": "定番ザクザクおかきの味パラメータ",
                        "dataset": {"@path": "/datasets/a1b2c3d4"},
                        "xKey": "商品名",
                        "yKeys": ["歯ごたえ", "塩味", "醤油の香ばしさ", "旨味", "後味"],
                        "maxValue": 5,
                    },
                ],
            },
        },
    ]

    example_tabs = [
        {
            "version": A2UI_PROTOCOL_VERSION,
            "createSurface": {"surfaceId": "okaki-sales", "catalogId": A2UI_CATALOG_ID},
        },
        {
            "version": A2UI_PROTOCOL_VERSION,
            "updateComponents": {
                "surfaceId": "okaki-sales",
                "components": [
                    {
                        "id": "root",
                        "component": "Column",
                        "children": ["insight", "kpis", "views"],
                    },
                    {
                        "id": "insight",
                        "component": "Callout",
                        "title": "販売状況のまとめ",
                        "body": "月間販売袋数の比較と詳細データです。上位商品が全体の販売をけん引しています。",
                        "tone": "insight",
                    },
                    {
                        "id": "kpis",
                        "component": "Row",
                        "children": ["kpi_total", "kpi_top", "kpi_avg"],
                    },
                    {
                        "id": "kpi_total",
                        "component": "KpiCard",
                        "title": "合計販売袋数",
                        "dataset": {"@path": "/datasets/b2c3d4e5"},
                        "valueKey": "月間販売袋数",
                        "aggregation": "sum",
                        "unit": "袋",
                        "tone": "accent",
                    },
                    {
                        "id": "kpi_top",
                        "component": "KpiCard",
                        "title": "1位の販売袋数",
                        "dataset": {"@path": "/datasets/b2c3d4e5"},
                        "valueKey": "月間販売袋数",
                        "aggregation": "max",
                        "labelKey": "商品名",
                        "unit": "袋",
                        "tone": "warm",
                    },
                    {
                        "id": "kpi_avg",
                        "component": "KpiCard",
                        "title": "平均販売袋数",
                        "dataset": {"@path": "/datasets/b2c3d4e5"},
                        "valueKey": "月間販売袋数",
                        "aggregation": "avg",
                        "unit": "袋",
                        "tone": "info",
                    },
                    {
                        "id": "views",
                        "component": "Tabs",
                        "tabs": [
                            {"title": "グラフ", "child": "bar1"},
                            {"title": "一覧表", "child": "table1"},
                        ],
                    },
                    {
                        "id": "bar1",
                        "component": "BarChart",
                        "title": "おかき別の月間販売袋数",
                        "dataset": {"@path": "/datasets/b2c3d4e5"},
                        "xKey": "商品名",
                        "yKeys": ["月間販売袋数"],
                    },
                    {
                        "id": "table1",
                        "component": "DataTable",
                        "title": "おかき別の販売一覧",
                        "dataset": {"@path": "/datasets/b2c3d4e5"},
                        "commaKeys": ["月間販売袋数"],
                    },
                ],
            },
        },
    ]

    example_pie = [
        {
            "version": A2UI_PROTOCOL_VERSION,
            "createSurface": {"surfaceId": "okaki-scene", "catalogId": A2UI_CATALOG_ID},
        },
        {
            "version": A2UI_PROTOCOL_VERSION,
            "updateComponents": {
                "surfaceId": "okaki-scene",
                "components": [
                    {
                        "id": "root",
                        "component": "Column",
                        "children": ["insight", "kpis", "pie1"],
                    },
                    {
                        "id": "insight",
                        "component": "Callout",
                        "title": "利用シーンの傾向",
                        "body": "食べるシーン別のレビュー割合です。おやつ時間での消費が最も多くなっています。",
                        "tone": "tip",
                    },
                    {
                        "id": "kpis",
                        "component": "Row",
                        "children": ["kpi_total", "kpi_top"],
                    },
                    {
                        "id": "kpi_total",
                        "component": "KpiCard",
                        "title": "総レビュー件数",
                        "dataset": {"@path": "/datasets/c3d4e5f6"},
                        "valueKey": "レビュー件数",
                        "aggregation": "sum",
                        "unit": "件",
                        "tone": "accent",
                    },
                    {
                        "id": "kpi_top",
                        "component": "KpiCard",
                        "title": "最多シーン",
                        "dataset": {"@path": "/datasets/c3d4e5f6"},
                        "valueKey": "レビュー件数",
                        "aggregation": "max",
                        "labelKey": "シーン",
                        "unit": "件",
                        "tone": "info",
                    },
                    {
                        "id": "pie1",
                        "component": "PieChart",
                        "title": "食べるシーン別のレビュー割合",
                        "dataset": {"@path": "/datasets/c3d4e5f6"},
                        "xKey": "シーン",
                        "yKeys": ["レビュー件数"],
                    },
                ],
            },
        },
    ]

    return [
        to_message_models(example_radar),
        to_message_models(example_tabs),
        to_message_models(example_pie),
    ]


@functools.lru_cache(maxsize=1)
def get_a2ui_processor() -> A2uiRequestProcessor:
    """カタログと Express フォーマットを持つ A2uiRequestProcessor を1回だけ構築する。"""
    catalog = build_analytics_catalog()
    return A2uiRequestProcessor(
        [catalog],
        examples=build_a2ui_examples(),
        format_factory=ExpressFormatFactory(),
    )


def provide_a2ui_processor(_ctx: ReadonlyContext) -> A2uiRequestProcessor:
    """SendA2uiToClientToolset 用のトップレベルプロバイダー。"""
    return get_a2ui_processor()
