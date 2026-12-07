/**
 * Yuva Sangrakshan Yojana — Centralized Download & Release Configuration
 * =====================================================================
 * Edit this single file whenever you publish a new release.
 * Every download button, filename, version badge, file size, OS badge,
 * and SHA-256 checksum on index.html reads from `window.YSY_DOWNLOAD`.
 *
 * HOSTING TIP (Static Page + Large Binary):
 * Host this folder (`ysy-landing`) on GitHub Pages, Cloudflare Pages,
 * Vercel, or Netlify, and upload the ~55 MB installer + portable ZIP to
 * GitHub Releases, Cloudflare R2, or Amazon S3. Then swap the two URLs
 * below to point at your hosted release assets:
 *
 *   GitHub Releases example:
 *     installerUrl: "https://github.com/YOUR_ORG/yuva-sangrakshan-yojana/releases/download/v1.0.0/YuvaSangrakshanYojana-Setup-v1.0.exe",
 *     portableZipUrl: "https://github.com/YOUR_ORG/yuva-sangrakshan-yojana/releases/download/v1.0.0/YuvaSangrakshanYojana-Windows-v1.0.zip",
 *
 *   Cloudflare R2 / S3 example:
 *     installerUrl: "https://downloads.yourdomain.com/v1.0.0/YuvaSangrakshanYojana-Setup-v1.0.exe",
 *     portableZipUrl: "https://downloads.yourdomain.com/v1.0.0/YuvaSangrakshanYojana-Windows-v1.0.zip",
 *
 * To generate the SHA-256 checksum on Windows PowerShell:
 *   Get-FileHash .\YuvaSangrakshanYojana-Setup-v1.0.exe -Algorithm SHA256
 */
window.YSY_DOWNLOAD = {
  version: "3.0.0",
  installerFilename: "YuvaSangrakshanYojana-Setup-v3.0.exe",
  // Swap to a GitHub Releases / Cloudflare R2 / S3 URL when deploying online:
  installerUrl: "./downloads/YuvaSangrakshanYojana-Setup-v3.0.exe",
  portableZipFilename: "YuvaSangrakshanYojana-Windows-v3.0.zip",
  // Swap to a GitHub Releases / Cloudflare R2 / S3 URL when deploying online:
  portableZipUrl: "./downloads/YuvaSangrakshanYojana-Windows-v3.0.zip",
  installerSizeLabel: "45.24 MB",
  portableZipSizeLabel: "57.05 MB",
  sha256: "E7EB6B4C09FE1C3FB644736F99C4125712CD170CE8C3271C78C91048E3CFF861",
  osRequirement: "Windows 10 / 11 (64-bit)"
};
