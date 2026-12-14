"use client";

// v7: About YSY, including the "not a government scheme" notice.

import React from "react";
import { useAppVersion } from "@/lib/app-version";
import { AgentAvatar } from "@/components/agents/AgentAvatar";

export function AboutCard() {
  const version = useAppVersion();
  return (
    <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5" aria-label="About YSY">
      <div className="flex items-start gap-3">
        <AgentAvatar agentId="ysy_logo" size="md" />
        <div className="min-w-0">
          <h2 className="text-[15px] font-semibold text-[#1C1917]">About Yuva Sangrakshan Yojana</h2>
          <p className="mt-0.5 text-[12.5px] text-[#6B655D]">
            {version ? `Version ${version} · ` : ""}Free and open source (MIT). Made in Odisha.
          </p>
        </div>
      </div>
      <div className="mt-3 rounded-[8px] border border-[#EED9A4] bg-[#FDF6E3] px-3.5 py-2.5 text-[12.5px] text-[#1C1917]">
        <span className="font-semibold">YSY is an independent open-source project.</span> It is not a government scheme
        and is not affiliated with any government body. It never asks you for money, and real employers never charge you to
        get a job.
      </div>
      <p className="mt-2.5 text-[12px] text-[#6B655D]">
        {"Skill vocabulary uses information from the O*NET 31.0 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license (O*NET is a trademark of USDOL/ETA). This service uses the ESCO classification of the European Commission."}
      </p>
      <p className="mt-2.5 text-[12px] text-[#6B655D]">
        Collector Sahab, Vidhayak Ji, PA Sir and Lokpal are fictional characters. Your resume, jobs and applications stay on
        this computer.{" "}
        <a
          href="https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana"
          target="_blank"
          rel="noopener noreferrer"
          className="font-medium text-[#9A6300] hover:underline"
        >
          Source code on GitHub ↗
        </a>
      </p>
    </section>
  );
}
