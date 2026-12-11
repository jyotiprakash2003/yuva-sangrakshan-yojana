// v7 Share cards: drawn with Canvas 2D (not SVG -> image, which can't use the page's fonts).
// Cards use the fixed light parchment palette so a shared image looks the same in every theme.
// They never contain resume text, email, phone numbers or pasted job text.

export type ShareCardSpec =
  | { kind: "ats"; score: number; categories: { label: string; score: number; max: number }[] }
  | { kind: "fit"; role: string; before: number; after: number }
  | { kind: "scam"; reasons: string[] }
  | { kind: "gazette"; dateLabel: string; found: number; strong: number; scams: number; sources: number }
  | { kind: "offer"; applied: number; replies: number; offers: number };

export const SITE = "yuva-sangrakshan-yojana.vercel.app";

const W = 1080;
const H = 1350;
const C = {
  canvas: "#F5F3EE",
  surface: "#FFFFFF",
  border: "#E3DFD6",
  ink: "#1C1917",
  secondary: "#6B655D",
  muted: "#9A9389",
  accent: "#E6A82E",
  accentSubtle: "#FDF6E3",
  green: "#1E7A44",
  greenBg: "#EAF6EE",
  red: "#B42318",
  redBg: "#FDECEC",
  amber: "#9A6300",
};

interface Fonts {
  serif: string;
  sans: string;
  mono: string;
}

function cssVar(name: string, fallback: string): string {
  if (typeof document === "undefined") return fallback;
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return v || fallback;
}

async function loadFonts(): Promise<Fonts> {
  const f: Fonts = {
    serif: `${cssVar("--font-noto-serif", "")}, Georgia, serif`.replace(/^, /, ""),
    sans: `${cssVar("--font-inter", "")}, "Segoe UI", Arial, sans-serif`.replace(/^, /, ""),
    mono: `${cssVar("--font-jetbrains-mono", "")}, Consolas, monospace`.replace(/^, /, ""),
  };
  try {
    await Promise.all([
      document.fonts.load(`700 64px ${f.serif}`),
      document.fonts.load(`600 32px ${f.sans}`),
      document.fonts.load(`400 32px ${f.sans}`),
      document.fonts.load(`700 64px ${f.mono}`),
    ]);
    await document.fonts.ready;
  } catch {
    // fall back to system fonts
  }
  return f;
}

function wrap(ctx: CanvasRenderingContext2D, text: string, maxWidth: number, maxLines: number): string[] {
  const words = text.split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let line = "";
  for (const w of words) {
    const test = line ? `${line} ${w}` : w;
    if (ctx.measureText(test).width <= maxWidth || !line) {
      line = test;
    } else {
      lines.push(line);
      line = w;
      if (lines.length === maxLines) break;
    }
  }
  if (lines.length < maxLines && line) lines.push(line);
  if (lines.length === maxLines && words.join(" ") !== lines.join(" ")) {
    let last = lines[maxLines - 1];
    while (last.length > 1 && ctx.measureText(`${last}…`).width > maxWidth) last = last.slice(0, -1);
    lines[maxLines - 1] = `${last}…`;
  }
  return lines;
}

function roundRect(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function stamp(ctx: CanvasRenderingContext2D, f: Fonts, text: string, cx: number, cy: number, color: string, deg: number, px = 54) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate((deg * Math.PI) / 180);
  ctx.globalAlpha = 0.9;
  ctx.font = `700 ${px}px ${f.serif}`;
  const label = text.toUpperCase().split("").join(String.fromCharCode(8202));
  const tw = ctx.measureText(label).width;
  const padX = px * 0.55;
  const padY = px * 0.42;
  const w = tw + padX * 2;
  const h = px + padY * 2;
  ctx.strokeStyle = color;
  ctx.lineWidth = px * 0.09;
  roundRect(ctx, -w / 2, -h / 2, w, h, 8);
  ctx.stroke();
  ctx.lineWidth = px * 0.035;
  roundRect(ctx, -w / 2 + px * 0.16, -h / 2 + px * 0.16, w - px * 0.32, h - px * 0.32, 5);
  ctx.stroke();
  ctx.fillStyle = color;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(label, 0, px * 0.04);
  ctx.restore();
}

function frame(ctx: CanvasRenderingContext2D, f: Fonts, kicker: string) {
  ctx.fillStyle = C.canvas;
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = C.surface;
  roundRect(ctx, 48, 48, W - 96, H - 96, 24);
  ctx.fill();
  ctx.strokeStyle = C.border;
  ctx.lineWidth = 3;
  ctx.stroke();

  // Masthead
  ctx.fillStyle = C.ink;
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  ctx.font = `700 40px ${f.serif}`;
  ctx.fillText("Yuva Sangrakshan Yojana", 108, 150);
  ctx.fillStyle = C.secondary;
  ctx.font = `600 26px ${f.sans}`;
  ctx.fillText(kicker.toUpperCase(), 108, 196);
  // double rule
  ctx.fillStyle = C.ink;
  ctx.fillRect(108, 222, W - 216, 4);
  ctx.fillRect(108, 232, W - 216, 2);

  // Footer
  ctx.fillStyle = C.accentSubtle;
  roundRect(ctx, 108, H - 220, W - 216, 112, 16);
  ctx.fill();
  ctx.fillStyle = C.ink;
  ctx.font = `600 30px ${f.sans}`;
  ctx.fillText("Free, open-source job finder for Indian freshers", 140, H - 166);
  ctx.fillStyle = C.amber;
  ctx.font = `600 28px ${f.mono}`;
  ctx.fillText(SITE, 140, H - 124);
}

