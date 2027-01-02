/** 成果物が A2UI の画面であることを示す media type */
export const A2UI_MEDIA_TYPE = "application/a2ui+json";

/**
 * 部品セット（カタログ）の識別子。エージェントと画面で同じ部品を知っていることを示す。
 * agents/okaki_analytics の A2UI の設定と同じ値にする。
 */
export const A2UI_CATALOG_ID = "urn:sample-app:analytics:v1";

/** カスタム部品と一緒に使う、A2UI 標準のレイアウト部品 */
export const STANDARD_LAYOUT_COMPONENTS = [
  "Column",
  "Row",
  "Card",
  "Text",
  "Divider",
  "Tabs",
] as const;
