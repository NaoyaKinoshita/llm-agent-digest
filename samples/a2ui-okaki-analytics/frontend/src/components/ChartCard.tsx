import type { ChartType, Dataset } from "../types";
import { ChartView } from "./ChartView";

const CHART_BADGES: Record<ChartType, string> = {
  radar: "レーダー",
  bar: "棒グラフ",
  pie: "円グラフ",
  table: "一覧表",
};

export type ChartCardProps = {
  title: string;
  chartType: ChartType;
  xKey: string | null;
  yKeys: string[];
  commaKeys: string[];
  radarMax: number | null;
  dataset: Dataset | null;
};

/** A2UI カスタムチャート共通の外枠。実データは updateDataModel で解決済みの dataset として受け取る。 */
export function ChartCard({
  title,
  chartType,
  xKey,
  yKeys,
  commaKeys,
  radarMax,
  dataset,
}: ChartCardProps) {
  return (
    <section className="flex flex-col gap-3 rounded-xl border border-line bg-white px-5 py-4 shadow-[0_1px_2px_rgba(20,32,26,0.04)]">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="m-0 text-[15px] font-bold text-ink">{title}</h3>
        <span className="shrink-0 rounded-full bg-canvas px-2 py-0.5 text-[11px] font-semibold text-ink-sub">
          {CHART_BADGES[chartType]}
        </span>
      </div>
      {dataset === null ? (
        <div className="h-[240px] w-full animate-pulse rounded-lg bg-canvas" />
      ) : (
        <>
          <ChartView
            chartType={chartType}
            xKey={xKey}
            yKeys={yKeys}
            commaKeys={commaKeys}
            radarMax={radarMax}
            columns={dataset.columns}
            rows={dataset.rows}
          />
          <p className="m-0 text-xs text-ink-sub">
            {dataset.rows.length.toLocaleString("ja-JP")} 行
            {dataset.truncated ? "（上限で打ち切り）" : ""}
          </p>
        </>
      )}
    </section>
  );
}
