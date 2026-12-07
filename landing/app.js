(function () {
  "use strict";

  var THEME_KEY = "ysy_landing_theme";

  function applyTheme(theme) {
    var isDark = theme === "dark";
    document.documentElement.classList.toggle("dark", isDark);
    var btn = document.getElementById("theme-toggle");
    if (btn) {
      btn.setAttribute("aria-pressed", String(isDark));
      btn.setAttribute(
        "aria-label",
        isDark ? "Switch to Warm Parchment light mode" : "Switch to Warm Charcoal dark mode"
      );
      btn.setAttribute(
        "title",
        isDark ? "Switch to light mode" : "Switch to dark mode"
      );
    }
  }

  function initThemeToggle() {
    var isDark = document.documentElement.classList.contains("dark");
    applyTheme(isDark ? "dark" : "light");

    var btn = document.getElementById("theme-toggle");
    if (!btn) return;

    btn.addEventListener("click", function () {
      var next = document.documentElement.classList.contains("dark") ? "light" : "dark";
      applyTheme(next);
      try {
        localStorage.setItem(THEME_KEY, next);
      } catch (e) {
        // Ignore storage errors in restricted environments
      }
    });
  }

  var DEFAULT_CFG = {
    version: "6.0.1",
    installerFilename: "YuvaSangrakshanYojana-Setup-v6.0.1.exe",
    installerUrl: "./downloads/YuvaSangrakshanYojana-Setup-v6.0.1.exe",
    portableZipFilename: "YuvaSangrakshanYojana-Windows-v6.0.1.zip",
    portableZipUrl: "./downloads/YuvaSangrakshanYojana-Windows-v6.0.1.zip",
    installerSizeLabel: "",
    portableZipSizeLabel: "",
    sha256: "",
    osRequirement: "Windows 10 / 11 (64-bit)",
    macArmFilename: "YuvaSangrakshanYojana-macOS-arm64-v6.0.1.dmg",
    macArmUrl: "https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/download/v6.0.1/YuvaSangrakshanYojana-macOS-arm64-v6.0.1.dmg",
    macArmSizeLabel: "",
    macX64Filename: "YuvaSangrakshanYojana-macOS-x64-v6.0.1.dmg",
    macX64Url: "https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases/download/v6.0.1/YuvaSangrakshanYojana-macOS-x64-v6.0.1.dmg",
    macX64SizeLabel: "",
    macOsRequirement: "macOS 11 Big Sur or later",
    allDownloadsUrl: "https://github.com/jyotiprakash2003/yuva-sangrakshan-yojana/releases"
  };

  function getCfg() {
    var cfg = {};
    var src = window.YSY_DOWNLOAD || {};
    Object.keys(DEFAULT_CFG).forEach(function (k) {
      cfg[k] = src[k] != null ? src[k] : DEFAULT_CFG[k];
    });
    return cfg;
  }

  // Values like "__WIN_SETUP_SIZE__" are release placeholders the maintainer has not filled yet.
  function isPlaceholder(value) {
    return !value || /^__.*__$/.test(String(value)) || value === "TBD";
  }

  /* ---------- OS detection (Windows vs macOS) ----------
     `?os=mac` or `?os=windows` overrides detection (handy for QA). */
  function detectOS() {
    try {
      var q = new URLSearchParams(window.location.search).get("os");
      if (q) {
        q = q.toLowerCase();
        if (q === "mac" || q === "macos") return "mac";
        if (q === "win" || q === "windows") return "windows";
      }
    } catch (e) {}
    var platform = "";
    try {
      platform = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "";
    } catch (e) {}
    var ua = navigator.userAgent || "";
    var looksMac = /mac/i.test(platform) || /Macintosh|Mac OS X/.test(ua);
    // iPadOS reports itself as a Mac; it can't run the app, so keep the default.
    var isTouchIpad = looksMac && navigator.maxTouchPoints && navigator.maxTouchPoints > 1;
    if (looksMac && !isTouchIpad && !/iPhone|iPad|iPod/.test(ua)) return "mac";
    return "windows";
  }

  function applyOS(os) {
    document.documentElement.setAttribute("data-os", os);
    document.querySelectorAll("[data-set-os]").forEach(function (btn) {
      btn.setAttribute("aria-pressed", String(btn.getAttribute("data-set-os") === os));
    });
  }

  function initOSSwitch() {
    applyOS(detectOS());
    document.querySelectorAll("[data-set-os]").forEach(function (btn) {
      btn.addEventListener("click", function (evt) {
        evt.preventDefault();
        applyOS(btn.getAttribute("data-set-os") === "mac" ? "mac" : "windows");
      });
    });
  }

  function setLink(selector, url, filename) {
    document.querySelectorAll(selector).forEach(function (el) {
      el.setAttribute("href", url);
      if (filename) el.setAttribute("download", filename);
    });
  }

  function bindDownloadConfig() {
    var cfg = getCfg();

    setLink("[data-download-installer]", cfg.installerUrl, cfg.installerFilename);
    setLink("[data-download-portable]", cfg.portableZipUrl, cfg.portableZipFilename);
    // GitHub Release assets: no `download` attribute (cross-origin), the browser downloads them anyway.
    setLink("[data-download-mac-arm]", cfg.macArmUrl, "");
    setLink("[data-download-mac-x64]", cfg.macX64Url, "");
    setLink("[data-all-downloads]", cfg.allDownloadsUrl, "");

    var textBindings = {
      version: "v" + cfg.version,
      rawVersion: cfg.version,
      installerFilename: cfg.installerFilename,
      portableZipFilename: cfg.portableZipFilename,
      installerSize: cfg.installerSizeLabel,
      portableZipSize: cfg.portableZipSizeLabel,
      sha256: cfg.sha256,
      osRequirement: cfg.osRequirement,
      macArmFilename: cfg.macArmFilename,
      macX64Filename: cfg.macX64Filename,
      macArmSize: cfg.macArmSizeLabel,
      macX64Size: cfg.macX64SizeLabel,
      macOsRequirement: cfg.macOsRequirement
    };

    Object.keys(textBindings).forEach(function (key) {
      var value = textBindings[key];
      var missing = isPlaceholder(value);
      document.querySelectorAll('[data-ysy="' + key + '"]').forEach(function (node) {
        if (missing && key === "sha256") {
          node.textContent = "On GitHub Releases";
          var copyBtn = document.getElementById("copy-sha-btn");
          if (copyBtn) copyBtn.hidden = true;
          return;
        }
        node.textContent = missing ? "" : value;
        // Hide the wrapper (e.g. "(45 MB)") rather than show an empty or raw placeholder.
        var wrap = node.closest("[data-hide-if-empty]");
        if (wrap) wrap.hidden = missing;
        else node.hidden = missing;
      });
    });
  }

  function initCopySha() {
    var btn = document.getElementById("copy-sha-btn");
    if (!btn) return;

    var labelEl = btn.querySelector("[data-copy-label]");
    var resetTimer = null;

    function markCopied() {
      btn.classList.add("is-copied");
      if (labelEl) labelEl.textContent = "Copied";
      if (resetTimer) clearTimeout(resetTimer);
      resetTimer = setTimeout(function () {
        btn.classList.remove("is-copied");
        if (labelEl) labelEl.textContent = "Copy";
      }, 2000);
    }

    btn.addEventListener("click", function () {
      var sha = getCfg().sha256;
      if (isPlaceholder(sha)) return;

      if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
        navigator.clipboard.writeText(sha).then(markCopied).catch(function () {
          fallbackCopy(sha);
          markCopied();
        });
      } else {
        fallbackCopy(sha);
        markCopied();
      }
    });
  }

  function fallbackCopy(text) {
    var textarea = document.createElement("textarea");
    textarea.value = text;
    textarea.setAttribute("readonly", "");
    textarea.style.position = "fixed";
    textarea.style.opacity = "0";
    document.body.appendChild(textarea);
    textarea.select();
    try {
      document.execCommand("copy");
    } catch (e) {
      // Ignore fallback error
    }
    document.body.removeChild(textarea);
  }

  function initFaqAccordion() {
    var items = document.querySelectorAll(".faq-item");
    items.forEach(function (item) {
      var trigger = item.querySelector(".faq-trigger");
      if (!trigger) return;

      trigger.addEventListener("click", function () {
        var isOpen = item.classList.contains("is-open");

        items.forEach(function (other) {
          other.classList.remove("is-open");
          var otherBtn = other.querySelector(".faq-trigger");
          if (otherBtn) otherBtn.setAttribute("aria-expanded", "false");
        });

        if (!isOpen) {
          item.classList.add("is-open");
          trigger.setAttribute("aria-expanded", "true");
        }
      });
    });
  }

  function initMobileDrawer() {
    var toggle = document.getElementById("mobile-menu-btn");
    var drawer = document.getElementById("mobile-drawer");
    if (!toggle || !drawer) return;

    function closeDrawer() {
      drawer.classList.remove("is-open");
      toggle.setAttribute("aria-expanded", "false");
    }

    toggle.addEventListener("click", function () {
      var open = drawer.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", String(open));
    });

    drawer.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", closeDrawer);
    });

    document.addEventListener("keydown", function (evt) {
      if (evt.key === "Escape" && drawer.classList.contains("is-open")) {
        closeDrawer();
      }
    });
  }

  function initCliGuideTabs() {
    var btns = document.querySelectorAll("[data-cli-tab]");
    var panels = document.querySelectorAll("[data-cli-panel]");
    if (!btns.length || !panels.length) return;

    btns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var target = btn.getAttribute("data-cli-tab");
        btns.forEach(function (b) {
          var active = b.getAttribute("data-cli-tab") === target;
          b.classList.toggle("is-active", active);
          b.setAttribute("aria-selected", String(active));
        });
        panels.forEach(function (p) {
          p.style.display = p.getAttribute("data-cli-panel") === target ? "grid" : "none";
        });
      });
    });

    document.querySelectorAll("[data-copy-cmd]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var cmd = btn.getAttribute("data-copy-cmd") || "";
        var orig = btn.textContent;
        if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
          navigator.clipboard.writeText(cmd).catch(function () { fallbackCopy(cmd); });
        } else {
          fallbackCopy(cmd);
        }
        btn.textContent = "Copied";
        setTimeout(function () {
          btn.textContent = orig || "Copy";
        }, 1800);
      });
    });
  }

  function initFeedbackModal() {
    var backdrop = document.getElementById("feedback-backdrop");
    var form = document.getElementById("feedback-form");
    var msgInput = document.getElementById("feedback-message");
    var statusEl = document.getElementById("feedback-status");
    var submitBtn = document.getElementById("feedback-submit-btn");
    var catBtns = document.querySelectorAll("[data-fb-cat]");
    if (!backdrop || !form || !msgInput || !statusEl || !submitBtn) return;

    var selectedCategory = "bug";

    function openModal() {
      backdrop.classList.add("is-open");
      statusEl.className = "fb-status";
      statusEl.textContent = "";
      setTimeout(function () { msgInput.focus(); }, 30);
    }

    function closeModal() {
      backdrop.classList.remove("is-open");
    }

    document.querySelectorAll("[data-open-feedback]").forEach(function (trigger) {
      trigger.addEventListener("click", openModal);
    });
    document.querySelectorAll("[data-close-feedback]").forEach(function (closer) {
      closer.addEventListener("click", closeModal);
    });
    backdrop.addEventListener("click", function (e) {
      if (e.target === backdrop) closeModal();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && backdrop.classList.contains("is-open")) {
        closeModal();
      }
    });

    catBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        selectedCategory = btn.getAttribute("data-fb-cat") || "other";
        catBtns.forEach(function (b) {
          b.classList.toggle("is-active", b === btn);
        });
      });
    });

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var text = (msgInput.value || "").trim();
      if (text.length < 5) {
        statusEl.className = "fb-status is-err";
        statusEl.textContent = "Please write at least 5 characters.";
        return;
      }
      submitBtn.disabled = true;
      submitBtn.textContent = "Sending…";
      statusEl.className = "fb-status";
      statusEl.textContent = "";

      var ver = getCfg().version;
      fetch("/api/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          category: selectedCategory,
          message: text,
          source: "landing-page",
          app_version: ver,
        }),
      })
        .then(function (resp) {
          return resp.json().then(function (data) {
            return { ok: resp.ok, data: data };
          });
        })
        .then(function (res) {
          if (!res.ok || !res.data || !res.data.ok) {
            throw new Error((res.data && res.data.error) || "Failed to send feedback.");
          }
          msgInput.value = "";
          statusEl.className = "fb-status is-ok";
          statusEl.textContent =
            "Thank you! Feedback received anonymously" +
            (res.data.id ? " (#" + res.data.id + ")" : "") +
            ".";
        })
        .catch(function (err) {
          statusEl.className = "fb-status is-err";
          statusEl.textContent = err && err.message ? err.message : "Could not send feedback.";
        })
        .finally(function () {
          submitBtn.disabled = false;
          submitBtn.textContent = "Send Anonymously";
        });
    });
  }

  function initChangenoteModal() {
    var backdrop = document.getElementById("changenote-backdrop");
    if (!backdrop) return;

    var ver = getCfg().version;
    var seenKey = "ysy_changenote_seen_" + ver;

    function openChangenote() {
      backdrop.classList.add("is-open");
    }

    function closeChangenote() {
      backdrop.classList.remove("is-open");
      try {
        localStorage.setItem(seenKey, "1");
      } catch (e) {}
    }

    document.querySelectorAll("[data-open-changenote]").forEach(function (btn) {
      btn.addEventListener("click", openChangenote);
    });

    document.querySelectorAll("[data-close-changenote]").forEach(function (closer) {
      closer.addEventListener("click", closeChangenote);
    });

    backdrop.addEventListener("click", function (e) {
      if (e.target === backdrop) closeChangenote();
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && backdrop.classList.contains("is-open")) {
        closeChangenote();
      }
    });

    var alreadySeen = false;
    try {
      alreadySeen = localStorage.getItem(seenKey) === "1";
    } catch (e) {}

    // `?nochangelog` suppresses the automatic popup (handy for screenshots / QA).
    if (/[?&]nochangelog(?:[=&]|$)/.test(window.location.search)) alreadySeen = true;

    if (!alreadySeen) {
      setTimeout(openChangenote, 220);
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    initThemeToggle();
    initOSSwitch();
    bindDownloadConfig();
    initCopySha();
    initFaqAccordion();
    initMobileDrawer();
    initCliGuideTabs();
    initFeedbackModal();
    initChangenoteModal();
  });
})();
