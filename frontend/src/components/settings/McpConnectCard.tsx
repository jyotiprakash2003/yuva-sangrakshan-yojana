"use client";

// v6 MCP: "Use YSY inside Claude (MCP)" settings card.
import React, { useCallback, useEffect, useState } from "react";
import { mcpApi, type McpClientId, type McpClientState, type McpStatus } from "@/lib/api";

async function copyText(text: string): Promise<void> {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
  }
}

function CopyBlock({ text, label }: { text: string; label: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5]">
      <div className="flex items-center justify-between gap-2 border-b border-[#ECE8E0] px-3 py-1.5">
        <span className="text-[11.5px] font-medium text-[#6B655D]">{label}</span>
        <button
          type="button"
          onClick={() => {
            void copyText(text).then(() => {
              setCopied(true);
              setTimeout(() => setCopied(false), 1800);
            });
          }}
          className="rounded-[6px] border border-[#E3DFD6] bg-[#FFFFFF] px-2 py-0.5 text-[11.5px] font-medium text-[#1C1917] hover:bg-[#EFECE5] cursor-pointer"
        >
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className="max-h-48 overflow-auto px-3 py-2 font-mono text-[11.5px] leading-relaxed text-[#1C1917] whitespace-pre">
        {text}
      </pre>
    </div>
  );
}

function StatusPill({ state }: { state: McpClientState | undefined }) {
  if (!state) return null;
  if (state.error) {
    return (
      <span className="rounded-full border border-[#F3C6C6] bg-[#FDECEC] px-2 py-0.5 text-[11px] font-medium text-[#B42318]">
        Config unreadable
      </span>
    );
  }
  if (state.conflict) {
    return (
      <span className="rounded-full border border-[#EED9A4] bg-[#FDF6E3] px-2 py-0.5 text-[11px] font-medium text-[#9A6300]">
        Name in use
      </span>
    );
  }
  if (state.connected) {
    return (
      <span className="rounded-full border border-[#C9E8D4] bg-[#EAF6EE] px-2 py-0.5 text-[11px] font-medium text-[#1E7A44]">
        {state.up_to_date === false ? "Connected (update available)" : "Connected"}
      </span>
    );
  }
  return (
    <span className="rounded-full border border-[#E3DFD6] bg-[#FAF9F5] px-2 py-0.5 text-[11px] font-medium text-[#6B655D]">
      Not connected
    </span>
  );
}

const CLIENT_INFO: Record<McpClientId, { name: string; hint: string }> = {
  claude_code: {
    name: "Claude Code",
    hint: "Adds YSY for your user (all projects) with `claude mcp add`. Restart Claude Code sessions to pick it up.",
  },
  antigravity: {
    name: "Antigravity",
    hint: "Adds YSY to Antigravity's mcp_config.json (a backup is kept). Restart Antigravity / agy to pick it up.",
  },
};

