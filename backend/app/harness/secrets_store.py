"""Windows DPAPI encrypted storage for local BYOK AI API keys."""

from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes
import json
import os
import sys
from pathlib import Path
from typing import Any

from app.config import DATA_DIR, SECRETS_PATH

SECRET_KEY_NAMES = ("gemini_api_key", "openai_api_key", "anthropic_api_key")
CONFIG_KEY_NAMES = ("openai_base_url",)
ALL_VAULT_KEYS = SECRET_KEY_NAMES + CONFIG_KEY_NAMES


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
    cipher = _dpapi_protect(raw)
    envelope = {
        "version": 1,
        "cipher": "dpapi" if sys.platform == "win32" else "plain",
        "cipher_b64": base64.b64encode(cipher).decode("ascii"),
    }
    tmp_path = Path(str(SECRETS_PATH) + ".tmp")
    tmp_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    os.replace(tmp_path, SECRETS_PATH)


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
        "vault_encrypted": sys.platform == "win32",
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
