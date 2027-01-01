import type { Dataset, Row } from "../types";
import { toFiniteNumber } from "../utils/number";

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

function formatValue(raw: unknown): string {
  const num = toFiniteNumber(raw);
  if (num !== null) {
    return num.toLocaleString("ja-JP", { maximumFractionDigits: 2 });
  }
  return raw == null || raw === "" ? "—" : String(raw);
}

type ComputedKpi = { display: string; label: string | null };

function computeKpi(
  rows: Row[],
  valueKey: string,
  aggregation: KpiAggregation,
  labelKey: string | null,
): ComputedKpi {
  const kpiOf = (row: Row | undefined): ComputedKpi => ({
    display: formatValue(row?.[valueKey]),
    label: labelKey && row ? String(row[labelKey] ?? "") : null,
  });

  if (aggregation === "count") {
    return { display: formatValue(rows.length), label: null };
  }
  if (aggregation === "first") return kpiOf(rows[0]);

  const entries = rows.flatMap((row) => {
    const num = toFiniteNumber(row[valueKey]);
    return num === null ? [] : [{ row, num }];
  });
  if (entries.length === 0) return { display: "—", label: null };

  if (aggregation === "sum" || aggregation === "avg") {
    const total = entries.reduce((acc, { num }) => acc + num, 0);
    return {
      display: formatValue(
        aggregation === "sum" ? total : total / entries.length,
      ),
      label: null,
    };
  }
  const sign = aggregation === "max" ? 1 : -1;
  return kpiOf(
    entries.reduce((best, entry) =>
      sign * entry.num > sign * best.num ? entry : best,
    ).row,
  );
}

export type KpiCardProps = {
  title: string;
  valueKey: string;
  aggregation: KpiAggregation;
  labelKey: string | null;
  unit: string;
  subtitle: string;
  tone: KpiTone;
  dataset: Dataset | null;
};

/** A2UI KPI カード。実データは updateDataModel で解決済みの dataset からブラウザ側で集計する。 */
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
  const kpi =
    dataset && computeKpi(dataset.rows, valueKey, aggregation, labelKey);

  return (
    <section className="relative flex h-full w-full min-w-0 flex-col overflow-hidden rounded-xl border border-line bg-white px-4 py-3.5 shadow-[0_1px_2px_rgba(20,32,26,0.04)]">
      <span
        aria-hidden="true"
        className={`absolute inset-x-0 top-0 h-[3px] ${styles.bar}`}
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

      {dataset === null || kpi === null ? (
        <div className="mt-2.5 flex flex-col gap-2">
          <div className="h-7 w-24 animate-pulse rounded-md bg-canvas" />
          <div className="h-4 w-16 animate-pulse rounded-md bg-canvas" />
        </div>
      ) : (
        <div className="mt-1.5 flex flex-1 flex-col gap-1.5">
          <div className="flex items-baseline gap-1">
            <span
              className={`text-[26px] font-bold leading-tight tracking-tight tabular-nums ${styles.value}`}
            >
              {kpi.display}
            </span>
            {unit && kpi.display !== "—" && (
              <span className="text-xs font-semibold text-ink-sub">{unit}</span>
            )}
          </div>
          {kpi.label && (
            <span
              title={kpi.label}
              className={`inline-flex w-fit max-w-full truncate rounded-full px-2 py-0.5 text-[11px] font-semibold ${styles.badge}`}
            >
              {kpi.label}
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
      )}
    </section>
  );
}