export function McpConnectCard() {
  const [status, setStatus] = useState<McpStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setStatus(await mcpApi.getStatus());
      setErr(null);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not load MCP status.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function toggleWrite(next: boolean) {
    setBusy("write");
    setErr(null);
    try {
      const res = await mcpApi.setWriteEnabled(next);
      setStatus((s) => (s ? { ...s, write_enabled: res.write_enabled } : s));
      setMsg(res.write_enabled ? "AI assistants can now make changes." : "Read-only mode is on.");
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not save.");
    } finally {
      setBusy(null);
    }
  }

  async function runAction(client: McpClientId, action: "connect" | "disconnect") {
    setBusy(`${action}:${client}`);
    setErr(null);
    setMsg(null);
    try {
      const res = action === "connect" ? await mcpApi.connect(client) : await mcpApi.disconnect(client);
      setStatus(res.status);
      setMsg(
        action === "connect"
          ? `Connected to ${CLIENT_INFO[client].name}. Restart it, then ask: "What are my top job matches in YSY?"`
          : `Disconnected from ${CLIENT_INFO[client].name}.`
      );
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <section className="rounded-[10px] border border-[#E3DFD6] bg-[#FFFFFF] p-5 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-[#ECE8E0] pb-3">
        <div>
          <h2 className="text-[15px] font-semibold text-[#1C1917]">Use YSY inside Claude (MCP)</h2>
          <p className="text-[12px] text-[#6B655D] mt-0.5">
            Your job hunt, inside Claude. Ask Claude Code, Claude Desktop, Antigravity or Cursor about your
            matches, resume, ATS score and applications. Everything stays on this PC: the assistant starts
            YSY&apos;s local MCP server, which talks only to this app.
          </p>
        </div>
        {msg && (
          <span className="rounded-full bg-[#EAF6EE] px-2.5 py-0.5 text-[11.5px] font-medium text-[#1E7A44]">
            {msg}
          </span>
        )}
      </div>

      {err && (
        <div className="rounded-[8px] border border-[#F3C6C6] bg-[#FDECEC] px-3 py-1.5 text-[12px] text-[#B42318]">
          {err}
        </div>
      )}

      {loading && !status ? (
        <p className="text-[12px] text-[#6B655D]">Checking connections…</p>
      ) : status ? (
        <>
          <label className="flex cursor-pointer items-start gap-2.5 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3 text-[12.5px] text-[#1C1917]">
            <input
              type="checkbox"
              checked={status.write_enabled}
              disabled={busy === "write"}
              onChange={(e) => void toggleWrite(e.target.checked)}
              className="mt-0.5 h-3.5 w-3.5 accent-[#E6A82E]"
            />
            <span>
              <span className="font-semibold">Allow changes</span>
              <span className="block text-[11.5px] text-[#6B655D]">
                {status.write_enabled
                  ? "On: assistants may update application status, tailor resumes, paste jobs and start/stop a hunt. Existing tailored resumes are never overwritten without asking."
                  : "Off (read-only): assistants can read your jobs, profile and scores but can't change anything."}
              </span>
            </span>
          </label>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {(Object.keys(CLIENT_INFO) as McpClientId[]).map((id) => {
              const state = status.clients[id];
              const info = CLIENT_INFO[id];
              const connecting = busy === `connect:${id}`;
              const disconnecting = busy === `disconnect:${id}`;
              return (
                <div key={id} className="space-y-2 rounded-[8px] border border-[#E3DFD6] bg-[#FAF9F5] p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[13px] font-semibold text-[#1C1917]">{info.name}</span>
                    <StatusPill state={state} />
                  </div>
                  <p className="text-[11.5px] text-[#6B655D]">{info.hint}</p>
                  {state?.error && <p className="text-[11.5px] text-[#B42318]">{state.error}</p>}
                  {id === "claude_code" && state && state.cli_found === false && (
                    <p className="text-[11.5px] text-[#9A6300]">
                      Claude Code wasn&apos;t found on this PC. Install it, or run the command below in a terminal.
                    </p>
                  )}
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={busy !== null || Boolean(state?.conflict) || Boolean(state?.error) || (id === "claude_code" && state?.cli_found === false)}
                      onClick={() => void runAction(id, "connect")}
                      className="rounded-[8px] border border-[#D4961F] bg-[#E6A82E] px-3 py-1.5 text-[12px] font-semibold text-[#1C1917] hover:bg-[#D4961F] disabled:cursor-not-allowed disabled:opacity-50 cursor-pointer"
                    >
                      {connecting ? "Connecting…" : state?.connected ? (state.up_to_date === false ? "Update connection" : "Reconnect") : `Connect ${info.name}`}
                    </button>
                    {state?.connected && (
                      <button
                        type="button"
                        disabled={busy !== null}
                        onClick={() => void runAction(id, "disconnect")}
                        className="rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] px-3 py-1.5 text-[12px] font-medium text-[#1C1917] hover:bg-[#EFECE5] disabled:opacity-50 cursor-pointer"
                      >
                        {disconnecting ? "Disconnecting…" : "Disconnect"}
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[13px] font-semibold text-[#1C1917]">Claude Desktop, Cursor and other MCP apps</span>
              <StatusPill state={status.clients.claude_desktop} />
            </div>
            <p className="text-[11.5px] text-[#6B655D]">
              Paste this into the app&apos;s MCP config (Claude Desktop: Settings → Developer → Edit Config; Cursor:
              Settings → MCP), merging it with any servers already there, then restart the app.
            </p>
            <CopyBlock label="MCP server JSON" text={status.desktop_snippet} />
            <CopyBlock label="Claude Code command (terminal)" text={status.claude_code_command} />
          </div>

          <p className="text-[11.5px] text-[#9A9389]">
            Tip: keep YSY open (or minimised in the tray) for live data and actions. With YSY closed, assistants can
            still read a snapshot of your jobs and profile.
          </p>
        </>
      ) : null}
    </section>
  );
}

export default McpConnectCard;
