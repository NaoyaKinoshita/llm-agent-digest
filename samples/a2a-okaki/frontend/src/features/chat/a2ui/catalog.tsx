import {
  createComponentImplementation,
  type ReactCatalogComponent,
} from "@a2ui/react";
import type { Catalog } from "@a2ui/web_core";
import { basicCatalog } from "@a2ui/web_core/catalogs/basic/v1";
import { CommonSchemas } from "@a2ui/web_core/v1_0";
import { z } from "zod";

import { CalloutCard } from "../components/CalloutCard";
import { ChartCard } from "../components/ChartCard";
import { KpiCard } from "../components/KpiCard";
import type { Dataset } from "../types";
import { A2UI_CATALOG_ID, STANDARD_LAYOUT_COMPONENTS } from "./const";

/** エージェントが updateDataModel で /datasets/<result_id> に入れた値 */
const toDataset = (value: unknown) =>
  (value ?? undefined) as Dataset | undefined;

const BarChartApi = {
  name: "BarChart",
  schema: z.object({
    title: CommonSchemas.DynamicString,
    dataset: CommonSchemas.DynamicValue,
    xKey: z.string(),
    yKeys: z.array(z.string()).min(1),
  }),
};

const PieChartApi = {
  name: "PieChart",
  schema: z.object({
    title: CommonSchemas.DynamicString,
    dataset: CommonSchemas.DynamicValue,
    xKey: z.string(),
    yKeys: z.array(z.string()).min(1).max(1),
  }),
};

const RadarChartApi = {
  name: "RadarChart",
  schema: z.object({
    title: CommonSchemas.DynamicString,
    dataset: CommonSchemas.DynamicValue,
    xKey: z.string(),
    yKeys: z.array(z.string()).min(3),
    maxValue: z.number().finite().positive().nullable().optional(),
  }),
};

const DataTableApi = {
  name: "DataTable",
  schema: z.object({
    title: CommonSchemas.DynamicString,
    dataset: CommonSchemas.DynamicValue,
    commaKeys: z.array(z.string()).optional(),
  }),
};

const KpiCardApi = {
  name: "KpiCard",
  schema: z.object({
    title: CommonSchemas.DynamicString,
    dataset: CommonSchemas.DynamicValue,
    valueKey: z.string(),
    aggregation: z
      .enum(["first", "sum", "avg", "max", "min", "count"])
      .optional(),
    labelKey: z.string().nullable().optional(),
    unit: z.string().optional(),
    subtitle: z.string().optional(),
    tone: z.enum(["default", "accent", "warm", "info"]).optional(),
  }),
};

const CalloutApi = {
  name: "Callout",
  schema: z.object({
    title: CommonSchemas.DynamicString,
    body: CommonSchemas.DynamicString,
    tone: z.enum(["insight", "tip", "caution"]).optional(),
  }),
};

const BarChartImpl = createComponentImplementation(BarChartApi, ({ props }) => (
  <ChartCard
    title={props.title ?? ""}
    chartType="bar"
    xKey={props.xKey}
    yKeys={props.yKeys}
    commaKeys={[]}
    radarMax={null}
    dataset={toDataset(props.dataset)}
  />
));

const PieChartImpl = createComponentImplementation(PieChartApi, ({ props }) => (
  <ChartCard
    title={props.title ?? ""}
    chartType="pie"
    xKey={props.xKey}
    yKeys={props.yKeys}
    commaKeys={[]}
    radarMax={null}
    dataset={toDataset(props.dataset)}
  />
));

const RadarChartImpl = createComponentImplementation(
  RadarChartApi,
  ({ props }) => (
    <ChartCard
      title={props.title ?? ""}
      chartType="radar"
      xKey={props.xKey}
      yKeys={props.yKeys}
      commaKeys={[]}
      radarMax={props.maxValue ?? null}
      dataset={toDataset(props.dataset)}
    />
  ),
);

const DataTableImpl = createComponentImplementation(
  DataTableApi,
  ({ props }) => (
    <ChartCard
      title={props.title ?? ""}
      chartType="table"
      xKey={null}
      yKeys={[]}
      commaKeys={props.commaKeys ?? []}
      radarMax={null}
      dataset={toDataset(props.dataset)}
    />
  ),
);

const KpiCardImpl = createComponentImplementation(KpiCardApi, ({ props }) => (
  <KpiCard
    title={props.title ?? ""}
    valueKey={props.valueKey}
    aggregation={props.aggregation ?? "first"}
    labelKey={props.labelKey ?? null}
    unit={props.unit ?? ""}
    subtitle={props.subtitle ?? ""}
    tone={props.tone ?? "default"}
    dataset={toDataset(props.dataset)}
  />
));

const CalloutImpl = createComponentImplementation(CalloutApi, ({ props }) => (
  <CalloutCard
    title={props.title ?? ""}
    body={props.body ?? ""}
    tone={props.tone ?? "insight"}
  />
));

/** 標準レイアウト6種＋カスタムダッシュボード部品6種を組み合わせた A2UI v1.0 カタログ */
export const analyticsCatalog: Catalog<ReactCatalogComponent> =
  basicCatalog.derive<ReactCatalogComponent>({
    catalogId: A2UI_CATALOG_ID,
    components: [
      ...STANDARD_LAYOUT_COMPONENTS,
      BarChartImpl,
      PieChartImpl,
      RadarChartImpl,
      DataTableImpl,
      KpiCardImpl,
      CalloutImpl,
    ],
  });
