"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ChevronDown,
  ChevronUp,
  ExternalLink,
  GripHorizontal,
  Loader2,
  Maximize2,
  MessageSquare,
  Minimize2,
  Send,
} from "lucide-react";
import { useOffice } from "@/lib/office-context";
import { AgentAvatar } from "@/components/agents/AgentAvatar";
import { ChatMarkdown } from "@/components/layout/ChatMarkdown";
import type { ChatMessage } from "@/lib/types";

function isUserMessage(msg: ChatMessage): boolean {
  return msg.sender === "user" || msg.role === "user";
}

function getAgentIdForMessage(msg: ChatMessage): "pa_sir" | "vidhayak_ji" {
  if (
    msg.sender === "vidhayak_ji" ||
    msg.agent_id === "vidhayak_ji" ||
    msg.target_agent_id === "vidhayak_ji"
  ) {
    return "vidhayak_ji";
  }
  return "pa_sir";
}

const CHAT_HEIGHT_KEY = "ysy_chat_height";
const CHAT_MIN_HEIGHT = 160;
const CHAT_DEFAULT_HEIGHT = 280;

/** Tallest the message area may get: leave room for the top bar, chat header and input row. */
function maxChatHeight(): number {
  if (typeof window === "undefined") return 640;
  return Math.max(CHAT_MIN_HEIGHT, window.innerHeight - 230);
}

function clampChatHeight(h: number): number {
  return Math.round(Math.min(maxChatHeight(), Math.max(CHAT_MIN_HEIGHT, h)));
}

