export function formatPercent(
  value: number | string | null | undefined,
  digits = 1,
): string {
  const number = Number(value);
  if (!Number.isFinite(number)) return "0.0%";
  const clamped = Math.max(0, Math.min(1, number));
  return `${(clamped * 100).toFixed(digits)}%`;
}

export function valueText(value: string | null | undefined): string {
  if (value === null || value === undefined || value === "") return "—";
  return String(value);
}

export function formatTime(isoString: string): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}
