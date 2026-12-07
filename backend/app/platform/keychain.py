"""macOS Keychain storage via /usr/bin/security (no extra dependency).

The secret is written through ``security -i`` (commands read from stdin) so it never appears in a
process argument list; if that fails we fall back to the plain argv form. Values are base64 text,
so no quoting issues. Items created by /usr/bin/security are readable by /usr/bin/security without a
Keychain prompt, which matters for an unsigned app.
"""

from __future__ import annotations

import base64
import logging
import re
import subprocess
import sys

logger = logging.getLogger(__name__)

SECURITY_BIN = "/usr/bin/security"
SERVICE = "in.ysy.desktop.byok-vault"
ACCOUNT = "byok"

_SAFE_TOKEN = re.compile(r"^[A-Za-z0-9._@-]+$")


def available() -> bool:
    import os

    return sys.platform == "darwin" and os.path.exists(SECURITY_BIN)


def _run(args: list[str], *, input: str | None = None, timeout: float = 10.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [SECURITY_BIN, *args],
        input=input,
        capture_output=True,
        text=True,
        timeout=timeout,
        **({} if input is not None else {"stdin": subprocess.DEVNULL}),
    )


def read_secret(service: str = SERVICE, account: str = ACCOUNT) -> bytes | None:
    """Return the stored bytes, or None if missing/unreadable."""
    try:
        proc = _run(["find-generic-password", "-s", service, "-a", account, "-w"])
    except Exception as exc:
        logger.debug("Keychain read failed: %s", exc)
        return None
    if proc.returncode != 0:
        return None
    text = (proc.stdout or "").strip()
    if not text:
        return None
    try:
        return base64.b64decode(text, validate=True)
    except Exception:
        return None


def write_secret(data: bytes, service: str = SERVICE, account: str = ACCOUNT) -> bool:
    """Create or update the item. Returns True only if a read-back returns the same bytes."""
    if not (_SAFE_TOKEN.match(service) and _SAFE_TOKEN.match(account)):
        raise ValueError("unsafe keychain service/account name")
    b64 = base64.b64encode(data).decode("ascii")
    # 1) stdin form: the secret is not visible in `ps`
    try:
        _run(["-i"], input=f"add-generic-password -U -s {service} -a {account} -w {b64}\n")
        if read_secret(service, account) == data:
            return True
    except Exception as exc:
        logger.debug("Keychain write via security -i failed: %s", exc)
    # 2) argv form
    try:
        proc = _run(["add-generic-password", "-U", "-s", service, "-a", account, "-w", b64])
        if proc.returncode == 0 and read_secret(service, account) == data:
            return True
        logger.warning("Keychain write failed: %s", (proc.stderr or "").strip()[:200])
    except Exception as exc:
        logger.warning("Keychain write failed: %s", exc)
    return False


def delete_secret(service: str = SERVICE, account: str = ACCOUNT) -> bool:
    try:
        proc = _run(["delete-generic-password", "-s", service, "-a", account])
        return proc.returncode == 0
    except Exception:
        return False
