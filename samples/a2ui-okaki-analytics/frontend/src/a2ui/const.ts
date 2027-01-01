// backend/app/const.py の A2UI 定数と必ず揃える
export const A2UI_PROTOCOL_VERSION = "1.0" as const;
export const A2UI_CATALOG_ID = "urn:sample-app:analytics:v1";
export const A2UI_DATASET_PATH_PREFIX = "/datasets/";
export const STANDARD_LAYOUT_COMPONENTS = [
  "Column",
  "Row",
  "Card",
  "Text",
  "Divider",
  "Tabs",
] as const;
