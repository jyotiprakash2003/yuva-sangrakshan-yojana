"use client";

import React, { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useOffice } from "@/lib/office-context";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";
import { BottomCommandBar } from "./BottomCommandBar";
import { AgentAvatar } from "@/components/agents/AgentAvatar";
import { VirtualWalkthrough } from "@/components/onboarding/VirtualWalkthrough";
import { UpdateBanner } from "./UpdateBanner"; // v6.1.0 in-app updates

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { authUser, authLoading, startWalkthrough } = useOffice();

  const isWelcome = pathname.startsWith("/welcome");
  const isOnboarding = pathname.startsWith("/onboarding");

  useEffect(() => {
    if (authLoading) return;
    if (!authUser) {
      if (!isOnboarding) router.replace("/onboarding");
      return;
    }
    if (isWelcome) {
      router.replace(authUser.onboarding_completed ? "/" : "/onboarding");
      return;
    }
    if (!authUser.onboarding_completed && !isOnboarding) {
      router.replace("/onboarding");
    }
  }, [authLoading, authUser, isWelcome, isOnboarding, router]);

  useEffect(() => {
    if (authLoading || !authUser?.onboarding_completed || isOnboarding || isWelcome) return;
    try {
      if (window.localStorage.getItem("ysy_walkthrough_pending") === "1") {
        window.localStorage.removeItem("ysy_walkthrough_pending");
        startWalkthrough();
      }
    } catch {
      // ignore storage errors
    }
  }, [authLoading, authUser, isOnboarding, isWelcome, startWalkthrough]);

  if (isWelcome) {
    return (
      <div className="h-screen w-full overflow-y-auto bg-[#F5F3EE] text-[#1C1917]">
        {children}
      </div>
    );
  }

  // Gate /onboarding until authUser is confirmed to prevent unauthenticated flash
  if (isOnboarding) {
    if (authLoading || !authUser) {
      return (
        <div className="flex h-screen w-screen items-center justify-center bg-[#F5F3EE] text-[#1C1917]">
          <div className="flex flex-col items-center gap-3 rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] px-6 py-5">
            <AgentAvatar agentId="ysy_logo" size="md" status="working" />
            <div className="text-[13px] font-medium text-[#6B655D]">
              Opening your career office...
            </div>
          </div>
        </div>
      );
    }
    return (
      <div className="h-screen w-full overflow-y-auto bg-[#F5F3EE] text-[#1C1917]">
        {children}
      </div>
    );
  }

  if (authLoading || !authUser || !authUser.onboarding_completed) {
    return (
      <div className="flex h-screen w-screen items-center justify-center bg-[#F5F3EE] text-[#1C1917]">
        <div className="flex flex-col items-center gap-3 rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] px-6 py-5">
          <AgentAvatar agentId="ysy_logo" size="md" status="working" />
          <div className="text-[13px] font-medium text-[#6B655D]">
            Opening your career office...
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#F5F3EE] text-[#1C1917]">
      {/* Zone 1: Fixed 248px Left Sidebar */}
      <Sidebar />

      {/* Zone 2 & 3: Top Bar + Scrollable Workspace + Pinned Command Bar */}
      <div className="flex-1 flex flex-col min-w-0 h-screen overflow-hidden">
        <TopBar />
        <UpdateBanner />
        <main className="flex-1 overflow-y-auto bg-[#F5F3EE]">
          <div className="mx-auto w-full max-w-[1440px] px-5 py-5">
            {children}
          </div>
        </main>
        <BottomCommandBar />
      </div>
      <VirtualWalkthrough />
    </div>
  );
}
