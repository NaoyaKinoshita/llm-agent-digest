// チャート4種（レーダー・棒・円・表）の描き方
import { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { ChartType, Row } from "../types";

// 系列の色（先頭はアクセントの緑。隣り合う色が見分けやすい順）
const COLORS = [
  "#1f6b4f",
  "#c2410c",
  "#2563eb",
  "#9333ea",
  "#0891b2",
  "#a16207",
  "#be185d",
  "#65a30d",
  "#475569",
  "#f59e0b",
  "#7f1d1d",
  "#14b8a6",
];
// 強調していない項目の色
const MUTED_COLOR = "#d5dbd7";
const LEGEND_MAX_WIDTH = 720;
const MISSING_LABEL = "（なし）";
const CHART_HEIGHT = 320;
const MAX_TABLE_ROWS = 100;
const MAX_ANIMATED_POINTS = 100;
const MAX_PIE_LABELS = 12;
const AXIS_TICK = { fontSize: 12, fill: "#4a5a51" };
const TOOLTIP_STYLE = {
  borderRadius: "10px",
  border: "1px solid #e1e8e3",
  boxShadow: "0 4px 12px rgba(20, 32, 26, 0.08)",
  fontSize: "13px",
};
// レーダーの指標名を入れるキー（比べる対象の名前と重ならない名前）
const RADAR_METRIC_KEY = "__metric";

/** 整数の部分に3桁ごとのカンマを入れる。BigQuery の NUMERIC は桁落ちしないよう文字のまま扱う */
function withCommas(value: unknown): string {
  const text = String(value ?? "");
  if (!/^-?\d+(\.\d+)?$/.test(text)) return text;
  const [integer, fraction] = text.split(".");
  const grouped = integer.replace(/\B(?=(\d{3})+$)/g, ",");
  return fraction === undefined ? grouped : `${grouped}.${fraction}`;
}

/** BigQuery の NUMERIC などは文字列で来るので、描く列を数にする */
function toChartRows(rows: Row[], yKeys: string[]): Row[] {
  return rows.map((row) => {
    const converted: Row = { ...row };
    for (const key of yKeys) {
      const raw = row[key];
      const value =
        raw == null ||
        typeof raw === "boolean" ||
        (typeof raw === "string" && raw.trim() === "")
          ? NaN
          : Number(raw);
      converted[key] = Number.isFinite(value) ? value : null;
    }
    return converted;
  });
}

function DataTable({
  columns,
  rows,
  commaKeys,
}: {
  columns: string[];
  rows: Row[];
  commaKeys: string[];
}) {
  return (
    <div className="max-h-[360px] overflow-auto rounded-lg border border-line">
      <table className="w-full border-collapse text-[13px]">
        <thead className="sticky top-0 bg-canvas">
          <tr>
            {columns.map((column) => (
              <th
                key={column}
                className={
                  commaKeys.includes(column)
                    ? "border-b border-line px-3 py-2 text-right font-bold text-ink-sub"
                    : "border-b border-line px-3 py-2 text-left font-bold text-ink-sub"
                }
              >
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.slice(0, MAX_TABLE_ROWS).map((row, i) => (
            <tr
              key={i}
              className="border-b border-line-soft transition-colors hover:bg-[#f7faf8]"
            >
              {columns.map((column) => (
                <td
                  key={column}
                  className={
                    commaKeys.includes(column)
                      ? "px-3 py-1.5 text-right tabular-nums"
                      : "px-3 py-1.5 tabular-nums"
                  }
                >
                  {commaKeys.includes(column)
                    ? withCommas(row[column])
                    : String(row[column] ?? "")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length > MAX_TABLE_ROWS && (
        <p className="m-0 px-3 py-2 text-xs text-ink-sub">
          先頭の {MAX_TABLE_ROWS} 行だけを表示しています（全部で {rows.length}{" "}
          行）。
        </p>
      )}
    </div>
  );
}

export type ChartViewProps = {
  chartType: ChartType;
  xKey: string | null;
  yKeys: string[];
  commaKeys: string[];
  radarMax: number | null;
  columns: string[];
  rows: Row[];
};

export function ChartView({
  chartType,
  xKey,
  yKeys,
  commaKeys,
  radarMax,
  columns,
  rows,
}: ChartViewProps) {
  const data = useMemo(() => {
    const converted = toChartRows(rows, yKeys);
    return chartType === "pie" && xKey
      ? converted.map((row) => ({
          ...row,
          [xKey]: row[xKey] ?? MISSING_LABEL,
        }))
      : converted;
  }, [rows, yKeys, chartType, xKey]);

  const [active, setActive] = useState<string | null>(null);
  const [touched, setTouched] = useState(false);
  const animate = data.length <= MAX_ANIMATED_POINTS && !touched;

  const toggle = (name: string) => {
    setTouched(true);
    setActive((current) => (current === name ? null : name));
  };
  const colorOf = (name: string, index: number) =>
    active !== null && name !== active
      ? MUTED_COLOR
      : COLORS[index % COLORS.length];

  if (chartType === "table" || !xKey) {
    return <DataTable columns={columns} rows={rows} commaKeys={commaKeys} />;
  }

  const itemCount =
    chartType === "pie" || chartType === "radar" ? data.length : yKeys.length;

  const legend = (
    <Legend
      wrapperStyle={{
        maxWidth: LEGEND_MAX_WIDTH,
        left: "50%",
        transform: "translateX(-50%)",
        cursor: itemCount > 1 ? "pointer" : undefined,
      }}
      onClick={
        itemCount > 1 ? (entry) => toggle(String(entry.value)) : undefined
      }
    />
  );

  if (chartType === "pie") {
    const valueKey = yKeys[0];
    return (
      <ResponsiveContainer width="100%" height={CHART_HEIGHT}>
        <PieChart>
          <Pie
            data={data}
            dataKey={valueKey}
            nameKey={xKey}
            innerRadius="42%"
            outerRadius="72%"
            paddingAngle={2}
            label={
              data.length <= MAX_PIE_LABELS &&
              (({ value }) => withCommas(value))
            }
            isAnimationActive={animate}
            className={itemCount > 1 ? "cursor-pointer" : undefined}
            onClick={
              itemCount > 1
                ? (_, i) => toggle(String(data[i][xKey]))
                : undefined
            }
          >
            {data.map((row, i) => (
              <Cell key={i} fill={colorOf(String(row[xKey]), i)} />
            ))}
          </Pie>
          <Tooltip
            contentStyle={TOOLTIP_STYLE}
            formatter={(value: unknown) => withCommas(value)}
          />
          {legend}
        </PieChart>
      </ResponsiveContainer>
    );
  }

  if (chartType === "radar") {
    // 1行が比べる対象1つ（列が指標）なので、指標ごとの行に組み替える。
    // 同名や null があっても上書きや key 重複を起こさないよう、一意なキーを作る
    const seenCounts = new Map<string, number>();
    const series = data.map((row, i) => {
      const base = String(row[xKey] ?? MISSING_LABEL);
      const count = (seenCounts.get(base) ?? 0) + 1;
      seenCounts.set(base, count);
      return {
        label: count === 1 ? base : `${base} (${count})`,
        key: `__series_${i}`,
      };
    });
    const metrics = yKeys.map((metric) => ({
      [RADAR_METRIC_KEY]: metric,
      ...Object.fromEntries(data.map((row, i) => [series[i].key, row[metric]])),
    }));
    const radiusDomain: [number, number] | undefined =
      radarMax !== null && radarMax > 0 ? [0, radarMax] : undefined;
    return (
      <ResponsiveContainer width="100%" height={CHART_HEIGHT}>
        <RadarChart data={metrics}>
          <PolarGrid stroke="#e1e8e3" />
          <PolarAngleAxis dataKey={RADAR_METRIC_KEY} tick={AXIS_TICK} />
          <PolarRadiusAxis
            domain={radiusDomain}
            tick={AXIS_TICK}
            tickFormatter={withCommas}
          />
          {series.map(({ label, key }, i) => (
            <Radar
              key={key}
              name={label}
              // 対象名にピリオドが含まれてもパス解釈されないよう関数で読む
              dataKey={(row: Row) =>
                typeof row[key] === "number" ? row[key] : null
              }
              stroke={colorOf(label, i)}
              fill={colorOf(label, i)}
              fillOpacity={0.2}
              isAnimationActive={animate}
            />
          ))}
          <Tooltip
            contentStyle={TOOLTIP_STYLE}
            formatter={(value: unknown) => withCommas(value)}
          />
          {legend}
        </RadarChart>
      </ResponsiveContainer>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={CHART_HEIGHT}>
      <BarChart data={data}>
        <CartesianGrid strokeDasharray="3 3" stroke="#e1e8e3" />
        <XAxis dataKey={xKey} tick={AXIS_TICK} />
        <YAxis tick={AXIS_TICK} tickFormatter={withCommas} width="auto" />
        <Tooltip
          contentStyle={TOOLTIP_STYLE}
          formatter={(value: unknown) => withCommas(value)}
        />
        {legend}
        {yKeys.map((key, i) => (
          <Bar
            key={key}
            dataKey={key}
            fill={colorOf(key, i)}
            radius={[6, 6, 0, 0]}
            maxBarSize={48}
            isAnimationActive={animate}
          />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}
