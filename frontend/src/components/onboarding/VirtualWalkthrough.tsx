"use client";

import React, { useCallback, useEffect, useLayoutEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { ArrowLeft, ArrowRight, Compass, X } from "lucide-react";
import { useOffice } from "@/lib/office-context";

interface TourStep {
  id: string;
  route: string;
  target: string;
  title: string;
  description: string;
  badge: string;
}

const TOUR_STEPS: TourStep[] = [
  {
    id: "office-agents",
    route: "/",
    target: "sidebar-agents",
    title: "Meet Your 3-Agent Career Office",
    badge: "1 · Office Roster",
    description:
      "Vidhayak Ji scores & triages roles, Collector Sahab sweeps job boards & company ATS feeds, and PA Sir writes tailored outreach and modifies your resume for specific JDs. Click any agent here anytime to switch its CLI or API model.",
  },
  {
    id: "tokens-telemetry",
    route: "/",
    target: "home-tokens",
    title: "Today's Hunt at a Glance",
    badge: "2 · Home Office",
    description:
      "See what today's hunt found: new jobs, strong matches, what's waiting for your decision, and the best matches to open first. Token usage sits in the slim strip below. Everything runs locally on your computer.",
  },
  {
    id: "morning-hunt",
    route: "/",
    target: "home-hunt",
    title: "3-Layer Morning Hunt Pipeline",
    badge: "3 · Job & Internship Sweep",
    description:
      "Click Run Morning Hunt anytime to sweep LinkedIn, Indeed, Naukri, Glassdoor, Google Jobs, ATS boards (Greenhouse/Lever/Ashby), and remote feeds for both full-time jobs and internships.",
  },
  {
    id: "ask-me",
    route: "/",
    target: "home-askme",
    title: "Ask Me Triage & Inbox",
    badge: "4 · Human-in-the-Loop",
    description:
      "When Vidhayak Ji finds borderline roles or wants your quick call before shortlisting, they show up here (and in Inbox / Ask Me) for 1-click Prepare application (PA Sir drafts the kit), Save, or Dismiss.",
  },
  {
    id: "jobs-filters",
    route: "/jobs",
    target: "jobs-filters",
    title: "Jobs Ledger & Smart Filters",
    badge: "5 · Filter & Prioritize",
    description:
      "Filter by Jobs vs Internships, Work Mode, Experience, Posted window, and Low Competition (< 50 disclosed applicants) to spot high-response opportunities first.",
  },
  {
    id: "jobs-table",
    route: "/jobs",
    target: "jobs-table",
    title: "PA Sir Workspace & Resume Tailoring",
    badge: "6 · Tailor Resume to JD",
    description:
      "Click any job row to read the clean JD, generate PA Sir's honest fit review & cover letter, or switch to Tailored Resume to modify your resume specifically for that JD and download it as .DOCX or .PDF.",
  },
  {
    id: "profile-memory",
    route: "/profile",
    target: "profile-main",
    title: "Profile, Cities & ATS Watchlist",
    badge: "7 · Your Context",
    description:
      "Keep your resume, preferred cities (including Bhubaneswar/BBSR and Tier-1/2 hubs), PA Sir memory notes, and direct company ATS watchlists up to date here.",
  },
  {
    id: "background-and-bar",
    route: "/settings",
    target: "settings-background",
    title: "Background Tray, Startup & Command Desk",
    badge: "8 · Always-Ready Automation",
    description:
      "Pick your daily hunt time here. Closing the window keeps the office running in the system tray so the hunt still runs on time, and Windows startup keeps it ready after a reboot (you can turn that off here or in Task Manager). Chat with PA Sir anytime from the Command Bar below, and drag its top edge to resize it.",
  },
];

interface RectBox {
  top: number;
  left: number;
  width: number;
  height: number;
}

export function VirtualWalkthrough() {
  const router = useRouter();
  const pathname = usePathname();
  const { walkthroughOpen, closeWalkthrough } = useOffice();

  const [stepIdx, setStepIdx] = useState(0);
  const [targetRect, setTargetRect] = useState<RectBox | null>(null);

  const step = TOUR_STEPS[stepIdx] ?? TOUR_STEPS[0];

  useEffect(() => {
    if (walkthroughOpen) {
      setStepIdx(0);
    }
  }, [walkthroughOpen]);

  // Navigate to the step's route when needed
  useEffect(() => {
    if (!walkthroughOpen || !step) return;
    const onTargetRoute =
      step.route === "/" ? pathname === "/" : pathname.startsWith(step.route);
    if (!onTargetRoute) {
      router.push(step.route);
    }
  }, [walkthroughOpen, step, pathname, router]);

  const measureTarget = useCallback(() => {
    if (!walkthroughOpen || !step) {
      setTargetRect(null);
      return;
    }
    const el = document.querySelector(`[data-tour="${step.target}"]`) as HTMLElement | null;
    if (!el) {
      setTargetRect(null);
      return;
    }
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) {
      setTargetRect(null);
      return;
    }
    // Clamp the spotlight to the part of the target that is actually on screen (and above the
    // bottom command bar), so all four borders stay visible even for tall elements like the jobs table.
    const commandBar = document.querySelector('[data-tour-avoid="command-bar"]') as HTMLElement | null;
    const viewBottom = Math.min(
      window.innerHeight - 8,
      commandBar ? commandBar.getBoundingClientRect().top - 6 : window.innerHeight - 8
    );
    const top = Math.max(8, r.top - 4);
    const left = Math.max(8, r.left - 4);
    const right = Math.min(window.innerWidth - 8, r.right + 4);
    const bottom = Math.min(viewBottom, r.bottom + 4);
    if (bottom - top < 24 || right - left < 24) {
      setTargetRect(null);
      return;
    }
    setTargetRect({ top, left, width: right - left, height: bottom - top });
  }, [walkthroughOpen, step]);

  // Bring the step's target into view once per step (not on every scroll event, which made it jitter)
  useEffect(() => {
    if (!walkthroughOpen || !step) return;
    const t = setTimeout(() => {
      const el = document.querySelector(`[data-tour="${step.target}"]`) as HTMLElement | null;
      el?.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 140);
    return () => clearTimeout(t);
  }, [walkthroughOpen, step, pathname]);

  useLayoutEffect(() => {
    if (!walkthroughOpen) return;
    measureTarget();
    const t1 = setTimeout(measureTarget, 120);
    const t2 = setTimeout(measureTarget, 380);
    window.addEventListener("resize", measureTarget);
    window.addEventListener("scroll", measureTarget, true);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
      window.removeEventListener("resize", measureTarget);
      window.removeEventListener("scroll", measureTarget, true);
    };
  }, [walkthroughOpen, pathname, stepIdx, measureTarget]);

  const handleFinish = useCallback(() => {
    closeWalkthrough();
    if (pathname !== "/") {
      router.push("/");
    }
  }, [closeWalkthrough, pathname, router]);

  useEffect(() => {
    if (!walkthroughOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        handleFinish();
      } else if (e.key === "ArrowRight") {
        if (stepIdx < TOUR_STEPS.length - 1) setStepIdx((i) => i + 1);
        else handleFinish();
      } else if (e.key === "ArrowLeft" && stepIdx > 0) {
        setStepIdx((i) => i - 1);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [walkthroughOpen, stepIdx, handleFinish]);

  if (!walkthroughOpen || !step) return null;

  const isLast = stepIdx === TOUR_STEPS.length - 1;

  // Position floating card cleanly so it never clips off viewport
  const cardWidth = 400;
  let cardStyle: React.CSSProperties = {
    position: "fixed",
    bottom: 24,
    right: 24,
    width: `min(${cardWidth}px, calc(100vw - 32px))`,
    zIndex: 80,
  };

  if (targetRect && typeof window !== "undefined") {
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const spaceBelow = vh - (targetRect.top + targetRect.height);
    const spaceAbove = targetRect.top;
    const preferredLeft = Math.min(
      Math.max(16, targetRect.left),
      Math.max(16, vw - cardWidth - 16)
    );

    if (spaceBelow >= 230) {
      cardStyle = {
        position: "fixed",
        top: targetRect.top + targetRect.height + 12,
        left: preferredLeft,
        width: `min(${cardWidth}px, calc(100vw - 32px))`,
        zIndex: 80,
      };
    } else if (spaceAbove >= 230) {
      cardStyle = {
        position: "fixed",
        bottom: vh - targetRect.top + 12,
        left: preferredLeft,
        width: `min(${cardWidth}px, calc(100vw - 32px))`,
        zIndex: 80,
      };
    } else {
      cardStyle = {
        position: "fixed",
        bottom: 24,
        right: 24,
        width: `min(${cardWidth}px, calc(100vw - 32px))`,
        zIndex: 80,
      };
    }
  }

  return (
    <div
      className="fixed inset-0 z-[70]"
      role="dialog"
      aria-modal="true"
      aria-label="Virtual Office Walkthrough"
    >
      {/* Dimmed backdrop when target isn't yet measured */}
      {!targetRect && (
        <div className="fixed inset-0 bg-[#1C1917]/55 transition-opacity" />
      )}

      {/* Spotlight highlight ring around active UI target */}
      {targetRect && (
        <div
          className="pointer-events-none fixed rounded-[12px] border-2 border-[#E6A82E] transition-all duration-200"
          style={{
            top: targetRect.top,
            left: targetRect.left,
            width: targetRect.width,
            height: targetRect.height,
            boxShadow: "0 0 0 9999px rgba(28, 25, 23, 0.58)",
            zIndex: 75,
          }}
        />
      )}

      {/* Walkthrough Card */}
      <div
        style={cardStyle}
        className="rounded-[12px] border border-[#E6A82E] bg-[#FFFFFF] p-4 shadow-xl"
      >
        <div className="flex items-start justify-between gap-2">
          <div className="inline-flex items-center gap-1.5 rounded-full bg-[#FDF6E3] border border-[#EED9A4] px-2.5 py-0.5 text-[11px] font-semibold text-[#9A6300]">
            <Compass className="h-3 w-3" />
            <span>{step.badge}</span>
          </div>
          <button
            type="button"
            onClick={handleFinish}
            aria-label="Close walkthrough"
            className="rounded-[6px] p-1 text-[#9A9389] hover:bg-[#EFECE5] hover:text-[#1C1917] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <h3 className="mt-2.5 text-[15px] font-semibold text-[#1C1917]">
          {step.title}
        </h3>
        <p className="mt-1.5 text-[12.5px] leading-relaxed text-[#6B655D]">
          {step.description}
        </p>

        {/* Progress dots */}
        <div className="mt-3.5 flex items-center gap-1">
          {TOUR_STEPS.map((s, idx) => (
            <button
              key={s.id}
              type="button"
              aria-label={`Jump to step ${idx + 1}`}
              onClick={() => setStepIdx(idx)}
              className={`h-1.5 rounded-full transition-all cursor-pointer ${
                idx === stepIdx
                  ? "w-5 bg-[#E6A82E]"
                  : idx < stepIdx
                  ? "w-2 bg-[#1E7A44]"
                  : "w-2 bg-[#E3DFD6]"
              }`}
            />
          ))}
          <span className="ml-auto font-mono text-[11px] text-[#9A9389] tabular-nums">
            {stepIdx + 1} / {TOUR_STEPS.length}
          </span>
        </div>

        <div className="mt-3.5 flex items-center justify-between gap-2 border-t border-[#ECE8E0] pt-3">
          <button
            type="button"
            onClick={handleFinish}
            className="text-[12px] font-medium text-[#6B655D] hover:text-[#1C1917] cursor-pointer"
          >
            Skip Tour
          </button>

          <div className="flex items-center gap-2">
            {stepIdx > 0 && (
              <button
                type="button"
                onClick={() => setStepIdx((i) => Math.max(0, i - 1))}
                className="inline-flex items-center gap-1 rounded-[7px] border border-[#E3DFD6] bg-[#FAF9F5] px-2.5 py-1.5 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5] cursor-pointer"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                <span>Back</span>
              </button>
            )}
            <button
              type="button"
              onClick={() => {
                if (isLast) handleFinish();
                else setStepIdx((i) => i + 1);
              }}
              className="inline-flex items-center gap-1 rounded-[7px] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F] cursor-pointer"
            >
              <span>{isLast ? "Finish Tour" : "Next"}</span>
              {!isLast && <ArrowRight className="h-3.5 w-3.5" />}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
