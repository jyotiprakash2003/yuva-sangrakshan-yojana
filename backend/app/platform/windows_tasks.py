"""Daily scheduled hunt.

Windows: Task Scheduler via Schedule.Service COM (zero terminal flashes).
macOS: delegated to ``macos_tasks`` (LaunchAgent with StartCalendarInterval). Public names are unchanged.
"""

from __future__ import annotations

import logging
import subprocess
import sys
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from app.config import IS_FROZEN, SCHEDULED_TASK_NAME, SCRIPTS_DIR
from app.harness.base import build_utf8_env, hidden_subprocess_kwargs

logger = logging.getLogger(__name__)

_TASK_STATE_NAMES = {
    0: "Unknown",
    1: "Disabled",
    2: "Queued",
    3: "Ready",
    4: "Running",
}


def _com_task_service():
    """Connect to Windows Task Scheduler via pythonnet Schedule.Service COM (no subprocess)."""
    import clr  # type: ignore[import-untyped]
    import System  # type: ignore[import-untyped]

    bf = System.Reflection.BindingFlags
    svc_type = System.Type.GetTypeFromProgID("Schedule.Service")
    if svc_type is None:
        raise RuntimeError("Schedule.Service COM class unavailable")
    svc = System.Activator.CreateInstance(svc_type)
    svc_type.InvokeMember("Connect", bf.InvokeMethod, None, svc, None)
    root_folder = svc_type.InvokeMember(
        "GetFolder",
        bf.InvokeMethod,
        None,
        svc,
        System.Array[System.Object](["\\"]),
    )
    return root_folder, bf, System


def _format_com_dt(val: Any) -> str:
    if val is None:
        return ""
    try:
        year = int(val.Year)
        if year <= 1900:
            return ""
        return val.ToString("yyyy-MM-dd HH:mm:ss")
    except Exception:
        s = str(val).strip()
        return "" if s.startswith("1899-") or s.startswith("0001-") else s


