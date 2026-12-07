/**
 * Vercel Serverless Function: Anonymous Feedback Relay -> Private GitHub Issue
 * Accepts POST JSON { category, message, source, app_version }
 */

const CATEGORY_MAP = {
  bug: { label: "bug", titlePrefix: "[Bug]" },
  feature: { label: "feature-idea", titlePrefix: "[Feature Idea]" },
  ux: { label: "ui-ux", titlePrefix: "[UI / UX]" },
  other: { label: "other", titlePrefix: "[Feedback]" },
};

module.exports = async function handler(req, res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");

  if (req.method === "OPTIONS") {
    return res.status(204).end();
  }
  if (req.method !== "POST") {
    return res.status(405).json({ ok: false, error: "Method not allowed" });
  }

  let body = req.body;
  if (typeof body === "string") {
    try {
      body = JSON.parse(body);
    } catch {
      return res.status(400).json({ ok: false, error: "Invalid JSON payload" });
    }
  }
  if (!body || typeof body !== "object") {
    return res.status(400).json({ ok: false, error: "Request body is required" });
  }

  const rawCategory = String(body.category || "other").trim().toLowerCase();
  const cat = CATEGORY_MAP[rawCategory] || CATEGORY_MAP.other;

  const message = String(body.message || "").trim();
  if (message.length < 5 || message.length > 3000) {
    return res.status(400).json({
      ok: false,
      error: "Please enter feedback between 5 and 3000 characters.",
    });
  }

  const rawSource = String(body.source || "landing-page").trim().toLowerCase();
  const source = rawSource === "desktop-app" ? "desktop-app" : "landing-page";

  const appVersion = String(body.app_version || "")
    .replace(/[^A-Za-z0-9._-]/g, "")
    .slice(0, 32);

  const repo = (process.env.FEEDBACK_GITHUB_REPO || "").trim();
  const token = (process.env.FEEDBACK_GITHUB_TOKEN || "").trim();
  if (!repo || !token) {
    return res.status(503).json({
      ok: false,
      error: "Feedback relay is not configured on the server yet.",
    });
  }

  const firstLine = message.split(/\r?\n/)[0].trim().slice(0, 72);
  const title = `${cat.titlePrefix} ${firstLine}${firstLine.length >= 72 ? "…" : ""}`;

  const metaLines = [
    `**Source:** \`${source}\``,
    `**Category:** \`${cat.label}\``,
    appVersion ? `**Version:** \`${appVersion}\`` : "**Version:** Not shared",
    `**Received (UTC):** ${new Date().toISOString()}`,
    "",
    "---",
    "",
    message,
  ];

  try {
    const ghResp = await fetch(`https://api.github.com/repos/${repo}/issues`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "ysy-feedback-relay",
        "Content-Type": "application/json",
        "X-GitHub-Api-Version": "2022-11-28",
      },
      body: JSON.stringify({
        title,
        body: metaLines.join("\n"),
        labels: [cat.label, source],
      }),
    });

    if (!ghResp.ok) {
      const errText = await ghResp.text();
      console.error("GitHub issue creation failed:", ghResp.status, errText.slice(0, 300));
      return res.status(502).json({
        ok: false,
        error: "Could not deliver feedback to inbox.",
      });
    }

    const issue = await ghResp.json();
    return res.status(201).json({ ok: true, id: issue.number });
  } catch (err) {
    console.error("Feedback relay exception:", err);
    return res.status(500).json({
      ok: false,
      error: "Unexpected error delivering feedback.",
    });
  }
};
