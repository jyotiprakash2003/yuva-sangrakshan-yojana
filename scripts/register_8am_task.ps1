param(
    [string]$ScheduleTime = "08:00"
)

$ErrorActionPreference = "Stop"

if ($ScheduleTime -notmatch '^([01]\d|2[0-3]):[0-5]\d$') {
    throw "Invalid ScheduleTime '$ScheduleTime'. Expected 24-hour HH:mm format (e.g. 08:00)."
}

$ParsedTime = [DateTime]::ParseExact(
    $ScheduleTime,
    "HH:mm",
    [System.Globalization.CultureInfo]::InvariantCulture
)

$RepoRoot = Split-Path -Parent $PSScriptRoot
$PythonW = Join-Path $RepoRoot "backend\.venv\Scripts\pythonw.exe"
$PythonConsole = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
$PythonExe = if (Test-Path -LiteralPath $PythonW) { $PythonW } else { $PythonConsole }
$RunnerScript = Join-Path $RepoRoot "scripts\run_morning_hunt.py"
$TaskName = "YuvaSangrakshanYojana_8AM_Hunt"

if (-not (Test-Path -LiteralPath $PythonExe)) {
    throw "Python virtual environment executable not found at: $PythonExe"
}

if (-not (Test-Path -LiteralPath $RunnerScript)) {
    throw "Morning hunt runner script not found at: $RunnerScript"
}

$Action = New-ScheduledTaskAction `
    -Execute $PythonExe `
    -Argument "`"$RunnerScript`"" `
    -WorkingDirectory $RepoRoot

$Trigger = New-ScheduledTaskTrigger -Daily -At $ParsedTime

$Settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1)

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Description "Yuva Sangrakshan Yojana daily automated Morning Job Hunt." `
    -Force | Out-Null

$Task = Get-ScheduledTask -TaskName $TaskName
$Info = Get-ScheduledTaskInfo -TaskName $TaskName

[PSCustomObject]@{
    task_name     = $TaskName
    registered    = $true
    schedule_time = $ScheduleTime
    state         = [string]$Task.State
    next_run_time = if ($Info.NextRunTime) { $Info.NextRunTime.ToString("o") } else { "" }
    python_exe    = $PythonExe
    script_path   = $RunnerScript
    working_dir   = $RepoRoot
} | ConvertTo-Json -Compress
