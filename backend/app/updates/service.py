"""v6.1.0 in-app updates.

Windows installer builds: download the new Setup.exe, verify its SHA-256 and size, run it silently,
quit, and let the installer relaunch the app. macOS, the portable ZIP and dev runs only get told
about the update and a download link ("link" mode).

The manifest (latest.json) is read from the website first and GitHub Releases second. No user
data is sent: the only request header is a plain User-Agent with the app version.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import platform
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

from app.config import APP_VERSION, DATA_DIR, IS_FROZEN
from app.db.database import get_connection, get_setting, set_setting

logger = logging.getLogger(__name__)

REPO = "jyotiprakash2003/yuva-sangrakshan-yojana"
MANIFEST_URLS = (
    "https://yuva-sangrakshan-yojana.vercel.app/latest.json",
    f"https://github.com/{REPO}/releases/latest/download/latest.json",
)
DOWNLOAD_PREFIX = f"https://github.com/{REPO}/releases/download/"
DOWNLOAD_PAGE = "https://yuva-sangrakshan-yojana.vercel.app/#download"
CHECK_INTERVAL_S = 12 * 3600
PENDING_TIMEOUT_S = 10 * 60
HTTP_TIMEOUT_S = 6.0

_VERSION_RE = re.compile(r"^\s*v?(\d+)\.(\d+)\.(\d+)")
_SHA_RE = re.compile(r"^[0-9a-fA-F]{64}$")

_lock = threading.Lock()
_download: dict[str, Any] = {"state": "idle", "version": "", "downloaded": 0, "total": 0, "error": ""}
_download_thread: threading.Thread | None = None
_quit_handler: Callable[[], None] | None = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def parse_version(value: str) -> tuple[int, int, int] | None:
    m = _VERSION_RE.match(str(value or ""))
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def is_newer(candidate: str, current: str = APP_VERSION) -> bool:
    a, b = parse_version(candidate), parse_version(current)
    return bool(a and b and a > b)


def updates_dir() -> Path:
    return DATA_DIR / "updates"


def set_quit_handler(handler: Callable[[], None] | None) -> None:
    """The desktop launcher registers how to quit completely (closes the window and the tray)."""
    global _quit_handler
    _quit_handler = handler


def check_enabled() -> bool:
    return get_setting("update_check_enabled", "true").strip().lower() != "false"


def _platform_key() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "mac"
    return "other"


def install_mode(executable: str | None = None, frozen: bool | None = None, plat: str | None = None) -> str:
    """'in_app' only for a frozen Windows build installed by the Inno installer; else 'link'."""
    plat = plat or sys.platform
    frozen = IS_FROZEN if frozen is None else frozen
    if plat != "win32" or not frozen:
        return "link"
    exe_dir = Path(executable or sys.executable).resolve().parent
    try:
        # Inno Setup drops unins000.exe next to the app; the portable ZIP has none
        return "in_app" if any(exe_dir.glob("unins*.exe")) else "link"
    except OSError:
        return "link"


def _manifest_urls() -> list[str]:
    override = os.environ.get("YSY_UPDATE_MANIFEST_URL", "").strip()
    if override and not IS_FROZEN:  # dev/testing only; never honoured in the packaged app
        return [override]
    return list(MANIFEST_URLS)


def _fetch_manifest(transport: Any = None) -> dict[str, Any]:
    import httpx

    errors: list[str] = []
    for url in _manifest_urls():
        if not url.startswith("http"):
            try:
                return json.loads(Path(url).read_text(encoding="utf-8"))
            except Exception as exc:
                errors.append(f"{url}: {exc}")
                continue
        try:
            with httpx.Client(
                timeout=HTTP_TIMEOUT_S,
                follow_redirects=True,
                headers={"User-Agent": f"YSY-Desktop/{APP_VERSION}", "Cache-Control": "no-cache"},
                transport=transport,
            ) as client:
                r = client.get(url)
                r.raise_for_status()
                data = r.json()
                if isinstance(data, dict) and parse_version(str(data.get("version", ""))):
                    return data
                errors.append(f"{url}: not a valid manifest")
        except Exception as exc:
            errors.append(f"{url}: {type(exc).__name__}")
    raise RuntimeError("; ".join(errors) or "no manifest source")


def _mac_url(mac: dict[str, Any], machine: str | None = None) -> str:
    machine = (machine or platform.machine() or "").lower()
    key = "arm64_url" if machine in {"arm64", "aarch64"} else "x64_url"
    return str(mac.get(key) or mac.get("download_page") or DOWNLOAD_PAGE)


def build_result(manifest: dict[str, Any], current: str = APP_VERSION, plat: str | None = None,
                 mode: str | None = None, machine: str | None = None) -> dict[str, Any]:
    """Turn a manifest into what the UI needs for this platform."""
    plat_key = plat or _platform_key()
    mode = mode or install_mode()
    win = manifest.get("windows") if isinstance(manifest.get("windows"), dict) else {}
    mac = manifest.get("mac") if isinstance(manifest.get("mac"), dict) else {}

    if plat_key == "mac":
        # Mac DMGs may lag behind Windows; only offer what can be downloaded
        latest = str(mac.get("version") or "")
        download_url = _mac_url(mac, machine) if latest else ""
        size = 0
        mode = "link"
    else:
        latest = str(manifest.get("version") or "")
        download_url = str(win.get("setup_url") or "") or DOWNLOAD_PAGE
        size = int(win.get("setup_size") or 0)
        if mode == "in_app" and not (_valid_setup_url(download_url) and _SHA_RE.match(str(win.get("setup_sha256") or ""))):
            mode = "link"

    available = bool(latest) and is_newer(latest, current)
    min_supported = str(manifest.get("min_supported_version") or "")
    highlights = [str(h) for h in (manifest.get("highlights") or []) if str(h).strip()][:8]
    return {
        "current": current,
        "latest": latest,
        "available": available,
        "mandatory": bool(available and min_supported and is_newer(min_supported, current)),
        "platform": plat_key,
        "install_mode": mode,
        "highlights": highlights,
        "notes_url": str(manifest.get("notes_url") or ""),
        "released_at": str(manifest.get("released_at") or ""),
        "download_url": download_url,
        "download_page": str(mac.get("download_page") or DOWNLOAD_PAGE),
        "size": size,
    }


def _valid_setup_url(url: str) -> bool:
    return url.startswith(DOWNLOAD_PREFIX) and url.lower().endswith(".exe") and ".." not in url


# ---------------------------------------------------------------------------
# Check
# ---------------------------------------------------------------------------


def _cached_manifest() -> dict[str, Any] | None:
    raw = get_setting("update_latest_json", "")
    if not raw:
        return None
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except ValueError:
        return None


def check_for_update(force: bool = False, transport: Any = None, now: float | None = None) -> dict[str, Any]:
    """Never raises. Network errors give available=False plus error."""
    now = time.time() if now is None else now
    if not force and not check_enabled():
        manifest = _cached_manifest()
        result = build_result(manifest) if manifest else _empty_result()
        return {**result, "checked": False, "error": ""}

    try:
        last = float(get_setting("update_last_checked_at", "0") or 0)
    except ValueError:
        last = 0.0
    manifest = _cached_manifest()
    error = ""
    if force or manifest is None or now - last >= CHECK_INTERVAL_S:
        try:
            manifest = _fetch_manifest(transport)
            set_setting("update_latest_json", json.dumps(manifest))
            set_setting("update_last_checked_at", str(now))
            set_setting("update_last_error", "")
        except Exception as exc:
            error = str(exc)[:300]
            set_setting("update_last_checked_at", str(now))
            set_setting("update_last_error", error)
            logger.info("Update check failed: %s", error)

    result = build_result(manifest) if manifest else _empty_result()
    return {**result, "checked": True, "error": error}


def _empty_result() -> dict[str, Any]:
    return build_result({"version": ""})


def maybe_notify(result: dict[str, Any]) -> bool:
    """Desktop notification once per new version."""
    latest = result.get("latest") or ""
    if not result.get("available") or not latest:
        return False
    if get_setting("update_notified_version", "") == latest:
        return False
    if get_setting("update_skipped_version", "") == latest and not result.get("mandatory"):
        return False
    set_setting("update_notified_version", latest)
    try:
        from app.platform.notify import notify

        return notify("YSY update available", f"Version {latest} is ready. Open YSY to update.")
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Download (Windows installer builds)
# ---------------------------------------------------------------------------


def _installer_path(version: str) -> Path:
    return updates_dir() / f"YuvaSangrakshanYojana-Setup-v{version}.exe"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _windows_block() -> tuple[str, dict[str, Any]]:
    manifest = _cached_manifest() or {}
    win = manifest.get("windows") if isinstance(manifest.get("windows"), dict) else {}
    return str(manifest.get("version") or ""), win


def _verified_installer(version: str, win: dict[str, Any]) -> Path | None:
    path = _installer_path(version)
    if not path.is_file():
        return None
    try:
        size = int(win.get("setup_size") or 0)
        if size and path.stat().st_size != size:
            return None
        if _sha256(path).lower() != str(win.get("setup_sha256") or "").lower():
            return None
    except OSError:
        return None
    return path


def download_file(url: str, dest: Path, expected_sha: str, expected_size: int,
                  progress: Callable[[int, int], None] | None = None, transport: Any = None) -> None:
    """Stream to dest.part, verify SHA-256 and size, then rename. Raises ValueError on mismatch."""
    import httpx

    if not _valid_setup_url(url):
        raise ValueError("Download URL is not a YSY GitHub release")
    if not _SHA_RE.match(expected_sha or ""):
        raise ValueError("Manifest has no valid SHA-256")
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    h = hashlib.sha256()
    done = 0
    try:
        with httpx.Client(
            timeout=httpx.Timeout(30.0, connect=10.0),
            follow_redirects=True,
            headers={"User-Agent": f"YSY-Desktop/{APP_VERSION}"},
            transport=transport,
        ) as client, client.stream("GET", url) as r:
            r.raise_for_status()
            final_host = r.url.host or ""
            if not (final_host == "github.com" or final_host.endswith(".githubusercontent.com")):
                raise ValueError(f"Unexpected download host {final_host}")
            total = expected_size or int(r.headers.get("content-length") or 0)
            with open(part, "wb") as fh:
                for chunk in r.iter_bytes(256 * 1024):
                    fh.write(chunk)
                    h.update(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)
        if expected_size and done != expected_size:
            raise ValueError(f"Size mismatch: got {done} bytes, expected {expected_size}")
        if h.hexdigest().lower() != expected_sha.lower():
            raise ValueError("SHA-256 mismatch: the download is corrupted or not the published file")
        os.replace(part, dest)
    except BaseException:
        try:
            part.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _set_download(**kw: Any) -> None:
    with _lock:
        _download.update(kw)


def start_download(transport: Any = None) -> dict[str, Any]:
    """Start (or join) the background download of the latest Windows installer."""
    global _download_thread
    if install_mode() != "in_app":
        return {"ok": False, "reason": "not_in_app"}
    version, win = _windows_block()
    if not version or not is_newer(version):
        return {"ok": False, "reason": "no_update"}
    with _lock:
        if _download_thread is not None and _download_thread.is_alive():
            return {"ok": True, "state": _download["state"]}
    if _verified_installer(version, win):
        _set_download(state="ready", version=version, error="")
        return {"ok": True, "state": "ready"}

    def _run() -> None:
        try:
            download_file(
                str(win.get("setup_url") or ""),
                _installer_path(version),
                str(win.get("setup_sha256") or ""),
                int(win.get("setup_size") or 0),
                progress=lambda d, t: _set_download(downloaded=d, total=t),
                transport=transport,
            )
            _set_download(state="ready", error="")
            # Older installers are no longer needed
            for old in updates_dir().glob("YuvaSangrakshanYojana-Setup-v*.exe"):
                if old.name != _installer_path(version).name:
                    old.unlink(missing_ok=True)
        except Exception as exc:
            logger.warning("Update download failed: %s", exc)
            _set_download(state="error", error=str(exc)[:300])

    _set_download(state="downloading", version=version, downloaded=0, total=int(win.get("setup_size") or 0), error="")
    thread = threading.Thread(target=_run, name="ysy_update_download", daemon=True)
    with _lock:
        _download_thread = thread
    thread.start()
    return {"ok": True, "state": "downloading"}


# ---------------------------------------------------------------------------
# Install
# ---------------------------------------------------------------------------


def hunt_running() -> bool:
    try:
        conn = get_connection()
        try:
            if conn.execute("SELECT 1 FROM hunt_runs WHERE status = 'running' LIMIT 1").fetchone():
                return True
        finally:
            conn.close()
    except Exception:
        pass
    try:
        from app.platform.headless_lock import is_headless_hunt_running

        return is_headless_hunt_running()
    except Exception:
        return False


def install_command(installer: Path) -> list[str]:
    log = updates_dir() / "install.log"
    return [
        str(installer),
        "/VERYSILENT",
        "/SUPPRESSMSGBOXES",
        "/NORESTART",
        "/CLOSEAPPLICATIONS",
        "/RESTARTAFTERUPDATE=1",
        f"/LOG={log}",
    ]


def install_update(popen: Callable[..., Any] | None = None, quit_delay: float = 1.5) -> dict[str, Any]:
    """Run the verified installer detached, then quit so it can replace the files."""
    if install_mode() != "in_app":
        return {"ok": False, "reason": "not_in_app"}
    if hunt_running():
        return {"ok": False, "reason": "hunt_running"}
    if _quit_handler is None:
        return {"ok": False, "reason": "no_launcher"}
    version, win = _windows_block()
    installer = _verified_installer(version, win) if version and is_newer(version) else None
    if installer is None:
        _set_download(state="idle")
        return {"ok": False, "reason": "not_downloaded"}

    set_setting("update_pending_version", version)
    set_setting("update_pending_at", str(time.time()))
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
    try:
        (popen or subprocess.Popen)(
            install_command(installer),
            creationflags=flags,
            close_fds=True,
            cwd=str(updates_dir()),
        )
    except Exception as exc:
        set_setting("update_pending_version", "")
        logger.exception("Could not start the installer")
        return {"ok": False, "reason": "launch_failed", "error": str(exc)[:300]}

    _set_download(state="installing")
    handler = _quit_handler
    timer = threading.Timer(quit_delay, handler)
    timer.daemon = True
    timer.start()
    return {"ok": True, "version": version}


def cleanup_after_update(now: float | None = None) -> dict[str, Any]:
    """Call at startup. Detects a finished (or failed) update and tidies the installers."""
    now = time.time() if now is None else now
    pending = get_setting("update_pending_version", "")
    if not pending:
        return {"result": "none"}
    if parse_version(pending) and parse_version(APP_VERSION) and parse_version(APP_VERSION) >= parse_version(pending):
        for f in updates_dir().glob("YuvaSangrakshanYojana-Setup-v*.exe*"):
            try:
                f.unlink()
            except OSError:
                pass
        set_setting("update_pending_version", "")
        set_setting("update_failed_version", "")
        set_setting("update_just_installed", APP_VERSION)
        return {"result": "installed", "version": APP_VERSION}
    try:
        started = float(get_setting("update_pending_at", "0") or 0)
    except ValueError:
        started = 0.0
    if now - started < PENDING_TIMEOUT_S:
        return {"result": "in_progress", "version": pending}
    set_setting("update_pending_version", "")
    set_setting("update_failed_version", pending)
    return {"result": "failed", "version": pending}


def pending_update_recent(now: float | None = None) -> bool:
    """True while an installer we started may still be running (the headless hunt waits)."""
    now = time.time() if now is None else now
    if not get_setting("update_pending_version", ""):
        return False
    try:
        return now - float(get_setting("update_pending_at", "0") or 0) < PENDING_TIMEOUT_S
    except ValueError:
        return False


# ---------------------------------------------------------------------------
# Status for the UI
# ---------------------------------------------------------------------------


def get_status() -> dict[str, Any]:
    manifest = _cached_manifest()
    result = build_result(manifest) if manifest else _empty_result()
    with _lock:
        dl = dict(_download)
    if dl["version"] and dl["version"] != result["latest"]:
        dl = {"state": "idle", "version": "", "downloaded": 0, "total": 0, "error": ""}

    state = dl["state"]
    if state == "idle" and result["available"]:
        state = "available"
        if result["install_mode"] == "in_app":
            version, win = _windows_block()
            if _installer_path(version).is_file():
                state = "ready"  # verified again right before installing
    if state == "idle":
        state = "up_to_date"

    failed = get_setting("update_failed_version", "")
    skipped = get_setting("update_skipped_version", "")
    try:
        last_checked = float(get_setting("update_last_checked_at", "0") or 0)
    except ValueError:
        last_checked = 0.0
    return {
        **result,
        "state": state,
        "downloaded": dl["downloaded"],
        "total": dl["total"] or result["size"],
        "error": dl["error"] or "",
        "check_error": get_setting("update_last_error", ""),
        "skipped": bool(result["available"] and skipped == result["latest"] and not result["mandatory"]),
        "check_enabled": check_enabled(),
        "last_checked_at": last_checked,
        "hunt_running": hunt_running() if state == "ready" else False,
        "just_installed": get_setting("update_just_installed", ""),
        "failed_version": failed if failed and is_newer(failed) else "",
        "install_log": str(updates_dir() / "install.log"),
    }


def skip_version(version: str) -> dict[str, Any]:
    manifest = _cached_manifest()
    result = build_result(manifest) if manifest else _empty_result()
    if result["mandatory"]:
        return {"ok": False, "reason": "mandatory"}
    set_setting("update_skipped_version", version)
    return {"ok": True}


def clear_just_installed() -> None:
    set_setting("update_just_installed", "")
