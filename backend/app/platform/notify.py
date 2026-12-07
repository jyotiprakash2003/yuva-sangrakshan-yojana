"""Cross-platform desktop notification: ``notify(title, body) -> bool`` (never raises).

* macOS: ``osascript -e 'display notification ...'`` (text passed as AppleScript string literals,
  with backslashes and quotes escaped). Notifications appear under "Script Editor" in
  System Settings -> Notifications; that's the price of an unsigned app with no extra dependency.
* Windows, desktop app running: the tray icon's balloon (pystray ``Icon.notify``), which Windows
  10/11 shows as a normal toast. The launcher registers it with ``set_desktop_notifier``.
* Windows, headless (Task Scheduler run): a WinRT toast through a hidden Windows PowerShell 5.1
  process (``-EncodedCommand``, CREATE_NO_WINDOW, no new dependency). It is attributed to our own
  AppUserModelID ``in.ysy.desktop``, registered per-user under HKCU\\Software\\Classes\\AppUserModelId
  (display name + icon) the first time it's needed. The process is started and not waited for, so a
  hunt never blocks on it.
* Linux: ``notify-send`` if present.
"""

from __future__ import annotations

import base64
import logging
import os
import shutil
import subprocess
import sys
import threading
from typing import Callable

logger = logging.getLogger(__name__)

AUMID = "in.ysy.desktop"
APP_DISPLAY_NAME = "Yuva Sangrakshan Yojana"
MAX_TITLE = 120
MAX_BODY = 600

_desktop_notifier: Callable[[str, str], None] | None = None
_lock = threading.Lock()


def set_desktop_notifier(fn: Callable[[str, str], None] | None) -> None:
    """The desktop shell registers a callable(title, body) that shows a notification in-process."""
    global _desktop_notifier
    with _lock:
        _desktop_notifier = fn


def _clean(text: str, limit: int) -> str:
    text = str(text or "").replace("\r", "").replace("\x00", "").strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def applescript_quote(text: str) -> str:
    """AppleScript string literal: wrap in double quotes, escape backslash and double quote."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _macos_command(title: str, body: str) -> list[str]:
    script = f"display notification {applescript_quote(body)} with title {applescript_quote(title)}"
    return ["/usr/bin/osascript", "-e", script]


_PS_TOAST_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$aumid = $env:YSY_TOAST_AUMID
$title = [System.Security.SecurityElement]::Escape($env:YSY_TOAST_TITLE)
$lines = @($env:YSY_TOAST_BODY -split "`n" | Where-Object { $_ -ne '' })
$texts = ($lines | Select-Object -First 6 | ForEach-Object { '<text>' + [System.Security.SecurityElement]::Escape($_) + '</text>' }) -join ''
$xml = '<toast><visual><binding template="ToastGeneric"><text>' + $title + '</text>' + $texts + '</binding></visual></toast>'
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$doc = New-Object Windows.Data.Xml.Dom.XmlDocument
$doc.LoadXml($xml)
$toast = New-Object Windows.UI.Notifications.ToastNotification $doc
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($aumid).Show($toast)
"""


def _encoded_ps(script: str) -> str:
    return base64.b64encode(script.encode("utf-16-le")).decode("ascii")


def _windows_icon_path() -> str:
    try:
        from app.config import BUNDLE_DIR, IS_FROZEN

        if IS_FROZEN:
            return sys.executable
        ico = BUNDLE_DIR / "desktop" / "ysy-logo.ico"
        return str(ico) if ico.is_file() else ""
    except Exception:
        return ""


def ensure_windows_aumid(aumid: str = AUMID) -> bool:
    """Register our AppUserModelID for the current user so toasts show our name and icon."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        key_path = rf"Software\Classes\AppUserModelId\{aumid}"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_DISPLAY_NAME)
            icon = _windows_icon_path()
            if icon:
                winreg.SetValueEx(key, "IconUri", 0, winreg.REG_SZ, icon)
        return True
    except Exception as exc:
        logger.debug("Could not register toast AUMID: %s", exc)
        return False


def _windows_toast(title: str, body: str) -> bool:
    from app.harness.base import hidden_subprocess_kwargs

    aumid = os.environ.get("YSY_TOAST_AUMID", "").strip() or AUMID
    if aumid == AUMID:
        ensure_windows_aumid(aumid)
    env = os.environ.copy()
    env["YSY_TOAST_AUMID"] = aumid
    env["YSY_TOAST_TITLE"] = title
    env["YSY_TOAST_BODY"] = body
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    ps = os.path.join(system_root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    if not os.path.isfile(ps):
        ps = "powershell.exe"
    subprocess.Popen(
        [ps, "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass",
         "-EncodedCommand", _encoded_ps(_PS_TOAST_SCRIPT)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env,
        **hidden_subprocess_kwargs(),
    )
    return True


def notify(title: str, body: str) -> bool:
    """Show a desktop notification. Returns True if one was dispatched. Never raises."""
    try:
        title = _clean(title, MAX_TITLE) or APP_DISPLAY_NAME
        body = _clean(body, MAX_BODY)
        if os.environ.get("YSY_DISABLE_NOTIFICATIONS") == "1":
            return False
        if sys.platform == "darwin":
            subprocess.Popen(
                _macos_command(title, body),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        if sys.platform == "win32":
            with _lock:
                fn = _desktop_notifier
            if fn is not None:
                try:
                    fn(title, body)
                    return True
                except Exception as exc:
                    logger.debug("Tray notification failed, falling back to toast: %s", exc)
            return _windows_toast(title, body)
        notifier = shutil.which("notify-send")
        if notifier:
            subprocess.Popen(
                [notifier, "--app-name", APP_DISPLAY_NAME, title, body],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        return False
    except Exception as exc:
        logger.warning("Desktop notification failed: %s", exc)
        return False
