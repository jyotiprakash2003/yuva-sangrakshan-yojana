"""macOS (Cocoa) integration for the desktop shell: menu-bar icon, Dock reopen, real Quit.

How it fits pywebview 6.x + pystray 0.19 on macOS
* pywebview's Cocoa backend runs ``NSApplication.run()`` on the main thread inside ``webview.start()``.
  Only one run loop can own the main thread, so pystray must not call ``Icon.run()``. Instead we build
  the icon on the main thread *before* ``webview.start()`` and call ``Icon.run_detached()``: pystray's
  status item then lives on the shared ``NSApplication`` and its menu actions are delivered by
  pywebview's run loop. (pystray documents ``run_detached`` + ``darwin_nsapplication`` for this.)
* pystray only evaluates a menu item's ``enabled`` when the menu is built, so a small thread asks the
  main thread (``AppHelper.callAfter``) to rebuild the menu when the "hunt running" state changes.
* Dock icon click while the window is hidden -> ``applicationShouldHandleReopen:hasVisibleWindows:``
  shows the window again. We add it by subclassing pywebview's AppDelegate before any window exists.
* Cmd+Q / app menu "Quit" -> ``applicationShouldTerminate:`` marks a forced quit first, so the
  close-to-menu-bar handler lets the app exit instead of hiding the window.
If the status item can't be created, the Dock + app-menu behaviour above still works (fallback).
"""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger(__name__)

Action = Callable[[], None]


def install_app_delegate(on_reopen: Action, on_quit_requested: Action) -> bool:
    """Patch pywebview's Cocoa AppDelegate class (must run before the first window is created)."""
    try:
        import objc
        import webview.platforms.cocoa as cocoa

        base = cocoa.BrowserView.AppDelegate

        class YSYAppDelegate(base):  # type: ignore[misc, valid-type]
            @objc.typedSelector(b"Z@:@Z")
            def applicationShouldHandleReopen_hasVisibleWindows_(self, app: Any, has_visible: bool) -> bool:
                try:
                    on_reopen()
                except Exception:
                    logger.exception("Dock reopen failed")
                return True

            def applicationShouldTerminate_(self, app: Any) -> Any:
                try:
                    on_quit_requested()
                except Exception:
                    pass
                return objc.super(YSYAppDelegate, self).applicationShouldTerminate_(app)

        cocoa.BrowserView.AppDelegate = YSYAppDelegate
        return True
    except Exception:
        logger.exception("Could not install the macOS app delegate (Dock reopen / Quit)")
        return False


def start_menu_bar_icon(
    *,
    icon_path: Path,
    tooltip: str,
    on_open: Action,
    on_run_hunt: Action,
    on_stop_hunt: Action,
    hunt_running: Callable[[], bool],
    on_quit: Action,
    is_stopping: Callable[[], bool],
) -> Any | None:
    """Create the menu-bar status item on the main thread. Returns the pystray Icon, or None."""
    try:
        import AppKit
        import pystray
        from PIL import Image
        from PyObjCTools import AppHelper

        img = Image.open(icon_path).convert("RGBA")
        icon = pystray.Icon(
            "YuvaSangrakshanYojana",
            img,
            tooltip,
            menu=pystray.Menu(
                pystray.MenuItem("Open Office", lambda _i, _m: on_open(), default=True),
                pystray.MenuItem("Run Morning Hunt Now", lambda _i, _m: on_run_hunt()),
                pystray.MenuItem("Stop Running Hunt", lambda _i, _m: on_stop_hunt(), enabled=lambda _m: hunt_running()),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quit Completely", lambda _i, _m: on_quit()),
            ),
            darwin_nsapplication=AppKit.NSApplication.sharedApplication(),
        )
        # Our own (empty) setup: visibility is set right here on the main thread, not from pystray's thread.
        icon.run_detached(setup=lambda _icon: None)
        icon.visible = True

        def _refresh_loop() -> None:
            last: bool | None = None
            while not is_stopping():
                time.sleep(3.0)
                try:
                    now = bool(hunt_running())
                except Exception:
                    continue
                if now != last:
                    last = now
                    try:
                        AppHelper.callAfter(icon.update_menu)
                    except Exception:
                        pass

        threading.Thread(target=_refresh_loop, daemon=True).start()
        return icon
    except Exception:
        logger.exception("Menu-bar icon could not start; the Dock icon and app menu still work")
        return None


def stop_menu_bar_icon(icon: Any | None) -> None:
    """Remove the status item without stopping NSApp (pystray's stop() would stop the run loop)."""
    if icon is None:
        return
    try:
        icon.visible = False
    except Exception:
        pass
