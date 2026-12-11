"use client";

import Link from "next/link";
import React, { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import { useOffice } from "@/lib/office-context";
import type { JobOut } from "@/lib/types";
import { JobsFilterBar, type JobFilters } from "@/components/jobs/JobsFilterBar";
import { JobsTable } from "@/components/jobs/JobsTable";
import { JobDrawer, type DrawerTab } from "@/components/drawers/JobDrawer";
import { PasteJobModal } from "@/components/ats/PasteJobModal"; // v6 ats

const PAGE_SIZE = 50;

const DEFAULT_FILTERS: JobFilters = {
  q: "",
  work_mode: "All",
  exp_bucket: "all",
  min_score: 0,
  source: "All",
  window: "all",
  status: "all",
  triage_bucket: "all",
  opportunity_type: "all",
  low_competition: false,
  sort_by: "score",
  hide_scams: false, // v6 Scam shield
  hide_ghosts: false, // v7 Ghost-job signals
};

function JobsLedgerContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { refreshSummary } = useOffice();

  const [filters, setFilters] = useState<JobFilters>(() => ({
    ...DEFAULT_FILTERS,
    window: searchParams.get("window") || "all",
    status: searchParams.get("status") || "all",
  }));
  const [page, setPage] = useState(0);

  const [jobs, setJobs] = useState<JobOut[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [hasLoadedOnce, setHasLoadedOnce] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [updatingStatusIds, setUpdatingStatusIds] = useState<Set<string>>(() => new Set());

  const [selectedJobId, setSelectedJobId] = useState<string | null>(
    searchParams.get("jobId")
  );
  const [drawerTab, setDrawerTab] = useState<DrawerTab>(
    searchParams.get("tab") === "overview"
      ? "overview"
      : searchParams.get("tab") === "tailored_resume"
      ? "tailored_resume"
      : searchParams.get("jobId")
      ? "pa_sir"
      : "overview"
  );

  const requestIdRef = useRef(0);

  // v6 ats: Paste any job (also opened from the sidebar via /jobs?paste=1)
  const [pasteOpen, setPasteOpen] = useState(searchParams.get("paste") === "1");
  const urlPaste = searchParams.get("paste");
  useEffect(() => {
    if (urlPaste === "1") setPasteOpen(true);
  }, [urlPaste]);

  // Sync URL query params when navigating while already on /jobs
  const urlJobId = searchParams.get("jobId");
  const urlTab = searchParams.get("tab");
  const urlWindow = searchParams.get("window");
  const urlStatus = searchParams.get("status");

  useEffect(() => {
    if (urlJobId) {
      setSelectedJobId(urlJobId);
      setDrawerTab(
        urlTab === "overview"
          ? "overview"
          : urlTab === "tailored_resume"
          ? "tailored_resume"
          : "pa_sir"
      );
    }
  }, [urlJobId, urlTab]);

  useEffect(() => {
    if (urlWindow || urlStatus) {
      setFilters((prev) => ({
        ...prev,
        window: urlWindow || prev.window,
        status: urlStatus || prev.status,
      }));
      setPage(0);
    }
  }, [urlWindow, urlStatus]);

  const fetchJobs = useCallback(async (f: JobFilters, pageIndex: number) => {
    const reqId = ++requestIdRef.current;
    setLoading(true);
    setError(null);
    try {
      const res = await api.getJobs({
        q: f.q.trim() || undefined,
        work_mode: f.work_mode !== "All" ? f.work_mode : undefined,
        exp_bucket: f.exp_bucket !== "all" ? f.exp_bucket : undefined,
        min_score: f.min_score > 0 ? f.min_score : undefined,
        source: f.source !== "All" ? f.source : undefined,
        window: f.window !== "all" ? f.window : undefined,
        status: f.status !== "all" ? f.status : undefined,
        triage_bucket: f.triage_bucket !== "all" ? f.triage_bucket : undefined,
        opportunity_type: f.opportunity_type !== "all" ? f.opportunity_type : undefined,
        max_applicants: f.low_competition ? 50 : undefined,
        scam: f.hide_scams ? "hide_high" : undefined, // v6 Scam shield
        ghost: f.hide_ghosts ? "hide_likely" : undefined, // v7 Ghost-job signals
        sort_by: f.sort_by !== "score" ? f.sort_by : undefined,
        limit: PAGE_SIZE,
        offset: pageIndex * PAGE_SIZE,
      });
      if (reqId !== requestIdRef.current) return;
      setJobs(res.items ?? []);
      setTotal(res.total ?? 0);
      setHasLoadedOnce(true);
    } catch (e) {
      if (reqId !== requestIdRef.current) return;
      setError(e instanceof Error ? e.message : "Failed to load jobs");
    } finally {
      if (reqId === requestIdRef.current) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      fetchJobs(filters, page);
    }, 180);
    return () => clearTimeout(timer);
  }, [filters, page, fetchJobs]);

  function handleFiltersChange(next: JobFilters) {
    setFilters(next);
    setPage(0);
  }

  function handleReset() {
    setFilters(DEFAULT_FILTERS);
    setPage(0);
    router.replace("/jobs");
  }

  /** Update a row's status; if a status filter is active and the row no longer matches, drop it. */
  function applyLocalStatus(jobId: string, status: JobOut["status"]) {
    const statusFilter = filters.status;
    const leavesFilter = statusFilter !== "all" && statusFilter !== status;
    if (leavesFilter) {
      setJobs((prev) => prev.filter((j) => j.id !== jobId));
      setTotal((t) => Math.max(0, t - 1));
    } else {
      setJobs((prev) => prev.map((j) => (j.id === jobId ? { ...j, status } : j)));
    }
  }

  async function handleStatusChange(
    jobId: string,
    status: "new" | "saved" | "applied" | "dismissed"
  ) {
    setUpdatingStatusIds((prev) => {
      const next = new Set(prev);
      next.add(jobId);
      return next;
    });
    try {
      await api.updateJobStatus(jobId, status);
      applyLocalStatus(jobId, status);
      refreshSummary();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not update job status");
    } finally {
      setUpdatingStatusIds((prev) => {
        const next = new Set(prev);
        next.delete(jobId);
        return next;
      });
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const rangeStart = total === 0 ? 0 : page * PAGE_SIZE + 1;
  const rangeEnd = Math.min(total, (page + 1) * PAGE_SIZE);

  return (
    <div className="mx-auto max-w-[1440px] space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-[#1C1917]">
            Jobs Ledger
          </h1>
          <p className="text-[12.5px] text-[#6B655D]">
            Deduplicated roles scored by Vidhayak Ji. Click any row for JD or PA Sir drafts.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {/* v7 Daftar UI: one file at a time, keyboard first */}
          <Link
            href="/triage"
            className="rounded-[8px] bg-[#1C1917] px-3 py-1.5 text-[12.5px] font-semibold text-[#FFFFFF] hover:opacity-90"
            title="Review new jobs one at a time: A prepare, S save, D dismiss"
          >
            Triage new jobs
          </Link>
          {/* v6 ats: Paste any job */}
          <button
            type="button"
            onClick={() => setPasteOpen(true)}
            className="rounded-[8px] bg-[#E6A82E] px-3 py-1.5 text-[12.5px] font-semibold text-[#1C1917] hover:bg-[#D4961F]"
          >
            + Paste a job
          </button>
          <button
            type="button"
            onClick={() => fetchJobs(filters, page)}
            className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12.5px] font-medium text-[#1C1917] hover:bg-[#EFECE5]"
          >
            Refresh Ledger
          </button>
        </div>
      </div>

      <JobsFilterBar
        filters={filters}
        onChange={handleFiltersChange}
        onReset={handleReset}
        total={total}
      />

      {error && (
        <div className="rounded-[10px] border border-[#F3C6C6] bg-[#FDECEC] px-4 py-2.5 text-[13px] text-[#B42318]">
          {error}
        </div>
      )}

      <JobsTable
        jobs={jobs}
        loading={loading && !hasLoadedOnce}
        refreshing={loading && hasLoadedOnce}
        selectedJobId={selectedJobId}
        updatingStatusIds={updatingStatusIds}
        onSelectJob={(jobId, tab) => {
          setSelectedJobId(jobId);
          setDrawerTab(tab);
        }}
        onStatusChange={handleStatusChange}
        sortBy={filters.sort_by}
        onToggleFitSort={() =>
          handleFiltersChange({ ...filters, sort_by: filters.sort_by === "fit" ? "score" : "fit" })
        }
      />

      {/* Pagination Bar */}
      {total > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] px-4 py-2.5 text-[12.5px]">
          <span className="font-mono text-[#6B655D] tabular-nums">
            Showing {rangeStart}–{rangeEnd} of {total}
          </span>
          <div className="flex items-center gap-2">
            <span className="font-mono text-[11.5px] text-[#9A9389] tabular-nums">
              Page {page + 1} / {totalPages}
            </span>
            <button
              type="button"
              disabled={page <= 0 || loading}
              onClick={() => setPage((p) => Math.max(0, p - 1))}
              className="rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:cursor-not-allowed disabled:opacity-50"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={page + 1 >= totalPages || loading}
              onClick={() => setPage((p) => p + 1)}
              className="rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:cursor-not-allowed disabled:opacity-50"
            >
              Next
            </button>
          </div>
        </div>
      )}

      <JobDrawer
        jobId={selectedJobId}
        initialTab={drawerTab}
        onClose={() => {
          setSelectedJobId(null);
          if (searchParams.get("jobId") || searchParams.get("tab")) {
            const nextParams = new URLSearchParams(searchParams.toString());
            nextParams.delete("jobId");
            nextParams.delete("tab");
            const qs = nextParams.toString();
            router.replace(qs ? `/jobs?${qs}` : "/jobs", { scroll: false });
          }
        }}
        onStatusChanged={(jobId, status) => {
          applyLocalStatus(jobId, status);
          refreshSummary();
        }}
        onDraftGenerated={(jobId) => {
          setJobs((prev) =>
            prev.map((j) => (j.id === jobId ? { ...j, has_draft: true } : j))
          );
        }}
        onResumeTailored={(jobId) => {
          setJobs((prev) =>
            prev.map((j) =>
              j.id === jobId ? { ...j, has_tailored_resume: true } : j
            )
          );
        }}
        onFitScore={(jobId, score) => {
          setJobs((prev) =>
            prev.some((j) => j.id === jobId && j.fit_score !== score)
              ? prev.map((j) => (j.id === jobId ? { ...j, fit_score: score } : j))
              : prev
          );
        }}
      />

      <PasteJobModal
        open={pasteOpen}
        onClose={() => {
          setPasteOpen(false);
          if (searchParams.get("paste")) {
            const nextParams = new URLSearchParams(searchParams.toString());
            nextParams.delete("paste");
            const qs = nextParams.toString();
            router.replace(qs ? `/jobs?${qs}` : "/jobs", { scroll: false });
          }
        }}
        onCreated={(job) => {
          setPasteOpen(false);
          setSelectedJobId(job.id);
          setDrawerTab("overview");
          void fetchJobs(filters, page);
          refreshSummary();
        }}
      />
    </div>
  );
}

export default function JobsPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-[1440px] p-4 text-[13px] text-[#6B655D]">
          Loading Jobs Ledger…
        </div>
      }
    >
      <JobsLedgerContent />
    </Suspense>
  );
}
