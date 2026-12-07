"""Encrypted storage for local BYOK AI API keys.

Windows: DPAPI (envelope cipher "dpapi"). macOS: the login Keychain (envelope cipher "keychain";
the file then holds only a marker). Fallback anywhere: base64 file readable only by the user
(cipher "plain", chmod 600). Existing Windows DPAPI vaults keep working unchanged.
"""

from __future__ import annotations

import base64
import ctypes
import json
import os
import sys
from pathlib import Path
from typing import Any

from app.config import DATA_DIR, SECRETS_PATH

SECRET_KEY_NAMES = ("gemini_api_key", "openai_api_key", "anthropic_api_key")
CONFIG_KEY_NAMES = ("openai_base_url",)
ALL_VAULT_KEYS = SECRET_KEY_NAMES + CONFIG_KEY_NAMES


if sys.platform == "win32":
    import ctypes.wintypes

    class _DATA_BLOB(ctypes.Structure):
        _fields_ = [
            ("cbData", ctypes.wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_char)),
        ]


def _dpapi_protect(raw_bytes: bytes) -> bytes:
    if sys.platform != "win32":
        return raw_bytes
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    blob_in = _DATA_BLOB(len(raw_bytes), ctypes.create_string_buffer(raw_bytes, len(raw_bytes)))
    blob_out = _DATA_BLOB()
    ok = crypt32.CryptProtectData(
        ctypes.byref(blob_in),
        "YSY_BYOK_VAULT",
        None,
        None,
        None,
        0,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise OSError("Windows DPAPI CryptProtectData failed")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def _dpapi_unprotect(enc_bytes: bytes) -> bytes:
    if sys.platform != "win32":
        return enc_bytes
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    blob_in = _DATA_BLOB(len(enc_bytes), ctypes.create_string_buffer(enc_bytes, len(enc_bytes)))
    blob_out = _DATA_BLOB()
    ok = crypt32.CryptUnprotectData(
        ctypes.byref(blob_in),
        None,
        None,
        None,
        None,
        0,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise OSError("Windows DPAPI CryptUnprotectData failed")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def _read_vault() -> dict[str, str]:
    if not SECRETS_PATH.is_file():
        return {}
    try:
        envelope = json.loads(SECRETS_PATH.read_text(encoding="utf-8"))
        cipher_name = str(envelope.get("cipher") or "")
        if cipher_name == "keychain":
            from app.platform import keychain

            raw_kc = keychain.read_secret()
            if raw_kc is None:
                return {}
            raw = raw_kc
        else:
            b64 = str(envelope.get("cipher_b64") or "")
            if not b64:
                return {}
            raw = _dpapi_unprotect(base64.b64decode(b64))
        parsed = json.loads(raw.decode("utf-8"))
        if isinstance(parsed, dict):
            return {str(k): str(v) for k, v in parsed.items() if k in ALL_VAULT_KEYS and v is not None}
    except Exception:
        return {}
    return {}


def _write_vault(data: dict[str, str]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    clean = {k: str(v).strip() for k, v in data.items() if k in ALL_VAULT_KEYS and str(v).strip()}
    raw = json.dumps(clean, ensure_ascii=False).encode("utf-8")
    envelope: dict[str, Any]
    if _use_keychain():
        from app.platform import keychain

        if keychain.write_secret(raw):
            envelope = {"version": 1, "cipher": "keychain", "keychain_service": keychain.SERVICE}
        else:
            envelope = _plain_envelope(raw)
    else:
        cipher = _dpapi_protect(raw)
        envelope = {
            "version": 1,
            "cipher": "dpapi" if sys.platform == "win32" else "plain",
            "cipher_b64": base64.b64encode(cipher).decode("ascii"),
        }
    tmp_path = Path(str(SECRETS_PATH) + ".tmp")
    _write_private_file(tmp_path, json.dumps(envelope, indent=2))
    os.replace(tmp_path, SECRETS_PATH)


def _use_keychain() -> bool:
    if sys.platform != "darwin" or os.environ.get("YSY_DISABLE_KEYCHAIN") == "1":
        return False
    from app.platform import keychain

    return keychain.available()


def _plain_envelope(raw: bytes) -> dict[str, Any]:
    return {"version": 1, "cipher": "plain", "cipher_b64": base64.b64encode(raw).decode("ascii")}


def _write_private_file(path: Path, text: str) -> None:
    """Write text; off-Windows the file is created user-only (0600)."""
    if sys.platform == "win32":
        path.write_text(text, encoding="utf-8")
        return
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def vault_backend() -> str:
    """'dpapi' | 'keychain' | 'plain' — how the saved keys are protected right now."""
    if sys.platform == "win32":
        return "dpapi"
    try:
        if SECRETS_PATH.is_file():
            cipher_name = str(json.loads(SECRETS_PATH.read_text(encoding="utf-8")).get("cipher") or "")
            if cipher_name in ("keychain", "plain"):
                return cipher_name
    except Exception:
        pass
    return "keychain" if _use_keychain() else "plain"


def get_secret_value(key: str) -> str:
    if key not in ALL_VAULT_KEYS:
        return ""
    env_map = {
        "gemini_api_key": "GEMINI_API_KEY",
        "openai_api_key": "OPENAI_API_KEY",
        "anthropic_api_key": "ANTHROPIC_API_KEY",
        "openai_base_url": "OPENAI_BASE_URL",
    }
    vault = _read_vault()
    val = (vault.get(key) or "").strip()
    if val:
        return val
    return (os.environ.get(env_map.get(key, ""), "") or "").strip()


def get_secrets_status() -> dict[str, Any]:
    vault = _read_vault()
    gemini_set = bool((vault.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY") or "").strip())
    openai_set = bool((vault.get("openai_api_key") or os.environ.get("OPENAI_API_KEY") or "").strip())
    anthropic_set = bool((vault.get("anthropic_api_key") or os.environ.get("ANTHROPIC_API_KEY") or "").strip())
    openai_base_url = (
        vault.get("openai_base_url")
        or os.environ.get("OPENAI_BASE_URL")
        or "https://api.openai.com/v1"
    ).strip()
    return {
        "gemini_api_key_set": gemini_set,
        "openai_api_key_set": openai_set,
        "anthropic_api_key_set": anthropic_set,
        "openai_base_url": openai_base_url,
        "vault_encrypted": sys.platform == "win32" or vault_backend() == "keychain",
        "vault_backend": vault_backend(),
    }


def update_secrets(updates: dict[str, str | None]) -> dict[str, Any]:
    vault = _read_vault()
    for key, val in updates.items():
        if key not in ALL_VAULT_KEYS or val is None:
            continue
        cleaned = str(val).strip()
        if cleaned == "":
            vault.pop(key, None)
        else:
            vault[key] = cleaned
    _write_vault(vault)
    return get_secrets_status()
