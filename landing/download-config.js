/**
 * Yuva Sangrakshan Yojana — Centralized Download & Release Configuration
 * =====================================================================
 * Edit this single file whenever you publish a new release.
 * Every download button, filename, version badge, file size, OS badge,
 * and SHA-256 checksum on index.html reads from `window.YSY_DOWNLOAD`.
 *
 * RELEASE PLACEHOLDERS (fill before deploying v6.0.0):
 *   __WIN_SETUP_SIZE__    e.g. "46.10 MB"   (Setup.exe size)
 *   __WIN_ZIP_SIZE__      e.g. "58.02 MB"   (portable ZIP size)
 *   __WIN_SETUP_SHA256__  64-char SHA-256 of the Setup.exe
 *   __MAC_ARM_SIZE__      e.g. "62.4 MB"    (Apple silicon DMG size)
 *   __MAC_X64_SIZE__      e.g. "64.9 MB"    (Intel DMG size)
 * Any value still starting with "__" is hidden on the page instead of shown raw.
 */
window.YSY_DOWNLOAD = {
  version: "6.0.0",

  // Windows (served from this site's /downloads folder)
  installerFilename: "YuvaSangrakshanYojana-Setup-v6.0.exe",
  installerUrl: "./downloads/YuvaSangrakshanYojana-Setup-v6.0.exe",
  portableZipFilename: "YuvaSangrakshanYojana-Windows-v6.0.zip",
  portableZipUrl: "./downloads/YuvaSangrakshanYojana-Windows-v6.0.zip",
  installerSizeLabel: "58.82 MB",
  portableZipSizeLabel: "73.70 MB",
  sha256: "0311C03E94496BD984AF431FC23598018763959EE548B219410F72217B063999",
  osRequirement: "Windows 10 / 11 (64-bit)",

  // macOS Beta (unsigned DMGs built by CI, hosted on GitHub Releases)
  macArmFilename: "YuvaSangrakshanYojana-macOS-arm64-v6.0.dmg",
  macArmUrl: "https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/download/v6.0.0/YuvaSangrakshanYojana-macOS-arm64-v6.0.dmg",
  macArmSizeLabel: "__MAC_ARM_SIZE__",
  macX64Filename: "YuvaSangrakshanYojana-macOS-x64-v6.0.dmg",
  macX64Url: "https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/download/v6.0.0/YuvaSangrakshanYojana-macOS-x64-v6.0.dmg",
  macX64SizeLabel: "__MAC_X64_SIZE__",
  macOsRequirement: "macOS 11 Big Sur or later",

  // Every file, including checksums
  allDownloadsUrl: "https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/tag/v6.0.0"
};
