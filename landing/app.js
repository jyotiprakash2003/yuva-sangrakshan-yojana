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

  function bindDownloadConfig() {
    var cfg = window.YSY_DOWNLOAD || {
      version: "5.0.0",
      installerFilename: "YuvaSangrakshanYojana-Setup-v5.0.exe",
      installerUrl: "./downloads/YuvaSangrakshanYojana-Setup-v5.0.exe",
      portableZipFilename: "YuvaSangrakshanYojana-Windows-v5.0.zip",
      portableZipUrl: "./downloads/YuvaSangrakshanYojana-Windows-v5.0.zip",
      installerSizeLabel: "45.30 MB",
      portableZipSizeLabel: "57.11 MB",
      sha256: "TBD",
      osRequirement: "Windows 10 / 11 (64-bit)"
    };

    var installerLinks = document.querySelectorAll("[data-download-installer]");
    installerLinks.forEach(function (el) {
      el.setAttribute("href", cfg.installerUrl);
      el.setAttribute("download", cfg.installerFilename);
    });

    var portableLinks = document.querySelectorAll("[data-download-portable]");
    portableLinks.forEach(function (el) {
      el.setAttribute("href", cfg.portableZipUrl);
      el.setAttribute("download", cfg.portableZipFilename);
    });

    var textBindings = {
      version: "v" + cfg.version,
      rawVersion: cfg.version,
      installerFilename: cfg.installerFilename,
      portableZipFilename: cfg.portableZipFilename,
      installerSize: cfg.installerSizeLabel,
      portableZipSize: cfg.portableZipSizeLabel,
      sha256: cfg.sha256,
      osRequirement: cfg.osRequirement
    };

    Object.keys(textBindings).forEach(function (key) {
      var nodes = document.querySelectorAll('[data-ysy="' + key + '"]');
      nodes.forEach(function (node) {
        node.textContent = textBindings[key];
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
      var sha = (window.YSY_DOWNLOAD && window.YSY_DOWNLOAD.sha256) || "TBD";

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

      var ver = (window.YSY_DOWNLOAD && window.YSY_DOWNLOAD.version) || "5.0.0";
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

    var ver = (window.YSY_DOWNLOAD && window.YSY_DOWNLOAD.version) || "5.0.0";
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

    if (!alreadySeen) {
      setTimeout(openChangenote, 220);
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    initThemeToggle();
    bindDownloadConfig();
    initCopySha();
    initFaqAccordion();
    initMobileDrawer();
    initCliGuideTabs();
    initFeedbackModal();
    initChangenoteModal();
  });
})();