function bigNumber(ctx: CanvasRenderingContext2D, f: Fonts, n: string, x: number, y: number, color: string, px = 200) {
  ctx.fillStyle = color;
  ctx.font = `700 ${px}px ${f.mono}`;
  ctx.textAlign = "left";
  ctx.fillText(n, x, y);
}

function drawAts(ctx: CanvasRenderingContext2D, f: Fonts, s: Extract<ShareCardSpec, { kind: "ats" }>) {
  frame(ctx, f, "My resume, checked like an ATS reads it");
  const tone = s.score >= 75 ? C.green : s.score >= 55 ? C.amber : C.red;
  // ring
  const cx = 290;
  const cy = 470;
  ctx.lineWidth = 34;
  ctx.strokeStyle = "#EFECE5";
  ctx.beginPath();
  ctx.arc(cx, cy, 150, 0, Math.PI * 2);
  ctx.stroke();
  ctx.strokeStyle = tone;
  ctx.lineCap = "butt";
  ctx.beginPath();
  ctx.arc(cx, cy, 150, -Math.PI / 2, -Math.PI / 2 + (Math.PI * 2 * Math.max(0, Math.min(100, s.score))) / 100);
  ctx.stroke();
  ctx.fillStyle = C.ink;
  ctx.font = `700 120px ${f.mono}`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(String(s.score), cx, cy - 6);
  ctx.font = `600 28px ${f.sans}`;
  ctx.fillStyle = C.secondary;
  ctx.fillText("out of 100", cx, cy + 70);
  ctx.textBaseline = "alphabetic";
  ctx.textAlign = "left";
  ctx.fillStyle = C.ink;
  ctx.font = `700 48px ${f.serif}`;
  ctx.fillText("ATS Readiness", 500, 420);
  ctx.font = `400 30px ${f.sans}`;
  ctx.fillStyle = C.secondary;
  wrap(ctx, "Every point is a check I can read and fix.", 460, 2).forEach((l, i) => ctx.fillText(l, 500, 470 + i * 42));

  // category bars
  let y = 720;
  for (const cat of s.categories.slice(0, 4)) {
    ctx.fillStyle = C.ink;
    ctx.font = `600 32px ${f.sans}`;
    ctx.fillText(cat.label, 140, y);
    ctx.fillStyle = C.secondary;
    ctx.font = `600 30px ${f.mono}`;
    ctx.textAlign = "right";
    ctx.fillText(`${cat.score}/${cat.max}`, W - 140, y);
    ctx.textAlign = "left";
    ctx.fillStyle = "#EFECE5";
    roundRect(ctx, 140, y + 18, W - 280, 22, 11);
    ctx.fill();
    ctx.fillStyle = C.accent;
    const frac = cat.max > 0 ? Math.max(0, Math.min(1, cat.score / cat.max)) : 0;
    if (frac > 0) {
      roundRect(ctx, 140, y + 18, Math.max(22, (W - 280) * frac), 22, 11);
      ctx.fill();
    }
    y += 100;
  }
}

function drawFit(ctx: CanvasRenderingContext2D, f: Fonts, s: Extract<ShareCardSpec, { kind: "fit" }>) {
  frame(ctx, f, "Job Fit, before and after tailoring");
  ctx.fillStyle = C.ink;
  ctx.font = `700 54px ${f.serif}`;
  ctx.textAlign = "left";
  wrap(ctx, s.role || "My target role", W - 216, 2).forEach((l, i) => ctx.fillText(l, 108, 340 + i * 66));
  bigNumber(ctx, f, String(s.before), 140, 700, C.muted, 220);
  ctx.fillStyle = C.secondary;
  ctx.font = `700 110px ${f.sans}`;
  ctx.fillText("→", 470, 660);
  bigNumber(ctx, f, String(s.after), 640, 700, C.green, 220);
  ctx.fillStyle = C.secondary;
  ctx.font = `400 32px ${f.sans}`;
  ctx.fillText("Before", 150, 760);
  ctx.fillText("After", 650, 760);
  const delta = s.after - s.before;
  if (delta > 0) stamp(ctx, f, `+${delta} points`, W / 2, 900, C.green, -5, 58);
  ctx.fillStyle = C.secondary;
  ctx.font = `400 28px ${f.sans}`;
  ctx.textAlign = "center";
  ctx.fillText("Tailored without inventing a single skill.", W / 2, 1040);
  ctx.textAlign = "left";
}

