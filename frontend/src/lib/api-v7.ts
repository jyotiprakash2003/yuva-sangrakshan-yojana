// v7 API client: Applications register, check-ins, follow-ups, kill switches, share-card downloads
import type {
  Application,
  ApplicationStats,
  AppStage,
  ApplyChannel,
  CheckinAnswer,
  Desk,
  RemoteFeatures,
} from "./types-v7";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.body !== undefined && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const res = await fetch(path, { ...init, headers, cache: "no-store", credentials: "include" });
  if (!res.ok) {
    let detail = `Request failed with status ${res.status}`;
    try {
      const data = (await res.json()) as { detail?: unknown };
      if (typeof data?.detail === "string" && data.detail.trim()) detail = data.detail;
    } catch {
      // keep the generic message
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

const enc = encodeURIComponent;

export const appsApi = {
  list(desk?: Desk, q?: string): Promise<{ items: Application[]; total: number }> {
    const sp = new URLSearchParams();
    if (desk) sp.set("desk", desk);
    if (q && q.trim()) sp.set("q", q.trim());
    const qs = sp.toString();
    return req(`/api/applications${qs ? `?${qs}` : ""}`);
  },
  stats(): Promise<ApplicationStats> {
    return req("/api/applications/stats");
  },
  checkins(): Promise<{ items: Application[]; total: number }> {
    return req("/api/applications/checkins");
  },
  get(jobId: string): Promise<{ application: Application | null }> {
    return req(`/api/applications/${enc(jobId)}`);
  },
  addEvent(jobId: string, stage: AppStage, occurredAt?: string, note = ""): Promise<{ application: Application }> {
    return req(`/api/applications/${enc(jobId)}/events`, {
      method: "POST",
      body: JSON.stringify({ stage, occurred_at: occurredAt || undefined, note }),
    });
  },
  deleteEvent(eventId: string): Promise<{ application: Application | null }> {
    return req(`/api/applications/events/${enc(eventId)}`, { method: "DELETE" });
  },
  patchMeta(jobId: string, patch: { applied_via?: ApplyChannel | ""; resume_version_id?: string }): Promise<{ application: Application }> {
    return req(`/api/applications/${enc(jobId)}/meta`, { method: "PATCH", body: JSON.stringify(patch) });
  },
  answerCheckin(jobId: string, answer: CheckinAnswer): Promise<{ application: Application | null }> {
    return req(`/api/applications/${enc(jobId)}/checkin`, { method: "POST", body: JSON.stringify({ answer }) });
  },
  followUp(jobId: string): Promise<{ follow_up: { subject: string; body: string; used_ai: boolean } }> {
    return req(`/api/applications/${enc(jobId)}/follow-up`, { method: "POST" });
  },
  features(): Promise<RemoteFeatures> {
    return req("/api/update/features");
  },
  stageShareImage(pngDataUrl: string, filename: string): Promise<{ id: string; url: string }> {
    return req("/api/share/stage", { method: "POST", body: JSON.stringify({ png_base64: pngDataUrl, filename }) });
  },
};
