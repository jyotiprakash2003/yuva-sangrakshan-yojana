"use client";

import React, { useState } from "react";
import { Check, Copy, ExternalLink, RefreshCw, Terminal, X, Zap } from "lucide-react";
import type { CLIProvider, HarnessStatusResponse } from "@/lib/types";

interface CliInstallGuideModalProps {
  open: boolean;
  onClose: () => void;
  harnessStatus: HarnessStatusResponse | null;
  onRedetect: () => Promise<void>;
  onSwitchAll?: (provider: CLIProvider) => Promise<void>;
  switchingProvider?: CLIProvider | null;
}

function CopyCmdBox({ command }: { command: string }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(command);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = command;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  return (
    <div className="flex items-center justify-between gap-2 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] px-3 py-2">
      <code className="overflow-x-auto font-mono text-[12px] text-[#1C1917] whitespace-nowrap">
        {command}
      </code>
      <button
        type="button"
        onClick={() => void copy()}
        className="shrink-0 inline-flex items-center gap-1 rounded-[6px] border border-[#E3DFD6] bg-[#FFFFFF] px-2.5 py-1 text-[11.5px] font-medium text-[#1C1917] hover:bg-[#EFECE5] cursor-pointer"
      >
        {copied ? (
          <>
            <Check className="h-3.5 w-3.5 text-[#1E7A44]" />
            <span>Copied</span>
          </>
        ) : (
          <>
            <Copy className="h-3.5 w-3.5 text-[#6B655D]" />
            <span>Copy</span>
          </>
        )}
      </button>
    </div>
  );
}

