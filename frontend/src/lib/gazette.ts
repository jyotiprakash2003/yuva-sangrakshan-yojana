// v7 Morning Gazette: headlines come from templates filled with real counts (no AI, never wrong about numbers).
import type { DashboardSummary, HuntRun } from "./types";

export interface GazetteHeadline {
  headline: string;
  sub: string;
  mood: "running" | "news" | "quiet" | "waiting" | "failed";
}

export interface GazetteInputs {
  found: number;
  strong: number;
  sources: number;
  scams: number;
  ghosts: number;
  checkinsDue: number;
  huntRanToday: boolean;
  huntRunning: boolean;
  huntFailed: boolean;
  scheduleTime?: string;
}

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

function isToday(iso?: string | null): boolean {
  if (!iso) return false;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return false;
  const now = new Date();
  return d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth() && d.getDate() === now.getDate();
}

export function sourcesSearched(hunt: HuntRun | null | undefined): number {
  const counts = hunt?.source_counts ?? {};
  return Object.values(counts).filter((n) => typeof n === "number" && n > 0).length;
}

export function gazetteInputs(summary: DashboardSummary | null, activeHunt: HuntRun | null): GazetteInputs {
  const hunt = activeHunt ?? summary?.latest_hunt ?? null;
  const ranToday = !!hunt && isToday(hunt.started_at);
  return {
    found: summary?.counts.jobs_today ?? 0,
    strong: summary?.counts.strong_today ?? 0,
    sources: ranToday ? sourcesSearched(hunt) : 0,
    scams: summary?.gazette?.scams_today ?? 0,
    ghosts: summary?.gazette?.ghosts_today ?? 0,
    checkinsDue: summary?.counts.checkins_due ?? 0,
    huntRanToday: ranToday,
    huntRunning: hunt?.status === "running",
    huntFailed: ranToday && hunt?.status === "failed",
  };
}

export function pickHeadline(i: GazetteInputs): GazetteHeadline {
  if (i.huntRunning) {
    return {
      headline: "Collector Sahab is out on field duty",
      sub: "Searching job boards and company career pages. Files will reach your desk shortly.",
      mood: "running",
    };
  }
  if (i.found > 0) {
    const from = i.sources > 1 ? ` from ${i.sources} sources` : "";
    const parts: string[] = [];
    if (i.strong > 0) parts.push(`${i.strong} marked priority by Vidhayak Ji`);
    if (i.scams > 0) parts.push(`${plural(i.scams, "scam", "scams")} stopped at the gate`);
    if (i.ghosts > 0) parts.push(`${plural(i.ghosts, "possible ghost job", "possible ghost jobs")} flagged`);
    if (parts.length === 0) parts.push("Nothing urgent, but worth a look");
    return {
      headline: `Collector Sahab brings ${plural(i.found, "file", "files")}${from}`,
      sub: parts.join(" · "),
      mood: "news",
    };
  }
  if (i.huntFailed) {
    return {
      headline: "Today's hunt hit a snag",
      sub: "Collector Sahab couldn't finish. Check the hunt card below, then run it again.",
      mood: "failed",
    };
  }
  if (i.huntRanToday) {
    return {
      headline: "Quiet day: no new files",
      sub:
        i.checkinsDue > 0
          ? `A good day to chase replies: ${plural(i.checkinsDue, "application is", "applications are")} waiting for news.`
          : "Nothing new matched today. Lokpal stays on watch.",
      mood: "quiet",
    };
  }
  if (i.checkinsDue > 0) {
    return {
      headline: `${plural(i.checkinsDue, "file awaits", "files await")} news`,
      sub: "Today's hunt hasn't run yet. Meanwhile, tell YSY what happened with your applications.",
      mood: "waiting",
    };
  }
  return {
    headline: "The morning edition is not out yet",
    sub: "Today's hunt hasn't run. Start it now, or it will run at your scheduled time.",
    mood: "waiting",
  };
}

export function gazetteDate(d = new Date()): { long: string; issue: number } {
  const long = d.toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const start = new Date(d.getFullYear(), 0, 0);
  const issue = Math.floor((d.getTime() - start.getTime()) / 86400000);
  return { long, issue };
}
