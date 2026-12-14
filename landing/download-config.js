/**
 * Yuva Sangrakshan Yojana — Centralized Download & Release Configuration
 * =====================================================================
 * Edit this single file whenever you publish a new release.
 * Every download button, filename, version badge, file size, OS badge,
 * and SHA-256 checksum on index.html reads from `window.YSY_DOWNLOAD`.
 *
 * RELEASE PLACEHOLDERS (fill before deploying a release):
 *   __WIN_SETUP_SIZE__    e.g. "46.10 MB"   (Setup.exe size)
 *   __WIN_ZIP_SIZE__      e.g. "58.02 MB"   (portable ZIP size)
 *   __WIN_SETUP_SHA256__  64-char SHA-256 of the Setup.exe
 *   __MAC_ARM_SIZE__      e.g. "62.4 MB"    (Apple silicon DMG size)
 *   __MAC_X64_SIZE__      e.g. "64.9 MB"    (Intel DMG size)
 * Any value still starting with "__" is hidden on the page instead of shown raw.
 */
window.YSY_DOWNLOAD = {
  version: "7.0.1",

  // Windows (served from this site's /downloads folder)
  installerFilename: "YuvaSangrakshanYojana-Setup-v7.0.1.exe",
  installerUrl: "./downloads/YuvaSangrakshanYojana-Setup-v7.0.1.exe",
  portableZipFilename: "YuvaSangrakshanYojana-Windows-v7.0.1.zip",
  portableZipUrl: "./downloads/YuvaSangrakshanYojana-Windows-v7.0.1.zip",
  installerSizeLabel: "59.35 MB",
  portableZipSizeLabel: "74.25 MB",
  sha256: "B56D6B5DF77315A74583B7E9BDC4FD93CF3B97E6862A211D28E1898D8D8D5EEE",
  osRequirement: "Windows 10 / 11 (64-bit)",

  // macOS Beta (unsigned DMGs built by CI, hosted on GitHub Releases)
  macArmFilename: "YuvaSangrakshanYojana-macOS-arm64-v7.0.1.dmg",
  macArmUrl: "https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/download/v7.0.1/YuvaSangrakshanYojana-macOS-arm64-v7.0.1.dmg",
  macArmSizeLabel: "75.98 MB",
  macX64Filename: "YuvaSangrakshanYojana-macOS-x64-v7.0.1.dmg",
  macX64Url: "https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/download/v7.0.1/YuvaSangrakshanYojana-macOS-x64-v7.0.1.dmg",
  macX64SizeLabel: "78.81 MB",
  macOsRequirement: "macOS 11 Big Sur or later",

  // Every file, including checksums
  allDownloadsUrl: "https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/tag/v7.0.1"
};
