/**
 * Shared formatting and URL safety utilities.
 */

const SQLITE_UTC_RE = /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:\.\d+)?$/;
const ISO_NO_TZ_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?$/;

/**
 * Normalizes SQLite UTC timestamps ("YYYY-MM-DD HH:MM:SS") without timezone
 * to ISO-8601 UTC ("YYYY-MM-DDTHH:MM:SSZ") before parsing.
 */
export function parseUtcDate(iso: string | null | undefined): Date | null {
  if (!iso || typeof iso !== "string") return null;
  const trimmed = iso.trim();
  if (!trimmed) return null;

  let normalized = trimmed;
  if (SQLITE_UTC_RE.test(trimmed)) {
    normalized = `${trimmed.replace(" ", "T")}Z`;
  } else if (ISO_NO_TZ_RE.test(trimmed)) {
    normalized = `${trimmed}Z`;
  }

  const dt = new Date(normalized);
  return Number.isNaN(dt.getTime()) ? null : dt;
}

/**
 * Returns true ONLY when the URL parses cleanly and uses http: or https:.
 */
export function isSafeHttpUrl(url: string | null | undefined): boolean {
  if (!url || typeof url !== "string") return false;
  const trimmed = url.trim();
  if (!trimmed) return false;
  try {
    const parsed = new URL(trimmed);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

/** "08:00" -> "8:00 AM", "19:30" -> "7:30 PM" (falls back to the raw value if malformed). */
export function formatScheduleTime(hhmm: string | null | undefined): string {
  const m = /^([01]\d|2[0-3]):([0-5]\d)$/.exec((hhmm ?? "").trim());
  if (!m) return hhmm || "8:00 AM";
  const h = Number(m[1]);
  const suffix = h >= 12 ? "PM" : "AM";
  const h12 = h % 12 === 0 ? 12 : h % 12;
  return `${h12}:${m[2]} ${suffix}`;
}