export function BottomCommandBar() {
  const {
    agents,
    chatOpen,
    setChatOpen,
    chatTarget,
    setChatTarget,
    chatMessages,
    chatSending,
    sendChat,
  } = useOffice();

  const [input, setInput] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Resizable chat: drag the handle on the top edge, double-click it (or use the button) to maximize.
  const [chatHeight, setChatHeight] = useState(CHAT_DEFAULT_HEIGHT);
  const [maximized, setMaximized] = useState(false);
  const [resizing, setResizing] = useState(false);
  const dragRef = useRef<{ startY: number; startHeight: number } | null>(null);

  useEffect(() => {
    try {
      const saved = Number(window.localStorage.getItem(CHAT_HEIGHT_KEY));
      if (Number.isFinite(saved) && saved > 0) setChatHeight(clampChatHeight(saved));
    } catch {
      // storage unavailable: keep default
    }
    const onResize = () => setChatHeight((h) => clampChatHeight(h));
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  const persistHeight = useCallback((h: number) => {
    try {
      window.localStorage.setItem(CHAT_HEIGHT_KEY, String(h));
    } catch {
      // ignore
    }
  }, []);

  const effectiveHeight = maximized ? maxChatHeight() : chatHeight;

  const onHandlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    dragRef.current = { startY: e.clientY, startHeight: effectiveHeight };
    setMaximized(false);
    setResizing(true);
  };

  const onHandlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const drag = dragRef.current;
    if (!drag) return;
    // Dragging up (smaller clientY) makes the chat taller
    setChatHeight(clampChatHeight(drag.startHeight + (drag.startY - e.clientY)));
  };

  const onHandlePointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!dragRef.current) return;
    dragRef.current = null;
    setResizing(false);
    try {
      e.currentTarget.releasePointerCapture(e.pointerId);
    } catch {
      // already released
    }
    setChatHeight((h) => {
      persistHeight(h);
      return h;
    });
  };

  const onHandleKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const step = e.shiftKey ? 80 : 24;
    if (e.key === "ArrowUp" || e.key === "ArrowDown") {
      e.preventDefault();
      setMaximized(false);
      const next = clampChatHeight(effectiveHeight + (e.key === "ArrowUp" ? step : -step));
      setChatHeight(next);
      persistHeight(next);
    }
  };

  useEffect(() => {
    if (chatOpen && scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [chatOpen, chatMessages, chatSending]);

  // Auto-resize textarea smoothly up to 96px
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 96)}px`;
  }, [input]);

  // Collapse drawer on Escape
  useEffect(() => {
    if (!chatOpen) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setChatOpen(false);
      }
    };
    document.addEventListener("keydown", handleEsc);
    return () => document.removeEventListener("keydown", handleEsc);
  }, [chatOpen, setChatOpen]);

  const targetAgent = agents.find((a) => a.id === chatTarget);

  const handleSubmit = async () => {
    const trimmed = input.trim();
    if (!trimmed || chatSending) return;
    setInput("");
    await sendChat(trimmed);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void handleSubmit();
    } else if (e.key === "Escape" && chatOpen) {
      e.preventDefault();
      setChatOpen(false);
    }
  };

  return (
    <div className="shrink-0 border-t border-[#E3DFD6] bg-[#FAF9F5]" data-tour-avoid="command-bar">
      {/* Expandable Chat History Drawer */}
      {chatOpen && (
        <div className="border-b border-[#ECE8E0] bg-[#FFFFFF]">
          {/* Resize handle: drag to resize, double-click to maximize/restore, arrow keys when focused */}
          <div
            role="separator"
            aria-orientation="horizontal"
            aria-label="Resize chat. Drag, or use the up and down arrow keys."
            aria-valuemin={CHAT_MIN_HEIGHT}
            aria-valuemax={maxChatHeight()}
            aria-valuenow={effectiveHeight}
            tabIndex={0}
            onPointerDown={onHandlePointerDown}
            onPointerMove={onHandlePointerMove}
            onPointerUp={onHandlePointerUp}
            onPointerCancel={onHandlePointerUp}
            onDoubleClick={() => setMaximized((m) => !m)}
            onKeyDown={onHandleKeyDown}
            className={`group flex h-2.5 cursor-ns-resize touch-none select-none items-center justify-center bg-[#FAF9F5] hover:bg-[#F3E7C7] focus:bg-[#F3E7C7] focus:outline-none ${
              resizing ? "bg-[#F3E7C7]" : ""
            }`}
          >
            <GripHorizontal
              className={`h-3 w-5 ${resizing ? "text-[#9A6300]" : "text-[#C9C2B6] group-hover:text-[#9A6300]"}`}
            />
          </div>
          {/* Drawer Header */}
          <div className="px-4 py-2 border-b border-[#ECE8E0] bg-[#FAF9F5] flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AgentAvatar
                agentId={chatTarget}
                status={targetAgent?.status}
                size="xs"
              />
              <span className="text-[12.5px] font-semibold text-[#1C1917]">
                {chatTarget === "pa_sir" ? "PA Sir" : "Vidhayak Ji"}
              </span>
              <span className="text-[11px] text-[#9A9389]">
                · Office Command Desk
              </span>
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => setMaximized((m) => !m)}
                aria-label={maximized ? "Restore chat size" : "Maximize chat"}
                title={maximized ? "Restore size" : "Maximize"}
                className="inline-flex items-center rounded-[6px] p-1 text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917] cursor-pointer"
              >
                {maximized ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
              </button>
              <button
                type="button"
                onClick={() => setChatOpen(false)}
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-[6px] text-[11.5px] text-[#6B655D] hover:bg-[#EFECE5] hover:text-[#1C1917] cursor-pointer"
              >
                <span>Collapse</span>
                <ChevronDown className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          {/* Messages List */}
          <div
            ref={scrollRef}
            style={{ height: effectiveHeight }}
            className={`overflow-y-auto px-4 py-3 space-y-3 bg-[#F5F3EE] ${
              resizing ? "" : "transition-[height] duration-150"
            }`}
          >
            {chatMessages.length === 0 ? (
              <div className="text-center py-6 text-[12.5px] text-[#6B655D]">
                Ask{" "}
                <span className="font-semibold text-[#1C1917]">
                  {chatTarget === "pa_sir" ? "PA Sir" : "Vidhayak Ji"}
                </span>{" "}
                about today&apos;s jobs, draft outreach, or triage priorities.
              </div>
            ) : (
              chatMessages.map((msg) => {
                const fromUser = isUserMessage(msg);
                const speakerId = getAgentIdForMessage(msg);
                const isErrorMsg = msg.id.startsWith("err-");
                const userTargetLabel =
                  msg.target_agent_id === "vidhayak_ji"
                    ? "To Vidhayak Ji"
                    : msg.target_agent_id === "pa_sir"
                    ? "To PA Sir"
                    : null;

                return (
                  <div
                    key={msg.id}
                    className={`flex gap-2.5 ${
                      fromUser ? "justify-end" : "justify-start"
                    }`}
                  >
                    {!fromUser && (
                      <AgentAvatar
                        agentId={speakerId}
                        status={isErrorMsg ? "error" : undefined}
                        size="xs"
                        className="mt-0.5"
                      />
                    )}

                    <div
                      className={`max-w-[78%] rounded-[10px] px-3 py-2 border text-[13px] leading-relaxed ${
                        fromUser
                          ? "bg-[#FDF6E3] border-[#E6A82E] text-[#1C1917]"
                          : isErrorMsg
                          ? "bg-[#FDECEC] border-[#F6C8C5] text-[#B42318]"
                          : "bg-[#FFFFFF] border-[#E3DFD6] text-[#1C1917]"
                      }`}
                    >
                      {fromUser && userTargetLabel && (
                        <div className="text-[10.5px] font-medium text-[#9A6300] mb-0.5">
                          {userTargetLabel}
                        </div>
                      )}

                      {!fromUser && (
                        <div
                          className={`text-[11px] font-semibold mb-0.5 ${
                            isErrorMsg ? "text-[#B42318]" : "text-[#6B655D]"
                          }`}
                        >
                          {speakerId === "vidhayak_ji"
                            ? "Vidhayak Ji"
                            : "PA Sir"}
                        </div>
                      )}

                      {fromUser || isErrorMsg ? (
                        <div className="whitespace-pre-wrap break-words">
                          {msg.content}
                        </div>
                      ) : (
                        <ChatMarkdown content={msg.content} />
                      )}

                      {/* Cited Job Links */}
                      {msg.cited_jobs && msg.cited_jobs.length > 0 && (
                        <div className="mt-2 pt-2 border-t border-[#ECE8E0] flex flex-wrap gap-1.5">
                          {msg.cited_jobs.map((job) => {
                            const targetTab =
                              speakerId === "pa_sir" &&
                              msg.content.toLowerCase().includes("tailored resume")
                                ? "&tab=tailored_resume"
                                : "";
                            return (
                              <Link
                                key={job.id}
                                href={`/jobs?jobId=${encodeURIComponent(job.id)}${targetTab}`}
                                onClick={() => setChatOpen(false)}
                                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-[6px] bg-[#FAF9F5] hover:bg-[#EFECE5] border border-[#E3DFD6] text-[11px] font-medium text-[#1C1917]"
                              >
                                <span className="truncate max-w-[180px]">
                                  {job.title} · {job.company}
                                </span>
                                <span className="font-mono text-[#9A6300]">
                                  {job.match_score}%
                                </span>
                                <ExternalLink className="w-3 h-3 text-[#9A9389]" />
                              </Link>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })
            )}

            {chatSending && (
              <div className="flex items-center gap-2 text-[12px] text-[#6B655D]">
                <AgentAvatar agentId={chatTarget} status="working" size="xs" />
                <Loader2 className="w-3.5 h-3.5 animate-spin text-[#9A6300]" />
                <span>
                  {chatTarget === "pa_sir" ? "PA Sir" : "Vidhayak Ji"} is
                  writing a response...
                </span>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Pinned Command Input Row */}
      <div className="px-4 py-2.5 flex items-end gap-2.5">
        {/* Target Agent Switcher */}
        <div className="flex items-center rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] p-0.5 shrink-0">
          {(
            [
              { id: "pa_sir", label: "PA Sir" },
              { id: "vidhayak_ji", label: "Vidhayak Ji" },
            ] as const
          ).map((opt) => {
            const active = chatTarget === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => setChatTarget(opt.id)}
                className={`inline-flex items-center gap-1.5 px-2 py-1 rounded-[6px] text-[12px] font-medium transition-colors cursor-pointer ${
                  active
                    ? "bg-[#FDF6E3] text-[#1C1917] border border-[#E6A82E]"
                    : "text-[#6B655D] hover:bg-[#EFECE5] border border-transparent"
                }`}
              >
                <AgentAvatar agentId={opt.id} size="xs" />
                <span className="hidden sm:inline">{opt.label}</span>
              </button>
            );
          })}
        </div>

        {/* Textarea Input */}
        <div className="flex-1 flex items-end rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] focus-within:border-[#E6A82E] px-3 py-1.5">
          <textarea
            ref={textareaRef}
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={`Ask ${
              chatTarget === "pa_sir" ? "PA Sir" : "Vidhayak Ji"
            } anything... (Enter to send, Shift+Enter for newline)`}
            className="w-full resize-none bg-transparent text-[13px] text-[#1C1917] placeholder:text-[#9A9389] focus:outline-none max-h-[96px] overflow-y-auto leading-[1.45]"
          />
        </div>

        {/* Drawer Toggle */}
        <button
          type="button"
          onClick={() => setChatOpen(!chatOpen)}
          className="inline-flex items-center gap-1.5 px-2.5 py-2 rounded-[8px] border border-[#E3DFD6] bg-[#FFFFFF] hover:bg-[#EFECE5] text-[#6B655D] hover:text-[#1C1917] text-[12px] font-medium shrink-0 cursor-pointer"
          title={chatOpen ? "Collapse conversation" : "Expand conversation"}
        >
          <MessageSquare className="w-3.5 h-3.5" />
          <span className="font-mono text-[11px]">{chatMessages.length}</span>
          {chatOpen ? (
            <ChevronDown className="w-3.5 h-3.5" />
          ) : (
            <ChevronUp className="w-3.5 h-3.5" />
          )}
        </button>

        {/* Send Button */}
        <button
          type="button"
          onClick={() => void handleSubmit()}
          disabled={chatSending || !input.trim()}
          className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-[8px] bg-[#E6A82E] hover:bg-[#D4961F] text-[#1C1917] font-semibold text-[12.5px] border border-[#D4961F] disabled:opacity-50 shrink-0 cursor-pointer"
        >
          {chatSending ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
          ) : (
            <Send className="w-3.5 h-3.5" />
          )}
          <span className="hidden sm:inline">Send</span>
        </button>
      </div>
    </div>
  );
}
