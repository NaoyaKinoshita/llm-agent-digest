import { cn } from "@/utils/cn";

import type { Dataset, Row } from "../types";

export type KpiAggregation = "first" | "sum" | "avg" | "max" | "min" | "count";
export type KpiTone = "default" | "accent" | "warm" | "info";

const TONE_STYLES: Record<
  KpiTone,
  { bar: string; badge: string; value: string }
> = {
  default: {
    bar: "bg-[#94a3b8]",
    badge: "bg-canvas text-ink-sub",
    value: "text-ink",
  },
  accent: {
    bar: "bg-[#1f6b4f]",
    badge: "bg-[#e2ede6] text-[#154a37]",
    value: "text-[#154a37]",
  },
  warm: {
    bar: "bg-[#c2410c]",
    badge: "bg-[#ffedd5] text-[#9a3412]",
    value: "text-[#9a3412]",
  },
  info: {
    bar: "bg-[#2563eb]",
    badge: "bg-[#dbeafe] text-[#1e40af]",
    value: "text-[#1e40af]",
  },
};

const AGGREGATION_LABELS: Record<KpiAggregation, string> = {
  first: "",
  sum: "合計",
  avg: "平均",
  max: "最大",
  min: "最小",
  count: "件数",
};

function toFiniteNumber(raw: unknown): number | null {
  if (
    raw == null ||
    typeof raw === "boolean" ||
    (typeof raw === "string" && raw.trim() === "")
  ) {
    return null;
  }
  const value = Number(raw);
  return Number.isFinite(value) ? value : null;
}

function formatNumber(value: number, { maxDecimals = 2 } = {}): string {
  return value.toLocaleString("ja-JP", {
    maximumFractionDigits: maxDecimals,
  });
}

function formatRawValue(raw: unknown): string {
  const num = toFiniteNumber(raw);
  if (num !== null) return formatNumber(num);
  return raw == null || raw === "" ? "—" : String(raw);
}

type ComputedKpi = {
  display: string;
  label: string | null;
};

function computeKpi(
  rows: Row[],
  valueKey: string,
  aggregation: KpiAggregation,
  labelKey: string | null,
): ComputedKpi {
  if (aggregation === "count") {
    return {
      display: formatNumber(rows.length, { maxDecimals: 0 }),
      label: null,
    };
  }
  if (rows.length === 0) {
    return { display: "—", label: null };
  }
  const labelOf = (row: Row) => {
    if (!labelKey) return null;
    const raw = row[labelKey];
    return raw == null || raw === "" ? null : String(raw);
  };

  if (aggregation === "first") {
    return {
      display: formatRawValue(rows[0][valueKey]),
      label: labelOf(rows[0]),
    };
  }

  const entries = rows
    .map((row) => ({ row, num: toFiniteNumber(row[valueKey]) }))
    .filter((entry): entry is { row: Row; num: number } => entry.num !== null);

  if (entries.length === 0) {
    return { display: "—", label: null };
  }

  if (aggregation === "sum") {
    const total = entries.reduce((acc, entry) => acc + entry.num, 0);
    return {
      display: Number.isFinite(total) ? formatNumber(total) : "—",
      label: null,
    };
  }
  if (aggregation === "avg") {
    const total = entries.reduce((acc, entry) => acc + entry.num, 0);
    const avg = total / entries.length;
    return {
      display: Number.isFinite(avg) ? formatNumber(avg) : "—",
      label: null,
    };
  }
  const target = entries.reduce((best, entry) =>
    aggregation === "max"
      ? entry.num > best.num
        ? entry
        : best
      : entry.num < best.num
        ? entry
        : best,
  );
  return {
    display: formatNumber(target.num),
    label: labelOf(target.row),
  };
}

export type KpiCardProps = {
  title: string;
  valueKey: string;
  aggregation: KpiAggregation;
  labelKey: string | null;
  unit: string;
  subtitle: string;
  tone: KpiTone;
  /** エージェントがデータを送ってこなかったときは undefined */
  dataset: Dataset | undefined;
};

/** A2UI KPI カード。実データは updateDataModel で届いた dataset からブラウザ側で集計する。 */
export function KpiCard({
  title,
  valueKey,
  aggregation,
  labelKey,
  unit,
  subtitle,
  tone,
  dataset,
}: KpiCardProps) {
  const styles = TONE_STYLES[tone];
  const aggLabel = AGGREGATION_LABELS[aggregation];

  return (
    <section className="relative flex h-full w-full min-w-0 flex-col overflow-hidden rounded-xl border border-line bg-white px-4 py-3.5 shadow-[0_1px_2px_rgba(20,32,26,0.04)]">
      <span
        aria-hidden="true"
        className={cn("absolute inset-x-0 top-0 h-[3px]", styles.bar)}
      />
      <div className="flex items-center justify-between gap-2">
        <p className="m-0 truncate text-xs font-semibold text-ink-sub">
          {title}
        </p>
        {aggLabel && (
          <span className="shrink-0 rounded-md bg-canvas px-1.5 py-0.5 text-[11px] font-medium text-ink-sub">
            {aggLabel}
          </span>
        )}
      </div>

      {!dataset ? (
        <p className="m-0 mt-2 text-xs text-alert">
          データが届きませんでした。
        </p>
      ) : (
        (() => {
          const { display, label } = computeKpi(
            dataset.rows,
            valueKey,
            aggregation,
            labelKey,
          );
          return (
            <div className="mt-1.5 flex flex-1 flex-col gap-1.5">
              <div className="flex items-baseline gap-1">
                <span
                  className={cn(
                    "font-bold leading-tight tracking-tight tabular-nums text-[26px]",
                    styles.value,
                  )}
                >
                  {display}
                </span>
                {unit && display !== "—" && (
                  <span className="text-xs font-semibold text-ink-sub">
                    {unit}
                  </span>
                )}
              </div>
              {label && (
                <span
                  title={label}
                  className={cn(
                    "inline-flex w-fit max-w-full truncate rounded-full px-2 py-0.5 text-[11px] font-semibold",
                    styles.badge,
                  )}
                >
                  {label}
                </span>
              )}
              {subtitle && (
                <p className="m-0 mt-auto pt-0.5 text-[11px] text-ink-sub">
                  {subtitle}
                </p>
              )}
              {dataset.truncated && aggregation !== "first" && (
                <p className="m-0 pt-0.5 text-[11px] text-[#9a3412]">
                  ※ 先頭 {dataset.rows.length.toLocaleString("ja-JP")}{" "}
                  行のみ集計（上限で打ち切り）
                </p>
              )}
            </div>
          );
        })()
      )}
    </section>
  );
}
