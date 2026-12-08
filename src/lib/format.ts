export function formatMoney(amount: number): string {
  const sign = amount < 0 ? "-" : "";
  return `${sign}$${Math.abs(Math.round(amount)).toLocaleString("en-US")}`;
}

export function formatScore(score: number | null | undefined): string {
  return score == null ? "–" : score.toFixed(1);
}

/** Win percentage as ".625" style, or "1.000" for perfect records. */
export function formatPct(pct: number): string {
  const s = pct.toFixed(3);
  return s.startsWith("0") ? s.slice(1) : s;
}

export function formatRecord(w: number, l: number, t = 0): string {
  const fmt = (n: number) => (Number.isInteger(n) ? String(n) : n.toFixed(1));
  return t ? `${fmt(w)}-${fmt(l)}-${fmt(t)}` : `${fmt(w)}-${fmt(l)}`;
}

/** Signed rank shift such as "+2", "-3" or "0". */
export function formatShift(n: number): string {
  return n > 0 ? `+${n}` : String(n);
}

export function ordinal(n: number): string {
  const mod100 = n % 100;
  if (mod100 >= 11 && mod100 <= 13) return `${n}th`;
  const suffix = ["th", "st", "nd", "rd"][n % 10] ?? "th";
  return `${n}${n % 10 > 3 ? "th" : suffix}`;
}

/** "Dec 8, 8:43 AM CST" for an ISO timestamp, always in US Central. Used by the "Updated" labels. */
export function formatUpdated(iso: string): string {
  return new Intl.DateTimeFormat("en-US", {
    timeZone: "America/Chicago",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZoneName: "short",
  }).format(new Date(iso));
}
/** "Dec 1, 2026, 2:58 PM CST" for an ISO timestamp, always in US Central. */
export function formatCentral(iso: string): string {
  return new Intl.DateTimeFormat("en-US", {
    timeZone: "America/Chicago",
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZoneName: "short",
  }).format(new Date(iso));
}
