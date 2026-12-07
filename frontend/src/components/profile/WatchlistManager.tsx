"use client";

import React, { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { WatchlistSource } from "@/lib/types";

const ATS_TYPES = [
  { value: "greenhouse", label: "Greenhouse (slug)", isUrl: false, placeholder: "Board slug (e.g. stripe)" },
  { value: "lever", label: "Lever (slug)", isUrl: false, placeholder: "Board slug (e.g. netflix)" },
  { value: "ashby", label: "Ashby (slug)", isUrl: false, placeholder: "Board slug (e.g. linear)" },
  { value: "rss", label: "RSS Feed (URL)", isUrl: true, placeholder: "https://example.com/jobs.rss" },
  { value: "remotive", label: "Remotive API (URL)", isUrl: true, placeholder: "https://remotive.com/api/remote-jobs?limit=25" },
  { value: "arbeitnow", label: "Arbeitnow API (URL)", isUrl: true, placeholder: "https://www.arbeitnow.com/api/job-board-api" },
];

export function WatchlistManager() {
  const [sources, setSources] = useState<WatchlistSource[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [companyName, setCompanyName] = useState("");
  const [atsType, setAtsType] = useState("greenhouse");
  const [slugOrUrl, setSlugOrUrl] = useState("");
  const [adding, setAdding] = useState(false);

  const [busyIds, setBusyIds] = useState<Set<number>>(() => new Set());
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const list = await api.getWatchlist();
      setSources(list);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load watchlist");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  function setRowBusy(id: number, busy: boolean) {
    setBusyIds((prev) => {
      const next = new Set(prev);
      if (busy) next.add(id);
      else next.delete(id);
      return next;
    });
  }

  async function handleAdd(e: React.FormEvent) {
    e.preventDefault();
    if (!companyName.trim() || !slugOrUrl.trim()) return;
    setAdding(true);
    setError(null);
    try {
      const created = await api.addWatchlistSource({
        company_name: companyName.trim(),
        ats_type: atsType,
        board_slug_or_url: slugOrUrl.trim(),
        enabled: true,
      });
      setSources((prev) => [...prev, created]);
      setCompanyName("");
      setSlugOrUrl("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add watchlist source");
    } finally {
      setAdding(false);
    }
  }

  async function handleToggle(src: WatchlistSource) {
    if (busyIds.has(src.id)) return;
    setRowBusy(src.id, true);
    setError(null);
    try {
      const updated = await api.updateWatchlistSource(src.id, {
        enabled: !src.enabled,
      });
      setSources((prev) => prev.map((s) => (s.id === src.id ? updated : s)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to toggle source");
    } finally {
      setRowBusy(src.id, false);
    }
  }

  async function handleDelete(id: number) {
    if (busyIds.has(id)) return;
    setRowBusy(id, true);
    setError(null);
    try {
      await api.deleteWatchlistSource(id);
      setSources((prev) => prev.filter((s) => s.id !== id));
      setConfirmDeleteId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete source");
    } finally {
      setRowBusy(id, false);
    }
  }

  const activeAtsMeta = ATS_TYPES.find((t) => t.value === atsType) ?? ATS_TYPES[0];

  return (
    <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#ECE8E0] pb-3">
        <div>
          <h2 className="text-[15px] font-semibold text-[#1C1917]">
            Direct ATS Company Watchlist
          </h2>
          <p className="text-[12px] text-[#6B655D]">
            Collector Sahab queries these official company boards and feeds every morning.
          </p>
        </div>
        <span className="font-mono text-[11.5px] text-[#9A9389] tabular-nums">
          {sources.filter((s) => s.enabled).length} / {sources.length} enabled
        </span>
      </div>

      {error && (
        <div className="mt-3 rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3 py-2 text-[12px] text-[#B42318]">
          {error}
        </div>
      )}

      {/* Inline add form */}
      <form
        onSubmit={handleAdd}
        className="mt-4 grid grid-cols-1 gap-2.5 rounded-[8px] border border-[#ECE8E0] bg-[#FAF9F5] p-3 md:grid-cols-[1fr_180px_1.4fr_auto]"
      >
        <input
          type="text"
          required
          value={companyName}
          onChange={(e) => setCompanyName(e.target.value)}
          placeholder="Company name (e.g. Stripe)"
          className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12.5px] text-[#1C1917] placeholder:text-[#9A9389] focus:border-[#E6A82E] focus:outline-none"
        />
        <select
          value={atsType}
          onChange={(e) => setAtsType(e.target.value)}
          className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1.5 text-[12.5px] text-[#1C1917] focus:border-[#E6A82E] focus:outline-none"
        >
          {ATS_TYPES.map((t) => (
            <option key={t.value} value={t.value}>
              {t.label}
            </option>
          ))}
        </select>
        <input
          type={activeAtsMeta.isUrl ? "url" : "text"}
          required
          value={slugOrUrl}
          onChange={(e) => setSlugOrUrl(e.target.value)}
          placeholder={activeAtsMeta.placeholder}
          className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 font-mono text-[12px] text-[#1C1917] placeholder:text-[#9A9389] focus:border-[#E6A82E] focus:outline-none"
        />
        <button
          type="submit"
          disabled={adding}
          className="rounded-[8px] bg-[#E6A82E] px-3.5 py-1.5 text-[12.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:opacity-50"
        >
          {adding ? "Adding…" : "Add Source"}
        </button>
      </form>

      {/* Sources table */}
      <div className="mt-4 overflow-x-auto">
        {loading ? (
          <div className="h-24 rounded-[8px] bg-[#EFECE5]" />
        ) : sources.length === 0 ? (
          <p className="py-6 text-center text-[12.5px] text-[#6B655D]">
            No ATS sources configured yet.
          </p>
        ) : (
          <table className="w-full min-w-[640px] border-collapse text-left text-[12.5px]">
            <thead>
              <tr className="border-b border-[#ECE8E0] text-[11px] font-semibold uppercase tracking-[0.05em] text-[#9A9389]">
                <th className="py-2 pr-3">Enabled</th>
                <th className="py-2 pr-3">Company</th>
                <th className="py-2 pr-3">ATS Type</th>
                <th className="py-2 pr-3">Slug / URL</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 text-right">Remove</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#ECE8E0]">
              {sources.map((src) => {
                const isBusy = busyIds.has(src.id);
                const isConfirming = confirmDeleteId === src.id;
                return (
                  <React.Fragment key={src.id}>
                    <tr className={isBusy ? "opacity-60" : ""}>
                      <td className="py-2.5 pr-3">
                        <input
                          type="checkbox"
                          checked={Boolean(src.enabled)}
                          disabled={isBusy}
                          onChange={() => handleToggle(src)}
                          aria-label={`Toggle ${src.company_name}`}
                          className="h-4 w-4 accent-[#E6A82E] disabled:cursor-not-allowed"
                        />
                      </td>
                      <td className="py-2.5 pr-3 font-medium text-[#1C1917]">
                        {src.company_name}
                      </td>
                      <td className="py-2.5 pr-3">
                        <span className="rounded-[6px] border border-[#E3DFD6] bg-[#FAF9F5] px-2 py-0.5 font-mono text-[11px] text-[#6B655D]">
                          {src.ats_type}
                        </span>
                      </td>
                      <td className="max-w-[260px] truncate py-2.5 pr-3 font-mono text-[11.5px] text-[#6B655D]">
                        {src.board_slug_or_url}
                      </td>
                      <td className="py-2.5 pr-3 text-[11.5px]">
                        {src.last_error ? (
                          <span className="font-medium text-[#B42318]">Error</span>
                        ) : src.last_fetched_at ? (
                          <span className="font-mono text-[#1E7A44]">OK</span>
                        ) : (
                          <span className="text-[#9A9389]">Ready</span>
                        )}
                      </td>
                      <td className="py-2.5 text-right">
                        {isConfirming ? (
                          <div className="inline-flex items-center gap-1.5">
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => handleDelete(src.id)}
                              className="rounded-[6px] border border-[#F3C6C6] bg-[#FDECEC] px-2 py-0.5 text-[11.5px] font-semibold text-[#B42318] hover:bg-[#FAD4D4] disabled:opacity-50"
                            >
                              {isBusy ? "Deleting…" : "Confirm?"}
                            </button>
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => setConfirmDeleteId(null)}
                              className="rounded-[6px] border border-[#E3DFD6] bg-[#FFFFFF] px-2 py-0.5 text-[11.5px] text-[#6B655D] hover:bg-[#EFECE5]"
                            >
                              Cancel
                            </button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => setConfirmDeleteId(src.id)}
                            className="rounded-[6px] border border-[#E3DFD6] bg-[#FFFFFF] px-2 py-0.5 text-[11.5px] text-[#6B655D] hover:bg-[#FDECEC] hover:text-[#B42318] disabled:opacity-50"
                          >
                            Delete
                          </button>
                        )}
                      </td>
                    </tr>
                    {src.last_error && (
                      <tr className="bg-[#FDECEC]/60">
                        <td colSpan={6} className="px-3 py-1.5 font-mono text-[11px] text-[#B42318]">
                          Last fetch error ({src.company_name}): {src.last_error}
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
