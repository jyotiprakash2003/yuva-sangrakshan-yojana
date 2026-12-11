"use client";

import React, { useEffect, useState } from "react";

export interface AgentAvatarProps {
  agentId: "vidhayak_ji" | "collector_sahab" | "pa_sir" | "ysy_logo" | "lokpal"; // v7: Lokpal
  status?: "sleeping" | "working" | "attention" | "error";
  size?: "xs" | "sm" | "md" | "lg";
  className?: string;
}

const AVATAR_SRC_MAP: Record<AgentAvatarProps["agentId"], string> = {
  ysy_logo: "/avatars/ysy-logo.png",
  vidhayak_ji: "/avatars/vidhayak-ji.png",
  collector_sahab: "/avatars/collector-sahab.png",
  pa_sir: "/avatars/pa-sir.png",
  lokpal: "/avatars/lokpal.png", // v7
};

const AVATAR_ALT_MAP: Record<AgentAvatarProps["agentId"], string> = {
  ysy_logo: "Yuva Sangrakshan Yojana",
  vidhayak_ji: "Vidhayak Ji",
  collector_sahab: "Collector Sahab",
  pa_sir: "PA Sir",
  lokpal: "Lokpal", // v7
};

const SIZE_CONFIG: Record<
  NonNullable<AgentAvatarProps["size"]>,
  { box: string; px: number; pip: string; zText: string }
> = {
  xs: { box: "w-6 h-6 rounded-[6px]", px: 24, pip: "w-2 h-2", zText: "text-[8px]" },
  sm: { box: "w-8 h-8 rounded-[7px]", px: 32, pip: "w-2.5 h-2.5", zText: "text-[9px]" },
  md: { box: "w-10 h-10 rounded-[8px]", px: 40, pip: "w-2.5 h-2.5", zText: "text-[10px]" },
  lg: { box: "w-13 h-13 rounded-[10px]", px: 52, pip: "w-3 h-3", zText: "text-[11px]" },
};

function PixelFallbackSvg({
  agentId,
  sizePx,
}: {
  agentId: AgentAvatarProps["agentId"];
  sizePx: number;
}) {
  const palette: Record<
    AgentAvatarProps["agentId"],
    { bg: string; hat: string; face: string; coat: string; accent: string }
  > = {
    ysy_logo: {
      bg: "#FDF6E3",
      hat: "#E6A82E",
      face: "#1C1917",
      coat: "#D4961F",
      accent: "#FFFFFF",
    },
    vidhayak_ji: {
      bg: "#FEF3DC",
      hat: "#9A6300",
      face: "#E8C39E",
      coat: "#FFFFFF",
      accent: "#E6A82E",
    },
    collector_sahab: {
      bg: "#EAF6EE",
      hat: "#1E7A44",
      face: "#E2BA94",
      coat: "#4A5D4E",
      accent: "#E6A82E",
    },
    pa_sir: {
      bg: "#EAF2FB",
      hat: "#1D4E89",
      face: "#E8C39E",
      coat: "#3B5978",
      accent: "#FFFFFF",
    },
    lokpal: {
      bg: "#7E688E",
      hat: "#F2EEE4",
      face: "#C98A5E",
      coat: "#4B4650",
      accent: "#F2EEE4",
    },
  };

  const c = palette[agentId];

  if (agentId === "ysy_logo") {
    return (
      <svg
        width={sizePx}
        height={sizePx}
        viewBox="0 0 16 16"
        shapeRendering="crispEdges"
        className="w-full h-full pixel-art"
        aria-hidden="true"
      >
        <rect width="16" height="16" fill={c.bg} />
        <rect x="2" y="2" width="12" height="12" fill={c.hat} />
        <rect x="3" y="3" width="10" height="10" fill={c.coat} />
        <rect x="4" y="4" width="8" height="8" fill={c.bg} />
        <rect x="5" y="5" width="2" height="2" fill={c.face} />
        <rect x="9" y="5" width="2" height="2" fill={c.face} />
        <rect x="7" y="7" width="2" height="4" fill={c.face} />
      </svg>
    );
  }

  return (
    <svg
      width={sizePx}
      height={sizePx}
      viewBox="0 0 16 16"
      shapeRendering="crispEdges"
      className="w-full h-full pixel-art"
      aria-hidden="true"
    >
      <rect width="16" height="16" fill={c.bg} />
      {/* Cap / hair */}
      <rect x="4" y="2" width="8" height="3" fill={c.hat} />
      {/* Face */}
      <rect x="4" y="5" width="8" height="5" fill={c.face} />
      {/* Eyes */}
      <rect x="5" y="6" width="2" height="1" fill="#1C1917" />
      <rect x="9" y="6" width="2" height="1" fill="#1C1917" />
      {/* Smile / moustache */}
      <rect x="6" y="8" width="4" height="1" fill="#6B655D" />
      {/* Coat / shoulders */}
      <rect x="3" y="10" width="10" height="5" fill={c.coat} />
      {/* Tie / badge */}
      <rect x="7" y="10" width="2" height="4" fill={c.accent} />
    </svg>
  );
}

