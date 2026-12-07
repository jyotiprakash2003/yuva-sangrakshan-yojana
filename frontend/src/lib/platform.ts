"use client";

// v6 mac/platform: OS-aware UI copy, digest notification toggle, removing the daily task.
import { useEffect, useState } from "react";

export type PlatformName = "windows" | "macos" | "linux" | "other";

export interface PlatformInfo {
  platform: PlatformName;
  app_version: string;
  data_dir: string;
  logs_dir: string;
  beta: boolean;
  os_label: string;
  tray_label: string;
  startup_label: string;
  startup_hint: string;
  scheduler_label: string;
  task_label: string;
  vault_label: string;
}

// Windows copy is the default, so nothing changes on Windows while the info loads.
export const WINDOWS_PLATFORM_INFO: PlatformInfo = {
  platform: "windows",
  app_version: "",
  data_dir: "",
  logs_dir: "",
  beta: false,
  os_label: "Windows",
  tray_label: "system tray",
  startup_label: "Start on Windows startup",
  startup_hint: "Also manageable in Windows Task Manager → Startup apps.",
  scheduler_label: "Windows Task Scheduler",
  task_label: "Windows Task",
  vault_label: "Windows DPAPI",
};

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: init?.body !== undefined ? { "Content-Type": "application/json" } : undefined,
    cache: "no-store",
    credentials: "include",
  });
  if (!res.ok) {
    let detail = `Request failed with status ${res.status}`;
    try {
      const data = (await res.json()) as { detail?: string };
      if (typeof data?.detail === "string" && data.detail.trim()) detail = data.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const platformApi = {
  getInfo(): Promise<PlatformInfo> {
    return call<PlatformInfo>("/api/platform/info");
  },
  getNotifications(): Promise<{ digest_notifications_enabled: boolean }> {
    return call("/api/platform/notifications");
  },
  setNotifications(enabled: boolean): Promise<{ digest_notifications_enabled: boolean }> {
    return call("/api/platform/notifications", {
      method: "PATCH",
      body: JSON.stringify({ digest_notifications_enabled: enabled }),
    });
  },
  sendTestNotification(): Promise<{ sent: boolean }> {
    return call("/api/platform/notifications/test", { method: "POST" });
  },
  unregisterTask(): Promise<{ registered: boolean; state: string }> {
    return call("/api/automations/register-task", { method: "DELETE" });
  },
};

let cached: PlatformInfo | null = null;

export function usePlatformInfo(): PlatformInfo {
  const [info, setInfo] = useState<PlatformInfo>(cached ?? WINDOWS_PLATFORM_INFO);
  useEffect(() => {
    if (cached) return;
    let alive = true;
    platformApi
      .getInfo()
      .then((i) => {
        cached = i;
        if (alive) setInfo(i);
      })
      .catch(() => {
        // keep Windows defaults (e.g. not signed in yet)
      });
    return () => {
      alive = false;
    };
  }, []);
  return info;
}
