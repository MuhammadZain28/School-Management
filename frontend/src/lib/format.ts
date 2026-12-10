const MONTH_NAMES = [
  "",
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

/**
 * Format a decimal money string returned by the backend (e.g. "1050.00")
 * without ever parsing it into IEEE-754 floating point.
 */
export function formatMoney(value: string | null | undefined): string {
  if (value === null || value === undefined || value === "") {
    return "Rs. 0.00";
  }
  const trimmed = value.trim();
  const neg = trimmed.startsWith("-");
  const unsigned = neg ? trimmed.slice(1) : trimmed;
  const [intRaw = "0", fracRaw = "00"] = unsigned.split(".");
  const intFormatted = intRaw.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const fracFormatted = (fracRaw + "00").slice(0, 2);
  return `${neg ? "-" : ""}Rs. ${intFormatted}.${fracFormatted}`;
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const datePart = value.slice(0, 10);
  const parts = datePart.split("-");
  if (parts.length !== 3) return value;
  const [y, m, d] = parts;
  const monthIdx = Number(m);
  const shortMonth = MONTH_NAMES[monthIdx]?.slice(0, 3) ?? m;
  return `${d} ${shortMonth} ${y}`;
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const dt = new Date(value);
  if (Number.isNaN(dt.getTime())) return value;
  return dt.toLocaleString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function monthName(month: number | null | undefined): string {
  if (!month || month < 1 || month > 12) return "—";
  return MONTH_NAMES[month];
}

export function todayIsoDate(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function addDaysToIsoDate(value: string, days: number): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match || !Number.isInteger(days)) return "";
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const date = new Date(Date.UTC(year, month - 1, day));
  if (date.toISOString().slice(0, 10) !== value) return "";
  date.setUTCDate(date.getUTCDate() + days);
  const nextYear = date.getUTCFullYear();
  if (nextYear < 0 || nextYear > 9999) return "";
  return `${String(nextYear).padStart(4, "0")}-${String(date.getUTCMonth() + 1).padStart(2, "0")}-${String(date.getUTCDate()).padStart(2, "0")}`;
}