export function AgentAvatar({
  agentId,
  status,
  size = "md",
  className = "",
}: AgentAvatarProps) {
  const [imgFailed, setImgFailed] = useState(false);
  const cfg = SIZE_CONFIG[size];

  useEffect(() => {
    setImgFailed(false);
  }, [agentId]);

  const ringClass =
    status === "attention"
      ? "ring-2 ring-[#E6A82E] border-[#E6A82E]"
      : status === "error"
      ? "ring-2 ring-[#D92D20] border-[#D92D20]"
      : "border-[#E3DFD6]";

  const stateClass =
    status === "working"
      ? "ysy-pixel-working"
      : status === "sleeping"
      ? "opacity-90 saturate-[0.85]"
      : "";

  return (
    <div
      className={`relative inline-flex shrink-0 items-center justify-center select-none ${cfg.box} border bg-[#FAF9F5] ${ringClass} ${className}`}
      title={AVATAR_ALT_MAP[agentId]}
    >
      <div
        className={`w-full h-full overflow-hidden rounded-[inherit] flex items-center justify-center ${stateClass}`}
      >
        {imgFailed ? (
          <PixelFallbackSvg agentId={agentId} sizePx={cfg.px} />
        ) : (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={AVATAR_SRC_MAP[agentId]}
            alt={AVATAR_ALT_MAP[agentId]}
            width={cfg.px}
            height={cfg.px}
            onError={() => setImgFailed(true)}
            className="w-full h-full object-cover pixel-art block"
            draggable={false}
          />
        )}
      </div>

      {/* Working live green corner pip */}
      {status === "working" && (
        <span
          className={`absolute -bottom-0.5 -right-0.5 ${cfg.pip} rounded-full bg-[#22A055] border-2 border-[#FFFFFF]`}
          aria-label="Working"
        />
      )}

      {/* Attention amber corner pip */}
      {status === "attention" && (
        <span
          className={`absolute -bottom-0.5 -right-0.5 ${cfg.pip} rounded-full bg-[#E6A82E] border-2 border-[#FFFFFF]`}
          aria-label="Needs attention"
        />
      )}

      {/* Error red corner pip */}
      {status === "error" && (
        <span
          className={`absolute -bottom-0.5 -right-0.5 ${cfg.pip} rounded-full bg-[#D92D20] border-2 border-[#FFFFFF]`}
          aria-label="Error"
        />
      )}

      {/* Sleeping stepped zZ badge */}
      {status === "sleeping" && (
        <span
          className={`ysy-pixel-zzz pointer-events-none absolute -top-1.5 -right-1.5 font-mono font-bold leading-none px-1 py-0.5 rounded-[4px] bg-[#FAF9F5] border border-[#E3DFD6] text-[#78716C] ${cfg.zText}`}
          aria-label="Sleeping"
        >
          zZ
        </span>
      )}
    </div>
  );
}
