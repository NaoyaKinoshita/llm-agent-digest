import { useEffect, useRef, useState } from "react";

import { PathIcon } from "@/components/PathIcon";
import { cn } from "@/utils/cn";

import { chartImage, tableText } from "../copyChart";
import type { ChartType, Dataset } from "../types";
import { ChartView } from "./ChartView";

const COPY_MESSAGE_MS = 2000;

const COPY_STATES = {
  idle: {
    icon: "M9 9h11v11H9zM5 15H4V4h11v1",
    label: "コピー",
    color: "text-ink-sub",
  },
  done: {
    icon: "M5 13l4 4L19 7",
    label: "コピーしました",
    color: "text-accent",
  },
  failed: {
    icon: "M6 6l12 12M18 6L6 18",
    label: "コピーできませんでした",
    color: "text-alert",
  },
};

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
  /** エージェントがデータを送ってこなかったときは undefined */
  dataset: Dataset | undefined;
};

/** A2UI カスタムチャート共通の外枠。実データは updateDataModel で届いた dataset を受け取る。 */
export function ChartCard({
  title,
  chartType,
  xKey,
  yKeys,
  commaKeys,
  radarMax,
  dataset,
}: ChartCardProps) {
  const [copyState, setCopyState] = useState<keyof typeof COPY_STATES>("idle");
  const chartRef = useRef<HTMLDivElement>(null);
  const copyTimer = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(copyTimer.current), []);

  const copy = async () => {
    if (!dataset || !chartRef.current) return;
    const isTable = chartType === "table" || !xKey;
    let next: keyof typeof COPY_STATES = "done";
    try {
      await (isTable
        ? navigator.clipboard.writeText(
            tableText(dataset.columns, dataset.rows),
          )
        : navigator.clipboard.write([
            new ClipboardItem({
              "image/png": chartImage(chartRef.current, title),
            }),
          ]));
    } catch {
      next = "failed";
    }
    setCopyState(next);
    window.clearTimeout(copyTimer.current);
    copyTimer.current = window.setTimeout(
      () => setCopyState("idle"),
      COPY_MESSAGE_MS,
    );
  };

  return (
    <section className="flex flex-col gap-3 rounded-xl border border-line bg-white px-5 py-4 shadow-[0_1px_2px_rgba(20,32,26,0.04)]">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <h3 className="m-0 text-[15px] font-bold text-ink">{title}</h3>
          <span className="shrink-0 rounded-full bg-canvas px-2 py-0.5 text-[11px] font-semibold text-ink-sub">
            {CHART_BADGES[chartType]}
          </span>
        </div>
        {dataset && (
          <button
            type="button"
            onClick={copy}
            aria-label={COPY_STATES[copyState].label}
            title={COPY_STATES[copyState].label}
            className={cn(
              "inline-flex size-8 shrink-0 cursor-pointer items-center justify-center rounded-lg border-none bg-transparent hover:bg-canvas",
              COPY_STATES[copyState].color,
            )}
          >
            <PathIcon d={COPY_STATES[copyState].icon} size={16} />
          </button>
        )}
      </div>
      {!dataset ? (
        <p className="m-0 text-sm text-alert">データが届きませんでした。</p>
      ) : (
        <>
          <div ref={chartRef}>
            <ChartView
              chartType={chartType}
              xKey={xKey}
              yKeys={yKeys}
              commaKeys={commaKeys}
              radarMax={radarMax}
              columns={dataset.columns}
              rows={dataset.rows}
            />
          </div>
          <p className="m-0 text-xs text-ink-sub">
            {dataset.rows.length} 行
            {dataset.truncated ? "（上限で打ち切り）" : ""}
          </p>
        </>
      )}
    </section>
  );
}