export function CliInstallGuideModal({
  open,
  onClose,
  harnessStatus,
  onRedetect,
  onSwitchAll,
  switchingProvider,
}: CliInstallGuideModalProps) {
  const [tab, setTab] = useState<"antigravity" | "claude_code">("antigravity");
  const [checking, setChecking] = useState(false);

  if (!open) return null;

  const isAgy = tab === "antigravity";
  const statusObj = isAgy ? harnessStatus?.antigravity : harnessStatus?.claude_code;
  const ready = Boolean(statusObj?.installed);

  const handleRedetect = async () => {
    setChecking(true);
    try {
      await onRedetect();
    } finally {
      setChecking(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#1C1917]/35 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="How to install Antigravity CLI or Claude Code"
      onClick={onClose}
    >
      <div
        className="w-full max-w-[660px] max-h-[90vh] overflow-y-auto rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF]"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-3 border-b border-[#ECE8E0] bg-[#FAF9F5] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF]">
              <Terminal className="h-4 w-4 text-[#9A6300]" />
            </div>
            <div>
              <h2 className="text-[15.5px] font-semibold text-[#1C1917]">
                Install Antigravity CLI or Claude Code on Windows
              </h2>
              <p className="text-[12px] text-[#6B655D]">
                Use your Google AI or Claude account directly instead of paying per-token API limits.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close CLI install guide"
            className="rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] p-1.5 text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-4 p-5">
          {/* Why switch callout */}
          <div className="rounded-[8px] border border-[#EED9A4] bg-[#FDF6E3] px-3.5 py-2.5 text-[12.5px] text-[#1C1917]">
            <strong className="text-[#9A6300]">Why install a local CLI?</strong> Free-tier API keys can hit daily quotas during big daily hunts. Once <code className="font-mono">agy</code> or <code className="font-mono">claude</code> is installed, Vidhayak Ji and PA Sir run locally via your signed-in account — with zero pop-up terminal windows.
          </div>

          {/* Tabs */}
          <div className="grid grid-cols-2 gap-2 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-1">
            <button
              type="button"
              onClick={() => setTab("antigravity")}
              className={`rounded-[6px] px-3 py-2 text-[12.5px] font-semibold transition-colors cursor-pointer flex items-center justify-between ${
                isAgy
                  ? "bg-[#FFFFFF] text-[#1C1917] border border-[#E3DFD6]"
                  : "text-[#6B655D] hover:text-[#1C1917] border border-transparent"
              }`}
            >
              <span>Antigravity CLI (agy)</span>
              <span
                className={`rounded-full px-2 py-0.5 text-[10.5px] ${
                  harnessStatus?.antigravity.installed
                    ? "bg-[#EAF6EE] text-[#1E7A44]"
                    : "bg-[#EFECE5] text-[#6B655D]"
                }`}
              >
                {harnessStatus?.antigravity.installed ? "Ready" : "Not installed"}
              </span>
            </button>

            <button
              type="button"
              onClick={() => setTab("claude_code")}
              className={`rounded-[6px] px-3 py-2 text-[12.5px] font-semibold transition-colors cursor-pointer flex items-center justify-between ${
                !isAgy
                  ? "bg-[#FFFFFF] text-[#1C1917] border border-[#E3DFD6]"
                  : "text-[#6B655D] hover:text-[#1C1917] border border-transparent"
              }`}
            >
              <span>Claude Code (claude)</span>
              <span
                className={`rounded-full px-2 py-0.5 text-[10.5px] ${
                  harnessStatus?.claude_code.installed
                    ? "bg-[#EAF6EE] text-[#1E7A44]"
                    : "bg-[#EFECE5] text-[#6B655D]"
                }`}
              >
                {harnessStatus?.claude_code.installed ? "Ready" : "Not installed"}
              </span>
            </button>
          </div>

          {/* 3 Steps */}
          <div className="space-y-3">
            <div className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] p-3.5 space-y-2">
              <div className="text-[13px] font-semibold text-[#1C1917]">
                Step 1 — Open Windows PowerShell and run the official installer
              </div>
              <p className="text-[12px] text-[#6B655D]">
                Press the <kbd className="rounded border border-[#E3DFD6] bg-[#FAF9F5] px-1.5 py-0.5 font-mono text-[11px]">Win</kbd> key, type <code className="font-mono">PowerShell</code>, open it, paste this command, and press Enter:
              </p>
              <CopyCmdBox
                command={
                  isAgy
                    ? "irm https://antigravity.google/cli/install.ps1 | iex"
                    : "irm https://claude.ai/install.ps1 | iex"
                }
              />
              {!isAgy && (
                <div className="pt-1 space-y-1">
                  <div className="text-[11.5px] text-[#6B655D]">Or install via WinGet:</div>
                  <CopyCmdBox command="winget install Anthropic.ClaudeCode" />
                </div>
              )}
            </div>

            <div className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] p-3.5 space-y-2">
              <div className="text-[13px] font-semibold text-[#1C1917]">
                Step 2 — Open a fresh PowerShell window and sign in once
              </div>
              <p className="text-[12px] text-[#6B655D]">
                {isAgy
                  ? "Close PowerShell, open a new window so PATH reloads, run `agy`, and complete Google sign-in."
                  : "Close PowerShell, open a new window so PATH reloads, run `claude`, and complete Claude account sign-in."}
              </p>
              <CopyCmdBox command={isAgy ? "agy --version" : "claude --version"} />
            </div>

            <div className="rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3.5 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-[13px] font-semibold text-[#1C1917]">
                    Step 3 — Re-detect &amp; Switch all 3 agents in one click
                  </div>
                  <div className="text-[12px] text-[#6B655D]">
                    {ready
                      ? `Detected cleanly (${statusObj?.version || "Ready"}).`
                      : "Still showing Not installed? Re-check after Step 2 completes."}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void handleRedetect()}
                    disabled={checking}
                    className="inline-flex items-center gap-1.5 rounded-[7px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-60 cursor-pointer"
                  >
                    <RefreshCw className={`h-3.5 w-3.5 ${checking ? "animate-spin" : ""}`} />
                    <span>{checking ? "Checking…" : "Re-detect CLIs"}</span>
                  </button>

                  {onSwitchAll && (
                    <button
                      type="button"
                      disabled={!ready || Boolean(switchingProvider)}
                      onClick={() => void onSwitchAll(tab)}
                      className="inline-flex items-center gap-1.5 rounded-[7px] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:cursor-not-allowed disabled:opacity-50 cursor-pointer"
                    >
                      <Zap className="h-3.5 w-3.5" />
                      <span>
                        {switchingProvider === tab
                          ? "Switching…"
                          : isAgy
                          ? "Switch All → agy"
                          : "Switch All → claude"}
                      </span>
                    </button>
                  )}
                </div>
              </div>
            </div>
          </div>

          {/* Official Docs link */}
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#ECE8E0] pt-3 text-[12px] text-[#6B655D]">
            <a
              href={
                isAgy
                  ? "https://antigravity.google/docs/getting-started"
                  : "https://code.claude.com/docs/en/overview"
              }
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 font-medium text-[#9A6300] hover:underline"
            >
              <span>{isAgy ? "Official Antigravity Docs" : "Official Claude Code Docs"}</span>
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
            <span>Tip: Binary overrides can also be pasted in Global Harness Settings.</span>
          </div>
        </div>
      </div>
    </div>
  );
}