def query_scheduled_task_status() -> dict[str, Any]:
    """Query status of the daily morning hunt task without flashing any terminal."""
    if sys.platform == "darwin":
        from app.platform.macos_tasks import query_scheduled_task_status as _mac_status

        return _mac_status()
    script_path = sys.executable if IS_FROZEN else str(SCRIPTS_DIR / "register_8am_task.ps1")
    result: dict[str, Any] = {
        "task_name": SCHEDULED_TASK_NAME,
        "registered": False,
        "next_run_time": "",
        "last_run_time": "",
        "state": "Not Registered",
        "script_path": script_path,
        "platform": "windows" if sys.platform == "win32" else "linux",
    }
    if sys.platform != "win32":
        result["state"] = "Windows Only"
        return result

    # 1. Try native COM (zero subprocesses, zero console flashes)
    try:
        folder, bf, System = _com_task_service()
        ft = folder.GetType()
        task = ft.InvokeMember(
            "GetTask",
            bf.InvokeMethod,
            None,
            folder,
            System.Array[System.Object]([SCHEDULED_TASK_NAME]),
        )
        tt = task.GetType()
        state_num = int(tt.InvokeMember("State", bf.GetProperty, None, task, None))
        next_run = tt.InvokeMember("NextRunTime", bf.GetProperty, None, task, None)
        last_run = tt.InvokeMember("LastRunTime", bf.GetProperty, None, task, None)
        result["registered"] = True
        result["state"] = _TASK_STATE_NAMES.get(state_num, "Ready")
        result["next_run_time"] = _format_com_dt(next_run)
        result["last_run_time"] = _format_com_dt(last_run)
        return result
    except Exception as com_exc:
        # 0x80070002 = file/task not found -> cleanly return Not Registered
        msg = str(com_exc)
        if "0x80070002" in msg or "cannot find the file" in msg.lower():
            return result
        logger.debug("COM Task Scheduler query fallback to schtasks: %s", com_exc)

    # 2. Hidden schtasks fallback
    try:
        proc = subprocess.run(
            ["schtasks.exe", "/Query", "/TN", SCHEDULED_TASK_NAME, "/FO", "LIST", "/V"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            env=build_utf8_env(),
            **hidden_subprocess_kwargs(),
        )
        if proc.returncode != 0:
            return result
        result["registered"] = True
        result["state"] = "Ready"
        for line in (proc.stdout or "").splitlines():
            if ":" not in line:
                continue
            key, val = line.split(":", 1)
            k = key.strip().lower()
            v = val.strip()
            if k == "next run time":
                result["next_run_time"] = v
            elif k == "last run time":
                result["last_run_time"] = v
            elif k == "status":
                result["state"] = v or "Ready"
    except Exception as exc:
        result["state"] = f"Unavailable ({exc})"
    return result


def _build_task_xml(exe_path: str, arguments: str, working_dir: str, schedule_time: str) -> str:
    start_boundary = f"2026-01-01T{schedule_time}:00"
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Yuva Sangrakshan Yojana automated daily Morning Job Hunt.</Description>
  </RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>{xml_escape(start_boundary)}</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByDay>
        <DaysInterval>1</DaysInterval>
      </ScheduleByDay>
    </CalendarTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <ExecutionTimeLimit>PT1H</ExecutionTimeLimit>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{xml_escape(exe_path)}</Command>
      <Arguments>{xml_escape(arguments)}</Arguments>
      <WorkingDirectory>{xml_escape(working_dir)}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>"""


def register_daily_scheduled_task(schedule_time: str) -> dict[str, Any]:
    """Register or update the daily Windows Scheduled Task cleanly via COM (with hidden fallback)."""
    if sys.platform == "darwin":
        from app.platform.macos_tasks import register_daily_scheduled_task as _mac_register

        return _mac_register(schedule_time)
    if sys.platform != "win32":
        raise RuntimeError("Windows Task Scheduler is only available on Windows.")

    if IS_FROZEN:
        exe_path = sys.executable
        arguments = "--run-morning-hunt"
        working_dir = str(Path(exe_path).parent)
    else:
        root_dir = SCRIPTS_DIR.parent
        venv_scripts = root_dir / "backend" / ".venv" / "Scripts"
        pythonw = venv_scripts / "pythonw.exe"
        python_exe = venv_scripts / "python.exe"
        exe_path = str(pythonw if pythonw.is_file() else (python_exe if python_exe.is_file() else Path(sys.executable)))
        runner = SCRIPTS_DIR / "run_morning_hunt.py"
        arguments = f'"{runner}"'
        working_dir = str(root_dir)

    # 1. Try native COM RegisterTask (zero subprocess spawns!)
    try:
        folder, bf, System = _com_task_service()
        xml = _build_task_xml(exe_path, arguments, working_dir, schedule_time)
        ft = folder.GetType()
        ft.InvokeMember(
            "RegisterTask",
            bf.InvokeMethod,
            None,
            folder,
            System.Array[System.Object]([
                SCHEDULED_TASK_NAME,
                xml,
                6,     # TASK_CREATE_OR_UPDATE
                None,  # userId
                None,  # password
                3,     # TASK_LOGON_INTERACTIVE_TOKEN
                None,  # sddl
            ]),
        )
        return query_scheduled_task_status()
    except Exception as com_exc:
        logger.warning("COM RegisterTask fallback to PowerShell: %s", com_exc)

    # 2. Hidden PowerShell fallback
    if IS_FROZEN:
        ps_inline = (
            "$ErrorActionPreference='Stop'; "
            f"$t=[DateTime]::ParseExact('{schedule_time}','HH:mm',[Globalization.CultureInfo]::InvariantCulture); "
            f"$a=New-ScheduledTaskAction -Execute '{exe_path}' -Argument '--run-morning-hunt' -WorkingDirectory '{working_dir}'; "
            "$tr=New-ScheduledTaskTrigger -Daily -At $t; "
            "$s=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 1); "
            f"Register-ScheduledTask -TaskName '{SCHEDULED_TASK_NAME}' -Action $a -Trigger $tr -Settings $s -Description 'Yuva Sangrakshan Yojana automated Morning Job Hunt.' -Force | Out-Null"
        )
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-Command", ps_inline],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            env=build_utf8_env(),
            **hidden_subprocess_kwargs(),
        )
    else:
        script_path = SCRIPTS_DIR / "register_8am_task.ps1"
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(script_path), "-ScheduleTime", schedule_time],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            env=build_utf8_env(),
            **hidden_subprocess_kwargs(),
        )

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
        raise RuntimeError(f"Failed to register Windows Scheduled Task: {err[:500]}")

    return query_scheduled_task_status()


def unregister_daily_scheduled_task() -> dict[str, Any]:
    """v6: remove the daily hunt task (Windows Task Scheduler entry / macOS LaunchAgent)."""
    if sys.platform == "darwin":
        from app.platform.macos_tasks import unregister_daily_scheduled_task as _mac_unregister

        return _mac_unregister()
    if sys.platform != "win32":
        return query_scheduled_task_status()

    try:
        folder, bf, System = _com_task_service()
        folder.GetType().InvokeMember(
            "DeleteTask",
            bf.InvokeMethod,
            None,
            folder,
            System.Array[System.Object]([SCHEDULED_TASK_NAME, 0]),
        )
        return query_scheduled_task_status()
    except Exception as com_exc:
        msg = str(com_exc)
        if "0x80070002" in msg or "cannot find the file" in msg.lower():
            return query_scheduled_task_status()
        logger.warning("COM DeleteTask fallback to schtasks: %s", com_exc)

    proc = subprocess.run(
        ["schtasks.exe", "/Delete", "/TN", SCHEDULED_TASK_NAME, "/F"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
        env=build_utf8_env(),
        **hidden_subprocess_kwargs(),
    )
    status = query_scheduled_task_status()
    if proc.returncode != 0 and status.get("registered"):
        err = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
        raise RuntimeError(f"Failed to remove Windows Scheduled Task: {err[:500]}")
    return status
