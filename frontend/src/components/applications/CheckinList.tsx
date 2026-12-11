"use client";

// v7 File Movement: "Did they reply?" check-ins, answered in one tap.

import React, { useCallback, useEffect, useState } from "react";
import { appsApi } from "@/lib/api-v7";
import { AgentAvatar } from "@/components/agents/AgentAvatar";
import type { Application, CheckinAnswer } from "@/lib/types-v7";

const ANSWERS_AFTER_APPLY: { a: CheckinAnswer; label: string; primary?: boolean }[] = [
  { a: "replied", label: "Yes, they replied", primary: true },
  { a: "interview", label: "Interview / test" },
  { a: "rejected", label: "Rejected" },
  { a: "not_yet", label: "Not yet" },
];

const ANSWERS_AFTER_REPLY: { a: CheckinAnswer; label: string; primary?: boolean }[] = [
  { a: "interview", label: "Interview / test", primary: true },
  { a: "offer", label: "Got an offer" },
  { a: "rejected", label: "Rejected" },
  { a: "not_yet", label: "No news yet" },
];

export function CheckinList({
  onOpenJob,
  onChanged,
  limit = 20,
  title = "Check-ins",
  hideWhenEmpty = true,
}: {
  onOpenJob?: (jobId: string) => void;
  onChanged?: () => void;
  limit?: number;
  title?: string;
  hideWhenEmpty?: boolean;
}) {
  const [items, setItems] = useState<Application[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await appsApi.checkins();
      setItems(res.items ?? []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load check-ins");
    } finally {
      setLoaded(true);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function answer(jobId: string, a: CheckinAnswer) {
    setBusy(jobId);
    setError(null);
    try {
      await appsApi.answerCheckin(jobId, a);
      setItems((prev) => prev.filter((i) => i.job_id !== jobId));
      onChanged?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save that answer");
    } finally {
      setBusy(null);
    }
  }

  if (!loaded) return null;
  if (items.length === 0 && hideWhenEmpty) return null;

  return (
    <section className="rounded-[10px] border border-[#EED9A4] bg-[#FDF6E3] p-4" aria-label={title}>
      <div className="mb-2.5 flex items-center gap-2.5">
        <AgentAvatar agentId="pa_sir" size="sm" />
        <div>
          <h2 className="text-[14px] font-semibold text-[#1C1917]">
            {title}
            {items.length > 0 && <span className="ml-1.5 font-mono text-[#9A6300]">{items.length}</span>}
          </h2>
          <p className="text-[11.5px] text-[#6B655D]">
            PA Sir is following up on your files. One tap each; it keeps your reply stats honest.
          </p>
        </div>
      </div>
      {items.length === 0 ? (
        <p className="text-[12px] text-[#6B655D]">No check-ins due. YSY asks again 7, 14 and 30 days after you apply.</p>
      ) : (
        <ul className="space-y-2">
          {items.slice(0, limit).map((i) => {
            const answers = i.stage === "applied" ? ANSWERS_AFTER_APPLY : ANSWERS_AFTER_REPLY;
            return (
              <li key={i.job_id} className="rounded-[8px] border border-[#ECE8E0] bg-[#FFFFFF] px-3 py-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => onOpenJob?.(i.job_id)}
                    className="min-w-0 text-left"
                    disabled={!onOpenJob}
                  >
                    <span className="block text-[13px] font-medium text-[#1C1917]">{i.question}</span>
                    <span className="block text-[11.5px] text-[#6B655D]">
                      Applied {i.days_since_applied ?? 0} days ago
                      {i.applied_via ? "" : " · channel not recorded"}
                    </span>
                  </button>
                  <div className="flex flex-wrap gap-1.5">
                    {answers.map((ans) => (
                      <button
                        key={ans.a}
                        type="button"
                        disabled={busy === i.job_id}
                        onClick={() => void answer(i.job_id, ans.a)}
                        className={`rounded-[7px] px-2 py-1 text-[11.5px] font-medium disabled:opacity-50 ${
                          ans.primary
                            ? "bg-[#E6A82E] text-[#1C1917] hover:bg-[#D4961F]"
                            : "border border-[#E3DFD6] bg-[#FFFFFF] text-[#1C1917] hover:bg-[#EFECE5]"
                        }`}
                      >
                        {ans.label}
                      </button>
                    ))}
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      )}
      {error && <p className="mt-2 text-[12px] text-[#B42318]">{error}</p>}
    </section>
  );
}
