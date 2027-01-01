/** BigQuery の NUMERIC は文字列で届くため、数値に直せるものだけ数値にする */
export function toFiniteNumber(raw: unknown): number | null {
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