function drawScam(ctx: CanvasRenderingContext2D, f: Fonts, s: Extract<ShareCardSpec, { kind: "scam" }>) {
  frame(ctx, f, "Lokpal stopped this job offer");
  stamp(ctx, f, "Fraud", W / 2, 360, C.red, -6, 96);
  ctx.fillStyle = C.ink;
  ctx.font = `700 46px ${f.serif}`;
  ctx.textAlign = "left";
  ctx.fillText("Why it looks like a scam", 108, 560);
  ctx.font = `400 34px ${f.sans}`;
  let y = 630;
  for (const r of s.reasons.slice(0, 4)) {
    const lines = wrap(ctx, r, W - 300, 2);
    ctx.fillStyle = C.red;
    ctx.fillText("•", 120, y);
    ctx.fillStyle = C.ink;
    lines.forEach((l, i) => ctx.fillText(l, 160, y + i * 44));
    y += lines.length * 44 + 26;
  }
  ctx.fillStyle = C.redBg;
  roundRect(ctx, 108, 1000, W - 216, 96, 14);
  ctx.fill();
  ctx.fillStyle = C.red;
  ctx.font = `700 32px ${f.sans}`;
  ctx.textAlign = "center";
  ctx.fillText("Never pay to get a job.", W / 2, 1060);
  ctx.textAlign = "left";
}

function drawGazette(ctx: CanvasRenderingContext2D, f: Fonts, s: Extract<ShareCardSpec, { kind: "gazette" }>) {
  frame(ctx, f, `The YSY Gazette · ${s.dateLabel}`);
  ctx.fillStyle = C.ink;
  ctx.font = `700 64px ${f.serif}`;
  ctx.textAlign = "left";
  const head = s.found > 0 ? `Collector Sahab brought ${s.found} jobs while I slept` : "A quiet morning at the office";
  wrap(ctx, head, W - 216, 3).forEach((l, i) => ctx.fillText(l, 108, 330 + i * 76));
  const tiles: [string, number, string][] = [
    ["Strong matches", s.strong, C.green],
    ["Scams stopped", s.scams, C.red],
    ["Sources searched", s.sources, C.ink],
  ];
  tiles.forEach(([label, n, col], i) => {
    const x = 108 + i * 296;
    ctx.fillStyle = "#FAF9F5";
    roundRect(ctx, x, 620, 272, 250, 16);
    ctx.fill();
    ctx.strokeStyle = C.border;
    ctx.lineWidth = 2;
    ctx.stroke();
    bigNumber(ctx, f, String(n), x + 30, 780, col, 120);
    ctx.fillStyle = C.secondary;
    ctx.font = `600 26px ${f.sans}`;
    ctx.fillText(label, x + 30, 840);
  });
  stamp(ctx, f, "Daily hunt done", W / 2, 1010, C.amber, -4, 52);
}

function drawOffer(ctx: CanvasRenderingContext2D, f: Fonts, s: Extract<ShareCardSpec, { kind: "offer" }>) {
  frame(ctx, f, "File Movement Register");
  stamp(ctx, f, "Sanctioned", W / 2, 380, C.green, -6, 92);
  ctx.fillStyle = C.ink;
  ctx.font = `700 60px ${f.serif}`;
  ctx.textAlign = "center";
  ctx.fillText("I got an offer!", W / 2, 600);
  const parts: [number, string][] = [
    [s.applied, "applications"],
    [s.replies, "replies"],
    [s.offers, s.offers === 1 ? "offer" : "offers"],
  ];
  parts.forEach(([n, label], i) => {
    const x = 220 + i * 320;
    bigNumber(ctx, f, String(n), x - 60, 820, i === 2 ? C.green : C.ink, 120);
    ctx.fillStyle = C.secondary;
    ctx.font = `600 28px ${f.sans}`;
    ctx.textAlign = "left";
    ctx.fillText(label, x - 60, 880);
  });
  ctx.fillStyle = C.secondary;
  ctx.font = `400 30px ${f.sans}`;
  ctx.textAlign = "center";
  ctx.fillText("Keep going. Your file is moving.", W / 2, 1030);
  ctx.textAlign = "left";
}

export async function renderShareCard(spec: ShareCardSpec): Promise<string> {
  const f = await loadFonts();
  const canvas = document.createElement("canvas");
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("Could not draw the image on this device.");
  if (spec.kind === "ats") drawAts(ctx, f, spec);
  else if (spec.kind === "fit") drawFit(ctx, f, spec);
  else if (spec.kind === "scam") drawScam(ctx, f, spec);
  else if (spec.kind === "gazette") drawGazette(ctx, f, spec);
  else drawOffer(ctx, f, spec);
  return canvas.toDataURL("image/png");
}
